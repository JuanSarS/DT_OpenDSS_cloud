"""Bounded, worker-owned research jobs using the existing isolated native engine.

One context per scenario and sequential timesteps. SQLite commits are checkpoints
of evidence, not native-state snapshots: interrupted jobs are never blindly resumed.
"""

import hashlib
import json
import sqlite3
import threading
import time
import zlib
from pathlib import Path
from uuid import uuid4

import psutil

from packages.contracts.errors import InteractiveConflict
from packages.contracts.research import ResearchQuery
from packages.simulation_core.engine import OpenDSSContextEngine
from packages.simulation_core.reliability import (
    evaluate_reliability,
    model_reliability_inputs,
)
from packages.simulation_core.research_stress import (
    adjusted_line_rate,
    annual_hours,
    line_increment,
    transformer_rate,
)


def storage_state(engine):
    return [
        {
            "element": s.FullName(),
            "bus": s.Bus1,
            "rated_kw": float(s.kWRated),
            "capacity_kwh": float(s.kWhRated),
            "soc_kwh": float(s.kWhStored),
            "soc_percent": 100 * float(s.kWhStored) / s.kWhRated,
            "reserve_kwh": float(s.kWhRated * s.pctReserve / 100),
            "charge_efficiency_percent": float(s.pctEffCharge),
            "discharge_efficiency_percent": float(s.pctEffDischarge),
            "source": "OpenDSS",
        }
        for s in engine._ctx.Storage
        if s.Enabled
    ]


def preflight(engine):
    ctx = engine._ctx
    data, missing = model_reliability_inputs(ctx)
    for obj in ctx.Line:
        if obj.Enabled and (
            "normamps" not in {k.casefold() for k in json.loads(obj.to_json())}
            or obj.NormAmps <= 0
        ):
            missing.append(
                {
                    "element": obj.FullName(),
                    "field": "NormAmps",
                    "expected_unit": "A",
                    "source_file": None,
                    "reason": "Positive explicit research rating required",
                }
            )
    for s in ctx.Storage:
        if not s.Enabled:
            continue
        explicit = {k.casefold() for k in json.loads(s.to_json())}
        for name, unit in (
            ("kWRated", "kW"),
            ("kVA", "kVA"),
            ("kWhRated", "kWh"),
            ("kWhStored", "kWh"),
            ("pctReserve", "%"),
            ("pctEffCharge", "%"),
            ("pctEffDischarge", "%"),
            ("pctIdlingkW", "%"),
        ):
            if name.casefold() not in explicit and not (
                name == "kWhStored" and "pctstored" in explicit
            ):
                missing.append(
                    {
                        "element": s.FullName(),
                        "field": name,
                        "expected_unit": unit,
                        "source_file": None,
                        "reason": "Research requires explicit Storage parameters",
                    }
                )
    ctx.Solution.SolveSnap()
    reliability = evaluate_reliability(ctx, model_inputs=(data, missing))
    return {
        "status": "READY"
        if not missing and reliability.status == "ZONE_ONLY"
        else "MISSING_MODEL_DATA",
        "missing": missing,
        "zone_validation": reliability.model_dump(mode="json"),
        "model_fingerprint": engine.model_fingerprint,
        "engine_version": engine.engine_version,
        "customers": sum(int(x.NumCust) for x in ctx.Load if x.Enabled),
        "loads": len([x for x in ctx.Load if x.Enabled]),
        "load_inventory": [
            {
                "asset_id": x.FullName(),
                "bus": x.Bus1,
                "customers": int(x.NumCust),
                "rated_kw": float(x.kW),
            }
            for x in ctx.Load
            if x.Enabled
        ],
        "lines": [
            {
                "element": x.FullName(),
                "length": float(x.Length),
                "length_unit": x.Units.name,
                "norm_amps": float(x.NormAmps),
                "fault_rate": float(x.FaultRate),
                "repair_h": float(x.Repair),
                "pct_perm": float(x.pctPerm),
            }
            for x in ctx.Line
            if x.Enabled
        ],
        "transformers": [
            {
                "element": x.FullName(),
                "buses": list(x.Buses),
                "kvs": list(x.kVs),
                "kvas": list(x.kVAs),
                "connections": list(x.Conns_str),
                "fault_rate": float(x.FaultRate),
                "repair_h": float(x.Repair),
                "pct_perm": float(x.pctPerm),
            }
            for x in ctx.Transformer
            if x.Enabled
        ],
        "storage": storage_state(engine),
        "branches": [x.model_dump() for x in engine.branch_catalog()[0]],
        "protection": [
            x.FullName()
            for group in (ctx.Fuse, ctx.Recloser, ctx.Relay)
            for x in group
            if x.Enabled
        ],
        "pv": [x.FullName() for x in ctx.PVSystem if x.Enabled],
        "thermal_method": "SUPPLIED_HOTSPOT_ONLY",
        "actuation": {"pv": "NOT_ACTUATED", "flexible_load": "NOT_ACTUATED"},
    }


