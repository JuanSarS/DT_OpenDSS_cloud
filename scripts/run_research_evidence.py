"""Sequential public-feeder scenarios, full calendar, canonical native evidence."""

import argparse
import csv
import json
import time
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

from packages.contracts.models import QSTSConfig
from packages.contracts.research import (
    ResearchQuery,
    StoragePlan,
    StressPolicy,
    StudySpec,
)
from packages.simulation_core.research import ResearchJobs

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hours", type=int, default=8760)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "data/runtime/iasam_study"
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with (ROOT / "data/research/ieee13/annual_profile.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))[: args.hours]
    config = QSTSConfig(
        duration_hours=len(rows),
        step_minutes=60,
        telemetry=True,
        simulation_start=rows[0]["timestamp"],
        profile_source="values",
        load_multipliers=[float(x["load_multiplier"]) for x in rows],
    )
    jobs = ResearchJobs(args.output)
    runtime = SimpleNamespace(
        topology_path=ROOT / "data/research/ieee13/Master.dss",
        initial_load_multiplier=1.0,
        model_commands=None,
    )
    summaries = []
    for name, resources in (
        ("uncontrolled", []),
        ("distributed", [("area_a", "675", 90, 50), ("area_b", "634", 30, 20)]),
        ("centralized", [("central", "671", 140, 80)]),
    ):
        plans = [
            StoragePlan(
                element="Storage." + asset,
                bus=bus,
                kw=[
                    discharge
                    if 17 <= int(row["timestamp"][11:13]) < 20
                    else -charge
                    if int(row["timestamp"][11:13]) < 6
                    else 0
                    for row in rows
                ],
            )
            for asset, bus, discharge, charge in resources
        ]
        spec = StudySpec(
            command_id=uuid4(),
            scenario=name,
            config=config,
            plans=plans,
            validity="PUBLIC_TEST_FEEDER_WITH_ASSUMPTIONS",
            stress_policy=StressPolicy(
                interpretation="EQ4_ANNUAL_RATE_ASSUMPTION",
                below_ten_percent="slight_upper_bound",
            ),
        )
        job = jobs.query(
            "evidence", runtime, ResearchQuery(operation="start", study=spec)
        )
        while job["status"] in {"RUNNING", "QUEUED"}:
            time.sleep(0.2)
            job = jobs.query(
                "evidence",
                runtime,
                ResearchQuery(operation="status", job_id=UUID(job["job_id"])),
            )
        if job["status"] != "COMPLETED":
            raise RuntimeError(job)
        summary = job["result"]
        samples = []
        after = 0
        while after < len(rows):
            page = jobs.query(
                "evidence",
                runtime,
                ResearchQuery(
                    operation="asset_series",
                    job_id=UUID(job["job_id"]),
                    after_step=after,
                    limit=1000,
                ),
            )
            samples.extend(
                {
                    "step": r["step"],
                    "timestamp": r["interval_end_utc"],
                    "min_voltage_pu": r["min_voltage_pu"],
                    "max_voltage_pu": r["max_voltage_pu"],
                    "loss_kw": r["loss_kw"],
                    "storage": r["storage"],
                    "assets": [
                        {
                            k: a[k]
                            for k in (
                                "asset_id",
                                "asset_type",
                                "utilization",
                                "overload_hours",
                                "power_kw",
                            )
                        }
                        for a in r["assets"]
                    ],
                }
                for r in page["rows"]
                if r["step"] % 24 == 0 or len(rows) <= 48
            )
            after = page["next_after_step"]
        summary["samples"] = samples
        summaries.append(summary)
        (args.output / "canonical_results.json").write_text(
            json.dumps(
                {"schema": "iasam-evidence/v1", "scenarios": summaries}, indent=2
            ),
            encoding="utf8",
        )
        print(
            name,
            summary["total_steps"],
            round(summary["wall_seconds"], 2),
            summary["reliability"]["status"],
            flush=True,
        )


if __name__ == "__main__":
    main()
