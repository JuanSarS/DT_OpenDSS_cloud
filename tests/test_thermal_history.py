import pytest
from pydantic import ValidationError

from packages.simulation_core.thermal_history import StressInput, evaluate_stress


def make_data(**changes):
    values = dict(asset_id="Line.test", asset_type="line", horizon_hours=2,
                  intervals=[dict(duration_hours=1, utilization=0.8),
                             dict(duration_hours=1, utilization=1.2)],
                  lambda_base=0.2, lambda_unit="failures/year",
                  increment_per_overload_hour=0.1, calibration_source="ASSUMED test fixture")
    values.update(changes)
    return StressInput(**values)


def test_overload_is_dimensionally_explicit_and_preserves_base():
    data = make_data()
    result = evaluate_stress(data)
    assert result.overload_hours == 1
    assert result.lambda_adjusted == pytest.approx(0.22)
    assert data.lambda_base == 0.2


def test_no_overload_leaves_rate_unchanged():
    result = evaluate_stress(make_data(intervals=[dict(duration_hours=2, utilization=1)]))
    assert result.lambda_adjusted == pytest.approx(result.lambda_base)


@pytest.mark.parametrize("changes", [
    {"intervals": [dict(duration_hours=2, utilization=None)]},
    {"intervals": [dict(duration_hours=1, utilization=2)]},
    {"increment_per_overload_hour": None, "calibration_source": None},
    {"asset_type": "transformer"},
])
def test_incomplete_evidence_does_not_invent_a_rate(changes):
    result = evaluate_stress(make_data(**changes))
    assert result.status == "NOT_EVALUATED"
    assert result.lambda_adjusted is None


def test_reject_invalid_calibration_and_excess_horizon():
    with pytest.raises(ValidationError):
        make_data(calibration_source=None)
    with pytest.raises(ValidationError):
        make_data(horizon_hours=1)
