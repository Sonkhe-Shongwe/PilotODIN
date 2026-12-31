"""P6.2a verification: Master Analyst end-to-end backend pipeline (Policy A1)."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

import pytest

from backend import (
    autonomy,
    heavy_lane,
    investigations,
    main,
    master_workflows,
    quality,
    reports,
    saved_analyses,
    storage,
)
from tests.fixture_http import fixture_client


@pytest.fixture
def env_setup(monkeypatch, tmp_path):
    home = tmp_path / "p6_2"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    storage.init()
    quality._init_tables()
    investigations.init()
    autonomy.init()
    reports.init()
    master_workflows.init()
    heavy_lane.reset_for_tests()
    master_workflows.reset_for_tests()
    yield home
    heavy_lane.reset_for_tests()
    master_workflows.reset_for_tests()


def _wait_settled(run_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run = master_workflows.get_run(run_id)
        if run and not run["worker_alive"] and run["status"] not in ("queued", "running"):
            return run
        time.sleep(0.05)
    return master_workflows.get_run(run_id)


def _upload(client, name: str, data: bytes) -> str:
    resp = client.post("/api/projects", files={"file": (name, data, "text/csv")})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


CLEAN_CSV = (
    b"Region,Category,Revenue,Units\n"
    b"North,Books,120,3\nSouth,Books,180,4\nEast,Games,250,5\nWest,Games,190,4\n"
    b"North,Games,210,5\nSouth,Books,160,3\nEast,Books,140,2\nWest,Games,230,6\n"
    b"North,Books,130,3\nSouth,Games,200,4\nEast,Games,270,6\nWest,Books,150,3\n"
)

DIRTY_CSV = (
    b"Region,Segment,Revenue,Units\n"
    b"North ,Retail,120,3\n"
    b"North,retail,150,4\n"
    b"South,Retail,,5\n"
    b"South,Retail,180,4\n"
    b"East,Online,220,6\n"
    b"East,Online,210,5\n"
    b"West,Online,190,4\n"
    b"West,Online,200,5\n"
    b"North,Retail,140,3\n"
    b"South,Online,175,4\n"
    b"East,Retail,230,6\n"
    b"West,Retail,195,5\n"
    b"North,Retail,135,3\n"
    b"South,Online,185,4\n"
    b"East,Online,215,5\n"
    b"West,Online,205,5\n"
)


def test_master_analyst_clean_dataset_completes_with_report(env_setup):
    with fixture_client(main.app) as client:
        pid = _upload(client, "clean_sales.csv", CLEAN_CSV)
        proj = storage.get_project(pid)
        orig_sha = hashlib.sha256(Path(proj["dataset_path"]).read_bytes()).hexdigest()

        start = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_analyst"})
        assert start.status_code == 202, start.text
        run = _wait_settled(start.json()["id"])

        assert run["status"] == "completed", run
        assert run["report_id"] is not None
        assert run["result"]["dataset_version"] == 0
        assert len(run["result"]["saved_charts"]) >= 1
        assert len(run["result"]["evidence_ids"]) >= 2
        assert not heavy_lane.status()["busy"]

        # Original uploaded file bytes are immutable.
        assert hashlib.sha256(Path(proj["dataset_path"]).read_bytes()).hexdigest() == orig_sha

        # Saved report loads cleanly and exports valid HTML.
        rep = client.get(f"/api/reports/{run['report_id']}")
        assert rep.status_code == 200
        assert rep.json()["content_sha256"] == run["result"]["report_sha256"]
        html = client.get(f"/api/reports/{run['report_id']}/export/html")
        assert html.status_code == 200
        assert b"Master Analyst" in html.content


def test_master_analyst_default_pauses_then_approves_without_mutating_original(env_setup):
    with fixture_client(main.app) as client:
        pid = _upload(client, "dirty_sales.csv", DIRTY_CSV)
        proj = storage.get_project(pid)
        orig_sha = hashlib.sha256(Path(proj["dataset_path"]).read_bytes()).hexdigest()

        # Policy A1 default: auto_apply_safe_whitespace=False -> pauses before any commit.
        start = client.post(
            f"/api/projects/{pid}/master/start",
            json={"mode": "master_analyst", "auto_apply_safe_whitespace": False},
        )
        assert start.status_code == 202
        paused = _wait_settled(start.json()["id"])
        assert paused["status"] == "waiting_for_approval", paused
        assert paused["pending_gate"]["gate_type"] == "cleaning_approval"
        assert paused["pending_gate"]["safe_fixes"] is not None
        assert paused["pending_gate"]["material_issues"]
        assert quality.current_version(pid) == 0  # Nothing committed yet.
        assert not heavy_lane.status()["busy"]  # Heavy lane released while waiting for human.

        # User approves safe fixes only -> bumps v0 -> v1 and finishes report.
        resp = client.post(
            f"/api/master/runs/{paused['id']}/respond",
            json={"action": "apply_proposals", "apply_safe_fixes": True},
        )
        assert resp.status_code == 202, resp.text
        done = _wait_settled(paused["id"])
        assert done["status"] == "completed", done
        assert done["dataset_version"] == 1
        assert quality.current_version(pid) == 1
        assert done["report_id"] is not None
        # Original file remains bit-for-bit identical.
        assert hashlib.sha256(Path(proj["dataset_path"]).read_bytes()).hexdigest() == orig_sha


def test_master_analyst_opt_in_whitespace_still_pauses_for_material_issues(env_setup):
    with fixture_client(main.app) as client:
        pid = _upload(client, "dirty_opt_in.csv", DIRTY_CSV)

        # Policy A1 opt-in: auto-applies safe whitespace (v0 -> v1), still pauses for missing/case_variant.
        start = client.post(
            f"/api/projects/{pid}/master/start",
            json={"mode": "master_analyst", "auto_apply_safe_whitespace": True},
        )
        assert start.status_code == 202
        paused = _wait_settled(start.json()["id"])
        assert paused["status"] == "waiting_for_approval", paused
        assert paused["dataset_version"] == 1
        assert quality.current_version(pid) == 1
        assert paused["pending_gate"]["safe_fixes"] is None  # Whitespace already fixed.
        assert paused["pending_gate"]["material_issues"]  # Material edits still paused!

        # User chooses continue_unchanged -> keeps v1 and produces verified report.
        resp = client.post(
            f"/api/master/runs/{paused['id']}/respond",
            json={"action": "continue_unchanged"},
        )
        assert resp.status_code == 202
        done = _wait_settled(paused["id"])
        assert done["status"] == "completed", done
        assert done["dataset_version"] == 1
        assert quality.current_version(pid) == 1
        assert done["report_id"] is not None
        assert done["result"]["missingness_summary"]["column"] == "Revenue"
