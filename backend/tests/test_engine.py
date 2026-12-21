"""Unit tests for AIRAVAT-SURAKSHA Python core logic."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import AiravatEngine, EngineConfig
from models import SensorReading, SmsStatus, VerificationStatus


class TestAiravatEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = AiravatEngine(
            EngineConfig(
                node_id="N01",
                surveyed_location=(26.4832, 89.5271),
                cooldown_s=30.0,
                max_sms_retries=2,
                buzzer_policy_approved=True,
                buzzer_duration_s=5.0,
                stale_alert_s=60.0,
            )
        )

    def tearDown(self) -> None:
        self.engine.close()

    def test_invalid_tof_is_ignored_and_not_stored_as_zero(self) -> None:
        ev = self.engine.process_reading(
            SensorReading(pir=True, tof_mm=0, tof_valid=False, timestamp=100.0)
        )
        self.assertIsNotNone(ev)
        self.assertIsNone(ev.sensor_summary["tof_mm"])

    def test_imu_baseline_and_spike_trigger(self) -> None:
        # Quiet baseline sample does not trigger
        self.assertIsNone(self.engine.process_reading(SensorReading(accel=(0.0, 0.0, 9.81), timestamp=10.0)))
        # Sudden acceleration spike triggers (|accel| - 9.81 ~= 1.69 >= 1.5)
        ev = self.engine.process_reading(SensorReading(accel=(0.0, 6.0, 9.81), timestamp=11.0))
        self.assertIsNotNone(ev)
        self.assertGreaterEqual(ev.sensor_summary["imu_residual"], 1.5)

    def test_cooldown_deduplicates_events(self) -> None:
        ev1 = self.engine.process_reading(SensorReading(pir=True, timestamp=100.0))
        ev2 = self.engine.process_reading(SensorReading(pir=True, timestamp=110.0))
        ev3 = self.engine.process_reading(SensorReading(pir=True, timestamp=131.0))
        self.assertIsNotNone(ev1)
        self.assertIsNone(ev2)
        self.assertIsNotNone(ev3)

    def test_verified_flow_buzzer_and_gps_fallback(self) -> None:
        ev = self.engine.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev is not None
        self.assertEqual(ev.location_source, "SURVEYED")

        ev = self.engine.attach_image(ev.event_id, "img/E0001.jpg")
        self.assertEqual(ev.verification_status, VerificationStatus.REVIEW_PENDING)

        ev = self.engine.record_verification(ev.event_id, confirmed=True, verifier_id="r1", now=105.0)
        self.assertEqual(ev.verification_status, VerificationStatus.VERIFIED)
        self.assertEqual(ev.sms_status, SmsStatus.QUEUED)
        self.assertTrue(self.engine.buzzer_active)

        self.assertTrue(self.engine.tick_buzzer(now=109.0))
        self.assertFalse(self.engine.tick_buzzer(now=110.0))

        sent = self.engine.send_pending_alerts(lambda _: "SUBMITTED")
        self.assertEqual(sent[0].sms_status, SmsStatus.SUBMITTED)
        self.assertTrue(sent[0].closed)

    def test_stale_alert_does_not_activate_buzzer(self) -> None:
        ev = self.engine.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev is not None
        self.engine.record_verification(ev.event_id, confirmed=True, verifier_id="r1", now=200.0)
        self.assertFalse(self.engine.buzzer_active)

    def test_sms_bounded_retries_and_ambiguous_timeout(self) -> None:
        ev1 = self.engine.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev1 is not None
        self.engine.record_verification(ev1.event_id, confirmed=True, now=101.0)
        self.engine.send_pending_alerts(lambda _: "FAILED")
        self.assertFalse(self.engine.get_event(ev1.event_id).closed)
        self.engine.send_pending_alerts(lambda _: "FAILED")
        e1_done = self.engine.get_event(ev1.event_id)
        self.assertEqual(e1_done.sms_status, SmsStatus.FAILED)
        self.assertTrue(e1_done.closed)

        ev2 = self.engine.process_reading(SensorReading(pir=True, timestamp=200.0))
        assert ev2 is not None
        self.engine.record_verification(ev2.event_id, confirmed=True, now=201.0)
        self.engine.send_pending_alerts(lambda _: "AMBIGUOUS")
        e2_done = self.engine.get_event(ev2.event_id)
        self.assertEqual(e2_done.sms_status, SmsStatus.UNKNOWN)
        self.assertTrue(e2_done.closed)

    def test_rejected_and_review_timeout(self) -> None:
        ev1 = self.engine.process_reading(SensorReading(pir=True, timestamp=100.0))
        assert ev1 is not None
        ev1 = self.engine.record_verification(ev1.event_id, confirmed=False, now=102.0)
        self.assertEqual(ev1.verification_status, VerificationStatus.REJECTED)
        self.assertTrue(ev1.closed)
        self.assertFalse(self.engine.buzzer_active)

        ev2 = self.engine.process_reading(SensorReading(pir=True, timestamp=200.0))
        assert ev2 is not None
        ev2 = self.engine.expire_review(ev2.event_id)
        self.assertEqual(ev2.verification_status, VerificationStatus.UNVERIFIED)
        self.assertTrue(ev2.closed)


if __name__ == "__main__":
    unittest.main()
