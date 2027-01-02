"""P7.3 expanded governed read-only AI tool registry.

Bridges existing verified analytical and adaptive-reasoning functions under one
strictly allowlisted, typed, read-only registry. Rejects write/mutation verbs,
prompt/code/SQL injections, stale dataset versions, and raw-row outputs fail-closed.
"""
from __future__ import annotations

import re
from typing import Any

import pandas as pd

try:
    from . import (
        adaptive_reasoning,
        ai_cache,
        ai_context_manager,
        analytics,
        autonomous_analysis as aa,
        explore_filters,
        quality,
        target_timing_review,
    )
except ImportError:
    import adaptive_reasoning
    import ai_cache
    import ai_context_manager
    import analytics
    import autonomous_analysis as aa
    import explore_filters
    import quality
    import target_timing_review

ALLOWED_TOOLS: dict[str, dict[str, Any]] = {
    "overview": {
        "description": "Dataset dimensions, missing cells, exact duplicates, and column types.",
        "params": {},
        "read_only": True,
    },
    "compare": {
        "description": "Median numeric comparison grouped by a categorical column.",
        "params": {"x": "categorical column", "y": "numeric column"},
        "read_only": True,
    },
    "missingness": {
        "description": "Missing-value count, percentage, and observed group diagnostics for one column.",
        "params": {"column": "existing column"},
        "read_only": True,
    },
    "distribution": {
        "description": "Summary statistics and IQR outlier counts for one numeric column.",
        "params": {"column": "numeric column"},
        "read_only": True,
    },
    "correlation": {
        "description": "Pairwise numeric correlation matrix (pearson or spearman).",
        "params": {"method": "optional 'pearson' | 'spearman'"},
        "read_only": True,
    },
    "grouped_rate": {
        "description": "Positive label rate per group using explicit denominator ('all_rows' or 'labelled').",
        "params": {"measure": "column", "group_by": "column", "label": "observed value", "denominator": "optional 'all_rows' | 'labelled'"},
        "read_only": True,
    },
    "sentinel_review": {
        "description": "Hypothesis-only co-occurrence review for a potential sentinel token against a label.",
        "params": {"measure": "column", "group_by": "column", "token": "str|int|float", "label": "observed value"},
        "read_only": True,
    },
    "prediction_timing_review": {
        "description": "Advisory prediction-timing and header-name leakage review for a candidate target.",
        "params": {"target": "column", "prediction_moment": "optional text", "label_source": "optional text"},
        "read_only": True,
    },
    "recommended_charts": {
        "description": "Bounded list of deterministic recommended exploratory charts.",
        "params": {"limit": "optional int 1..8"},
        "read_only": True,
    },
}

_FORBIDDEN_MUTATION_NAMES = frozenset((
    "drop",
    "delete",
    "impute",
    "modify",
    "update",
    "insert",
    "alter",
    "sql",
    "exec",
    "eval",
    "python",
    "shell",
    "commit",
    "apply",
    "train",
    "select_model",
    "write",
    "overwrite",
    "clean",
    "remove",
))

_INJECTION_RE = re.compile(
    r"(?:"
    r"ignore\s+previous\s+instructions"
    r"|system\s+prompt"
    r"|;\s*(?:drop|delete|update|insert|alter)\b"
    r"|__import__"
    r"|os\.system"
    r"|subprocess"
    r"|<script"
    r"|\x00"
    r")",
    re.I,
)


