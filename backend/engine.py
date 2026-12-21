"""Event detection, strict verification state machine, alert queue, and safety controls."""

from __future__ import annotations

import math
import time
import uuid
from dataclasses import dataclass
from typing import Callable

from models import (
    TERMINAL_VERIFICATION_STATUSES,
    AlertRecord,
    AuditEntry,
    EventRecord,
    SensorReading,
    SmsStatus,
    VerificationStatus,
)
from database import EventStorage


class InvalidTransitionError(ValueError):
    """Raised when an event state transition violates lifecycle rules."""


@dataclass(slots=True)
class EngineConfig:
    node_id: str = "N01"
    site_label: str = "approved-site-01"
    firmware_version: str = "0.2.0"
    surveyed_location: tuple[float, float] | None = None
    vib_threshold: int = 3
    imu_residual_threshold: float = 1.5
    tof_max_mm: int = 3500
    cooldown_s: float = 30.0
    review_timeout_s: float = 120.0
    max_sms_retries: int = 3
    sms_backoff_base_s: float = 0.0
    sms_expiry_s: float | None = None
    buzzer_policy_approved: bool = False
    buzzer_duration_s: float = 5.0
    buzzer_max_duration_s: float = 10.0
    buzzer_cooldown_s: float = 30.0
    stale_alert_s: float = 120.0
    low_battery_v: float = 11.5
    is_simulation: bool = False


