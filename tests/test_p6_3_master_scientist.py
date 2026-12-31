"""P6.3a + P6.3b verification: Master Scientist explicit target gate, abstention, A3 preflight, A2 holdout lock & report."""
from __future__ import annotations

import hashlib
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
    quality,
    reports,
    storage,
)
from tests.fixture_http import fixture_client


@pytest.fixture
def env_setup(monkeypatch, tmp_path):
    home = tmp_path / "p6_3"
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


def _classification_csv(rows: int = 80, include_date_and_leak: bool = False) -> bytes:
    header = "Region,F1,F2,F3,Outcome"
    if include_date_and_leak:
        header = "OrderDate,Region,F1,F2,post_outcome_score,Outcome"
    lines = [header]
    for i in range(rows):
        reg = ["North", "South", "East", "West"][i % 4]
        f1 = round((i * 1.7) % 100, 2)
        f2 = round((i * 3.1) % 50, 2)
        f3 = round(((i % 13) - 6) * 1.5, 2)
        score = f1 + f2 + (12 if reg in ("North", "East") else -10)
        outcome = "Y" if score > 75 else "N"
        if include_date_and_leak:
            leak = round(score + (30 if outcome == "Y" else -30), 2)
            # Distinct monotonic calendar dates so time-split boundary never crosses ties.
            month = 1 + (i // 28)
            day = (i % 28) + 1
            lines.append(f"2026-{month:02d}-{day:02d},{reg},{f1},{f2},{leak},{outcome}")
        else:
            lines.append(f"{reg},{f1},{f2},{f3},{outcome}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _regression_csv(rows: int = 80) -> bytes:
    lines = ["Region,Size,Rooms,Age,Price"]
    for i in range(rows):
        reg = ["North", "South", "East", "West"][i % 4]
        size = 50 + (i % 15) * 10
        rooms = 1 + (i % 5)
        age = (i * 3) % 40
        bonus = 40 if reg == "North" else (20 if reg == "East" else 0)
        price = size * 2.5 + rooms * 35 - age * 0.8 + bonus
        lines.append(f"{reg},{size},{rooms},{age},{price:.2f}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def test_master_scientist_refuses_auto_training_and_abstains_cleanly(env_setup):
    with fixture_client(main.app) as client:
        # Dataset with only ID and constant columns -> no valid supervised target.
        id_csv = b"customer_id,constant_col,notes\nC001,same,alpha\nC002,same,beta\nC003,same,gamma\nC004,same,delta\n"
        pid = _upload(client, "no_target.csv", id_csv)

        start = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"})
        assert start.status_code == 202
        paused = _wait_settled(start.json()["id"])

        assert paused["status"] == "waiting_for_approval"
        assert paused["pending_gate"]["gate_type"] == "target_selection"
        assert paused["pending_gate"]["automatic_target_selection"] is False
        assert paused["pending_gate"]["abstained"] is True
        assert paused["experiment_id"] is None
        assert not heavy_lane.status()["busy"]

        # Attempting to force an identifier or constant column fails closed with 422.
        bad_id = client.post(f"/api/master/runs/{paused['id']}/respond", json={"action": "select_target", "target": "customer_id"})
        assert bad_id.status_code == 422
        bad_const = client.post(f"/api/master/runs/{paused['id']}/respond", json={"action": "select_target", "target": "constant_col"})
        assert bad_const.status_code == 422

        # Clean abstention completes with 0 models trained.
        abstain = client.post(f"/api/master/runs/{paused['id']}/respond", json={"action": "abstain"})
        assert abstain.status_code == 202
        done = abstain.json()
        assert done["status"] == "completed"
        assert done["result"]["abstained"] is True
        assert done["experiment_id"] is None


def test_master_scientist_a3_preflight_auto_excludes_leakage_and_pauses_for_date(env_setup):
    with fixture_client(main.app) as client:
        pid = _upload(client, "ambiguous_cls.csv", _classification_csv(80, include_date_and_leak=True))
        start = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"})
        assert start.status_code == 202
        target_gate = _wait_settled(start.json()["id"])
        assert target_gate["pending_gate"]["gate_type"] == "target_selection"

        # Explicitly pick target without confirming split strategy -> A3 preflight_plan pause.
        pick = client.post(
            f"/api/master/runs/{target_gate['id']}/respond",
            json={"action": "select_target", "target": "Outcome"},
        )
        assert pick.status_code == 202
        preflight = _wait_settled(target_gate["id"])
        assert preflight["status"] == "waiting_for_approval", preflight
        assert preflight["pending_gate"]["gate_type"] == "preflight_plan"
        assert preflight["pending_gate"]["split_ambiguity"]["ambiguous"] is True
        assert "OrderDate" in preflight["pending_gate"]["split_ambiguity"]["temporal_columns"]
        excluded_names = {x["column"] for x in preflight["pending_gate"]["auto_excluded"]}
        assert "post_outcome_score" in excluded_names
        assert preflight["experiment_id"] is None

        # Confirming random split without acknowledgment fails closed with 422.
        unacked = client.post(
            f"/api/master/runs/{preflight['id']}/respond",
            json={"action": "confirm_preflight", "split_strategy": "random", "acknowledge_random_split": False},
        )
        assert unacked.status_code == 422

        # Confirm time-based split -> CV runs -> A2 model_selection pause (holdout untouched).
        confirmed = client.post(
            f"/api/master/runs/{preflight['id']}/respond",
            json={"action": "confirm_preflight", "split_strategy": "time", "split_column": "OrderDate"},
        )
        assert confirmed.status_code == 202
        model_gate = _wait_settled(preflight["id"])
        assert model_gate["status"] == "waiting_for_approval", model_gate
        assert model_gate["pending_gate"]["gate_type"] == "model_selection"
        assert model_gate["pending_gate"]["holdout_evaluated"] is False
        eid = model_gate["experiment_id"]
        assert eid is not None
        assert storage.get_experiment(eid)["final_results"] is None

        # Confirm holdout ONCE -> completes with checksummed report & reproducibility ledger.
        winner = model_gate["pending_gate"]["recommended_model"]
        assert winner is not None
        lock = client.post(
            f"/api/master/runs/{model_gate['id']}/respond",
            json={"action": "confirm_holdout", "model_key": winner},
        )
        assert lock.status_code == 202
        done = _wait_settled(model_gate["id"])
        assert done["status"] == "completed", done
        assert done["result"]["holdout_evaluated"] is True
        assert done["result"]["ledger"]["experiment_id"] == eid
        assert done["result"]["ledger"]["split_strategy"] == "time"
        assert "post_outcome_score" in done["result"]["ledger"]["excluded_features"]
        assert done["report_id"] is not None
        assert not heavy_lane.status()["busy"]

        # Second attempt to re-lock holdout fails closed with 409.
        dup = client.post(f"/api/master/runs/{done['id']}/respond", json={"action": "confirm_holdout", "model_key": winner})
        assert dup.status_code == 409


def test_master_scientist_regression_and_stop_without_holdout(env_setup):
    with fixture_client(main.app) as client:
        pid = _upload(client, "housing_reg.csv", _regression_csv(80))
        orig_sha = hashlib.sha256(Path(storage.get_project(pid)["dataset_path"]).read_bytes()).hexdigest()

        start = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"})
        assert start.status_code == 202
        tg = _wait_settled(start.json()["id"])

        pick = client.post(
            f"/api/master/runs/{tg['id']}/respond",
            json={"action": "select_target", "target": "Price", "split_strategy": "random", "acknowledge_random_split": True},
        )
        assert pick.status_code == 202
        mg = _wait_settled(tg["id"])
        assert mg["status"] == "waiting_for_approval", mg
        assert mg["pending_gate"]["gate_type"] == "model_selection"
        assert mg["pending_gate"]["task"] == "regression"
        assert mg["pending_gate"]["beats_dev_baseline"] is True

        # User stops cleanly keeping 20% holdout untouched.
        stop = client.post(
            f"/api/master/runs/{mg['id']}/respond",
            json={"action": "stop_without_holdout"},
        )
        assert stop.status_code == 202
        done = stop.json()
        assert done["status"] == "completed"
        assert done["result"]["holdout_evaluated"] is False
        assert storage.get_experiment(done["experiment_id"])["final_results"] is None
        assert hashlib.sha256(Path(storage.get_project(pid)["dataset_path"]).read_bytes()).hexdigest() == orig_sha
