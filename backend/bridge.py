"""Hardware bridge between ESP32 Serial, ESP32-CAM HTTP, and AiravatEngine."""

from __future__ import annotations

import json
import logging
import math
import queue
import threading
import time
from typing import Any, Protocol

from camera import CameraClient
from classifier import DisabledClassifier, ElephantClassifier
from engine import AiravatEngine
from models import EventRecord, SensorReading

logger = logging.getLogger("airavat.bridge")


class LineTransport(Protocol):
    def readline(self) -> bytes | str: ...
    def write(self, data: bytes) -> Any: ...


class TelemetryValidationError(ValueError):
    """Raised when an incoming telemetry JSON payload violates field/type/range rules."""


def parse_esp32_line(line: str) -> dict[str, Any] | None:
    """Parse a JSON telemetry/status line from the ESP32 controller, rejecting NaN/Inf."""
    text = line.strip()
    if not text.startswith("{"):
        return None
    try:
        data = json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    except (json.JSONDecodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _strict_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    raise TelemetryValidationError(f"Expected strict boolean, got {type(val).__name__}: {val!r}")


def _finite_number(val: Any, lo: float, hi: float) -> float | None:
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    f = float(val)
    if not math.isfinite(f) or f < lo or f > hi:
        return None
    return f


def to_sensor_reading(payload: dict[str, Any]) -> SensorReading:
    """Validate and convert parsed ESP32 telemetry JSON into a SensorReading."""
    if not isinstance(payload, dict):
        raise TelemetryValidationError("Payload must be a dict")

    if "pir" not in payload:
        raise TelemetryValidationError("Missing required 'pir' field")
    pir = _strict_bool(payload["pir"])

    vib_raw = payload.get("vib_pulses", 0)
    if isinstance(vib_raw, bool) or not isinstance(vib_raw, int) or vib_raw < 0 or vib_raw > 100000:
        raise TelemetryValidationError(f"Invalid vib_pulses: {vib_raw!r}")

    tof_valid_raw = payload.get("tof_valid", False)
    tof_valid = _strict_bool(tof_valid_raw)
    tof_mm: int | None = None
    if tof_valid and payload.get("tof_mm") is not None:
        t_raw = payload["tof_mm"]
        if not isinstance(t_raw, bool) and isinstance(t_raw, (int, float)):
            t_val = int(t_raw)
            if 0 < t_val <= 6000:
                tof_mm = t_val
            else:
                tof_valid = False
        else:
            tof_valid = False
    else:
        tof_valid = False

    accel: tuple[float, float, float] | None = None
    accel_raw = payload.get("accel")
    if isinstance(accel_raw, list) and len(accel_raw) == 3:
        vals = [_finite_number(v, -100.0, 100.0) for v in accel_raw]
        if all(v is not None for v in vals):
            accel = (vals[0], vals[1], vals[2])  # type: ignore[assignment]

    gps_fix: tuple[float, float] | None = None
    gps_raw = payload.get("gps_fix")
    if isinstance(gps_raw, list) and len(gps_raw) == 2:
        lat = _finite_number(gps_raw[0], -90.0, 90.0)
        lon = _finite_number(gps_raw[1], -180.0, 180.0)
        if lat is not None and lon is not None and not (lat == 0.0 and lon == 0.0):
            gps_fix = (lat, lon)

    bat_v = _finite_number(payload.get("bat_v"), 0.1, 35.0)
    imu_peak = _finite_number(payload.get("imu_peak_res"), 0.0, 100.0)
    imu_rms = _finite_number(payload.get("imu_rms_res"), 0.0, 100.0)

    seq_raw = payload.get("seq")
    seq = int(seq_raw) if isinstance(seq_raw, int) and not isinstance(seq_raw, bool) and seq_raw >= 0 else None

    gps_age_raw = payload.get("gps_age_ms")
    gps_age = int(gps_age_raw) if isinstance(gps_age_raw, int) and not isinstance(gps_age_raw, bool) and gps_age_raw >= 0 else None

    health_raw = payload.get("health")
    sensor_health: dict[str, bool] | None = None
    if isinstance(health_raw, dict):
        sensor_health = {str(k): bool(v) for k, v in health_raw.items() if isinstance(v, bool)}

    return SensorReading(
        pir=pir,
        vib_pulses=vib_raw,
        accel=accel,
        imu_peak_residual=imu_peak,
        imu_rms_residual=imu_rms,
        tof_mm=tof_mm,
        tof_valid=tof_valid,
        gps_fix=gps_fix,
        gps_age_ms=gps_age,
        battery_v=bat_v,
        seq=seq,
        boot_id=str(payload["boot_id"]) if isinstance(payload.get("boot_id"), str) else None,
        firmware_version=str(payload["fw"]) if isinstance(payload.get("fw"), str) else None,
        sensor_health=sensor_health,
    )


def discover_serial_ports() -> list[str]:
    """Discover candidate ESP32 serial ports on Windows (COM*) or Linux (/dev/ttyUSB*, /dev/ttyACM*)."""
    try:
        from serial.tools import list_ports
    except ImportError:
        return []
    ports = []
    for p in list_ports.comports():
        dev = p.device
        desc = (p.description or "").lower()
        if any(tag in desc for tag in ("cp210", "ch340", "ch910", "ftdi", "usb", "uart", "esp32")):
            ports.insert(0, dev)
        else:
            ports.append(dev)
    return ports


class PySerialTransport:
    """Real pyserial transport with reconnect support."""

    def __init__(self, port: str = "AUTO", baud: int = 115200, timeout_s: float = 0.5) -> None:
        self.configured_port = port
        self.baud = baud
        self.timeout_s = timeout_s
        self._ser: Any = None
        self.active_port: str | None = None

    def connect(self) -> bool:
        import serial

        candidates = discover_serial_ports() if self.configured_port.upper() == "AUTO" else [self.configured_port]
        for dev in candidates:
            try:
                self._ser = serial.Serial(dev, baudrate=self.baud, timeout=self.timeout_s)
                self.active_port = dev
                logger.info("Connected to ESP32 serial on %s @ %d", dev, self.baud)
                return True
            except Exception as exc:  # noqa: BLE001
                logger.debug("Serial connect failed on %s: %s", dev, exc)
        return False

    @property
    def connected(self) -> bool:
        return self._ser is not None and bool(getattr(self._ser, "is_open", False))

    def readline(self) -> bytes:
        if not self.connected:
            return b""
        try:
            return self._ser.readline()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Serial read error on %s: %s", self.active_port, exc)
            self.close()
            return b""

    def write(self, data: bytes) -> int:
        if not self.connected:
            return 0
        try:
            return int(self._ser.write(data))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Serial write error on %s: %s", self.active_port, exc)
            self.close()
            return 0

    def close(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:  # noqa: BLE001
                pass
            self._ser = None
            self.active_port = None


class CameraCaptureWorker:
    """Background worker that captures snapshots independently of telemetry ingestion."""

    def __init__(
        self,
        engine: AiravatEngine,
        camera: CameraClient,
        classifier: ElephantClassifier | None = None,
    ) -> None:
        self.engine = engine
        self.camera = camera
        self.classifier = classifier or DisabledClassifier()
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._running = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, name="airavat-camera-worker", daemon=True)
        self._thread.start()

    def enqueue(self, event_id: str) -> None:
        self._queue.put(event_id)

    def _run(self) -> None:
        while self._running:
            try:
                event_id = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if event_id is None:
                self._queue.task_done()
                break
            try:
                res = self.camera.capture_with_metadata(event_id)
                if res is not None:
                    self.engine.attach_image(
                        event_id,
                        res.image_ref,
                        evidence_hash=res.sha256,
                        captured_at=res.captured_at,
                    )
                    clf_res = self.classifier.classify(res.image_ref)
                    if clf_res.label not in ("disabled", "unavailable"):
                        self.engine.attach_classifier_advisory(
                            event_id,
                            {
                                "label": clf_res.label,
                                "confidence": clf_res.confidence,
                                "elephant_detected": clf_res.elephant_detected,
                                "model_version": clf_res.model_version,
                                "latency_ms": clf_res.latency_ms,
                                "advisory_only": True,
                            },
                        )
                else:
                    self.engine.attach_image(event_id, None)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Camera worker error for %s: %s", event_id, exc)
            finally:
                self._queue.task_done()

    def stop(self, timeout_s: float = 3.0) -> None:
        self._running = False
        self._queue.put(None)
        if self._thread is not None:
            self._thread.join(timeout=timeout_s)
            self._thread = None


class SerialBridge:
    """Reads ESP32 telemetry lines, drives AiravatEngine, and sends actuator commands."""

    def __init__(
        self,
        engine: AiravatEngine,
        transport: LineTransport,
        camera: CameraClient | None = None,
        recipient_number: str = "",
        async_camera_worker: CameraCaptureWorker | None = None,
    ) -> None:
        self.engine = engine
        self.transport = transport
        self.camera = camera
        self.recipient_number = recipient_number
        self.async_camera_worker = async_camera_worker
        self._last_sms_result: str | None = None
        self._last_sms_corr_id: str | None = None
        self._last_buzzer_sent: bool = False
        self.last_gsm_registered: bool | None = None
        self.last_gsm_csq: int | None = None
        self.malformed_line_count: int = 0

    def _send_cmd(self, cmd: str) -> None:
        self.transport.write((cmd + "\n").encode("utf-8"))

    def sync_buzzer(self) -> None:
        """Push buzzer state changes to the ESP32 controller."""
        self.engine.tick_buzzer()
        if self.engine.buzzer_active != self._last_buzzer_sent:
            self._last_buzzer_sent = self.engine.buzzer_active
            self._send_cmd("BUZZER:ON" if self.engine.buzzer_active else "BUZZER:OFF")

    def send_ping(self) -> None:
        self._send_cmd("PING")

    def process_line(self, raw_line: bytes | str) -> EventRecord | None:
        """Handle one line from ESP32 serial; returns newly created EventRecord if triggered."""
        text = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, bytes) else raw_line
        payload = parse_esp32_line(text)
        if payload is None:
            if text.strip():
                self.malformed_line_count += 1
            return None

        if "sms_result" in payload:
            self._last_sms_result = str(payload["sms_result"])
            self._last_sms_corr_id = str(payload["corr_id"]) if "corr_id" in payload else None
            if isinstance(payload.get("csq"), int):
                self.last_gsm_csq = payload["csq"]
            if isinstance(payload.get("creg"), int):
                self.last_gsm_registered = payload["creg"] == 1
            return None

        if payload.get("status") in ("boot", "pong"):
            self.engine.record_heartbeat(
                seq=payload.get("seq") if isinstance(payload.get("seq"), int) else None,
                boot_id=str(payload["boot_id"]) if isinstance(payload.get("boot_id"), str) else None,
                firmware_version=str(payload["fw"]) if isinstance(payload.get("fw"), str) else None,
            )
            return None

        if "pir" not in payload:
            return None

        try:
            reading = to_sensor_reading(payload)
        except TelemetryValidationError as exc:
            self.malformed_line_count += 1
            logger.warning("Rejected malformed telemetry packet: %s", exc)
            return None

        if isinstance(payload.get("gsm_reg"), bool):
            self.last_gsm_registered = payload["gsm_reg"]
        if isinstance(payload.get("gsm_csq"), int):
            self.last_gsm_csq = payload["gsm_csq"]

        event = self.engine.process_reading(reading)
        if event is not None:
            if self.async_camera_worker is not None:
                self.async_camera_worker.enqueue(event.event_id)
            elif self.camera is not None:
                if hasattr(self.camera, "capture_with_metadata"):
                    res = self.camera.capture_with_metadata(event.event_id)
                    if res is not None:
                        event = self.engine.attach_image(
                            event.event_id,
                            res.image_ref,
                            evidence_hash=res.sha256,
                            captured_at=res.captured_at,
                        )
                    else:
                        event = self.engine.attach_image(event.event_id, None)
                else:
                    img_ref = self.camera.capture(event.event_id)
                    event = self.engine.attach_image(event.event_id, img_ref)
        self.sync_buzzer()
        return event

    def flush_alerts(self, test_mode: bool = True, now: float | None = None) -> list[EventRecord]:
        """Dispatch pending SMS alerts through the ESP32 SIM800L command channel."""
        if not self.recipient_number:
            return []

        def _send(msg: str) -> str:
            self._last_sms_result = None
            self._send_cmd(f"SMS:{self.recipient_number}:{msg}")
            for _ in range(15):
                line = self.transport.readline()
                if not line:
                    break
                self.process_line(line)
                if self._last_sms_result is not None:
                    return self._last_sms_result
            return "AMBIGUOUS"

        updated = self.engine.send_pending_alerts(_send, test_mode=test_mode, now=now)
        self.sync_buzzer()
        return updated
