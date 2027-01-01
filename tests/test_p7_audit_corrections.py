"""Final Independent P7 Audit Corrections — Adversarial & Heavy-Lane Regression Tests.

Covers both audit findings verbatim:
1. Strict evidence-bound factual verification (ai_verifier.VERIFIER_VERSION == 'v3-strict-bindings'):
   - Unsupported metrics (e.g. accuracy when absent from evidence)
   - Swapped column means within the SAME sentence
   - Fabricated currency units ($, R, EUR, USD, dollars, etc.)
   - Unknown unquoted columns (e.g. Profit, Discount, Margin)
   - Unsupported total/sum aggregates (e.g. Total Revenue without explicit sum in evidence)
   - Verifier-versioned cache invalidation (stale v1/v2 entries never served)
2. Shared heavy_lane arbitration for contextual gate explanations (and direct report narration):
   - Simultaneous gate explanations enforce mutual exclusion (max_concurrent_llm == 1)
   - Contending gate explanations fall back deterministically without caching heavy_lane_busy
   - Gate explanation during active ML training or active Master workflow does not bypass heavy_lane
   - Cancellation during gate explanation discards LLM text, avoids caching, and releases lease
   - Master workflows calling narrate_master_report(..., owns_heavy_lane=True) never deadlock
"""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import pytest

from backend import (
    ai_cache,
    ai_memory,
    ai_orchestrator,
    ai_provider,
    ai_verifier,
    heavy_lane,
    investigations,
    main,
    master_workflows,
    quality,
    resource_policy,
    storage,
)
from tests.fixture_http import fixture_client
from tests.settings_fixture import isolate_ai_store


SAMPLE_CSV = (
    "Region,Revenue,Price,Score\n"
    "North,200,10,80\n"
    "South,200,10,90\n"
    "East,200,10,\n"
    "West,200,10,70\n"
    "North,200,10,85\n"
    "South,200,10,75\n"
    "East,200,10,95\n"
    "West,200,10,65\n"
    "North,200,10,80\n"
    "South,200,10,90\n"
    "East,200,10,70\n"
    "West,200,10,80\n"
    "North,200,10,85\n"
    "South,200,10,75\n"
    "East,200,10,95\n"
    "West,200,10,65\n"
)


def _base_evidence() -> dict[str, Any]:
    return {
        "dataset_version": 0,
        "row_count": 16,
        "column_count": 4,
        "missing_cells": 1,
        "duplicate_rows": 0,
        "columns": [
            {"name": "Region", "kind": "categorical", "missing_count": 0, "unique_count": 4},
            {
                "name": "Revenue",
                "kind": "numeric",
                "missing_count": 0,
                "unique_count": 1,
                "mean": 200.0,
                "median": 200.0,
            },
            {
                "name": "Price",
                "kind": "numeric",
                "missing_count": 0,
                "unique_count": 1,
                "mean": 10.0,
                "median": 10.0,
            },
            {
                "name": "Score",
                "kind": "numeric",
                "missing_count": 1,
                "missing_pct": 6.25,
                "unique_count": 7,
                "mean": 80.0,
                "median": 80.0,
            },
        ],
    }


def _model_evidence_f1_only() -> dict[str, Any]:
    return {
        "dataset_version": 0,
        "row_count": 85,
        "column_count": 4,
        "missing_cells": 0,
        "duplicate_rows": 0,
        "experiment": {
            "task": "classification",
            "selected_model": "logistic_regression",
            "metrics": {
                "f1_macro": 0.842,
                "beats_heldout_baseline": True,
            },
        },
        "columns": [
            {"name": "Revenue", "kind": "numeric", "missing_count": 0, "mean": 200.0, "median": 200.0},
        ],
    }


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    home = tmp_path / "audit-home"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    isolate_ai_store(monkeypatch, ai_provider, tmp_path)
    storage.init()
    quality._init_tables()
    investigations.init()
    master_workflows.init()
    ai_orchestrator.init()
    heavy_lane.reset_for_tests()
    ai_orchestrator.reset_for_tests()
    monkeypatch.setattr(
        resource_policy,
        "admit_new_work",
        lambda *_a, **_k: {"decision": "allow", "mode": "adaptive"},
    )
    monkeypatch.setattr(
        resource_policy,
        "admit_loaded_inference_with_settle",
        lambda *_a, **_k: {"decision": "allow", "mode": "adaptive"},
    )
    monkeypatch.setattr(ai_provider, "offline_inference_enabled", lambda: True)
    yield home
    ai_orchestrator.reset_for_tests()
    heavy_lane.reset_for_tests()


