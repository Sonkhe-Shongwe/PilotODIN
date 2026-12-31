# PilotODIN | AI Intelligence Architecture & Audit Blueprint (31 December 2026)

> **Scope & Authority Notice:** This document is a **read-only architecture audit and design blueprint only**. **No new AI enhancements are implemented here**, **`P7–P8` remain held**, and **no installer, release, model acquisition, or resource-floor change is authorized**. All existing guarantees remain binding: the physical 8 GB resource envelope (`Adaptive: 1.25 / 0.65 / 0.50 GiB`, `Low-memory: 2.00 / 0.75 / 0.50 GiB`, `0.50 GiB` loaded-worker margin), offline-first operation, aggregate-only privacy (zero raw rows to cloud or logs), explicit user target selection, single-use version-bound approvals, and `Gate C` / `native-004` / installer holds.

---

## 1. Executive Summary

PilotODIN already implements the hardest architectural foundation correctly: **deterministic Python performs 100% of statistics, quality diffs, charts, CV training, and holdout evaluations**, while language models receive only bounded structural aggregates and cannot mutate data or bypass approvals.

However, actual AI capability is currently distributed across **four uncoordinated paths** (`backend/ai_provider.py`, `backend/autonomy.py`, `backend/resource_session.py`, `backend/master_workflows.py`) with manual provider switching, character-sliced context truncation, zero evidence-keyed caching, a 4-tool autonomy registry, template-only Master narratives, and no post-generation numeric verifier.

This blueprint consolidates all **10 requested AI improvements** into **P7 (`P7.1–P7.4`)** by **extending and unifying verified existing modules** — strictly honoring the C02 constraint (*no third permanent planner*).

---

## 2. Current-State Audit Matrix (All 10 Proposed Improvements)

| # | Proposed Capability | Status | Existing Reusable Code & Docs | Concrete Gaps to Close in P7 |
|---|---|---|---|---|
| 1 | **Central AI intelligence orchestrator** | **Partially Implemented** | `backend/ai_provider.py`, `backend/resource_session.py`, `backend/autonomy.py`, `backend/master_workflows.py`, `backend/heavy_lane.py` | Entrypoints are fragmented across 4 modules (manual insight, autonomy loop, owned desktop bridge, Master workflows). Needs one thin `ai_orchestrator.py` facade owning routing, cache lookup, context assembly, heavy-lane acquisition, verification, and fallback — wrapping (not replacing) `adaptive_journal` + `autonomy` + `ai_provider`. |
| 2 | **Evidence-keyed AI caching** | **Missing** | Deterministic SHA-256 digests already exist in `backend/reports.py`, `backend/saved_analyses.py`, `backend/adaptive_policy.py` (`frame_key`, `digest`), `backend/quality.py` | No SQLite cache table for AI outputs. Repeated `Ask ODIN` / `AIInsight` / gate-explanation requests re-run CPU or cloud inference on identical `(project_id, dataset_version, context_sha256, task, model_id, prompt_version)`. |
| 3 | **Intelligent context management** | **Partially Implemented** | `backend/ai_context.py` (9 scopes, aggregate-only, zero raw rows), `backend/resource_autonomy.py` (`bounded_context_bytes`), `backend/bundled_inference.py` (`USER_PROMPT_LIMIT = 9000`) | Uses fixed character slicing and broad column dumps (`[:50]` columns, `[:25]` findings). Needs task-scoped column/finding relevance ranking, token-aware template budgeting matching the active model, explicit overflow compaction/refusal, and zero silent truncation of objective qualifiers. |
| 4 | **Automatic three-tier intelligence routing** | **Partially Implemented** | `backend/verified_answers.py` (Tier 0 math), `backend/adaptive_journal.py` (Tier 0 multi-step), `backend/bundled_inference.py` (Tier 1 local Qwen3-1.7B), `backend/ai_provider.py` (`_resolve_provider`, DPAPI opt-in cloud), `backend/resource_policy.py` | Provider choice is manual/static per workspace rather than cost/RAM/capability-tiered. Needs automatic Tier 0 (0 ms, 0 MB deterministic) → Tier 1 (local 1.7B with idle unload, gated by `resource_policy` + `heavy_lane`) → Tier 2 (explicit opt-in cloud only for deep synthesis, aggregate-only) with transparent `source` attribution. |
| 5 | **Grounded Master Analyst & Master Scientist report narration** | **Missing** *(evidence foundation Existing)* | `backend/master_workflows.py` (template narrative lines), `backend/reports.py` (immutable `reports_v1` / `report_revisions_v1` separating verified evidence from narrative), `backend/dai_report_evidence.py` | Master Analyst and Master Scientist currently emit hardcoded bullet templates. Needs one optional, cached, evidence-verified narration pass after deterministic evidence is frozen — silently keeping deterministic bullets when offline, disabled, or under RAM pressure. |
| 6 | **Expanded governed AI tool execution** | **Partially Implemented** | `backend/autonomy.py` (`TOOLS = {overview, compare, missingness, distribution}`), `backend/autonomous_analysis.py` (`EXPANDED_KINDS`), `backend/adaptive_reasoning.py` (`grouped_rate`, `sentinel_review`, `prediction_timing_review`), `backend/analytics.py`, `backend/quality_investigations.py`, `backend/explore_filters.py` | `autonomy.py` only exposes 4 read-only tools even though PilotODIN already implements typed correlation, grouped-rate, sentinel, timing, missingness, and chart-recommendation tools. Needs one allowlisted typed registry bridging existing pure read-only functions plus approval-staged Master/Quality proposals (never auto-mutating). |
| 7 | **Contextual and proactive intelligence** | **Partially Implemented** | `frontend/src/StudioAssistant.tsx`, `frontend/src/AIWorkspace.tsx`, `backend/ai_context.py` (`TASKS` across 9 scopes) | AI sits mostly in the `Ask ODIN` drawer rather than at decision gates. Needs zero-background-burn, on-demand cached micro-explanations embedded directly at Master Analyst cleaning approvals, Master Scientist target/timing risk reviews, and holdout reliability verdicts. |
| 8 | **Evidence-verified AI responses** | **Partially Implemented** | `backend/adaptive_policy.py` (`crosscheck`), `backend/dai_report_evidence.py`, `backend/verified_answers.py`, `backend/reports.py` | Deterministic outputs are checksum-verified, but free-text LLM answers are not post-checked against the supplied facts. Needs a deterministic numeric/entity verifier extracting numbers, percentages, and column names from generated text and flagging/suppressing any unsupported claim (falling back to verified bullets on mismatch). |
| 9 | **Persistent analytical memory** | **Partially Implemented** | `investigations_v1`, `evidence_v1`, `odin_runs`, `master_runs_v1`, `master_run_steps_v1`, `target_contexts`, `semantic_reviews`, `explore_snapshots_v1`, `reports_v1` | Durable tables exist per feature, but there is no unified, version-scoped cross-session analytical memory digest (confirmed column meanings, rejected cleaning proposals, prior abstentions, active baseline scores) to stop the AI from repeating settled questions. Must strictly isolate per `project_id` and invalidate on `dataset_version` drift. |
| 10 | **AI efficiency and accuracy benchmarking** | **Partially Implemented** | `docs/PILOTODIN_LOCAL_INTELLIGENCE_ARCHITECTURE_AND_PERFORMANCE_SPEC_CURRENT.md` §7 (`LIA-1`–`LIA-5`), `qa/p4_research/dla_v2_contract.py`, `qa/p6_physical_8gb_witness.py` | Historical benchmark specs and isolated scripts exist, but no automated P7 harness measures cache hit rate, Tier 0/1/2 routing distribution, tokens per verified insight, numeric hallucination rate, TTFT/decode latency, idle RAM release, and 8 GB coexistence under one repeatable contract. |

