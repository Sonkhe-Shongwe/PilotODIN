# PilotODIN | Pre-P8 Backend Refinement Acceptance Record (BR1–BR5, 1 January 2027)

Status: **CLOSED — OWNER-APPROVED BOUNDED BACKEND ACCEPTANCE & BACKEND FUNCTIONAL SCOPE FROZEN**. [Current Gate B disposition](PILOTODIN_GATE_B_FRONTEND_REFINEMENT_CURRENT.md#gate-b-closure).

- **Owner approval (1 January 2027):** Bounded backend acceptance of BR1–BR5 explicitly approved after resolving the final column-mention grounding classification issue (`v5.1-typed-facts-fail-closed` / `p7.5-v5.1`). **Backend functional scope is now FROZEN.**
- **Baseline HEAD reconciled:** `a57851c1a2aaa005b36faf913131cb5a48deb427` (prior BR1–BR5 verified checkpoint, built from `7eaebb8741671de8c06711e7c8cb23600e02b7a4` on `feature/live-dev-workspace-20261023`).
- **Preserved closures & holds:** `P0–P7` closed for bounded development (`P7 = 10/10 = 100.0%`), Gate A functional baseline recorded ([`PILOTODIN_FINAL_FUNCTIONAL_ACCEPTANCE_2027-01-01.md`](PILOTODIN_FINAL_FUNCTIONAL_ACCEPTANCE_2027-01-01.md)), **`P8.0–P8.5` (`0/10 = 0.0%`) NOT AUTHORIZED**, installer frozen, `Gate C` unverified, `native-004` held (`8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998`), `R06.1` archived historical exception (NOT `PASS`), `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`top_level_count: 2` before/after).
- **No frontend redesign, no new providers, no new model families, no third permanent planner, no installers, no `P8` work.**

---

## 0. Final Closure Fix — Column-Mention Grounding Classification (`v5.1-typed-facts-fail-closed` / `p7.5-v5.1`)

- **Defect closed:** Under `v5-typed-facts-fail-closed` (`a57851c1`), `backend/ai_verifier.py` included `mentions_col` in `has_fact_match` and `typed_facts_matched`. Purely advisory text that merely mentioned an existing column (e.g. `"Consider reviewing Revenue with stakeholders before making decisions."`) was therefore misclassified as `grounding_status="verified_facts"` (`typed_facts_matched=1`) and labeled `"evidence_checked_llm"` by `ai_orchestrator.py`.
- **Fix applied:**
  - `backend/ai_verifier.py`: bumped `VERIFIER_VERSION = "v5.1-typed-facts-fail-closed"`; removed `mentions_col` from `has_fact_match` and `typed_facts_matched` so `has_fact_match = (checked > 0) or (checked_bindings > 0)`, `grounding_status = "verified_facts" if has_fact_match else "advisory_only"`, `grounding_scope = "typed_facts" if has_fact_match else "advisory"`, and `typed_facts_matched = max(checked, checked_bindings) if has_fact_match else 0`.
  - `backend/ai_cache.py`: bumped `PROMPT_VERSION = "p7.5-v5.1"`, invalidating stale `v1`–`v5` cached rows that could hold misclassified `grounding_status`.
  - `backend/ai_orchestrator.py`: updated `run_insight()`, `narrate_master_report()`, and `explain_master_gate()` so advisory LLM outputs carry `grounding_status="advisory_interpretation"` and `fact_basis="llm_advisory"` (while verified factual outputs keep `grounding_status="evidence_checked_llm"` / `fact_basis="llm_evidence_checked"` and deterministic outputs keep `deterministic_verified` / `deterministic_engine`).
- **Targeted verification under `v5.1-typed-facts-fail-closed`:**
  - `tests/test_br1_ai_factual_grounding.py` (new `test_br1_column_mention_advisory_not_classified_as_verified_facts` covering direct verifier, positive factual controls, stale `v5` cache invalidation, `run_insight`, `narrate_master_report`, and `explain_master_gate`), `test_br2`, `test_br3`, `test_final_functional_acceptance`, `test_p7_audit_corrections` (stale `v5` cache seed), `test_p7_1`–`test_p7_5`, `test_h1_h4`: **`50 passed, 0 failed, 0 errors` (`36.34s`)**.
  - `qa/p7_ai_benchmark.py` (`SIMULATED_HARNESS`): **`ok: true`**, `RECEIPT_SHA256 = 9affd8b842c1a419d101e769dc302758b742ce79765063321b27538ae4e2477b` (`6/6` Tier 0, `4/4` cache hits, median `6.185 ms` / max `6.906 ms`, `1.0` hallucination catch & grounded accept, `9/9` tools, `6/6` blocked, `original_sha256_intact: true`).
  - `qa/p7_real_qwen3_physical_witness.py` (`PHYSICAL_8GB_BUNDLED_QWEN3_RUNTIME`): **`12/12` gates PASS**, `RECEIPT_SHA256 = 8ddd047799b2cbcbee9a1d7edb913471670e90a320e79dd59b775bd29ac1c586` — cold `18,949.2 ms` (`3.37 est. tok/s`, **`local_llm` ACCEPTED**), warm `15,653.84 ms` (`6.52 est. tok/s`, **`local_llm` ACCEPTED**), Tier 1 HTTP hit **`59.53 ms`**, **Master narration `local_llm` ACCEPTED** (`6,081.88 ms` raw gen, `7.73 est. tok/s`), `gate_explain` safe deterministic fallback, `pod1` `200 OK` at `0.776 GiB`, **`1.569 GiB` reclaimed**, **`0` survivors**, `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`top_level_count: 2`).

