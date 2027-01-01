"""BR1 — Typed Evidence-Backed Facts & Fail-Closed AI Factual Grounding Tests.

Reproduces and closes the exact independent BR1 probes from commit 7eaebb87:
- 'Revenue is measured in USD.' -> REJECTED (was verified=True under v4)
- 'The dataset contains confidential customer addresses.' -> REJECTED (was verified=True under v4)
- 'Mean Revenue is 190.' -> PASS (verified_facts)
- 'The dataset has 16 rows and 4 columns.' -> PASS (verified_facts)
- 'Accuracy is 16.' -> REJECTED (unsupported metric)

Plus counterexamples for number-free units/scales, PII/content, provenance,
timeframe/geography scope, ungrounded column semantics, advisory-only status,
typed-fact extraction/rendering, cache invalidation, and live orchestrator paths.
"""
from __future__ import annotations

from pathlib import Path
import time
from typing import Any

import pytest

from backend import (
    ai_cache,
    ai_orchestrator,
    ai_provider,
    ai_verifier,
    heavy_lane,
    main,
    master_workflows,
    quality,
    resource_policy,
    storage,
)
from tests.fixture_http import fixture_client
from tests.settings_fixture import isolate_ai_store


def _br1_evidence() -> dict[str, Any]:
    return {
        "dataset_version": 0,
        "row_count": 16,
        "column_count": 4,
        "missing_cells": 1,
        "columns": [
            {"name": "Revenue", "kind": "numeric", "missing_count": 0, "mean": 190.0, "median": 180.0},
            {"name": "Score", "kind": "numeric", "missing_count": 1, "mean": 20.0, "median": 25.0},
        ],
    }


SAMPLE_CSV = (
    "Region,Revenue,Price,Score\n"
    "North,190,10,20\nSouth,180,10,25\nEast,200,10,\nWest,190,10,15\n"
    "North,190,10,20\nSouth,180,10,25\nEast,200,10,20\nWest,190,10,15\n"
    "North,190,10,20\nSouth,180,10,25\nEast,200,10,20\nWest,190,10,15\n"
    "North,190,10,20\nSouth,180,10,25\nEast,200,10,20\nWest,190,10,15\n"
)


def test_br1_exact_reproduced_probes_and_positive_controls():
    ev = _br1_evidence()
    assert ai_verifier.VERIFIER_VERSION == "v5.1-typed-facts-fail-closed"

    r_usd = ai_verifier.verify_response("Revenue is measured in USD.", ev)
    assert not r_usd.verified and r_usd.grounding_status == "rejected", r_usd
    assert any("unsupported_unit_assertion" in a for a in r_usd.unsupported_assertions), r_usd

    r_pii = ai_verifier.verify_response("The dataset contains confidential customer addresses.", ev)
    assert not r_pii.verified and r_pii.grounding_status == "rejected", r_pii
    assert any("unsupported_content_assertion" in a for a in r_pii.unsupported_assertions), r_pii

    r_acc = ai_verifier.verify_response("Accuracy is 16.", ev)
    assert not r_acc.verified and r_acc.grounding_status == "rejected", r_acc

    r_pos1 = ai_verifier.verify_response("Mean Revenue is 190.", ev)
    assert r_pos1.verified and r_pos1.grounding_status == "verified_facts" and r_pos1.typed_facts_matched >= 1, r_pos1

    r_pos2 = ai_verifier.verify_response("The dataset has 16 rows and 4 columns.", ev)
    assert r_pos2.verified and r_pos2.grounding_status == "verified_facts", r_pos2

    r_pos3 = ai_verifier.verify_response("The dataset contains 16 rows and 4 columns.", ev)
    assert r_pos3.verified and r_pos3.grounding_status == "verified_facts", r_pos3


