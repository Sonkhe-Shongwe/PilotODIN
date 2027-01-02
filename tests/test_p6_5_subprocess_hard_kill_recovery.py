"""P6.5 genuine OS subprocess hard-kill (TerminateProcess / proc.kill) recovery tests.

Each test spawns a real child Python process pointed at an isolated PILOTODIN_HOME,
lets it commit real SQLite artifacts at a critical boundary, signals a marker file,
hard-kills the child with proc.kill() (zero graceful cleanup or finally blocks),
and verifies that a cold fresh process recovers cleanly without duplicate artifacts,
duplicate steps, duplicate training runs, or repeated locked holdout evaluation.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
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
    storage,
)
from tests.fixture_http import fixture_client

REPO_ROOT = Path(__file__).resolve().parents[1]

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


@pytest.fixture
def env_setup(monkeypatch, tmp_path):
    home = tmp_path / "p6_5_kill"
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


def _upload(client, name: str, data: bytes) -> str:
    resp = client.post("/api/projects", files={"file": (name, data, "text/csv")})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _wait_for_marker(proc: subprocess.Popen, marker: Path, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if marker.exists():
            return
        if proc.poll() is not None:
            out, err = proc.communicate(timeout=2)
            raise AssertionError(
                f"Child exited early (code={proc.returncode}) before writing marker {marker}.\n"
                f"STDOUT:\n{out}\nSTDERR:\n{err}"
            )
        time.sleep(0.05)
    raise TimeoutError(f"Timed out waiting for marker {marker} after {timeout}s")


def _spawn_and_hard_kill(home: Path, script: str, marker: Path, *, timeout: float = 30.0) -> None:
    env = {**os.environ, "PILOTODIN_HOME": str(home), "PYTHONPATH": str(REPO_ROOT)}
    proc = subprocess.Popen(
        [sys.executable, "-c", textwrap.dedent(script)],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        _wait_for_marker(proc, marker, timeout=timeout)
        assert proc.poll() is None, "Child must still be alive before hard kill"
        proc.kill()
        rc = proc.wait(timeout=5)
        assert rc != 0, f"Expected non-zero exit code from hard kill, got {rc}"
        assert proc.poll() is not None
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


def _run_cold_recovery_and_resume(
    home: Path,
    run_id: str,
    *,
    forbid_cv: bool = False,
    forbid_holdout_load: bool = False,
    timeout: float = 30.0,
) -> dict:
    """Run startup recovery + resume in a completely fresh OS subprocess."""
    script = f"""
    import json, time
    from pathlib import Path
    from backend import (
        autonomy, engine, heavy_lane, investigations, master_workflows,
        model_artifacts, quality, reports, storage,
    )

    home = Path({str(home)!r})
    storage.HOME = home
    storage.DB_PATH = home / "pilotodin.sqlite3"
    storage.init()
    quality._init_tables()
    investigations.init()
    autonomy.init()
    reports.init()
    master_workflows.init()
    heavy_lane.reset_for_tests()
    master_workflows.reset_for_tests()

    recovered_count = master_workflows.recover_interrupted_runs()
    after_recover = master_workflows.get_run({run_id!r})

    if {forbid_cv!r}:
        def _no_cv(*args, **kwargs):
            raise AssertionError("CV must not re-run on resume!")
        engine.run_training = _no_cv

    if {forbid_holdout_load!r}:
        def _no_holdout(*args, **kwargs):
            raise AssertionError("Locked holdout must not be re-evaluated on resume!")
        def _no_select(*args, **kwargs):
            raise AssertionError("storage.select_model must not be called again on resume!")
        model_artifacts.load_verified = _no_holdout
        storage.select_model = _no_select

    master_workflows.resume_run({run_id!r}, spawn_worker=True)
    deadline = time.monotonic() + {timeout!r}
    final_run = None
    while time.monotonic() < deadline:
        r = master_workflows.get_run({run_id!r})
        if r and not r["worker_alive"] and r["status"] not in ("queued", "running"):
            final_run = r
            break
        time.sleep(0.05)

    print(json.dumps({{
        "recovered_count": recovered_count,
        "after_recover_status": after_recover["status"] if after_recover else None,
        "final_run": final_run,
    }}))
    """
    env = {**os.environ, "PILOTODIN_HOME": str(home), "PYTHONPATH": str(REPO_ROOT)}
    proc = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(script)],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout + 15.0,
    )
    assert proc.returncode == 0, f"Recovery subprocess failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    return json.loads(lines[-1])


def _wait_in_process_settled(run_id: str, timeout: float = 25.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = master_workflows.get_run(run_id)
        if r and not r["worker_alive"] and r["status"] not in ("queued", "running"):
            return r
        time.sleep(0.05)
    return master_workflows.get_run(run_id)


def _bootstrap_child_preamble(home: Path) -> str:
    return f"""
    import time
    from pathlib import Path
    from backend import (
        autonomy, heavy_lane, investigations, master_workflows,
        model_artifacts, quality, reports, saved_analyses, storage,
    )
    home = Path({str(home)!r})
    storage.HOME = home
    storage.DB_PATH = home / "pilotodin.sqlite3"
    storage.init()
    quality._init_tables()
    investigations.init()
    autonomy.init()
    reports.init()
    master_workflows.init()
    heavy_lane.reset_for_tests()
    master_workflows.reset_for_tests()
    """


def test_subprocess_hard_kill_master_analyst_post_chart_commit_no_duplicate_artifacts(env_setup, tmp_path):
    with fixture_client(main.app) as client:
        pid = _upload(client, "kill_chart.csv", CLEAN_CSV)
        run = master_workflows.start_run(pid, "master_analyst", spawn_worker=False)
        rid = run["id"]

    marker = tmp_path / "post_chart_2.marker"
    child_script = _bootstrap_child_preamble(env_setup) + f"""
    marker = Path({str(marker)!r})
    real_save = saved_analyses.save
    calls = {{"n": 0}}
    def kill_after_second_chart(*args, **kwargs):
        res = real_save(*args, **kwargs)
        calls["n"] += 1
        if calls["n"] == 2:
            marker.write_text(res["id"], encoding="utf-8")
            time.sleep(60)
        return res
    saved_analyses.save = kill_after_second_chart
    master_workflows._update_run({rid!r}, status="interrupted", stage_label="Ready for child worker")
    master_workflows.resume_run({rid!r}, spawn_worker=True)
    time.sleep(60)
    """
    _spawn_and_hard_kill(env_setup, child_script, marker)

    rec = _run_cold_recovery_and_resume(env_setup, rid)
    assert rec["recovered_count"] >= 1
    assert rec["after_recover_status"] == "interrupted"
    done = rec["final_run"]
    assert done is not None and done["status"] == "completed", done

    with storage.connect() as con:
        audits = con.execute("SELECT COUNT(*) FROM report_quality_audits_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        snaps = con.execute("SELECT COUNT(*) FROM explore_snapshots_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        reps = con.execute("SELECT COUNT(*) FROM reports_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        revs = con.execute("SELECT COUNT(*) FROM report_revisions_v1 WHERE report_id=?", (done["report_id"],)).fetchone()[0]
        step_keys = [
            r[0]
            for r in con.execute("SELECT step_key FROM master_run_steps_v1 WHERE run_id=?", (rid,)).fetchall()
        ]
    assert audits == 1
    assert snaps == len(done["result"]["saved_charts"])
    assert snaps >= 2
    assert reps == 1
    assert revs == 1
    assert len(step_keys) == len(set(step_keys))


def test_subprocess_hard_kill_master_analyst_post_report_commit_no_duplicate_report(env_setup, tmp_path):
    with fixture_client(main.app) as client:
        pid = _upload(client, "kill_report.csv", CLEAN_CSV)
        run = master_workflows.start_run(pid, "master_analyst", spawn_worker=False)
        rid = run["id"]

    marker = tmp_path / "post_report.marker"
    child_script = _bootstrap_child_preamble(env_setup) + f"""
    marker = Path({str(marker)!r})
    real_save = reports.save
    def kill_after_report(*args, **kwargs):
        res = real_save(*args, **kwargs)
        marker.write_text(res["id"], encoding="utf-8")
        time.sleep(60)
        return res
    reports.save = kill_after_report
    master_workflows._update_run({rid!r}, status="interrupted", stage_label="Ready for child worker")
    master_workflows.resume_run({rid!r}, spawn_worker=True)
    time.sleep(60)
    """
    _spawn_and_hard_kill(env_setup, child_script, marker)
    committed_rep_id = marker.read_text(encoding="utf-8").strip()

    rec = _run_cold_recovery_and_resume(env_setup, rid)
    assert rec["recovered_count"] >= 1
    assert rec["after_recover_status"] == "interrupted"
    done = rec["final_run"]
    assert done is not None and done["status"] == "completed", done
    assert done["report_id"] == committed_rep_id

    with storage.connect() as con:
        audits = con.execute("SELECT COUNT(*) FROM report_quality_audits_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        snaps = con.execute("SELECT COUNT(*) FROM explore_snapshots_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        reps = con.execute("SELECT COUNT(*) FROM reports_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        revs = con.execute("SELECT COUNT(*) FROM report_revisions_v1 WHERE report_id=?", (committed_rep_id,)).fetchone()[0]
        step_keys = [
            r[0]
            for r in con.execute("SELECT step_key FROM master_run_steps_v1 WHERE run_id=?", (rid,)).fetchall()
        ]
    assert audits == 1
    assert snaps == len(done["result"]["saved_charts"])
    assert reps == 1
    assert revs == 1
    assert len(step_keys) == len(set(step_keys))


def test_subprocess_hard_kill_master_scientist_post_cv_publish_reuses_experiment(env_setup, tmp_path):
    with fixture_client(main.app) as client:
        pid = _upload(client, "kill_cv.csv", _cls_csv(80))
        rid = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"}).json()["id"]
        tg = _wait_in_process_settled(rid)
        assert tg["pending_gate"]["gate_type"] == "target_selection"
        resp = master_workflows.respond_gate(
            rid,
            {"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
            spawn_worker=False,
        )
        assert resp["status"] == "queued"

    marker = tmp_path / "post_cv.marker"
    child_script = _bootstrap_child_preamble(env_setup) + f"""
    marker = Path({str(marker)!r})
    real_publish = model_artifacts.publish
    def kill_after_cv_publish(*args, **kwargs):
        res = real_publish(*args, **kwargs)
        marker.write_text(str(args[0]), encoding="utf-8")
        time.sleep(60)
        return res
    model_artifacts.publish = kill_after_cv_publish
    master_workflows._update_run({rid!r}, status="interrupted", stage_label="Ready for child worker")
    master_workflows.resume_run({rid!r}, spawn_worker=True)
    time.sleep(60)
    """
    _spawn_and_hard_kill(env_setup, child_script, marker)
    committed_eid = marker.read_text(encoding="utf-8").strip()

    rec = _run_cold_recovery_and_resume(env_setup, rid, forbid_cv=True)
    assert rec["recovered_count"] >= 1
    assert rec["after_recover_status"] == "interrupted"
    mg = rec["final_run"]
    assert mg is not None and mg["status"] == "waiting_for_approval", mg
    assert mg["pending_gate"]["gate_type"] == "model_selection"
    assert mg["pending_gate"]["holdout_evaluated"] is False
    assert mg["experiment_id"] == committed_eid

    with storage.connect() as con:
        exp_count = con.execute("SELECT COUNT(*) FROM experiments WHERE project_id=?", (pid,)).fetchone()[0]
    assert exp_count == 1
    exp = storage.get_experiment(committed_eid)
    assert exp["selected_model"] is None
    assert exp["final_results"] is None


def test_subprocess_hard_kill_master_scientist_post_holdout_lock_no_repeat_holdout_or_report(env_setup, tmp_path):
    with fixture_client(main.app) as client:
        pid = _upload(client, "kill_holdout.csv", _cls_csv(80))
        rid = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"}).json()["id"]
        _wait_in_process_settled(rid)
        client.post(
            f"/api/master/runs/{rid}/respond",
            json={"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
        )
        mg = _wait_in_process_settled(rid)
        assert mg["pending_gate"]["gate_type"] == "model_selection"
        eid = mg["experiment_id"]
        winner = mg["pending_gate"]["recommended_model"]
        resp = master_workflows.respond_gate(
            rid,
            {"action": "confirm_holdout", "model_key": winner},
            spawn_worker=False,
        )
        assert resp["status"] == "queued"

    marker = tmp_path / "post_holdout.marker"
    child_script = _bootstrap_child_preamble(env_setup) + f"""
    marker = Path({str(marker)!r})
    real_select = storage.select_model
    def kill_after_holdout_lock(*args, **kwargs):
        res = real_select(*args, **kwargs)
        assert res is True
        marker.write_text("locked", encoding="utf-8")
        time.sleep(60)
        return res
    storage.select_model = kill_after_holdout_lock
    master_workflows._update_run({rid!r}, status="interrupted", stage_label="Ready for child worker")
    master_workflows.resume_run({rid!r}, spawn_worker=True)
    time.sleep(60)
    """
    _spawn_and_hard_kill(env_setup, child_script, marker)

    rec = _run_cold_recovery_and_resume(env_setup, rid, forbid_holdout_load=True)
    assert rec["recovered_count"] >= 1
    assert rec["after_recover_status"] == "interrupted"
    done = rec["final_run"]
    assert done is not None and done["status"] == "completed", done
    assert done["result"]["holdout_evaluated"] is True
    assert done["experiment_id"] == eid
    assert done["report_id"] is not None

    with storage.connect() as con:
        exp_count = con.execute("SELECT COUNT(*) FROM experiments WHERE project_id=?", (pid,)).fetchone()[0]
        reps = con.execute("SELECT COUNT(*) FROM reports_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        audits = con.execute("SELECT COUNT(*) FROM report_quality_audits_v1 WHERE project_id=?", (pid,)).fetchone()[0]
        step_keys = [
            r[0]
            for r in con.execute("SELECT step_key FROM master_run_steps_v1 WHERE run_id=?", (rid,)).fetchall()
        ]
    assert exp_count == 1
    assert reps == 1
    assert audits == 1
    assert len(step_keys) == len(set(step_keys))
