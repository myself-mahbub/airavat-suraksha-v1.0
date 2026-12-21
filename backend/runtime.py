"""Full runnable application runtime for AIRAVAT-SURAKSHA."""

from __future__ import annotations

import logging
import signal
import threading
import time
from pathlib import Path
from typing import Callable

from alerts import filter_authorized_recipients
from bridge import CameraCaptureWorker, LineTransport, PySerialTransport, SerialBridge
from camera import CameraClient
from classifier import DisabledClassifier, ElephantClassifier, TorchvisionElephantClassifier
from config import AppConfig
from engine import AiravatEngine, EngineConfig
from models import SensorReading
from security import redact_secrets
from server import create_review_server

logger = logging.getLogger("airavat.runtime")


class SecretRedactingFilter(logging.Filter):
    """Redacts configured tokens from log records."""

    def __init__(self, secrets_list: list[str]) -> None:
        super().__init__()
        self._secrets = [s for s in secrets_list if s]

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg, self._secrets)
        if record.args:
            record.args = tuple(
                redact_secrets(str(a), self._secrets) if isinstance(a, str) else a
                for a in record.args
            )
        return True


def configure_logging(cfg: AppConfig) -> None:
    level = getattr(logging, cfg.logging.level.upper(), logging.INFO)
    root = logging.getLogger("airavat")
    root.setLevel(level)
    root.handlers.clear()

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    redactor = SecretRedactingFilter([cfg.server.auth_token, cfg.camera.auth_token, cfg.server.session_secret])

    stream_h = logging.StreamHandler()
    stream_h.setFormatter(fmt)
    stream_h.addFilter(redactor)
    root.addHandler(stream_h)

    if cfg.logging.file:
        Path(cfg.logging.file).parent.mkdir(parents=True, exist_ok=True)
        file_h = logging.FileHandler(cfg.logging.file, encoding="utf-8")
        file_h.setFormatter(fmt)
        file_h.addFilter(redactor)
        root.addHandler(file_h)