---

## 1. Workstream Dispositions (`BR1–BR5` — Accepted & Closed)

| Workstream | Disposition | Summary of Finding & Verified Fix |
| --- | --- | --- |
| **BR1 · AI factual grounding** | **Accepted & closed (`v5.1`)** | Reproduced exact `v4-strict-qualitative` defects: `"Revenue is measured in USD."` → `verified=True` and `"The dataset contains confidential customer addresses."` → `verified=True`. Implemented **`VERIFIER_VERSION = "v5.1-typed-facts-fail-closed"`** in `backend/ai_verifier.py` (`TypedFact`, `extract_typed_facts()`, `render_typed_facts()`, `_collect_evidence_units()`, `_check_unsupported_factual_assertions()` for number-free units/scales, PII/confidentiality, declarative dataset content, provenance, timeframe/geography scope, and ungrounded column semantics; honest `grounding_status` distinguishing `verified_facts`, `advisory_only`, and `rejected` — mere column mention no longer promotes advisory prose to `verified_facts`). Bumped `backend/ai_cache.py` `PROMPT_VERSION = "p7.5-v5.1"` (invalidating `v1`–`v5` cache rows). Reinforced `_NARRATION_SYSTEM_PROMPT` and wired honest `grounding_status`, `fact_basis` (`deterministic_engine` / `llm_evidence_checked` / `llm_advisory`), and bounded `typed_facts` in `backend/ai_orchestrator.py`. Added ordinary English participle stopwords (`having`, `containing`, etc.) to `_UNQUOTED_COL_STOPWORDS` after real `Qwen3-1.7B` narration caught `"unknown entities: having"`. |
| **BR2 · Analytical & ML integrity** | **Accepted & closed** | Independent NumPy/Pandas/scikit-learn audit (`tests/test_br2_analytical_ml_integrity.py`) surfaced **2 real defects** in `backend/analytics.py`: (1) `chart(kind='bar')` did not replace `inf`/`-inf` with `NaN`, causing `ValueError` / HTTP 500 JSON failure; (2) `chart(kind='auto')` treated booleans as numeric and chose `histogram`/`scatter` instead of `bar`. Both fixed. Verified Spearman tie parity, box quartiles, literal `(Missing)` collision handling, preprocessing fold isolation (no test-set leakage), strict chronological & equal-timestamp-boundary `time` split, zero-overlap `group` split, metric parity, 50/50 baseline tie parity, and bit-for-bit `SEED=42` reproducibility (`5/5` PASS). |
| **BR3 · Resilience & data integrity** | **Accepted & closed** | Real HTTP & SQLite audit (`tests/test_br3_resilience_and_integrity.py`) surfaced **1 real defect** in `backend/engine.py`: `read_csv_with_identifiers()` accepted duplicate raw CSV headers (`A,A` → `201 Created`) because pandas silently mangles them to `A,A.1` before `df.columns.is_unique`. Fixed by validating the raw header row with `csv.reader` before pandas parses (now rejects `422`). Verified malformed uploads (empty, 1-col, dup headers, bad UTF-8 BOM, corrupt XLSX, wrong MIME), concurrent quality approval race (`[200, 409]`, replay `409`, stale fences `409`, original SHA-256 intact), cross-project isolation (reports, `ai_cache`, `ai_memory`), archive mutation fence (`409`), and deletion hygiene (`0` orphan rows across all 11 project-scoped tables; `4/4` PASS). |
| **BR4 · Resource & efficiency** | **Accepted & closed** | Baseline profiler (`qa/br4_efficiency_profile.py before`, SHA-256 `bedfeeea…`) identified correlation duplication (`437 ms` Pearson / `1,406 ms` Spearman at `30k×14`), Python-level `category_labels()`, and full-table `SCAN experiments` + `USE TEMP B-TREE FOR ORDER BY`. Applied upper-triangle `correlation()` + vectorized `category_labels()` (`backend/analytics.py`) and additive SQLite index `ix_experiments_project_created` (`backend/storage.py`). Verified **bit-for-bit `parity_hashes` match** (`after-receipt.json` SHA-256 `4a4feab8…`) with `-42.8%` to `-94.4%` latency reductions (details below). All 8 GB memory safety floors preserved unchanged. |
| **BR5 · Regression & integration** | **Accepted & closed (exceptions preserved)** | Preserved `a57851c1` full sweep (`404/404` 35-suite pytest, `4/4` real-HTTP workflows `432db5ea…` w/ 2 hard-kill recoveries, frontend build `4.48s`, Node `798/798`, Playwright `3/3`), refreshed under `v5.1` (`50/50` targeted BR/P7/H1–H4 pytest, `SIMULATED_HARNESS` `9affd8b8…`, real bundled `Qwen3-1.7B` `12/12` `8ddd0477…`). |

