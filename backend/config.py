"""Typed configuration loader and validator for AIRAVAT-SURAKSHA."""

from __future__ import annotations

import json
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from security import is_placeholder_secret


class ConfigError(ValueError):
    """Raised when configuration is missing, malformed, or unsafe."""


@dataclass(slots=True)
class SerialConfig:
    port: str = "AUTO"  # "AUTO", "COM3" (Windows), "/dev/ttyUSB0" (Linux), etc.
    baud: int = 115200
    auto_discover: bool = True
    reconnect_interval_s: float = 3.0
    read_timeout_s: float = 0.5


@dataclass(slots=True)
class CameraConfig:
    base_url: str = "http://192.168.4.1"
    auth_token: str = "REPLACE_WITH_LOCAL_TOKEN"
    timeout_s: float = 5.0
    max_retries: int = 2
    max_bytes: int = 2 * 1024 * 1024  # 2 MiB
    captures_dir: str = "captures"
    retention_days: int = 14


@dataclass(slots=True)
class ServerConfig:
    host: str = "127.0.0.1"
    port: int = 8080
    auth_token: str = "REPLACE_WITH_REVIEW_TOKEN"
    session_secret: str = ""
    rate_limit_per_min: int = 30
    max_body_bytes: int = 64 * 1024


@dataclass(slots=True)
class AlertsConfig:
    authorized_recipients: list[str] = field(default_factory=list)
    max_sms_retries: int = 3
    sms_backoff_base_s: float = 15.0
    sms_expiry_s: float = 900.0
    stale_alert_s: float = 120.0
    test_mode: bool = True


@dataclass(slots=True)
class BuzzerConfig:
    policy_approved: bool = False
    duration_s: float = 5.0
    max_duration_s: float = 10.0
    cooldown_s: float = 30.0
    low_battery_interlock_v: float = 11.5


@dataclass(slots=True)
class DetectionConfig:
    vib_threshold: int = 3
    imu_residual_threshold: float = 1.5
    tof_max_mm: int = 3500
    cooldown_s: float = 30.0
    review_timeout_s: float = 120.0
    low_battery_v: float = 11.5
    heartbeat_timeout_s: float = 15.0


@dataclass(slots=True)
class DatabaseConfig:
    path: str = "backend/data/airavat.db"
    backup_dir: str = "backups"
    retention_days: int = 90


@dataclass(slots=True)
class ClassifierConfig:
    enabled: bool = False
    backend: str = "none"  # "none" | "torchvision_ssd" | "onnx"
    model_path: str = ""
    confidence_threshold: float = 0.65


@dataclass(slots=True)
class LoggingConfig:
    level: str = "INFO"
    file: str = "airavat.log"


