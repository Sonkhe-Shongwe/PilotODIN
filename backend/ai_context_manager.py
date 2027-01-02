"""P7.1 token-aware, task-scoped, aggregate-only context management.

Ranks schema columns and analytical findings by relevance to the user's question
and active task, enforces strict byte and estimated-token budgets for the active
model profile, records every omitted item explicitly, refuses silent truncation of
objectives/qualifiers, and rejects raw-row or local-path keys fail-closed.
"""
from __future__ import annotations

import copy
import json
import math
import re
from dataclasses import dataclass
from typing import Any

try:
    from . import ai_cache
except ImportError:
    import ai_cache

BUDGETS: dict[str, tuple[int, int]] = {
    "local_bundled": (9000, 2200),
    "ollama": (9000, 2200),
    "cloud": (11000, 3000),
    "deterministic": (32000, 8000),
}

FORBIDDEN_RAW_KEYS = frozenset((
    "raw_rows",
    "rows_data",
    "records",
    "sample_rows",
    "samples",
    "evaluation_rows",
    "dataset_path",
    "file_path",
    "source_path",
))


class ContextBudgetExceeded(ValueError):
    """Raised when required envelope/question cannot fit within the model budget."""


class RawRowLeakError(ValueError):
    """Raised when a forbidden raw-row or local-path key enters model context."""


@dataclass(frozen=True)
class ManagedContext:
    context: dict[str, Any]
    prompt_json: str
    context_sha256: str
    estimated_tokens: int
    byte_length: int
    compacted: bool
    omitted_items: dict[str, int]
    ranked_columns: list[str]
    profile: str


def estimate_tokens(text: str) -> int:
    """Conservative UTF-8 token estimator shared across local and cloud profiles."""
    if not text:
        return 0
    return max(1, math.ceil(len(text.encode("utf-8")) / 3.5))


def _encode(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=str)


def _byte_len(text: str) -> int:
    return len(text.encode("utf-8"))


