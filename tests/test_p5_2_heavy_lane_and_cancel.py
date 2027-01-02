"""P5.2 tests: live one-heavy-lane arbitration, instant AI fallback, and fast cooperative cancel."""
from __future__ import annotations

import hashlib
import threading
import time
from contextlib import closing

import pytest

from backend import (
    ai_provider,
    autonomy,
    bundled_inference,
    investigations,
    main,
    model_artifacts,
    model_publication,
    operations,
    quality,
    resource_policy,
    storage,
)
from tests.fixture_http import fixture_client
from tests.settings_fixture import fixture_store


@pytest.fixture
def env_store(monkeypatch, tmp_path):
    home = tmp_path / "p5-2-lane"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    monkeypatch.setattr(resource_policy, "_settings_store", lambda: fixture_store(home))
    monkeypatch.setattr(ai_provider, "_settings_store", lambda: fixture_store(home))
    monkeypatch.setattr(resource_policy, "_physical_memory_bytes", lambda: (8 * 1024**3, 3 * 1024**3, "fixture"))
    storage.init()
    quality._init_tables()
    investigations.init()
    autonomy.init()
    rows = ["Region,Score,Outcome"]
    for i in range(40):
        reg = "North" if i % 2 == 0 else "South"
        score = 10 + (i % 10) * 5 + (20 if reg == "North" else 0)
        out = "Y" if (i % 3 != 0) else "N"
        rows.append(f"{reg},{score},{out}")
    raw = ("\n".join(rows) + "\n").encode("utf-8")
    src = home / "datasets" / "lane.csv"
    src.write_bytes(raw)
    pid = storage.save_project(
        "Lane Project", "lane.csv", ".csv", src, {"rows": 40},
        original_sha256=hashlib.sha256(raw).hexdigest(),
    )
    return pid, home


def _exp_body():
    return {
        "target": "Outcome",
        "task": "classification",
        "excluded_features": [],
        "models": ["logistic_regression"],
        "acknowledge_random_split": True,
        "acknowledge_feature_risks": True,
        "split_strategy": "random",
    }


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


def _wait_until(predicate, timeout=6.0, interval=0.05):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return False


def test_resource_status_and_preflight_reflect_active_ml_lane(env_store):
    pid, _ = env_store
    eid = storage.new_experiment_with_capacity(pid, _ml_config())
    assert storage.claim_queued_experiment(eid)

    with closing(fixture_client(main.app)) as client:
        st = client.get("/api/resource/status")
        assert st.status_code == 200, st.text
        body = st.json()
        # Preserve P1 keys untouched
        assert body["policy_effect"] == "low_memory_new_work_preflight_only_no_scheduler"
        assert body["heavy_lane"]["busy"] is True
        assert body["heavy_lane"]["ml_training_active"] is True
        assert body["heavy_lane"]["autonomy_active"] is False
        assert body["heavy_lane"]["active_operation"]["id"] == eid

        pf_train = client.get("/api/resource/preflight?operation=training")
        assert pf_train.status_code == 200
        assert pf_train.json()["decision"] == "defer"
        assert pf_train.json()["code"] == "heavy_lane_busy"

        pf_inf = client.get("/api/resource/preflight?operation=local_inference")
        assert pf_inf.status_code == 200
        assert pf_inf.json()["decision"] == "defer"
        assert pf_inf.json()["code"] == "heavy_lane_busy"

        dup = client.post(f"/api/projects/{pid}/experiments", json=_exp_body())
        assert dup.status_code == 503
        assert dup.json()["detail"]["code"] == "ml_training_slot_busy"
        assert dup.json()["detail"]["retryable"] is True

        # Cancel/finish clears the heavy lane immediately
        assert storage.finish_running_experiment(eid, "completed", results={"models": []})
        st_after = client.get("/api/resource/status").json()
        assert st_after["heavy_lane"]["busy"] is False
        assert st_after["heavy_lane"]["active_operation"] is None
        assert client.get("/api/resource/preflight?operation=training").json()["decision"] == "allow"


