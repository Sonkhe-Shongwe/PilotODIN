"""P7.1 verification: intelligence orchestrator, evidence-keyed SQLite cache & token-aware context manager."""
from __future__ import annotations

import json
import time

import pytest

from backend import (
    ai_cache,
    ai_context_manager,
    ai_orchestrator,
    ai_provider,
    autonomy,
    heavy_lane,
    investigations,
    main,
    master_workflows,
    network_policy,
    quality,
    reports,
    storage,
)
from tests.fixture_http import fixture_client


@pytest.fixture
def env_setup(monkeypatch, tmp_path):
    home = tmp_path / "p7_1"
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
    ai_orchestrator.init()
    heavy_lane.reset_for_tests()
    master_workflows.reset_for_tests()
    yield home
    heavy_lane.reset_for_tests()
    master_workflows.reset_for_tests()


def _upload(client, name: str, data: bytes) -> str:
    resp = client.post("/api/projects", files={"file": (name, data, "text/csv")})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


CLEAN_CSV = (
    b"Region,Category,Revenue,Units\n"
    b"North,SECRET_ROW_ALPHA,120,3\n"
    b"South,SECRET_ROW_BETA,180,4\n"
    b"East,SECRET_ROW_GAMMA,250,5\n"
    b"West,SECRET_ROW_DELTA,190,4\n"
)


def _wide_csv(num_cols: int = 60, rows: int = 12) -> bytes:
    headers = [f"col_{i:02d}" for i in range(num_cols)]
    lines = [",".join(headers)]
    for r in range(rows):
        vals = [str(round((r * 1.5) + i * 0.7, 2)) for i in range(num_cols)]
        lines.append(",".join(vals))
    return ("\n".join(lines) + "\n").encode("utf-8")


def test_p7_1_cache_hit_under_15ms_and_zero_repeat_inference(env_setup, monkeypatch):
    calls = {"n": 0}

    def fake_respond(context, task, question, local, *args, **kwargs):
        calls["n"] += 1
        return {
            "answer": "Verified revenue summary across 4 regions.",
            "source": "local_llm",
            "provider": "ollama",
            "model": "qwen3:1.7b",
            "fallback": False,
            "reason": None,
            "attempts": [],
            "intelligence_mode": "hybrid",
            "local_status": "ready",
            "incomplete": False,
            "finish_reason": "stop",
        }

    monkeypatch.setattr(ai_provider, "respond", fake_respond)

    with fixture_client(main.app) as client:
        pid = _upload(client, "cache_speed.csv", CLEAN_CSV)
        working = quality.current_data_with_findings(pid)

        first = ai_orchestrator.run_insight(
            project_id=pid,
            task="overview",
            question="Summarize revenue",
            working_data=working,
            selected_provider="ollama",
        )
        assert first["cache_hit"] is False
        assert calls["n"] == 1

        # Warm lookup hit
        second = ai_orchestrator.run_insight(
            project_id=pid,
            task="overview",
            question="Summarize revenue",
            working_data=working,
            selected_provider="ollama",
        )
        assert second["cache_hit"] is True
        assert calls["n"] == 1
        assert second["answer"] == first["answer"]

        # Steady-state cache lookup latency check (< 15 ms).
        t0 = time.perf_counter()
        hit = ai_cache.get(
            project_id=pid,
            dataset_version=working[1],
            context_sha256=ai_cache.canonical_sha256({"x": 1}),
            task="overview",
            model_id="local:ollama:qwen3:1.7b",
        )
        # Store one tiny direct entry and measure pure SQLite cache hit latency.
        ai_cache.put(
            project_id=pid,
            dataset_version=working[1],
            context_sha256=ai_cache.canonical_sha256({"x": 1}),
            task="overview",
            model_id="local:ollama:qwen3:1.7b",
            payload={"answer": "cached", "source": "local_llm", "fallback": False},
            source="local_llm",
        )
        assert hit is None
        t_start = time.perf_counter()
        direct = ai_cache.get(
            project_id=pid,
            dataset_version=working[1],
            context_sha256=ai_cache.canonical_sha256({"x": 1}),
            task="overview",
            model_id="local:ollama:qwen3:1.7b",
        )
        elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        assert direct is not None and direct["cache_hit"] is True
        assert elapsed_ms < 15.0, f"Cache hit took {elapsed_ms:.2f} ms (limit 15 ms)"


