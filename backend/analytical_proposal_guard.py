"""Product-general host-side analytical proposal guard and compact context builder.

Zero model inference, zero tool execution, zero mutation of user data.
Enforces strict schema shape, exact case-sensitive column and categorical literal
binding, explicit denominator scope, causal provenance gating, factual numeric
consistency, and lossless compact context admission before any model call.
"""
from __future__ import annotations

import json
import math
from typing import Any

MAX_CONTEXT_BYTES = 8192
MAX_RESPONSE_BYTES = 4096
MAX_OBJECTIVE_CHARS = 4000
MAX_SCHEMA_COLUMNS = 100
MAX_CATEGORY_DOMAIN_VALUES = 25
MAX_LABEL_CHARS = 200

ALLOWED_PLAN_OPERATIONS: dict[str, tuple[str, ...]] = {
    "median": ("measure", "filter_column", "filter_value"),
    "grouped_missingness": ("measure", "group_by"),
    "rate": ("measure", "value", "denominator"),
}
ALLOWED_DENOMINATORS: tuple[str, ...] = ("labelled", "all_rows")
ALLOWED_FIELD_TYPES: tuple[str, ...] = (
    "integer",
    "number",
    "boolean",
    "string_or_null",
    "number_or_null",
)


class ProposalGuardError(ValueError):
    """Fail-closed proposal guard error without echoing untrusted values."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _need(ok: bool, code: str) -> None:
    if not ok:
        raise ProposalGuardError(code)


def _unique_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, val in pairs:
        _need(key not in out, "DUPLICATE_KEY")
        out[key] = val
    return out


def _reject_nonfinite(_token: str) -> Any:
    raise ProposalGuardError("NONFINITE_JSON")


def _is_finite_number(value: Any) -> bool:
    return (type(value) is int) or (type(value) is float and math.isfinite(value))


def _is_scalar(value: Any) -> bool:
    return value is None or type(value) in (str, bool) or _is_finite_number(value)


def decode_proposal_json(raw: str | bytes, *, max_bytes: int = MAX_RESPONSE_BYTES) -> dict[str, Any]:
    """Strictly decode a single JSON object rejecting duplicates, NaN/Inf, and bloat."""
    _need(type(max_bytes) is int and max_bytes > 0, "INVALID_BYTE_LIMIT")
    if type(raw) is str:
        try:
            data = raw.encode("utf-8")
        except UnicodeError as exc:
            raise ProposalGuardError("INVALID_JSON") from exc
    elif type(raw) is bytes:
        data = raw
    else:
        raise ProposalGuardError("INVALID_JSON")
    _need(0 < len(data) <= max_bytes, "RESPONSE_TOO_LARGE")
    try:
        parsed = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_unique_object_pairs,
            parse_constant=_reject_nonfinite,
        )
    except ProposalGuardError:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ProposalGuardError("INVALID_JSON") from exc
    _need(type(parsed) is dict, "OBJECT_REQUIRED")
    return parsed


def extract_schema_and_domains(
    frame: Any,
    *,
    max_columns: int = MAX_SCHEMA_COLUMNS,
    max_domain_values: int = MAX_CATEGORY_DOMAIN_VALUES,
) -> tuple[list[dict[str, str]], dict[str, tuple[str, ...]]]:
    """Extract schema metadata and bounded exact-case categorical domains (no raw rows)."""
    import pandas as pd

    _need(isinstance(frame, pd.DataFrame), "INVALID_FRAME")
    cols = list(frame.columns)
    _need(0 < len(cols) <= max_columns, "SCHEMA_LIMIT")

    schema: list[dict[str, str]] = []
    domains: dict[str, tuple[str, ...]] = {}
    seen: set[str] = set()
    for raw_name in cols:
        _need(type(raw_name) is str and 0 < len(raw_name) <= MAX_LABEL_CHARS, "INVALID_COLUMN_NAME")
        _need(raw_name not in seen, "DUPLICATE_COLUMN_NAME")
        seen.add(raw_name)
        series = frame[raw_name]
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            schema.append({"name": raw_name, "type": "numeric"})
            continue
        schema.append({"name": raw_name, "type": "categorical"})
        non_null = series.dropna()
        # Preserve exact case-sensitive string representations in deterministic order.
        distinct: list[str] = []
        distinct_set: set[str] = set()
        too_many = False
        for val in non_null:
            text = str(val)
            if len(text) > MAX_LABEL_CHARS:
                too_many = True
                break
            if text not in distinct_set:
                distinct_set.add(text)
                distinct.append(text)
                if len(distinct) > max_domain_values:
                    too_many = True
                    break
        if not too_many:
            domains[raw_name] = tuple(distinct)
    return schema, domains


def build_compact_context(
    objective: str,
    schema_columns: list[dict[str, str]],
    *,
    verified_facts: dict[str, Any] | None = None,
    category_domains: dict[str, tuple[str, ...] | list[str]] | None = None,
    affirmative_cause_evidence: bool = False,
    max_bytes: int = MAX_CONTEXT_BYTES,
) -> dict[str, Any]:
    """Build a lossless, compact host context; refuse oversized input instead of slicing."""
    _need(type(objective) is str and 0 < len(objective.strip()) and len(objective) <= MAX_OBJECTIVE_CHARS, "OBJECTIVE_LIMIT")
    _need(type(max_bytes) is int and max_bytes > 0, "INVALID_BYTE_LIMIT")
    _need(type(schema_columns) is list and 0 < len(schema_columns) <= MAX_SCHEMA_COLUMNS, "SCHEMA_LIMIT")
    _need(type(affirmative_cause_evidence) is bool, "INVALID_PROVENANCE_FLAG")

    clean_schema: list[dict[str, str]] = []
    known_cols: dict[str, str] = {}
    for entry in schema_columns:
        _need(type(entry) is dict and set(entry) == {"name", "type"}, "SCHEMA_INVALID")
        name, kind = entry["name"], entry["type"]
        _need(
            type(name) is str
            and 0 < len(name) <= MAX_LABEL_CHARS
            and name not in known_cols
            and kind in ("numeric", "categorical"),
            "SCHEMA_INVALID",
        )
        known_cols[name] = kind
        clean_schema.append({"name": name, "type": kind})

    context: dict[str, Any] = {
        "objective": objective,
        "schema": clean_schema,
        "provenance": {"affirmative_cause_evidence": affirmative_cause_evidence},
    }

    if category_domains is not None:
        _need(type(category_domains) is dict, "DOMAINS_INVALID")
        clean_domains: dict[str, list[str]] = {}
        for col, values in category_domains.items():
            _need(col in known_cols, "UNKNOWN_DOMAIN_COLUMN")
            _need(isinstance(values, (tuple, list)) and len(values) <= MAX_CATEGORY_DOMAIN_VALUES, "DOMAINS_INVALID")
            clean_vals: list[str] = []
            for item in values:
                _need(type(item) is str and len(item) <= MAX_LABEL_CHARS, "DOMAINS_INVALID")
                clean_vals.append(item)
            clean_domains[col] = clean_vals
        context["category_domains"] = clean_domains

    if verified_facts is not None:
        _need(type(verified_facts) is dict and len(verified_facts) <= 32, "FACTS_INVALID")
        clean_facts: dict[str, Any] = {}
        for key, val in verified_facts.items():
            _need(type(key) is str and 0 < len(key) <= 64 and _is_scalar(val), "FACTS_INVALID")
            clean_facts[key] = val
        context["verified_facts"] = clean_facts

    try:
        encoded = json.dumps(context, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise ProposalGuardError("CONTEXT_ENCODE_ERROR") from exc
    _need(len(encoded) <= max_bytes, "CONTEXT_LIMIT")
    return context


def _type_matches(value: Any, kind: str) -> bool:
    if kind == "integer":
        return type(value) is int
    if kind == "number":
        return _is_finite_number(value)
    if kind == "boolean":
        return type(value) is bool
    if kind == "string_or_null":
        return value is None or type(value) is str
    if kind == "number_or_null":
        return value is None or _is_finite_number(value)
    return False


def _facts_equal(actual: Any, expected: Any) -> bool:
    if type(actual) is bool or type(expected) is bool:
        return type(actual) is type(expected) and actual == expected
    if actual is None or expected is None:
        return actual is expected
    if type(actual) is str or type(expected) is str:
        return type(actual) is type(expected) and actual == expected
    if _is_finite_number(actual) and _is_finite_number(expected):
        return math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-9)
    return False


def validate_analytics_proposal(
    proposal: dict[str, Any],
    verified_facts: dict[str, Any],
    expected_fields: tuple[tuple[str, str], ...],
    *,
    affirmative_cause_evidence: bool = False,
) -> dict[str, Any]:
    """Validate a flat analytics answer proposal against verified facts and provenance."""
    _need(type(proposal) is dict, "OBJECT_REQUIRED")
    _need(type(verified_facts) is dict, "FACTS_INVALID")
    _need(type(expected_fields) is tuple and 0 < len(expected_fields) <= 16, "EXPECTED_FIELDS_INVALID")
    _need(type(affirmative_cause_evidence) is bool, "INVALID_PROVENANCE_FLAG")

    field_types: dict[str, str] = {}
    for field, kind in expected_fields:
        _need(
            type(field) is str and 0 < len(field) <= 64 and field not in field_types and kind in ALLOWED_FIELD_TYPES,
            "EXPECTED_FIELDS_INVALID",
        )
        field_types[field] = kind

    _need(set(proposal.keys()) == set(field_types.keys()), "UNEXPECTED_OR_MISSING_FIELDS")

    for field, kind in field_types.items():
        value = proposal[field]
        _need(_type_matches(value, kind), "FIELD_TYPE_MISMATCH")
        if field == "cause" and not affirmative_cause_evidence and value is not None:
            raise ProposalGuardError("UNSUPPORTED_CAUSAL_CLAIM")
        if field in verified_facts:
            _need(_facts_equal(value, verified_facts[field]), "UNVERIFIED_FACT_MISMATCH")

    return dict(proposal)


def validate_plan_proposal(
    proposal: dict[str, Any],
    schema_kinds: dict[str, str],
    *,
    category_domains: dict[str, tuple[str, ...] | list[str]] | None = None,
    allowed_aggregations: set[str] | None = None,
) -> dict[str, Any]:
    """Validate a typed analytical plan proposal with exact case-sensitive binding."""
    _need(type(proposal) is dict, "OBJECT_REQUIRED")
    _need(type(schema_kinds) is dict and len(schema_kinds) > 0, "SCHEMA_INVALID")

    operation = proposal.get("operation")
    _need(type(operation) is str and operation in ALLOWED_PLAN_OPERATIONS, "INVALID_OPERATION")

    req_keys = {"operation", *ALLOWED_PLAN_OPERATIONS[operation]}
    _need(set(proposal.keys()) == req_keys, "UNEXPECTED_OR_MISSING_FIELDS")

    for key, val in proposal.items():
        _need(type(val) is str and 0 < len(val) <= MAX_LABEL_CHARS, "INVALID_PLAN_VALUE")

    if operation == "rate":
        # Check explicit denominator scope first so invented denominators fail unambiguously.
        _need(proposal["denominator"] in ALLOWED_DENOMINATORS, "INVALID_DENOMINATOR")

    for col_key in ("measure", "filter_column", "group_by"):
        if col_key in proposal:
            _need(proposal[col_key] in schema_kinds, "UNKNOWN_OR_CASE_MISMATCH_COLUMN")

    if operation == "median":
        if allowed_aggregations is not None:
            _need("median" in allowed_aggregations, "AGGREGATION_NOT_ALLOWED")
        _need(schema_kinds[proposal["measure"]] == "numeric", "NON_NUMERIC_MEASURE")
        _need(proposal["measure"] != proposal["filter_column"], "INVALID_COLUMN_PAIR")
        if category_domains is not None and proposal["filter_column"] in category_domains:
            _need(proposal["filter_value"] in category_domains[proposal["filter_column"]], "CATEGORY_LITERAL_MISMATCH")
    elif operation == "grouped_missingness":
        _need(proposal["measure"] != proposal["group_by"], "INVALID_COLUMN_PAIR")
    elif operation == "rate":
        _need(schema_kinds[proposal["measure"]] == "categorical", "NON_CATEGORICAL_RATE_MEASURE")
        if category_domains is not None and proposal["measure"] in category_domains:
            _need(proposal["value"] in category_domains[proposal["measure"]], "CATEGORY_LITERAL_MISMATCH")

    return dict(proposal)


def build_plan_response_format(
    schema_kinds: dict[str, str],
    category_domains: dict[str, tuple[str, ...] | list[str]] | None = None,
    *,
    name: str = "analytical_plan",
) -> dict[str, Any]:
    """Build a product-general JSON schema derived strictly from runtime schema and domains."""
    _need(type(schema_kinds) is dict and len(schema_kinds) > 0, "SCHEMA_INVALID")
    _need(type(name) is str and 0 < len(name) <= 64, "INVALID_SCHEMA_NAME")

    all_cols = list(schema_kinds.keys())
    num_cols = [col for col, kind in schema_kinds.items() if kind == "numeric"]
    cat_cols = [col for col, kind in schema_kinds.items() if kind == "categorical"]
    for col, kind in schema_kinds.items():
        _need(type(col) is str and 0 < len(col) <= MAX_LABEL_CHARS and kind in ("numeric", "categorical"), "SCHEMA_INVALID")

    def _literal_schema(col: str) -> dict[str, Any]:
        if category_domains is not None and col in category_domains:
            vals = list(category_domains[col])
            if vals:
                return {"type": "string", "enum": vals}
        return {"type": "string", "minLength": 1, "maxLength": MAX_LABEL_CHARS}

    variants: list[dict[str, Any]] = []

    if num_cols and cat_cols:
        for cat in cat_cols:
            variants.append(
                {
                    "type": "object",
                    "properties": {
                        "operation": {"type": "string", "enum": ["median"]},
                        "measure": {"type": "string", "enum": num_cols},
                        "filter_column": {"type": "string", "enum": [cat]},
                        "filter_value": _literal_schema(cat),
                    },
                    "required": ["operation", "measure", "filter_column", "filter_value"],
                    "additionalProperties": False,
                }
            )

    variants.append(
        {
            "type": "object",
            "properties": {
                "operation": {"type": "string", "enum": ["grouped_missingness"]},
                "measure": {"type": "string", "enum": all_cols},
                "group_by": {"type": "string", "enum": cat_cols if cat_cols else all_cols},
            },
            "required": ["operation", "measure", "group_by"],
            "additionalProperties": False,
        }
    )

    for cat in cat_cols:
        variants.append(
            {
                "type": "object",
                "properties": {
                    "operation": {"type": "string", "enum": ["rate"]},
                    "measure": {"type": "string", "enum": [cat]},
                    "value": _literal_schema(cat),
                    "denominator": {"type": "string", "enum": list(ALLOWED_DENOMINATORS)},
                },
                "required": ["operation", "measure", "value", "denominator"],
                "additionalProperties": False,
            }
        )

    return {
        "type": "json_schema",
        "json_schema": {
            "name": name,
            "strict": True,
            "schema": {"anyOf": variants},
        },
    }


def route_or_guard(objective: str, frame: Any) -> dict[str, Any]:
    """Use the deterministic zero-call path when supported; never silently guess."""
    try:
        from . import autonomous_analysis
    except ImportError:
        import autonomous_analysis

    try:
        plan = autonomous_analysis.compile_objective(objective, frame)
    except autonomous_analysis.Refused as exc:
        return {
            "route": "model_proposal_required",
            "model_calls": 0,
            "reason": str(exc),
        }
    return {
        "route": "deterministic",
        "model_calls": 0,
        "kind": plan.kind,
        "step_count": len(plan.steps),
        "plan": plan,
    }
