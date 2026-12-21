# Backend — AIRAVAT-SURAKSHA Python Host Runtime

The `backend/` directory contains the flat, modular Python 3.12+ application that ingests ESP32 telemetry, manages the strict event lifecycle, captures ESP32-CAM evidence, dispatches SMS alerts, enforces hardware safety policies, and serves the local review dashboard.

## Table of Contents
1. [Architecture & Execution Flow](#1-architecture--execution-flow)
2. [Module Inventory](#2-module-inventory)
3. [Event Lifecycle & Serial Protocol](#3-event-lifecycle--serial-protocol)
4. [Database Schema & Migrations](#4-database-schema--migrations)
5. [HTTP API Endpoints](#5-http-api-endpoints)
6. [Security, Modes & Testing](#6-security-modes--testing)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Architecture & Execution Flow

```mermaid
flowchart TD
    MAIN["main.py (CLI & Config Validation)"] --> RT["runtime.py (AiravatRuntime)"]
    RT --> BR["bridge.py (PySerial + Telemetry Validation)"]
    RT --> CW["bridge.py (CameraCaptureWorker Thread)"]
    RT --> SRV["server.py (ThreadingHTTPServer + frontend/)"]
    BR --> ENG["engine.py (Detection, Lifecycle, Buzzer Guard)"]
    CW --> CAM["camera.py (CameraClient)"]
    CW --> CLF["classifier.py (Advisory Only)"]
    ENG --> DB["database.py (EventStorage + SQLite WAL)"]
    ENG --> AL["alerts.py (Recipient Allowlist)"]
```

---

## 2. Module Inventory

| File | Responsibility |
|---|---|
| [main.py](main.py) | CLI entry point (`--config`, `--mode`, `--validate-only`, `--integrity-check`, `--backup`, `--restore`) |
| [config.py](config.py) | Typed `AppConfig` loader and validator (rejects default tokens in `hardware` mode) |
| [models.py](models.py) | `SensorReading`, `EventRecord`, `AuditEntry`, `AlertRecord`, `VerificationStatus`, `SmsStatus` |
| [engine.py](engine.py) | `AiravatEngine`: IMU baseline, candidate detection, cooldown merging, strict state transitions, buzzer safety |
| [database.py](database.py) | `EventStorage`: SQLite WAL mode, `RLock`, migrations, atomic `SENDING` alert claims, backup/restore |
| [bridge.py](bridge.py) | `SerialBridge`, `PySerialTransport` (Windows `COM*` & Linux `/dev/tty*`), `CameraCaptureWorker`, strict `to_sensor_reading()` |
| [camera.py](camera.py) | `CameraClient`: authenticated `/capture` & `/health`, JPEG SOI/EOI validation, `max_bytes`, SHA-256, atomic writes |
| [alerts.py](alerts.py) | E.164 recipient validation and allowlist filtering |
| [classifier.py](classifier.py) | Optional local `TorchvisionElephantClassifier` (strictly `advisory_only=True`) and `DisabledClassifier` |
| [runtime.py](runtime.py) | `AiravatRuntime`: main loop, serial reconnect, review timeout polling, health sampling, graceful shutdown |
| [server.py](server.py) | `create_review_server()`: cookie/CSRF + token auth, rate limiting, REST API, static `frontend/` serving |
| [security.py](security.py) | Constant-time token compare, HMAC session/CSRF signing, `RateLimiter`, `safe_resolve_under()`, secret redaction |
| [metrics.py](metrics.py) | `compute_metrics()` (separated SMS submission vs. delivery rates, `N/A` on zero denominators) & `daily_energy_balance()` |
| [simulate.py](simulate.py) | 3-scenario bench simulator (`VERIFIED`, `REJECTED`, `UNVERIFIED`) |

---

## 3. Event Lifecycle & Serial Protocol

- **Lifecycle:** `MONITORING → SUSPECTED → REVIEW_PENDING → VERIFIED | REJECTED | UNVERIFIED`. Terminal states (`VERIFIED`, `REJECTED`, `UNVERIFIED`) cannot be reopened; image-based verification requires valid `image_ref`.
- **ESP32 → Host (115200 baud JSON lines):**
  - Boot: `{"status":"boot","fw":"0.2.0","boot_id":"...","tof_ready":true,"mpu_ready":true}`
  - Telemetry: `{"seq":1,"fw":"0.2.0","boot_id":"...","pir":false,"vib_pulses":0,"bat_v":12.50,"tof_mm":1500,"tof_valid":true,"accel":[0,0,9.81],"imu_peak_res":0.1,"imu_rms_res":0.05,"gps_fix":[26.4832,89.5271],"gps_age_ms":500,"gsm_reg":true,"gsm_csq":18,"health":{...}}`
  - SMS Result: `{"sms_result":"SUBMITTED|FAILED|AMBIGUOUS","corr_id":"...","csq":18,"creg":1}`
- **Host → ESP32:** `BUZZER:ON`, `BUZZER:OFF`, `PING`, `SMS:<corr_id>:<number>:<message>`.

---

## 4. Database Schema & Migrations

Migrations live in [migrations/001_initial.sql](migrations/001_initial.sql) and are tracked in `schema_migrations`:
- `events` — Event records, timestamps, evidence hash, verification & SMS state.
- `event_audit` — Immutable transition log (`from_status`, `to_status`, `actor`, `reason`).
- `sms_alerts` — Persistent outgoing SMS queue (`QUEUED`, `SENDING`, `SUBMITTED`, `DELIVERED`, `FAILED`, `UNKNOWN`, `EXPIRED`).
- `node_state` — Persistent cooldown recovery (`last_event_ts`, `last_event_id`).
- `node_health_samples` — Measured availability and battery samples.

---

## 5. HTTP API Endpoints

All `/api/*` endpoints (except `/api/auth/login`, `/api/auth/logout`, `/api/auth/session`) require `X-Auth-Token`, `Authorization: Bearer`, or an `airavat_session` cookie (+ `X-CSRF-Token` for `POST`).

| Method & Path | Purpose | Example Response |
|---|---|---|
| `POST /api/auth/login` | Authenticate & set `HttpOnly` cookie | `{"authenticated":true,"reviewer_id":"ranger-01","csrf_token":"..."}` |
| `GET /api/health` | Node health, sensor status, battery, queues | `{"node_id":"N01","mode":"simulation","pending_review":0,...}` |
| `GET /api/events` | Filterable, paginated event list | `[{"event_id":"E0001-...","verification_status":"REVIEW_PENDING",...}]` |
| `POST /api/events/<id>/verify` | Record `{"confirmed": true|false}` | `200 OK` (or `409 Conflict` on invalid transition) |
| `GET /api/events/<id>/audit` | Transition audit trail | `[{"from_status":"SUSPECTED","to_status":"REVIEW_PENDING",...}]` |
| `GET /api/events/export.csv` | Authenticated CSV export | `text/csv` attachment |
| `GET /api/analytics` | Evaluation & SMS metrics | `{"sms_submission_rate":...,"sms_delivery_rate":...}` |
| `POST /api/backup` | Trigger SQLite backup | `{"backup_path":"backups/airavat_backup_...db"}` |

---

## 6. Security, Modes & Testing

- **Simulation Mode (`"mode": "simulation"`):** Disables physical buzzer (`buzzer_policy_approved = False`) and never sends real SMS.
- **Hardware Mode (`"mode": "hardware"`):** Rejects placeholder tokens (`REPLACE_*`, `CHANGE_ME*`, `< 12` chars) and `+910000000000`.
- **Testing:** Run `python -m pytest backend/tests -v` (`25` unit, security, recovery, and integration tests) and `python backend/simulate.py --scenario all`.

---

## 7. Troubleshooting

| Symptom | Cause & Fix |
|---|---|
| `Configuration error: hardware mode requires a non-default ...` | Replace placeholder tokens in `backend/config.json` with >= 12-char random secrets. |
| `PySerial` port not found | Set `"port": "COMx"` (Windows) or `"/dev/ttyUSB0"` (Linux) in `backend/config.json`. |
| `database is locked` | Ensure only one `main.py` instance is running against `airavat.db`. |

---

[← Back to Root README](../README.md) · [ESP32 README →](../esp32/README.md)