---

## 3. Target Architecture (Reusing Existing PilotODIN Subsystems)

```mermaid
flowchart TD
    UI["UI Surfaces: Ask ODIN, Master Gates, Explore, Deliver"] --> ORCH["Central AI Orchestrator (P7.1)"]
    ORCH --> MEM["Version-Scoped Analytical Memory Digest (P7.3)"]
    ORCH --> CACHE["SQLite Evidence-Keyed AI Cache (P7.1)"]
    ORCH --> CTX["Token-Aware Context Manager (P7.1)"]
    CTX --> ROUTER{"3-Tier Intelligence Router (P7.2)"}
    ROUTER -->|"Tier 0: 0 ms, 0 MB"| T0["Deterministic Engines (analytics, engine, verified_answers, adaptive_journal)"]
    ROUTER -->|"Tier 1: heavy_lane + RAM gate"| T1["Local Bundled Worker (Qwen3-1.7B, idle unload)"]
    ROUTER -->|"Tier 2: explicit opt-in + DPAPI"| T2["Opt-In Cloud Provider (aggregates only)"]
    T1 --> VERIFY["Post-Generation Evidence & Numeric Verifier (P7.2)"]
    T2 --> VERIFY
    T0 --> OUT["Verified Response / Staged Proposal / Report Narrative"]
    VERIFY -->|"Verified"| CACHE
    VERIFY -->|"Mismatch -> Safe Fallback"| T0
    CACHE --> OUT
    T1 --> TOOLS["Expanded Governed Read-Only Tool Registry (P7.3)"]
    TOOLS --> T0
```

