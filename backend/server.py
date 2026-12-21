"""Local authenticated HTTP review UI and REST API for authorized responders."""

from __future__ import annotations

import csv
import io
import json
import logging
import threading
import time
from dataclasses import asdict
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from engine import AiravatEngine, InvalidTransitionError
from metrics import compute_metrics
from models import EventRecord, SmsStatus, VerificationStatus
from security import (
    RateLimiter,
    constant_time_equals,
    generate_csrf_token,
    safe_resolve_under,
    sign_session_payload,
    verify_session_payload,
)

logger = logging.getLogger("airavat.server")

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"


def _serialize_event(ev: EventRecord) -> dict[str, Any]:
    data = asdict(ev)
    data["verification_status"] = ev.verification_status.value
    data["sms_status"] = ev.sms_status.value
    return data


def create_review_server(
    engine: AiravatEngine,
    auth_token: str,
    host: str = "127.0.0.1",
    port: int = 8080,
    captures_dir: str | Path = "captures",
    session_secret: str = "",
    rate_limit_per_min: int = 60,
    max_body_bytes: int = 64 * 1024,
    runtime_status_provider: Any = None,
    backup_dir: str | Path = "backups",
) -> ThreadingHTTPServer:
    """Create a local ThreadingHTTPServer bound to engine (call .serve_forever())."""
    lock = threading.Lock()
    cap_root = Path(captures_dir).resolve()
    secret = session_secret or f"ephemeral-{auth_token}"
    limiter = RateLimiter(max_requests=rate_limit_per_min, window_s=60.0)
    login_limiter = RateLimiter(max_requests=15, window_s=60.0)
    html_path = FRONTEND_DIR / "index.html"
    css_path = FRONTEND_DIR / "style.css"
    js_path = FRONTEND_DIR / "script.js"
    html_bytes = html_path.read_bytes() if html_path.is_file() else b"<h1>AIRAVAT-SURAKSHA Dashboard Missing</h1>"
    css_bytes = css_path.read_bytes() if css_path.is_file() else b""
    js_bytes = js_path.read_bytes() if js_path.is_file() else b""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def _client_ip(self) -> str:
            return str(self.client_address[0]) if self.client_address else "unknown"

        def _send_security_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cache-Control", "no-store")

        def _send_json(self, code: int, payload: object, extra_headers: dict[str, str] | None = None) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self._send_security_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> tuple[dict[str, Any] | None, int | None]:
            raw_len = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_len)
            except ValueError:
                return None, HTTPStatus.BAD_REQUEST
            if length < 0 or length > max_body_bytes:
                return None, HTTPStatus.REQUEST_ENTITY_TOO_LARGE
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return None, HTTPStatus.BAD_REQUEST
            if not isinstance(data, dict):
                return None, HTTPStatus.BAD_REQUEST
            return data, None

        def _authenticate(self, require_csrf: bool = False) -> tuple[bool, str | None, bool]:
            """Returns (ok, reviewer_id, via_cookie)."""
            header_tok = self.headers.get("X-Auth-Token")
            if not header_tok:
                auth_hdr = self.headers.get("Authorization", "")
                if auth_hdr.startswith("Bearer "):
                    header_tok = auth_hdr[7:].strip()
            if header_tok and constant_time_equals(header_tok, auth_token):
                return True, None, False

            cookie_hdr = self.headers.get("Cookie", "")
            if cookie_hdr:
                c = SimpleCookie()
                try:
                    c.load(cookie_hdr)
                except Exception:  # noqa: BLE001
                    return False, None, False
                morsel = c.get("airavat_session")
                if morsel is not None:
                    session = verify_session_payload(morsel.value, secret)
                    if session is not None:
                        if require_csrf:
                            csrf_hdr = self.headers.get("X-CSRF-Token", "")
                            if not constant_time_equals(csrf_hdr, str(session.get("csrf", ""))):
                                return False, str(session.get("reviewer_id", "reviewer")), True
                        return True, str(session.get("reviewer_id", "reviewer")), True
            return False, None, False

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)

            if parsed.path in ("/", "/index.html"):
                self.send_response(HTTPStatus.OK)
                self._send_security_headers()
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.end_headers()
                self.wfile.write(html_bytes)
                return

            if parsed.path == "/style.css":
                self.send_response(HTTPStatus.OK)
                self._send_security_headers()
                self.send_header("Content-Type", "text/css; charset=utf-8")
                self.send_header("Content-Length", str(len(css_bytes)))
                self.end_headers()
                self.wfile.write(css_bytes)
                return

            if parsed.path == "/script.js":
                self.send_response(HTTPStatus.OK)
                self._send_security_headers()
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(js_bytes)))
                self.end_headers()
                self.wfile.write(js_bytes)
                return

            if parsed.path == "/api/auth/session":
                cookie_hdr = self.headers.get("Cookie", "")
                c = SimpleCookie()
                try:
                    c.load(cookie_hdr)
                except Exception:  # noqa: BLE001
                    pass
                morsel = c.get("airavat_session")
                session = verify_session_payload(morsel.value, secret) if morsel else None
                if session:
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "authenticated": True,
                            "reviewer_id": session.get("reviewer_id"),
                            "csrf_token": session.get("csrf"),
                        },
                    )
                else:
                    self._send_json(HTTPStatus.OK, {"authenticated": False})
                return

            ok, _, _ = self._authenticate(require_csrf=False)
            if not ok:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"})
                return

            if parsed.path == "/api/health":
                with lock:
                    health = engine.get_health()
                if runtime_status_provider is not None:
                    health.update(runtime_status_provider())
                else:
                    health.setdefault("node_online", health.get("last_heartbeat_at") is not None)
                    health.setdefault("camera_ok", None)
                    health.setdefault("gsm_registered", None)
                    health.setdefault("gsm_csq", None)
                self._send_json(HTTPStatus.OK, health)
                return

            if parsed.path == "/api/events":
                qs = parse_qs(parsed.query)
                try:
                    status_str = qs.get("status", [None])[0]
                    status = VerificationStatus(status_str) if status_str else None
                    sms_str = qs.get("sms_status", [None])[0]
                    sms_status = SmsStatus(sms_str) if sms_str else None
                    limit = int(qs["limit"][0]) if "limit" in qs else None
                    offset = int(qs["offset"][0]) if "offset" in qs else 0
                    since = float(qs["since"][0]) if "since" in qs else None
                    until = float(qs["until"][0]) if "until" in qs else None
                except (ValueError, KeyError):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid query parameters"})
                    return
                search = qs.get("search", [None])[0]
                with lock:
                    events = [
                        _serialize_event(ev)
                        for ev in engine.list_events(
                            status=status,
                            sms_status=sms_status,
                            search=search,
                            since=since,
                            until=until,
                            limit=limit,
                            offset=offset,
                        )
                    ]
                self._send_json(HTTPStatus.OK, events)
                return

            if parsed.path == "/api/events/export.csv":
                with lock:
                    events = engine.list_events()
                buf = io.StringIO()
                writer = csv.writer(buf)
                writer.writerow([
                    "event_id", "node_id", "observed_at", "verification_status",
                    "priority", "location_source", "sms_status", "verifier_id", "closed"
                ])
                for ev in events:
                    writer.writerow([
                        ev.event_id, ev.node_id, ev.observed_at, ev.verification_status.value,
                        ev.priority, ev.location_source, ev.sms_status.value, ev.verifier_id or "", ev.closed
                    ])
                csv_bytes = buf.getvalue().encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self._send_security_headers()
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", "attachment; filename=airavat_events.csv")
                self.send_header("Content-Length", str(len(csv_bytes)))
                self.end_headers()
                self.wfile.write(csv_bytes)
                return

            if parsed.path.startswith("/api/events/") and parsed.path.endswith("/audit"):
                parts = [p for p in parsed.path.split("/") if p]
                if len(parts) == 4:
                    with lock:
                        entries = [asdict(a) for a in engine.get_audit_history(parts[2])]
                    self._send_json(HTTPStatus.OK, entries)
                    return

            if parsed.path == "/api/analytics":
                with lock:
                    events = engine.list_events()
                    samples = engine.storage.get_health_samples(limit=500)
                latencies = [
                    round(ev.alerted_at - ev.observed_at, 3)
                    for ev in events
                    if ev.alerted_at is not None and ev.alerted_at >= ev.observed_at
                ]
                healthy_count = sum(1 for s in samples if s["healthy"])
                metrics = compute_metrics(
                    events,
                    tp=0,
                    fp=0,
                    fn=0,
                    monitored_hours=round(len(samples) * 5.0 / 3600.0, 4) if samples else 0.0,
                    healthy_hours=round(healthy_count * 5.0 / 3600.0, 4) if samples else 0.0,
                    scheduled_hours=round(len(samples) * 5.0 / 3600.0, 4) if samples else 0.0,
                    alert_latencies_s=latencies,
                )
                self._send_json(HTTPStatus.OK, metrics)
                return

            if parsed.path == "/api/settings":
                with lock:
                    cfg = engine.config
                    payload = {
                        "mode": "simulation" if cfg.is_simulation else "hardware",
                        "node_id": cfg.node_id,
                        "site_label": cfg.site_label,
                        "vib_threshold": cfg.vib_threshold,
                        "imu_residual_threshold": cfg.imu_residual_threshold,
                        "tof_max_mm": cfg.tof_max_mm,
                        "review_timeout_s": cfg.review_timeout_s,
                        "buzzer_policy_approved": cfg.buzzer_policy_approved,
                        "camera_base_url": runtime_status_provider().get("camera_base_url", "N/A") if runtime_status_provider else "N/A",
                        "authorized_recipients": runtime_status_provider().get("authorized_recipients", []) if runtime_status_provider else [],
                    }
                self._send_json(HTTPStatus.OK, payload)
                return

            if parsed.path.startswith("/captures/"):
                raw_name = parsed.path[len("/captures/"):]
                target = safe_resolve_under(cap_root, raw_name)
                if target is None or not target.is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                    return
                data = target.read_bytes()
                self.send_response(HTTPStatus.OK)
                self._send_security_headers()
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)

            if parsed.path == "/api/auth/login":
                if not login_limiter.allow(self._client_ip()):
                    self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "rate limit exceeded"})
                    return
                body, err = self._read_json_body()
                if err is not None or body is None:
                    self._send_json(err or HTTPStatus.BAD_REQUEST, {"error": "invalid request body"})
                    return
                tok = body.get("token")
                reviewer = str(body.get("reviewer_id", "")).strip()
                if not isinstance(tok, str) or not constant_time_equals(tok, auth_token):
                    self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "invalid credentials"})
                    return
                if not reviewer or len(reviewer) > 64:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid reviewer_id"})
                    return
                csrf = generate_csrf_token()
                sess_tok = sign_session_payload(
                    {"reviewer_id": reviewer, "csrf": csrf, "exp": time.time() + 28800},
                    secret,
                )
                cookie_val = f"airavat_session={sess_tok}; HttpOnly; SameSite=Strict; Path=/"
                self._send_json(
                    HTTPStatus.OK,
                    {"authenticated": True, "reviewer_id": reviewer, "csrf_token": csrf},
                    extra_headers={"Set-Cookie": cookie_val},
                )
                return

            if parsed.path == "/api/auth/logout":
                self._send_json(
                    HTTPStatus.OK,
                    {"authenticated": False},
                    extra_headers={"Set-Cookie": "airavat_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"},
                )
                return

            ok, session_reviewer, via_cookie = self._authenticate(require_csrf=True)
            if not ok:
                code = HTTPStatus.FORBIDDEN if via_cookie else HTTPStatus.UNAUTHORIZED
                self._send_json(code, {"error": "unauthorized or invalid CSRF token"})
                return

            if not limiter.allow(self._client_ip()):
                self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "rate limit exceeded"})
                return

            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) == 4 and parts[0] == "api" and parts[1] == "events" and parts[3] == "verify":
                body, err = self._read_json_body()
                if err is not None or body is None:
                    self._send_json(err or HTTPStatus.BAD_REQUEST, {"error": "invalid request body"})
                    return
                confirmed_raw = body.get("confirmed")
                if not isinstance(confirmed_raw, bool):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "'confirmed' must be a boolean"})
                    return
                reviewer = session_reviewer or str(body.get("verifier_id") or "authorized-api-reviewer").strip()
                method = body.get("verification_method")
                note = body.get("note")
                try:
                    with lock:
                        ev = engine.record_verification(
                            parts[2],
                            confirmed=confirmed_raw,
                            verifier_id=reviewer,
                            verification_method=str(method) if isinstance(method, str) else None,
                            note=str(note) if isinstance(note, str) else None,
                        )
                except KeyError:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "event not found"})
                    return
                except InvalidTransitionError as exc:
                    self._send_json(HTTPStatus.CONFLICT, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, _serialize_event(ev))
                return

            if parsed.path == "/api/settings":
                body, err = self._read_json_body()
                if err is not None or body is None:
                    self._send_json(err or HTTPStatus.BAD_REQUEST, {"error": "invalid request body"})
                    return
                try:
                    vib = int(body["vib_threshold"])
                    imu = float(body["imu_residual_threshold"])
                    tof = int(body["tof_max_mm"])
                    rto = float(body["review_timeout_s"])
                    if vib < 1 or imu <= 0 or not (100 <= tof <= 6000) or rto < 10:
                        raise ValueError("out of range")
                except (KeyError, TypeError, ValueError):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid threshold values"})
                    return
                with lock:
                    engine.config.vib_threshold = vib
                    engine.config.imu_residual_threshold = imu
                    engine.config.tof_max_mm = tof
                    engine.config.review_timeout_s = rto
                self._send_json(HTTPStatus.OK, {"updated": True})
                return

            if parsed.path == "/api/backup":
                dest = Path(backup_dir) / f"airavat_backup_{int(time.time())}.db"
                try:
                    with lock:
                        out = engine.storage.backup(dest)
                except Exception as exc:  # noqa: BLE001
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, {"backup_path": str(out)})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    return ThreadingHTTPServer((host, port), Handler)
