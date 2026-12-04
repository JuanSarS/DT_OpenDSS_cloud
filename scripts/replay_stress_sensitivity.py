"""Native annual post-evaluation from recorded QSTS; explicit policy sensitivity."""

import argparse
import json
import sqlite3
import zlib
from pathlib import Path

from packages.contracts.research import StressPolicy
from packages.simulation_core.engine import OpenDSSContextEngine
from packages.simulation_core.reliability import evaluate_reliability
from packages.simulation_core.research_stress import (
    adjusted_line_rate,
    annual_hours,
    line_increment,
)

ROOT = Path(__file__).resolve().parents[1]


def replay(folder):
    results = []
    for metadata in sorted(folder.glob("*.json")):
        if not (folder / (metadata.stem + ".sqlite")).exists():
            continue
        summary = json.loads(metadata.read_text(encoding="utf8"))
        if not summary.get("full_calendar_year"):
            raise ValueError("Full native calendar is required")
        engine = OpenDSSContextEngine(ROOT / "data/research/ieee13/Master.dss")
        try:
            if engine.model_fingerprint != summary["model_fingerprint"]:
                raise ValueError("Native model fingerprint differs from recorded QSTS")
            base, missing = engine._model_reliability_inputs
            if missing:
                raise ValueError(missing)
            integrals = {s: {} for s in ("minimum", "midpoint", "maximum")}
            hours, expected = 0.0, 1
            with sqlite3.connect(folder / (metadata.stem + ".sqlite")) as db:
                for number, payload in db.execute(
                    "SELECT step,payload FROM steps ORDER BY step"
                ):
                    row = json.loads(zlib.decompress(payload))
                    if number != expected:
                        raise ValueError("Native sequence has gaps")
                    expected += 1
                    if number == 1:
                        year = annual_hours(row["interval_start_local"])
                    dt = row["duration_hours"]
                    hours += dt
                    for selection, assets in integrals.items():
                        policy = StressPolicy(
                            selection=selection,
                            interpretation="EQ4_ANNUAL_RATE_ASSUMPTION",
                            below_ten_percent="slight_upper_bound",
                        )
                        for item in row["assets"]:
                            if item["asset_type"] != "Line":
                                continue
                            if item["utilization"] is None:
                                raise ValueError("Unverified native rating")
                            increment = line_increment(item["utilization"], dt, policy)
                            assets[item["asset_id"]] = (
                                assets.get(item["asset_id"], 0.0) + increment
                            )
            if hours != year or expected - 1 != summary["total_steps"]:
                raise ValueError("Incomplete annual coverage")
            for selection, integral in integrals.items():
                data = base.model_copy(deep=True)
                for asset in data.assets:
                    if asset.element.startswith("Line."):
                        line = engine._ctx.Line[asset.element.split(".", 1)[1]]
                        asset.fault_rate = adjusted_line_rate(
                            asset.fault_rate,
                            integral[asset.element],
                            year,
                            line.Units.name,
                        )
                evaluated = evaluate_reliability(engine._ctx, data)
                results.append(
                    {
                        "scenario": summary["scenario"],
                        "policy": selection,
                        "validity": "ASSUMED_EQ4_SENSITIVITY_NOT_CALIBRATED",
                        "hours": hours,
                        "transformer_thermal_ageing": "THERMAL_AGEING_NOT_EVALUATED",
                        "native_reliability": evaluated.model_dump(mode="json"),
                    }
                )
        finally:
            engine.close()
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("docs/research/evidence/sensitivity_summary.json"),
    )
    args = parser.parse_args()
    result = replay(args.folder)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf8")
    print(f"Native post-evaluations: {len(result)}")
