"""Thread-safe SQLite persistence, schema migrations, audit log, and backup/restore."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from models import AlertRecord, AuditEntry, EventRecord, SmsStatus, VerificationStatus

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

_EXTRA_EVENT_COLUMNS: list[tuple[str, str]] = [
    ("review_deadline", "REAL"),
    ("verified_at", "REAL"),
    ("alerted_at", "REAL"),
    ("closed_at", "REAL"),
    ("evidence_hash", "TEXT"),
    ("captured_at", "REAL"),
    ("priority", "TEXT NOT NULL DEFAULT 'NORMAL'"),
    ("verification_method", "TEXT"),
    ("is_simulation", "INTEGER NOT NULL DEFAULT 0"),
    ("incident_count", "INTEGER NOT NULL DEFAULT 1"),
    ("last_seen_at", "REAL"),
    ("classifier_advisory", "TEXT"),
]


class EventStorage:
    """Owns the SQLite connection, migrations, transactions, and backup/restore."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self._configure_pragmas()
        self._apply_migrations()

    def _configure_pragmas(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._conn.execute("PRAGMA busy_timeout = 5000")
            if self.db_path != ":memory:":
                self._conn.execute("PRAGMA journal_mode = WAL")
                self._conn.execute("PRAGMA synchronous = NORMAL")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def _apply_migrations(self) -> None:
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at REAL NOT NULL)"
            )
            applied = {
                row[0] for row in self._conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            if MIGRATIONS_DIR.is_dir():
                sql_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
                for sql_file in sql_files:
                    if sql_file.name not in applied:
                        script = sql_file.read_text(encoding="utf-8")
                        self._conn.executescript(script)
                        self._conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                            (sql_file.name, time.time()),
                        )

            # Ensure legacy databases created before migrations get new columns cleanly
            existing_cols = {
                row[1] for row in self._conn.execute("PRAGMA table_info(events)").fetchall()
            }
            for col_name, col_def in _EXTRA_EVENT_COLUMNS:
                if col_name not in existing_cols:
                    self._conn.execute(f"ALTER TABLE events ADD COLUMN {col_name} {col_def}")

    def save_event(self, ev: EventRecord) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO events (
                    event_id, node_id, observed_at, time_quality, sensor_summary, image_ref,
                    verification_status, verifier_id, model_version, location, location_source,
                    sms_status, sms_attempts, battery_state, firmware_version, closed,
                    review_deadline, verified_at, alerted_at, closed_at, evidence_hash,
                    captured_at, priority, verification_method, is_simulation, incident_count,
                    last_seen_at, classifier_advisory
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    sensor_summary=excluded.sensor_summary,
                    image_ref=excluded.image_ref,
                    verification_status=excluded.verification_status,
                    verifier_id=excluded.verifier_id,
                    model_version=excluded.model_version,
                    location=excluded.location,
                    location_source=excluded.location_source,
                    sms_status=excluded.sms_status,
                    sms_attempts=excluded.sms_attempts,
                    battery_state=excluded.battery_state,
                    closed=excluded.closed,
                    review_deadline=excluded.review_deadline,
                    verified_at=excluded.verified_at,
                    alerted_at=excluded.alerted_at,
                    closed_at=excluded.closed_at,
                    evidence_hash=excluded.evidence_hash,
                    captured_at=excluded.captured_at,
                    priority=excluded.priority,
                    verification_method=excluded.verification_method,
                    incident_count=excluded.incident_count,
                    last_seen_at=excluded.last_seen_at,
                    classifier_advisory=excluded.classifier_advisory
                """,
                (
                    ev.event_id,
                    ev.node_id,
                    ev.observed_at,
                    ev.time_quality,
                    json.dumps(ev.sensor_summary),
                    ev.image_ref,
                    ev.verification_status.value,
                    ev.verifier_id,
                    ev.model_version,
                    json.dumps(list(ev.location)) if ev.location else None,
                    ev.location_source,
                    ev.sms_status.value,
                    ev.sms_attempts,
                    ev.battery_state,
                    ev.firmware_version,
                    int(ev.closed),
                    ev.review_deadline,
                    ev.verified_at,
                    ev.alerted_at,
                    ev.closed_at,
                    ev.evidence_hash,
                    ev.captured_at,
                    ev.priority,
                    ev.verification_method,
                    int(ev.is_simulation),
                    ev.incident_count,
                    ev.last_seen_at,
                    json.dumps(ev.classifier_advisory) if ev.classifier_advisory is not None else None,
                ),
            )

    def _row_to_event(self, row: tuple) -> EventRecord:
        loc = tuple(json.loads(row[9])) if row[9] else None
        advisory = json.loads(row[27]) if row[27] else None
        return EventRecord(
            event_id=row[0],
            node_id=row[1],
            observed_at=row[2],
            time_quality=row[3],
            sensor_summary=json.loads(row[4]),
            image_ref=row[5],
            verification_status=VerificationStatus(row[6]),
            verifier_id=row[7],
            model_version=row[8],
            location=loc,  # type: ignore[arg-type]
            location_source=row[10],
            sms_status=SmsStatus(row[11]),
            sms_attempts=row[12],
            battery_state=row[13],
            firmware_version=row[14],
            closed=bool(row[15]),
            review_deadline=row[16],
            verified_at=row[17],
            alerted_at=row[18],
            closed_at=row[19],
            evidence_hash=row[20],
            captured_at=row[21],
            priority=row[22] or "NORMAL",
            verification_method=row[23],
            is_simulation=bool(row[24]),
            incident_count=int(row[25] or 1),
            last_seen_at=row[26],
            classifier_advisory=advisory,
        )

    _EVENT_COLS = (
        "event_id, node_id, observed_at, time_quality, sensor_summary, image_ref, "
        "verification_status, verifier_id, model_version, location, location_source, "
        "sms_status, sms_attempts, battery_state, firmware_version, closed, "
        "review_deadline, verified_at, alerted_at, closed_at, evidence_hash, "
        "captured_at, priority, verification_method, is_simulation, incident_count, "
        "last_seen_at, classifier_advisory"
    )

    def get_event(self, event_id: str) -> EventRecord | None:
        with self._lock:
            row = self._conn.execute(
                f"SELECT {self._EVENT_COLS} FROM events WHERE event_id = ?", (event_id,)
            ).fetchone()
            return self._row_to_event(row) if row else None

    def list_events(
        self,
        status: VerificationStatus | None = None,
        sms_status: SmsStatus | None = None,
        search: str | None = None,
        since: float | None = None,
        until: float | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[EventRecord]:
        clauses: list[str] = []
        params: list[object] = []
        if status is not None:
            clauses.append("verification_status = ?")
            params.append(status.value)
        if sms_status is not None:
            clauses.append("sms_status = ?")
            params.append(sms_status.value)
        if search:
            clauses.append("(event_id LIKE ? OR node_id LIKE ? OR verifier_id LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])
        if since is not None:
            clauses.append("observed_at >= ?")
            params.append(since)
        if until is not None:
            clauses.append("observed_at <= ?")
            params.append(until)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT {self._EVENT_COLS} FROM events {where} ORDER BY observed_at DESC"
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([int(limit), int(offset)])

        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
            return [self._row_to_event(r) for r in rows]

    def count_events(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM events").fetchone()
            return int(row[0]) if row else 0

    def append_audit(self, entry: AuditEntry) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO event_audit (event_id, timestamp, from_status, to_status, actor, reason, details_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.event_id,
                    entry.timestamp,
                    entry.from_status,
                    entry.to_status,
                    entry.actor,
                    entry.reason,
                    json.dumps(entry.details),
                ),
            )

    def get_audit_history(self, event_id: str) -> list[AuditEntry]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, event_id, timestamp, from_status, to_status, actor, reason, details_json "
                "FROM event_audit WHERE event_id = ? ORDER BY id ASC",
                (event_id,),
            ).fetchall()
            return [
                AuditEntry(
                    id=r[0],
                    event_id=r[1],
                    timestamp=r[2],
                    from_status=r[3],
                    to_status=r[4],
                    actor=r[5],
                    reason=r[6],
                    details=json.loads(r[7]),
                )
                for r in rows
            ]

    def set_state(self, key: str, value: str, now: float | None = None) -> None:
        ts = now if now is not None else time.time()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO node_state (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                """,
                (key, value, ts),
            )

    def get_state(self, key: str) -> str | None:
        with self._lock:
            row = self._conn.execute("SELECT value FROM node_state WHERE key = ?", (key,)).fetchone()
            return str(row[0]) if row else None

    def upsert_alert(self, alert: AlertRecord) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO sms_alerts (
                    alert_id, event_id, recipient, message, status, attempts,
                    next_retry_at, expires_at, correlation_id, created_at, updated_at, last_error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(alert_id) DO UPDATE SET
                    status=excluded.status,
                    attempts=excluded.attempts,
                    next_retry_at=excluded.next_retry_at,
                    correlation_id=excluded.correlation_id,
                    updated_at=excluded.updated_at,
                    last_error=excluded.last_error
                """,
                (
                    alert.alert_id,
                    alert.event_id,
                    alert.recipient,
                    alert.message,
                    alert.status.value,
                    alert.attempts,
                    alert.next_retry_at,
                    alert.expires_at,
                    alert.correlation_id,
                    alert.created_at,
                    alert.updated_at,
                    alert.last_error,
                ),
            )

    def claim_due_alerts(self, now: float) -> list[AlertRecord]:
        """Atomically claim QUEUED/FAILED alerts due for dispatch by marking SENDING."""
        with self.transaction() as conn:
            rows = conn.execute(
                """
                SELECT alert_id, event_id, recipient, message, status, attempts,
                       next_retry_at, expires_at, correlation_id, created_at, updated_at, last_error
                FROM sms_alerts
                WHERE status IN (?, ?) AND next_retry_at <= ?
                ORDER BY created_at ASC
                """,
                (SmsStatus.QUEUED.value, SmsStatus.FAILED.value, now),
            ).fetchall()

            claimed: list[AlertRecord] = []
            for r in rows:
                alert = AlertRecord(
                    alert_id=r[0],
                    event_id=r[1],
                    recipient=r[2],
                    message=r[3],
                    status=SmsStatus(r[4]),
                    attempts=r[5],
                    next_retry_at=r[6],
                    expires_at=r[7],
                    correlation_id=r[8],
                    created_at=r[9],
                    updated_at=r[10],
                    last_error=r[11],
                )
                if alert.expires_at is not None and now > alert.expires_at:
                    conn.execute(
                        "UPDATE sms_alerts SET status = ?, updated_at = ?, last_error = ? WHERE alert_id = ?",
                        (SmsStatus.EXPIRED.value, now, "expired before send", alert.alert_id),
                    )
                    continue
                conn.execute(
                    "UPDATE sms_alerts SET status = ?, attempts = attempts + 1, updated_at = ? WHERE alert_id = ?",
                    (SmsStatus.SENDING.value, now, alert.alert_id),
                )
                alert.status = SmsStatus.SENDING
                alert.attempts += 1
                alert.updated_at = now
                claimed.append(alert)
            return claimed

    def list_alerts(self, event_id: str | None = None) -> list[AlertRecord]:
        with self._lock:
            if event_id:
                rows = self._conn.execute(
                    "SELECT alert_id, event_id, recipient, message, status, attempts, "
                    "next_retry_at, expires_at, correlation_id, created_at, updated_at, last_error "
                    "FROM sms_alerts WHERE event_id = ? ORDER BY created_at ASC",
                    (event_id,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT alert_id, event_id, recipient, message, status, attempts, "
                    "next_retry_at, expires_at, correlation_id, created_at, updated_at, last_error "
                    "FROM sms_alerts ORDER BY created_at DESC"
                ).fetchall()
            return [
                AlertRecord(
                    alert_id=r[0],
                    event_id=r[1],
                    recipient=r[2],
                    message=r[3],
                    status=SmsStatus(r[4]),
                    attempts=r[5],
                    next_retry_at=r[6],
                    expires_at=r[7],
                    correlation_id=r[8],
                    created_at=r[9],
                    updated_at=r[10],
                    last_error=r[11],
                )
                for r in rows
            ]

    def recover_inflight_alerts(self, now: float | None = None) -> int:
        """Convert any interrupted SENDING alerts from a prior crash to UNKNOWN (no blind resend)."""
        ts = now if now is not None else time.time()
        with self.transaction() as conn:
            cur = conn.execute(
                "UPDATE sms_alerts SET status = ?, updated_at = ?, last_error = ? WHERE status = ?",
                (SmsStatus.UNKNOWN.value, ts, "interrupted during SENDING on restart", SmsStatus.SENDING.value),
            )
            return cur.rowcount

    def record_health_sample(
        self,
        timestamp: float,
        node_id: str,
        healthy: bool,
        battery_v: float | None,
        battery_state: str,
        gsm_registered: bool | None = None,
        gsm_csq: int | None = None,
        camera_ok: bool | None = None,
        is_simulation: bool = False,
    ) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO node_health_samples (
                    timestamp, node_id, healthy, battery_v, battery_state,
                    gsm_registered, gsm_csq, camera_ok, is_simulation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp,
                    node_id,
                    int(healthy),
                    battery_v,
                    battery_state,
                    int(gsm_registered) if gsm_registered is not None else None,
                    gsm_csq,
                    int(camera_ok) if camera_ok is not None else None,
                    int(is_simulation),
                ),
            )

    def get_health_samples(self, limit: int = 100) -> list[dict[str, object]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT timestamp, node_id, healthy, battery_v, battery_state, gsm_registered, gsm_csq, camera_ok, is_simulation "
                "FROM node_health_samples ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [
                {
                    "timestamp": r[0],
                    "node_id": r[1],
                    "healthy": bool(r[2]),
                    "battery_v": r[3],
                    "battery_state": r[4],
                    "gsm_registered": bool(r[5]) if r[5] is not None else None,
                    "gsm_csq": r[6],
                    "camera_ok": bool(r[7]) if r[7] is not None else None,
                    "is_simulation": bool(r[8]),
                }
                for r in rows
            ]

    def integrity_check(self) -> tuple[bool, str]:
        with self._lock:
            row = self._conn.execute("PRAGMA integrity_check").fetchone()
            msg = str(row[0]) if row else "unknown"
            return (msg.lower() == "ok", msg)

    def backup(self, dest_path: str | Path) -> Path:
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            dst_conn = sqlite3.connect(str(dest))
            try:
                self._conn.backup(dst_conn)
            finally:
                dst_conn.close()
        return dest

    @staticmethod
    def restore(src_path: str | Path, dest_path: str | Path) -> None:
        src = Path(src_path)
        if not src.is_file():
            raise FileNotFoundError(f"Backup file not found: {src}")
        src_conn = sqlite3.connect(str(src))
        try:
            row = src_conn.execute("PRAGMA integrity_check").fetchone()
            if not row or str(row[0]).lower() != "ok":
                raise ValueError(f"Backup integrity check failed: {row}")
            dest = Path(dest_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dst_conn = sqlite3.connect(str(dest))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
        finally:
            src_conn.close()

    def prune_old_records(self, retention_days: int, now: float | None = None) -> int:
        if retention_days <= 0:
            return 0
        cutoff = (now if now is not None else time.time()) - (retention_days * 86400.0)
        with self.transaction() as conn:
            cur = conn.execute("DELETE FROM events WHERE closed = 1 AND observed_at < ?", (cutoff,))
            conn.execute("DELETE FROM node_health_samples WHERE timestamp < ?", (cutoff,))
            return cur.rowcount

    def close(self) -> None:
        with self._lock:
            self._conn.close()
