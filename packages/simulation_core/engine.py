from __future__ import annotations

import hashlib
import json
import math
import statistics
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psutil
from altdss import altdss

from packages.contracts.errors import SwitchNotFoundError
from packages.contracts.interactive import (
    InteractiveStepResult,
    NetworkBranch,
    StorageResult,
    SwitchAction,
    SwitchState,
)
from packages.contracts.models import (
    AssetTelemetry,
    ComplexValue,
    ModelSummary,
    QSTSConfig,
    QSTSResult,
    QSTSStepResult,
    SolveResponse,
)
from packages.simulation_core.qsts_profiles import qsts_profile

_ENGINE_LOAD_LOCK = threading.Lock()


def _complex_values(raw: list[float] | tuple[float, ...]) -> list[ComplexValue]:
    values: list[ComplexValue] = []
    for i in range(0, len(raw), 2):
        real = float(raw[i])
        imag = float(raw[i + 1])
        magnitude = math.hypot(real, imag)
        angle_deg = math.degrees(math.atan2(imag, real))
        values.append(
            ComplexValue(
                real=real,
                imag=imag,
                magnitude=magnitude,
                angle_deg=angle_deg,
            )
        )
    return values


def _percentile(values: list[float], percentile: float) -> float:
    if len(values) == 1:
        return values[0]
    position = (len(values) - 1) * percentile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return values[lower]
    fraction = position - lower
    return values[lower] + (values[upper] - values[lower]) * fraction


@dataclass
class QSTSSequence:
    config: QSTSConfig
    profile: list[float] | None
    process: psutil.Process
    completed: int = 0
    rss_mb: float = 0.0
    overload_hours: dict[str, float] = field(default_factory=dict)


