"""P5 hardening tests: atomic admission, delayed-worker cancel settlement, and status parity."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from contextlib import closing

import pytest

from backend import (
    ai_provider,
    autonomy,
    bundled_inference,
    engine,
    heavy_lane,
    investigations,
    main,
    operations,
    quality,
    resource_policy,
    storage,
)
from tests.fixture_http import fixture_client
from tests.settings_fixture import fixture_store


@pytest.fixture
def env_store(monkeypatch, tmp_path):
    heavy_lane.reset_for_tests()
    home = tmp_path / "p5-hardening"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    monkeypatch.setattr(resource_policy, "_settings_store", lambda: fixture_store(home))
    monkeypatch.setattr(ai_provider, "_settings_store", lambda: fixture_store(home))
    monkeypatch.setattr(
        resource_policy, "_physical_memory_bytes", lambda: (8 * 1024**3, 3 * 1024**3, "fixture")
    )
    storage.init()
    quality._init_tables()
    investigations.init()
    autonomy.init()
    rows = ["Region,Score,Outcome"]
    for i in range(48):
        reg = "North" if i % 2 == 0 else "South"
        score = 10 + (i % 12) * 5 + (15 if reg == "North" else 0)
        out = "Y" if (i % 3 != 0) else "N"
        rows.append(f"{reg},{score},{out}")
    raw = ("\n".join(rows) + "\n").encode("utf-8")
    src = home / "datasets" / "harden.csv"
    src.write_bytes(raw)
    pid = storage.save_project(
        "Hardening Project", "harden.csv", ".csv", src, {"rows": 48},
        original_sha256=hashlib.sha256(raw).hexdigest(),
    )
    try:
        yield pid, home
    finally:
        heavy_lane.reset_for_tests()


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


def _wait_until(predicate, timeout=6.0, interval=0.04):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        val = predicate()
        if val:
            return val
        time.sleep(interval)
    return None


def test_p5h1_simultaneous_admission_storm_has_single_winner(env_store, monkeypatch):
    """Fire ML training, Autonomy, and Local AI simultaneously via Barrier(3)."""
    pid, _ = env_store
    inv = investigations.create(pid, "Summarize dataset shape safely")

    barrier = threading.Barrier(3)
    release_winner = threading.Event()
    active_lock = threading.Lock()
    concurrent = {"now": 0, "max": 0}
    entered = threading.Event()
    outcomes: dict[str, object] = {}

    def enter(name: str):
        with active_lock:
            concurrent["now"] += 1
            concurrent["max"] = max(concurrent["max"], concurrent["now"])
            entered.set()

    def leave():
        with active_lock:
            concurrent["now"] -= 1

    real_run_training = engine.run_training

    def gated_training(*args, **kwargs):
        enter("ml")
        try:
            release_winner.wait(timeout=5.0)
            return real_run_training(*args, **kwargs)
        finally:
            leave()

    def gated_planner(context):
        enter("autonomy")
        try:
            release_winner.wait(timeout=5.0)
            return {"intent": "run_tool", "tool": "overview", "columns": [], "reason": "Overview"}
        finally:
            leave()

    def gated_ollama(*args, **kwargs):
        enter("ai")
        try:
            release_winner.wait(timeout=5.0)
            return ai_provider.ProviderText("Deterministic summary", "stop", False)
        finally:
            leave()

    monkeypatch.setattr(engine, "run_training", gated_training)
    monkeypatch.setattr(ai_provider, "_call_ollama", gated_ollama)

    def run_ml():
        barrier.wait(timeout=5.0)
        with closing(fixture_client(main.app)) as client:
            r = client.post(f"/api/projects/{pid}/experiments", json=_exp_body())
            outcomes["ml"] = (r.status_code, r.json())

    def run_auto():
        barrier.wait(timeout=5.0)
        try:
            res = autonomy.start(inv["id"], max_steps=1, planner=gated_planner)
            outcomes["auto"] = res["status"]
        except Exception as exc:
            outcomes["auto"] = f"error:{type(exc).__name__}"

    def run_ai():
        barrier.wait(timeout=5.0)
        res = ai_provider.respond(
            {"columns": ["Region", "Score"]},
            "explore",
            "Summarize patterns",
            "Deterministic fallback.",
            selected_provider="ollama",
        )
        outcomes["ai"] = res["local_status"]

    threads = [
        threading.Thread(target=run_ml),
        threading.Thread(target=run_auto),
        threading.Thread(target=run_ai),
    ]
    for t in threads:
        t.start()

    try:
        assert entered.wait(timeout=5.0), "No contender entered the heavy lane"
        time.sleep(0.25)
        assert concurrent["max"] == 1, f"Multiple heavy workloads ran concurrently: {concurrent}"
    finally:
        release_winner.set()
        for t in threads:
            t.join(timeout=8.0)

    # Cancel autonomy if it was waiting/running so teardown settles cleanly.
    autonomy.cancel(inv["id"])
    assert _wait_until(lambda: not autonomy.is_worker_alive(autonomy.for_investigation(inv["id"])["id"]), timeout=5.0)
    assert concurrent["max"] == 1
    assert heavy_lane.status()["busy"] is False


def test_p5h1_local_ai_holds_heavy_lane_against_ml_and_ai(env_store, monkeypatch):
    pid, _ = env_store
    in_ai = threading.Event()
    release_ai = threading.Event()
    ai_result: dict[str, object] = {}

    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)
    monkeypatch.setattr(bundled_inference, "status", lambda: {"status": "ready"})

    def gated_generate(*args, **kwargs):
        in_ai.set()
        release_ai.wait(timeout=5.0)
        return "Local insight text", False, "stop"

    monkeypatch.setattr(bundled_inference, "generate", gated_generate)

    def run_first_ai():
        ai_result["first"] = ai_provider.respond(
            {"columns": ["Region", "Score"]},
            "explore",
            "Summarize patterns",
            "Fallback summary.",
            selected_provider="ollama",
        )

    t = threading.Thread(target=run_first_ai)
    t.start()
    try:
        assert in_ai.wait(timeout=4.0)
        lane = operations.heavy_lane_status()
        assert lane["busy"] is True
        assert lane["local_inference_active"] is True

        # Second local AI call defers immediately without touching bundled_inference
        second = ai_provider.respond(
            {"columns": ["Region"]},
            "explore",
            "Another question",
            "Second fallback.",
            selected_provider="ollama",
        )
        assert second["fallback"] is True
        assert second["local_status"] == "heavy_lane_busy"

        # Simultaneous ML training is refused with 503 heavy_lane_busy
        with closing(fixture_client(main.app)) as client:
            r = client.post(f"/api/projects/{pid}/experiments", json=_exp_body())
            assert r.status_code == 503
            assert r.json()["detail"]["code"] == "heavy_lane_busy"
            assert r.json()["detail"]["active_operation"]["kind"] == "local_inference"
    finally:
        release_ai.set()
        t.join(timeout=5.0)

    assert ai_result["first"]["local_status"] == "ready"
    assert heavy_lane.status()["busy"] is False


def test_p5h2_autonomy_cancel_retains_lane_until_delayed_worker_settles(env_store, monkeypatch):
    pid, _ = env_store
    inv = investigations.create(pid, "Inspect score distribution")
    in_planner = threading.Event()
    release_planner = threading.Event()

    def slow_planner(context):
        in_planner.set()
        release_planner.wait(timeout=5.0)
        return {"intent": "suggest_finish", "tool": "none", "columns": [], "reason": "Late reply"}

    monkeypatch.setattr(ai_provider, "_call_ollama", lambda *a, **k: pytest.fail("AI must not run while draining"))

    autonomy.start(inv["id"], max_steps=2, planner=slow_planner)
    try:
        assert in_planner.wait(timeout=4.0)
        with closing(fixture_client(main.app)) as client:
            t0 = time.monotonic()
            resp = client.post(f"/api/operations/autonomy_run/{inv['id']}/cancel")
            assert time.monotonic() - t0 <= 1.0
            assert resp.status_code == 200, resp.text
            body = resp.json()
            assert body["status"] == "cancellation_requested"
            assert body["settled"] is False

            op = client.get(f"/api/operations/autonomy_run/{inv['id']}").json()
            assert op["status"] == "cancel_requested"
            assert op["is_terminal"] is False
            assert op["control"]["settled"] is False

            lane = client.get("/api/resource/status").json()["heavy_lane"]
            assert lane["busy"] is True
            assert lane["draining"] is True
            assert lane["phase"] == "draining"

            # ML and Local AI are BOTH blocked until the cancelled worker exits!
            ml_resp = client.post(f"/api/projects/{pid}/experiments", json=_exp_body())
            assert ml_resp.status_code == 503
            assert ml_resp.json()["detail"]["code"] == "heavy_lane_busy"
            assert ml_resp.json()["detail"]["draining"] is True

            ai_resp = ai_provider.respond(
                {"columns": ["Region"]}, "explore", "Wait check", "Fallback.", selected_provider="ollama"
            )
            assert ai_resp["local_status"] == "heavy_lane_busy"
    finally:
        release_planner.set()

    # Wait for genuine settlement.
    assert _wait_until(lambda: not heavy_lane.status()["busy"], timeout=5.0)
    with closing(fixture_client(main.app)) as client:
        settled = client.get(f"/api/operations/autonomy_run/{inv['id']}").json()
        assert settled["status"] == "cancelled"
        assert settled["is_terminal"] is True
        assert settled["control"]["settled"] is True
        lane_after = client.get("/api/resource/status").json()["heavy_lane"]
        assert lane_after["busy"] is False
        assert lane_after["draining"] is False


def test_p5h2_ml_cancel_retains_draining_lease_until_worker_exits(env_store, monkeypatch):
    pid, _ = env_store
    in_fit = threading.Event()
    release_fit = threading.Event()
    real_run_training = engine.run_training

    def gated_training(*args, **kwargs):
        in_fit.set()
        release_fit.wait(timeout=5.0)
        kwargs["stop_check"]()
        return real_run_training(*args, **kwargs)

    monkeypatch.setattr(engine, "run_training", gated_training)

    lease, holder = heavy_lane.try_acquire("ml_training", resource_id="pending", project_id=pid)
    assert lease is not None and holder is None
    config = {
        "target": "Outcome",
        "excluded": [],
        "models": ["logistic_regression"],
        "task": "classification",
        "quality_version": 0,
        "split_strategy": "random",
        "split_column": None,
    }
    eid = storage.new_experiment_with_capacity(pid, config, expected_quality_version=0)
    heavy_lane.bind_resource_id(lease, eid)

    worker = threading.Thread(target=main.train_background, args=(eid, pid, config), kwargs={"lane_lease": lease})
    worker.start()
    try:
        assert in_fit.wait(timeout=5.0)
        with closing(fixture_client(main.app)) as client:
            t0 = time.monotonic()
            resp = client.post(f"/api/operations/ml_training/{eid}/cancel")
            assert time.monotonic() - t0 <= 1.0
            assert resp.status_code == 200
            assert resp.json()["status"] == "cancellation_requested"
            assert resp.json()["settled"] is False

            lane = client.get("/api/resource/status").json()["heavy_lane"]
            assert lane["busy"] is True
            assert lane["draining"] is True
            assert lane["phase"] == "draining"

            # Local AI is blocked while ML fit is draining.
            ai_resp = ai_provider.respond(
                {"columns": ["Region"]}, "explore", "Check", "Fallback.", selected_provider="ollama"
            )
            assert ai_resp["local_status"] == "heavy_lane_busy"
    finally:
        release_fit.set()
        worker.join(timeout=6.0)

    assert not heavy_lane.status()["busy"]
    exp = storage.get_experiment(eid)
    assert exp["status"] == "cancelled"
    assert exp["results"] is None
    with closing(fixture_client(main.app)) as client:
        op = client.get(f"/api/operations/ml_training/{eid}").json()
        assert op["status"] == "cancelled"
        assert op["is_terminal"] is True
        assert op["control"]["settled"] is True


def test_p5h3_exhaustive_status_and_action_parity(env_store):
    pid, _ = env_store
    matrix = [
        # (raw_status, expected_status, expected_terminal, expected_cancel, expected_resume)
        ("queued", "queued", False, True, False),
        ("waiting_for_resources", "waiting_for_resources", False, True, False),
        ("running", "running", False, True, False),
        ("ready_for_review", "waiting_for_approval", False, False, False),
        ("needs_review", "waiting_for_approval", False, False, True),
        ("needs_approval", "waiting_for_approval", False, False, False),
        ("needs_clarification", "waiting_for_approval", False, False, False),
        ("unsupported", "unsupported", True, False, False),
        ("stale", "stale", True, False, False),
        ("completed", "completed", True, False, False),
        ("failed", "failed", True, False, True),
        ("cancelled", "cancelled", True, False, False),
        ("interrupted", "interrupted", True, False, True),
    ]
    created: dict[str, str] = {}
    for raw_status, *_ in matrix:
        inv = investigations.create(pid, f"Parity check for status {raw_status}")
        run_id = storage.uid()
        ts = storage.now()
        with storage.connect() as con:
            con.execute(
                "INSERT INTO odin_runs (id,investigation_id,project_id,dataset_version,status,max_steps,last_error,stop_reason,created_at,updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (run_id, inv["id"], pid, 0, raw_status, 3, None, None, ts, ts),
            )
        created[raw_status] = inv["id"]

    with closing(fixture_client(main.app)) as client:
        for raw_status, exp_status, exp_term, exp_cancel, exp_resume in matrix:
            inv_id = created[raw_status]
            op = client.get(f"/api/operations/autonomy_run/{inv_id}").json()
            # Note: live autonomy._row reconciles dead 'running'/'waiting_for_resources' rows to 'interrupted'.
            if raw_status in ("running", "waiting_for_resources"):
                assert op["status"] == "interrupted"
                assert op["can_resume"] is True
                continue
            assert op["status"] == exp_status, (raw_status, op)
            assert op["is_terminal"] is exp_term, (raw_status, op)
            assert op["can_cancel"] is exp_cancel, (raw_status, op)
            assert op["can_resume"] is exp_resume, (raw_status, op)

        # Verify waiting_for_approval (needs_review/ready_for_review/etc.) counts as active_count
        # while NOT inflating running_count (which tracks in-flight workers only).
        listed = client.get("/api/operations").json()
        assert listed["active_count"] > listed["running_count"]
        assert listed["running_count"] == 1  # only 'queued' is in-flight here

        # Verify live waiting_for_resources reports can_resume=False explicitly.
        live_wait_inv = investigations.create(pid, "Live waiting check")
        live_wait_run = storage.uid()
        ts = storage.now()
        with storage.connect() as con:
            con.execute(
                "INSERT INTO odin_runs (id,investigation_id,project_id,dataset_version,status,max_steps,last_error,stop_reason,created_at,updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (live_wait_run, live_wait_inv["id"], pid, 0, "waiting_for_resources", 3, None, None, ts, ts),
            )
        fake_thread = threading.Thread(target=lambda: time.sleep(1.5), daemon=True)
        fake_thread.start()
        with autonomy._LOCK:
            autonomy._ACTIVE[live_wait_run] = fake_thread
        try:
            wait_op = client.get(f"/api/operations/autonomy_run/{live_wait_inv['id']}").json()
            assert wait_op["status"] == "waiting_for_resources"
            assert wait_op["can_cancel"] is True
            assert wait_op["can_resume"] is False
            with pytest.raises(RuntimeError):
                autonomy.resume(live_wait_inv["id"], planner=lambda _: {"intent": "suggest_finish", "tool": "none", "columns": [], "reason": "x"})
        finally:
            with autonomy._LOCK:
                autonomy._ACTIVE.pop(live_wait_run, None)
