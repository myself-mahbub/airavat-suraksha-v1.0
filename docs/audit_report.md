# Engineering Audit & Remediation Report — AIRAVAT-SURAKSHA

## Summary of Identified Issues & Root Causes

| # | Area | Issue Identified | Root Cause | Remediation Implemented |
|---|---|---|---|---|
| 1 | Runtime | No runnable application entry point or serial loop | Only library modules & `simulate.py` existed | Added `backend/main.py` and `backend/airavat/runtime.py` with `pyserial` discovery/reconnect, SQLite persistence, background camera worker, and graceful shutdown |
| 2 | PlatformIO | `pio run` failed with "Nothing to build" / toolchain issues | `build_src_filter` mismatch and unpinned bleeding-edge `espressif32 @ 9.0.0` | Flattened sketches to `esp32/controller.ino` & `esp32/camera.ino`, configured `build_flags` + `build_src_filter`, and pinned `espressif32 @ 6.9.0` & library versions |
| 3 | Telemetry | String booleans (`"false"`), `NaN`/`Infinity`, negative ToF, `(0,0)` GPS accepted | `bool(payload.get("pir"))` and missing range/finiteness checks in `to_sensor_reading` | Implemented strict `TelemetryValidationError` checks in `backend/airavat/bridge.py` |
| 4 | Lifecycle | Terminal states (`REJECTED`, `UNVERIFIED`) could be reopened; no audit log | `record_verification` overwrote status without state guards or audit table | Enforced strict transitions, idempotency, conflict `409`, automatic review timeouts, and `event_audit` table |
| 5 | Camera | Hardcoded Wi-Fi/token defaults; no JPEG/size validation or atomic writes | No JPEG SOI/EOI or size cap; `write_bytes` not atomic | Moved configurable Wi-Fi/token settings to top of `esp32/camera.ino`; added `CameraClient` SOI/EOI + `max_bytes` + SHA-256 + atomic `os.replace()` + `CameraCaptureWorker` |
| 6 | SIM800L | Blocking `delay()` AT calls in firmware; no crash-safe `SENDING` state | `sendSmsAt()` used `delay(150/200)` and `while` loop; SQLite updated only after send | Implemented nonblocking AT state machine in firmware and atomic `SENDING` claim + restart recovery to `UNKNOWN` in `storage.py` |
| 7 | Buzzer Safety | Repeated commands could extend buzzer; no low-battery or host-timeout interlock | Firmware only checked `millis() - buzzerOnSinceMs` without cooldown/interlock | Added boot-off, cooldown, low-battery interlock, host-comm timeout, and simulation-mode block |
| 8 | Security & UI | Token leaked in URL `?token=`; unsafe `innerHTML`; no CSRF/rate-limit | Prototype `server.py` accepted query-string tokens and rendered raw HTML strings | Removed URL tokens, added HttpOnly signed session cookies + CSRF, rate limiting, `safe_resolve_under`, and multi-tab DOM-safe dashboard |
| 9 | Metrics | `sms_delivery_rate` treated `SUBMITTED` as `DELIVERED` | `compute_metrics` counted `SUBMITTED` in `delivered_sms` | Separated `sms_submission_rate` from `sms_delivery_rate` |
| 10 | Persistence | Single un-migrated table without WAL or backup/restore | `sqlite3.connect` in `engine.py` without migrations or `RLock` | Created `backend/migrations/001_initial.sql`, `EventStorage` with WAL, `RLock`, integrity check, backup/restore |