def test_autonomy_waits_for_ml_then_runs_automatically_without_retry(env_store):
    pid, _ = env_store
    eid = storage.new_experiment_with_capacity(pid, _ml_config())
    assert storage.claim_queued_experiment(eid)

    inv = investigations.create(pid, "Summarize outcome distribution across regions")
    planner_called = threading.Event()
    calls = []

    def fake_planner(context):
        planner_called.set()
        calls.append(len(context["already_completed_steps"]))
        if not context["already_completed_steps"]:
            return {
                "intent": "run_tool",
                "tool": "overview",
                "columns": [],
                "reason": "Inspect dataset shape",
            }
        return {
            "intent": "suggest_finish",
            "tool": "none",
            "columns": [],
            "reason": "Overview completed",
        }

    autonomy.start(inv["id"], max_steps=3, planner=fake_planner)
    assert _wait_until(
        lambda: (autonomy.for_investigation(inv["id"]) or {}).get("status") == "waiting_for_resources",
        timeout=3.0,
    )
    time.sleep(0.35)
    waiting = autonomy.for_investigation(inv["id"])
    assert waiting["status"] == "waiting_for_resources"
    assert waiting["stop_reason"] == "Waiting for active ML training to finish"
    assert not planner_called.is_set()

    # Check waiting_count reflects the queued autonomy run while ML is active.
    lane = operations.heavy_lane_status()
    assert lane["ml_training_active"] is True
    assert lane["waiting_count"] >= 1

    # Finish ML job — autonomy must advance automatically with zero manual retries.
    assert storage.finish_running_experiment(eid, "completed", results={"models": []})
    assert _wait_until(
        lambda: (autonomy.for_investigation(inv["id"]) or {}).get("status") == "ready_for_review",
        timeout=5.0,
    )
    finished = autonomy.for_investigation(inv["id"])
    assert finished["status"] == "ready_for_review"
    assert calls == [0, 1]
    assert operations.heavy_lane_status()["busy"] is False


def test_ml_training_refused_while_autonomy_holds_heavy_lane(env_store):
    pid, _ = env_store
    inv = investigations.create(pid, "Compare scores across regions")
    in_planner = threading.Event()
    release_planner = threading.Event()

    def gated_planner(context):
        in_planner.set()
        release_planner.wait(timeout=5.0)
        if not context["already_completed_steps"]:
            return {"intent": "run_tool", "tool": "overview", "columns": [], "reason": "Overview first"}
        return {"intent": "suggest_finish", "tool": "none", "columns": [], "reason": "Done"}

    try:
        autonomy.start(inv["id"], max_steps=2, planner=gated_planner)
        assert in_planner.wait(timeout=4.0)

        with closing(fixture_client(main.app)) as client:
            st = client.get("/api/resource/status").json()
            assert st["heavy_lane"]["busy"] is True
            assert st["heavy_lane"]["autonomy_active"] is True
            assert st["heavy_lane"]["active_operation"]["id"] == inv["id"]

            resp = client.post(f"/api/projects/{pid}/experiments", json=_exp_body())
            assert resp.status_code == 503, resp.text
            detail = resp.json()["detail"]
            assert detail["code"] == "heavy_lane_busy"
            assert detail["retryable"] is True
            assert detail["active_operation"]["kind"] == "autonomy_run"
    finally:
        release_planner.set()

    assert _wait_until(
        lambda: (autonomy.for_investigation(inv["id"]) or {}).get("status") == "ready_for_review",
        timeout=5.0,
    )
    with closing(fixture_client(main.app)) as client:
        ok = client.post(f"/api/projects/{pid}/experiments", json=_exp_body())
        assert ok.status_code == 202, ok.text
        new_eid = ok.json()["id"]
        done = _wait_until(
            lambda: (storage.get_experiment(new_eid) or {}).get("status") in ("completed", "failed", "cancelled"),
            timeout=5.0,
        )
        assert done
        assert storage.get_experiment(new_eid)["status"] == "completed"
        assert not operations.heavy_lane_status()["busy"]


def test_local_ai_falls_back_instantly_during_active_ml(env_store, monkeypatch):
    pid, _ = env_store
    eid = storage.new_experiment_with_capacity(pid, _ml_config())
    assert storage.claim_queued_experiment(eid)

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("Local LLM must not be invoked while ML holds the heavy lane")

    monkeypatch.setattr(ai_provider, "_call_ollama", fail_if_called)
    monkeypatch.setattr(bundled_inference, "generate", fail_if_called)

    t0 = time.monotonic()
    result = ai_provider.respond(
        {"columns": ["Region", "Score"]},
        "explore",
        "Summarize key patterns",
        "Deterministic local summary ready.",
        selected_provider="ollama",
    )
    elapsed = time.monotonic() - t0
    assert elapsed < 0.5
    assert result["fallback"] is True
    assert result["local_status"] == "heavy_lane_busy"
    assert "heavy lane" in result["reason"].lower()
    assert result["answer"] == "Deterministic local summary ready."


