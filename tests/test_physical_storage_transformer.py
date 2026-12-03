from pathlib import Path

import pytest

from packages.contracts.models import QSTSConfig
from packages.simulation_core.engine import OpenDSSContextEngine
from packages.simulation_core.reliability import evaluate_reliability

MODEL = Path(__file__).parent / "fixtures/reliability/transformer_storage.dss"


def test_transformer_native_reliability_and_precise_missing_data(tmp_path):
    engine = OpenDSSContextEngine(MODEL)
    try:
        base = evaluate_reliability(engine._ctx)
        assert base.status == "ZONE_ONLY"
        engine._ctx.Transformer["service"].FaultRate = .5
        changed = evaluate_reliability(engine._ctx)
        assert changed.zone.saifi_interruptions_per_customer_year > base.zone.saifi_interruptions_per_customer_year
        assert changed.zone.saidi_hours_per_customer_year > base.zone.saidi_hours_per_customer_year
    finally:
        engine.close()
    incomplete = tmp_path / "missing.dss"
    incomplete.write_text(MODEL.read_text().replace("faultrate=.2", ""))
    engine = OpenDSSContextEngine(incomplete)
    try:
        result = evaluate_reliability(engine._ctx)
        assert result.status == "MISSING_MODEL_DATA"
        assert any(x["element"].lower() == "transformer.service" and x["field"] == "FaultRate" for x in result.missing)
        assert result.zone is None
    finally:
        engine.close()


def trajectory():
    engine = OpenDSSContextEngine(MODEL)
    try:
        sequence = engine.begin_qsts(QSTSConfig(duration_hours=24, step_minutes=30,
            telemetry=True, simulation_start="2026-01-01T00:00:00-05:00"))
        results = []
        for i in range(48):
            kw = 25 if i < 12 else -25 if i < 30 else 0
            before = engine._ctx.Storage["bess"].kWhStored
            for _ in range(2):
                engine.set_storage_power("Storage.bess", "load", kw)
                assert engine._ctx.Storage["bess"].kWhStored == before
            result = engine.advance_qsts(sequence)
            assert result.converged
            results.append(result)
        return results
    finally:
        engine.close()


def test_24_hour_native_soc_limits_telemetry_and_identical_candidates():
    first, second = trajectory(), trajectory()
    assert len(first) == 48
    for i, (a, b) in enumerate(zip(first, second, strict=True)):
        s = a.storage[0]
        assert s == b.storage[0]
        assert 10 - 1e-6 <= s["soc_after_kwh"] <= 100 + 1e-6
        assert s["soc_before_kwh"] == (first[i-1].storage[0]["soc_after_kwh"] if i else 50)
        if i:
            assert a.interval_start_utc == first[i-1].interval_end_utc
        assert any(t.asset_type == "Transformer" and t.windings[1]["rating_kva"] == 500 for t in a.assets)
        assert a.pv[0]["observed_kw"] > 0
    assert first[0].storage[0]["soc_after_kwh"] == pytest.approx(50 - (25 + .5) / .9 * .5, abs=.02)
    assert any("RESERVE" in r.storage[0]["active_constraints"] for r in first)
    assert any("CAPACITY" in r.storage[0]["active_constraints"] for r in first)


def test_disjoint_meter_zones_are_weighted_by_customers():
    engine = OpenDSSContextEngine(MODEL)
    try:
        engine._ctx([
            "New Line.branch bus1=source bus2=other phases=3 length=1 r1=.1 x1=.1 faultrate=.4 pctperm=100 repair=3 normamps=100 units=mi",
            "New Load.other bus1=other phases=3 kv=12.47 kw=10 numcust=30",
            "New Fuse.other monitoredobj=Line.branch switchedobj=Line.branch",
            "New EnergyMeter.other element=Line.branch terminal=1", "Solve",
        ])
        result = evaluate_reliability(engine._ctx)
        assert result.status == "ZONE_ONLY"
        assert len(result.zones) == 2
        assert result.zone.customers == 40
        assert result.zone.saidi_hours_per_customer_year == pytest.approx(
            sum(z.customers * z.saidi_hours_per_customer_year for z in result.zones) / 40)
    finally:
        engine.close()
