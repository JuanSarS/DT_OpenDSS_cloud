"""Build an explicitly assumed research overlay on the provisioned public IEEE13.

No original test feeder files are edited. This is not TYN_201 or paper replication.
"""

import calendar
import csv
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

from packages.simulation_core.engine import OpenDSSContextEngine

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data/research/ieee13"


def profile(year=2025, minutes=60):
    count = (8784 if calendar.isleap(year) else 8760) * 60 // minutes
    start = datetime(year, 1, 1, tzinfo=timezone(timedelta(hours=-5)))
    for i in range(count):
        t = start + timedelta(minutes=i * minutes)
        season = (
            1
            + math.cos(
                2
                * math.pi
                * (t.timetuple().tm_yday - 32)
                / (366 if calendar.isleap(year) else 365)
            )
        ) / 2
        daily = (1 + math.cos(2 * math.pi * (t.hour + t.minute / 60 - 19) / 24)) / 2
        yield {
            "timestamp": t.isoformat(),
            "load_multiplier": round(0.48 + 0.2 * season + 0.28 * daily, 8),
        }


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    source = ROOT / "data/networks/ieee13/IEEE13Nodeckt.dss"
    engine = OpenDSSContextEngine(source)
    lines = [
        "! PUBLIC_TEST_FEEDER_WITH_ASSUMPTIONS; not the manuscript feeder",
        "Redirect ../../networks/ieee13/IEEE13Nodeckt.dss",
    ]
    try:
        for i in (1, 2, 3):
            lines.extend(
                [
                    f"Edit Transformer.Reg{i} enabled=no",
                    f"Edit RegControl.Reg{i} enabled=no",
                ]
            )
        lines.append(
            "New Transformer.research_reg phases=3 buses=[650 rg60] kvs=[4.16 4.16] kvas=[5000 5000] conns=[wye wye] xhl=.01 taps=[1 1.05]"
        )
        assets = []
        for obj in engine._ctx.Line:
            # Declared research ratings, not asserted measurements of IEEE13 conductors.
            rating = 650 if obj.NumPhases() == 3 else 400
            if obj.Name.casefold() == "650632":
                rating = 450  # declared stress experiment, not an inferred IEEE13 conductor rating
            units = obj.Units.name if obj.Units.name != "none" else "ft"
            rate = 0.1 / 5280 if units == "ft" else 0.1
            lines.append(
                f"Edit {obj.FullName()} normamps={rating} faultrate={rate} repair=3 pctperm=100 units={units}"
            )
            assets.append(
                {
                    "asset_id": obj.FullName(),
                    "asset_type": "Line",
                    "classification": "ASSUMED_OVERHEAD_EQUIVALENT",
                    "rating_source": "ASSUMED_RESEARCH_RATING",
                    "normamps": rating,
                }
            )
        for obj in engine._ctx.Load:
            lines.append(f"Edit {obj.FullName()} numcust=1")
        for name in ("Sub", "XFM1", "research_reg"):
            lines.append(f"Edit Transformer.{name} faultrate=.001 repair=5 pctperm=100")
        lines.extend(
            [
                "New Fuse.research_head monitoredobj=Transformer.Sub switchedobj=Transformer.Sub ratedcurrent=10000",
                "New EnergyMeter.research element=Transformer.Sub terminal=1",
                "New Storage.area_a bus1=675 phases=3 kv=4.16 kwrated=300 kva=300 kwhrated=2000 kwhstored=1200 %reserve=20 %effcharge=95 %effdischarge=95 %idlingkw=.5 dispmode=external",
                "New Storage.area_b bus1=634 phases=3 kv=.48 kwrated=100 kva=100 kwhrated=700 kwhstored=420 %reserve=20 %effcharge=95 %effdischarge=95 %idlingkw=.5 dispmode=external",
                "New Storage.central bus1=671 phases=3 kv=4.16 kwrated=500 kva=500 kwhrated=4000 kwhstored=2400 %reserve=20 %effcharge=95 %effdischarge=95 %idlingkw=.5 dispmode=external",
                "New PVSystem.research_pv bus1=675 phases=3 kv=4.16 kva=100 pmpp=80 irradiance=1",
                "Set voltagebases=[115 4.16 .48]",
                "CalcVoltageBases",
                "Solve",
            ]
        )
        (DEST / "Master.dss").write_text("\n".join(lines) + "\n", encoding="utf8")
    finally:
        engine.close()
    records = list(profile())
    with (DEST / "annual_profile.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=["timestamp", "load_multiplier"])
        writer.writeheader()
        writer.writerows(records)
    manifest = {
        "schema": "research-case/v1",
        "validity": "PUBLIC_TEST_FEEDER_WITH_ASSUMPTIONS",
        "paper_case": "PAPER_REFERENCE_NOT_REPLICATED",
        "master": "Master.dss",
        "year": 2025,
        "profile_source": "ASSUMED_ANALYTIC_FULL_YEAR; not repeated measured daily data",
        "profile_formula": ".48+.20*(1+cos(2*pi*(day-32)/365))/2+.28*(1+cos(2*pi*(hour-19)/24))/2",
        "customers": 15,
        "assets": assets,
        "assumptions": [
            "One experimental customer per original load, not 1396",
            "Three single-phase regulators replaced by one explicitly assumed equivalent three-phase transformer to obtain a radial native meter zone",
            "Ratings head 450A, other three-phase 650A / others 400A, not verified IEEE13 ampacities",
            "Research repair 3h lines and 5h transformers, not inferred from EIA CAIDI",
            "Fault rates from manuscript reference used as ASSUMED research inputs; all lines overhead-equivalent",
            "BESS buses, sizes and PV are research assignments, not 608 residential devices or 1.56km location",
            "PV irradiance constant: observed, NOT_ACTUATED by DERMS",
        ],
        "sources": [
            {
                "url": "https://sourceforge.net/p/electricdss/code/HEAD/tree/trunk/Distrib/IEEETestCases/13Bus/",
                "local_file": "../../networks/ieee13/IEEE13Nodeckt.dss",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            }
        ],
    }
    manifest["files"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (DEST / "Master.dss", DEST / "annual_profile.csv")
    }
    (DEST / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(
        f"Created {DEST}: {len(records)} annual intervals, PUBLIC_TEST_FEEDER_WITH_ASSUMPTIONS"
    )


if __name__ == "__main__":
    main()
