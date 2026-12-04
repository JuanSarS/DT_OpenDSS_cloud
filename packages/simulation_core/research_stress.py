"""Manuscript equations 1-4, with explicit dimensional assumptions and calendar gates."""

import calendar
import math
from datetime import datetime

from packages.contracts.research import StressPolicy

RANGES = ((1.3, 1e-7, 5e-6), (1.5, 1e-5, 5e-5), (math.inf, 1e-4, 5e-4))
METRES = {
    "mi": 1609.344,
    "km": 1000,
    "kft": 304.8,
    "m": 1,
    "ft": 0.3048,
    "in": 0.0254,
    "cm": 0.01,
    "mm": 0.001,
}


def annual_hours(start):
    start = datetime.fromisoformat(str(start))
    if (
        start.utcoffset() is None
        or start.microsecond
        or (start.month, start.day, start.hour, start.minute, start.second)
        != (1, 1, 0, 0, 0)
    ):
        return None
    return 8784 if calendar.isleap(start.year) else 8760


def faa(hotspot_c):
    if not math.isfinite(hotspot_c) or not -100 <= hotspot_c <= 300:
        raise ValueError("Hotspot temperature outside supported physical range")
    return math.exp(15000 / 383.15 - 15000 / (hotspot_c + 273.15))


def adjusted_line_rate(base, increment_integral, year_hours, length_unit):
    if length_unit not in METRES or year_hours not in (8760, 8784):
        raise ValueError("Explicit length unit and complete annual calendar required")
    return base + increment_integral / year_hours * METRES[length_unit] / METRES["mi"]


def transformer_rate(base, trace, dt, year_hours):
    if not trace:
        return {
            "status": "THERMAL_AGEING_NOT_EVALUATED",
            "fault_rate": base,
            "reason": "No independently sourced hotspot and reference temperature series",
        }
    old = sum(faa(t) * dt for t in trace.baseline_hotspot_c) / year_hours
    new = sum(faa(t) * dt for t in trace.hotspot_c) / year_hours
    if old <= 0:
        raise ValueError("Baseline equivalent ageing must be positive")
    return {
        "status": "EVALUATED_FROM_SUPPLIED_HOTSPOT",
        "fault_rate": base * new / old,
        "feq_baseline": old,
        "feq_scenario": new,
        "method": trace.method,
        "source": trace.source,
        "equations": [1, 2, 3],
        "normalization_hours": year_hours,
    }


def line_increment(utilization, dt, policy: StressPolicy):
    if utilization <= 1:
        return 0.0
    if policy.interpretation == "NOT_CALIBRATED":
        return None
    if utilization <= 1.1:
        return 5e-6 * dt if policy.below_ten_percent == "slight_upper_bound" else None
    _, low, high = next(b for b in RANGES if utilization <= b[0])
    value = {"minimum": low, "midpoint": (low + high) / 2, "maximum": high}[
        policy.selection
    ]
    return value * dt
