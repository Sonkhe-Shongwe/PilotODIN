"""P5.1 tests: unified durable operations registry and authenticated API routes."""
from __future__ import annotations

import hashlib
import json
from contextlib import closing
from secrets import token_hex

import pytest

from backend import autonomy, investigations, main, operations, project_lifecycle, quality, resource_policy, storage
from backend.request_auth import RequestTrust
from backend.resource_admission import Coordinator, GIB, Operation
from backend.resource_autonomy import AutonomyStages
from backend.resource_routes import ROUTES
from tests.fixture_http import fixture_client
from tests.settings_fixture import fixture_store


@pytest.fixture
def env_store(monkeypatch, tmp_path):
    home = tmp_path / "p5-ops"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    monkeypatch.setattr(resource_policy, "_settings_store", lambda: fixture_store(home))
    storage.init()
    quality._init_tables()
    investigations.init()
    autonomy.init()
    raw = b"Region,Revenue,Outcome\nNorth,10,Y\nSouth,20,N\nNorth,30,Y\nSouth,40,N\n"
    src = home / "datasets" / "ops.csv"
    src.write_bytes(raw)
    pid = storage.save_project(
        "Sales Ops", "ops.csv", ".csv", src, {"rows": 4}, original_sha256=hashlib.sha256(raw).hexdigest()
    )
    src2 = home / "datasets" / "ops2.csv"
    src2.write_bytes(raw)
    pid2 = storage.save_project(
        "Archived Ops", "ops2.csv", ".csv", src2, {"rows": 4}, original_sha256=hashlib.sha256(raw).hexdigest()
    )
    return pid, pid2


def _ml_config(version=0):
    return {
        "target": "Outcome",
        "excluded": [],
        "models": ["logistic_regression"],
        "task": "classification",
        "quality_version": version,
        "split_strategy": "random",
        "split_column": None,
    }


def _seed_autonomy_run(pid: str, objective: str, status: str, *, version: int = 0, max_steps: int = 3):
    inv = investigations.create(pid, objective)
    inv_id = inv["id"]
    run_id = storage.uid()
    ts = storage.now()
    with storage.connect() as con:
        con.execute(
            "INSERT INTO odin_runs (id,investigation_id,project_id,dataset_version,status,max_steps,last_error,stop_reason,created_at,updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (run_id, inv_id, pid, version, status, max_steps, None, None, ts, ts),
        )
        con.execute(
            "INSERT INTO odin_run_steps (id,run_id,ordinal,intent,proposal,status,evidence_id,created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                storage.uid(),
                run_id,
                1,
                "run_tool",
                json.dumps({"intent": "run_tool", "tool": "overview", "columns": [], "reason": "Inspect shape"}),
                "completed",
                None,
                ts,
            ),
        )
    return inv_id, run_id


def test_list_operations_unifies_orders_filters_and_hides_archived(env_store):
    pid, pid2 = env_store
    done_eid = storage.new_experiment_with_capacity(pid, _ml_config())
    assert storage.claim_queued_experiment(done_eid)
    assert storage.finish_running_experiment(done_eid, "completed", results={"models": []})

    queued_eid = storage.new_experiment_with_capacity(pid, _ml_config())
    inv_id, _ = _seed_autonomy_run(pid, "Compare revenue across regions", "needs_review", max_steps=4)
    archived_eid = storage.new_experiment(pid2, _ml_config())
    assert storage.claim_queued_experiment(archived_eid)
    assert storage.finish_running_experiment(archived_eid, "completed", results={"models": []})
    project_lifecycle.change(pid2, "archive", 0)

    with closing(fixture_client(main.app)) as client:
        res = client.get("/api/operations")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["active_count"] == 2
        assert data["total"] == 3
        ops = data["operations"]
        ids = [o["id"] for o in ops]
        assert archived_eid not in ids
        # Non-terminal operations come before terminal ones.
        assert not ops[0]["is_terminal"] and not ops[1]["is_terminal"]
        assert ops[2]["is_terminal"] and ops[2]["id"] == done_eid

        by_id = {o["id"]: o for o in ops}
        assert by_id[queued_eid]["status"] == "queued"
        assert by_id[queued_eid]["can_cancel"] is True
        assert by_id[queued_eid]["can_resume"] is False
        assert "percent_complete" not in by_id[queued_eid]
        assert by_id[queued_eid]["elapsed_seconds"] is not None

        assert by_id[inv_id]["status"] == "waiting_for_approval"
        assert by_id[inv_id]["raw_status"] == "needs_review"
        assert by_id[inv_id]["can_resume"] is True
        assert by_id[inv_id]["step_count"] == 1
        assert by_id[inv_id]["max_steps"] == 4
        assert len(by_id[inv_id]["events"]) == 1

        assert data["resource"]["active_heavy_operation"]["id"] == queued_eid

        # Filters and validation
        assert client.get("/api/operations?kind=ml_training").json()["total"] == 2
        assert client.get("/api/operations?status=waiting_for_approval").json()["operations"][0]["id"] == inv_id
        assert client.get(f"/api/operations?project_id={pid2}").json()["total"] == 0
        assert client.get("/api/operations?kind=bogus").status_code == 422
        assert client.get("/api/operations?status=bogus").status_code == 422