class AiravatRuntime:
    """Orchestrates engine, serial bridge, camera worker, HTTP server, and periodic maintenance."""

    def __init__(
        self,
        cfg: AppConfig,
        transport: LineTransport | None = None,
        camera: CameraClient | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.cfg = cfg
        self._clock = clock or time.time
        self._stop_event = threading.Event()

        is_sim = cfg.mode == "simulation"
        engine_cfg = EngineConfig(
            node_id=cfg.node_id,
            site_label=cfg.site_label,
            firmware_version=cfg.firmware_version,
            surveyed_location=cfg.surveyed_location,
            vib_threshold=cfg.detection.vib_threshold,
            imu_residual_threshold=cfg.detection.imu_residual_threshold,
            tof_max_mm=cfg.detection.tof_max_mm,
            cooldown_s=cfg.detection.cooldown_s,
            review_timeout_s=cfg.detection.review_timeout_s,
            max_sms_retries=cfg.alerts.max_sms_retries,
            sms_backoff_base_s=cfg.alerts.sms_backoff_base_s,
            sms_expiry_s=cfg.alerts.sms_expiry_s,
            buzzer_policy_approved=False if is_sim else cfg.buzzer.policy_approved,
            buzzer_duration_s=cfg.buzzer.duration_s,
            buzzer_max_duration_s=cfg.buzzer.max_duration_s,
            buzzer_cooldown_s=cfg.buzzer.cooldown_s,
            stale_alert_s=cfg.alerts.stale_alert_s,
            low_battery_v=cfg.detection.low_battery_v,
            is_simulation=is_sim,
        )
        self.engine = AiravatEngine(config=engine_cfg, db_path=cfg.database.path)
        pending_sms = self.engine.recover_on_boot(now=self._clock())
        logger.info("Startup recovery complete; pending_sms=%d mode=%s", pending_sms, cfg.mode)

        self.camera = camera or CameraClient(
            base_url=cfg.camera.base_url,
            auth_token=cfg.camera.auth_token,
            captures_dir=cfg.camera.captures_dir,
            timeout_s=cfg.camera.timeout_s,
            max_retries=cfg.camera.max_retries,
            max_bytes=cfg.camera.max_bytes,
        )

        self.classifier: ElephantClassifier
        if cfg.classifier.enabled and cfg.classifier.backend == "torchvision_ssd":
            self.classifier = TorchvisionElephantClassifier(
                model_path=cfg.classifier.model_path,
                confidence_threshold=cfg.classifier.confidence_threshold,
            )
        else:
            self.classifier = DisabledClassifier()

        self.camera_worker = CameraCaptureWorker(self.engine, self.camera, self.classifier)

        self._owns_serial = transport is None and cfg.mode == "hardware"
        if transport is not None:
            self.transport: LineTransport | None = transport
        elif cfg.mode == "hardware":
            self.transport = PySerialTransport(
                port=cfg.serial.port,
                baud=cfg.serial.baud,
                timeout_s=cfg.serial.read_timeout_s,
            )
        else:
            self.transport = None

        recipients = filter_authorized_recipients(cfg.alerts.authorized_recipients)
        primary_recipient = recipients[0] if recipients else ""

        self.bridge: SerialBridge | None = None
        if self.transport is not None:
            self.bridge = SerialBridge(
                engine=self.engine,
                transport=self.transport,
                camera=self.camera,
                recipient_number=primary_recipient,
                async_camera_worker=self.camera_worker,
            )

        self.server = create_review_server(
            engine=self.engine,
            auth_token=cfg.server.auth_token,
            host=cfg.server.host,
            port=cfg.server.port,
            captures_dir=cfg.camera.captures_dir,
            session_secret=cfg.server.session_secret,
            rate_limit_per_min=cfg.server.rate_limit_per_min,
            max_body_bytes=cfg.server.max_body_bytes,
            runtime_status_provider=self.get_runtime_status,
            backup_dir=cfg.database.backup_dir,
        )
        self._server_thread: threading.Thread | None = None
        self._last_maintenance_at: float = 0.0
        self._last_health_sample_at: float = 0.0
        self._last_reconnect_attempt_at: float = 0.0
        self._sim_step: int = 0

    def get_runtime_status(self) -> dict[str, object]:
        now = self._clock()
        hb = self.engine.get_health().get("last_heartbeat_at")
        online = isinstance(hb, (int, float)) and (now - hb) <= self.cfg.detection.heartbeat_timeout_s
        return {
            "node_online": online,
            "camera_ok": self.camera.last_ok,
            "camera_base_url": self.cfg.camera.base_url,
            "gsm_registered": self.bridge.last_gsm_registered if self.bridge else None,
            "gsm_csq": self.bridge.last_gsm_csq if self.bridge else None,
            "authorized_recipients": self.cfg.alerts.authorized_recipients,
        }

    def start(self) -> None:
        self.camera_worker.start()
        self._server_thread = threading.Thread(
            target=self.server.serve_forever, name="airavat-http-server", daemon=True
        )
        self._server_thread.start()
        logger.info("HTTP review dashboard listening on http://%s:%d", self.cfg.server.host, self.server.server_address[1])

    def step_once(self) -> None:
        """Execute one nonblocking iteration of telemetry, timeouts, SMS, buzzer, and health."""
        now = self._clock()

        if self.cfg.mode == "hardware" and self.bridge is not None:
            if isinstance(self.transport, PySerialTransport) and not self.transport.connected:
                if (now - self._last_reconnect_attempt_at) >= self.cfg.serial.reconnect_interval_s:
                    self._last_reconnect_attempt_at = now
                    self.transport.connect()
            line = self.transport.readline() if self.transport else b""
            if line:
                self.bridge.process_line(line)
            self.bridge.sync_buzzer()
            self.bridge.flush_alerts(test_mode=self.cfg.alerts.test_mode, now=now)
        else:
            # Simulation mode: never activate physical buzzer or send real SMS
            self.engine.tick_buzzer(now=now)
            self.engine.send_pending_alerts(lambda _msg: "SUBMITTED", test_mode=True, now=now)

        if (now - self._last_maintenance_at) >= 1.0:
            self._last_maintenance_at = now
            self.engine.process_review_timeouts(now=now)

        if (now - self._last_health_sample_at) >= 5.0:
            self._last_health_sample_at = now
            h = self.engine.get_health()
            self.engine.storage.record_health_sample(
                timestamp=now,
                node_id=self.cfg.node_id,
                healthy=len(h["degraded_sensors"]) < 3,  # type: ignore[arg-type]
                battery_v=h["battery_v"],  # type: ignore[arg-type]
                battery_state=str(h["battery_state"]),
                gsm_registered=self.bridge.last_gsm_registered if self.bridge else None,
                gsm_csq=self.bridge.last_gsm_csq if self.bridge else None,
                camera_ok=self.camera.last_ok,
                is_simulation=(self.cfg.mode == "simulation"),
            )

    def inject_simulated_reading(self, reading: SensorReading) -> None:
        """Helper for simulation mode / integration tests to feed synthetic readings."""
        ev = self.engine.process_reading(reading)
        if ev is not None:
            self.camera_worker.enqueue(ev.event_id)

    def run_forever(self) -> None:
        self.start()
        try:
            while not self._stop_event.is_set():
                self.step_once()
                self._stop_event.wait(0.05)
        finally:
            self.stop()

    def stop(self) -> None:
        if self._stop_event.is_set() and self._server_thread is None:
            return
        self._stop_event.set()
        self.engine.buzzer_active = False
        if self.bridge is not None:
            try:
                self.bridge._send_cmd("BUZZER:OFF")
            except Exception:  # noqa: BLE001
                pass
        self.camera_worker.stop()
        self.server.shutdown()
        self.server.server_close()
        self._server_thread = None
        if isinstance(self.transport, PySerialTransport):
            self.transport.close()
        self.engine.close()
        logger.info("AIRAVAT-SURAKSHA runtime stopped cleanly.")


def install_signal_handlers(runtime: AiravatRuntime) -> None:
    def _handle(_signum: int, _frame: object) -> None:
        runtime.stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _handle)
        except (ValueError, OSError):
            pass
