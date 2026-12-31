"""P7.1–P7.2 central AI Intelligence Orchestrator facade.

Unifies context construction, ranking/budget compaction, evidence-keyed SQLite
caching, automatic three-tier routing (Tier 0 deterministic -> Tier 1 local LLM
with idle unload tracking -> Tier 2 explicit opt-in cloud), post-generation
numeric/entity verification, and grounded Master report narration. Does not add
a competing planner or bypass consent, privacy, offline, or heavy-lane rules.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
from typing import Any, Callable

try:
    from . import (
        ai_cache,
        ai_context,
        ai_context_manager,
        ai_memory,
        ai_provider,
        ai_verifier,
        analytics,
        bundled_inference,
        resource_policy,
        verified_answers,
    )
except ImportError:
    import ai_cache
    import ai_context
    import ai_context_manager
    import ai_memory
    import ai_provider
    import ai_verifier
    import analytics
    import bundled_inference
    import resource_policy
    import verified_answers

PROMPT_VERSION = ai_cache.PROMPT_VERSION

_NARRATION_SYSTEM_PROMPT = (
    "You are PilotODIN's grounded report narrator. Rewrite the verified aggregate "
    "evidence into concise, factual plain-English paragraphs. Use ONLY numbers, "
    "percentages, column names, and model names present in the JSON evidence. "
    "Never invent values, causal claims, or raw rows. Keep under 3 short paragraphs."
)


class _IdleUnloadController:
    """Thread-safe idle unload timer tracking local LLM residency."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._loaded = False
        self._last_used_monotonic: float | None = None
        self._timeout_seconds = 120.0
        self._unload_count = 0
        self._timer: threading.Timer | None = None
        self._unload_hook: Callable[[], None] | None = None

    def configure(
        self,
        *,
        timeout_seconds: float | None = None,
        unload_hook: Callable[[], None] | None = None,
    ) -> None:
        with self._lock:
            if timeout_seconds is not None:
                self._timeout_seconds = max(0.01, float(timeout_seconds))
            if unload_hook is not None:
                self._unload_hook = unload_hook

    def _cancel_timer_locked(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _on_idle_timeout(self) -> None:
        self.unload_now()

    def mark_used(self) -> None:
        with self._lock:
            self._loaded = True
            self._last_used_monotonic = time.monotonic()
            self._cancel_timer_locked()
            timer = threading.Timer(self._timeout_seconds, self._on_idle_timeout)
            timer.daemon = True
            self._timer = timer
            timer.start()

    def unload_now(self) -> bool:
        hook: Callable[[], None] | None = None
        did_unload = False
        with self._lock:
            self._cancel_timer_locked()
            if self._loaded:
                self._loaded = False
                self._unload_count += 1
                did_unload = True
                hook = self._unload_hook
        if did_unload and hook is not None:
            try:
                hook()
            except Exception:
                pass
        return did_unload

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "loaded": self._loaded,
                "timeout_seconds": self._timeout_seconds,
                "unload_count": self._unload_count,
                "timer_active": bool(self._timer and self._timer.is_alive()),
                "last_used_monotonic": self._last_used_monotonic,
            }

    def reset_for_tests(self) -> None:
        with self._lock:
            self._cancel_timer_locked()
            self._loaded = False
            self._last_used_monotonic = None
            self._timeout_seconds = 120.0
            self._unload_count = 0
            self._unload_hook = None


_IDLE_UNLOAD = _IdleUnloadController()
_LOCAL_NARRATOR: Callable[[str, str, dict[str, Any]], str] | None = None


def configure_idle_unload(
    *,
    timeout_seconds: float | None = None,
    unload_hook: Callable[[], None] | None = None,
) -> None:
    """Configure idle local-model unload policy and optional runtime callback."""
    _IDLE_UNLOAD.configure(timeout_seconds=timeout_seconds, unload_hook=unload_hook)


def idle_unload_status() -> dict[str, Any]:
    """Return current local LLM idle-unload residency telemetry."""
    return _IDLE_UNLOAD.status()


