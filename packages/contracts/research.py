"""Versioned research contract; only typed simulated controls, never DSS text."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.models import QSTSConfig


class StressPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    selection: Literal["minimum", "midpoint", "maximum"] = "midpoint"
    interpretation: Literal["NOT_CALIBRATED", "EQ4_ANNUAL_RATE_ASSUMPTION"] = (
        "NOT_CALIBRATED"
    )
    below_ten_percent: Literal["NOT_CALIBRATED", "slight_upper_bound"] = (
        "NOT_CALIBRATED"
    )
    source: str = "User-provided manuscript, Table I and equation 4"


class StoragePlan(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    element: str = Field(pattern=r"(?i)^storage\.[\w-]+$")
    bus: str = Field(min_length=1)
    kw: list[float] = Field(
        max_length=17568, description="Native sign: positive discharge"
    )


class ThermalTrace(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    source: str = Field(min_length=1)
    method: str = Field(
        min_length=1, description="Measured or independently validated hotspot method"
    )
    hotspot_c: list[float]
    baseline_hotspot_c: list[float]


class StudySpec(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    command_id: UUID
    scenario: str = Field(min_length=1, max_length=80, pattern=r"^[\w-]+$")
    config: QSTSConfig
    plans: list[StoragePlan] = Field(default_factory=list, max_length=608)
    stress_policy: StressPolicy = Field(default_factory=StressPolicy)
    thermal_traces: dict[str, ThermalTrace] = Field(default_factory=dict)
    voltage_min_pu: float = Field(default=0.95, gt=0, lt=1.5)
    voltage_max_pu: float = Field(default=1.05, gt=0, lt=1.5)
    validity: Literal[
        "EXPERIMENTAL", "PUBLIC_TEST_FEEDER_WITH_ASSUMPTIONS", "ORIGINAL_DATA_IMPORTED"
    ] = "EXPERIMENTAL"

    @model_validator(mode="after")
    def aligned(self):
        if self.voltage_min_pu >= self.voltage_max_pu:
            raise ValueError("Voltage limits must form a positive interval")
        if not self.config.telemetry or self.config.total_steps > 17568:
            raise ValueError(
                "Research requires timestamped telemetry and at most 17568 sequential steps"
            )
        keys = [p.element.casefold() for p in self.plans]
        if len(keys) != len(set(keys)) or any(
            len(p.kw) != self.config.total_steps for p in self.plans
        ):
            raise ValueError("Duplicate resources or unaligned Storage plan")
        if any(
            len(t.hotspot_c) != self.config.total_steps
            or len(t.baseline_hotspot_c) != self.config.total_steps
            for t in self.thermal_traces.values()
        ):
            raise ValueError("Thermal traces must cover the same full calendar")
        return self


class ResearchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["research"] = "research"
    operation: Literal[
        "preflight",
        "storage_state",
        "start",
        "status",
        "asset_series",
        "cancel",
        "capabilities",
    ]
    study: StudySpec | None = None
    job_id: UUID | None = None
    asset_id: str | None = None
    after_step: int = Field(default=0, ge=0)
    limit: int = Field(default=96, ge=1, le=1000)
