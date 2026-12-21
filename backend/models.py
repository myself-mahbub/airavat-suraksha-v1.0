"""Data models matching the AIRAVAT-SURAKSHA event, telemetry, and alert contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class VerificationStatus(str, Enum):
    SUSPECTED = "SUSPECTED"
    REVIEW_PENDING = "REVIEW_PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    UNVERIFIED = "UNVERIFIED"


TERMINAL_VERIFICATION_STATUSES = frozenset({
    VerificationStatus.VERIFIED,
    VerificationStatus.REJECTED,
    VerificationStatus.UNVERIFIED,
})


class SmsStatus(str, Enum):
    NONE = "NONE"
    QUEUED = "QUEUED"
    SENDING = "SENDING"
    SUBMITTED = "SUBMITTED"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    EXPIRED = "EXPIRED"


@dataclass(slots=True)
class SensorReading:
    """Single sample batch from the ESP32 controller."""

    pir: bool = False
    vib_pulses: int = 0
    accel: tuple[float, float, float] | None = None
    imu_peak_residual: float | None = None
    imu_rms_residual: float | None = None
    tof_mm: int | None = None
    tof_valid: bool = False
    gps_fix: tuple[float, float] | None = None
    gps_age_ms: int | None = None
    battery_v: float | None = None
    timestamp: float | None = None
    seq: int | None = None
    boot_id: str | None = None
    firmware_version: str | None = None
    sensor_health: dict[str, bool] | None = None


@dataclass(slots=True)
class EventRecord:
    """Persistent event record for detection, verification, and alerting."""

    event_id: str
    node_id: str
    observed_at: float
    time_quality: str
    sensor_summary: dict[str, Any] = field(default_factory=dict)
    image_ref: str | None = None
    verification_status: VerificationStatus = VerificationStatus.SUSPECTED
    verifier_id: str | None = None
    model_version: str | None = None
    location: tuple[float, float] | None = None
    location_source: str = "UNKNOWN"
    sms_status: SmsStatus = SmsStatus.NONE
    sms_attempts: int = 0
    battery_state: str = "UNKNOWN"
    firmware_version: str = "0.2.0"
    closed: bool = False
    review_deadline: float | None = None
    verified_at: float | None = None
    alerted_at: float | None = None
    closed_at: float | None = None
    evidence_hash: str | None = None
    captured_at: float | None = None
    priority: str = "NORMAL"
    verification_method: str | None = None
    is_simulation: bool = False
    incident_count: int = 1
    last_seen_at: float | None = None
    classifier_advisory: dict[str, Any] | None = None


@dataclass(slots=True)
class AuditEntry:
    """Immutable audit record for an event state transition."""

    event_id: str
    timestamp: float
    from_status: str | None
    to_status: str
    actor: str
    reason: str
    details: dict[str, Any] = field(default_factory=dict)
    id: int | None = None


@dataclass(slots=True)
class AlertRecord:
    """Persistent outgoing SMS alert record for crash-safe dispatch."""

    alert_id: str
    event_id: str
    recipient: str
    message: str
    status: SmsStatus = SmsStatus.QUEUED
    attempts: int = 0
    next_retry_at: float = 0.0
    expires_at: float | None = None
    correlation_id: str | None = None
    created_at: float = 0.0
    updated_at: float = 0.0
    last_error: str | None = None
