"""P7.1 central AI Intelligence Orchestrator facade.

Unifies context construction, ranking/budget compaction, evidence-keyed SQLite
caching, and delegation to verified existing PilotODIN engines (verified_answers,
analytics, ai_context, ai_provider, resource_policy). Does not add a competing
planner or bypass any existing consent, privacy, offline, or heavy-lane boundary.
"""
from __future__ import annotations

import os
from typing import Any, Callable

try:
    from . import (
        ai_cache,
        ai_context,
        ai_context_manager,
        ai_provider,
        analytics,
        bundled_inference,
        resource_policy,
        verified_answers,
    )
except ImportError:
    import ai_cache
    import ai_context
    import ai_context_manager
    import ai_provider
    import analytics
    import bundled_inference
    import resource_policy
    import verified_answers

PROMPT_VERSION = ai_cache.PROMPT_VERSION


def init() -> None:
    """Initialize additive P7 orchestrator persistence (evidence-keyed AI cache)."""
    ai_cache.init()


def _effective_route(
    cfg: dict[str, Any],
    *,
    task: str,
    selected_provider: str | None,
    deep: bool,
    cloud_intent: bool,
) -> tuple[str, str, bool]:
    """Return (model_id, context_profile, is_cloud_dispatch)."""
    resolved = ai_provider._resolve_provider(cfg, task, selected_provider)
    if resolved == "local":
        return "tier0:local_rules", "deterministic", False
    if resolved in ai_provider.PROVIDERS:
        if cloud_intent is True:
            tier = "deep" if deep else "routine"
            return f"cloud:{resolved}:{tier}", "cloud", True
        return "tier0:local_rules", "deterministic", False
    if resolved != "ollama" and cfg.get("intelligence_mode") == "cloud":
        return "tier0:local_rules", "deterministic", False
    if not cfg.get("local_model_enabled", True):
        return "tier0:local_rules", "deterministic", False
    if os.environ.get("PILOTODIN_DESKTOP_SESSION"):
        return f"local:bundled:{bundled_inference.MODEL_ALIAS}", "local_bundled", False
    model_name = str(cfg.get("local_model") or "qwen3:1.7b")
    return f"local:ollama:{model_name}", "ollama", False


