"""Native annual reliability; defaults are never certified as feeder data."""

import json
import math

from packages.contracts.reliability import (
    MeterZone,
    ReliabilityInputs,
    ReliabilityResult,
)


def model_reliability_inputs(ctx):
    """Read compiled properties, including Redirect/Compile; fail closed on defaults.

    AltDSS Obj_ToJSON(0) serializes explicitly assigned properties. File-level
    provenance is unavailable in this API, so source_file is deliberately null.
    """
    missing, assets = [], []
    for group, unit in ((ctx.Line, "failures/line-length-unit/year"),
                        (ctx.Transformer, "failures/equipment/year")):
        for obj in group:
            if not obj.Enabled:
                continue
            explicit = {k.casefold() for k in json.loads(obj.to_json())}
            if obj.FullName().casefold().startswith("line.") and obj.Units.name == "none":
                missing.append({"element": obj.FullName(), "field": "Units", "expected_unit": "line length unit",
                                "source_file": None, "reason": "FaultRate requires an identified length unit"})
            for field, expected in (("FaultRate", unit), ("Repair", "h"), ("pctPerm", "%")):
                if field.casefold() not in explicit:
                    missing.append({"element": obj.FullName(), "field": field, "expected_unit": expected,
                                        "source_file": None, "reason": "Not explicitly declared in compiled model"})
                else:
                    value = float(getattr(obj, field))
                    valid = math.isfinite(value) and (value >= 0 if field == "FaultRate" else value > 0 if field == "Repair" else 0 <= value <= 100)
                    if not valid:
                        missing.append({"element": obj.FullName(), "field": field, "expected_unit": expected,
                                        "source_file": None, "reason": "Invalid explicit reliability parameter"})
            assets.append({"element": obj.FullName(), "fault_rate": float(obj.FaultRate),
                               "repair_hours": float(obj.Repair), "permanent_percent": float(obj.pctPerm)})
    for load in ctx.Load:
        if load.Enabled and ("numcust" not in {k.casefold() for k in json.loads(load.to_json())}
                             or load.NumCust <= 0):
            missing.append({"element": load.FullName(), "field": "NumCust", "expected_unit": "customers",
                                "source_file": None, "reason": "Positive explicit customer count required"})
    if not any(x.Enabled for x in ctx.Load):
        missing.append({"element": "Load", "field": "NumCust", "expected_unit": "customers",
                            "source_file": None, "reason": "No enabled customers"})
    meters = [m for m in ctx.EnergyMeter if m.Enabled]
    if not meters:
        missing.append({"element": "EnergyMeter", "field": "zone", "expected_unit": "disjoint coverage",
                            "source_file": None, "reason": "At least one enabled EnergyMeter required"})
    if missing:
        return None, missing
    return ReliabilityInputs(meter=meters[0].Name, assets=assets,
                             expected_customers=sum(int(x.NumCust) for x in ctx.Load if x.Enabled),
                             source="DSS compiled explicit properties (AltDSS Obj_ToJSON)"), []


def evaluate_reliability(ctx, data: ReliabilityInputs | None = None, *, model_inputs=None) -> ReliabilityResult:
    from_model = data is None
    if from_model:
        data, absent = model_inputs if model_inputs is not None else model_reliability_inputs(ctx)
        if absent:
            return ReliabilityResult(status="MISSING_MODEL_DATA", source="compiled DSS model",
                                     assume_restoration=False, missing=absent)
    def missing(reason):
        return ReliabilityResult(status="MISSING_DATA", source=data.source,
                                 assume_restoration=data.assume_restoration, reason=reason)

    meters = [meter for meter in ctx.EnergyMeter if meter.Enabled]
    if not meters or (not from_model and (len(meters) != 1 or meters[0].Name.casefold() != data.meter.casefold())):
        return missing("Explicit overrides require exactly one selected meter; use model inputs for disjoint zones.")
    classic = ctx.to_dss_python().ActiveCircuit
    if classic.Topology.NumLoops:
        return missing("Native reliability requires a verified radial circuit.")
    if not any(obj.Enabled for group in (ctx.Fuse, ctx.Recloser, ctx.Relay) for obj in group):
        return missing("An enabled protection device is required.")
    lines = {obj.FullName().casefold(): obj for group in (ctx.Line, ctx.Transformer)
             for obj in group if obj.Enabled}
    supplied = {item.element.casefold(): item for item in data.assets}
    if len(supplied) != len(data.assets) or set(supplied) != set(lines):
        return missing("Explicit reliability inputs are required for every enabled line and transformer, without duplicates.")
    zone_loads, covered_branches, covered_loads = [], set(), set()
    for meter in meters:
        classic.Meters.Name = meter.Name
        branches = {str(x).casefold() for x in classic.Meters.AllBranchesInZone}
        loads = [x for x in meter.Loads() if x.Enabled]
        names = {x.FullName().casefold() for x in loads}
        if not names or covered_loads & names or covered_branches & branches:
            return missing("Empty or overlapping meter zones cannot be aggregated.")
        covered_branches.update(branches)
        covered_loads.update(names)
        zone_loads.append((meter, loads))
    all_loads = [load for load in ctx.Load if load.Enabled]
    if covered_loads != {load.FullName().casefold() for load in all_loads} or not set(lines) <= covered_branches:
        return missing("Meter zone does not cover every enabled load.")
    customers = sum(int(load.NumCust) for load in all_loads)
    if any(int(load.NumCust) <= 0 for load in all_loads) or customers != data.expected_customers:
        return missing("Customer counts are missing or do not match the declared total.")
    previous = [(line, line.FaultRate, line.Repair, line.pctPerm) for line in lines.values()]
    try:
        for key, line in lines.items():
            item = supplied[key]
            line.FaultRate = item.fault_rate
            line.Repair = item.repair_hours
            line.pctPerm = item.permanent_percent
        zones = []
        for meter, loads in zone_loads:
            meter.DoReliabilityCalc(data.assume_restoration)
            zones.append(MeterZone(meter=meter.Name, customers=sum(int(x.NumCust) for x in loads),
                         saidi_hours_per_customer_year=float(meter.SAIDI),
                         saifi_interruptions_per_customer_year=float(meter.SAIFI)))
        zone = zones[0] if len(zones) == 1 else MeterZone(meter="customer_weighted_disjoint_zones", customers=customers,
            saidi_hours_per_customer_year=sum(z.customers * z.saidi_hours_per_customer_year for z in zones) / customers,
            saifi_interruptions_per_customer_year=sum(z.customers * z.saifi_interruptions_per_customer_year for z in zones) / customers)
        return ReliabilityResult(status="ZONE_ONLY", source=data.source,
                                 assume_restoration=data.assume_restoration, zone=zone,
                                 parameters=[{**item.model_dump(), "fault_rate_unit":
                                     f"failures/{lines[item.element.casefold()].Units.name}/year"
                                     if item.element.casefold().startswith("line.") else "failures/equipment/year"}
                                     for item in data.assets],
                                 zones=zones,
                                 provenance="compiled_explicit" if from_model else "caller_supplied_override")
    finally:
        for line, rate, repair, permanent in previous:
            line.FaultRate, line.Repair, line.pctPerm = rate, repair, permanent
