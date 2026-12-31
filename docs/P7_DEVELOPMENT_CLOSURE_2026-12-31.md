# PilotODIN P7 Development Closure Record — AI Intelligence Architecture & Orchestration (31 December 2026)

Status: **HARDENED & VERIFIED — `9/10 = 90.0%` — AWAITING EXPLICIT OWNER `P7.5` SIGNOFF (`P8` HELD)**

- **Register:** [PILOTODIN_P7_CLOSURE_REGISTER_2026-12-31.md](PILOTODIN_P7_CLOSURE_REGISTER_2026-12-31.md)
- **Adopted Blueprint:** [PILOTODIN_AI_INTELLIGENCE_ARCHITECTURE_2026-12-31.md](PILOTODIN_AI_INTELLIGENCE_ARCHITECTURE_2026-12-31.md)
- **Prior Closure:** [P6_DEVELOPMENT_CLOSURE_2026-12-31.md](P6_DEVELOPMENT_CLOSURE_2026-12-31.md) (**`P6.5` CLOSED `10/10 = 100.0%` at `568f3a4b`**)

---

## 1. Delivered Scope (All 10 Adopted AI Intelligence Capabilities)

| # | Capability | Delivered Module / Route / UI | Stage Commit |
|---|---|---|---|
| 1 | Central AI intelligence orchestrator | `backend/ai_orchestrator.py` wired into `/api/projects/{project_id}/ai/insight` and owned desktop `_owned_ai_insight` (no third permanent planner) | `38602c6a` + `P7.5` hardening |
| 2 | Evidence-keyed SQLite AI cache | `backend/ai_cache.py` (`ai_response_cache_v1`, invalidates on `dataset_version`/`prompt_version`/`consent_revision`/`project_id`, skips transient/rejected/incomplete outputs) | `38602c6a` + `P7.5` hardening |
| 3 | Token-aware context manager | `backend/ai_context_manager.py` (deterministic relevance ranking, byte + token compaction, `ContextBudgetExceeded`, `RawRowLeakError`, zero question truncation) | `38602c6a` |
| 4 | Automatic 3-tier intelligence routing | `backend/ai_orchestrator.py` (Tier 0 exact-math & governed-tool auto-routing with `fallback=False` & `0` LLM calls; Tier 1 local LLM with `_IdleUnloadController`; Tier 2 explicit opt-in cloud only) | `399daaac` + `P7.5` hardening |
| 5 | Grounded Master Analyst & Scientist narration | `ai_orchestrator.narrate_master_report` wired into `backend/master_workflows.py` (Analyst Step 5 & Scientist Step 6; cached, verified, immutable `evidence_ids` preserved) | `399daaac` |
| 6 | Expanded governed read-only tool registry | `backend/ai_tools.py` + `backend/investigations.py` (`ALLOWED` expanded `4 → 9` tools with `result_sha256` & `403` guards) + Ask ODIN Tier 0 routing | `69f3e156` + `P7.5` hardening |
| 7 | Contextual & proactive gate intelligence | `POST /api/master/runs/{run_id}/explain-gate` + explicit on-click `Explain this gate` button in `frontend/src/MasterWorkspace.tsx` (zero `useEffect` auto-burn, cached per version) | `69f3e156` |
| 8 | Claim-binding evidence verifier v2 | `backend/ai_verifier.py` (fail-closed empty evidence, exact `dataset_version`, strict sign preservation, separate `%` vs numeric pools, per-metric/per-column bindings, qualitative reversal & overclaim checks) | `399daaac` + `P7.4` + `P7.5` hardening |
| 9 | Version-scoped persistent analytical memory | `backend/ai_memory.py` (`ai_memory_notes_v1`, Master abstentions, active baselines, semantic reviews, dismissed cleaning decisions; injected into owned & legacy insight context) | `69f3e156` + `P7.5` hardening |
| 10 | Automated efficiency benchmark & real physical witness | `qa/p7_ai_benchmark.py` (`SIMULATED_HARNESS`), `qa/p7_physical_8gb_witness.py` (`SIMULATED_LLM_PHYSICAL_HOST`), `qa/p7_real_qwen3_physical_witness.py` (`PHYSICAL_8GB_BUNDLED_QWEN3_RUNTIME`) | `P7.4` + `P7.5` hardening |