def test_cancel_requested_normalization_and_detail_endpoint(env_store):
    pid, _ = env_store
    eid = storage.new_experiment_with_capacity(pid, _ml_config())
    assert storage.claim_queued_experiment(eid)
    assert storage.request_training_cancel(eid) == "cancellation_requested"

    with closing(fixture_client(main.app)) as client:
        r = client.get(f"/api/operations/ml_training/{eid}")
        assert r.status_code == 200
        op = r.json()
        assert op["status"] == "cancel_requested"
        assert op["raw_status"] == "running"
        assert op["can_cancel"] is False
        assert op["control"]["cancel_requested"] is True
        assert op["control"]["interruption_is_cooperative"] is True
        assert client.get("/api/operations/ml_training/missing-id").status_code == 404
        assert client.get("/api/operations/invalid_kind/abc").status_code == 422


def test_cancel_and_resume_endpoints_delegate_cleanly(env_store, monkeypatch):
    pid, _ = env_store
    queued_eid = storage.new_experiment_with_capacity(pid, _ml_config())
    inv_id, run_id = _seed_autonomy_run(pid, "Check revenue outliers", "needs_review", max_steps=3)

    called = {}
    def fake_resume(target_inv_id):
        called["inv_id"] = target_inv_id
        return {"id": run_id, "investigation_id": target_inv_id, "status": "queued"}
    monkeypatch.setattr(autonomy, "resume", fake_resume)

    with closing(fixture_client(main.app)) as client:
        # Cancel queued ML training immediately via unified endpoint.
        c_ml = client.post(f"/api/operations/ml_training/{queued_eid}/cancel")
        assert c_ml.status_code == 200, c_ml.text
        assert c_ml.json()["status"] == "cancelled"
        assert c_ml.json()["operation"]["status"] == "cancelled"

        # ML resume is explicitly refused.
        r_ml = client.post(f"/api/operations/ml_training/{queued_eid}/resume")
        assert r_ml.status_code == 409

        # Autonomy resume accepts either investigation_id or run_id.
        r_auto = client.post(f"/api/operations/autonomy_run/{run_id}/resume")
        assert r_auto.status_code == 202, r_auto.text
        assert called["inv_id"] == inv_id
        assert r_auto.json()["id"] == inv_id

        # Autonomy cancel on non-running/missing returns 404 when missing.
        assert client.post("/api/operations/autonomy_run/does-not-exist/cancel").status_code == 404
        c_auto = client.post(f"/api/operations/autonomy_run/{inv_id}/cancel")
        assert c_auto.status_code == 200, c_auto.text
        assert c_auto.json()["kind"] == "autonomy_run"

        assert client.post("/api/operations/bogus/x/cancel").status_code == 422
        assert client.post("/api/operations/bogus/x/resume").status_code == 422


def test_owned_composition_binds_operations_routes_and_reads_during_training(env_store):
    pid, _ = env_store
    eid = storage.new_experiment_with_capacity(pid, _ml_config())
    c = Coordinator(lambda: "adaptive", lambda: 3 * GIB)
    a = autonomy.OwnedAutonomy(AutonomyStages(c, lambda _: pytest.fail("Unexpected planner")))
    app = main.build_owned_app(c, a, lambda _: {"answer": "ok", "fallback": False})
    trust = RequestTrust("desktop", 18055, token_hex(32))

    for key in (
        ("GET", "/api/operations"),
        ("GET", "/api/operations/{kind}/{operation_id}"),
        ("POST", "/api/operations/{kind}/{operation_id}/cancel"),
        ("POST", "/api/operations/{kind}/{operation_id}/resume"),
    ):
        assert key in ROUTES

    try:
        lease = c.try_acquire(Operation.TRAINING).lease
        assert lease is not None and c.start(lease)
        try:
            with fixture_client(app, trust=trust) as client:
                # Unauthenticated access is refused.
                unauth = client.get("/api/operations", headers={"X-PilotODIN-Session": "wrong"})
                assert unauth.status_code == 401
                # Authenticated read remains non-blocking while TRAINING owns the heavy lane.
                res = client.get("/api/operations")
                assert res.status_code == 200, res.text
                assert res.json()["operations"][0]["id"] == eid
        finally:
            assert c.release(lease)
    finally:
        a.drain(2)
