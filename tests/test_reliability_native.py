from pathlib import Path

import pytest
from altdss import altdss

from packages.contracts.reliability import AssetReliabilityInput, ReliabilityInputs
from packages.simulation_core.reliability import evaluate_reliability
from packages.simulation_core.engine import OpenDSSContextEngine
from packages.contracts.models import QSTSConfig
from packages.simulation_core.thermal_history import stress_from_qsts


def fixture_context():
    ctx = altdss.NewContext()
    path = Path(__file__).parent / "fixtures" / "reliability" / "master.dss"
    ctx(f'Redirect "{path.as_posix()}"')
    return ctx


def inputs(tail_rate=0.2):
    return ReliabilityInputs(meter="meter", source="ASSUMED synthetic fixture", expected_customers=10,
        assets=[AssetReliabilityInput(element="Line.head", fault_rate=0.1, repair_hours=2, permanent_percent=100),
                AssetReliabilityInput(element="Line.tail", fault_rate=tail_rate, repair_hours=3, permanent_percent=100)])


def test_native_indices_respond_to_fault_rate_without_mutating_base():
    ctx = fixture_context()
    before = ctx.Line["tail"].FaultRate
    base = evaluate_reliability(ctx, inputs())
    stressed = evaluate_reliability(ctx, inputs(0.5))
    assert base.status == stressed.status == "ZONE_ONLY"
    assert base.zone.customers == 10
    assert base.zone.saifi_interruptions_per_customer_year == pytest.approx(0.3)
    assert base.zone.saidi_hours_per_customer_year == pytest.approx(0.8)
    assert stressed.zone.saifi_interruptions_per_customer_year == pytest.approx(0.6)
    assert stressed.zone.saidi_hours_per_customer_year == pytest.approx(1.7)
    assert ctx.Line["tail"].FaultRate == before


def test_missing_inputs_do_not_report_indices():
    ctx = fixture_context()
    assert evaluate_reliability(ctx, inputs().model_copy(update={"expected_customers": 11})).status == "MISSING_DATA"
    ctx.EnergyMeter["meter"].Enabled = False
    assert evaluate_reliability(ctx, inputs()).zone is None


def test_qsts_telemetry_feeds_stress_with_real_solver_results():
    path = Path(__file__).parent / "fixtures" / "reliability" / "master.dss"
    engine = OpenDSSContextEngine(path)
    try:
        config = QSTSConfig(duration_hours=1, step_minutes=30, telemetry=True,
                            simulation_start="2026-01-01T00:00:00-05:00")
        sequence = engine.begin_qsts(config)
        steps = [engine.advance_qsts(sequence) for _ in range(2)]
        line = next(a for a in steps[0].assets if a.asset_id.lower() == "line.tail")
        assert line.rating_a == 100 and line.currents_a[0] > 0
        assert steps[0].interval_end_utc == steps[1].interval_start_utc
        stress = stress_from_qsts(steps, asset_id="Line.tail", horizon_hours=1, lambda_base=0.2,
                                  lambda_unit="failures/mile/year", increment_per_overload_hour=0.1,
                                  calibration_source="ASSUMED fixture")
        assert stress.status == "EVALUATED"
        assert stress.overload_hours == 0
        assert stress.lambda_adjusted == pytest.approx(0.2)
    finally:
        engine.close()


def test_storage_setpoint_reads_back_without_advancing_clock_or_other_context():
    path = Path(__file__).parent / "fixtures" / "reliability" / "master.dss"
    first, second = OpenDSSContextEngine(path), OpenDSSContextEngine(path)
    try:
        command = "New Storage.bess bus1=load phases=3 kv=12.47 kwrated=50 kwhrated=100 %stored=80 %reserve=10 dispmode=external"
        first._ctx(command)
        second._ctx(command)
        config = QSTSConfig(duration_hours=1, step_minutes=30)
        first.begin_qsts(config)
        before = (first._ctx.Solution.Hour, first._ctx.Solution.Seconds)
        result = first.set_storage_power("Storage.bess", "load", 20)
        assert result.status == "APPLIED" and result.converged
        assert result.observed_kw == pytest.approx(20, abs=0.01)
        assert result.soc_percent == pytest.approx(80)
        assert (first._ctx.Solution.Hour, first._ctx.Solution.Seconds) == before
        assert second._ctx.Storage["bess"].State_str == "Idling"
        assert first.set_storage_power("Storage.absent", "load", 20).status == "MISSING_DEVICE"
        assert first.set_storage_power("Storage.bess", "load", 100).status == "NOT_SUPPORTED"
    finally:
        first.close()
        second.close()
