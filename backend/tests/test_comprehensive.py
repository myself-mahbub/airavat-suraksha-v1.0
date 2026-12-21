"""Comprehensive unit, security, recovery, and end-to-end integration tests."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bridge import SerialBridge, TelemetryValidationError, parse_esp32_line, to_sensor_reading
from camera import CameraClient
from classifier import DisabledClassifier
from config import ConfigError, parse_config_dict
from database import EventStorage
from engine import AiravatEngine, EngineConfig, InvalidTransitionError
from metrics import compute_metrics
from models import AlertRecord, SensorReading, SmsStatus, VerificationStatus
from runtime import AiravatRuntime
from server import create_review_server

VALID_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"


class _FakeTransport:
    def __init__(self, lines: list[str] | None = None) -> None:
        self.lines = list(lines or [])
        self.written: list[str] = []

    def readline(self) -> str:
        return self.lines.pop(0) if self.lines else ""

    def write(self, data: bytes) -> int:
        self.written.append(data.decode("utf-8"))
        return len(data)


def _start_mock_camera(mode: str = "ok", token: str = "cam-secret-token-1234") -> tuple[ThreadingHTTPServer, int]:
    class CamHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            if self.headers.get("X-Auth-Token") != token:
                self.send_response(401)
                self.end_headers()
                return
            if self.path == "/health":
                body = b'{"camera":"ok"}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/capture":
                if mode == "timeout":
                    time.sleep(0.4)
                    return
                if mode == "invalid_jpeg":
                    data = b"NOT_A_JPEG_FILE"
                elif mode == "oversized":
                    data = b"\xff\xd8" + b"\x00" * 4096 + b"\xff\xd9"
                else:
                    data = VALID_JPEG
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_response(404)
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), CamHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, srv.server_address[1]


class TestTelemetryAndConfig(unittest.TestCase):
    def test_malformed_json_nan_and_string_boolean_rejected(self) -> None:
        self.assertIsNone(parse_esp32_line("not json"))
        self.assertIsNone(parse_esp32_line('{"pir": true, "bat_v": NaN}'))
        self.assertIsNone(parse_esp32_line('{"pir": true, "bat_v": Infinity}'))

        with self.assertRaises(TelemetryValidationError):
            to_sensor_reading({"pir": "false"})
        with self.assertRaises(TelemetryValidationError):
            to_sensor_reading({"pir": "true"})
        with self.assertRaises(TelemetryValidationError):
            to_sensor_reading({"pir": True, "vib_pulses": -5})

    def test_negative_impossible_tof_and_invalid_gps_ignored(self) -> None:
        r = to_sensor_reading({
            "pir": False,
            "vib_pulses": 0,
            "tof_mm": -10,
            "tof_valid": True,
            "gps_fix": [95.0, 200.0],
            "bat_v": 12.4,
        })
        self.assertFalse(r.tof_valid)
        self.assertIsNone(r.tof_mm)
        self.assertIsNone(r.gps_fix)

        r2 = to_sensor_reading({
            "pir": False,
            "vib_pulses": 0,
            "tof_mm": 99999,
            "tof_valid": True,
            "gps_fix": [0.0, 0.0],
        })
        self.assertFalse(r2.tof_valid)
        self.assertIsNone(r2.tof_mm)
        self.assertIsNone(r2.gps_fix)

    def test_hardware_mode_rejects_default_credentials(self) -> None:
        with self.assertRaises(ConfigError):
            parse_config_dict({
                "mode": "hardware",
                "camera": {"auth_token": "REPLACE_WITH_LOCAL_TOKEN"},
                "server": {"auth_token": "REPLACE_WITH_REVIEW_TOKEN"},
            })

    def test_malformed_line_never_crashes_bridge(self) -> None:
        eng = AiravatEngine()
        tr = _FakeTransport()
        br = SerialBridge(eng, tr)
        self.assertIsNone(br.process_line('{"pir":"false","vib_pulses":999}\n'))
        self.assertEqual(br.malformed_line_count, 1)
        self.assertEqual(len(eng.list_events()), 0)
        eng.close()


class TestLifecycleAndSafety(unittest.TestCase):
    def test_rejected_and_camera_failed_cannot_become_verified(self) -> None:
        eng = AiravatEngine()
        ev1 = eng.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev1 is not None
        eng.attach_image(ev1.event_id, None, now=101.0)
        self.assertEqual(eng.get_event(ev1.event_id).verification_status, VerificationStatus.UNVERIFIED)
        with self.assertRaises(InvalidTransitionError):
            eng.record_verification(ev1.event_id, confirmed=True, verifier_id="r1", now=102.0)

        ev2 = eng.process_reading(SensorReading(pir=True, timestamp=200.0))
        assert ev2 is not None
        eng.attach_image(ev2.event_id, "captures/ev2.jpg", now=201.0)
        eng.record_verification(ev2.event_id, confirmed=False, verifier_id="r1", now=202.0)
        with self.assertRaises(InvalidTransitionError):
            eng.record_verification(ev2.event_id, confirmed=True, verifier_id="r1", now=203.0)
        eng.close()

    def test_duplicate_verification_idempotent_and_conflict_rejected(self) -> None:
        eng = AiravatEngine()
        ev = eng.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev is not None
        eng.attach_image(ev.event_id, "captures/e1.jpg", now=101.0)
        eng.record_verification(ev.event_id, confirmed=True, verifier_id="r1", now=102.0)
        # Idempotent repeat by same verifier
        again = eng.record_verification(ev.event_id, confirmed=True, verifier_id="r1", now=103.0)
        self.assertEqual(again.verification_status, VerificationStatus.VERIFIED)
        # Conflicting decision rejected
        with self.assertRaises(InvalidTransitionError):
            eng.record_verification(ev.event_id, confirmed=False, verifier_id="r1", now=104.0)
        eng.close()

    def test_automatic_review_timeout(self) -> None:
        eng = AiravatEngine(EngineConfig(review_timeout_s=30.0))
        ev = eng.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev is not None
        eng.attach_image(ev.event_id, "captures/e1.jpg", now=102.0)
        self.assertEqual(len(eng.process_review_timeouts(now=120.0)), 0)
        expired = eng.process_review_timeouts(now=131.0)
        self.assertEqual(len(expired), 1)
        self.assertEqual(expired[0].verification_status, VerificationStatus.UNVERIFIED)
        self.assertTrue(expired[0].closed)
        eng.close()

    def test_buzzer_low_battery_and_max_duration_interlocks(self) -> None:
        eng = AiravatEngine(EngineConfig(
            buzzer_policy_approved=True,
            buzzer_duration_s=5.0,
            buzzer_max_duration_s=8.0,
            buzzer_cooldown_s=30.0,
            low_battery_v=11.5,
        ))
        # Low battery prevents buzzer
        ev_low = eng.process_reading(SensorReading(pir=True, battery_v=11.1, timestamp=100.0))
        assert ev_low is not None
        eng.record_verification(ev_low.event_id, confirmed=True, verifier_id="r1", now=101.0)
        self.assertFalse(eng.buzzer_active)

        # Healthy battery activates buzzer, bounded by duration, no indefinite extension
        ev_ok = eng.process_reading(SensorReading(pir=True, battery_v=12.6, timestamp=200.0))
        assert ev_ok is not None
        eng.record_verification(ev_ok.event_id, confirmed=True, verifier_id="r1", now=201.0)
        self.assertTrue(eng.buzzer_active)
        self.assertFalse(eng.tick_buzzer(now=207.0))
        eng.close()

    def test_duplicate_sms_prevented_after_restart_sending_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "test.db")
            eng1 = AiravatEngine(db_path=db)
            ev = eng1.process_reading(SensorReading(pir=True, timestamp=100.0))
            assert ev is not None
            eng1.record_verification(ev.event_id, confirmed=True, verifier_id="r1", now=101.0)
            # Simulate crash right after claiming SENDING
            claimed = eng1.storage.claim_due_alerts(102.0)
            self.assertEqual(len(claimed), 1)
            self.assertEqual(claimed[0].status, SmsStatus.SENDING)
            eng1.close()

            eng2 = AiravatEngine(db_path=db)
            pending = eng2.recover_on_boot(now=110.0)
            self.assertEqual(pending, 0)
            alerts = eng2.storage.list_alerts(ev.event_id)
            self.assertEqual(alerts[0].status, SmsStatus.UNKNOWN)
            eng2.close()


class TestCameraAndSecurity(unittest.TestCase):
    def test_camera_auth_timeout_invalid_jpeg_and_oversized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            srv_ok, port_ok = _start_mock_camera("ok", "tok-1234567890")
            try:
                bad_auth = CameraClient(f"http://127.0.0.1:{port_ok}", "wrong-tok", captures_dir=tmp, max_retries=0)
                self.assertIsNone(bad_auth.capture("E1"))
                self.assertEqual(bad_auth.last_error, "http_401")

                good = CameraClient(f"http://127.0.0.1:{port_ok}", "tok-1234567890", captures_dir=tmp)
                self.assertTrue(good.check_health())
                res = good.capture_with_metadata("E2")
                self.assertIsNotNone(res)
                assert res is not None
                self.assertTrue(Path(res.image_ref).is_file())
                self.assertEqual(len(res.sha256), 64)
            finally:
                srv_ok.shutdown()
                srv_ok.server_close()

            srv_bad, port_bad = _start_mock_camera("invalid_jpeg", "tok-1234567890")
            try:
                c = CameraClient(f"http://127.0.0.1:{port_bad}", "tok-1234567890", captures_dir=tmp, max_retries=0)
                self.assertIsNone(c.capture("E3"))
                self.assertEqual(c.last_error, "invalid_jpeg")
            finally:
                srv_bad.shutdown()
                srv_bad.server_close()

            srv_big, port_big = _start_mock_camera("oversized", "tok-1234567890")
            try:
                c = CameraClient(f"http://127.0.0.1:{port_big}", "tok-1234567890", captures_dir=tmp, max_retries=0, max_bytes=1024)
                self.assertIsNone(c.capture("E4"))
                self.assertEqual(c.last_error, "payload_too_large")
            finally:
                srv_big.shutdown()
                srv_big.server_close()

            srv_to, port_to = _start_mock_camera("timeout", "tok-1234567890")
            try:
                c = CameraClient(f"http://127.0.0.1:{port_to}", "tok-1234567890", captures_dir=tmp, timeout_s=0.1, max_retries=0)
                self.assertIsNone(c.capture("E5"))
            finally:
                srv_to.shutdown()
                srv_to.server_close()

    def test_server_rejects_query_token_and_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cap_dir = Path(tmp) / "captures"
            cap_dir.mkdir()
            (cap_dir / "E1.jpg").write_bytes(VALID_JPEG)
            eng = AiravatEngine()
            srv = create_review_server(eng, auth_token="strong-secret-token-123", port=0, captures_dir=cap_dir)
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                # Query string token must be rejected
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health?token=strong-secret-token-123")
                self.assertEqual(ctx.exception.code, 401)

                # Path traversal blocked
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/captures/..%2Fsecret.txt",
                    headers={"X-Auth-Token": "strong-secret-token-123"},
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx2:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx2.exception.code, 404)
            finally:
                srv.shutdown()
                srv.server_close()
                eng.close()

    def test_dashboard_static_assets_served(self) -> None:
        eng = AiravatEngine()
        srv = create_review_server(eng, auth_token="strong-secret-token-123", port=0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            for path, expected_ctype in [
                ("/", "text/html"),
                ("/style.css", "text/css"),
                ("/script.js", "application/javascript"),
            ]:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}") as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn(expected_ctype, resp.headers.get("Content-Type", ""))
        finally:
            srv.shutdown()
            srv.server_close()
            eng.close()

    def test_database_backup_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db1 = Path(tmp) / "a.db"
            bk = Path(tmp) / "a.bak.db"
            db2 = Path(tmp) / "b.db"
            eng = AiravatEngine(db_path=str(db1))
            ev = eng.process_reading(SensorReading(pir=True, timestamp=100.0))
            assert ev is not None
            ok, msg = eng.storage.integrity_check()
            self.assertTrue(ok, msg)
            eng.storage.backup(bk)
            eng.close()

            EventStorage.restore(bk, db2)
            eng2 = AiravatEngine(db_path=str(db2))
            self.assertIsNotNone(eng2.get_event(ev.event_id))
            eng2.close()


class TestEndToEndRuntime(unittest.TestCase):
    def test_runtime_end_to_end_with_mock_camera_and_serial(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            srv_cam, cam_port = _start_mock_camera("ok", "cam-token-12345678")
            fake_clock = [1000.0]
            tr = _FakeTransport(lines=[
                '{"status":"boot","fw":"0.2.0","boot_id":"B1","tof_ready":true,"mpu_ready":true}\n',
                '{"seq":1,"pir":true,"vib_pulses":0,"bat_v":12.5,"tof_mm":1500,"tof_valid":true,"accel":[0,0,9.81],"gps_fix":[26.4832,89.5271],"gsm_reg":true,"gsm_csq":18}\n',
            ])
            cfg = parse_config_dict({
                "mode": "hardware",
                "node_id": "N01",
                "surveyed_location": [26.4832, 89.5271],
                "camera": {
                    "base_url": f"http://127.0.0.1:{cam_port}",
                    "auth_token": "cam-token-12345678",
                    "captures_dir": str(Path(tmp) / "captures"),
                },
                "server": {
                    "host": "127.0.0.1",
                    "port": 0,
                    "auth_token": "srv-token-12345678",
                },
                "alerts": {
                    "authorized_recipients": ["+919999999999"],
                    "test_mode": True,
                },
                "database": {
                    "path": str(Path(tmp) / "runtime.db"),
                    "backup_dir": str(Path(tmp) / "backups"),
                },
                "logging": {"file": ""},
            })
            rt = AiravatRuntime(cfg, transport=tr, clock=lambda: fake_clock[0])
            rt.start()
            try:
                rt.step_once()  # boot line
                rt.step_once()  # telemetry line -> enqueues camera capture
                # Wait briefly for background camera worker
                deadline = time.time() + 3.0
                events = []
                while time.time() < deadline:
                    events = rt.engine.list_events()
                    if events and events[0].verification_status == VerificationStatus.REVIEW_PENDING:
                        break
                    time.sleep(0.05)
                self.assertEqual(len(events), 1)
                self.assertEqual(events[0].verification_status, VerificationStatus.REVIEW_PENDING)
                self.assertIsNotNone(events[0].evidence_hash)

                # Metrics check
                m = compute_metrics(events)
                self.assertEqual(m["total_candidates"], 1)
                self.assertEqual(m["sms_submission_rate"], "N/A")
                self.assertEqual(m["sms_delivery_rate"], "N/A")
                self.assertEqual(DisabledClassifier().classify("none").advisory_only, True)
            finally:
                rt.stop()
                srv_cam.shutdown()
                srv_cam.server_close()


if __name__ == "__main__":
    unittest.main()