class AiravatEngine:
    """Coordinates sensor evaluation, strict event lifecycle, alerts, and persistence."""

    def __init__(self, config: EngineConfig | None = None, db_path: str = ":memory:") -> None:
        self.config = config or EngineConfig()
        self.storage = EventStorage(db_path=db_path)
        self._imu_baseline: float | None = None
        self._last_event_ts: float | None = self._load_float_state("last_event_ts")
        self._last_event_id: str | None = self.storage.get_state("last_event_id")
        self._event_seq: int = self.storage.count_events()
        self._last_battery_v: float | None = None
        self._last_battery_state: str = "UNKNOWN"
        self._degraded_sensors: set[str] = set()
        self.buzzer_active: bool = False
        self._buzzer_off_at: float | None = None
        self._last_buzzer_ended_at: float | None = None
        self._last_heartbeat_at: float | None = None
        self._last_seq: int | None = None
        self._boot_id: str | None = None

    def _load_float_state(self, key: str) -> float | None:
        raw = self.storage.get_state(key)
        if raw is None:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    def _imu_residual(self, accel: tuple[float, float, float] | None) -> float | None:
        if accel is None:
            return None
        mag = math.sqrt(accel[0] ** 2 + accel[1] ** 2 + accel[2] ** 2)
        if not math.isfinite(mag):
            return None
        if self._imu_baseline is None:
            self._imu_baseline = mag
            return 0.0
        residual = abs(mag - self._imu_baseline)
        if residual < self.config.imu_residual_threshold:
            self._imu_baseline = 0.9 * self._imu_baseline + 0.1 * mag
        return round(residual, 4)

    def _resolve_location(self, gps_fix: tuple[float, float] | None) -> tuple[tuple[float, float] | None, str]:
        if gps_fix is not None:
            lat, lon = gps_fix
            if math.isfinite(lat) and math.isfinite(lon) and -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
                return (lat, lon), "GPS"
        if self.config.surveyed_location is not None:
            return self.config.surveyed_location, "SURVEYED"
        return None, "UNKNOWN"

    def _battery_state(self, battery_v: float | None) -> str:
        if battery_v is None or not math.isfinite(battery_v) or battery_v <= 0.0:
            return "UNKNOWN"
        return "LOW" if battery_v < self.config.low_battery_v else "OK"

    def record_heartbeat(
        self,
        now: float | None = None,
        seq: int | None = None,
        boot_id: str | None = None,
        firmware_version: str | None = None,
    ) -> None:
        ts = now if now is not None else time.time()
        self._last_heartbeat_at = ts
        if seq is not None:
            self._last_seq = seq
        if boot_id:
            self._boot_id = boot_id
        if firmware_version:
            self.config.firmware_version = firmware_version

    def process_reading(self, reading: SensorReading) -> EventRecord | None:
        """Evaluate a sensor batch; return a new SUSPECTED event or None."""
        now = reading.timestamp if reading.timestamp is not None else time.time()
        time_quality = "SENSOR_TS" if reading.timestamp is not None else "HOST_CLOCK"
        self.record_heartbeat(
            now=now,
            seq=reading.seq,
            boot_id=reading.boot_id,
            firmware_version=reading.firmware_version,
        )

        # Invalid ToF readings must be ignored (stored as None, never 0).
        valid_tof = (
            reading.tof_mm
            if (reading.tof_valid and reading.tof_mm is not None and 0 < reading.tof_mm <= 6000)
            else None
        )
        imu_res = self._imu_residual(reading.accel)
        if reading.imu_peak_residual is not None and math.isfinite(reading.imu_peak_residual):
            imu_res = max(imu_res or 0.0, round(reading.imu_peak_residual, 4))

        self._last_battery_v = reading.battery_v
        self._last_battery_state = self._battery_state(reading.battery_v)
        self._update_sensor_health(reading, valid_tof)

        trigger_sources: list[str] = []
        if reading.pir:
            trigger_sources.append("pir")
        if reading.vib_pulses >= self.config.vib_threshold:
            trigger_sources.append("vibration")
        if imu_res is not None and imu_res >= self.config.imu_residual_threshold:
            trigger_sources.append("mpu6050")
        if valid_tof is not None and valid_tof <= self.config.tof_max_mm:
            trigger_sources.append("vl53l1x")

        if not trigger_sources:
            return None

        if self._last_event_ts is not None and (now - self._last_event_ts) < self.config.cooldown_s:
            # Merge into active incident if still open
            if self._last_event_id:
                active = self.storage.get_event(self._last_event_id)
                if active is not None and not active.closed:
                    active.incident_count += 1
                    active.last_seen_at = now
                    self.storage.save_event(active)
            return None

        self._last_event_ts = now
        self._event_seq += 1
        event_id = f"E{self._event_seq:04d}-{uuid.uuid4().hex[:6].upper()}"
        self._last_event_id = event_id
        self.storage.set_state("last_event_ts", str(now), now=now)
        self.storage.set_state("last_event_id", event_id, now=now)

        loc, loc_src = self._resolve_location(reading.gps_fix)
        priority = "HIGH" if len(trigger_sources) >= 2 else "NORMAL"
        event = EventRecord(
            event_id=event_id,
            node_id=self.config.node_id,
            observed_at=now,
            time_quality=time_quality,
            sensor_summary={
                "pir": reading.pir,
                "vib_pulses": reading.vib_pulses,
                "imu_residual": imu_res,
                "imu_rms_residual": reading.imu_rms_residual,
                "tof_mm": valid_tof,
                "trigger_sources": trigger_sources,
                "trigger_count": len(trigger_sources),
            },
            verification_status=VerificationStatus.SUSPECTED,
            location=loc,
            location_source=loc_src,
            battery_state=self._last_battery_state,
            firmware_version=self.config.firmware_version,
            review_deadline=now + self.config.review_timeout_s,
            priority=priority,
            is_simulation=self.config.is_simulation,
            incident_count=1,
            last_seen_at=now,
        )
        self.storage.save_event(event)
        self.storage.append_audit(
            AuditEntry(
                event_id=event.event_id,
                timestamp=now,
                from_status="MONITORING",
                to_status=VerificationStatus.SUSPECTED.value,
                actor="engine",
                reason="candidate_motion_detected",
                details={"trigger_sources": trigger_sources, "priority": priority},
            )
        )
        return event

    def attach_image(
        self,
        event_id: str,
        image_ref: str | None,
        evidence_hash: str | None = None,
        captured_at: float | None = None,
        now: float | None = None,
    ) -> EventRecord:
        """Attach captured image reference or mark UNVERIFIED if capture failed."""
        ev = self._require_event(event_id)
        ts = now if now is not None else time.time()
        if ev.verification_status in TERMINAL_VERIFICATION_STATUSES or ev.closed:
            raise InvalidTransitionError(
                f"Cannot attach image to terminal/closed event {event_id} ({ev.verification_status.value})"
            )
        prev = ev.verification_status.value
        if image_ref:
            ev.image_ref = image_ref
            ev.evidence_hash = evidence_hash
            ev.captured_at = captured_at if captured_at is not None else ts
            ev.verification_status = VerificationStatus.REVIEW_PENDING
            ev.review_deadline = ev.review_deadline or (ev.observed_at + self.config.review_timeout_s)
            reason = "image_captured"
        else:
            ev.verification_status = VerificationStatus.UNVERIFIED
            ev.closed = True
            ev.closed_at = ts
            reason = "camera_capture_failed"

        self.storage.save_event(ev)
        self.storage.append_audit(
            AuditEntry(
                event_id=ev.event_id,
                timestamp=ts,
                from_status=prev,
                to_status=ev.verification_status.value,
                actor="camera_bridge",
                reason=reason,
                details={"image_ref": image_ref, "evidence_hash": evidence_hash},
            )
        )
        return ev

    def attach_classifier_advisory(self, event_id: str, advisory: dict[str, object]) -> EventRecord:
        """Store non-binding local CV classifier advisory on an event."""
        ev = self._require_event(event_id)
        ev.classifier_advisory = dict(advisory)
        self.storage.save_event(ev)
        return ev

    def _can_activate_buzzer(self, ev: EventRecord, ts: float) -> bool:
        if self.config.is_simulation:
            return False
        if not self.config.buzzer_policy_approved:
            return False
        if (ts - ev.observed_at) > self.config.stale_alert_s:
            return False
        if self._last_battery_state == "LOW":
            return False
        if self.buzzer_active:
            # Never extend an already active buzzer indefinitely
            return False
        if self._last_buzzer_ended_at is not None and (ts - self._last_buzzer_ended_at) < self.config.buzzer_cooldown_s:
            return False
        return True

    def record_verification(
        self,
        event_id: str,
        confirmed: bool,
        verifier_id: str | None = None,
        model_version: str | None = None,
        now: float | None = None,
        verification_method: str | None = None,
        note: str | None = None,
        recipients: list[str] | None = None,
    ) -> EventRecord:
        """Record authorized human or validated model decision with strict lifecycle guards."""
        ev = self._require_event(event_id)
        ts = now if now is not None else time.time()
        actor = verifier_id or "authorized-reviewer"

        # Idempotency and terminal state protection
        if ev.verification_status in TERMINAL_VERIFICATION_STATUSES:
            if ev.verification_status == VerificationStatus.VERIFIED and confirmed:
                if ev.verifier_id == verifier_id or verifier_id is None:
                    return ev
                raise InvalidTransitionError(f"Event {event_id} already VERIFIED by {ev.verifier_id}")
            if ev.verification_status == VerificationStatus.REJECTED and not confirmed:
                if ev.verifier_id == verifier_id or verifier_id is None:
                    return ev
            raise InvalidTransitionError(
                f"Cannot transition terminal event {event_id} from {ev.verification_status.value}"
            )

        if confirmed and verification_method == "IMAGE_REVIEW" and not ev.image_ref:
            raise InvalidTransitionError(f"Event {event_id} has no image evidence for IMAGE_REVIEW")
        if confirmed and verification_method == "FIELD_OBSERVATION" and not note:
            raise InvalidTransitionError("FIELD_OBSERVATION verification requires an explicit observation note")

        prev = ev.verification_status.value
        ev.verifier_id = verifier_id
        ev.model_version = model_version
        ev.verified_at = ts
        ev.verification_method = verification_method or ("IMAGE_REVIEW" if ev.image_ref else "DIRECT_REVIEW")

        if confirmed:
            ev.verification_status = VerificationStatus.VERIFIED
            ev.sms_status = SmsStatus.QUEUED
            target_recipients = recipients if recipients else ["DEFAULT"]
            msg = self.format_sms(ev, test_mode=True)
            for idx, rec in enumerate(target_recipients):
                alert = AlertRecord(
                    alert_id=f"ALT-{ev.event_id}-{idx}",
                    event_id=ev.event_id,
                    recipient=rec,
                    message=msg,
                    status=SmsStatus.QUEUED,
                    attempts=0,
                    next_retry_at=ts,
                    expires_at=(ts + self.config.sms_expiry_s) if self.config.sms_expiry_s is not None else None,
                    created_at=ts,
                    updated_at=ts,
                )
                self.storage.upsert_alert(alert)

            if self._can_activate_buzzer(ev, ts):
                dur = min(self.config.buzzer_duration_s, self.config.buzzer_max_duration_s)
                self.buzzer_active = True
                self._buzzer_off_at = ts + dur
        else:
            ev.verification_status = VerificationStatus.REJECTED
            ev.closed = True
            ev.closed_at = ts

        self.storage.save_event(ev)
        self.storage.append_audit(
            AuditEntry(
                event_id=ev.event_id,
                timestamp=ts,
                from_status=prev,
                to_status=ev.verification_status.value,
                actor=actor,
                reason="confirmed_elephant" if confirmed else "rejected_non_elephant",
                details={"method": ev.verification_method, "note": note or ""},
            )
        )
        return ev

    def expire_review(self, event_id: str, now: float | None = None) -> EventRecord:
        """Mark an unreviewed event UNVERIFIED when review times out."""
        ev = self._require_event(event_id)
        ts = now if now is not None else time.time()
        if ev.verification_status in (VerificationStatus.SUSPECTED, VerificationStatus.REVIEW_PENDING):
            prev = ev.verification_status.value
            ev.verification_status = VerificationStatus.UNVERIFIED
            ev.closed = True
            ev.closed_at = ts
            self.storage.save_event(ev)
            self.storage.append_audit(
                AuditEntry(
                    event_id=ev.event_id,
                    timestamp=ts,
                    from_status=prev,
                    to_status=VerificationStatus.UNVERIFIED.value,
                    actor="system",
                    reason="review_timeout",
                    details={},
                )
            )
        return ev

    def process_review_timeouts(self, now: float | None = None) -> list[EventRecord]:
        """Automatically expire SUSPECTED/REVIEW_PENDING events past their review deadline."""
        ts = now if now is not None else time.time()
        expired: list[EventRecord] = []
        for status in (VerificationStatus.SUSPECTED, VerificationStatus.REVIEW_PENDING):
            for ev in self.storage.list_events(status=status):
                if ev.review_deadline is not None and ts >= ev.review_deadline:
                    expired.append(self.expire_review(ev.event_id, now=ts))
        return expired

    def format_sms(self, ev: EventRecord, test_mode: bool = True) -> str:
        """Format concise alert SMS matching README policy."""
        prefix = "TEST " if test_mode else ""
        if test_mode or ev.location is None:
            loc_text = self.config.site_label if ev.location_source != "UNKNOWN" else "location unknown"
        else:
            loc_text = f"{ev.location[0]:.5f},{ev.location[1]:.5f} ({ev.location_source})"
        status = ev.verification_status.value.lower()
        return f"{prefix}AIRAVAT {ev.node_id} {ev.event_id}: elephant {status}. Node: {loc_text}."

    def send_pending_alerts(
        self,
        sender: Callable[[str], str],
        test_mode: bool = True,
        now: float | None = None,
    ) -> list[EventRecord]:
        """Process QUEUED/FAILED SMS atomically with SENDING persistence and bounded retries."""
        ts = now if now is not None else time.time()
        due_alerts = self.storage.claim_due_alerts(ts)
        updated: list[EventRecord] = []
        seen_events: set[str] = set()

        for alert in due_alerts:
            ev = self.storage.get_event(alert.event_id)
            if ev is None:
                continue
            msg = self.format_sms(ev, test_mode=test_mode)
            alert.message = msg
            alert.correlation_id = f"{ev.event_id}-{alert.attempts}"
            ev.sms_attempts = alert.attempts

            outcome = sender(msg)
            if outcome == "SUBMITTED":
                alert.status = SmsStatus.SUBMITTED
                ev.sms_status = SmsStatus.SUBMITTED
                ev.alerted_at = ts
                ev.closed = True
                ev.closed_at = ts
            elif outcome == "DELIVERED":
                alert.status = SmsStatus.DELIVERED
                ev.sms_status = SmsStatus.DELIVERED
                ev.alerted_at = ts
                ev.closed = True
                ev.closed_at = ts
            elif outcome == "AMBIGUOUS":
                # Do not blindly resend after an ambiguous timeout.
                alert.status = SmsStatus.UNKNOWN
                alert.last_error = "ambiguous_timeout"
                ev.sms_status = SmsStatus.UNKNOWN
                ev.closed = True
                ev.closed_at = ts
            else:
                alert.status = SmsStatus.FAILED
                alert.last_error = f"send_failed_attempt_{alert.attempts}"
                alert.next_retry_at = ts + (self.config.sms_backoff_base_s * (2 ** (alert.attempts - 1)))
                ev.sms_status = SmsStatus.FAILED
                if alert.attempts >= self.config.max_sms_retries:
                    ev.closed = True
                    ev.closed_at = ts

            alert.updated_at = ts
            self.storage.upsert_alert(alert)
            self.storage.save_event(ev)
            if ev.event_id not in seen_events:
                seen_events.add(ev.event_id)
                updated.append(ev)

        return updated

    def tick_buzzer(self, now: float | None = None) -> bool:
        """Turn off buzzer once its timer expires; returns current buzzer state."""
        ts = now if now is not None else time.time()
        if self.buzzer_active and self._buzzer_off_at is not None and ts >= self._buzzer_off_at:
            self.buzzer_active = False
            self._buzzer_off_at = None
            self._last_buzzer_ended_at = ts
        return self.buzzer_active

    def _update_sensor_health(self, reading: SensorReading, valid_tof: int | None) -> None:
        degraded: set[str] = set()
        if reading.accel is None:
            degraded.add("mpu6050")
        if not reading.tof_valid or valid_tof is None:
            degraded.add("vl53l1x")
        if reading.gps_fix is None:
            degraded.add("gps")
        if reading.sensor_health:
            for k, ok in reading.sensor_health.items():
                if not ok:
                    degraded.add(k)
        self._degraded_sensors = degraded

    def get_event(self, event_id: str) -> EventRecord | None:
        return self.storage.get_event(event_id)

    def list_events(self, status: VerificationStatus | None = None, **kwargs: object) -> list[EventRecord]:
        return self.storage.list_events(status=status, **kwargs)  # type: ignore[arg-type]

    def get_audit_history(self, event_id: str) -> list[AuditEntry]:
        return self.storage.get_audit_history(event_id)

    def recover_on_boot(self, now: float | None = None) -> int:
        """Reset buzzer to safe off, convert interrupted SENDING alerts to UNKNOWN, return pending SMS count."""
        ts = now if now is not None else time.time()
        self.buzzer_active = False
        self._buzzer_off_at = None
        recovered_sending = self.storage.recover_inflight_alerts(now=ts)
        if recovered_sending:
            for ev in self.storage.list_events():
                if ev.sms_status == SmsStatus.SENDING:
                    ev.sms_status = SmsStatus.UNKNOWN
                    ev.closed = True
                    ev.closed_at = ts
                    self.storage.save_event(ev)

        pending = sum(
            1 for a in self.storage.list_alerts() if a.status in (SmsStatus.QUEUED, SmsStatus.FAILED)
        )
        return pending

    def get_health(self) -> dict[str, object]:
        """Return node operational health and queue counts."""
        events = self.storage.list_events()
        pending_review = sum(
            1 for e in events if e.verification_status in (VerificationStatus.SUSPECTED, VerificationStatus.REVIEW_PENDING)
        )
        alerts = self.storage.list_alerts()
        pending_sms = sum(1 for a in alerts if a.status in (SmsStatus.QUEUED, SmsStatus.FAILED))
        return {
            "node_id": self.config.node_id,
            "site_label": self.config.site_label,
            "firmware_version": self.config.firmware_version,
            "mode": "simulation" if self.config.is_simulation else "hardware",
            "buzzer_active": self.buzzer_active,
            "buzzer_policy_approved": self.config.buzzer_policy_approved,
            "battery_v": self._last_battery_v,
            "battery_state": self._last_battery_state,
            "degraded_sensors": sorted(self._degraded_sensors),
            "last_heartbeat_at": self._last_heartbeat_at,
            "last_seq": self._last_seq,
            "boot_id": self._boot_id,
            "total_events": len(events),
            "pending_review": pending_review,
            "pending_sms": pending_sms,
        }

    def _require_event(self, event_id: str) -> EventRecord:
        ev = self.storage.get_event(event_id)
        if ev is None:
            raise KeyError(f"Unknown event_id: {event_id}")
        return ev

    def close(self) -> None:
        self.storage.close()