def force_idle_unload() -> bool:
    """Immediately mark local LLM unloaded and invoke any registered unload hook."""
    return _IDLE_UNLOAD.unload_now()


def reset_for_tests() -> None:
    """Reset in-memory idle unload and narration test hooks."""
    global _LOCAL_NARRATOR
    _IDLE_UNLOAD.reset_for_tests()
    _LOCAL_NARRATOR = None


def init() -> None:
    """Initialize additive P7 orchestrator persistence (cache & analytical memory)."""
    ai_cache.init()
    ai_memory.init()


def _effective_route(
    cfg: dict[str, Any],
    *,
    task: str,
    selected_provider: str | None,
    deep: bool,
    cloud_intent: bool,
) -> tuple[str, str, bool, int]:
    """Return (model_id, context_profile, is_cloud_dispatch, tier)."""
    resolved = ai_provider._resolve_provider(cfg, task, selected_provider)
    if resolved == "local":
        return "tier0:local_rules", "deterministic", False, 0
    if resolved in ai_provider.PROVIDERS:
        if cloud_intent is True:
            tier = "deep" if deep else "routine"
            return f"cloud:{resolved}:{tier}", "cloud", True, 2
        return "tier0:local_rules", "deterministic", False, 0
    if resolved != "ollama" and cfg.get("intelligence_mode") == "cloud":
        return "tier0:local_rules", "deterministic", False, 0
    if not cfg.get("local_model_enabled", True):
        return "tier0:local_rules", "deterministic", False, 0
    if os.environ.get("PILOTODIN_DESKTOP_SESSION"):
        return f"local:bundled:{bundled_inference.MODEL_ALIAS}", "local_bundled", False, 1
    model_name = str(cfg.get("local_model") or "qwen3:1.7b")
    return f"local:ollama:{model_name}", "ollama", False, 1


