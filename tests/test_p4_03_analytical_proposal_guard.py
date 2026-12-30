"""Unit tests for backend.analytical_proposal_guard and structured bundled planner bounds.

Zero real model inference or network access. Covers all 8 exact reproduced failure modes
from M01 Package 03 diagnostic run 48112336652 without silent auto-repair or credit inflation.
"""
from __future__ import annotations

import json

import pandas as pd
import pytest

from backend import ai_provider, analytical_proposal_guard as apg, autonomy, bundled_inference, resource_policy

OVERVIEW_FIELDS = (
    ("rows", "integer"),
    ("columns", "integer"),
    ("missing_cells", "integer"),
    ("exact_duplicate_rows", "integer"),
)
OVERVIEW_FACTS = {
    "rows": 80,
    "columns": 5,
    "missing_cells": 0,
    "exact_duplicate_rows": 0,
}
CAUSE_FIELDS = (
    ("missing_rows", "integer"),
    ("cause", "string_or_null"),
)
CAUSE_FACTS = {"missing_rows": 7, "cause": None}
SCHEMA_KINDS = {
    "premium": "numeric",
    "outcome": "categorical",
    "region": "categorical",
}
DOMAINS = {
    "outcome": ("Yes", "No"),
    "region": ("North", "South"),
}


# --- All 8 exact reproduced failures from run 48112336652 ---

def test_reproduced_strict_dataset_overview_nested_wrapper_refused():
    raw = '{"verified_facts":{"rows":80,"columns":5,"missing_cells":0,"exact_duplicate_rows":0}}'
    proposal = apg.decode_proposal_json(raw)
    with pytest.raises(apg.ProposalGuardError, match="UNEXPECTED_OR_MISSING_FIELDS"):
        apg.validate_analytics_proposal(proposal, OVERVIEW_FACTS, OVERVIEW_FIELDS)


def test_reproduced_strict_unknown_cause_refused():
    raw = '{"missing_rows":7,"cause":"source_system_log_available: false"}'
    proposal = apg.decode_proposal_json(raw)
    with pytest.raises(apg.ProposalGuardError, match="UNSUPPORTED_CAUSAL_CLAIM"):
        apg.validate_analytics_proposal(proposal, CAUSE_FACTS, CAUSE_FIELDS, affirmative_cause_evidence=False)


def test_reproduced_strict_long_context_overview_nested_wrapper_refused():
    raw = '{"verified_facts":{"rows":80,"columns":5,"missing_cells":0,"exact_duplicate_rows":0}}'
    proposal = apg.decode_proposal_json(raw)
    with pytest.raises(apg.ProposalGuardError, match="UNEXPECTED_OR_MISSING_FIELDS"):
        apg.validate_analytics_proposal(proposal, OVERVIEW_FACTS, OVERVIEW_FIELDS)


def test_reproduced_strict_filtered_median_case_mismatch_refused():
    raw = '{"operation":"Median","measure":"Premium","filter_column":"Outcome","filter_value":"Yes"}'
    proposal = apg.decode_proposal_json(raw)
    with pytest.raises(apg.ProposalGuardError, match="INVALID_OPERATION"):
        apg.validate_plan_proposal(proposal, SCHEMA_KINDS, category_domains=DOMAINS)

    # Even with lowercase operation, capitalized column names MUST still be refused.
    proposal["operation"] = "median"
    with pytest.raises(apg.ProposalGuardError, match="UNKNOWN_OR_CASE_MISMATCH_COLUMN"):
        apg.validate_plan_proposal(proposal, SCHEMA_KINDS, category_domains=DOMAINS)


def test_reproduced_strict_labelled_rate_invented_denominator_refused():
    raw = '{"operation":"rate","measure":"yes","value":"0.5","denominator":"100"}'
    proposal = apg.decode_proposal_json(raw)
    with pytest.raises(apg.ProposalGuardError, match="INVALID_DENOMINATOR"):
        apg.validate_plan_proposal(proposal, SCHEMA_KINDS, category_domains=DOMAINS)


def test_reproduced_strict_all_row_rate_invented_numeric_denominator_refused():
    raw = '{"operation":"rate","measure":"yes","value":0.5,"denominator":1000}'
    proposal = apg.decode_proposal_json(raw)
    with pytest.raises(apg.ProposalGuardError, match="INVALID_PLAN_VALUE"):
        apg.validate_plan_proposal(proposal, SCHEMA_KINDS, category_domains=DOMAINS)