@dataclass(slots=True)
class AppConfig:
    mode: str = "simulation"  # "simulation" | "hardware"
    node_id: str = "N01"
    site_label: str = "approved-site-01"
    firmware_version: str = "0.2.0"
    surveyed_location: tuple[float, float] | None = None
    serial: SerialConfig = field(default_factory=SerialConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    alerts: AlertsConfig = field(default_factory=AlertsConfig)
    buzzer: BuzzerConfig = field(default_factory=BuzzerConfig)
    detection: DetectionConfig = field(default_factory=DetectionConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    classifier: ClassifierConfig = field(default_factory=ClassifierConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)


def _as_float_pair(val: Any, name: str) -> tuple[float, float] | None:
    if val is None:
        return None
    if not isinstance(val, (list, tuple)) or len(val) != 2:
        raise ConfigError(f"{name} must be a [lat, lon] pair or null")
    lat, lon = val
    if isinstance(lat, bool) or isinstance(lon, bool) or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        raise ConfigError(f"{name} coordinates must be numbers")
    lat_f, lon_f = float(lat), float(lon)
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
        raise ConfigError(f"{name} coordinates out of range: ({lat_f}, {lon_f})")
    return (lat_f, lon_f)


def parse_config_dict(raw: dict[str, Any]) -> AppConfig:
    """Parse a flat or nested config dictionary into a typed AppConfig."""
    if not isinstance(raw, dict):
        raise ConfigError("Config root must be a JSON object")

    mode = str(raw.get("mode", "simulation")).strip().lower()
    node_id = str(raw.get("node_id", "N01")).strip()
    site_label = str(raw.get("site_label", "approved-site-01")).strip()
    firmware_version = str(raw.get("firmware_version", "0.2.0")).strip()
    surveyed = _as_float_pair(raw.get("surveyed_location"), "surveyed_location")

    ser_raw = raw.get("serial", {}) if isinstance(raw.get("serial"), dict) else {}
    serial = SerialConfig(
        port=str(ser_raw.get("port", raw.get("serial_port", "AUTO"))),
        baud=int(ser_raw.get("baud", 115200)),
        auto_discover=bool(ser_raw.get("auto_discover", True)),
        reconnect_interval_s=float(ser_raw.get("reconnect_interval_s", 3.0)),
        read_timeout_s=float(ser_raw.get("read_timeout_s", 0.5)),
    )

    cam_raw = raw.get("camera", {}) if isinstance(raw.get("camera"), dict) else {}
    camera = CameraConfig(
        base_url=str(cam_raw.get("base_url", raw.get("camera_base_url", "http://192.168.4.1"))),
        auth_token=str(cam_raw.get("auth_token", raw.get("camera_auth_token", "REPLACE_WITH_LOCAL_TOKEN"))),
        timeout_s=float(cam_raw.get("timeout_s", 5.0)),
        max_retries=int(cam_raw.get("max_retries", 2)),
        max_bytes=int(cam_raw.get("max_bytes", 2 * 1024 * 1024)),
        captures_dir=str(cam_raw.get("captures_dir", "captures")),
        retention_days=int(cam_raw.get("retention_days", 14)),
    )

    srv_raw = raw.get("server", {}) if isinstance(raw.get("server"), dict) else {}
    session_secret = str(srv_raw.get("session_secret", "")) or secrets.token_hex(32)
    server = ServerConfig(
        host=str(srv_raw.get("host", "127.0.0.1")),
        port=int(srv_raw.get("port", 8080)),
        auth_token=str(srv_raw.get("auth_token", raw.get("review_server_token", "REPLACE_WITH_REVIEW_TOKEN"))),
        session_secret=session_secret,
        rate_limit_per_min=int(srv_raw.get("rate_limit_per_min", 30)),
        max_body_bytes=int(srv_raw.get("max_body_bytes", 64 * 1024)),
    )

    al_raw = raw.get("alerts", {}) if isinstance(raw.get("alerts"), dict) else {}
    rec_list = al_raw.get("authorized_recipients")
    if rec_list is None:
        single = raw.get("authorized_sms_recipient")
        rec_list = [str(single)] if single else []
    alerts = AlertsConfig(
        authorized_recipients=[str(r).strip() for r in rec_list if str(r).strip()],
        max_sms_retries=int(al_raw.get("max_sms_retries", 3)),
        sms_backoff_base_s=float(al_raw.get("sms_backoff_base_s", 15.0)),
        sms_expiry_s=float(al_raw.get("sms_expiry_s", 900.0)),
        stale_alert_s=float(al_raw.get("stale_alert_s", 120.0)),
        test_mode=bool(al_raw.get("test_mode", True)),
    )

    buz_raw = raw.get("buzzer", {}) if isinstance(raw.get("buzzer"), dict) else {}
    buzzer = BuzzerConfig(
        policy_approved=bool(buz_raw.get("policy_approved", raw.get("buzzer_policy_approved", False))),
        duration_s=float(buz_raw.get("duration_s", 5.0)),
        max_duration_s=float(buz_raw.get("max_duration_s", 10.0)),
        cooldown_s=float(buz_raw.get("cooldown_s", 30.0)),
        low_battery_interlock_v=float(buz_raw.get("low_battery_interlock_v", 11.5)),
    )

    det_raw = raw.get("detection", {}) if isinstance(raw.get("detection"), dict) else {}
    detection = DetectionConfig(
        vib_threshold=int(det_raw.get("vib_threshold", 3)),
        imu_residual_threshold=float(det_raw.get("imu_residual_threshold", 1.5)),
        tof_max_mm=int(det_raw.get("tof_max_mm", 3500)),
        cooldown_s=float(det_raw.get("cooldown_s", 30.0)),
        review_timeout_s=float(det_raw.get("review_timeout_s", 120.0)),
        low_battery_v=float(det_raw.get("low_battery_v", 11.5)),
        heartbeat_timeout_s=float(det_raw.get("heartbeat_timeout_s", 15.0)),
    )

    db_raw = raw.get("database", {}) if isinstance(raw.get("database"), dict) else {}
    database = DatabaseConfig(
        path=str(db_raw.get("path", "backend/data/airavat.db")),
        backup_dir=str(db_raw.get("backup_dir", "backups")),
        retention_days=int(db_raw.get("retention_days", 90)),
    )

    clf_raw = raw.get("classifier", {}) if isinstance(raw.get("classifier"), dict) else {}
    classifier = ClassifierConfig(
        enabled=bool(clf_raw.get("enabled", False)),
        backend=str(clf_raw.get("backend", "none")),
        model_path=str(clf_raw.get("model_path", "")),
        confidence_threshold=float(clf_raw.get("confidence_threshold", 0.65)),
    )

    log_raw = raw.get("logging", {}) if isinstance(raw.get("logging"), dict) else {}
    logging_cfg = LoggingConfig(
        level=str(log_raw.get("level", "INFO")).upper(),
        file=str(log_raw.get("file", "airavat.log")),
    )

    cfg = AppConfig(
        mode=mode,
        node_id=node_id,
        site_label=site_label,
        firmware_version=firmware_version,
        surveyed_location=surveyed,
        serial=serial,
        camera=camera,
        server=server,
        alerts=alerts,
        buzzer=buzzer,
        detection=detection,
        database=database,
        classifier=classifier,
        logging=logging_cfg,
    )
    validate_config(cfg)
    return cfg


def validate_config(cfg: AppConfig) -> None:
    """Validate configuration invariants and safety rules."""
    if cfg.mode not in ("simulation", "hardware"):
        raise ConfigError(f"mode must be 'simulation' or 'hardware', got {cfg.mode!r}")
    if not cfg.node_id:
        raise ConfigError("node_id must not be empty")
    if cfg.serial.baud <= 0:
        raise ConfigError("serial.baud must be positive")
    if cfg.camera.timeout_s <= 0 or cfg.camera.max_retries < 0:
        raise ConfigError("camera timeout_s must be > 0 and max_retries >= 0")
    if cfg.camera.max_bytes <= 0:
        raise ConfigError("camera.max_bytes must be positive")
    if not (0 <= cfg.server.port <= 65535):
        raise ConfigError(f"server.port out of range: {cfg.server.port}")
    if cfg.detection.vib_threshold < 1 or cfg.detection.imu_residual_threshold <= 0:
        raise ConfigError("detection thresholds must be positive")
    if not (100 <= cfg.detection.tof_max_mm <= 6000):
        raise ConfigError("detection.tof_max_mm must be between 100 and 6000")
    if cfg.detection.review_timeout_s <= 0 or cfg.detection.cooldown_s < 0:
        raise ConfigError("review_timeout_s must be > 0 and cooldown_s >= 0")
    if cfg.buzzer.duration_s <= 0 or cfg.buzzer.duration_s > cfg.buzzer.max_duration_s:
        raise ConfigError("buzzer.duration_s must be > 0 and <= buzzer.max_duration_s")
    if cfg.buzzer.max_duration_s > 15.0:
        raise ConfigError("buzzer.max_duration_s cannot exceed 15.0 s for safety")

    if cfg.mode == "hardware":
        if is_placeholder_secret(cfg.server.auth_token):
            raise ConfigError("hardware mode requires a non-default server.auth_token (>= 12 chars)")
        if is_placeholder_secret(cfg.camera.auth_token):
            raise ConfigError("hardware mode requires a non-default camera.auth_token (>= 12 chars)")
        if not cfg.camera.base_url.startswith(("http://", "https://")):
            raise ConfigError("camera.base_url must be an http:// or https:// URL")
        for rec in cfg.alerts.authorized_recipients:
            if rec == "+910000000000":
                raise ConfigError("hardware mode rejects placeholder recipient +910000000000")
    else:
        # Simulation mode never activates physical outputs
        cfg.buzzer.policy_approved = False


def load_config(path: str | Path) -> AppConfig:
    """Load and validate configuration from a JSON file."""
    p = Path(path)
    if not p.is_file():
        raise ConfigError(f"Configuration file not found: {p}")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in config file {p}: {exc}") from exc
    return parse_config_dict(raw)
