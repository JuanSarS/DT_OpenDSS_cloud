import time
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from packages.contracts.models import QSTSConfig
from packages.contracts.research import (
    ResearchQuery,
    StoragePlan,
    StressPolicy,
    StudySpec,
    ThermalTrace,
)
from packages.simulation_core.engine import OpenDSSContextEngine
from packages.simulation_core.research import ResearchJobs, preflight
from packages.simulation_core.research_stress import (
    adjusted_line_rate,
    annual_hours,
    faa,
    line_increment,
    transformer_rate,
)
from tests.test_interactive_qsts import lab  # noqa: F401

MASTER = Path(__file__).resolve().parents[1] / "data/research/ieee13/Master.dss"


def config():
    return QSTSConfig(
        duration_hours=24,
        step_minutes=30,
        telemetry=True,
        simulation_start="2025-01-01T00:00:00-05:00",
        load_multiplier=0.65,
    )


def test_manuscript_math_units_and_calendar():
    assert faa(110) == pytest.approx(1)
    trace = ThermalTrace(
        source="EXPERIMENTAL analytical constant",
        method="supplied_hotspot_test",
        hotspot_c=[120] * 2,
        baseline_hotspot_c=[110] * 2,
    )
    result = transformer_rate(0.001, trace, 4380, 8760)
    assert result["fault_rate"] == pytest.approx(0.001 * faa(120))
    assert annual_hours("2024-01-01T00:00:00Z") == 8784
    assert annual_hours("2025-01-01T00:00:00Z") == 8760
    assert annual_hours("2025-02-01T00:00:00Z") is None
    assert line_increment(1.2, 2, StressPolicy()) is None
    policy = StressPolicy(
        interpretation="EQ4_ANNUAL_RATE_ASSUMPTION", selection="minimum"
    )
    assert line_increment(1.2, 2, policy) == pytest.approx(2e-7)
    assert line_increment(1.4, 1, policy) == pytest.approx(1e-5)
    assert line_increment(1.6, 1, policy) == pytest.approx(1e-4)
    assert line_increment(1.05, 1, policy) is None
    # Same physical increment expressed in native per-mile, per-km and per-ft rates.
    assert adjusted_line_rate(0.1, 8760 * 1e-4, 8760, "mi") == pytest.approx(0.1001)
    assert adjusted_line_rate(0, 8784 * 1e-4, 8784, "km") == pytest.approx(1e-4 / 1.609344)
    assert adjusted_line_rate(0, 8760 * 1e-4, 8760, "ft") == pytest.approx(1e-4 / 5280)
    with pytest.raises(ValueError):
        adjusted_line_rate(0.1, 1, 24, "none")
    with pytest.raises(ValueError):
        faa(float("nan"))


def test_original_bundle_import_and_checksum_rejection(tmp_path):
    import csv
    import hashlib
    import json

    from scripts.import_research_manifest import validate_bundle

    master = tmp_path / "Master.dss"
    master.write_text(
        "Clear\nNew Circuit.original bus1=source basekv=12.47\n", encoding="utf8"
    )
    profile = tmp_path / "profile.csv"
    with profile.open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "load_multiplier"])
        writer.writerow(["2025-01-01T00:00:00Z", 1])
        writer.writerow(["2025-01-01T01:00:00Z", 1])
    manifest = {
        "source": "EXPERIMENTAL import fixture",
        "version": "test",
        "license": "user-owned test",
        "master": "Master.dss",
        "profile": "profile.csv",
        "step_minutes": 60,
        "files": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (master, profile)
        },
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf8")
    assert validate_bundle(path)["intervals"] == 2
    master.write_text("changed", encoding="utf8")
    with pytest.raises(ValueError, match="Checksum"):
        validate_bundle(path)