### Non-Negotiable Architecture Rules
1. **No third permanent planner:** The orchestrator wraps `adaptive_journal`, `autonomy`, `master_workflows`, and `ai_provider` — it does **not** add a competing agent loop or arbitrary code interpreter.
2. **Evidence-keyed cache contract:** Primary key `(project_id, dataset_version, context_sha256, task, model_id, prompt_version)`. Automatically bypassed/invalidated when `dataset_version`, `consent_revision`, or `prompt_version` changes. Never shared across projects.
3. **Zero raw-row leakage:** Tier 1 and Tier 2 receive only schema names, counts, bounded numeric summaries, and verified artifact IDs. Cloud calls remain strictly opt-in behind DPAPI credentials and `cloud_consent_current(consent_revision)`.
4. **8 GB physical resource discipline:** Every Tier 1 call goes through `backend/heavy_lane.py` (`Operation.LOCAL_INFERENCE`) and `backend/resource_policy.py` (`Adaptive: 1.25 GiB cold / 0.50 GiB loaded`, `Low-memory: 2.00 GiB cold / 0.50 GiB loaded`). Idle unload timer frees local model RAM after inactivity without delaying UI/ML work.
5. **Approval & immutability preserved:** AI outputs remain advisory. Cleaning commits still require single-use `quality_approvals` receipts; supervised ML still requires explicit user target selection (`automatic_target_selection: false`) and A2/A3 gates.

---

## 4. Roadmap Placement & Sequenced Implementation Plan

Reconciled with [PILOTODIN_CONSOLIDATED_ROADMAP_COMPLEXITY_LAST.md](PILOTODIN_CONSOLIDATED_ROADMAP_COMPLEXITY_LAST.md): all 10 improvements belong in **`P7` (Advanced Orchestration & Autonomous ODIN Intelligence)** — **not** `P6` (which closes deterministic Master Analyst & Master Scientist) and **not** `P8` (which stays focused on offline Windows packaging, installer, migrations, and clean-machine acceptance).

| Slice | Scope (Items #) | Key Dependencies | Measurable Automated Acceptance Criteria |
|---|---|---|---|
| **`P7.1`** | Central AI orchestrator (#1), Evidence-keyed SQLite cache (#2), Token-aware context manager (#3) | `P6` closed (`P6.5` signoff); `heavy_lane`, `operations`, `ai_provider`, `ai_context` | Repeat identical query returns cached result in `< 15 ms` with `0` inference calls; changing `dataset_version` or `prompt_version` causes clean cache miss; oversized context compacts or fails closed with zero truncation of objective qualifiers; `0` raw rows in serialized context payload. |
| **`P7.2`** | Automatic 3-tier routing (#4) with idle RAM unload, Evidence-verified claim checker (#8), Grounded Master Analyst & Scientist report narration (#5) | `P7.1` | 100% of supported exact math questions route to Tier 0 (`0` LLM calls); Tier 1 refuses cleanly below RAM floor and unloads after configured idle timeout (`0` lingering processes); numeric verifier catches injected fake numbers (`100%` detection on synthetic fixture suite) and falls back cleanly to deterministic summary; Master report narration preserves frozen `evidence_ids` and exact checksummed numbers. |
| **`P7.3`** | Expanded governed tool registry (#6), Contextual gate micro-explanations (#7), Version-scoped analytical memory digest (#9) | `P7.1`, `P7.2` | Registry exposes typed read-only tools (`overview`, `compare`, `missingness`, `distribution`, `correlation`, `grouped_rate`, `sentinel_review`, `prediction_timing_review`, `recommended_charts`); prompt-injection and write-attempt tests fail closed (`0` unapproved mutations); Master gate micro-explanations fire only on click (zero background tokens) and cache per version; memory digest isolates across projects and invalidates on version drift. |
| **`P7.4`** | Automated efficiency & accuracy benchmark harness (#10) + Physical 8 GB Windows witness | `P7.1–P7.3` | Repeatable benchmark reports: Tier 0/1/2 routing ratio, cache hit rate, prompt/output tokens per insight, numeric grounding pass rate, TTFT/decode latency, RAM peak/free/unload settlement, and `0` regressions on `E-06`/`E-07`/`E-08`/`W06`/`W07`/`W10`. |

**Explicitly Deferred to `P8`:** Offline bundled Windows installer (`W01–W02`), offline WebView2 packaging, updater/rollback (`E-20`), code signing/rights bundle, and clean-machine acceptance (`E-01`/`E-23`/`E-24`).

---

## 5. Governance & Risk Controls
- **No silent downgrade or fabrication:** Every answer carries truthful `source` (`local_computed_rules`, `cache`, `local_llm`, `cloud_llm`), `verified: bool`, `fallback_reason`, and `dataset_version`.
- **Fail-closed on resource/offline errors:** Offline mode never retries external endpoints; missing/busy local model gracefully degrades to Tier 0 deterministic output.
- **No automatic activation:** Implementing `P7.1`–`P7.4` requires separate explicit owner authorization after `P6.5` closure signoff.