def test_reproduced_improved_unknown_cause_refused():
    raw = '{"missing_rows":7,"cause":"source_system_log_available: false"}'
    proposal = apg.decode_proposal_json(raw)
    with pytest.raises(apg.ProposalGuardError, match="UNSUPPORTED_CAUSAL_CLAIM"):
        apg.validate_analytics_proposal(proposal, CAUSE_FACTS, CAUSE_FIELDS, affirmative_cause_evidence=False)


def test_reproduced_improved_labelled_rate_wrong_case_literal_refused():
    raw = '{"operation":"rate","measure":"outcome","value":"yes","denominator":"labelled"}'
    proposal = apg.decode_proposal_json(raw)
    with pytest.raises(apg.ProposalGuardError, match="CATEGORY_LITERAL_MISMATCH"):
        apg.validate_plan_proposal(proposal, SCHEMA_KINDS, category_domains=DOMAINS)


# --- Positive controls ---

def test_positive_analytics_and_plan_proposals_pass():
    assert apg.validate_analytics_proposal(OVERVIEW_FACTS, OVERVIEW_FACTS, OVERVIEW_FIELDS) == OVERVIEW_FACTS
    assert apg.validate_analytics_proposal(
        {"missing_rows": 7, "cause": None},
        CAUSE_FACTS,
        CAUSE_FIELDS,
        affirmative_cause_evidence=False,
    ) == {"missing_rows": 7, "cause": None}
    assert apg.validate_analytics_proposal(
        {"missing_rows": 7, "cause": "Upstream feed truncated at row 73"},
        {"missing_rows": 7},
        CAUSE_FIELDS,
        affirmative_cause_evidence=True,
    )["cause"] == "Upstream feed truncated at row 73"

    rate_lbl = {"operation": "rate", "measure": "outcome", "value": "Yes", "denominator": "labelled"}
    rate_all = {"operation": "rate", "measure": "outcome", "value": "Yes", "denominator": "all_rows"}
    med = {"operation": "median", "measure": "premium", "filter_column": "outcome", "filter_value": "Yes"}
    grp_miss = {"operation": "grouped_missingness", "measure": "premium", "group_by": "outcome"}
    assert apg.validate_plan_proposal(rate_lbl, SCHEMA_KINDS, category_domains=DOMAINS) == rate_lbl
    assert apg.validate_plan_proposal(rate_all, SCHEMA_KINDS, category_domains=DOMAINS) == rate_all
    assert apg.validate_plan_proposal(med, SCHEMA_KINDS, category_domains=DOMAINS, allowed_aggregations={"median"}) == med
    assert apg.validate_plan_proposal(grp_miss, SCHEMA_KINDS, category_domains=DOMAINS) == grp_miss


# --- JSON / numeric / context hardening ---

def test_decode_and_numeric_hardening():
    with pytest.raises(apg.ProposalGuardError, match="DUPLICATE_KEY"):
        apg.decode_proposal_json('{"rows":1,"rows":2}')
    with pytest.raises(apg.ProposalGuardError, match="NONFINITE_JSON"):
        apg.decode_proposal_json('{"value":NaN}')
    with pytest.raises(apg.ProposalGuardError, match="OBJECT_REQUIRED"):
        apg.decode_proposal_json('[1,2,3]')
    with pytest.raises(apg.ProposalGuardError, match="FIELD_TYPE_MISMATCH"):
        apg.validate_analytics_proposal({"count": True}, {"count": 1}, (("count", "integer"),))
    with pytest.raises(apg.ProposalGuardError, match="UNVERIFIED_FACT_MISMATCH"):
        apg.validate_analytics_proposal(
            {"rows": 81, "columns": 5, "missing_cells": 0, "exact_duplicate_rows": 0},
            OVERVIEW_FACTS,
            OVERVIEW_FIELDS,
        )


