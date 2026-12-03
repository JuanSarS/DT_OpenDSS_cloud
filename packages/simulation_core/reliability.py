"""Conservative zonal native calculation in an already isolated DSS context."""

from packages.contracts.reliability import MeterZone, ReliabilityInputs, ReliabilityResult


def evaluate_reliability(ctx, data: ReliabilityInputs) -> ReliabilityResult:
    def missing(reason):
        return ReliabilityResult(status="MISSING_DATA", source=data.source,
                                 assume_restoration=data.assume_restoration, reason=reason)

    meters = [meter for meter in ctx.EnergyMeter if meter.Enabled]
    # Multiple zones can overlap. Refuse until coverage has been verified.
    if len(meters) != 1 or meters[0].Name.casefold() != data.meter.casefold():
        return missing("Exactly one enabled, explicitly selected energy meter is required.")
    if not any(obj.Enabled for group in (ctx.Fuse, ctx.Recloser, ctx.Relay) for obj in group):
        return missing("An enabled protection device is required.")
    lines = {line.FullName().casefold(): line for line in ctx.Line if line.Enabled}
    supplied = {item.element.casefold(): item for item in data.assets}
    if len(supplied) != len(data.assets) or set(supplied) != set(lines):
        return missing("Explicit reliability inputs are required for every enabled line, without duplicates.")
    if any(obj.Enabled for obj in ctx.Transformer):
        return missing("Transformer reliability inputs are not yet supported.")
    meter = meters[0]
    loads = list(meter.Loads())
    all_loads = [load for load in ctx.Load if load.Enabled]
    if not loads or {load.FullName().casefold() for load in loads} != {load.FullName().casefold() for load in all_loads}:
        return missing("Meter zone does not cover every enabled load.")
    customers = sum(int(load.NumCust) for load in loads)
    if any(int(load.NumCust) <= 0 for load in loads) or customers != data.expected_customers:
        return missing("Customer counts are missing or do not match the declared total.")
    previous = [(line, line.FaultRate, line.Repair, line.pctPerm) for line in lines.values()]
    try:
        for key, line in lines.items():
            item = supplied[key]
            line.FaultRate = item.fault_rate
            line.Repair = item.repair_hours
            line.pctPerm = item.permanent_percent
        meter.DoReliabilityCalc(data.assume_restoration)
        zone = MeterZone(meter=meter.Name, customers=customers,
                         saidi_hours_per_customer_year=float(meter.SAIDI),
                         saifi_interruptions_per_customer_year=float(meter.SAIFI))
        return ReliabilityResult(status="ZONE_ONLY", source=data.source,
                                 assume_restoration=data.assume_restoration, zone=zone)
    finally:
        for line, rate, repair, permanent in previous:
            line.FaultRate, line.Repair, line.pctPerm = rate, repair, permanent
