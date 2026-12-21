"""Performance, alert delivery, and energy metrics (README Ch. 03 & Ch. 07)."""

from __future__ import annotations

import math
from statistics import median
from typing import Iterable

from models import EventRecord, SmsStatus, VerificationStatus


def _ratio(num: float, den: float) -> float | str:
    if not (math.isfinite(num) and math.isfinite(den)) or den <= 0:
        return "N/A"
    return round(num / den, 4)


def _percentile(values: list[float], pct: float) -> float | str:
    if not values:
        return "N/A"
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 3)


def compute_metrics(
    events: Iterable[EventRecord],
    tp: int = 0,
    fp: int = 0,
    fn: int = 0,
    monitored_hours: float = 0.0,
    healthy_hours: float = 0.0,
    scheduled_hours: float = 0.0,
    alert_latencies_s: list[float] | None = None,
) -> dict[str, object]:
    """Compute evaluation metrics with explicit 'N/A' for zero denominators.

    Separates network SMS submission rate from confirmed recipient delivery rate.
    """
    if tp < 0 or fp < 0 or fn < 0:
        raise ValueError("tp, fp, and fn must be non-negative")
    if monitored_hours < 0 or healthy_hours < 0 or scheduled_hours < 0:
        raise ValueError("duration hours must be non-negative")

    ev_list = list(events)
    total_candidates = len(ev_list)
    verified_count = sum(1 for e in ev_list if e.verification_status == VerificationStatus.VERIFIED)
    rejected_count = sum(1 for e in ev_list if e.verification_status == VerificationStatus.REJECTED)
    unverified_count = sum(1 for e in ev_list if e.verification_status == VerificationStatus.UNVERIFIED)
    pending_count = sum(
        1 for e in ev_list if e.verification_status in (VerificationStatus.SUSPECTED, VerificationStatus.REVIEW_PENDING)
    )
    reviewed = verified_count + rejected_count

    intended_sms = verified_count
    submitted_sms = sum(
        1 for e in ev_list if e.sms_status in (SmsStatus.SUBMITTED, SmsStatus.DELIVERED)
    )
    delivered_sms = sum(
        1 for e in ev_list if e.sms_status == SmsStatus.DELIVERED
    )

    node_days = monitored_hours / 24.0
    latencies = [float(x) for x in (alert_latencies_s or []) if math.isfinite(x) and x >= 0]

    return {
        "total_candidates": total_candidates,
        "verified_count": verified_count,
        "rejected_count": rejected_count,
        "unverified_count": unverified_count,
        "pending_count": pending_count,
        "recall": _ratio(tp, tp + fn),
        "precision": _ratio(tp, tp + fp),
        "false_alerts_per_node_day": _ratio(fp, node_days),
        "candidate_trigger_rate_per_hr": _ratio(total_candidates, monitored_hours),
        "verification_coverage": _ratio(reviewed, total_candidates),
        "sms_submission_rate": _ratio(submitted_sms, intended_sms),
        "sms_delivery_rate": _ratio(delivered_sms, intended_sms),
        "alert_latency_median_s": round(median(latencies), 3) if latencies else "N/A",
        "alert_latency_p95_s": _percentile(latencies, 95),
        "alert_latency_max_s": round(max(latencies), 3) if latencies else "N/A",
        "availability": _ratio(healthy_hours, scheduled_hours),
    }


def daily_energy_balance(
    loads: Iterable[tuple[float, float, float]],
    harvested_wh: float,
) -> dict[str, float]:
    """Compute consumed Wh from (voltage_v, current_a, hours) tuples and net balance."""
    if not math.isfinite(harvested_wh) or harvested_wh < 0:
        raise ValueError("harvested_wh must be finite and non-negative")
    consumed = 0.0
    for v, i, h in loads:
        if not (math.isfinite(v) and math.isfinite(i) and math.isfinite(h)) or v < 0 or i < 0 or h < 0:
            raise ValueError("load (voltage_v, current_a, hours) values must be finite and non-negative")
        consumed += v * i * h
    consumed_wh = round(consumed, 4)
    return {
        "consumed_wh": consumed_wh,
        "harvested_wh": round(harvested_wh, 4),
        "net_wh": round(harvested_wh - consumed_wh, 4),
    }


def compute_battery_autonomy(
    usable_capacity_wh: float,
    avg_load_w: float,
) -> float | str:
    """Estimate battery autonomy in hours from measured usable capacity and average load."""
    return _ratio(usable_capacity_wh, avg_load_w)
