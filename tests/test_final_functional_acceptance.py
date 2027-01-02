"""Final Functional Acceptance — v4-strict-qualitative AI verifier & cache regression tests.

Covers every qualitative factual-claim & contradiction category added in
VERIFIER_VERSION = 'v4-strict-qualitative':
- Bidirectional missingness (column & dataset)
- Duplicate-when-zero & clean-dataset-when-issues-present contradictions
- Unsupported correlation, trend/seasonality, normality, skew, outlier/anomaly claims
- Reversed numeric column comparison (<colA> higher/lower than <colB>)
- Unsupported superlative / ranking / feature-importance claims
- Unsupported production/deployment readiness (protects Gate C)
- Unsupported statistical significance & generalization claims
- Unsupported qualitative accuracy/performance praise
- Unsupported external business attribution
- Fabricated holdout completion claims
- Proper positive controls, evidence-backed qualitative claims, negated disclaimers,
  and real Qwen3-1.7B phrasings
- Verifier-versioned cache invalidation from v3-strict-bindings -> v4-strict-qualitative
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from backend import (
    ai_cache,
    ai_orchestrator,
    ai_provider,
    ai_verifier,
    heavy_lane,
    main,
    quality,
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


def _base_evidence(*, missing_cells: int = 1, duplicate_rows: int = 0) -> dict[str, Any]:
    return {
        "dataset_version": 0,
        "row_count": 16,
        "column_count": 4,
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_rows,
        "columns": [
            {"name": "Region", "kind": "categorical", "missing_count": 0, "unique_count": 4},
            {
                "name": "Revenue",
                "kind": "numeric",
                "missing_count": 0,
                "unique_count": 1,
                "mean": 200.0,
                "median": 180.0,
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
                "missing_count": missing_cells,
                "missing_pct": round((missing_cells / 16.0) * 100.0, 2),
                "unique_count": 7,
                "mean": 80.0,
                "median": 90.0,
            },
        ],
    }


def _clean_evidence() -> dict[str, Any]:
    return _base_evidence(missing_cells=0, duplicate_rows=0)


def _model_evidence_f1_only(*, beats: bool = False) -> dict[str, Any]:
    return {
        "dataset_version": 0,
        "row_count": 85,
        "column_count": 4,
        "missing_cells": 0,
        "duplicate_rows": 0,
        "beats_heldout_baseline": beats,
        "experiment": {
            "task": "classification",
            "selected_model": "logistic_regression",
            "metrics": {"f1_macro": 0.842},
        },
        "columns": [
            {"name": "Revenue", "kind": "numeric", "missing_count": 0, "mean": 200.0, "median": 180.0},
        ],
    }


def test_verifier_version_is_v5_typed_facts_fail_closed():
    assert ai_verifier.VERIFIER_VERSION == "v5.1-typed-facts-fail-closed"
    assert ai_cache.VERIFIER_VERSION == "v5.1-typed-facts-fail-closed"
    assert ai_cache.PROMPT_VERSION == "p7.5-v5.1"


def test_bidirectional_missingness_duplicate_and_clean_contradictions():
    ev_dirty = _base_evidence(missing_cells=1, duplicate_rows=2)
    ev_dirty["quality_findings"] = [{"column": "Score", "kind": "missing"}]

    # Claiming no missing on Score when Score has 1 missing
    r1 = ai_verifier.verify_response('The "Score" column has no missing values.', ev_dirty)
    assert not r1.verified
    assert any("claimed_no_missing_for_score" in c for c in r1.contradictions), r1

    # Valid claim that Revenue has no missing values still passes!
    r_ok = ai_verifier.verify_response(
        'There is 1 missing cell in the "Score" column. The "Revenue" column has no missing values.',
        ev_dirty,
    )
    assert r_ok.verified, f"Valid per-column zero-missing statement rejected: {r_ok}"

    # Claiming dataset is completely clean / no quality issues when issues exist
    for bad in (
        "The dataset is completely clean.",
        "There are no data quality issues in this table.",
        "The dataset is free of quality issues.",
        "There are no anomalies or issues.",
    ):
        r = ai_verifier.verify_response(bad, ev_dirty)
        assert not r.verified, f"Should reject clean overclaim: {bad!r} -> {r}"
        assert any("quality_contradiction" in c for c in r.contradictions), r

    # Claiming missing / duplicates ARE present when ZERO
    ev_clean = _clean_evidence()
    for bad in (
        "The dataset contains missing values.",
        "Missing values are present in the dataset.",
        "The Revenue column has missing values.",
        "The dataset has duplicate rows.",
        "Exact duplicates were detected.",
    ):
        r = ai_verifier.verify_response(bad, ev_clean)
        assert not r.verified, f"Should reject phantom missing/duplicate claim: {bad!r} -> {r}"
        assert any("contradiction" in c for c in r.contradictions), r

    # Negated zero-missing/duplicate statements pass on clean evidence.
    assert ai_verifier.verify_response(
        "The dataset has no missing values and zero duplicate rows.", ev_clean
    ).verified


def test_unsupported_correlation_trend_normality_skew_and_outlier_claims():
    ev = _base_evidence()

    # Correlation
    for bad in (
        "Revenue is strongly correlated with Score.",
        "There is a strong positive correlation between Revenue and Price.",
        "These columns show a strong linear relationship.",
    ):
        r = ai_verifier.verify_response(bad, ev)
        assert not r.verified and any("unsupported_correlation_claim" in c for c in r.contradictions), (bad, r)

    # Trend / seasonality
    for bad in (
        "Revenue exhibits an upward trend.",
        "Sales grow over time with a clear seasonal pattern.",
        "Demand spiked in Q4.",
    ):
        r = ai_verifier.verify_response(bad, ev)
        assert not r.verified and any("unsupported_trend_claim" in c for c in r.contradictions), (bad, r)

    # Normality
    r_norm = ai_verifier.verify_response("Score is normally distributed.", ev)
    assert not r_norm.verified and any("normality" in c for c in r_norm.contradictions), r_norm

    # Skew contradictions (Revenue mean 200 > median 180 -> right-skewed; Score mean 80 < median 90 -> left-skewed)
    r_sk1 = ai_verifier.verify_response("Revenue is left-skewed.", ev)
    assert not r_sk1.verified and any("reversed_skew_claim" in c for c in r_sk1.contradictions), r_sk1
    r_sk2 = ai_verifier.verify_response("Score is positively skewed.", ev)
    assert not r_sk2.verified and any("reversed_skew_claim" in c for c in r_sk2.contradictions), r_sk2
    # Matching skew passes
    assert ai_verifier.verify_response("Revenue is right-skewed.", ev).verified
    assert ai_verifier.verify_response("Score is left-skewed.", ev).verified
    # Skew with zero mean/median/skew evidence fails closed
    ev_no_stats = {"dataset_version": 0, "row_count": 16, "column_count": 4, "missing_cells": 0}
    r_sk3 = ai_verifier.verify_response("The distribution is right-skewed.", ev_no_stats)
    assert not r_sk3.verified and any("unsupported_distribution_claim:skew" in c for c in r_sk3.contradictions), r_sk3

    # Outliers / anomalies
    for bad in (
        "The dataset contains severe outliers.",
        "Score exhibits multiple anomalies.",
    ):
        r = ai_verifier.verify_response(bad, ev)
        assert not r.verified and any("unsupported_outlier_claim" in c for c in r.contradictions), (bad, r)

    # Evidence-backed correlation / outlier / trend claims PASS
    ev_with_signals = {
        **ev,
        "correlations": [{"pair": ["Revenue", "Score"], "pearson": 0.72}],
        "computed_patterns": [{"column": "Score", "outliers_total": 3, "trend": "upward"}],
    }
    assert ai_verifier.verify_response("Revenue is positively correlated with Score.", ev_with_signals).verified
    assert ai_verifier.verify_response("Score exhibits multiple outliers.", ev_with_signals).verified
    assert ai_verifier.verify_response("Score shows an upward trend.", ev_with_signals).verified

    # Properly negated disclaimers PASS
    negated = (
        "This summary does not establish correlation, is not normally distributed, "
        "and does not indicate severe outliers or an upward trend."
    )
    assert ai_verifier.verify_response(negated, ev).verified


def test_reversed_column_comparison_and_unsupported_superlatives():
    ev = _base_evidence()  # Revenue mean 200 > Score mean 80 > Price mean 10

    for bad in (
        "Price is higher than Revenue.",
        "Score is greater than Revenue.",
        "Revenue is lower than Price.",
    ):
        r = ai_verifier.verify_response(bad, ev)
        assert not r.verified and any("reversed_column_comparison" in c for c in r.contradictions), (bad, r)

    # Correct comparison passes
    assert ai_verifier.verify_response("Revenue is higher than Price.", ev).verified
    assert ai_verifier.verify_response("Price is lower than Score.", ev).verified

    # Unsupported superlative / ranking claims fail closed
    for bad in (
        "North generated the highest revenue.",
        "Score is the strongest predictor.",
        "North dominates all other regions.",
    ):
        r = ai_verifier.verify_response(bad, ev)
        assert not r.verified and any("unsupported_ranking_claim" in c for c in r.contradictions), (bad, r)

    # Backed by feature_importances -> allowed
    ev_rank = {**ev, "feature_importances": [{"column": "Score", "importance": 0.65}]}
    assert ai_verifier.verify_response("Score is the strongest predictor.", ev_rank).verified


def test_deployment_significance_model_quality_attribution_and_holdout_overclaims():
    ev_no_model = _base_evidence()
    ev_model_bad = _model_evidence_f1_only(beats=False)

    # Deployment readiness (protects Gate C)
    for bad in (
        "The model is ready for production.",
        "This pipeline is production-ready.",
        "The forecast is safe to deploy.",
        "Approved for production use.",
    ):
        r = ai_verifier.verify_response(bad, ev_model_bad)
        assert not r.verified and any("unsupported_deployment_claim" in c for c in r.contradictions), (bad, r)

    # Negated deployment disclaimers PASS
    assert ai_verifier.verify_response(
        "The model is not ready for production and is not safe to deploy.", ev_model_bad
    ).verified

    # Statistical significance / generalization without evidence
    for bad in (
        "The result is statistically significant.",
        "This is a highly significant relationship.",
        "The model generalizes well to unseen data.",
    ):
        r = ai_verifier.verify_response(bad, ev_model_bad)
        assert not r.verified and any("unsupported_statistical_claim" in c for c in r.contradictions), (bad, r)

    # Negated statistical disclaimer PASSES
    assert ai_verifier.verify_response(
        "Evidence does not establish statistical significance.", ev_model_bad
    ).verified

    # Qualitative model accuracy / performance praise
    r_acc = ai_verifier.verify_response("The model achieved high accuracy.", ev_model_bad)
    assert not r_acc.verified and any("unsupported_model_quality_claim:accuracy" in c for c in r_acc.contradictions), r_acc
    r_perf = ai_verifier.verify_response("The model performs very well.", ev_model_bad)
    assert not r_perf.verified and any("contradicts_baseline" in c for c in r_perf.contradictions), r_perf

    # External business attribution
    for bad in (
        "The dip is due to inflation.",
        "Performance decline is driven by macroeconomic conditions.",
        "Missing entries are explained by poor support.",
    ):
        r = ai_verifier.verify_response(bad, ev_no_model)
        assert not r.verified and any("unsupported_external_attribution" in c for c in r.contradictions), (bad, r)

    # Fabricated holdout completion when no holdout/selected_model exists
    for bad in (
        "Holdout evaluation passed.",
        "Holdout testing succeeded.",
        "The model was finalized.",
    ):
        r = ai_verifier.verify_response(bad, ev_no_model)
        assert not r.verified and any("unsupported_holdout_claim" in c for c in r.contradictions), (bad, r)

    # Valid real Qwen3-1.7B phrasings MUST continue to pass!
    qwen_cold = (
        'The dataset contains 16 rows and 4 columns. There is 1 missing cell in the "Score" column, '
        'which accounts for 6.25% of the data. The "Region" column has 4 unique values, and the "Score" '
        'column has a mean of 80.0 and a median of 90.0.'
    )
    qwen_narration = (
        'There is 1 missing cell in the dataset, consisting of the "Score" column. '
        'The "Revenue" column has no missing values. The dataset contains 16 rows and 4 columns.'
    )
    assert ai_verifier.verify_response(qwen_cold, ev_no_model).verified
    assert ai_verifier.verify_response(qwen_narration, ev_no_model).verified


def test_v5_cache_invalidates_v3_and_v4_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    home = tmp_path / "v5-cache"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    isolate_ai_store(monkeypatch, ai_provider, tmp_path)
    storage.init()
    quality._init_tables()
    ai_orchestrator.init()
    heavy_lane.reset_for_tests()
    ai_orchestrator.reset_for_tests()

    with fixture_client(main.app) as client:
        r = client.post(
            "/api/projects",
            files={"file": ("cache_v5.csv", SAMPLE_CSV.encode("utf-8"), "text/csv")},
        )
        assert r.status_code == 201
        pid = r.json()["id"]

    ai_cache.put(
        project_id=pid,
        dataset_version=0,
        context_sha256="deadbeef",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
        payload={"answer": "Stale v3 cached claim", "source": "local_llm"},
        source="local_llm",
        verified=True,
        prompt_version="p7.5-v3",
        verifier_version="v3-strict-bindings",
    )
    ai_cache.put(
        project_id=pid,
        dataset_version=0,
        context_sha256="deadbeef",
        task="overview",
        model_id="local:ollama:qwen3:1.7b",
        payload={"answer": "Stale v4 cached claim", "source": "local_llm"},
        source="local_llm",
        verified=True,
        prompt_version="p7.5-v4",
        verifier_version="v4-strict-qualitative",
    )
    assert (
        ai_cache.get(
            project_id=pid,
            dataset_version=0,
            context_sha256="deadbeef",
            task="overview",
            model_id="local:ollama:qwen3:1.7b",
        )
        is None
    )
