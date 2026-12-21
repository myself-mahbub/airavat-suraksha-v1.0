"""Unit tests for SerialBridge, local review HTTP server, recovery, and metrics."""

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bridge import SerialBridge
from engine import AiravatEngine, EngineConfig
from metrics import compute_metrics, daily_energy_balance
from models import SensorReading, SmsStatus, VerificationStatus
from server import create_review_server


class _MockTransport:
    def __init__(self, responses: list[str] | None = None) -> None:
        self.responses = list(responses or [])
        self.written: list[str] = []

    def readline(self) -> str:
        return self.responses.pop(0) if self.responses else ""

    def write(self, data: bytes) -> int:
        self.written.append(data.decode("utf-8"))
        return len(data)


class _MockCamera:
    def __init__(self, result: str | None = "captures/E0001.jpg") -> None:
        self.result = result

    def capture(self, event_id: str) -> str | None:
        return self.result


class TestBridgeServerMetrics(unittest.TestCase):
    def test_serial_bridge_and_sms_flush(self) -> None:
        engine = AiravatEngine(EngineConfig(buzzer_policy_approved=True))
        transport = _MockTransport(responses=['{"sms_result":"SUBMITTED"}\n'])
        bridge = SerialBridge(
            engine=engine,
            transport=transport,
            camera=_MockCamera("captures/E0001.jpg"),  # type: ignore[arg-type]
            recipient_number="+911234567890",
        )

        # Boot line is ignored as telemetry
        self.assertIsNone(bridge.process_line('{"status":"boot","tof_ready":true}\n'))

        # Trigger line creates event + attaches image
        ev = bridge.process_line(
            '{"pir":true,"vib_pulses":0,"bat_v":12.4,"tof_mm":null,"tof_valid":false,"accel":[0,0,9.8],"gps_fix":null}\n'
        )
        self.assertIsNotNone(ev)
        assert ev is not None
        self.assertEqual(ev.verification_status, VerificationStatus.REVIEW_PENDING)
        self.assertEqual(ev.image_ref, "captures/E0001.jpg")

        # Verify & flush SMS + buzzer command
        engine.record_verification(ev.event_id, confirmed=True, verifier_id="r1")
        updated = bridge.flush_alerts(test_mode=True)
        self.assertEqual(updated[0].sms_status, SmsStatus.SUBMITTED)
        self.assertTrue(any(cmd.startswith("SMS:+911234567890:") for cmd in transport.written))
        self.assertTrue(any(cmd == "BUZZER:ON\n" for cmd in transport.written))
        engine.close()

    def test_recover_on_boot_resets_buzzer(self) -> None:
        engine = AiravatEngine(EngineConfig(buzzer_policy_approved=True))
        ev = engine.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev is not None
        engine.record_verification(ev.event_id, confirmed=True, now=102.0)
        self.assertTrue(engine.buzzer_active)

        pending = engine.recover_on_boot()
        self.assertFalse(engine.buzzer_active)
        self.assertEqual(pending, 1)
        engine.close()

    def test_review_server_auth_and_verify(self) -> None:
        engine = AiravatEngine()
        ev = engine.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev is not None
        engine.attach_image(ev.event_id, "captures/E0001.jpg")

        server = create_review_server(engine, auth_token="secret-tok", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            # Unauthorized without token
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health")
            self.assertEqual(ctx.exception.code, 401)

            # Authorized health check
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/health",
                headers={"X-Auth-Token": "secret-tok"},
            )
            with urllib.request.urlopen(req) as resp:
                health = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(health["pending_review"], 1)

            # Verify event via POST
            post_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/events/{ev.event_id}/verify",
                data=json.dumps({"confirmed": True, "verifier_id": "tester"}).encode("utf-8"),
                headers={"X-Auth-Token": "secret-tok", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(post_req) as resp:
                verified = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(verified["verification_status"], "VERIFIED")
        finally:
            server.shutdown()
            server.server_close()
            engine.close()

    def test_metrics_and_energy_zero_denominators(self) -> None:
        m = compute_metrics([], tp=0, fp=0, fn=0, monitored_hours=0.0, healthy_hours=0.0, scheduled_hours=0.0)
        self.assertEqual(m["recall"], "N/A")
        self.assertEqual(m["precision"], "N/A")
        self.assertEqual(m["alert_latency_median_s"], "N/A")

        energy = daily_energy_balance([(12.0, 0.5, 2.0)], harvested_wh=15.0)
        self.assertEqual(energy["consumed_wh"], 12.0)
        self.assertEqual(energy["net_wh"], 3.0)


if __name__ == "__main__":
    unittest.main()
