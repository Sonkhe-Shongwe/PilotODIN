"""P6.1a + P6.1b verification: shared Master workflow backbone & P5 durability."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from backend import (
    autonomy,
    heavy_lane,
    investigations,
    main,
    master_workflows,
    operations,
    project_lifecycle,
    quality,
    reports,
    storage,
)
from tests.fixture_http import fixture_client


@pytest.fixture
def isolated_env(monkeypatch, tmp_path):
    home = tmp_path / "p6_1"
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


def _upload_csv(client, name="sample.csv", content=b"Region,Revenue,Units\nNorth,100,2\nSouth,200,4\nNorth,150,3\nSouth,250,5\n"):
    resp = client.post("/api/projects", files={"file": (name, content, "text/csv")})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_schema_step_ledger_and_operations_projection(isolated_env):
    with fixture_client(main.app) as client:
        pid = _upload_csv(client)
        run = master_workflows.start_run(pid, "master_analyst", objective="Check revenue trends", spawn_worker=False)
        assert run["status"] == "queued"
        assert run["mode"] == "master_analyst"
        assert run["dataset_version"] == 0
        assert run["policy"]["automatic_target_selection"] is False

        step = master_workflows._record_step(
            run["id"], "profile_and_semantics", "Profile dataset", "completed", {"rows": 4}, 0
        )
        assert step["ordinal"] == 1

        ops = client.get("/api/operations").json()
        matched = [o for o in ops["operations"] if o["operation_id"] == f"master_analyst:{run['id']}"]
        assert len(matched) == 1
        op = matched[0]
        assert op["kind"] == "master_analyst"
        assert op["step_count"] == 1
        assert op["can_cancel"] is True
        assert op["is_terminal"] is False

        # Cancel idle queued run settles immediately.
        cancel = client.post(f"/api/operations/master_analyst/{run['id']}/cancel")
        assert cancel.status_code == 200
        body = cancel.json()
        assert body["status"] == "cancelled"
        assert body["settled"] is True
        assert not heavy_lane.status()["busy"]


def test_archived_project_and_stale_version_refused(isolated_env):
    with fixture_client(main.app) as client:
        pid = _upload_csv(client)
        run = master_workflows.start_run(pid, "master_analyst", spawn_worker=False)
        # Simulate external version bump so run becomes stale.
        with storage.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            con.execute("UPDATE quality_state SET current_version=1 WHERE project_id=?", (pid,))
        stale_run = master_workflows.get_run(run["id"])
        assert stale_run["is_stale"] is True
        with pytest.raises(master_workflows.MasterWorkflowError) as exc:
            master_workflows.resume_run(run["id"], spawn_worker=False)
        assert exc.value.status == 409

        # Archive project refuses new Master runs with 409.
        project_lifecycle.change(pid, "archive", 0)
        resp = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_analyst"})
        assert resp.status_code == 409


def test_atomic_heavy_lane_arbitration_and_delayed_cancel_settlement(isolated_env, monkeypatch):
    with fixture_client(main.app) as client:
        pid = _upload_csv(client)

        entered = threading.Event()
        release = threading.Event()

        def fake_analyst(run_id, cancel_event):
            entered.set()
            assert release.wait(timeout=5.0)
            master_workflows._check_cancel(run_id, cancel_event)

        monkeypatch.setattr(master_workflows, "_run_master_analyst", fake_analyst)

        # Simultaneous launch storm: exactly 1 of 3 acquires the heavy lane.
        barrier = threading.Barrier(3)
        outcomes: list[tuple[str, int]] = []
        lock = threading.Lock()

        def attempt():
            barrier.wait()
            try:
                r = master_workflows.start_run(pid, "master_analyst")
                with lock:
                    outcomes.append(("ok", r["id"]))
            except master_workflows.MasterWorkflowError as exc:
                with lock:
                    outcomes.append(("err", exc.status))

        threads = [threading.Thread(target=attempt) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5.0)

        oks = [x for x in outcomes if x[0] == "ok"]
        errs = [x for x in outcomes if x[0] == "err"]
        assert len(oks) == 1, outcomes
        assert len(errs) == 2 and all(s == 503 for _, s in errs), outcomes

        winner_id = oks[0][1]
        assert entered.wait(timeout=3.0)
        assert heavy_lane.status()["busy"] is True
        assert heavy_lane.status()["master_active"] is True

        # Cancel while worker is still blocked: returns NOT settled, lane stays draining.
        c_resp = client.post(f"/api/operations/master_analyst/{winner_id}/cancel")
        assert c_resp.status_code == 200
        c_body = c_resp.json()
        assert c_body["status"] == "cancellation_requested"
        assert c_body["settled"] is False
        assert heavy_lane.is_draining("master_analyst", winner_id) is True

        # Second start MUST be refused while draining.
        refused = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"})
        assert refused.status_code == 503

        # Release worker; wait for clean settlement.
        release.set()
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and heavy_lane.status()["busy"]:
            time.sleep(0.02)
        assert not heavy_lane.status()["busy"]
        final = master_workflows.get_run(winner_id)
        assert final["status"] == "cancelled"


def test_real_subprocess_crash_recovery_marks_interrupted(isolated_env):
    with fixture_client(main.app) as client:
        pid = _upload_csv(client)
        run = master_workflows.start_run(pid, "master_analyst", spawn_worker=False)
        master_workflows._record_step(
            run["id"], "profile_and_semantics", "Profile dataset", "completed", {"rows": 4}, 0
        )
        master_workflows._update_run(run["id"], status="running", stage_label="Running step")

    # Simulate abrupt hard kill (no cleanup) by spawning a child that writes nothing and dies,
    # then a fresh backend startup calls recover_interrupted_runs().
    env = {**os.environ, "PILOTODIN_HOME": str(isolated_env)}
    code = (
        "import sys; sys.path.insert(0, '.'); "
        "from backend import storage, master_workflows; "
        f"from pathlib import Path; storage.HOME = Path({str(isolated_env)!r}); "
        f"storage.DB_PATH = storage.HOME / 'pilotodin.sqlite3'; "
        "n = master_workflows.recover_interrupted_runs(); "
        "print(n)"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True)
    assert int(proc.stdout.strip()) == 1

    recovered = master_workflows.get_run(run["id"])
    assert recovered["status"] == "interrupted"
    assert len(recovered["steps"]) == 1  # Prior verified step preserved.
    op = operations.get_operation("master_analyst", run["id"])
    assert op is not None and op["can_resume"] is True
