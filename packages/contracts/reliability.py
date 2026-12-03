from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AssetReliabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    element: str = Field(min_length=1)
    fault_rate: float = Field(ge=0, description="OpenDSS line FaultRate, failures per unit length per year")
    repair_hours: float = Field(gt=0)
    permanent_percent: float = Field(ge=0, le=100)


class ReliabilityInputs(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    meter: str = Field(min_length=1)
    assets: list[AssetReliabilityInput] = Field(min_length=1)
    assume_restoration: bool = False
    source: str = Field(min_length=1, description="Source of rates, customer counts and protection assumptions")
    expected_customers: int = Field(gt=0)


class MeterZone(BaseModel):
    meter: str
    customers: int
    saidi_hours_per_customer_year: float
    saifi_interruptions_per_customer_year: float


class ReliabilityResult(BaseModel):
    status: Literal["ZONE_ONLY", "MISSING_DATA"]
    source: str
    horizon: Literal["annual"] = "annual"
    assume_restoration: bool
    zone: MeterZone | None = None
    reason: str | None = None


class ThermalHistoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    run_id: str
    asset_id: str = Field(min_length=1)
    horizon_hours: float = Field(gt=0)
    lambda_base: float = Field(ge=0)
    lambda_unit: Literal["failures/year", "failures/mile/year"]
    increment_per_overload_hour: float = Field(ge=0)
    calibration_source: str = Field(min_length=1)