def run_insight(
    *,
    project_id: str,
    task: str,
    question: str,
    working_data: tuple,
    target: str | None = None,
    experiment_id: str | None = None,
    prediction: dict[str, Any] | None = None,
    deep: bool = False,
    selected_provider: str | None = None,
    continuation_text: str | None = None,
    cloud_intent: bool = False,
    consent_revision: int | None = None,
    local_follow_up: dict[str, Any] | None = None,
    still_current: Callable[[], bool] = lambda: True,
    use_cache: bool = True,
    prompt_version: str = PROMPT_VERSION,
) -> dict[str, Any]:
    """Execute one bounded, cached, privacy-checked AI insight request."""
    df, version, _ = working_data
    effective_consent_rev = int(consent_revision or 0)

    # Explicit Tier 0 verified-answers route (assistant + selected_provider='local').
    if task == "assistant" and selected_provider == "local":
        previous = (
            verified_answers.FollowUp(**local_follow_up)
            if local_follow_up and not continuation_text
            else None
        )
        ctx_sha = ai_cache.canonical_sha256({
            "task": task,
            "question": question,
            "dataset_version": int(version),
            "mode": "verified_answers",
        })
        can_cache = bool(use_cache and previous is None and not continuation_text)
        if can_cache:
            cached = ai_cache.get(
                project_id=project_id,
                dataset_version=version,
                context_sha256=ctx_sha,
                task=task,
                model_id="tier0:verified_answers",
                prompt_version=prompt_version,
                consent_revision=0,
            )
            if cached is not None:
                return {
                    **cached,
                    "context_sha256": ctx_sha,
                    "prompt_version": prompt_version,
                    "estimated_tokens": ai_context_manager.estimate_tokens(question),
                    "context_compacted": False,
                    "omitted_context_items": {},
                }
        verified = verified_answers.answer(df, version, project_id, question, previous)
        response_obj = {
            **ai_provider.local_rules_result(
                verified["answer"], reason="Verified local analytics selected"
            ),
            **verified,
            "dataset_version": version,
            "privacy": "summary_only_no_rows",
            "scope": task,
            "investigation": None,
            "investigation_steps": [],
            "limitations": "Facts describe the current working dataset or saved experiment evidence.",
            "cache_hit": False,
            "context_sha256": ctx_sha,
            "prompt_version": prompt_version,
            "estimated_tokens": ai_context_manager.estimate_tokens(question),
            "context_compacted": False,
            "omitted_context_items": {},
        }
        if can_cache and verified.get("analysis") is not None and still_current():
            ai_cache.put(
                project_id=project_id,
                dataset_version=version,
                context_sha256=ctx_sha,
                task=task,
                model_id="tier0:verified_answers",
                payload=response_obj,
                source=str(response_obj.get("source") or "local_computed_rules"),
                verified=True,
                prompt_version=prompt_version,
                consent_revision=0,
            )
        return response_obj

    base_context = ai_context.build(
        project_id,
        task,
        question,
        target,
        experiment_id,
        prediction,
        working_data=working_data,
    )
    local = (
        analytics.answer(df, version, question[:350])["answer"]
        if task == "assistant"
        else ai_context.local_advice(base_context, task)
    )
    plan = (
        None
        if continuation_text
        else analytics.plan_investigation(df, version, question, task)
    )
    if plan:
        base_context["verified_investigation"] = plan["safe_context"]
        local = (
            f"Inspected {plan['local_report']['missing_rows']} missing values in {plan['column']}. "
            "Compared the available numeric and categorical groups; see the verified investigation below. "
            "No treatment has been applied. Observed associations do not prove the missingness mechanism."
        )

    cfg = ai_provider._read_config()
    model_id, profile, is_cloud = _effective_route(
        cfg,
        task=task,
        selected_provider=selected_provider,
        deep=bool(deep),
        cloud_intent=bool(cloud_intent),
    )
    managed = ai_context_manager.assemble(
        base_context,
        task=task,
        question=question,
        target_profile=profile,
        cloud=is_cloud,
        continuation_text=continuation_text,
    )
    cache_context_sha = ai_cache.canonical_sha256({
        "context_sha256": managed.context_sha256,
        "task": task,
        "question": question,
        "deep": bool(deep),
        "selected_provider": selected_provider,
        "cloud_intent": bool(cloud_intent),
        "plan_present": bool(plan),
    })
    cache_consent_rev = effective_consent_rev if is_cloud else 0
    can_cache = bool(
        use_cache
        and not continuation_text
        and (not is_cloud or ai_provider.cloud_consent_current(consent_revision))
    )

    if can_cache:
        cached = ai_cache.get(
            project_id=project_id,
            dataset_version=version,
            context_sha256=cache_context_sha,
            task=task,
            model_id=model_id,
            prompt_version=prompt_version,
            consent_revision=cache_consent_rev,
        )
        if cached is not None:
            return {
                **cached,
                "context_sha256": managed.context_sha256,
                "prompt_version": prompt_version,
                "estimated_tokens": managed.estimated_tokens,
                "context_compacted": managed.compacted,
                "omitted_context_items": managed.omitted_items,
            }

    result = ai_provider.respond(
        managed.context,
        task,
        question,
        local,
        deep,
        selected_provider,
        continuation_text,
        cloud_intent=cloud_intent,
        still_current=still_current,
        expected_revision=consent_revision,
    )
    if task == "assistant" and result.get("fallback") and plan is None and not continuation_text:
        verified = verified_answers.answer(df, version, project_id, question)
        if verified["analysis"] is not None:
            result = {
                **result,
                "answer": verified["answer"],
                "facts": verified["facts"],
                "analysis": verified["analysis"],
            }
    if task == "assistant" and selected_provider == "ollama":
        resource_policy.record_r03_event(
            "insight_result",
            source=result.get("source"),
            provider=result.get("provider"),
            fallback=result.get("fallback"),
            local_status=result.get("local_status"),
        )

    response_obj = {
        **result,
        "dataset_version": version,
        "privacy": "summary_only_no_rows",
        "scope": task,
        "investigation": plan["local_report"] if plan else None,
        "investigation_steps": plan["steps"] if plan else [],
        "limitations": "AI suggestions are advisory; verified local engines perform calculations and modifications.",
        "cache_hit": False,
        "context_sha256": managed.context_sha256,
        "prompt_version": prompt_version,
        "estimated_tokens": managed.estimated_tokens,
        "context_compacted": managed.compacted,
        "omitted_context_items": managed.omitted_items,
    }
    if (
        can_cache
        and still_current()
        and (not is_cloud or ai_provider.cloud_consent_current(consent_revision))
    ):
        ai_cache.put(
            project_id=project_id,
            dataset_version=version,
            context_sha256=cache_context_sha,
            task=task,
            model_id=model_id,
            payload=response_obj,
            source=str(response_obj.get("source") or ""),
            verified=True,
            prompt_version=prompt_version,
            consent_revision=cache_consent_rev,
        )
    return response_obj