def test_public_preflight_and_multiple_storage_24h(tmp_path):
    engine = OpenDSSContextEngine(MASTER)
    jobs = ResearchJobs(tmp_path)
    runtime = SimpleNamespace(
        topology_path=MASTER,
        initial_load_multiplier=1,
        model_commands=None,
        engine=engine,
    )
    try:
        initial = preflight(engine)
        assert initial["status"] == "READY" and initial["customers"] == 15
        assert len(initial["storage"]) == 3
        spec = StudySpec(
            command_id=uuid4(),
            scenario="multiple",
            config=config(),
            plans=[
                StoragePlan(
                    element="Storage.area_a",
                    bus="675",
                    kw=[80] * 6 + [-40] * 12 + [0] * 30,
                ),
                StoragePlan(
                    element="Storage.area_b",
                    bus="634",
                    kw=[30] * 6 + [-20] * 12 + [0] * 30,
                ),
            ],
        )
        start = jobs.query(
            "test", runtime, ResearchQuery(operation="start", study=spec)
        )
        repeated = jobs.query(
            "test", runtime, ResearchQuery(operation="start", study=spec)
        )
        assert repeated["job_id"] == start["job_id"]
        until = time.monotonic() + 30
        while time.monotonic() < until:
            reply = jobs.query(
                "test",
                runtime,
                ResearchQuery(operation="status", job_id=start["job_id"]),
            )
            if reply["status"] not in {"RUNNING", "QUEUED"}:
                break
            time.sleep(0.02)
        assert reply["status"] == "COMPLETED", reply
        assert reply["result"]["converged_steps"] == 48
        assert not reply["result"]["full_calendar_year"]
        assert all(
            a.get("status") != "ASSUMED_EQ4_SENSITIVITY"
            for a in reply["result"]["assets"]
        )
        rows = jobs.query(
            "test",
            runtime,
            ResearchQuery(operation="asset_series", job_id=start["job_id"], limit=48),
        )["rows"]
        assert len(rows) == 48 and len(rows[0]["storage"]) == 3
        assert rows[0]["storage"][0]["soc_after_kwh"] < 1200
        assert (
            engine._ctx.Storage["area_a"].kWhStored == 1200
        )  # study context is independent
        for before, after in pairwise(rows):
            assert before["interval_end_utc"] == after["interval_start_utc"]
            for a, b in zip(before["storage"], after["storage"], strict=True):
                assert a["soc_after_kwh"] == b["soc_before_kwh"]
    finally:
        engine.close()


def test_research_api_worker_pool_and_authorization(lab):  # noqa: F811
    client, users, _local = lab
    created = client.post(
        "/simulations", headers=users["owner"], json={"topology": "research_ieee13"}
    )
    assert created.status_code == 201, created.text
    base = f"/simulations/{created.json()['session_id']}/research/v1"
    result = client.get(base + "/model/preflight", headers=users["owner"])
    assert result.status_code == 200 and result.json()["status"] == "READY", result.text
    assert (
        client.get(base + "/model/preflight", headers=users["outsider"]).status_code
        == 403
    )
    assert (
        len(
            client.get(base + "/storage/state", headers=users["owner"]).json()[
                "storage"
            ]
        )
        == 3
    )
    spec = StudySpec(command_id=uuid4(), scenario="api", config=config())
    start = client.post(
        base + "/reliability/scenarios",
        headers=users["owner"],
        json=spec.model_dump(mode="json"),
    )
    assert start.status_code == 202, start.text
    duplicate = client.post(
        base + "/reliability/scenarios", headers=users["owner"], json=spec.model_dump(mode="json")
    )
    assert duplicate.json()["job_id"] == start.json()["job_id"]
    changed = {**spec.model_dump(mode="json"), "scenario": "changed_command"}
    assert client.post(
        base + "/reliability/scenarios", headers=users["owner"], json=changed
    ).status_code == 409
    jid = start.json()["job_id"]
    until = time.monotonic() + 30
    while time.monotonic() < until:
        reply = client.get(
            base + "/scenario-status/" + jid, headers=users["owner"]
        ).json()
        if reply["status"] not in {"RUNNING", "QUEUED"}:
            break
        time.sleep(0.02)
    assert reply["status"] == "COMPLETED", reply
    page = client.get(
        base + "/asset-series/" + jid + "?limit=2&asset_id=Storage.area_a",
        headers=users["owner"],
    )
    assert page.status_code == 200 and len(page.json()["rows"]) == 2
    assert len(page.json()["rows"][0]["storage"]) == 1