def test_br1_additional_unsupported_factual_counterexamples():
    ev = _br1_evidence()
    counterexamples = (
        "Revenue is denominated in euros.",
        "Values are recorded in kilograms.",
        "Metrics are reported in millions.",
        "Amounts are stored in ZAR.",
        "These rows include email addresses and phone numbers.",
        "The table holds credit card numbers.",
        "The dataset contains quarterly hospital billing records.",
        "This table stores employee medical records.",
        "The file contains sensitive personally identifiable information.",
        "Data was collected from Salesforce.",
        "Records were exported from PostgreSQL.",
        "The dataset covers Q1 2025.",
        "Records are from South Africa.",
        "Data came from North America.",
        "Score represents customer satisfaction.",
        "Revenue tracks subscription renewals.",
        "Price is recorded in pounds.",
    )
    for bad in counterexamples:
        res = ai_verifier.verify_response(bad, ev)
        assert not res.verified, f"BR1 counterexample unexpectedly passed: {bad!r} -> {res}"
        assert res.grounding_status == "rejected"
        assert res.unsupported_assertions or res.contradictions, (bad, res)


def test_br1_evidenced_units_semantics_and_advisory_status():
    ev_rich = {
        **_br1_evidence(),
        "user_context": {
            "domain_description": "Data was collected from internal billing exports in South Africa covering 2026.",
            "field_definitions": [
                {"column": "Revenue", "meaning": "Monthly gross revenue measured in USD."},
            ],
        },
        "time_range": "2026-01 to 2026-06",
        "year": 2026,
    }
    assert ai_verifier.verify_response("Revenue is measured in USD.", ev_rich).verified
    assert ai_verifier.verify_response("Records are from South Africa.", ev_rich).verified
    assert ai_verifier.verify_response("The dataset covers the year 2026.", ev_rich).verified

    # Negated disclaimers remain valid.
    ev = _br1_evidence()
    neg = "We do not assume Revenue is measured in USD and this summary contains no confidential customer addresses."
    assert ai_verifier.verify_response(neg, ev).verified

    # Pure advisory text without factual claims is honestly tagged advisory_only.
    adv = ai_verifier.verify_response("Consider reviewing definitions with a domain specialist before making decisions.", ev)
    assert adv.verified and adv.grounding_status == "advisory_only", adv

    # Deterministic typed facts extraction & rendering contain only evidenced data.
    facts = ai_verifier.extract_typed_facts(ev)
    assert any(f.predicate == "row_count" and f.value == 16 for f in facts)
    assert any(f.subject == "Revenue" and f.predicate == "mean" and f.value == 190.0 for f in facts)
    rendered = ai_verifier.render_typed_facts(ev)
    assert "16 rows" in rendered and "4 columns" in rendered and "Revenue" in rendered
    assert "USD" not in rendered and "confidential" not in rendered.lower()