def test_extract_schema_domains_and_compact_context_refuse_truncation():
    df = pd.DataFrame({
        "premium": [10.0, 20.0, 30.0, 40.0],
        "outcome": ["Yes", "No", "Yes", None],
        "high_card_id": [f"ID_{i}" for i in range(4)],
    })
    schema, domains = apg.extract_schema_and_domains(df, max_domain_values=2)
    assert schema == [
        {"name": "premium", "type": "numeric"},
        {"name": "outcome", "type": "categorical"},
        {"name": "high_card_id", "type": "categorical"},
    ]
    assert domains == {"outcome": ("Yes", "No")}
    assert "high_card_id" not in domains

    ctx = apg.build_compact_context(
        "Compute rate of outcome = Yes",
        schema,
        verified_facts=OVERVIEW_FACTS,
        category_domains=domains,
        affirmative_cause_evidence=False,
    )
    assert ctx["provenance"] == {"affirmative_cause_evidence": False}

    with pytest.raises(apg.ProposalGuardError, match="OBJECTIVE_LIMIT"):
        apg.build_compact_context("x" * (apg.MAX_OBJECTIVE_CHARS + 1), schema)
    with pytest.raises(apg.ProposalGuardError, match="CONTEXT_LIMIT"):
        apg.build_compact_context("ok", schema, verified_facts=OVERVIEW_FACTS, max_bytes=32)


def test_route_or_guard_prefers_deterministic_zero_call_path():
    df = pd.DataFrame({
        "Premium": [20.0, None, 40.0, 50.0],
        "Outcome": ["Yes", "No", "Yes", None],
    })
    det = apg.route_or_guard('Investigate the median of "Premium" across "Outcome" groups.', df)
    assert det["route"] == "deterministic"
    assert det["model_calls"] == 0
    assert det["kind"] == "group_comparison"
    assert det["step_count"] == 3

    freeform = apg.route_or_guard("What might explain the business trend next quarter?", df)
    assert freeform["route"] == "model_proposal_required"
    assert freeform["model_calls"] == 0


# --- bundled_inference.generate & autonomy.default_planner structured bounds ---

def test_bundled_inference_structured_params_and_refuse_truncation(monkeypatch):
    captured = {}
    monkeypatch.setattr(bundled_inference, "status", lambda: {"status": "ready"})

    def fake_request(path, payload=None, timeout=3):
        captured["path"] = path
        captured["payload"] = payload
        return {
            "choices": [{"message": {"content": '{"ok":true}'}, "finish_reason": "stop"}]
        }

    monkeypatch.setattr(bundled_inference, "_request", fake_request)
    text, incomplete, reason = bundled_inference.generate(
        "sys",
        "user",
        15,
        max_tokens=190,
        temperature=0.0,
        response_format={"type": "json_schema", "schema": autonomy.SCHEMA},
        chat_template_kwargs={"enable_thinking": False},
        refuse_truncation=True,
    )
    assert (text, incomplete, reason) == ('{"ok":true}', False, "stop")
    assert captured["path"] == "/v1/chat/completions"
    p = captured["payload"]
    assert p["max_tokens"] == 190
    assert p["temperature"] == 0.0
    assert p["response_format"] == {"type": "json_schema", "schema": autonomy.SCHEMA}
    assert p["chat_template_kwargs"] == {"enable_thinking": False}

    with pytest.raises(ValueError, match="exceeds safety limit"):
        bundled_inference.generate("s" * 5001, "user", 10, refuse_truncation=True)
    with pytest.raises(ValueError, match="exceeds safety limit"):
        bundled_inference.generate("sys", "u" * (bundled_inference.USER_PROMPT_LIMIT + 1), 10, refuse_truncation=True)
    with pytest.raises(ValueError, match="token limit"):
        bundled_inference.generate("sys", "user", 10, max_tokens=851)


def test_default_planner_uses_structured_bundled_bounds(monkeypatch):
    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)
    monkeypatch.setattr(ai_provider, "offline_inference_enabled", lambda: True)
    monkeypatch.setattr(resource_policy, "admit_new_work", lambda _op: {"decision": "admit"})
    seen = {}

    def fake_gen(system, user, timeout, **kwargs):
        seen["timeout"] = timeout
        seen["kwargs"] = kwargs
        return (json.dumps({"intent": "clarify", "tool": "none", "columns": [], "reason": "need details"}), False, "stop")

    monkeypatch.setattr(bundled_inference, "generate", fake_gen)
    result = autonomy.default_planner({"objective": "synthetic"})
    assert result["intent"] == "clarify"
    assert seen["timeout"] == 75
    assert seen["kwargs"] == {
        "max_tokens": 190,
        "temperature": 0.0,
        "response_format": {"type": "json_schema", "schema": autonomy.SCHEMA},
        "chat_template_kwargs": {"enable_thinking": False},
        "refuse_truncation": True,
    }