class OpenDSSContextEngine:
    """
    One isolated OpenDSS/AltDSS memory context.

    The important line for the Week 4 acceptance criterion is:
        self._ctx = altdss.NewContext()

    Each instance owns a different engine context.
    """

    def __init__(
        self, topology_path: Path, load_multiplier: float = 1.0, *, model_commands: list[str] | None = None
    ) -> None:
        # AltDSS changes the process working directory while resolving relative
        # Redirect statements. Serialize only model loading to avoid races.
        with _ENGINE_LOAD_LOCK:
            self._ctx = altdss.NewContext()
            self._topology_path = topology_path.resolve()
            self._ctx("Clear")
            if model_commands is None:
                self._ctx.Settings.AllowChangeDir = True
                self._ctx(f'Redirect "{self._topology_path.as_posix()}"')
            else:
                self._ctx.Settings.AllowChangeDir = False
                self._ctx.Settings.AllowDOScmd = False
                self._ctx.Settings.AllowEditor = False
                try:
                    self._ctx(model_commands + ["MakeBusList"])
                except Exception:
                    with suppress(Exception):
                        self.close()
                    raise
            self._ctx.Solution.LoadMult = load_multiplier
        self._storage_requests = {}
        from packages.simulation_core.reliability import model_reliability_inputs
        self._model_reliability_inputs = model_reliability_inputs(self._ctx)
        definitions = [obj.to_json() for group in (self._ctx.Line, self._ctx.Transformer, self._ctx.Load,
            self._ctx.Storage, self._ctx.PVSystem, self._ctx.EnergyMeter, self._ctx.Fuse,
            self._ctx.Recloser, self._ctx.Relay, self._ctx.StorageController, self._ctx.InvControl) for obj in group]
        self.model_fingerprint = hashlib.sha256(json.dumps(sorted(definitions)).encode()).hexdigest()
        self.engine_version = str(self._ctx.Version())

    @property
    def identity(self) -> int:
        """Python identity used only by automated isolation tests."""
        return id(self._ctx)

    @property
    def load_multiplier(self) -> float:
        return float(self._ctx.Solution.LoadMult)

    def set_load_multiplier(self, load_multiplier: float) -> None:
        self._ctx.Solution.LoadMult = load_multiplier

    def set_storage_power(self, element: str, bus: str, kw: float) -> StorageResult:
        if not element.casefold().startswith("storage."):
            return StorageResult(status="NOT_SUPPORTED", element=element, requested_kw=kw)
        matches = [s for s in self._ctx.Storage if s.Enabled and s.FullName().casefold() == element.casefold()]
        if not matches:
            return StorageResult(status="MISSING_DEVICE", element=element, requested_kw=kw)
        storage = matches[0]
        if any(c.Enabled for c in self._ctx.StorageController) or any(c.Enabled for c in self._ctx.InvControl):
            return StorageResult(status="NOT_SUPPORTED", element=element, requested_kw=kw,
                                 message="Active StorageController/InvControl requires explicit coordination")
        if storage.Bus1.split(".")[0].casefold() != bus.split(".")[0].casefold():
            return StorageResult(status="NOT_SUPPORTED", element=element, requested_kw=kw, message="Bus mismatch")
        if abs(kw) > storage.kWRated:
            return StorageResult(status="NOT_SUPPORTED", element=element, requested_kw=kw, message="Exceeds kW rating")
        storage.DispMode_str = "external"
        storage.kW = kw
        storage.State_str = "discharging" if kw > 0 else "charging" if kw < 0 else "idling"
        self._storage_requests[storage.FullName().casefold()] = kw
        # SolveSnap confirms electrical output without advancing the daily clock.
        self._ctx.Solution.SolveSnap()
        power = sum(storage.Powers()[:storage.NumPhases()])
        capacity = float(storage.kWhRated)
        return StorageResult(status="APPLIED", element=storage.FullName(), requested_kw=kw,
            applied_kw=float(storage.kW), soc_kwh=float(storage.kWhStored), capacity_kwh=capacity,
            observed_kw=-float(power.real), soc_percent=100 * float(storage.kWhStored) / capacity if capacity > 0 else None,
            state=storage.State_str, converged=bool(self._ctx.Solution.Converged))

    def model_summary(self, topology: str) -> ModelSummary:
        classic = self._ctx.to_dss_python()
        circuit = classic.ActiveCircuit
        node_names = list(circuit.AllNodeNames)
        return ModelSummary(
            topology=topology,
            num_buses=len(list(circuit.AllBusNames)),
            num_nodes=len(node_names),
            node_names=node_names,
            model_fingerprint=self.model_fingerprint, engine_version=self.engine_version,
            model_validation={"status": "MISSING_MODEL_DATA" if self._model_reliability_inputs[1] else "READY",
                "scope": "explicit_reliability_properties", "missing": self._model_reliability_inputs[1],
                "zone_validation": "NOT_EVALUATED", "transformer_thermal_ageing": "NOT_EVALUATED"},
        )

    def _terminals(self, obj, buses):
        circuit = self._ctx.to_dss_python().ActiveCircuit
        phases, conductors = obj.NumPhases(), obj.NumConductors()
        amps, volts, powers = obj.Currents(), obj.Voltages(), obj.Powers()
        terminals = []
        for i, bus in enumerate(buses):
            circuit.SetActiveBus(bus.split(".")[0])
            base = float(circuit.ActiveBus.kVBase) * 1000
            indices = slice(i * conductors, i * conductors + phases)
            terminals.append({"terminal": i + 1, "bus": bus,
                "currents_a": [float(abs(v)) for v in amps[indices]],
                "voltages_v": [float(abs(v)) for v in volts[indices]],
                "voltages_pu": [float(abs(v)) / base for v in volts[indices]] if base > 0 else None,
                "power_kw": float(sum(powers[indices]).real), "power_kvar": float(sum(powers[indices]).imag)})
        return terminals

    def close(self) -> None:
        """Release the native circuit before the session is removed."""
        self._ctx("Clear")
        self._ctx = None

    def solve(self, session_id: str, topology: str) -> SolveResponse:
        start = time.perf_counter()

        # Snapshot power flow.
        self._ctx("Set mode=snapshot")
        self._ctx.Solution.Solve()

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        converged = bool(self._ctx.Solution.Converged)

        # Use DSS-Python compatibility view over THE SAME context for classic
        # circuit arrays and active-element currents.
        classic = self._ctx.to_dss_python()
        circuit = classic.ActiveCircuit

        node_names = list(circuit.AllNodeNames)
        voltage_values = _complex_values(list(circuit.AllBusVolts))
        voltages = {
            node: value for node, value in zip(node_names, voltage_values, strict=False)
        }

        currents: dict[str, list[ComplexValue]] = {}
        for element_name in list(circuit.AllElementNames):
            circuit.SetActiveElement(element_name)
            raw_currents = list(circuit.ActiveCktElement.Currents)
            currents[element_name] = _complex_values(raw_currents)

        # OpenDSS total power convention is power delivered INTO the circuit,
        # hence values are normally negative for a consuming feeder.
        total_power = self._ctx.TotalPower()

        return SolveResponse(
            session_id=session_id,
            topology=topology,
            converged=converged,
            elapsed_ms=round(elapsed_ms, 3),
            load_multiplier=self.load_multiplier,
            total_power_kw=float(total_power.real),
            total_power_kvar=float(total_power.imag),
            voltages=voltages,
            currents=currents,
        )

    def begin_qsts(self, config: QSTSConfig, process: psutil.Process | None = None) -> QSTSSequence:
        """Initialize daily mode once. Subsequent steps retain the solution and controls."""
        self._ctx(f"Set mode=daily stepsize={config.step_minutes}m number=1 controlmode=time")
        profile = config.load_multipliers
        if profile is None:
            profile = qsts_profile(
                config.profile_source, config.total_steps, config.step_minutes, config.load_multiplier,
            )
        return QSTSSequence(config, profile, process if process is not None else psutil.Process())

    def advance_qsts(self, sequence: QSTSSequence) -> QSTSStepResult:
        if sequence.completed >= sequence.config.total_steps:
            raise ValueError("El QSTS ya completó todos sus pasos.")
        if sequence.profile is not None:
            self._ctx.Solution.LoadMult = sequence.profile[sequence.completed]
        started_at = time.perf_counter()
        storage_before = {s.FullName(): float(s.kWhStored) for s in self._ctx.Storage if s.Enabled}
        self._ctx.Solution.Solve()
        solve_ms = (time.perf_counter() - started_at) * 1000.0
        circuit = self._ctx.to_dss_python().ActiveCircuit
        voltage_pu = [float(value) for value in circuit.AllBusVmagPu]
        sequence.rss_mb = sequence.process.memory_info().rss / 1024**2
        sequence.completed += 1
        simulated_minutes = sequence.completed * sequence.config.step_minutes
        power = self._ctx.TotalPower()
        storage_states = []
        for s in self._ctx.Storage:
            if not s.Enabled:
                continue
            capacity, after = float(s.kWhRated), float(s.kWhStored)
            reserve = capacity * float(s.pctReserve) / 100
            storage_states.append({"asset_id": s.FullName(), "requested_kw": self._storage_requests.get(s.FullName().casefold()),
                "applied_kw": float(s.kW), "observed_kw": -float(sum(s.Powers()[:s.NumPhases()]).real),
                "soc_before_kwh": storage_before[s.FullName()], "soc_after_kwh": after,
                "soc_before_percent": 100 * storage_before[s.FullName()] / capacity,
                "soc_after_percent": 100 * after / capacity, "capacity_kwh": capacity, "reserve_kwh": reserve,
                "rated_kw": float(s.kWRated), "inverter_kva": float(s.kVA),
                "charge_efficiency_percent": float(s.pctEffCharge), "discharge_efficiency_percent": float(s.pctEffDischarge),
                "idle_losses_percent": float(s.pctIdlingkW), "state": s.State_str,
                "duration_hours": sequence.config.step_minutes / 60,
                "active_constraints": (["RESERVE"] if after <= reserve + 1e-6 else []) +
                                   (["CAPACITY"] if after >= capacity - 1e-6 else []), "source": "OpenDSS"})
        extra = {"storage": storage_states, "pv": [{"asset_id": p.FullName(),
                     "observed_kw": -float(sum(p.Powers()[:p.NumPhases()]).real), "source": "OpenDSS"}
                     for p in self._ctx.PVSystem if p.Enabled]}
        if sequence.config.telemetry:
            start = sequence.config.simulation_start + timedelta(minutes=(sequence.completed - 1) * sequence.config.step_minutes)
            end = start + timedelta(minutes=sequence.config.step_minutes)
            assets = []
            for line in self._ctx.Line:
                if not line.Enabled:
                    continue
                phases = line.NumPhases()
                currents = [float(abs(value)) for value in line.Currents()[:phases]]
                power_in = sum(line.Powers()[:phases])
                losses = line.Losses()
                rating = float(line.NormAmps)
                explicit_rating = "normamps" in {k.casefold() for k in json.loads(line.to_json())}
                if not explicit_rating:
                    rating = 0
                assets.append(AssetTelemetry(asset_id=line.FullName(), bus_from=line.Bus1,
                    rating_provenance="compiled_explicit" if explicit_rating else "DEFAULT_OR_INHERITANCE_UNVERIFIED",
                    terminals=self._terminals(line, [line.Bus1, line.Bus2]),
                    bus_to=line.Bus2, currents_a=currents, rating_a=rating if rating > 0 else None,
                    utilization=max(currents) / rating if rating > 0 and currents else None,
                    power_kw=float(power_in.real), power_kvar=float(power_in.imag),
                    losses_kw=float(losses.real) / 1000, losses_kvar=float(losses.imag) / 1000))
            for transformer in self._ctx.Transformer:
                if not transformer.Enabled:
                    continue
                phases, conductors = transformer.NumPhases(), transformer.NumConductors()
                explicit_rating = "kva" in {k.casefold() for k in json.loads(transformer.to_json())}
                powers, amps = transformer.Powers(), transformer.Currents()
                windings = []
                for i, (bus, kv, kva, conn) in enumerate(zip(transformer.Buses, transformer.kVs,
                                                            transformer.kVAs, transformer.Conns_str, strict=True)):
                    indices = slice(i * conductors, i * conductors + phases)
                    apparent = sum(abs(p) for p in powers[indices])
                    windings.append({"winding": i + 1, "bus": bus, "connection": conn, "rated_kv": float(kv),
                        "rating_kva": float(kva), "observed_kva": float(apparent),
                        "currents_a": [float(abs(a)) for a in amps[indices]],
                        "utilization": float(apparent / kva) if kva > 0 and explicit_rating else None})
                power_in, losses = sum(powers[:phases]), transformer.Losses()
                assets.append(AssetTelemetry(asset_id=transformer.FullName(), asset_type="Transformer",
                    rating_provenance="compiled_explicit" if explicit_rating else "DEFAULT_OR_INHERITANCE_UNVERIFIED",
                    terminals=self._terminals(transformer, transformer.Buses),
                    windings=windings, bus_from=transformer.Buses[0], bus_to=transformer.Buses[1],
                    currents_a=windings[0]["currents_a"], rating_a=None,
                    utilization=max(w["utilization"] for w in windings) if all(w["utilization"] is not None for w in windings) else None,
                    power_kw=float(power_in.real), power_kvar=float(power_in.imag),
                    losses_kw=float(losses.real) / 1000, losses_kvar=float(losses.imag) / 1000))
            for asset in assets:
                if asset.utilization is not None:
                    asset.overload = asset.utilization > 1
                    asset.overload_intensity_pu = max(0, asset.utilization - 1)
                    sequence.overload_hours[asset.asset_id] = sequence.overload_hours.get(asset.asset_id, 0) + (
                        sequence.config.step_minutes / 60 if asset.overload else 0)
                    asset.overload_hours = sequence.overload_hours[asset.asset_id]
            extra.update(interval_start_utc=start.astimezone(UTC), interval_end_utc=end.astimezone(UTC),
                         interval_start_local=start, duration_hours=sequence.config.step_minutes / 60,
                         measured_at_utc=datetime.now(UTC), assets=assets)
        return QSTSStepResult(
            step=sequence.completed,
            simulated_minutes=simulated_minutes,
            simulated_hour=simulated_minutes / 60,
            opendss_hour=float(self._ctx.Solution.Hour),
            opendss_time_of_step_us=float(self._ctx.Solution.TimeOfStep),
            converged=bool(self._ctx.Solution.Converged),
            solve_ms=round(solve_ms, 3),
            load_multiplier=self.load_multiplier,
            total_kw=float(power.real),
            total_kvar=float(power.imag),
            min_voltage_pu=min(voltage_pu) if voltage_pu else None,
            max_voltage_pu=max(voltage_pu) if voltage_pu else None,
            solution_iterations=int(self._ctx.Solution.Iterations),
            rss_mb=round(sequence.rss_mb, 3),
            **extra,
        )

    def advance_interactive(self, sequence: QSTSSequence) -> InteractiveStepResult:
        step = self.advance_qsts(sequence)
        losses = self._ctx.Losses()
        return InteractiveStepResult(
            **step.model_dump(), loss_kw=float(losses.real) / 1000, loss_kvar=float(losses.imag) / 1000,
        )

    def branch_catalog(self) -> tuple[list[NetworkBranch], dict[str, str]]:
        controlled = {
            control.SwitchedObj_str.casefold() for control in self._ctx.SwtControl if control.Enabled
        }
        branches = []
        switches = {}
        for line in self._ctx.Line:
            if not line.Enabled:
                continue
            element = line.FullName()
            if line.Switch or element.casefold() in controlled:
                switches[element.casefold()] = element
            branches.append(NetworkBranch(
                element=element, bus_from=line.Bus1.split(".", 1)[0], bus_to=line.Bus2.split(".", 1)[0],
            ))
        for transformer in self._ctx.Transformer:
            if not transformer.Enabled:
                continue
            buses = transformer.Buses
            for bus in buses[1:]:
                branches.append(NetworkBranch(
                    element=transformer.FullName(), bus_from=buses[0].split(".", 1)[0],
                    bus_to=bus.split(".", 1)[0],
                ))
        return branches, switches

    def switch_state(self, element: str) -> SwitchState:
        circuit = self._ctx.to_dss_python().ActiveCircuit
        if circuit.SetActiveElement(element) < 0:
            raise SwitchNotFoundError("No se encontró el interruptor en OpenDSS.")
        active = circuit.ActiveCktElement
        open_conductors = [
            [bool(active.IsOpen(terminal, phase)) for phase in range(1, active.NumConductors + 1)]
            for terminal in range(1, active.NumTerminals + 1)
        ]
        disconnected = [any(terminals) for terminals in zip(*open_conductors, strict=True)]
        status = "open" if all(disconnected) else "partial" if any(disconnected) else "closed"
        return SwitchState(element=element, status=status, open_conductors=open_conductors)

    def operate_switch(self, element: str, action: SwitchAction) -> SwitchState:
        circuit = self._ctx.to_dss_python().ActiveCircuit
        if circuit.SetActiveElement(element) < 0:
            raise SwitchNotFoundError("No se encontró el interruptor en OpenDSS.")
        active = circuit.ActiveCktElement
        operate = active.Open if action == "open" else active.Close
        for terminal in range(1, active.NumTerminals + 1):
            operate(terminal, 0)
        return self.switch_state(element)

    def solve_qsts(
        self,
        config: QSTSConfig,
        progress_callback: Callable[[QSTSStepResult, int, int], None] | None = None,
    ) -> QSTSResult:
        """Run QSTS steps on this engine's already-loaded OpenDSS context."""
        process = psutil.Process()
        rss_start_mb = process.memory_info().rss / 1024**2
        rss_peak_mb = rss_start_mb
        started_at = time.perf_counter()
        step_results: list[QSTSStepResult] = []

        sequence = self.begin_qsts(config, process)
        for step in range(1, config.total_steps + 1):
            step_result = self.advance_qsts(sequence)
            rss_peak_mb = max(rss_peak_mb, sequence.rss_mb)
            step_results.append(step_result)
            if progress_callback is not None:
                progress_callback(step_result, step, config.total_steps)

        solve_times = sorted(result.solve_ms for result in step_results)
        elapsed_ms = (time.perf_counter() - started_at) * 1000.0
        return QSTSResult(
            config=config,
            total_steps=len(step_results),
            converged_steps=sum(result.converged for result in step_results),
            failed_steps=sum(not result.converged for result in step_results),
            elapsed_ms=round(elapsed_ms, 3),
            solve_mean_ms=round(statistics.mean(solve_times), 3),
            solve_p50_ms=round(_percentile(solve_times, 0.50), 3),
            solve_p95_ms=round(_percentile(solve_times, 0.95), 3),
            solve_max_ms=max(solve_times),
            rss_start_mb=round(rss_start_mb, 3),
            rss_peak_mb=round(rss_peak_mb, 3),
            steps=step_results,
        )