def _default_generate_local_narration(
    system_prompt: str,
    user_json: str,
    cfg: dict[str, Any],
) -> str:
    if _LOCAL_NARRATOR is not None:
        return _LOCAL_NARRATOR(system_prompt, user_json, cfg)
    timeout = int(cfg.get("local_timeout_seconds") or 45)
    if os.environ.get("PILOTODIN_DESKTOP_SESSION"):
        text, incomplete, _ = bundled_inference.generate(
            system_prompt,
            user_json,
            timeout=timeout,
            max_tokens=360,
            temperature=0.1,
            refuse_truncation=True,
        )
        if incomplete:
            raise RuntimeError("Local narration truncated")
        return text
    req = urllib.request.Request(
        f"{ai_provider.OLLAMA_URL}/api/generate",
        data=json.dumps({
            "model": str(cfg.get("local_model") or "qwen3:1.7b"),
            "system": system_prompt,
            "prompt": user_json,
            "stream": False,
            "think": False,
            "options": {"temperature": 0.1, "num_ctx": 2048, "num_predict": 360},
        }).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with ai_provider._local_inference_response(req, timeout) as resp:
        payload = json.load(resp)
    return str(payload.get("response") or "")


_generate_local_narration = _default_generate_local_narration


def _tier0_verified_response(
    *,
    project_id: str,
    task: str,
    question: str,
    df: Any,
    version: int,
    verified: dict[str, Any],
    can_cache: bool,
    ctx_sha: str,
    prompt_version: str,
    still_current: Callable[[], bool],
    reason: str,
    fallback: bool = True,
) -> dict[str, Any]:
    response_obj = {
        **ai_provider.local_rules_result(verified["answer"], reason=reason),
        **verified,
        "fallback": fallback,
        "dataset_version": version,
        "privacy": "summary_only_no_rows",
        "scope": task,
        "investigation": None,
        "investigation_steps": [],
        "limitations": "Facts describe the current working dataset or saved experiment evidence.",
        "tier": 0,
        "verified": True,
        "verification_rejected_llm": False,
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
    """Execute one bounded, cached, routed, verified, privacy-checked AI insight request."""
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
                    "tier": 0,
                    "verified": True,
                    "verification_rejected_llm": False,
                    "context_sha256": ctx_sha,
                    "prompt_version": prompt_version,
                    "estimated_tokens": ai_context_manager.estimate_tokens(question),
                    "context_compacted": False,
                    "omitted_context_items": {},
                }
        verified = verified_answers.answer(df, version, project_id, question, previous)
        return _tier0_verified_response(
            project_id=project_id,
            task=task,
            question=question,
            df=df,
            version=version,
            verified=verified,
            can_cache=can_cache,
            ctx_sha=ctx_sha,
            prompt_version=prompt_version,
            still_current=still_current,
            reason="Verified local analytics selected",
        )

    # Automatic Tier 0 routing for supported exact-math questions under 'auto' / default.
    if task == "assistant" and selected_provider in (None, "auto") and not continuation_text:
        previous = verified_answers.FollowUp(**local_follow_up) if local_follow_up else None
        verified = verified_answers.answer(df, version, project_id, question, previous)
        if verified.get("analysis") is not None:
            ctx_sha = ai_cache.canonical_sha256({
                "task": task,
                "question": question,
                "dataset_version": int(version),
                "mode": "verified_answers",
            })
            can_cache = bool(use_cache and previous is None)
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
                        "tier": 0,
                        "verified": True,
                        "verification_rejected_llm": False,
                        "context_sha256": ctx_sha,
                        "prompt_version": prompt_version,
                        "estimated_tokens": ai_context_manager.estimate_tokens(question),
                        "context_compacted": False,
                        "omitted_context_items": {},
                    }
            return _tier0_verified_response(
                project_id=project_id,
                task=task,
                question=question,
                df=df,
                version=version,
                verified=verified,
                can_cache=can_cache,
                ctx_sha=ctx_sha,
                prompt_version=prompt_version,
                still_current=still_current,
                reason="Exact calculation routed to Tier 0 deterministic engine (0 LLM calls)",
                fallback=False,
            )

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
    model_id, profile, is_cloud, route_tier = _effective_route(
        cfg,
        task=task,
        selected_provider=selected_provider,
        deep=bool(deep),
        cloud_intent=bool(cloud_intent),
    )
    try:
        mem_digest = ai_memory.compact_for_context(ai_memory.build_digest(project_id, version))
    except Exception:
        mem_digest = None
    managed = ai_context_manager.assemble(
        base_context,
        task=task,
        question=question,
        target_profile=profile,
        cloud=is_cloud,
        continuation_text=continuation_text,
        memory_digest=mem_digest,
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

    verification_rejected = False
    verification_info: dict[str, Any] = {
        "verified": True,
        "checked_numbers": 0,
        "unsupported_numbers": [],
        "unsupported_entities": [],
    }
    response_tier = route_tier if not result.get("fallback") else 0

    if result.get("source") in ("local_llm", "cloud_llm") and not result.get("fallback"):
        if result.get("source") == "local_llm":
            _IDLE_UNLOAD.mark_used()
        vr = ai_verifier.verify_response(str(result.get("answer") or ""), managed.context)
        if vr.verified:
            verification_info = {
                "verified": True,
                "checked_numbers": vr.checked_numbers,
                "unsupported_numbers": [],
                "unsupported_entities": [],
            }
        else:
            verification_rejected = True
            response_tier = 0
            verification_info = {
                "verified": False,
                "checked_numbers": vr.checked_numbers,
                "unsupported_numbers": vr.unsupported_numbers,
                "unsupported_entities": vr.unsupported_entities,
                "reason": vr.reason,
            }
            result = {
                **ai_provider.local_rules_result(
                    local,
                    mode=str(result.get("intelligence_mode") or "hybrid"),
                    reason=(
                        f"Generated answer failed evidence verification ({vr.reason}); "
                        "verified deterministic summary used"
                    ),
                ),
                "local_status": result.get("local_status", "ready"),
            }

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
        "tier": response_tier,
        "verified": True,
        "verification_rejected_llm": verification_rejected,
        "verification": verification_info,
        "cache_hit": False,
        "context_sha256": managed.context_sha256,
        "prompt_version": prompt_version,
        "estimated_tokens": managed.estimated_tokens,
        "context_compacted": managed.compacted,
        "omitted_context_items": managed.omitted_items,
    }
    if (
        can_cache
        and not verification_rejected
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


def narrate_master_report(
    *,
    project_id: str,
    mode: str,
    dataset_version: int,
    evidence_bundle: dict[str, Any],
    deterministic_narrative: str,
    allow_llm: bool = True,
    prompt_version: str = PROMPT_VERSION,
) -> dict[str, Any]:
    """Optionally generate a cached, evidence-verified narrative for a Master report.

    Never deadlocks on heavy_lane (called by the owning Master worker). Falls back
    silently to deterministic_narrative whenever offline, disabled, under RAM pressure,
    unloaded, or if numeric/entity verification rejects any claim.
    """
    ai_context_manager.assert_no_raw_rows(evidence_bundle, "narration_evidence")
    cfg = ai_provider._read_config()
    task_key = f"master_narration:{mode}"
    model_id = (
        f"local:bundled:{bundled_inference.MODEL_ALIAS}"
        if os.environ.get("PILOTODIN_DESKTOP_SESSION")
        else f"local:ollama:{cfg.get('local_model') or 'qwen3:1.7b'}"
    )
    bundle_sha = ai_cache.canonical_sha256({
        "mode": mode,
        "dataset_version": int(dataset_version),
        "evidence": evidence_bundle,
    })

    def _det_result(reason: str, *, rejected: bool = False) -> dict[str, Any]:
        return {
            "narrative": deterministic_narrative,
            "source": "local_computed_rules",
            "tier": 0,
            "verified": True,
            "cache_hit": False,
            "verification_rejected_llm": rejected,
            "fallback_reason": reason,
            "evidence_sha256": bundle_sha,
        }

    if allow_llm:
        cached = ai_cache.get(
            project_id=project_id,
            dataset_version=dataset_version,
            context_sha256=bundle_sha,
            task=task_key,
            model_id=model_id,
            prompt_version=prompt_version,
            consent_revision=0,
        )
        if cached is not None and isinstance(cached.get("narrative"), str):
            return {
                **cached,
                "cache_hit": True,
                "evidence_sha256": bundle_sha,
            }

    if not allow_llm:
        return _det_result("llm_disabled_by_caller")
    if not ai_provider.offline_inference_enabled():
        return _det_result("offline_ai_disabled")

    has_hook = (
        _LOCAL_NARRATOR is not None
        or _generate_local_narration is not _default_generate_local_narration
    )
    bundled_ready = (
        bool(os.environ.get("PILOTODIN_DESKTOP_SESSION"))
        and bundled_inference.status().get("status") == "ready"
    )
    ollama_connected = ai_provider._local_health.get("status") == "connected"

    admission = (
        resource_policy.admit_loaded_inference()
        if bundled_ready
        else resource_policy.admit_new_work("local_inference")
    )
    if admission.get("decision") == "defer":
        return _det_result("resource_limited")

    if not (has_hook or bundled_ready or ollama_connected):
        return _det_result("local_llm_not_loaded")

    user_json = json.dumps(
        {"mode": mode, "dataset_version": int(dataset_version), "evidence": evidence_bundle},
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )[:6000]
    try:
        candidate = _generate_local_narration(_NARRATION_SYSTEM_PROMPT, user_json, cfg)
    except Exception:
        return _det_result("generation_failed")

    if not isinstance(candidate, str) or not (20 <= len(candidate.strip()) <= 5800):
        return _det_result("invalid_narration_length")

    text = candidate.strip()
    vr = ai_verifier.verify_response(
        text,
        evidence_bundle,
        allowed_numbers={float(dataset_version)},
    )
    if not vr.verified:
        return _det_result(f"verification_failed:{vr.reason}", rejected=True)

    _IDLE_UNLOAD.mark_used()
    result = {
        "narrative": text,
        "source": "local_llm",
        "tier": 1,
        "verified": True,
        "cache_hit": False,
        "verification_rejected_llm": False,
        "fallback_reason": None,
        "evidence_sha256": bundle_sha,
    }
    ai_cache.put(
        project_id=project_id,
        dataset_version=dataset_version,
        context_sha256=bundle_sha,
        task=task_key,
        model_id=model_id,
        payload=result,
        source="local_llm",
        verified=True,
        prompt_version=prompt_version,
        consent_revision=0,
    )
    return result


def _deterministic_gate_explanation(gate: dict[str, Any], mem_digest: dict[str, Any] | None) -> str:
    gate_type = str(gate.get("gate_type") or "")
    version = int(gate.get("dataset_version") or 0)
    parts: list[str] = []
    if gate_type == "cleaning_approval":
        safe_count = int((gate.get("safe_fixes") or {}).get("count") or len(gate.get("safe_issues") or []))
        mat_count = len(gate.get("material_issues") or [])
        parts.append(
            f"Policy A1 paused at dataset v{version}: {safe_count} safe fix proposal(s) and "
            f"{mat_count} material finding(s) await review. No rows change until you approve."
        )
    elif gate_type == "target_selection":
        sug_count = len(gate.get("suggestions") or [])
        if gate.get("abstained"):
            parts.append(
                f"Master Scientist abstained from recommending a target at v{version} "
                f"({gate.get('abstention_reason') or 'no supported target'}). You may abstain cleanly."
            )
        else:
            parts.append(
                f"Master Scientist ranked {sug_count} candidate target(s) at v{version}. "
                "Explicit user selection is required before any model training begins."
            )
    elif gate_type == "preflight_plan":
        target = str(gate.get("target") or "selected target")
        excl = len(gate.get("auto_excluded") or [])
        amb = gate.get("split_ambiguity") or {}
        t_cols = len(amb.get("temporal_columns") or [])
        g_cols = len(amb.get("group_columns") or [])
        parts.append(
            f"Policy A3 paused before CV for target '{target}' at v{version}: {excl} predictor(s) "
            f"auto-excluded; detected {t_cols} temporal and {g_cols} group split column(s). "
            "Confirm your split strategy to prevent leakage."
        )
    elif gate_type == "model_selection":
        rec = str(gate.get("recommended_model") or "none")
        ready = sum(1 for m in (gate.get("models") or []) if m.get("status") == "ready")
        beats = bool(gate.get("beats_dev_baseline"))
        parts.append(
            f"Policy A2 paused after CV at v{version} with {ready} ready model(s). "
            f"Top CV candidate: '{rec}'. Beats development baseline: {beats}. "
            "Untouched holdout remains locked until you confirm."
        )
    else:
        parts.append(f"Workflow paused for explicit human approval at v{version} ({gate_type}).")

    if mem_digest:
        if mem_digest.get("prior_abstentions"):
            parts.append(
                f"Memory note: {len(mem_digest['prior_abstentions'])} prior abstention(s) recorded at v{version}."
            )
        if mem_digest.get("rejected_cleaning"):
            parts.append(
                f"Memory note: {len(mem_digest['rejected_cleaning'])} cleaning proposal(s) already dismissed at v{version}."
            )
    return " ".join(parts)


def explain_master_gate(
    run_id: str,
    *,
    allow_llm: bool = True,
    prompt_version: str = PROMPT_VERSION,
) -> dict[str, Any]:
    """On-demand, cached, evidence-verified micro-explanation for a paused Master gate."""
    try:
        from . import master_workflows
    except ImportError:
        import master_workflows

    run = master_workflows.get_run(run_id)
    if run is None:
        raise master_workflows.MasterWorkflowError("Master workflow run not found", 404)
    if run["status"] != "waiting_for_approval" or not run.get("pending_gate"):
        raise master_workflows.MasterWorkflowError(
            "Workflow is not paused at an approval gate.", 409
        )
    if run.get("is_stale"):
        raise master_workflows.MasterWorkflowError(
            "Dataset changed since this workflow started. Start a new run.", 409
        )

    pid = str(run["project_id"])
    version = int(run["dataset_version"])
    gate = dict(run["pending_gate"])
    gate_type = str(gate.get("gate_type") or "unknown")
    try:
        mem_digest = ai_memory.compact_for_context(ai_memory.build_digest(pid, version))
    except Exception:
        mem_digest = None

    gate_evidence = {
        "dataset_version": version,
        "gate_type": gate_type,
        "gate": gate,
        "memory_digest": mem_digest,
    }
    ai_context_manager.assert_no_raw_rows(gate_evidence, "gate_explain")
    gate_sha = ai_cache.canonical_sha256(gate_evidence)
    cfg = ai_provider._read_config()
    task_key = f"gate_explain:{gate_type}"
    model_id = (
        f"local:bundled:{bundled_inference.MODEL_ALIAS}"
        if os.environ.get("PILOTODIN_DESKTOP_SESSION")
        else f"local:ollama:{cfg.get('local_model') or 'qwen3:1.7b'}"
    )
    det_text = _deterministic_gate_explanation(gate, mem_digest)

    cached = ai_cache.get(
        project_id=pid,
        dataset_version=version,
        context_sha256=gate_sha,
        task=task_key,
        model_id=model_id,
        prompt_version=prompt_version,
        consent_revision=0,
    )
    if cached is not None and isinstance(cached.get("explanation"), str):
        return {
            **cached,
            "run_id": run_id,
            "gate_type": gate_type,
            "dataset_version": version,
            "cache_hit": True,
            "evidence_sha256": gate_sha,
        }

    has_hook = (
        _LOCAL_NARRATOR is not None
        or _generate_local_narration is not _default_generate_local_narration
    )
    bundled_ready = (
        bool(os.environ.get("PILOTODIN_DESKTOP_SESSION"))
        and bundled_inference.status().get("status") == "ready"
    )
    ollama_connected = ai_provider._local_health.get("status") == "connected"

    use_llm = False
    if allow_llm and ai_provider.offline_inference_enabled() and (has_hook or bundled_ready or ollama_connected):
        admission = (
            resource_policy.admit_loaded_inference()
            if bundled_ready
            else resource_policy.admit_new_work("local_inference")
        )
        use_llm = admission.get("decision") == "allow"

    explanation = det_text
    source = "local_computed_rules"
    tier = 0
    rejected = False

    if use_llm:
        user_json = json.dumps(gate_evidence, ensure_ascii=False, separators=(",", ":"), default=str)[:5000]
        try:
            candidate = _generate_local_narration(
                "Explain this paused PilotODIN approval gate in 2 short plain-English sentences. "
                "Use ONLY numbers and names from the JSON evidence.",
                user_json,
                cfg,
            )
            if isinstance(candidate, str) and 15 <= len(candidate.strip()) <= 1200:
                vr = ai_verifier.verify_response(
                    candidate.strip(),
                    gate_evidence,
                    allowed_numbers={float(version)},
                )
                if vr.verified:
                    _IDLE_UNLOAD.mark_used()
                    explanation = candidate.strip()
                    source = "local_llm"
                    tier = 1
                else:
                    rejected = True
        except Exception:
            pass

    result = {
        "run_id": run_id,
        "gate_type": gate_type,
        "dataset_version": version,
        "explanation": explanation,
        "source": source,
        "tier": tier,
        "verified": True,
        "cache_hit": False,
        "verification_rejected_llm": rejected,
        "evidence_sha256": gate_sha,
    }
    if not rejected:
        ai_cache.put(
            project_id=pid,
            dataset_version=version,
            context_sha256=gate_sha,
            task=task_key,
            model_id=model_id,
            payload=result,
            source=source,
            verified=True,
            prompt_version=prompt_version,
            consent_revision=0,
        )
    return result
