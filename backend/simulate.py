"""Bench simulator for AIRAVAT-SURAKSHA (verified, rejected, unverified, metrics)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import AiravatEngine, EngineConfig
from metrics import compute_metrics, daily_energy_balance
from models import SensorReading


def run_simulation() -> None:
    config = EngineConfig(
        node_id="N01",
        site_label="dooars-bench-01",
        surveyed_location=(26.4832, 89.5271),
        buzzer_policy_approved=True,
    )
    engine = AiravatEngine(config=config)

    # 1. Verified elephant scenario
    ev1 = engine.process_reading(SensorReading(pir=True, tof_mm=1800, tof_valid=True, battery_v=12.6, timestamp=100.0))
    assert ev1 is not None
    engine.attach_image(ev1.event_id, "img/E0001.jpg")
    engine.record_verification(ev1.event_id, confirmed=True, verifier_id="ranger-01", now=105.0)
    sent = engine.send_pending_alerts(lambda msg: print(f"[SMS] {msg}") or "SUBMITTED")
    print(f"Scenario 1 (Verified): {sent[0].verification_status.value}, sms={sent[0].sms_status.value}, buzzer={engine.buzzer_active}")
    engine.tick_buzzer(now=111.0)
    print(f"Scenario 1 buzzer after expiry: {engine.buzzer_active}")

    # 2. Rejected non-elephant scenario
    ev2 = engine.process_reading(SensorReading(vib_pulses=4, gps_fix=(26.4835, 89.5275), battery_v=12.5, timestamp=200.0))
    assert ev2 is not None
    engine.attach_image(ev2.event_id, "img/E0002.jpg")
    ev2 = engine.record_verification(ev2.event_id, confirmed=False, verifier_id="ranger-01", now=204.0)
    print(f"Scenario 2 (Rejected): {ev2.verification_status.value}, closed={ev2.closed}, buzzer={engine.buzzer_active}")

    # 3. Camera unavailable -> UNVERIFIED
    ev3 = engine.process_reading(SensorReading(pir=True, battery_v=11.2, timestamp=300.0))
    assert ev3 is not None
    ev3 = engine.attach_image(ev3.event_id, None)
    print(f"Scenario 3 (Camera failed): {ev3.verification_status.value}, loc_source={ev3.location_source}, closed={ev3.closed}")

    print("Node health:", engine.get_health())
    print(
        "Metrics:",
        compute_metrics(
            engine.list_events(),
            tp=1,
            fp=0,
            fn=0,
            monitored_hours=24.0,
            healthy_hours=23.5,
            scheduled_hours=24.0,
            alert_latencies_s=[6.2],
        ),
    )
    print("Energy:", daily_energy_balance([(5.0, 0.25, 24.0), (4.0, 1.5, 0.05)], harvested_wh=45.0))
    engine.close()


if __name__ == "__main__":
    run_simulation()
