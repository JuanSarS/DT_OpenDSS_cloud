"""Explicit, dimensionally bounded stress accounting; no thermal model is implied."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StressInterval(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    duration_hours: float = Field(gt=0)
    utilization: float | None = Field(default=None, ge=0)


class StressInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    asset_id: str = Field(min_length=1)
    asset_type: Literal["line", "transformer"]
    intervals: list[StressInterval] = Field(min_length=1)
    horizon_hours: float = Field(gt=0)
    lambda_base: float = Field(ge=0)
    lambda_unit: Literal["failures/year", "failures/mile/year"]
    # Dimensionless increase per hour of overload, explicitly calibrated by caller.
    increment_per_overload_hour: float | None = Field(default=None, ge=0)
    calibration_source: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def validate_horizon_and_calibration(self):
        if sum(item.duration_hours for item in self.intervals) > self.horizon_hours + 1e-9:
            raise ValueError("interval durations exceed the evaluation horizon")
        if (self.increment_per_overload_hour is None) != (self.calibration_source is None):
            raise ValueError("calibration rate and source must be supplied together")
        return self


class AssetStressHistory(BaseModel):
    asset_id: str
    status: Literal["EVALUATED", "NOT_EVALUATED"]
    overload_hours: float
    observed_hours: float
    missing_rating_hours: float
    horizon_hours: float
    lambda_base: float
    lambda_adjusted: float | None
    lambda_unit: str
    calibration_source: str | None
    reason: str | None = None


def evaluate_stress(data: StressInput) -> AssetStressHistory:
    """Apply a caller-supplied linear exposure factor, not a native DSS result."""
    observed = sum(i.duration_hours for i in data.intervals if i.utilization is not None)
    missing = sum(i.duration_hours for i in data.intervals if i.utilization is None)
    overloaded = sum(i.duration_hours for i in data.intervals if i.utilization is not None and i.utilization > 1)
    reason = None
    if data.asset_type == "transformer":
        reason = "Transformer thermal ageing requires a validated temperature model."
    elif missing or abs(observed - data.horizon_hours) > 1e-9:
        reason = "The evaluation horizon has missing or unrated intervals."
    elif data.increment_per_overload_hour is None:
        reason = "No sourced overload calibration was supplied."
    adjusted = None if reason else data.lambda_base * (1 + overloaded * data.increment_per_overload_hour)
    return AssetStressHistory(
        asset_id=data.asset_id, status="NOT_EVALUATED" if reason else "EVALUATED",
        overload_hours=overloaded, observed_hours=observed, missing_rating_hours=missing,
        horizon_hours=data.horizon_hours, lambda_base=data.lambda_base,
        lambda_adjusted=adjusted, lambda_unit=data.lambda_unit,
        calibration_source=data.calibration_source, reason=reason,
    )


def stress_from_qsts(steps, *, asset_id: str, horizon_hours: float, lambda_base: float,
                     lambda_unit: str, increment_per_overload_hour: float, calibration_source: str):
    """Derive exposure from confirmed, consecutive OpenDSS line observations."""
    intervals = []
    previous_end = None
    for step in steps:
        if not step.converged or step.interval_start_utc is None or step.interval_end_utc is None:
            raise ValueError("QSTS steps must be converged and timestamped")
        if previous_end is not None and step.interval_start_utc != previous_end:
            raise ValueError("QSTS intervals must be consecutive and non-overlapping")
        duration = (step.interval_end_utc - step.interval_start_utc).total_seconds() / 3600
        if step.duration_hours is None or abs(duration - step.duration_hours) > 1e-9:
            raise ValueError("QSTS interval duration does not match its timestamps")
        matching = [asset for asset in (step.assets or []) if asset.asset_id.casefold() == asset_id.casefold()]
        if len(matching) != 1:
            raise ValueError("Expected exactly one observation for the asset in each step")
        intervals.append(StressInterval(duration_hours=duration, utilization=matching[0].utilization))
        previous_end = step.interval_end_utc
    return evaluate_stress(StressInput(asset_id=asset_id, asset_type="line", intervals=intervals,
        horizon_hours=horizon_hours, lambda_base=lambda_base, lambda_unit=lambda_unit,
        increment_per_overload_hour=increment_per_overload_hour, calibration_source=calibration_source))