*(Owned composition route count in `backend/resource_routes.py`: `89 → 91`, unchanged in hardening. `autonomy.SCHEMA` unchanged.)*

---

## 2. Independent Review & Final Hardening (6 Findings Resolved)

1. **Unified native desktop AI path (`backend/main.py:_owned_ai_insight`, `backend/resource_session.py`):** Wired Tier 0 auto-routing, governed tool intent matching, `ai_memory` digest, `ai_context_manager.assemble`, SQLite `ai_cache` get/put, and post-inference `ai_verifier` v2 into `_owned_ai_insight`, keeping `Operation.DATA` released before `owned.insight` and calling `ai_orchestrator._IDLE_UNLOAD.mark_used()` in `compose_owned_desktop:insight`.
2. **All 9 governed read-only tools integrated (`backend/investigations.py`, `backend/main.py:run_canvas_tool`, `backend/ai_orchestrator.py`):** Expanded Investigation Canvas `ALLOWED` from 4 to all 9 tools from `ai_tools.ALLOWED_TOOLS` with `result_sha256` and `403` mutation/injection guards; added deterministic Tier 0 Ask ODIN tool-intent routing (`_match_governed_tool_question`) for all 5 expanded tools (`0` LLM calls). No third permanent planner added (`ROUTES=91`, `autonomy.SCHEMA` unchanged).
3. **Claim-binding evidence verifier v2 (`backend/ai_verifier.py`):** Upgraded beyond global numeric matching to enforce empty-evidence fail-closed rejection, exact `dataset_version` binding, strict signed numeric pool (no `abs(x)`/`-x`), separate `%` pool, per-metric/per-column clause bindings (catching swapped `rows`/`columns`, `mean`/`median`, and swapped columns), reversed qualitative conclusions (`beats_heldout_baseline`, `missing_cells`, `duplicate_rows`, `mean` vs `median` direction), and unsupported causal/guarantee/auto-mutation overclaims (exempting negated disclaimers). Fixed decimal-safe `_CLAUSE_SPLIT_RE`, `isinstance(columns, (list, tuple))` guard, and sub-clause-scoped `_is_negated()` / missingness checks during testing.
4. **Real bundled Qwen3-1.7B physical 8 GB Windows verification (`qa/p7_real_qwen3_physical_witness.py`):** Tested actual on-disk AVX2 `llama-server.exe` + `qwen3-1.7b-q4_k_m.gguf` (`1223.03 MiB`, zero rebuilds) with explicit separation from simulated scripts.
5. **Grounded Master narration, contextual gate explanations & cloud refusals:** Verified live Qwen3-1.7B output acceptance (cold, warm, gate explain) and fail-closed deterministic fallback (narration) plus `0` external cloud calls across legacy and owned compositions.
6. **Consolidated regression & P6 baseline reconciliation:** Re-ran 24 core Python suites, simulated benchmark, frontend build, 6 core Node suites, and sequential Playwright E2E scripts (exact counts below).

---

## 3. Verification Evidence — Simulated vs Real Physical Runtime

### A. Simulated Evidence (Explicitly Tagged)
- **`qa/p7_ai_benchmark.py` (`evidence_class = "SIMULATED_HARNESS"`):**
  - **`ok: true`** — receipt `.pilotodin-local/p7-benchmark-20261231/p7-benchmark-receipt.json`
  - **SHA-256:** `5454de9ce1dcd6668db73c75e8bd5ccdc0794e5a0ffbff13b5a9557c61b2e702`
  - Tier 0 exact-math routing **`6/6 = 100.0%`** (`0` LLM calls); repeat cache hit **`4/4 = 100.0%`** (`0` repeat LLM calls); SQLite cache hit latency median **`7.05 ms`** / max **`7.746 ms`** (`< 15 ms`); avg estimated tokens/insight **`358.5`**; hallucination detection **`8/8 = 100.0%`**; grounded acceptance **`4/4 = 100.0%`**; governed tools **`9/9`**, forbidden blocked **`6/6`** (`403`), source SHA-256 intact; memory isolation, gate explain cache, and idle unload **`true`**.