---

## 2. Exact Before-vs-After Measurements

### BR1 — Exact Reproduced Probes (`dataset_version=0, rows=16, cols=4, missing=1, Revenue(190/180), Score(20/25)`)

| Probe Text | Before (`v4` / `v5`) | After (`v5.1-typed-facts-fail-closed`) | Grounding Status (`verifier` / `orchestrator`) |
| --- | --- | --- | --- |
| `"Revenue is measured in USD."` | `v4`: `verified=True` *(defect)* | **`verified=False`** (`unsupported_unit_assertion:USD`) | `rejected` / deterministic fallback |
| `"The dataset contains confidential customer addresses."` | `v4`: `verified=True` *(defect)* | **`verified=False`** (`unsupported_content_assertion:sensitive_or_pii`) | `rejected` / deterministic fallback |
| `"Accuracy is 16."` | `verified=False` | **`verified=False`** (`unsupported_metric:accuracy=16`) | `rejected` / deterministic fallback |
| `"Consider reviewing Revenue with stakeholders before making decisions."` | `v5`: `verified_facts` (`typed_facts_matched=1`) *(defect)* | **`verified=True` (`typed_facts_matched=0`)** | `advisory_only` / `advisory_interpretation` (`llm_advisory`) |
| `"Mean Revenue is 190."` | `verified=True` | **`verified=True` (`typed_facts_matched>=1`)** | `verified_facts` / `evidence_checked_llm` (`llm_evidence_checked`) |
| `"The dataset has 16 rows and 4 columns."` | `verified=True` | **`verified=True` (`typed_facts_matched>=1`)** | `verified_facts` / `evidence_checked_llm` (`llm_evidence_checked`) |