def test_p7_1_cache_invalidation_on_version_prompt_consent_and_project_isolation(env_setup, monkeypatch):
    calls = {"n": 0}

    def fake_respond(context, task, question, local, *args, **kwargs):
        calls["n"] += 1
        return {
            "answer": f"Answer #{calls['n']}",
            "source": "local_llm",
            "provider": "ollama",
            "model": "qwen3:1.7b",
            "fallback": False,
            "reason": None,
            "attempts": [],
            "intelligence_mode": "hybrid",
            "local_status": "ready",
            "incomplete": False,
            "finish_reason": "stop",
        }

    monkeypatch.setattr(ai_provider, "respond", fake_respond)

    with fixture_client(main.app) as client:
        pid1 = _upload(client, "p1.csv", CLEAN_CSV)
        pid2 = _upload(client, "p2.csv", CLEAN_CSV)
        w1 = quality.current_data_with_findings(pid1)
        w2 = quality.current_data_with_findings(pid2)

        r1 = ai_orchestrator.run_insight(
            project_id=pid1, task="overview", question="Check data", working_data=w1, selected_provider="ollama"
        )
        assert r1["cache_hit"] is False and calls["n"] == 1

        # Different project with identical CSV MUST miss cache.
        r2 = ai_orchestrator.run_insight(
            project_id=pid2, task="overview", question="Check data", working_data=w2, selected_provider="ollama"
        )
        assert r2["cache_hit"] is False and calls["n"] == 2

        # Different prompt_version MUST miss cache.
        r3 = ai_orchestrator.run_insight(
            project_id=pid1,
            task="overview",
            question="Check data",
            working_data=w1,
            selected_provider="ollama",
            prompt_version="p7.1-v2",
        )
        assert r3["cache_hit"] is False and calls["n"] == 3

        # Dataset version bump MUST miss cache.
        df, _, issues = w1
        r4 = ai_orchestrator.run_insight(
            project_id=pid1,
            task="overview",
            question="Check data",
            working_data=(df, 1, issues),
            selected_provider="ollama",
        )
        assert r4["cache_hit"] is False and calls["n"] == 4

        # Consent revision isolation on direct cache key.
        ai_cache.put(
            project_id=pid1,
            dataset_version=0,
            context_sha256="abc123",
            task="overview",
            model_id="cloud:gemini:routine",
            payload={"answer": "cloud ok", "source": "cloud_llm", "fallback": False},
            source="cloud_llm",
            consent_revision=1,
        )
        assert ai_cache.get(
            project_id=pid1,
            dataset_version=0,
            context_sha256="abc123",
            task="overview",
            model_id="cloud:gemini:routine",
            consent_revision=1,
        ) is not None
        assert ai_cache.get(
            project_id=pid1,
            dataset_version=0,
            context_sha256="abc123",
            task="overview",
            model_id="cloud:gemini:routine",
            consent_revision=2,
        ) is None

        # Transient failure fallbacks MUST NEVER be cached.
        for bad_status in ("timeout", "resource_limited", "heavy_lane_busy", "worker_not_reachable"):
            res = ai_cache.put(
                project_id=pid1,
                dataset_version=0,
                context_sha256=f"bad-{bad_status}",
                task="overview",
                model_id="local:ollama:qwen3:1.7b",
                payload={
                    "answer": "fallback",
                    "source": "local_computed_rules",
                    "fallback": True,
                    "local_status": bad_status,
                },
                source="local_computed_rules",
            )
            assert res is None

        # Incomplete generations MUST NEVER be cached.
        assert ai_cache.put(
            project_id=pid1,
            dataset_version=0,
            context_sha256="inc",
            task="overview",
            model_id="local:ollama:qwen3:1.7b",
            payload={"answer": "cut off", "source": "local_llm", "fallback": False, "incomplete": True},
            source="local_llm",
        ) is None


