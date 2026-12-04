"""Validate original DSS/profile bundles without changing simulation code.

The model must pass the existing untrusted-DSS validator. No model is executed by
this importer. Use the existing authorized /models/custom ZIP endpoint to publish it.
"""

import argparse
import calendar
import csv
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from packages.simulation_core.custom_dss import custom_model_commands


def validate_bundle(manifest_path):
    manifest_path = Path(manifest_path).resolve()
    root = manifest_path.parent
    data = json.loads(manifest_path.read_text(encoding="utf8"))
    if not data.get("source") or not data.get("version") or not data.get("license"):
        raise ValueError("source, version and license must be explicitly provided")
    if not {data["master"], data["profile"]} <= set(data["files"]):
        raise ValueError("Master and profile checksums are required")
    for relative, digest in data["files"].items():
        raw_path = root / relative
        path = raw_path.resolve()
        if not path.is_relative_to(root) or any(
            p.is_symlink()
            for p in (raw_path, *raw_path.parents)
            if p.is_relative_to(root)
        ):
            raise ValueError("Bundle path escapes or follows a symlink")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Checksum mismatch: {relative}")
    master = (root / data["master"]).resolve()
    if not master.is_relative_to(root):
        raise ValueError("Invalid master path")
    custom_model_commands(root, master)
    profile = (root / data["profile"]).resolve()
    if not profile.is_relative_to(root):
        raise ValueError("Invalid profile path")
    with profile.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    start = datetime.fromisoformat(rows[0]["timestamp"])
    dt = timedelta(minutes=data["step_minutes"])
    if start.utcoffset() is None or dt.total_seconds() <= 0:
        raise ValueError("Timezone-aware calendar and positive interval required")
    for i, row in enumerate(rows):
        if (
            datetime.fromisoformat(row["timestamp"])
            != start + i * dt
        ):
            raise ValueError(f"Non-contiguous calendar at interval {i}")
        if not 0 < float(row["load_multiplier"]) < float("inf"):
            raise ValueError("Invalid load multiplier")
    year_h = 8784 if calendar.isleap(start.year) else 8760
    annual = (start.month, start.day, start.hour, start.minute) == (1, 1, 0, 0) and len(
        rows
    ) * dt.total_seconds() == year_h * 3600
    return {
        "status": "VALIDATED_FOR_IMPORT",
        "paper_replication": "NOT_INDEPENDENTLY_ESTABLISHED",
        "annual_calendar": annual,
        "intervals": len(rows),
        "source": data["source"],
        "version": data["version"],
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(validate_bundle(args.manifest), indent=2))
