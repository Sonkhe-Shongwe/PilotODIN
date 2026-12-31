"""P7.2 verification: automatic 3-tier routing, idle unload, evidence verifier & grounded Master narration."""
from __future__ import annotations

import time

import pytest

from backend import (
    ai_cache,
    ai_orchestrator,
    ai_provider,
    ai_verifier,
    autonomy,
    heavy_lane,
    investigations,
    main,
    master_workflows,
    quality,
    reports,
    resource_policy,
    storage,
)
from tests.fixture_http import fixture_client


@pytest.fixture
def env_setup(monkeypatch, tmp_path):
    home = tmp_path / "p7_2"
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
    ai_orchestrator.reset_for_tests()
    yield home
    ai_orchestrator.reset_for_tests()
    heavy_lane.reset_for_tests()
    master_workflows.reset_for_tests()


def _upload(client, name: str, data: bytes) -> str:
    resp = client.post("/api/projects", files={"file": (name, data, "text/csv")})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _wait_settled(run_id: str, timeout: float = 25.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = master_workflows.get_run(run_id)
        if r and not r["worker_alive"] and r["status"] not in ("queued", "running"):
            return r
        time.sleep(0.05)
    return master_workflows.get_run(run_id)


CLEAN_CSV = (
    b"Region,Category,Revenue,Units\n"
    b"North,Books,120,3\nSouth,Books,180,4\nEast,Games,250,5\nWest,Games,190,4\n"
    b"North,Games,210,5\nSouth,Books,160,3\nEast,Books,140,2\nWest,Games,230,6\n"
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


def test_p7_2_tier0_exact_math_routing_zero_llm_calls(env_setup, monkeypatch):
    def _forbid_llm(*args, **kwargs):
        pytest.fail("LLM must not be called for Tier 0 exact math!")

    monkeypatch.setattr(ai_provider, "respond", _forbid_llm)

    with fixture_client(main.app) as client:
        pid = _upload(client, "tier0.csv", CLEAN_CSV)
        working = quality.current_data_with_findings(pid)
        exact_questions = [
            "What is the dataset overview?",
            "What is the mean of Revenue?",
            "Count rows where Region = North",
            "Which columns have missing values?",
        ]
        for q in exact_questions:
            res = ai_orchestrator.run_insight(
                project_id=pid,
                task="assistant",
                question=q,
                working_data=working,
                selected_provider="auto",
            )
            assert res["tier"] == 0, (q, res)
            assert res["source"] == "local_computed_rules"
            assert res["verified"] is True
            assert res["fallback"] is False

        # Open-ended interpretive question routes to Tier 1.
        llm_calls = {"n": 0}

        def _fake_tier1(context, task, question, local, *args, **kwargs):
            llm_calls["n"] += 1
            return {
                "answer": "Review Revenue across all 8 rows and 4 columns before making decisions.",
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

        monkeypatch.setattr(ai_provider, "respond", _fake_tier1)
        res_open = ai_orchestrator.run_insight(
            project_id=pid,
            task="assistant",
            question="What business risks should I consider when interpreting Revenue?",
            working_data=working,
            selected_provider="auto",
        )
        assert res_open["tier"] == 1, res_open
        assert res_open["source"] == "local_llm"
        assert llm_calls["n"] == 1


def test_p7_2_tier1_ram_floor_deferral_and_idle_unload_timer(env_setup, monkeypatch):
    with fixture_client(main.app) as client:
        pid = _upload(client, "ram_gate.csv", CLEAN_CSV)
        working = quality.current_data_with_findings(pid)

        # RAM floor deferral -> Tier 1 refuses cleanly without invoking local worker.
        monkeypatch.setattr(
            resource_policy,
            "admit_new_work",
            lambda op: {
                "decision": "defer",
                "mode": "adaptive",
                "required_free_gib": 1.25,
                "note": "low ram",
            },
        )
        monkeypatch.setattr(
            ai_provider,
            "_call_ollama",
            lambda *a, **kw: pytest.fail("Ollama must not be called when RAM floor defers!"),
        )
        deferred = ai_orchestrator.run_insight(
            project_id=pid,
            task="overview",
            question="Summarize this dataset",
            working_data=working,
            selected_provider="ollama",
        )
        assert deferred["fallback"] is True
        assert deferred["local_status"] == "resource_limited"
        assert deferred["tier"] == 0

        # Restore admission and verify idle unload timer releases local residency.
        unloaded = {"count": 0}
        ai_orchestrator.configure_idle_unload(
            timeout_seconds=0.08,
            unload_hook=lambda: unloaded.__setitem__("count", unloaded["count"] + 1),
        )
        monkeypatch.setattr(
            ai_provider,
            "respond",
            lambda *a, **kw: {
                "answer": "Overview covers 8 rows and 4 columns.",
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
            },
        )
        res = ai_orchestrator.run_insight(
            project_id=pid,
            task="overview",
            question="Summarize cleanly",
            working_data=working,
            selected_provider="auto",
        )
        assert res["tier"] == 1
        assert ai_orchestrator.idle_unload_status()["loaded"] is True
        time.sleep(0.28)
        st = ai_orchestrator.idle_unload_status()
        assert st["loaded"] is False
        assert st["unload_count"] == 1
        assert st["timer_active"] is False
        assert unloaded["count"] == 1


def test_p7_2_evidence_verifier_catches_100_percent_synthetic_hallucinations(env_setup, monkeypatch):
    evidence = {
        "dataset_version": 0,
        "row_count": 8,
        "column_count": 4,
        "missing_cells": 0,
        "duplicate_rows": 0,
        "columns": [
            {"name": "Region", "kind": "categorical", "missing_count": 0, "missing_pct": 0.0, "unique_count": 4},
            {"name": "Revenue", "kind": "numeric", "missing_count": 0, "missing_pct": 0.0, "unique_count": 8, "mean": 185.0},
        ],
        "experiment": {
            "target": "Outcome",
            "selected_model": "random_forest",
            "metrics": {"f1_macro": 0.842},
        },
    }

    hallucinated_cases = [
        "Accuracy reached 99.4% across all segments.",
        "The table contains 5000 rows.",
        "Average Revenue is 987.65 across groups.",
        "Model achieved macro F1 of 0.97 on holdout.",
        'Check "Nonexistent_Metric" for strong drift.',
        "Investigate `GhostField` for leakage.",
        "With 8 rows, revenue peaked at 12345.",
        "There are 42 missing cells remaining.",
    ]
    for sample in hallucinated_cases:
        vr = ai_verifier.verify_response(sample, evidence)
        assert vr.verified is False, f"Failed to catch hallucination: {sample!r}"

    grounded_cases = [
        "1. Working dataset v0 has 8 rows and 4 columns.\n2. Mean Revenue is 185.0.",
        'The "Revenue" column has 0 missing cells and 8 unique values.',
        "Selected model `random_forest` achieved 84.2% (0.842) macro F1 on `Outcome`.",
        "Dataset version 0 contains 4 columns, 8 rows, and 0 duplicate rows.",
    ]
    for sample in grounded_cases:
        vr = ai_verifier.verify_response(sample, evidence)
        assert vr.verified is True, f"False positive on grounded text: {sample!r} -> {vr}"

    # End-to-end via run_insight: hallucinated LLM output rejected, replaced with fallback, NOT cached.
    with fixture_client(main.app) as client:
        pid = _upload(client, "verify_e2e.csv", CLEAN_CSV)
        working = quality.current_data_with_findings(pid)
        monkeypatch.setattr(
            ai_provider,
            "respond",
            lambda *a, **kw: {
                "answer": "Revenue surged by 99.4% across 5000 rows.",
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
            },
        )
        res = ai_orchestrator.run_insight(
            project_id=pid,
            task="overview",
            question="Explain revenue",
            working_data=working,
            selected_provider="auto",
        )
        assert res["verification_rejected_llm"] is True
        assert res["source"] == "local_computed_rules"
        assert res["tier"] == 0
        assert res["fallback"] is True
        assert "99.4%" not in res["answer"]
        assert ai_cache.stats(pid)["entries"] == 0


def test_p7_2_grounded_master_analyst_and_scientist_narration(env_setup, monkeypatch):
    narrator_calls = {"n": 0, "mode": "grounded"}

    def fake_narrate(system_prompt, user_json, cfg):
        narrator_calls["n"] += 1
        if narrator_calls["mode"] == "hallucinated":
            return "Master report found 999999 anomalous records across impossible metrics."
        return (
            "Working dataset v0 contains 8 rows and 4 columns with 0 missing cells "
            "and 0 exact duplicates. Review the attached verified exhibits before acting."
        )

    monkeypatch.setattr(ai_orchestrator, "_generate_local_narration", fake_narrate)

    with fixture_client(main.app) as client:
        # 1. Master Analyst uses grounded verified narration and preserves frozen evidence_ids.
        pid = _upload(client, "narr_analyst.csv", CLEAN_CSV)
        rid = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_analyst"}).json()["id"]
        done = _wait_settled(rid)
        assert done["status"] == "completed", done
        narr_meta = done["result"]["narration"]
        assert narr_meta["source"] == "local_llm"
        assert narr_meta["tier"] == 1
        assert narr_meta["verified"] is True
        assert narr_meta["verification_rejected_llm"] is False
        assert narrator_calls["n"] == 1
        rep = reports.load(done["report_id"])
        assert "8 rows and 4 columns" in rep["narrative"]
        assert len(done["result"]["evidence_ids"]) >= 1

        # Second identical narrate_master_report call hits cache with 0 extra LLM call.
        cached = ai_orchestrator.narrate_master_report(
            project_id=pid,
            mode="master_analyst",
            dataset_version=0,
            evidence_bundle={
                "dataset_version": 0,
                "profile_summary": done["result"]["profile_summary"],
                "cleaning_applied_count": len(done["result"]["cleaning_applied"]),
                "saved_charts": [
                    {"title": c["title"], "x": c["x"], "y": c.get("y"), "kind": c.get("kind")}
                    for c in done["result"]["saved_charts"]
                ],
                "missingness_summary": done["result"]["missingness_summary"],
            },
            deterministic_narrative="fallback",
        )
        assert cached["cache_hit"] is True
        assert narrator_calls["n"] == 1

        # 2. Master Scientist rejects hallucinated narration and falls back cleanly.
        narrator_calls["mode"] = "hallucinated"
        pid2 = _upload(client, "narr_sci.csv", _cls_csv(80))
        rid2 = client.post(f"/api/projects/{pid2}/master/start", json={"mode": "master_scientist"}).json()["id"]
        _wait_settled(rid2)
        client.post(
            f"/api/master/runs/{rid2}/respond",
            json={"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
        )
        mg = _wait_settled(rid2)
        winner = mg["pending_gate"]["recommended_model"]
        client.post(f"/api/master/runs/{rid2}/respond", json={"action": "confirm_holdout", "model_key": winner})
        done2 = _wait_settled(rid2)
        assert done2["status"] == "completed", done2
        assert done2["result"]["narration"]["verification_rejected_llm"] is True
        assert done2["result"]["narration"]["source"] == "local_computed_rules"
        assert done2["result"]["narration"]["tier"] == 0
        rep2 = reports.load(done2["report_id"])
        assert "999999" not in rep2["narrative"]
        assert "Master Scientist report" in rep2["narrative"]
        assert done2["result"]["holdout_evaluated"] is True

        # 3. Under RAM deferral, Master Analyst finishes with deterministic narrative & 0 LLM calls.
        calls_before = narrator_calls["n"]
        monkeypatch.setattr(
            resource_policy,
            "admit_new_work",
            lambda op: {"decision": "defer", "mode": "adaptive", "required_free_gib": 1.25, "note": "low ram"},
        )
        pid3 = _upload(client, "narr_ram.csv", CLEAN_CSV)
        rid3 = client.post(f"/api/projects/{pid3}/master/start", json={"mode": "master_analyst"}).json()["id"]
        done3 = _wait_settled(rid3)
        assert done3["status"] == "completed", done3
        assert done3["result"]["narration"]["source"] == "local_computed_rules"
        assert done3["result"]["narration"]["fallback_reason"] == "resource_limited"
        assert narrator_calls["n"] == calls_before