def test_p7_1_context_manager_ranking_compaction_budget_refusal_and_privacy(env_setup):
    # 1. Ranking & compaction preserve explicitly referenced col_55 and full question.
    ctx = {
        "dataset_version": 0,
        "row_count": 12,
        "column_count": 60,
        "missing_cells": 0,
        "duplicate_rows": 0,
        "columns": [
            {"name": f"col_{i:02d}", "kind": "numeric", "missing_count": 0, "missing_pct": 0.0, "unique_count": 12, "mean": float(i)}
            for i in range(60)
        ],
        "quality_findings": [],
        "computed_patterns": [],
    }
    question = "Explain the distribution and anomalies in col_55 specifically"
    managed = ai_context_manager.assemble(
        ctx,
        task="explore",
        question=question,
        target_profile="local_bundled",
        max_bytes_override=1200,
        max_tokens_override=400,
    )
    assert managed.compacted is True
    assert managed.omitted_items.get("columns", 0) > 0
    assert managed.ranked_columns[0] == "col_55"
    assert managed.context["columns"][0]["name"] == "col_55"
    decoded = json.loads(managed.prompt_json)
    assert decoded["question"] == question
    assert managed.byte_length <= 1200
    assert managed.estimated_tokens <= 400

    # 2. Oversized required envelope/question fails closed with zero silent truncation.
    with pytest.raises(ai_context_manager.ContextBudgetExceeded):
        ai_context_manager.assemble(
            ctx,
            task="explore",
            question="Q" * 1000,
            target_profile="local_bundled",
            max_bytes_override=400,
            max_tokens_override=120,
        )

    # 3. Forbidden raw-row or file-path keys raise RawRowLeakError fail-closed.
    for bad_key in ("raw_rows", "records", "sample_rows", "evaluation_rows", "dataset_path"):
        with pytest.raises(ai_context_manager.RawRowLeakError):
            ai_context_manager.assemble({**ctx, bad_key: [{"secret": 1}]}, task="overview", question="Test")


def test_p7_1_http_orchestrator_end_to_end_and_r03_privacy_guards(env_setup, monkeypatch):
    seen_contexts: list[str] = []

    def fake_respond(context, task, question, local, *args, **kwargs):
        seen_contexts.append(json.dumps(context))
        return {
            "answer": "Grounded summary with zero raw rows.",
            "source": "local_llm",
            "provider": "ollama",
            "model": "qwen3:1.7b",
            "fallback": False,
            "reason": None,
            "attempts": [],
            "intelligence_mode": "hybrid",
            "local_status": "ready",
            "incomplete": False,
            "finish_reason": "stop",
        }

    monkeypatch.setattr(ai_provider, "respond", fake_respond)

    with fixture_client(main.app) as client:
        pid = _upload(client, "http_orch.csv", CLEAN_CSV)
        body = {
            "context": "overview",
            "question": "Summarize Revenue by Region",
            "selected_provider": "ollama",
            "expected_dataset_version": 0,
        }
        r1 = client.post(f"/api/projects/{pid}/ai/insight", json=body)
        assert r1.status_code == 200, r1.text
        j1 = r1.json()
        assert j1["cache_hit"] is False
        assert len(seen_contexts) == 1
        for sentinel in ("SECRET_ROW_ALPHA", "SECRET_ROW_BETA", "SECRET_ROW_GAMMA", "SECRET_ROW_DELTA"):
            assert sentinel not in seen_contexts[0]

        # Repeat identical HTTP call -> served from SQLite cache, 0 second inference call.
        r2 = client.post(f"/api/projects/{pid}/ai/insight", json=body)
        assert r2.status_code == 200, r2.text
        j2 = r2.json()
        assert j2["cache_hit"] is True
        assert len(seen_contexts) == 1

        # Stale expected_dataset_version rejected with 409.
        r_stale = client.post(
            f"/api/projects/{pid}/ai/insight",
            json={**body, "expected_dataset_version": 99},
        )
        assert r_stale.status_code == 409

        # Local-only policy blocks explicit cloud provider request with 403.
        monkeypatch.setattr(network_policy, "local_only", lambda: True)
        r_cloud = client.post(
            f"/api/projects/{pid}/ai/insight",
            json={"context": "overview", "question": "Test", "selected_provider": "gemini", "cloud_intent": True},
        )
        assert r_cloud.status_code == 403