def test_br1_live_orchestrator_grounding_labels_and_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    home = tmp_path / "br1-live"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    isolate_ai_store(monkeypatch, ai_provider, tmp_path)
    storage.init()
    quality._init_tables()
    master_workflows.init()
    ai_orchestrator.init()
    heavy_lane.reset_for_tests()
    ai_orchestrator.reset_for_tests()
    monkeypatch.setattr(resource_policy, "admit_new_work", lambda *_a, **_k: {"decision": "allow", "mode": "adaptive"})
    monkeypatch.setattr(resource_policy, "admit_loaded_inference_with_settle", lambda *_a, **_k: {"decision": "allow", "mode": "adaptive"})
    monkeypatch.setattr(ai_provider, "offline_inference_enabled", lambda: True)

    with fixture_client(main.app) as client:
        r = client.post("/api/projects", files={"file": ("br1.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")})
        assert r.status_code == 201
        pid = r.json()["id"]
        working = quality.current_data_with_findings(pid)

        # 1. Tier 0 exact math -> deterministic_verified / deterministic_engine
        t0 = ai_orchestrator.run_insight(
            project_id=pid,
            task="assistant",
            question="What is the mean of Revenue?",
            working_data=working,
            selected_provider="auto",
        )
        assert t0["tier"] == 0 and t0["grounding_status"] == "deterministic_verified"
        assert t0["fact_basis"] == "deterministic_engine"

        # 2. LLM asserts USD -> rejected, deterministic fallback, NOT cached
        monkeypatch.setattr(ai_provider, "respond", lambda *_a, **_k: {
            "answer": "Revenue is measured in USD and the dataset contains confidential customer addresses.",
            "source": "local_llm", "provider": "ollama", "model": "qwen3:1.7b",
            "fallback": False, "reason": None, "attempts": [],
            "intelligence_mode": "hybrid", "local_status": "ready",
        })
        rej = ai_orchestrator.run_insight(
            project_id=pid,
            task="overview",
            question="Describe the dataset.",
            working_data=working,
            selected_provider="ollama",
        )
        assert rej["verification_rejected_llm"] is True
        assert rej["fallback"] is True and rej["grounding_status"] == "deterministic_verified"
        assert rej["verification"]["grounding_status"] == "rejected"
        assert rej["verification"]["unsupported_assertions"]

        # 3. Pure advisory LLM response -> advisory_interpretation (not falsely labeled verified_facts)
        monkeypatch.setattr(ai_provider, "respond", lambda *_a, **_k: {
            "answer": "Consider reviewing definitions with a domain specialist before making decisions.",
            "source": "local_llm", "provider": "ollama", "model": "qwen3:1.7b",
            "fallback": False, "reason": None, "attempts": [],
            "intelligence_mode": "hybrid", "local_status": "ready",
        })
        adv = ai_orchestrator.run_insight(
            project_id=pid,
            task="overview",
            question="Describe the dataset.",
            working_data=working,
            selected_provider="ollama",
        )
        assert adv["source"] == "local_llm"
        assert adv["grounding_status"] == "advisory_interpretation"
        assert adv["fact_basis"] == "llm_advisory"
        assert adv["typed_facts"]

        # 4. Grounded LLM factual response -> evidence_checked_llm
        monkeypatch.setattr(ai_provider, "respond", lambda *_a, **_k: {
            "answer": "The dataset has 16 rows and 4 columns with 1 missing cell.",
            "source": "local_llm", "provider": "ollama", "model": "qwen3:1.7b",
            "fallback": False, "reason": None, "attempts": [],
            "intelligence_mode": "hybrid", "local_status": "ready",
        })
        ok = ai_orchestrator.run_insight(
            project_id=pid,
            task="understand",
            question="Summarize counts.",
            working_data=working,
            selected_provider="ollama",
        )
        assert ok["source"] == "local_llm"
        assert ok["grounding_status"] == "evidence_checked_llm"
        assert ok["verification"]["grounding_status"] == "verified_facts"

        # 5. Master narration rejects ungrounded USD assertion and falls back safely
        monkeypatch.setattr(
            ai_orchestrator,
            "_generate_local_narration",
            lambda *_a: "Revenue is measured in USD across 16 rows and 4 columns.",
        )
        nr_bad = ai_orchestrator.narrate_master_report(
            project_id=pid,
            mode="master_analyst",
            dataset_version=0,
            evidence_bundle={"row_count": 16, "column_count": 4, "missing_cells": 1},
            deterministic_narrative="Working dataset v0 has 16 rows and 4 columns.",
        )
        assert nr_bad["source"] == "local_computed_rules"
        assert nr_bad["verification_rejected_llm"] is True
        assert nr_bad["grounding_status"] == "deterministic_verified"
        assert heavy_lane.status()["busy"] is False


