"""P6.4 hardening tests: ctypes isolation, crash recovery, duplicate-artifact prevention & holdout safeguards."""
from __future__ import annotations

import ctypes
import sys
import time

import pytest

from backend import (
    autonomy,
    heavy_lane,
    investigations,
    main,
    master_workflows,
    quality,
    reports,
    resource_policy,
    saved_analyses,
    storage,
)
from tests.fixture_http import fixture_client


@pytest.fixture
def env_setup(monkeypatch, tmp_path):
    home = tmp_path / "p6_4"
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


def _wait_settled(run_id: str, timeout: float = 25.0) -> dict:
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


def _cls_csv(rows: int = 80) -> bytes:
    lines = ["Region,F1,F2,F3,Outcome"]
    for i in range(rows):
        reg = ["North", "South", "East", "West"][i % 4]
        f1 = round((i * 1.7) % 100, 2)
        f2 = round((i * 3.1) % 50, 2)
        f3 = round(((i % 13) - 6) * 1.5, 2)
        out = "Y" if f1 + f2 + (12 if reg in ("North", "East") else -10) > 75 else "N"
        lines.append(f"{reg},{f1},{f2},{f3},{out}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _noise_csv(rows: int = 80) -> bytes:
    # Non-constant features with exact 80/20 target distribution in every stratum:
    # zero mutual information, so no classifier can outperform the majority baseline.
    lines = ["X1,X2,Target"]
    for i in range(rows):
        x1 = (i // 5) % 4
        x2 = (i // 10) % 2
        t = "B" if i % 5 == 0 else "A"
        lines.append(f"{x1},{x2},{t}")
    return ("\n".join(lines) + "\n").encode("utf-8")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows ctypes GlobalMemoryStatusEx guard")
def test_resource_policy_immune_to_global_windll_argtypes_mutation():
    class ForeignStruct(ctypes.Structure):
        _fields_ = [("dummy", ctypes.c_ulong)]

    fn = ctypes.windll.kernel32.GlobalMemoryStatusEx
    prev_argtypes = fn.argtypes
    prev_restype = fn.restype
    try:
        fn.argtypes = [ctypes.POINTER(ForeignStruct)]
        fn.restype = ctypes.c_int
        obs = resource_policy.memory_status()
        assert obs["status"] == "observed", obs
        assert obs["total_gib"] > 0 and obs["available_gib"] >= 0
    finally:
        fn.argtypes = prev_argtypes
        fn.restype = prev_restype


def test_master_analyst_crash_mid_eda_and_resume_prevents_duplicate_artifacts(env_setup, monkeypatch):
    real_save = saved_analyses.save
    calls = {"count": 0}

    def flaky_save(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 3:
            raise RuntimeError("Simulated crash mid-EDA")
        return real_save(*args, **kwargs)

    with fixture_client(main.app) as client:
        pid = _upload(client, "eda_crash.csv", CLEAN_CSV)
        monkeypatch.setattr(saved_analyses, "save", flaky_save)

        start = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_analyst"})
        assert start.status_code == 202
        rid = start.json()["id"]
        crashed = _wait_settled(rid)
        assert crashed["status"] == "failed", crashed
        assert len(crashed["state"]["explore_snapshot_ids"]) == 2
        assert crashed["state"]["quality_audit_id"] is not None

        # Restore working save and resume from checkpoint.
        monkeypatch.setattr(saved_analyses, "save", real_save)
        resumed = client.post(f"/api/master/runs/{rid}/resume")
        assert resumed.status_code == 202
        done = _wait_settled(rid)
        assert done["status"] == "completed", done

        with storage.connect() as con:
            audits = con.execute("SELECT COUNT(*) FROM report_quality_audits_v1 WHERE project_id=?", (pid,)).fetchone()[0]
            snaps = con.execute("SELECT COUNT(*) FROM explore_snapshots_v1 WHERE project_id=?", (pid,)).fetchone()[0]
            reps = con.execute("SELECT COUNT(*) FROM reports_v1 WHERE project_id=?", (pid,)).fetchone()[0]
            step_keys = [
                r[0]
                for r in con.execute("SELECT step_key FROM master_run_steps_v1 WHERE run_id=?", (rid,)).fetchall()
            ]
        assert audits == 1
        assert snaps == len(done["result"]["saved_charts"])
        assert reps == 1
        assert len(step_keys) == len(set(step_keys))


def test_master_analyst_resume_after_report_saved_creates_no_duplicate_report(env_setup):
    with fixture_client(main.app) as client:
        pid = _upload(client, "rep_dup.csv", CLEAN_CSV)
        start = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_analyst"})
        assert start.status_code == 202
        rid = start.json()["id"]
        done = _wait_settled(rid)
        assert done["status"] == "completed"
        rep_id = done["report_id"]

        # Simulate crash right after report saved but before terminal status update.
        state = dict(done["state"])
        state["next_step"] = "assemble_report"
        state["report_id"] = rep_id
        master_workflows._update_run(
            rid,
            status="interrupted",
            stage_label="Interrupted",
            state=state,
            report_id=rep_id,
            completed=False,
        )
        resumed = client.post(f"/api/master/runs/{rid}/resume")
        assert resumed.status_code == 202
        done2 = _wait_settled(rid)
        assert done2["status"] == "completed"
        assert done2["report_id"] == rep_id
        with storage.connect() as con:
            reps = con.execute("SELECT COUNT(*) FROM reports_v1 WHERE project_id=?", (pid,)).fetchone()[0]
            revs = con.execute("SELECT COUNT(*) FROM report_revisions_v1 WHERE report_id=?", (rep_id,)).fetchone()[0]
        assert reps == 1
        assert revs == 1


def test_master_scientist_resume_reuses_completed_cv_and_locked_holdout(env_setup):
    with fixture_client(main.app) as client:
        pid = _upload(client, "sci_resume.csv", _cls_csv(80))
        start = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"})
        rid = start.json()["id"]
        tg = _wait_settled(rid)
        assert tg["pending_gate"]["gate_type"] == "target_selection"

        client.post(
            f"/api/master/runs/{rid}/respond",
            json={"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
        )
        mg = _wait_settled(rid)
        assert mg["pending_gate"]["gate_type"] == "model_selection"
        eid = mg["experiment_id"]
        winner = mg["pending_gate"]["recommended_model"]

        # Subcase A: Simulate crash after CV completed before model_selection_gate persisted.
        st = dict(mg["state"])
        st["next_step"] = "bounded_cv_training"
        st["experiment_id"] = eid
        master_workflows._update_run(
            rid, status="interrupted", stage_label="Interrupted", pending_gate=None, state=st, experiment_id=eid
        )
        client.post(f"/api/master/runs/{rid}/resume")
        mg2 = _wait_settled(rid)
        assert mg2["status"] == "waiting_for_approval"
        assert mg2["pending_gate"]["gate_type"] == "model_selection"
        assert mg2["experiment_id"] == eid
        with storage.connect() as con:
            exp_count = con.execute("SELECT COUNT(*) FROM experiments WHERE project_id=?", (pid,)).fetchone()[0]
        assert exp_count == 1

        # Complete holdout lock & report once.
        client.post(f"/api/master/runs/{rid}/respond", json={"action": "confirm_holdout", "model_key": winner})
        done = _wait_settled(rid)
        assert done["status"] == "completed"
        rep_id = done["report_id"]

        # Subcase B: Simulate crash after select_model locked holdout before report persisted.
        st2 = dict(done["state"])
        st2["next_step"] = "holdout_evaluation_and_report"
        st2.pop("report_id", None)
        master_workflows._update_run(
            rid, status="interrupted", stage_label="Interrupted", pending_gate=None, state=st2, report_id=rep_id
        )
        client.post(f"/api/master/runs/{rid}/resume")
        done2 = _wait_settled(rid)
        assert done2["status"] == "completed"
        assert done2["experiment_id"] == eid
        assert done2["report_id"] == rep_id
        with storage.connect() as con:
            reps = con.execute("SELECT COUNT(*) FROM reports_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        assert reps == 1


def test_master_scientist_holdout_and_model_selection_safeguards(env_setup):
    with fixture_client(main.app) as client:
        # 1. Unready model key refused (422) & external /select MUST be rejected (409) while paused at model_selection.
        pid = _upload(client, "guards.csv", _cls_csv(80))
        rid = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"}).json()["id"]
        _wait_settled(rid)
        client.post(
            f"/api/master/runs/{rid}/respond",
            json={"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
        )
        mg = _wait_settled(rid)
        eid = mg["experiment_id"]
        winner = mg["pending_gate"]["recommended_model"]
        ready_keys = [m["key"] for m in mg["pending_gate"]["models"] if m["status"] == "ready"]
        other_key = next((k for k in ready_keys if k != winner), None)

        bad_key = client.post(f"/api/master/runs/{rid}/respond", json={"action": "confirm_holdout", "model_key": "nonexistent_model"})
        assert bad_key.status_code == 422

        # External bypass via /api/experiments/{eid}/select MUST be refused with 409, leaving holdout untouched.
        ext = client.post(f"/api/experiments/{eid}/select", json={"model_key": winner})
        assert ext.status_code == 409, ext.text
        exp_untouched = storage.get_experiment(eid)
        assert exp_untouched["selected_model"] is None
        assert exp_untouched["final_results"] is None

        # Master Scientist's own explicit confirm_holdout succeeds ONCE.
        lock = client.post(f"/api/master/runs/{rid}/respond", json={"action": "confirm_holdout", "model_key": winner})
        assert lock.status_code == 202, lock.text
        done = _wait_settled(rid)
        assert done["status"] == "completed", done
        assert done["result"]["holdout_evaluated"] is True
        exp_locked = storage.get_experiment(eid)
        assert exp_locked["selected_model"] == winner
        assert exp_locked["final_results"] is not None

        # After lock: duplicate Master Scientist confirm_holdout and different external /select both return 409.
        dup = client.post(f"/api/master/runs/{rid}/respond", json={"action": "confirm_holdout", "model_key": winner})
        assert dup.status_code == 409
        if other_key:
            ext_diff = client.post(f"/api/experiments/{eid}/select", json={"model_key": other_key})
            assert ext_diff.status_code == 409

        # Same locked model_key via external /select returns read-only locked results (200).
        ext_same = client.post(f"/api/experiments/{eid}/select", json={"model_key": winner})
        assert ext_same.status_code == 200
        assert ext_same.json()["selected_model"] == winner

        # 2. stop_without_holdout MUST keep external /select blocked (409) and holdout untouched.
        pid_stop = _upload(client, "stop_guard.csv", _cls_csv(80))
        rid_stop = client.post(f"/api/projects/{pid_stop}/master/start", json={"mode": "master_scientist"}).json()["id"]
        _wait_settled(rid_stop)
        client.post(
            f"/api/master/runs/{rid_stop}/respond",
            json={"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
        )
        mg_stop = _wait_settled(rid_stop)
        stopped_eid = mg_stop["experiment_id"]
        stopped_winner = mg_stop["pending_gate"]["recommended_model"]
        stop_resp = client.post(f"/api/master/runs/{rid_stop}/respond", json={"action": "stop_without_holdout"})
        assert stop_resp.status_code == 202
        assert stop_resp.json()["status"] == "completed"
        ext_after_stop = client.post(f"/api/experiments/{stopped_eid}/select", json={"model_key": stopped_winner})
        assert ext_after_stop.status_code == 409, ext_after_stop.text
        assert storage.get_experiment(stopped_eid)["selected_model"] is None
        assert storage.get_experiment(stopped_eid)["final_results"] is None

        # 3. Standalone (non-Master) Model Lab experiment still allows external /select (200).
        pid_ml = _upload(client, "standalone_ml.csv", _cls_csv(80))
        ml_resp = client.post(
            f"/api/projects/{pid_ml}/experiments",
            json={
                "target": "Outcome",
                "task": "classification",
                "excluded": [],
                "models": ["logistic_regression", "decision_tree"],
                "split_strategy": "random",
                "acknowledge_random_split": True,
            },
        )
        assert ml_resp.status_code == 202, ml_resp.text
        standalone_eid = ml_resp.json()["id"]
        deadline = time.monotonic() + 20.0
        standalone_exp = None
        while time.monotonic() < deadline:
            standalone_exp = storage.get_experiment(standalone_eid)
            if standalone_exp and standalone_exp["status"] == "completed":
                break
            time.sleep(0.05)
        assert standalone_exp and standalone_exp["status"] == "completed", standalone_exp
        standalone_key = next(m["key"] for m in standalone_exp["results"]["models"] if m["status"] == "ready")
        ext_standalone = client.post(f"/api/experiments/{standalone_eid}/select", json={"model_key": standalone_key})
        assert ext_standalone.status_code == 200, ext_standalone.text
        assert ext_standalone.json()["selected_model"] == standalone_key

        # 4. Stale dataset version while paused at model_selection blocks confirm_holdout (409).
        pid2 = _upload(client, "stale_guard.csv", _cls_csv(80))
        rid2 = client.post(f"/api/projects/{pid2}/master/start", json={"mode": "master_scientist"}).json()["id"]
        _wait_settled(rid2)
        client.post(
            f"/api/master/runs/{rid2}/respond",
            json={"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
        )
        mg2 = _wait_settled(rid2)
        eid2 = mg2["experiment_id"]
        winner2 = mg2["pending_gate"]["recommended_model"]
        with storage.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            con.execute("UPDATE quality_state SET current_version=1 WHERE project_id=?", (pid2,))
        stale_resp = client.post(f"/api/master/runs/{rid2}/respond", json={"action": "confirm_holdout", "model_key": winner2})
        assert stale_resp.status_code == 409
        assert master_workflows.get_run(rid2)["status"] == "stale"
        assert storage.get_experiment(eid2)["final_results"] is None

        # 5. Noise target triggers explicit baseline warning at model_selection gate.
        pid3 = _upload(client, "noise.csv", _noise_csv(60))
        rid3 = client.post(f"/api/projects/{pid3}/master/start", json={"mode": "master_scientist"}).json()["id"]
        _wait_settled(rid3)
        client.post(
            f"/api/master/runs/{rid3}/respond",
            json={"action": "select_target", "target": "Target", "split_strategy": "random", "acknowledge_random_split": True},
        )
        mg3 = _wait_settled(rid3)
        assert mg3["pending_gate"]["gate_type"] == "model_selection"
        assert mg3["pending_gate"]["beats_dev_baseline"] is False
        assert mg3["pending_gate"]["warning"] is not None
        assert "baseline" in mg3["pending_gate"]["warning"].lower()
