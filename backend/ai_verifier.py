"""P7.2 deterministic post-generation numeric and entity evidence verifier.

Extracts numeric claims and quoted/backticked entity references from LLM-generated
text and checks every claim against the supplied aggregate evidence bundle. Any
unsupported number or unknown entity causes fail-closed rejection so the caller
falls back to verified deterministic output.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9_])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?![A-Za-z0-9_])"
)
_LIST_PREFIX_RE = re.compile(r"^\s*\d{1,2}[.)]\s+", re.M)
_VERSION_TAG_RE = re.compile(r"\b(?:working\s+)?(?:version\s+\d+|v\d+)\b", re.I)
_MODEL_TAG_RE = re.compile(r"\bqwen3(?::\d+(?:\.\d+)?b)?\b|\bpilotodin-qwen3-1\.7b\b", re.I)
_QUOTED_ENTITY_RE = re.compile(r'"([^"\r\n]{2,80})"')
_BACKTICK_ENTITY_RE = re.compile(r"`([^`\r\n]{2,80})`")

_SAFE_TERMS = frozenset((
    "classification",
    "regression",
    "random",
    "time",
    "group",
    "macro f1",
    "f1_macro",
    "mae",
    "rmse",
    "r2",
    "roc_auc",
    "accuracy",
    "trim_whitespace",
    "median",
    "mean",
    "sum",
    "min",
    "max",
    "pearson",
    "spearman",
    "master_analyst",
    "master_scientist",
    "holdout",
    "local_computed_rules",
    "warning",
    "review",
))


@dataclass(frozen=True)
class VerificationResult:
    verified: bool
    checked_numbers: int
    unsupported_numbers: list[str]
    unsupported_entities: list[str]
    reason: str | None


def _add_number_variants(target: set[float], value: float, *, allow_ratio_pct: bool = False) -> None:
    if not math.isfinite(value):
        return
    target.add(value)
    target.add(abs(value))
    for digits in (0, 1, 2, 3, 4):
        target.add(round(value, digits))
        target.add(round(abs(value), digits))
    if allow_ratio_pct and 0.0 < abs(value) < 1.0:
        pct = value * 100.0
        target.add(pct)
        target.add(abs(pct))
        for digits in (0, 1, 2):
            target.add(round(pct, digits))
            target.add(round(abs(pct), digits))
    elif allow_ratio_pct and 1.0 < abs(value) <= 100.0:
        frac = value / 100.0
        target.add(frac)
        target.add(abs(frac))


def _collect_evidence_numbers(obj: Any, out: set[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, int):
        _add_number_variants(out, float(obj), allow_ratio_pct=False)
    elif isinstance(obj, float):
        _add_number_variants(out, obj, allow_ratio_pct=(0.0 < abs(obj) < 1.0 or 1.0 < abs(obj) <= 100.0))
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_evidence_numbers(v, out)
    elif isinstance(obj, (list, tuple, set)):
        for item in obj:
            _collect_evidence_numbers(item, out)


def _collect_known_entities(
    evidence: Any,
    extra_columns: set[str] | None = None,
) -> set[str]:
    known: set[str] = set()
    if extra_columns:
        for c in extra_columns:
            if isinstance(c, str) and c.strip():
                known.add(c.strip().lower())
    if not isinstance(evidence, dict):
        return known

    def _add(val: Any) -> None:
        if isinstance(val, str) and val.strip():
            known.add(val.strip().lower())

    for col in evidence.get("columns") or []:
        if isinstance(col, dict):
            _add(col.get("name"))
    for item in evidence.get("quality_findings") or []:
        if isinstance(item, dict):
            _add(item.get("column"))
    for item in evidence.get("computed_patterns") or []:
        if isinstance(item, dict):
            _add(item.get("column"))
    for item in evidence.get("feature_screening") or []:
        if isinstance(item, dict):
            _add(item.get("column"))
    for item in evidence.get("saved_charts") or []:
        if isinstance(item, dict):
            _add(item.get("x"))
            _add(item.get("y"))
            _add(item.get("title"))
    for key in ("target", "split_column", "selected_model", "primary_metric_key", "task", "split_strategy"):
        _add(evidence.get(key))

    ms = evidence.get("missingness_summary")
    if isinstance(ms, dict):
        _add(ms.get("column"))

    exp = evidence.get("experiment")
    if isinstance(exp, dict):
        _add(exp.get("target"))
        _add(exp.get("selected_model"))
        _add(exp.get("task"))
        for comp in exp.get("comparison") or []:
            if isinstance(comp, dict):
                _add(comp.get("key"))

    tp = evidence.get("training_plan")
    if isinstance(tp, dict):
        _add(tp.get("target"))
        _add(tp.get("split_column"))
        for feat in tp.get("excluded_features") or []:
            _add(feat)
        for model in tp.get("models") or []:
            _add(model)

    return known


def _strip_benign_markers(text: str) -> str:
    cleaned = _LIST_PREFIX_RE.sub("", text)
    cleaned = _VERSION_TAG_RE.sub("", cleaned)
    cleaned = _MODEL_TAG_RE.sub("", cleaned)
    return cleaned


def _number_supported(value: float, is_percent: bool, allowed: set[float]) -> bool:
    if not allowed:
        return False
    for ref in allowed:
        if 0.0 < abs(ref) <= 1.0 and not is_percent and 0.0 < abs(value) <= 1.0:
            tol = 0.015
        elif abs(ref) < 10.0:
            tol = 0.05
        else:
            tol = max(0.05, 0.015 * abs(ref))
        if abs(value - ref) <= tol:
            return True
    return False


def _looks_like_entity(token: str) -> bool:
    t = token.strip()
    if not t or len(t) > 80:
        return False
    if any(ch in t for ch in ".!?"):
        return False
    # Ignore multi-word prose quotes (5+ words) that are clearly not field names.
    if len(t.split()) >= 5:
        return False
    return True


def verify_response(
    text: str,
    evidence: dict[str, Any],
    *,
    known_columns: set[str] | None = None,
    allowed_numbers: set[float] | None = None,
) -> VerificationResult:
    """Verify every numeric claim and quoted/backticked entity against evidence."""
    if not isinstance(text, str) or not text.strip():
        return VerificationResult(
            verified=False,
            checked_numbers=0,
            unsupported_numbers=[],
            unsupported_entities=[],
            reason="Empty response cannot be verified",
        )

    allowed: set[float] = set()
    _collect_evidence_numbers(evidence, allowed)
    if allowed_numbers:
        for num in allowed_numbers:
            if isinstance(num, (int, float)) and not isinstance(num, bool):
                _add_number_variants(allowed, float(num))

    known_entities = _collect_known_entities(evidence, known_columns)
    cleaned = _strip_benign_markers(text)

    checked = 0
    unsupported_nums: list[str] = []
    seen_nums: set[str] = set()
    for match in _NUMBER_RE.finditer(cleaned):
        raw_tok = match.group(0)
        is_pct = raw_tok.endswith("%")
        numeric_str = raw_tok.rstrip("%").replace(",", "")
        try:
            val = float(numeric_str)
        except ValueError:
            continue
        if not math.isfinite(val):
            continue
        checked += 1
        if not _number_supported(val, is_pct, allowed):
            if raw_tok not in seen_nums:
                seen_nums.add(raw_tok)
                unsupported_nums.append(raw_tok)

    unsupported_ents: list[str] = []
    seen_ents: set[str] = set()
    if known_entities:
        for pat in (_QUOTED_ENTITY_RE, _BACKTICK_ENTITY_RE):
            for match in pat.finditer(text):
                ent = match.group(1).strip()
                if not _looks_like_entity(ent):
                    continue
                low = ent.lower()
                if low in _SAFE_TERMS or low in known_entities:
                    continue
                if ent not in seen_ents:
                    seen_ents.add(ent)
                    unsupported_ents.append(ent)

    if unsupported_nums or unsupported_ents:
        parts = []
        if unsupported_nums:
            parts.append(f"unsupported numbers: {', '.join(unsupported_nums[:6])}")
        if unsupported_ents:
            parts.append(f"unknown entities: {', '.join(unsupported_ents[:6])}")
        return VerificationResult(
            verified=False,
            checked_numbers=checked,
            unsupported_numbers=unsupported_nums,
            unsupported_entities=unsupported_ents,
            reason="; ".join(parts),
        )

    return VerificationResult(
        verified=True,
        checked_numbers=checked,
        unsupported_numbers=[],
        unsupported_entities=[],
        reason=None,
    )