def test_br1_column_mention_advisory_not_classified_as_verified_facts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Merely mentioning an existing column name must NOT classify advisory text as verified_facts."""
    ev = _br1_evidence()

    advisory_with_cols = (
        "Consider reviewing Revenue with stakeholders before making decisions.",
        "Review Score and Revenue carefully before acting.",
        'Check "Score" with a domain expert before deciding.',
    )
    for text in advisory_with_cols:
        vr = ai_verifier.verify_response(text, ev)
        assert vr.verified is True, (text, vr)
        assert vr.grounding_status == "advisory_only", (text, vr)
        assert vr.grounding_scope == "advisory", (text, vr)
        assert vr.typed_facts_matched == 0, (text, vr)

    # Positive factual controls mentioning columns WITH verified numbers/bindings stay verified_facts.
    factual_pos_1 = ai_verifier.verify_response("Mean Revenue is 190.", ev)
    assert factual_pos_1.verified and factual_pos_1.grounding_status == "verified_facts"
    assert factual_pos_1.grounding_scope == "typed_facts" and factual_pos_1.typed_facts_matched >= 1

    factual_pos_2 = ai_verifier.verify_response("The dataset has 16 rows and 4 columns.", ev)
    assert factual_pos_2.verified and factual_pos_2.grounding_status == "verified_facts"
    assert factual_pos_2.typed_facts_matched >= 1

    factual_pos_3 = ai_verifier.verify_response(
        "Policy A1 paused at dataset v0 awaiting review before changing any rows.",
        ev,
        allowed_numbers={0.0},
    )
    assert factual_pos_3.verified and factual_pos_3.grounding_status == "verified_facts"
    assert factual_pos_3.typed_facts_matched >= 1

    # End-to-end through run_insight, narrate_master_report, explain_master_gate & cache invalidation.
    home = tmp_path / "br1-v51"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    isolate_ai_store(monkeypatch, ai_provider, tmp_path)
    storage.init()
    quality._init_tables()
    master_workflows.init()
    ai_orchestrator.init()
    heavy_lane.reset_for_tests()
    ai_orchestrator.reset_for_tests()
    monkeypatch.setattr(resource_policy, "admit_new_work", lambda *_a, **_k: {"decision": "allow", "mode": "adaptive"})
    monkeypatch.setattr(resource_policy, "admit_loaded_inference_with_settle", lambda *_a, **_k: {"decision": "allow", "mode": "adaptive"})
    monkeypatch.setattr(ai_provider, "offline_inference_enabled", lambda: True)

    advisory_line = "Consider reviewing Revenue with stakeholders before taking action."

    with fixture_client(main.app) as client:
        r = client.post("/api/projects", files={"file": ("br1_v51.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")})
        assert r.status_code == 201, r.text
        pid = r.json()["id"]
        working = quality.current_data_with_findings(pid)

        # Stale v5 / p7.5-v5 cache entry must miss cleanly under v5.1 / p7.5-v5.1.
        ai_cache.put(
            project_id=pid,
            dataset_version=0,
            context_sha256="stale-v5-ctx",
            task="overview",
            model_id="local:ollama:qwen3:1.7b",
            payload={"answer": advisory_line, "source": "local_llm", "grounding_status": "evidence_checked_llm"},
            source="local_llm",
            verified=True,
            prompt_version="p7.5-v5",
            verifier_version="v5-typed-facts-fail-closed",
        )
        assert (
            ai_cache.get(
                project_id=pid,
                dataset_version=0,
                context_sha256="stale-v5-ctx",
                task="overview",
                model_id="local:ollama:qwen3:1.7b",
            )
            is None
        )

        # run_insight()
        monkeypatch.setattr(ai_provider, "respond", lambda *_a, **_k: {
            "answer": advisory_line,
            "source": "local_llm", "provider": "ollama", "model": "qwen3:1.7b",
            "fallback": False, "reason": None, "attempts": [],
            "intelligence_mode": "hybrid", "local_status": "ready",
        })
        ri = ai_orchestrator.run_insight(
            project_id=pid,
            task="overview",
            question="What should I review?",
            working_data=working,
            selected_provider="ollama",
        )
        assert ri["source"] == "local_llm"
        assert ri["grounding_status"] == "advisory_interpretation"
        assert ri["fact_basis"] == "llm_advisory"
        assert ri["verification"]["grounding_status"] == "advisory_only"
        assert ri["verification"]["typed_facts_matched"] == 0

        # narrate_master_report()
        monkeypatch.setattr(ai_orchestrator, "_generate_local_narration", lambda *_a: advisory_line)
        nr = ai_orchestrator.narrate_master_report(
            project_id=pid,
            mode="master_analyst",
            dataset_version=0,
            evidence_bundle={"columns": [{"name": "Revenue", "kind": "numeric", "mean": 190.0}]},
            deterministic_narrative="Working dataset v0 summary.",
        )
        assert nr["source"] == "local_llm"
        assert nr["grounding_status"] == "advisory_interpretation"
        assert nr["fact_basis"] == "llm_advisory"

        # explain_master_gate()
        start = client.post(
            f"/api/projects/{pid}/master/start",
            json={"mode": "master_analyst", "objective": "BR1 v5.1 advisory check", "policy": {"cleaning": "ask"}},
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

        ge = ai_orchestrator.explain_master_gate(run_id)
        assert ge["source"] == "local_llm"
        assert ge["grounding_status"] == "advisory_interpretation"
        assert ge["fact_basis"] == "llm_advisory"
        assert heavy_lane.status()["busy"] is False