def test_fast_cancel_ack_and_slow_planner_cannot_overwrite_cancelled(env_store):
    pid, _ = env_store

    # 1. Queued & running ML cancel ack <= 1.0s
    queued_eid = storage.new_experiment_with_capacity(pid, _ml_config())
    with closing(fixture_client(main.app)) as client:
        t0 = time.monotonic()
        r = client.post(f"/api/operations/ml_training/{queued_eid}/cancel")
        assert time.monotonic() - t0 <= 1.0
        assert r.status_code == 200
        assert r.json()["status"] == "cancelled"

    running_eid = storage.new_experiment_with_capacity(pid, _ml_config())
    assert storage.claim_queued_experiment(running_eid)
    with closing(fixture_client(main.app)) as client:
        t0 = time.monotonic()
        r = client.post(f"/api/experiments/{running_eid}/cancel")
        assert time.monotonic() - t0 <= 1.0
        assert r.status_code == 200
        assert r.json()["status"] == "cancellation_requested"
    storage.finish_interrupted_experiment(running_eid, "cancelled")

    # Follow-up ML job can immediately reserve the slot
    next_eid = storage.new_experiment_with_capacity(pid, _ml_config())
    assert storage.request_training_cancel(next_eid) == "cancelled"

    # 2. Autonomy cancel ack <= 1.0s while planner is blocked; slow return stays cancelled
    inv = investigations.create(pid, "Inspect score distribution")
    in_planner = threading.Event()
    release_planner = threading.Event()
    planner_exited = threading.Event()

    def slow_planner(context):
        in_planner.set()
        release_planner.wait(timeout=5.0)
        try:
            return {
                "intent": "suggest_finish",
                "tool": "none",
                "columns": [],
                "reason": "Late planner reply after cancel",
            }
        finally:
            planner_exited.set()

    try:
        autonomy.start(inv["id"], max_steps=2, planner=slow_planner)
        assert in_planner.wait(timeout=4.0)

        with closing(fixture_client(main.app)) as client:
            t0 = time.monotonic()
            resp = client.post(f"/api/operations/autonomy_run/{inv['id']}/cancel")
            ack_s = time.monotonic() - t0
            assert ack_s <= 1.0
            assert resp.status_code == 200, resp.text
            assert resp.json()["status"] == "cancellation_requested"
            assert resp.json()["settled"] is False
            assert operations.heavy_lane_status()["draining"] is True
    finally:
        release_planner.set()

    assert planner_exited.wait(timeout=4.0)
    assert _wait_until(lambda: not operations.heavy_lane_status()["busy"], timeout=3.0)
    final_run = autonomy.for_investigation(inv["id"])
    assert final_run["status"] == "cancelled"
    assert final_run["steps"] == []

    # Slot is genuinely released: a new ML job can be submitted right away
    with closing(fixture_client(main.app)) as client:
        ok = client.post(f"/api/projects/{pid}/experiments", json=_exp_body())
        assert ok.status_code == 202, ok.text
        client.post(f"/api/experiments/{ok.json()['id']}/cancel")


def test_ml_cancel_right_before_commit_prevents_partial_publication(env_store, monkeypatch):
    pid, home = env_store
    config = _ml_config()
    eid = storage.new_experiment_with_capacity(pid, config)
    assert storage.claim_queued_experiment(eid)
    source_sha = storage.model_training_source(eid, pid, config)

    # Tiny real serializable object; commit hook injects cooperative cancel right before UPDATE.
    results = {
        "task": "classification",
        "models": [{"key": "logistic_regression", "status": "ready"}],
    }
    pipes = {"logistic_regression": {"dummy": 1}}
    holdout = ([[1.0]], ["Y"])

    real_commit = storage.commit_model_publication

    def cancel_then_commit(receipt, res, *, verify_final):
        assert storage.request_training_cancel(eid) == "cancellation_requested"
        return real_commit(receipt, res, verify_final=verify_final)

    monkeypatch.setattr(storage, "commit_model_publication", cancel_then_commit)

    with pytest.raises(storage.TrainingInterrupted) as exc_info:
        model_artifacts.publish(eid, config, source_sha, results, pipes, holdout)
    assert exc_info.value.status == "cancelled"
    storage.finish_interrupted_experiment(eid, exc_info.value.status)

    exp = storage.get_experiment(eid)
    assert exp["status"] == "cancelled"
    assert exp["results"] is None
    with storage.connect() as con:
        receipt = model_publication.read(con, eid)
    assert receipt is not None
    assert receipt.state == "interrupted"
    assert not (home / "models" / eid).exists()
    assert not (home / "models" / (eid + ".publishing")).exists()