def assert_no_raw_rows(obj: Any, _path: str = "root") -> None:
    """Fail closed if any forbidden raw-row or local-path key appears in context."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key) in FORBIDDEN_RAW_KEYS:
                raise RawRowLeakError(f"Forbidden raw-data key '{key}' blocked at {_path}")
            assert_no_raw_rows(value, f"{_path}.{key}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            assert_no_raw_rows(item, f"{_path}[{idx}]")


def _question_tokens(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9_]+", (text or "").lower()) if len(tok) >= 2}


def _name_score(
    name: str,
    *,
    question_lower: str,
    q_tokens: set[str],
    target_names: set[str],
) -> int:
    if not name:
        return 0
    low = name.lower()
    score = 0
    if low in target_names:
        score += 80
    if len(low) >= 2 and re.search(rf"(?<![a-z0-9_]){re.escape(low)}(?![a-z0-9_])", question_lower):
        score += 100
    elif len(low) >= 3 and low in question_lower:
        score += 60
    else:
        name_toks = {tok for tok in re.findall(r"[a-z0-9_]+", low) if len(tok) >= 2}
        if name_toks and (name_toks & q_tokens):
            score += 20 * len(name_toks & q_tokens)
    return score


def rank_context(
    context: dict[str, Any],
    *,
    task: str,
    question: str,
) -> tuple[dict[str, Any], list[str]]:
    """Return a deep copy of context with collections ranked by task/question relevance."""
    ranked = copy.deepcopy(context)
    q_lower = (question or "").lower()
    q_tokens = _question_tokens(question)
    target_names: set[str] = set()
    if isinstance(ranked.get("target"), str) and ranked["target"]:
        target_names.add(ranked["target"].lower())
    exp = ranked.get("experiment")
    if isinstance(exp, dict) and isinstance(exp.get("target"), str) and exp["target"]:
        target_names.add(exp["target"].lower())

    skew_cols = {
        str(p.get("column", "")).lower()
        for p in (ranked.get("computed_patterns") or [])
        if isinstance(p, dict)
    }
    risk_cols = {
        str(f.get("column", "")).lower()
        for f in (ranked.get("feature_screening") or [])
        if isinstance(f, dict) and f.get("risk") != "low"
    }

    cols = ranked.get("columns")
    ranked_col_names: list[str] = []
    if isinstance(cols, list) and cols:
        scored_cols = []
        for idx, col in enumerate(cols):
            name = str(col.get("name", "")) if isinstance(col, dict) else ""
            sc = _name_score(name, question_lower=q_lower, q_tokens=q_tokens, target_names=target_names)
            if isinstance(col, dict):
                missing_pct = float(col.get("missing_pct") or 0.0)
                if task in ("quality", "understand", "overview") and missing_pct > 0:
                    sc += 15 + min(15, int(missing_pct))
                if task in ("explore", "assistant", "overview") and name.lower() in skew_cols:
                    sc += 15
                if task in ("prepare", "model", "evaluate") and name.lower() in risk_cols:
                    sc += 18
                if task == "explore" and col.get("kind") == "numeric":
                    sc += 4
            scored_cols.append((-sc, idx, col))
        scored_cols.sort(key=lambda t: (t[0], t[1]))
        ranked["columns"] = [t[2] for t in scored_cols]
        ranked_col_names = [str(c.get("name", "")) for c in ranked["columns"] if isinstance(c, dict)]

    findings = ranked.get("quality_findings")
    if isinstance(findings, list) and findings:
        sev_weight = {"high": 30, "warning": 20, "medium": 15, "low": 5, "information": 0}
        scored_f = []
        for idx, item in enumerate(findings):
            cname = str(item.get("column") or "") if isinstance(item, dict) else ""
            sc = _name_score(cname, question_lower=q_lower, q_tokens=q_tokens, target_names=target_names)
            if isinstance(item, dict):
                sc += sev_weight.get(str(item.get("severity") or "").lower(), 0)
                if item.get("decision") == "pending":
                    sc += 12
                sc += min(10, int((item.get("affected_rows") or 0) > 0) * 5)
            scored_f.append((-sc, idx, item))
        scored_f.sort(key=lambda t: (t[0], t[1]))
        ranked["quality_findings"] = [t[2] for t in scored_f]

    patterns = ranked.get("computed_patterns")
    if isinstance(patterns, list) and patterns:
        scored_p = []
        for idx, item in enumerate(patterns):
            cname = str(item.get("column") or "") if isinstance(item, dict) else ""
            sc = _name_score(cname, question_lower=q_lower, q_tokens=q_tokens, target_names=target_names)
            scored_p.append((-sc, idx, item))
        scored_p.sort(key=lambda t: (t[0], t[1]))
        ranked["computed_patterns"] = [t[2] for t in scored_p]

    screening = ranked.get("feature_screening")
    if isinstance(screening, list) and screening:
        risk_weight = {"high": 30, "medium": 15, "review": 15, "low": 0}
        scored_s = []
        for idx, item in enumerate(screening):
            cname = str(item.get("column") or "") if isinstance(item, dict) else ""
            sc = _name_score(cname, question_lower=q_lower, q_tokens=q_tokens, target_names=target_names)
            if isinstance(item, dict):
                sc += risk_weight.get(str(item.get("risk") or "").lower(), 0)
            scored_s.append((-sc, idx, item))
        scored_s.sort(key=lambda t: (t[0], t[1]))
        ranked["feature_screening"] = [t[2] for t in scored_s]

    return ranked, ranked_col_names


def _within_budget(text: str, max_bytes: int, max_tokens: int) -> bool:
    return _byte_len(text) <= max_bytes and estimate_tokens(text) <= max_tokens


def assemble(
    context: dict[str, Any],
    *,
    task: str,
    question: str,
    target_profile: str = "local_bundled",
    cloud: bool = False,
    continuation_text: str | None = None,
    memory_digest: dict[str, Any] | None = None,
    max_bytes_override: int | None = None,
    max_tokens_override: int | None = None,
) -> ManagedContext:
    """Rank, privacy-check, and compact context strictly within byte and token budgets.

    Never silently truncates the user's question/objective or required dataset envelope.
    """
    if not isinstance(context, dict):
        raise ValueError("Context must be a dictionary")
    assert_no_raw_rows(context)
    if memory_digest is not None:
        assert_no_raw_rows(memory_digest, "memory_digest")

    profile = target_profile if target_profile in BUDGETS else "local_bundled"
    base_bytes, base_tokens = BUDGETS[profile]
    max_bytes = max_bytes_override if max_bytes_override is not None else base_bytes
    max_tokens = max_tokens_override if max_tokens_override is not None else base_tokens

    working, ranked_columns = rank_context(context, task=task, question=question)
    if cloud:
        working.pop("prediction", None)
    if memory_digest is not None:
        working["memory_digest"] = copy.deepcopy(memory_digest)

    envelope_obj: dict[str, Any] = {
        "task": task,
        "question": question,
        "evidence": working,
    }
    if continuation_text:
        envelope_obj["previous_answer_tail"] = continuation_text

    full_json = _encode(envelope_obj)
    context_sha = ai_cache.canonical_sha256({
        "task": task,
        "question": question,
        "cloud": bool(cloud),
        "continuation_text": continuation_text,
        "context": working,
    })

    if _within_budget(full_json, max_bytes, max_tokens):
        return ManagedContext(
            context=working,
            prompt_json=full_json,
            context_sha256=context_sha,
            estimated_tokens=estimate_tokens(full_json),
            byte_length=_byte_len(full_json),
            compacted=False,
            omitted_items={},
            ranked_columns=ranked_columns,
            profile=profile,
        )

    # Locate optional list collections that can be compacted cleanly by whole item.
    collection_specs: list[tuple[dict[str, Any], str, str, list[Any]]] = []

    def _register(parent: Any, key: str, label: str) -> None:
        if isinstance(parent, dict) and isinstance(parent.get(key), list) and parent[key]:
            collection_specs.append((parent, key, label, list(parent[key])))
            parent[key] = []

    exp = working.get("experiment")
    inv = working.get("verified_investigation")
    _register(working, "columns", "columns")
    _register(working, "quality_findings", "quality_findings")
    _register(working, "computed_patterns", "computed_patterns")
    _register(working, "feature_screening", "feature_screening")
    _register(exp, "comparison", "experiment.comparison")
    _register(inv, "numeric_comparisons", "verified_investigation.numeric_comparisons")
    _register(inv, "categorical_group_counts", "verified_investigation.categorical_group_counts")

    omitted = {label: len(items) for _, _, label, items in collection_specs}
    if omitted:
        envelope_obj["omitted_context_items"] = dict(omitted)

    # Verify the mandatory core envelope (incl. full untruncated question) fits.
    if not _within_budget(_encode(envelope_obj), max_bytes, max_tokens):
        # Retry once with continuation history dropped, never dropping the question itself.
        if continuation_text and "previous_answer_tail" in envelope_obj:
            envelope_obj.pop("previous_answer_tail", None)
            omitted["previous_answer_tail"] = 1
            envelope_obj["omitted_context_items"] = dict(omitted)
        if not _within_budget(_encode(envelope_obj), max_bytes, max_tokens):
            raise ContextBudgetExceeded(
                "Question and required dataset envelope exceed the active model context budget; "
                "shorten the question or narrow the scope."
            )

    # Priority order: preserve top-ranked columns & findings first across sections.
    max_len = max((len(items) for _, _, _, items in collection_specs), default=0)
    for idx in range(max_len):
        for parent, key, label, items in collection_specs:
            if idx >= len(items):
                continue
            parent[key].append(items[idx])
            omitted[label] -= 1
            active_omitted = {k: v for k, v in omitted.items() if v > 0}
            if active_omitted:
                envelope_obj["omitted_context_items"] = active_omitted
            else:
                envelope_obj.pop("omitted_context_items", None)
            candidate_json = _encode(envelope_obj)
            if not _within_budget(candidate_json, max_bytes, max_tokens):
                parent[key].pop()
                omitted[label] += 1

    final_omitted = {k: v for k, v in omitted.items() if v > 0}
    if final_omitted:
        envelope_obj["omitted_context_items"] = final_omitted
    else:
        envelope_obj.pop("omitted_context_items", None)
    final_json = _encode(envelope_obj)
    if not _within_budget(final_json, max_bytes, max_tokens):
        raise ContextBudgetExceeded(
            "Unable to compact context within active model budget without truncating required fields."
        )

    return ManagedContext(
        context=working,
        prompt_json=final_json,
        context_sha256=context_sha,
        estimated_tokens=estimate_tokens(final_json),
        byte_length=_byte_len(final_json),
        compacted=bool(final_omitted),
        omitted_items=final_omitted,
        ranked_columns=ranked_columns,
        profile=profile,
    )