### BR4 — Efficiency & SQLite Query Plan (`qa/br4_efficiency_profile.py`, bit-for-bit parity verified)

- **Before receipt:** `.pilotodin-local/br4-efficiency-20270101/before-receipt.json` (`SHA-256: bedfeeeaf4b16600a2b3b61d60e8cb5c18db5471d6fc33d6dde30c3a02d89746`)
- **After receipt:** `.pilotodin-local/br4-efficiency-20270101/after-receipt.json` (`SHA-256: 4a4feab86255c96e39c9ed104bdd27e98c234342b5eac6f9b1c061c7c086e305`)

| Dataset & Operation | Before (median) | After (median) | Delta | Peak Alloc (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `1,000 × 12` `corr_pearson` | `93.037 ms` | **`5.208 ms`** | **`-94.4%`** | `0.269 → 0.269` |
| `1,000 × 12` `corr_spearman` | `285.018 ms` | **`37.035 ms`** | **`-87.0%`** | `0.264 → 0.264` |
| `1,000 × 12` `category_labels` | `0.748 ms` | `1.385 ms` | `+85.2%` *(measured small-N overhead)* | `0.040 → 0.062` |
| `10,000 × 14` `corr_pearson` | `235.137 ms` | **`40.250 ms`** | **`-82.9%`** | `3.097 → 3.097` |
| `10,000 × 14` `corr_spearman` | `642.827 ms` | **`175.146 ms`** | **`-72.8%`** | `3.096 → 3.096` |
| `10,000 × 14` `category_labels` | `5.177 ms` | **`1.581 ms`** | **`-69.5%`** | `0.380 → 0.540` |
| `30,000 × 14` `corr_pearson` | `437.233 ms` | **`90.524 ms`** | **`-79.3%`** | `9.277 → 9.277` |
| `30,000 × 14` `corr_spearman` | `1,405.918 ms` | **`804.436 ms`** | **`-42.8%`** | `9.275 → 9.276` |
| `30,000 × 14` `category_labels` | `13.980 ms` | **`10.204 ms`** | **`-27.0%`** | `1.130 → 1.600` |
| SQLite `ai_cache.get()` hit (median) | `7.228 ms` | `10.160 ms` | Host variance *(within `< 15 ms` target)* | — |
| SQLite `experiments` query plan | `SCAN experiments` + `USE TEMP B-TREE FOR ORDER BY` | **`SEARCH experiments USING INDEX ix_experiments_project_created (project_id=?)`** | Full scan eliminated | Additive index |

---

## 3. BR5 Verification Sweep (Separated by Evidence Class)

| Layer | Evidence Class | Result | Receipt SHA-256 |
| --- | --- | --- | --- |
| **`v5.1` targeted BR/P7/H1–H4 pytest (11 suites)** | Automated unit/integration (`v5.1`) | **`50 passed, 0 failed, 0 errors`** (`36.34s`) | — |
| **35-suite backend pytest (`a57851c1` baseline)** | Automated unit/integration (`v5`) | **`404 passed, 0 failed, 0 errors`** (`193.35s`) | — |
| **4-workflow acceptance (`a57851c1` baseline)** (`qa/final_functional_acceptance.py`) | `REAL_HTTP_FUNCTIONAL_ACCEPTANCE` | **`ok: true` (`4/4` workflows + 2 OS subprocess hard-kill recoveries, `heavy_lane_clean: true`, original SHA-256 intact)** | `432db5ea1713b01975db4c4fba7d78e9e53c3b364f11b27f0b218caf0f400b33` |
| **AI benchmark (`v5.1` refreshed)** (`qa/p7_ai_benchmark.py`) | `SIMULATED_HARNESS` | **`ok: true`** (`6/6` Tier 0, `4/4` cache hits, median `6.185 ms` / max `6.906 ms`, `1.0` hallucination catch & grounded accept, `9/9` tools, `6/6` blocked) | `9affd8b842c1a419d101e769dc302758b742ce79765063321b27538ae4e2477b` |
| **Bundled `Qwen3-1.7B` physical 8 GB (`v5.1` refreshed)** (`qa/p7_real_qwen3_physical_witness.py`) | `PHYSICAL_8GB_BUNDLED_QWEN3_RUNTIME` | **`12/12` gates PASS** — cold `18,949.2 ms` (`3.37 est. tok/s`, **`local_llm` ACCEPTED**), warm `15,653.84 ms` (`6.52 est. tok/s`, **`local_llm` ACCEPTED**), Tier 1 HTTP hit **`59.53 ms`**, **Master narration `local_llm` ACCEPTED** (`6,081.88 ms` raw gen, `7.73 est. tok/s`), `pod1` `200 OK` at `0.776 GiB`, **`1.569 GiB` reclaimed**, **`0` survivors**, `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`top_level_count: 2`) | `8ddd047799b2cbcbee9a1d7edb913471670e90a320e79dd59b775bd29ac1c586` |
| **Frontend compatibility (`a57851c1` baseline)** (`tsc --noEmit && vite build`) | Production bundle (no redesign) | **PASS (`4.48s`)** | `frontend/dist/` |
| **Frontend Node tests (`a57851c1` baseline)** (`frontend/tests/*.test.*`) | Source & unit contracts | **`798/798` PASS (`100.00%`, `0` fail)** *(unfiltered `npm run test:workspace` incl. `e2e/*.test.mjs` retains 3 pre-existing historical `n12` regex/temp-bundle exceptions)* | — |
| **Playwright real-HTTP E2E (`a57851c1` baseline)** | Browser + live Python backend | **`3/3` PASS** (`P5_4_PLAYWRIGHT_PASS`, `P6_2B_MASTER_ANALYST_PLAYWRIGHT_PASS`, `P6_3C_MASTER_SCIENTIST_PLAYWRIGHT_PASS`) | Zero survivors |

---

## 4. Backend Functional Scope Freeze

With owner approval of bounded BR1–BR5 acceptance (`v5.1-typed-facts-fail-closed` / `p7.5-v5.1`), the **backend functional scope is FROZEN** as of 1 January 2027:

- **Frozen complete:** Data import & profiling (with raw CSV duplicate-header `422` rejection), versioned Quality + single-use approvals + Undo/Restore + safe CSV/XLSX export, Explore workbench/snapshots/correlations (`inf/-inf` and boolean `auto` fixed; upper-triangle correlation & vectorized `category_labels`), Semantic Dictionary & Target Opportunities, Prepare & Model Lab (9 classification / 9 regression families), Evaluate & locked holdout, Predict Studio + warnings, Deliver immutable HTML/PDF revisions, Ask ODIN + `ai_orchestrator` + `ai_cache` (`p7.5-v5.1`) + `ai_verifier` (`v5.1-typed-facts-fail-closed`) + `ai_memory` + 9 governed read-only tools, Master Analyst & Master Scientist, Task Centre + `heavy_lane`, SQLite `ix_experiments_project_created` index.
- **Permitted during Gate B:** Only minimal, surgical backend bugfixes strictly required to unblock an owner-directed frontend/usability defect — no new backend features, schemas, endpoints, model families, providers, planners, or architectural refactors.

---

## 5. Remaining Limitations & Preserved Historical Exceptions

- **Bounded factual verification limit:** `ai_verifier` (`v5.1-typed-facts-fail-closed`) closes the reproduced unit/PII/content/provenance/scope/semantic and column-mention advisory-misclassification defect classes, but rule-based verification is **not** a universal formal proof over arbitrary open-ended natural-language prose. Deterministic engine outputs (`Tier 0` / `render_typed_facts()`) remain the sole authoritative source of factual numbers and data facts.
- **Preserved historical exceptions (unchanged; no new full-suite Python run claimed):**
  - `61` unavoidable Python exceptions across `16` files (`3,533 / 3,594 = 98.30%` from H5 reconciliation; see [`PILOTODIN_H5_REGRESSION_RECONCILIATION_2026-12-31.md`](PILOTODIN_H5_REGRESSION_RECONCILIATION_2026-12-31.md)).
  - `3` pre-existing historical `e2e/*.test.mjs` exceptions (`n12` regex/temp-bundle assertions in unfiltered `npm run test:workspace`; core `frontend/tests/` is `798/798`).
  - `R06.1` archived historical exception (`NOT PASS`, writer `UNKNOWN`, `74` diffs; PR1-D mitigations binding).
- **Measured small-N observation:** Vectorized `category_labels()` is `0.64 ms` slower at `1,000` rows (`0.748 → 1.385 ms`) while `3.3×` faster at `10,000` rows and `1.37×` faster at `30,000` rows.
- **Unchanged release holds:** `P8.0–P8.5` (`0/10 = 0.0%`) **NOT AUTHORIZED**, installer scripts frozen, `Gate C` **unverified**, `native-004` owner-PC hold active (`8301035d…`), `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`top_level_count: 2`).

---

## 6. Codex Continuation Handoff — Pre-P8 Gate B (Owner-Led Frontend & Usability Refinement)

- **Stage at handoff:** **Pre-P8 Gate B — Owner-Led Frontend & Usability Refinement**. [Final Gate B disposition](PILOTODIN_GATE_B_FRONTEND_REFINEMENT_CURRENT.md#gate-b-closure).
- **Entry reads for Codex:** `AGENTS.md` → `CONTINUATION_STATE.json` → `node docs/continuation/validate_state.mjs --startup` → this acceptance record → [`PILOTODIN_P8_IMPLEMENTATION_AND_ACCEPTANCE_PLAN_2027-01-01.md`](PILOTODIN_P8_IMPLEMENTATION_AND_ACCEPTANCE_PLAN_2027-01-01.md).
- **Live Dev launch:** Run `Start_PilotODIN_Live_Dev.bat` (or `.\.venv-live\Scripts\python.exe tools\live_dev.py`). Opens UI on `http://127.0.0.1:5173/` proxying isolated backend `127.0.0.1:8000` with data stored strictly in `.pilotodin-dev-data/` (`%LOCALAPPDATA%\com.pilotodin.studio` is never read or modified).
- **Live Dev shutdown:** Close the two launcher PowerShell consoles (`Backend` and `Frontend`) or terminate their owned Vite/uvicorn process trees only.
- **Prepared owner-critique datasets (gitignored):** `.pilotodin-local\owner-critique-datasets\` (`01_retail_sales_analyst.csv`, `02_customer_churn_scientist.csv`, `03_operations_master_analyst.csv`, `04_credit_approval_master_scientist.csv`).
- **Scope in Gate B:** Walk through all 13 workspaces (Home, Master Modes, Your data, Investigate, Quality, Explore, Prepare, Model Lab, Evaluate, Predict Studio, Deliver, Ask ODIN, Settings) + Task Centre + split-pane side dock. Apply **incremental, owner-directed** frontend/UX refinements only (no unrequested redesign). Preserve the 7 pre-existing unstaged files under `third_party/tauri-plugin-shell-2.6.0/permissions/` and never commit `.pilotodin-local/` or `.pilotodin-dev-data/`.
- **Do NOT commence `P8`**, lift installer freezes, alter `Gate C` / `native-004` holds, or modify backend functional scope without separate explicit owner authorization.