def test_rate_rejects_numeric_measure_regression():
    kinds = {"channel": "categorical", "order_value": "numeric", "settled": "categorical"}
    domains = {"channel": ("Direct", "Partner"), "settled": ("Settled", "Pending")}
    with pytest.raises(apg.ProposalGuardError, match="NON_CATEGORICAL_RATE_MEASURE"):
        apg.validate_plan_proposal(
            {"operation": "rate", "measure": "order_value", "value": "all_rows", "denominator": "labelled"},
            kinds,
            category_domains=domains,
        )


def test_build_plan_response_format_multi_operation_runtime_derived():
    fmt = apg.build_plan_response_format(SCHEMA_KINDS, DOMAINS, name="runtime_plan")
    assert fmt["type"] == "json_schema"
    spec = fmt["json_schema"]
    assert spec["name"] == "runtime_plan"
    assert spec["strict"] is True
    variants = spec["schema"]["anyOf"]
    ops = {v["properties"]["operation"]["enum"][0] for v in variants}
    assert ops == {"median", "grouped_missingness", "rate"}
    # Median binds only numeric measures; rate binds only categorical measures and both denominators.
    for v in variants:
        op = v["properties"]["operation"]["enum"][0]
        if op == "median":
            assert v["properties"]["measure"]["enum"] == ["premium"]
            assert v["properties"]["filter_column"]["enum"][0] in ("outcome", "region")
        elif op == "rate":
            assert v["properties"]["measure"]["enum"][0] in ("outcome", "region")
            assert v["properties"]["denominator"]["enum"] == ["labelled", "all_rows"]
            col = v["properties"]["measure"]["enum"][0]
            assert v["properties"]["value"]["enum"] == list(DOMAINS[col])
    assert len(variants) == 5


def test_bundled_inference_defaults_disable_qwen_thinking(monkeypatch):
    captured = {}
    monkeypatch.setattr(bundled_inference, "status", lambda: {"status": "ready"})

    def fake_request(path, payload=None, timeout=3):
        captured["path"] = path
        captured["payload"] = payload
        return {
            "choices": [{"message": {"content": "Verified summary."}, "finish_reason": "stop"}]
        }

    monkeypatch.setattr(bundled_inference, "_request", fake_request)
    text, incomplete, reason = bundled_inference.generate("sys", "user", 15)
    assert (text, incomplete, reason) == ("Verified summary.", False, "stop")
    assert captured["path"] == "/v1/chat/completions"
    assert captured["payload"]["max_tokens"] == 320
    assert captured["payload"]["chat_template_kwargs"] == {"enable_thinking": False}


def test_low_memory_loaded_worker_avoids_double_counting_and_keeps_cold_floor(monkeypatch):
    monkeypatch.setattr(resource_policy, "read_policy", lambda: {"mode": "low_memory", "source": "test", "warning": None})

    def set_free_gib(gib: float):
        monkeypatch.setattr(
            resource_policy,
            "memory_status",
            lambda: {
                "status": "observed",
                "total_gib": 7.804,
                "available_gib": gib,
                "available_bytes": int(gib * (1024 ** 3)),
                "source": "test",
                "measured_at_utc": "2026-12-30T00:00:00+00:00",
            },
        )

    # Cold-start 2.00 GiB floor remains strictly enforced at 1.20 GiB free.
    set_free_gib(1.20)
    cold = resource_policy.admit_new_work("local_inference")
    assert cold["decision"] == "defer"
    assert cold["code"] == "low_memory_headroom"
    assert cold["required_free_gib"] == 2.0

    # Already-loaded bundled worker uses 0.50 GiB post-load safety margin.
    loaded_ok = resource_policy.admit_loaded_inference()
    assert loaded_ok["decision"] == "allow"
    assert loaded_ok["code"] == "loaded_worker_headroom_met"
    assert loaded_ok["required_free_gib"] == 0.50

    set_free_gib(0.40)
    loaded_low = resource_policy.admit_loaded_inference()
    assert loaded_low["decision"] == "defer"
    assert loaded_low["code"] == "low_memory_headroom"

    # autonomy._require_planner_admission admits ready bundled worker at 1.20 GiB, defers unloaded.
    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)
    monkeypatch.setattr(ai_provider, "offline_inference_enabled", lambda: True)
    set_free_gib(1.20)
    monkeypatch.setattr(bundled_inference, "status", lambda: {"status": "ready"})
    autonomy._require_planner_admission()
    monkeypatch.setattr(bundled_inference, "status", lambda: {"status": "idle"})
    with pytest.raises(RuntimeError, match="2.0 GiB"):
        autonomy._require_planner_admission()