class ResearchJobs:
    def __init__(self, root=None):
        self.root = Path(root or "data/runtime/research").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock, self._jobs, self._commands = threading.RLock(), {}, {}

    def query(self, session_id, runtime, command: ResearchQuery):
        if command.operation == "capabilities":
            return {
                "version": "research/v1",
                "max_steps": 17568,
                "max_storage": 608,
                "annual": True,
                "native_resume": False,
                "stress_calibration": "EXPLICIT_ASSUMPTION_REQUIRED",
            }
        if command.operation in {"preflight", "storage_state"}:
            if command.operation == "storage_state":
                return {
                    "storage": storage_state(runtime.engine),
                    "scope": "LIVE_SESSION_CONTEXT",
                }
            # A read must not change the interactive context, controls or SOC.
            e = OpenDSSContextEngine(
                runtime.topology_path,
                runtime.initial_load_multiplier,
                model_commands=runtime.model_commands,
            )
            try:
                return (
                    preflight(e)
                    if command.operation == "preflight"
                    else {"storage": storage_state(e), "scope": "INITIAL_MODEL_STATE"}
                )
            finally:
                e.close()
        if command.operation == "start":
            if command.study is None:
                raise ValueError("study is required")
            spec = command.study
            digest = hashlib.sha256(spec.model_dump_json().encode()).hexdigest()
            key = (session_id, str(spec.command_id))
            with self._lock:
                if key in self._commands:
                    job = self._jobs[self._commands[key]]
                    if job["request_sha256"] != digest:
                        raise InteractiveConflict(
                            "Study command_id reused with different input"
                        )
                    return self._public(job)
                if (
                    sum(
                        j["status"] in {"QUEUED", "RUNNING"}
                        for j in self._jobs.values()
                    )
                    >= 2
                ):
                    raise InteractiveConflict(
                        "Research admission limit: two independent jobs per worker"
                    )
                jid = str(uuid4())
                job = {
                    "job_id": jid,
                    "session_id": session_id,
                    "status": "QUEUED",
                    "completed_steps": 0,
                    "scenario": spec.scenario,
                    "request_sha256": digest,
                    "cancel": threading.Event(),
                }
                self._jobs[jid], self._commands[key] = job, jid
                threading.Thread(
                    target=self._execute, args=(job, runtime, spec), daemon=True
                ).start()
                return self._public(job)
        with self._lock:
            job = self._jobs.get(str(command.job_id))
            if job is None or job["session_id"] != session_id:
                raise InteractiveConflict(
                    "Study not found in this session/worker; reconcile, do not replay"
                )
            if command.operation == "cancel":
                job["cancel"].set()
            if command.operation != "asset_series":
                return self._public(job)
            path = self.root / f"{job['job_id']}.sqlite"
            if not path.exists():
                return {"rows": [], "job_id": job["job_id"]}
        with sqlite3.connect(path) as db:
            rows = list(
                db.execute(
                    "SELECT step,payload FROM steps WHERE step>? ORDER BY step LIMIT ?",
                    (command.after_step, command.limit),
                )
            )
        decoded = [json.loads(zlib.decompress(row[1])) for row in rows]
        if command.asset_id:
            for row in decoded:
                row["assets"] = [
                    a
                    for a in row["assets"]
                    if a["asset_id"].casefold() == command.asset_id.casefold()
                ]
                row["storage"] = [
                    a
                    for a in row["storage"]
                    if a["asset_id"].casefold() == command.asset_id.casefold()
                ]
        return {
            "job_id": job["job_id"],
            "rows": decoded,
            "next_after_step": rows[-1][0] if rows else command.after_step,
        }

    @staticmethod
    def _public(job):
        return {k: v for k, v in job.items() if k != "cancel"}

    def _execute(self, job, runtime, spec):
        engine, start = None, time.perf_counter()
        cpu_start = time.process_time()
        try:
            job["status"] = "RUNNING"
            engine = OpenDSSContextEngine(
                runtime.topology_path,
                runtime.initial_load_multiplier,
                model_commands=runtime.model_commands,
            )
            initial = preflight(engine)
            job["preflight"] = initial
            if initial["status"] != "READY":
                job.update(status="MISSING_MODEL_DATA", missing=initial["missing"])
                return
            job["initial_storage"] = storage_state(engine)
            base, _ = engine._model_reliability_inputs
            base_indices = evaluate_reliability(
                engine._ctx, model_inputs=engine._model_reliability_inputs
            )
            sequence = engine.begin_qsts(spec.config)
            dt = spec.config.step_minutes / 60
            year = annual_hours(spec.config.simulation_start)
            full_year = (
                year is not None and abs(spec.config.duration_hours - year) < 1e-9
            )
            exposure, energies = {}, {"losses_kwh": 0.0, "throughput_ac_kwh": 0.0}
            min_v, max_v, converged, rss = 100.0, 0.0, 0, 0.0
            database = self.root / f"{job['job_id']}.sqlite"
            with sqlite3.connect(database) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute(
                    "CREATE TABLE steps(step INTEGER PRIMARY KEY,payload BLOB NOT NULL)"
                )
                for index in range(spec.config.total_steps):
                    if job["cancel"].is_set():
                        job["status"] = "CANCELLED"
                        return
                    commands = []
                    for plan in spec.plans:
                        reply = engine.set_storage_power(
                            plan.element, plan.bus, plan.kw[index]
                        )
                        commands.append(reply.model_dump())
                        if reply.status != "APPLIED" or not reply.converged:
                            job.update(
                                status="REJECTED",
                                reason=reply.model_dump(),
                                rejected_step=index,
                            )
                            return
                    step = engine.advance_interactive(sequence)
                    min_v, max_v = (
                        min(min_v, step.min_voltage_pu),
                        max(max_v, step.max_voltage_pu),
                    )
                    converged += int(step.converged)
                    rss = max(rss, psutil.Process().memory_info().rss / 1024**2)
                    energies["losses_kwh"] += step.loss_kw * dt
                    energies["throughput_ac_kwh"] += sum(
                        abs(s["observed_kw"]) * dt for s in step.storage
                    )
                    for a in step.assets:
                        item = exposure.setdefault(
                            a.asset_id,
                            {
                                "asset_id": a.asset_id,
                                "asset_type": a.asset_type,
                                "overload_hours": 0.0,
                                "excess_pu2_hours": 0.0,
                                "max_utilization": 0.0,
                                "increment_integral": 0.0,
                                "complete": True,
                            },
                        )
                        if a.utilization is None:
                            item["complete"] = False
                            continue
                        u = a.utilization
                        item["overload_hours"] += dt if u > 1 else 0
                        item["excess_pu2_hours"] += max(0, u - 1) ** 2 * dt
                        item["max_utilization"] = max(item["max_utilization"], u)
                        if a.asset_type == "Line":
                            inc = line_increment(u, dt, spec.stress_policy)
                            item["complete"] &= inc is not None
                            item["increment_integral"] += inc or 0
                    payload = step.model_dump(mode="json")
                    payload["commands"] = commands
                    db.execute(
                        "INSERT INTO steps VALUES(?,?)",
                        (step.step, zlib.compress(json.dumps(payload).encode())),
                    )
                    if index % 24 == 0:
                        db.commit()
                    with self._lock:
                        job["completed_steps"] = step.step
                db.commit()
            adjusted = base.model_copy(deep=True)
            for asset in adjusted.assets:
                item = exposure[asset.element]
                if item["asset_type"] == "Line":
                    if (
                        full_year
                        and item["complete"]
                        and spec.stress_policy.interpretation != "NOT_CALIBRATED"
                    ):
                        units = engine._ctx.Line[
                            asset.element.split(".", 1)[1]
                        ].Units.name
                        # Table policy is explicitly interpreted as failures/mile/year.
                        asset.fault_rate = adjusted_line_rate(
                            asset.fault_rate, item["increment_integral"], year, units
                        )
                        item["status"] = "ASSUMED_EQ4_SENSITIVITY"
                    else:
                        item["status"] = (
                            "NOT_CALIBRATED" if full_year else "WINDOW_EXPOSURE_ONLY"
                        )
                else:
                    trace = spec.thermal_traces.get(asset.element)
                    thermal = (
                        transformer_rate(asset.fault_rate, trace, dt, year)
                        if full_year
                        else {"status": "THERMAL_AGEING_NOT_EVALUATED"}
                    )
                    item["thermal"] = thermal
                    asset.fault_rate = thermal.get("fault_rate", asset.fault_rate)
                item["fault_rate_base"] = next(
                    a.fault_rate for a in base.assets if a.element == asset.element
                )
                item["fault_rate_used"] = asset.fault_rate
            indices = evaluate_reliability(engine._ctx, adjusted)
            summary = {
                "status": "COMPLETED",
                "scenario": spec.scenario,
                "validity": spec.validity,
                "full_calendar_year": full_year,
                "duration_hours": spec.config.duration_hours,
                "profile_sha256": hashlib.sha256(
                    json.dumps(spec.config.load_multipliers).encode()
                ).hexdigest(),
                "model_fingerprint": engine.model_fingerprint,
                "engine_version": engine.engine_version,
                "baseline_reliability": base_indices.model_dump(mode="json"),
                "reliability": indices.model_dump(mode="json"),
                "stress_policy": spec.stress_policy.model_dump(),
                "assets": list(exposure.values()),
                "initial_storage": initial["storage"],
                "final_storage": storage_state(engine),
                "converged_steps": converged,
                "total_steps": spec.config.total_steps,
                "voltage_limits_pu": [spec.voltage_min_pu, spec.voltage_max_pu],
                "operational_status": "FULLY_FEASIBLE"
                if converged == spec.config.total_steps
                and min_v >= spec.voltage_min_pu
                and max_v <= spec.voltage_max_pu
                and all(
                    x["complete"] and x["max_utilization"] <= 1
                    for x in exposure.values()
                )
                else "VIOLATION_REMAINS",
                "min_voltage_pu": min_v,
                "max_voltage_pu": max_v,
                **energies,
                "wall_seconds": time.perf_counter() - start,
                "process_cpu_seconds": time.process_time() - cpu_start,
                "peak_process_rss_mb": rss,
                "resume": "EXPLICIT_RESTART_REQUIRED",
            }
            (self.root / f"{job['job_id']}.json").write_text(
                json.dumps(summary, indent=2), encoding="utf8"
            )
            with self._lock:
                job.update(status="COMPLETED", result=summary)
        except Exception as exc:  # noqa: BLE001 -- worker job boundary must record native failures
            with self._lock:
                job.update(
                    status="FAILED",
                    reason=f"{type(exc).__name__}: {exc}",
                    resume="EXPLICIT_RESTART_REQUIRED",
                )
        finally:
            if engine:
                engine.close()

    def cancel_session(self, session_id):
        with self._lock:
            for job in self._jobs.values():
                if job["session_id"] == session_id:
                    job["cancel"].set()