def _create_paused_analyst_run(client) -> tuple[str, str]:
    r = client.post(
        "/api/projects",
        files={"file": ("audit.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    start = client.post(
        f"/api/projects/{pid}/master/start",
        json={"mode": "master_analyst", "objective": "Audit gate arbitration", "policy": {"cleaning": "ask"}},
    )
    assert start.status_code == 202, start.text
    run_id = start.json()["id"]
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        cur = master_workflows.get_run(run_id)
        if cur and cur["status"] in ("waiting_for_approval", "completed", "failed"):
            break
        time.sleep(0.05)
    cur = master_workflows.get_run(run_id)
    assert cur is not None and cur["status"] == "waiting_for_approval", cur
    return pid, run_id


# ---------------------------------------------------------------------------
# Finding 1 — Strict Evidence-Bound Factual Verification (v3-strict-bindings)
# ---------------------------------------------------------------------------

def test_verifier_rejects_unsupported_accuracy_metric():
    ev = _model_evidence_f1_only()
    for bad in (
        "Model accuracy is 0.842.",
        "Accuracy reached 84.2%.",
        "85% accuracy was achieved on the dataset.",
        "Model accuracy is 85.",
    ):
        res = ai_verifier.verify_response(bad, ev)
        assert not res.verified, f"Should reject unsupported accuracy claim: {bad!r} -> {res}"
        assert any("accuracy" in b for b in res.mismatched_bindings) or res.unsupported_numbers

    # Valid supported metric must still pass.
    assert ai_verifier.verify_response("Macro F1 reached 84.2% (0.842).", ev).verified


def test_verifier_rejects_swapped_column_means_in_same_sentence():
    ev = _base_evidence()
    for bad in (
        "Revenue mean is 10 and Price mean is 200.",
        "The mean of Revenue is 10, while Price has a mean of 200.",
        "Revenue (mean 10) vs Price (mean 200).",
        "Price mean is 200 and Revenue mean is 10.",
    ):
        res = ai_verifier.verify_response(bad, ev)
        assert not res.verified, f"Should reject swapped means in same sentence: {bad!r} -> {res}"
        assert res.mismatched_bindings, f"Expected binding mismatch for {bad!r}: {res}"

    # Correctly bound same-sentence claims must pass.
    good = "Revenue mean is 200 and Price mean is 10."
    res_good = ai_verifier.verify_response(good, ev)
    assert res_good.verified, f"Valid same-sentence means rejected: {res_good}"
    good2 = "The mean of Revenue is 200, while Price has a mean of 10."
    res_good2 = ai_verifier.verify_response(good2, ev)
    assert res_good2.verified, f"Valid same-sentence means rejected: {res_good2}"


def test_verifier_rejects_fabricated_currency_units():
    ev = _base_evidence()
    for bad in (
        "Mean Revenue is $200.",
        "Mean Revenue is R200.",
        "Mean Revenue is R 200.",
        "Revenue mean is 200 USD.",
        "Revenue average is 200 dollars.",
        "Mean Price is €10.",
        "Mean Price is £10.",
        "Price mean is 10 ZAR.",
    ):
        res = ai_verifier.verify_response(bad, ev)
        assert not res.verified, f"Should reject fabricated currency unit: {bad!r} -> {res}"
        assert any("fabricated_currency_unit" in c for c in res.contradictions), res

    # Unit-free valid statement passes.
    assert ai_verifier.verify_response("Mean Revenue is 200.", ev).verified
    # R2 metric notation when R2 is evidenced must NOT be flagged as Rand currency.
    ev_r2 = {
        **_base_evidence(),
        "experiment": {"task": "regression", "metrics": {"r2": 0.85}},
    }
    res_r2 = ai_verifier.verify_response("Model R2 is 0.85.", ev_r2)
    assert res_r2.verified, f"Evidenced R2 metric falsely flagged: {res_r2}"


def test_verifier_rejects_unknown_unquoted_column():
    ev = _base_evidence()
    for bad in (
        "The Profit column has a mean of 200.",
        "column Discount has 1 missing value.",
        "Profit mean is 200.",
        "Missing values in Margin equal 1.",
        "Feature Loyalty shows 1 missing cell.",
    ):
        res = ai_verifier.verify_response(bad, ev)
        assert not res.verified, f"Should reject unknown unquoted column: {bad!r} -> {res}"
        assert res.unsupported_entities or res.mismatched_bindings, res

    # Real Qwen3-style phrasing with valid columns and derived % must pass.
    valid_qwen = (
        "The dataset contains 16 rows and 4 columns. "
        "There is 1 missing cell in the Score column, which accounts for 6.25% of the rows."
    )
    res_q = ai_verifier.verify_response(valid_qwen, ev)
    assert res_q.verified, f"Valid unquoted known column rejected: {res_q}"


def test_verifier_rejects_unsupported_total_revenue():
    ev = _base_evidence()
    for bad in (
        "Total Revenue is 200.",
        "Total revenue is 1200.",
        "The sum of Revenue is 200.",
        "Revenue total is 200.",
        "Total Revenue is $200.",
    ):
        res = ai_verifier.verify_response(bad, ev)
        assert not res.verified, f"Should reject unsupported total/sum: {bad!r} -> {res}"
        assert any("sum" in b for b in res.mismatched_bindings) or res.unsupported_numbers, res

    # When sum IS explicitly computed in evidence, matching statement passes; mismatched fails.
    ev_with_sum = _base_evidence()
    ev_with_sum["columns"][1]["sum"] = 3200.0
    assert ai_verifier.verify_response("Total Revenue is 3200.", ev_with_sum).verified
    assert not ai_verifier.verify_response("Total Revenue is 200.", ev_with_sum).verified


def test_cache_invalidates_previous_verifier_versions(isolated_env):
    with fixture_client(main.app) as client:
        r = client.post(
            "/api/projects",
            files={"file": ("cache.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
        )
        assert r.status_code == 201
        pid = r.json()["id"]

    # Seed cache under legacy prompt_version="p7.1-v1", prior v2, and prior v3.
    ai_cache.put(
        project_id=pid,
        dataset_version=0,
        context_sha256="abc123",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
        payload={"answer": "Legacy v1 cached text", "source": "local_llm"},
        source="local_llm",
        verified=True,
        prompt_version="p7.1-v1",
        verifier_version="v1",
    )
    ai_cache.put(
        project_id=pid,
        dataset_version=0,
        context_sha256="abc123",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
        payload={"answer": "Prior v2 cached text", "source": "local_llm"},
        source="local_llm",
        verified=True,
        prompt_version="p7.5-v3",
        verifier_version="v2-claim-bindings",
    )
    ai_cache.put(
        project_id=pid,
        dataset_version=0,
        context_sha256="abc123",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
        payload={"answer": "Prior v3 cached text", "source": "local_llm"},
        source="local_llm",
        verified=True,
        prompt_version="p7.5-v3",
        verifier_version="v3-strict-bindings",
    )
    ai_cache.put(
        project_id=pid,
        dataset_version=0,
        context_sha256="abc123",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
        payload={"answer": "Prior v4 cached text", "source": "local_llm"},
        source="local_llm",
        verified=True,
        prompt_version="p7.5-v4",
        verifier_version="v4-strict-qualitative",
    )
    ai_cache.put(
        project_id=pid,
        dataset_version=0,
        context_sha256="abc123",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
        payload={"answer": "Prior v5 cached text", "source": "local_llm"},
        source="local_llm",
        verified=True,
        prompt_version="p7.5-v5",
        verifier_version="v5-typed-facts-fail-closed",
    )

    assert ai_cache.VERIFIER_VERSION == "v5.1-typed-facts-fail-closed"
    assert ai_cache.PROMPT_VERSION == "p7.5-v5.1"
    # Current verifier version MUST miss all stale entries.
    assert (
        ai_cache.get(
            project_id=pid,
            dataset_version=0,
            context_sha256="abc123",
            task="overview",
            model_id="local:ollama:qwen3:1.7b",
        )
        is None
    )
    # Write under current version -> hits cleanly.
    ai_cache.put(
        project_id=pid,
        dataset_version=0,
        context_sha256="abc123",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
        payload={"answer": "Fresh v5 verified text", "source": "local_llm"},
        source="local_llm",
        verified=True,
    )
    hit = ai_cache.get(
        project_id=pid,
        dataset_version=0,
        context_sha256="abc123",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
    )
    assert hit is not None and hit["answer"] == "Fresh v5 verified text"


# ---------------------------------------------------------------------------
# Finding 2 — Shared heavy_lane Arbitration for Gate Explanations & Narration
# ---------------------------------------------------------------------------

def test_simultaneous_gate_explanations_serialize_without_deadlock_or_cache_poisoning(isolated_env, monkeypatch):
    with fixture_client(main.app) as client:
        _pid, run_id = _create_paused_analyst_run(client)

    entered = threading.Event()
    release = threading.Event()
    concurrency = {"active": 0, "max": 0, "calls": 0}
    lock = threading.Lock()

    def slow_narrator(_sys: str, _user: str, _cfg: dict[str, Any]) -> str:
        with lock:
            concurrency["active"] += 1
            concurrency["calls"] += 1
            concurrency["max"] = max(concurrency["max"], concurrency["active"])
        entered.set()
        release.wait(timeout=5.0)
        with lock:
            concurrency["active"] -= 1
        return "Policy A1 paused at dataset v0 awaiting review before changing any rows."

    monkeypatch.setattr(ai_orchestrator, "_generate_local_narration", slow_narrator)
    results: list[dict[str, Any]] = []
    errors: list[Exception] = []

    def worker() -> None:
        try:
            results.append(ai_orchestrator.explain_master_gate(run_id))
        except Exception as exc:
            errors.append(exc)

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    assert entered.wait(timeout=5.0), "First gate explanation never entered narrator"
    t2.start()
    t2.join(timeout=5.0)
    assert not t2.is_alive(), "Contending gate explanation must return fallback immediately without blocking"
    release.set()
    t1.join(timeout=5.0)

    assert not errors
    assert len(results) == 2
    assert concurrency["max"] == 1
    assert concurrency["calls"] == 1
    sources = sorted(r["source"] for r in results)
    assert sources == ["local_computed_rules", "local_llm"]
    contender = next(r for r in results if r["source"] == "local_computed_rules")
    assert contender["fallback_reason"] == "heavy_lane_busy"
    assert heavy_lane.status()["busy"] is False

    # Winner was verified & cached -> next call hits cache with 0 extra LLM calls.
    cached = ai_orchestrator.explain_master_gate(run_id)
    assert cached["cache_hit"] is True and cached["source"] == "local_llm"
    assert concurrency["calls"] == 1


def test_gate_explanation_respects_active_training_and_master_leases(isolated_env, monkeypatch):
    with fixture_client(main.app) as client:
        pid, run_id = _create_paused_analyst_run(client)

    calls = {"n": 0}

    def narrator(_sys: str, _user: str, _cfg: dict[str, Any]) -> str:
        calls["n"] += 1
        return "Policy A1 paused at dataset v0 awaiting review before changing any rows."

    monkeypatch.setattr(ai_orchestrator, "_generate_local_narration", narrator)

    # 1. Active ML training holds heavy_lane -> gate explain falls back without LLM & does NOT cache.
    train_lease, _ = heavy_lane.try_acquire("ml_training", resource_id="exp-busy", project_id=pid)
    assert train_lease is not None
    try:
        r_train = ai_orchestrator.explain_master_gate(run_id)
        assert r_train["source"] == "local_computed_rules"
        assert r_train["fallback_reason"] == "heavy_lane_busy"
        assert calls["n"] == 0
    finally:
        heavy_lane.release(train_lease)

    # 2. Active Master workflow holds heavy_lane -> gate explain falls back without LLM & does NOT cache.
    master_lease, _ = heavy_lane.try_acquire("master_scientist", resource_id="ms-busy", project_id=pid)
    assert master_lease is not None
    try:
        r_master = ai_orchestrator.explain_master_gate(run_id)
        assert r_master["source"] == "local_computed_rules"
        assert r_master["fallback_reason"] == "heavy_lane_busy"
        assert calls["n"] == 0
    finally:
        heavy_lane.release(master_lease)

    # 3. Direct narrate_master_report with owns_heavy_lane=False also respects heavy_lane.
    busy_lease, _ = heavy_lane.try_acquire("ml_training", resource_id="exp-narr", project_id=pid)
    assert busy_lease is not None
    try:
        nr = ai_orchestrator.narrate_master_report(
            project_id=pid,
            mode="master_analyst",
            dataset_version=0,
            evidence_bundle={"row_count": 16, "column_count": 4, "missing_cells": 1},
            deterministic_narrative="Deterministic report narrative with 16 rows.",
            owns_heavy_lane=False,
        )
        assert nr["source"] == "local_computed_rules"
        assert nr["fallback_reason"] == "heavy_lane_busy"
        assert calls["n"] == 0
    finally:
        heavy_lane.release(busy_lease)

    # 4. Once lane is free, gate explanation acquires lane, runs LLM, caches, and releases cleanly.
    r_ok = ai_orchestrator.explain_master_gate(run_id)
    assert r_ok["source"] == "local_llm"
    assert calls["n"] == 1
    assert heavy_lane.status()["busy"] is False


def test_gate_explanation_cancellation_and_exception_always_release_heavy_lane(isolated_env, monkeypatch):
    with fixture_client(main.app) as client:
        _pid, run_id = _create_paused_analyst_run(client)

    # 1. Narrator raises -> deterministic fallback, NOT cached, heavy_lane released.
    def boom(_sys: str, _user: str, _cfg: dict[str, Any]) -> str:
        raise RuntimeError("simulated worker failure")

    monkeypatch.setattr(ai_orchestrator, "_generate_local_narration", boom)
    res_err = ai_orchestrator.explain_master_gate(run_id)
    assert res_err["source"] == "local_computed_rules"
    assert res_err["fallback_reason"] == "generation_failed"
    assert heavy_lane.status()["busy"] is False

    # 2. Draining / cancellation mid-generation discards LLM text, avoids caching, releases lane.
    entered = threading.Event()
    proceed = threading.Event()

    def cancelling_narrator(_sys: str, _user: str, _cfg: dict[str, Any]) -> str:
        entered.set()
        proceed.wait(timeout=5.0)
        return "Policy A1 paused at dataset v0 awaiting review before changing any rows."

    monkeypatch.setattr(ai_orchestrator, "_generate_local_narration", cancelling_narrator)
    out: list[dict[str, Any]] = []
    t = threading.Thread(target=lambda: out.append(ai_orchestrator.explain_master_gate(run_id)))
    t.start()
    assert entered.wait(timeout=5.0)
    assert heavy_lane.mark_draining("local_inference", f"gate_explain:{run_id}")
    proceed.set()
    t.join(timeout=5.0)

    assert len(out) == 1
    assert out[0]["source"] == "local_computed_rules"
    assert out[0]["fallback_reason"] == "cancelled"
    assert heavy_lane.status()["busy"] is False

    # Verify cancelled response was NOT cached.
    monkeypatch.setattr(
        ai_orchestrator,
        "_generate_local_narration",
        lambda *_: "Policy A1 paused at dataset v0 awaiting review before changing any rows.",
    )
    res_after = ai_orchestrator.explain_master_gate(run_id)
    assert res_after["source"] == "local_llm"
    assert res_after["cache_hit"] is False
    assert heavy_lane.status()["busy"] is False