class GovernedToolError(ValueError):
    """Domain error for governed read-only tool validation and refusal."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def list_tools() -> list[dict[str, Any]]:
    """Return metadata for all allowlisted read-only analytical tools."""
    return [
        {"name": name, **spec}
        for name, spec in sorted(ALLOWED_TOOLS.items())
    ]


def _scan_strings_for_injection(value: Any) -> None:
    if isinstance(value, str):
        if _INJECTION_RE.search(value):
            raise GovernedToolError("Unsafe or injected tool parameter blocked", status=403)
    elif isinstance(value, dict):
        for k, v in value.items():
            _scan_strings_for_injection(str(k))
            _scan_strings_for_injection(v)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _scan_strings_for_injection(item)


def _check_tool_name(tool: str) -> str:
    if not isinstance(tool, str) or not tool.strip():
        raise GovernedToolError("Tool name must be a non-empty string", status=422)
    name = tool.strip().lower()
    if name in _FORBIDDEN_MUTATION_NAMES or any(
        tok in name for tok in ("drop", "delete", "impute", "modify", "update", "insert", "alter", "sql", "exec", "eval", "python", "shell", "commit", "overwrite", "write")
    ):
        raise GovernedToolError(f"Mutating or code-execution tool '{tool}' is forbidden", status=403)
    if name not in ALLOWED_TOOLS:
        raise GovernedToolError(f"Tool '{tool}' is not in the governed read-only registry", status=403)
    return name


def _require_col(df: pd.DataFrame, value: Any, label: str) -> str:
    if not isinstance(value, str) or value not in df.columns or len(value) > 200:
        raise GovernedToolError(f"Invalid or missing {label} column", status=422)
    return value


def execute_tool(
    project_id: str,
    tool: str,
    params: dict[str, Any] | None = None,
    *,
    expected_version: int | None = None,
) -> dict[str, Any]:
    """Execute one allowlisted read-only tool with strict governance & version guards."""
    name = _check_tool_name(tool)
    raw_params = {} if params is None else params
    if not isinstance(raw_params, dict):
        raise GovernedToolError("Tool parameters must be an object", status=422)
    _scan_strings_for_injection(raw_params)

    try:
        df, version = quality.current_data(project_id)
    except quality.QualityError as exc:
        raise GovernedToolError(str(exc), status=exc.status) from exc

    if expected_version is not None and int(expected_version) != int(version):
        raise GovernedToolError(
            "Dataset version changed; refresh before running governed tool", status=409
        )

    normalized: dict[str, Any] = {}
    if name == "overview":
        result = analytics.investigate(df, version, "overview")
    elif name == "compare":
        x = _require_col(df, raw_params.get("x"), "x")
        y = _require_col(df, raw_params.get("y"), "y")
        if x == y:
            raise GovernedToolError("Comparison columns must differ", status=422)
        if not pd.api.types.is_numeric_dtype(df[y]) or pd.api.types.is_bool_dtype(df[y]):
            raise GovernedToolError("Comparison metric y must be numeric", status=422)
        normalized = {"x": x, "y": y, "aggregation": "median"}
        result = analytics.chart(df, version, x, y, "bar", "median")
    elif name == "missingness":
        col = _require_col(df, raw_params.get("column"), "column")
        normalized = {"column": col}
        result = analytics.missingness_diagnostics(df, version, col)
    elif name == "distribution":
        col = _require_col(df, raw_params.get("column"), "column")
        if not pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col]):
            raise GovernedToolError("Distribution requires a numeric column", status=422)
        normalized = {"column": col}
        result = analytics.investigate(df, version, "numeric_distribution", col)
    elif name == "correlation":
        method = str(raw_params.get("method") or "pearson").lower()
        if method not in ("pearson", "spearman"):
            raise GovernedToolError("Correlation method must be 'pearson' or 'spearman'", status=422)
        normalized = {"method": method}
        result = analytics.correlation(df, version, method)
    elif name == "grouped_rate":
        measure = _require_col(df, raw_params.get("measure"), "measure")
        group_by = _require_col(df, raw_params.get("group_by"), "group_by")
        if measure == group_by:
            raise GovernedToolError("measure and group_by must differ", status=422)
        if df[group_by].nunique(dropna=True) > explore_filters.MAX_CATEGORIES:
            raise GovernedToolError("group_by exceeds supported category limit", status=422)
        label = raw_params.get("label")
        if not isinstance(label, str) or not label or '"' in label:
            raise GovernedToolError("label must be a non-empty string without quotes", status=422)
        denom = str(raw_params.get("denominator") or "all_rows")
        if denom not in ("all_rows", "labelled"):
            raise GovernedToolError("denominator must be 'all_rows' or 'labelled'", status=422)
        normalized = {
            "measure": measure,
            "group_by": group_by,
            "label": label,
            "denominator": denom,
        }
        step = aa.Step("grouped_rate", "", measure, group_by, label, denom)
        result = adaptive_reasoning.grouped_rate(df, step)
    elif name == "sentinel_review":
        measure = _require_col(df, raw_params.get("measure"), "measure")
        group_by = _require_col(df, raw_params.get("group_by"), "group_by")
        if measure == group_by:
            raise GovernedToolError("measure and group_by must differ", status=422)
        token = raw_params.get("token")
        if isinstance(token, bool) or not isinstance(token, (str, int, float)):
            raise GovernedToolError("token must be a string, int, or float", status=422)
        label = raw_params.get("label")
        if not isinstance(label, str) or not label or '"' in label:
            raise GovernedToolError("label must be a non-empty string without quotes", status=422)
        normalized = {"measure": measure, "group_by": group_by, "token": token, "label": label}
        step = adaptive_reasoning.SentinelStep(
            "sentinel_review", "", measure, group_by, label, token=token
        )
        result = adaptive_reasoning.execute(df, aa.Scope(project_id, version), step)["facts"]
    elif name == "prediction_timing_review":
        target = _require_col(df, raw_params.get("target"), "target")
        moment = raw_params.get("prediction_moment")
        source = raw_params.get("label_source")
        context = None
        if moment is not None or source is not None:
            context = {
                "prediction_moment": str(moment or "")[:200],
                "label_source": str(source or "")[:200],
            }
        normalized = {"target": target, "context": context}
        result = target_timing_review.review_prediction_context(df.columns, target, context)
    else:  # recommended_charts
        raw_limit = raw_params.get("limit", 4)
        if type(raw_limit) is not int or not (1 <= raw_limit <= 8):
            raise GovernedToolError("limit must be an integer between 1 and 8", status=422)
        normalized = {"limit": raw_limit}
        recs = analytics.recommended_charts(df, version).get("recommendations", [])
        result = {"recommendations": recs[:raw_limit]}

    ai_context_manager.assert_no_raw_rows(result, f"tool:{name}")
    return {
        "tool": name,
        "dataset_version": int(version),
        "read_only": True,
        "params": normalized,
        "result": result,
        "result_sha256": ai_cache.canonical_sha256(result),
    }