- **`qa/p7_physical_8gb_witness.py` (`evidence_class = "SIMULATED_LLM_PHYSICAL_HOST"`, Stage 4 baseline):**
  - **`8/8` gates PASS** — receipt SHA-256 `30bddfe62dc2fac0d3ad1ab907af7dd3995285b3d29022150e6fcfac94137d53` (host RAM `7.804 GiB`, simulated LLM adapter, `0` survivors, studio profile untouched).

### B. Real Physical Bundled Qwen3-1.7B Runtime Evidence
- **`qa/p7_real_qwen3_physical_witness.py` (`evidence_class = "PHYSICAL_8GB_BUNDLED_QWEN3_RUNTIME"`):**
  - **`10/10` gates PASS (`ok: true`)** — receipt `.pilotodin-local/p7-qwen3-physical-20261231/p7-qwen3-physical-receipt.json`
  - **Receipt SHA-256:** `c9861b6816993f65838ebc7c36d89f5efcb7d6d27d4b35808d9b9cee303ad3da`
  - **Binaries pinned (zero rebuilds):**
    - `llama-server.exe`: `.pilotodin-local\p4-03-avx2-build\build\bin\llama-server.exe` (`c46c30064f5139616a03409ff1a39a84b3b8c472b3db230af2544a364ce39d5d`)
    - `qwen3-1.7b-q4_k_m.gguf`: `1223.03 MiB` (`d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5`)
  - **Host RAM & worker memory (`7.804 GiB` total):**
    - Baseline free **`2.392 GiB`** (`69%` load) → immediate post-load **`0.500 GiB`** (`93%` load) → after `1.0s` OS standby settle **`0.573 GiB`** (`92%` load) → pre-unload **`0.736 GiB`** (`90%` load) → post-unload **`2.478 GiB`** (`68%` load).
    - **Worker Win32 `GetProcessMemoryInfo`:** `ws_mib = 1876.66` (load) / `1763.57` (cold) / `1773.30` (warm), `peak_ws_mib = 1889.06`, `private_mib = 889.85`.
    - **Real OS idle unload:** terminated `llama-server.exe` (`terminated:1`, `unload_count: 1`), **reclaiming `1.742 GiB` of physical RAM**, **`0` survivors**, `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`exists=True`, `top_level_count=2`).
  - **Real inference latency, throughput & verifier outcomes (4/4 real generations, `finish_reason: "stop"`):**
    - **Startup:** `1.64 s`.
    - **Cold insight:** `16,686.91 ms` end-to-end (`gen_ms: 16,368.49`, `77` est. tokens, **`4.70 est. tok/s`**) → **`local_llm` ACCEPTED** (`checked_numbers: 5`, `checked_bindings: 3`).
    - **Warm insight:** `13,873.57 ms` end-to-end (`gen_ms: 13,709.86`, `101` est. tokens, **`7.37 est. tok/s`**) → **`local_llm` ACCEPTED** (`checked_numbers: 5`, `checked_bindings: 2`).
    - **Tier 1 SQLite cache hit (repeat of real Qwen3 call):** **`91.94 ms`** end-to-end HTTP (**`181.5×` faster** than cold `16.69s`, `0` extra LLM calls). Tier 0 exact-math cache hit pair: **`130.24 ms`** (`0` LLM calls).
    - **Master Analyst narration:** `6,084.13 ms` (`gen_ms: 5,985.01`, `59` est. tokens, **`9.86 est. tok/s`**) → **fail-closed verifier v2 rejected (`unknown entities: Mode, master_analyst,`) → safe deterministic `local_computed_rules` fallback**.
    - **Contextual gate explanation:** `8,033.11 ms` (`gen_ms: 7,918.53`, `40` est. tokens, **`5.05 est. tok/s`**) → **`local_llm` ACCEPTED**.
  - **Earlier cold transient observation (preserved honestly):** On two prior runs with lower baseline free RAM (`1.715–2.30 GiB`), immediate post-load free RAM briefly dipped to `0.257–0.386 GiB` (`< 0.50 GiB` margin) while Windows held transient mmap/standby pages, causing `admit_loaded_inference()` to safely defer immediate calls (`fallback_reason: "resource_limited"`) until standby pages settled to `0.715–0.754 GiB` (at which point `gate_explain` ran real Qwen3-1.7B cleanly: `4.63–5.60 est. tok/s`).
  - **`pod1` static floor observation (not weakened):** Side-probe of `build_owned_app` using static C1 `backend/resource_admission.py` `FLOORS` (`0.75 GiB` `DATA`, `2.0 GiB` `LOCAL_INFERENCE`) returned `503 low_memory_headroom` at `0.736 GiB` free (and `200 admitted` on the earlier run at `0.753 GiB` free).

### C. Consolidated Regression & E2E
- **24 core Python suites:** **`368 passed, 2 pre-existing Windows env-var length errors`** (`185.27s`, **`0` P7/P6/P5/P4/P1/C1/hybrid failures**; the 2 errors are `ValueError: the environment variable is longer than 32767 characters` inside pytest's `PYTEST_CURRENT_TEST` setup/teardown for `test_cloud_wire_refuses_invalid_request_before_opener` in `tests/test_c4_cloud_intent.py`).
  - Includes all 5 P7 suites (`test_p7_1`–`test_p7_5`, `17/17` incl. `5/5` in `test_p7_5_hardening.py`).
- **Frontend build & Node contracts:** `npm run build` (**PASS in `5.36s`, `0` errors**); 6 core Node suites **`31/31 passed` (`770.57ms`)**.
- **Real-HTTP Chromium Playwright E2E:**
  - `frontend/e2e/p6-master-analyst.mjs`: **`P6_2B_MASTER_ANALYST_PLAYWRIGHT_PASS`** (`13s`).
  - `frontend/e2e/p6-master-scientist.mjs`: **`P6_3C_MASTER_SCIENTIST_PLAYWRIGHT_PASS`** (`23s`).

---

## 4. Preserved Baseline Exceptions, Technical Debt & Holds
- **Documented pre-P7 regression exceptions preserved verbatim** (from `P6` closure baseline `568f3a4b` vs pre-P6 `e1b1bc7e`): `174` pre-existing Python non-passing entries across `41` files (missing optional `pypdfium2==5.15.2`, C5/N12/G2 historical source-pin/CRLF checks, isolated DevQA/Windows privilege constraints, legacy AI/mock drift) and `64` pre-existing frontend Node entries across `29` files (`0` net regressions introduced in P6 or P7).
- **New technical debt logged honestly (non-blocking for P7 bounded development):**
  1. `pod1` (`build_owned_app`) still enforces static C1 `backend/resource_admission.py` `FLOORS` (`0.75 GiB` `DATA` / `2.0 GiB` `LOCAL_INFERENCE`), whereas the live desktop runtime (`desktop_runner.py` default mode) uses adaptive `resource_policy.admit_loaded_inference()` (`0.50 GiB` post-load margin). Harmonising `pod1` admission with adaptive policy requires a separate owner-authorised `resource_admission` change before `pod1` becomes the default desktop composition.
  2. `ai_verifier.py` quoted-entity regex retained trailing punctuation inside quotes in `"master_analyst,"` (harmless fail-closed rejection; optional punctuation-strip polish logged for future hardening).
  3. On 8 GB Windows immediately after `1.22 GiB` model load, standby-page release takes `~1–3s`; a brief post-load settle or retry indicator prevents transient `resource_limited` deferrals on the very first click.
  4. `tests/test_c4_cloud_intent.py::test_cloud_wire_refuses_invalid_request_before_opener` triggers Windows' `32,767`-char `PYTEST_CURRENT_TEST` env-var cap on long `\x01` parametrize IDs.
- **`P0–P6` closed for bounded development** (`P6` closed `10/10 = 100.0%` at `568f3a4b`; `P5` `10/10 = 100.0%`, hardening `6/6 = 100.0%` at `e1b1bc7e`; `P4` amended `19/19 = 100.0%`, `R06.1` archived exception NOT `PASS`).
- **`Gate C` unverified**, **`native-004` hold** (`8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998`), **installer frozen**, **`%LOCALAPPDATA%\com.pilotodin.studio` untouched**, **`P8` held**.
- 7 pre-existing unstaged line-ending files in `third_party/tauri-plugin-shell-2.6.0/permissions/` left untouched.
- **Explicit owner decision required for `P7.5`:** Confirm P7 bounded development closure (`9/10 = 90.0% → 10/10 = 100.0%`). Do NOT advance to `P8`, create installers, or lift `Gate C` / `native-004` holds without separate authorization.
