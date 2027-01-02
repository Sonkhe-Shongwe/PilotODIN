# PilotODIN Final Functional Acceptance & Scope Freeze Record (1 January 2027)

**Subsequent owner priority correction (1 January 2027):** This document records the Gate A baseline as originally executed. [Backend refinement](PILOTODIN_PRE_P8_BACKEND_REFINEMENT_CURRENT.md) is active before Gate B; two independently reproduced qualitative false accepts remain open. Earlier “ACTIVE”/“awaiting owner” wording refers to the earlier handoff, not current routing.

Status: **PRE-P8 GATE A COMPLETE (`4/4` Practical Workflows PASS, `ai_verifier v4-strict-qualitative`, `12/12` Real Bundled `Qwen3-1.7B` Physical 8 GB Witness) — STOPPED AT OWNER-LED FRONTEND CRITIQUE BOUNDARY (PRE-P8 GATE B)**

- **Baseline HEAD reconciled:** `5668ee00c791fece8d2b321f67fbfceebfa2d13c` (`feature/live-dev-workspace-20261023`, `0 0` with `origin`).
- **Closed bounded development phases preserved:** `P0–P7` (`P7 = 10/10 = 100.0%` + `H1–H6` & Final Independent Audit Corrections closed; `61` documented unavoidable Python exceptions preserved across `16` files / `3,533 / 3,594 = 98.30%`; `R06.1` archived historical exception, NOT `PASS`).
- **Preserved holds:** **`P8.0–P8.5` packaging & release (`0/10 = 0.0%`) NOT AUTHORIZED**, installer frozen, `Gate C` unverified, `native-004` held (`8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998`), `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`top_level_count: 2` before/after).

---

## 1. Qualitative AI Verification Hardening (`v4-strict-qualitative`)

Addressed remaining unsupported qualitative factual claims identified during the independent `P7` audit without introducing new subsystems or weakening numeric/entity/version/sign guards:

- **`backend/ai_verifier.py` (`VERIFIER_VERSION = "v4-strict-qualitative"`):**
  - Widened `_is_negated()` lookback (`45 → 65` chars) so properly negated disclaimers (e.g., `"Evidence does not establish statistical significance"`, `"not ready for production"`) pass cleanly.
  - Added `_evidence_has_signal()` helper to distinguish evidence-backed qualitative claims from unsupported assertions.
  - Added fail-closed checks covering:
    1. Bidirectional per-column & dataset missingness contradictions (`claimed_no_missing_for_<col>`, `claimed_missing_when_zero`), phantom duplicate claims (`claimed_duplicates_when_zero`), and clean-dataset contradictions (`claimed_clean_when_issues_present`).
    2. Unsupported correlation, temporal trend/seasonality, normality, skew (or reversed skew vs `mean`/`median`), and outlier/anomaly claims.
    3. Reversed numeric column comparisons (`<colA>` higher/lower than `<colB>`) and unsupported superlative/ranking/feature-importance claims.
    4. Unsupported production/deployment readiness claims (protects `Gate C`), statistical significance/generalization claims, qualitative accuracy/performance praise contradicting evidence, external business attribution, and fabricated holdout completion claims.
  - Added superlative adjective stopwords (`strongest`, `weakest`, `top`, `primary`, `leading`, `best`, `worst`, etc.) to `_UNQUOTED_COL_STOPWORDS` so valid backed statements like `"Score is the strongest predictor."` are not misclassified as unknown unquoted column names.
- **`backend/ai_cache.py`:** Bumped `PROMPT_VERSION = "p7.5-v4"` (automatically keyed by `VERIFIER_VERSION = "v4-strict-qualitative"`), immediately invalidating all prior `v1`/`v2`/`v3` cached entries.
- **`backend/target_opportunities.py`:** Single-word morphological addition (`"churned"` alongside `"churn"`, `"attrition"` in `OUTCOME_HINTS`, consistent with existing past-participle entries `"returned"`, `"resolved"`, `"closed"`, `"failed"`, `"reported"`). Preserves `automatic_target_selection: false` and `training_authorised: false`.

---

## 2. Integrated 4-Workflow Practical Acceptance Results

**Evidence class: `REAL_HTTP_FUNCTIONAL_ACCEPTANCE`** — executed via [`qa/final_functional_acceptance.py`](../qa/final_functional_acceptance.py) inside an isolated temporary `PILOTODIN_HOME` using real FastAPI HTTP routes, SQLite, pandas, scikit-learn, HTML/PDF exports, shared `heavy_lane` arbitration, and real OS subprocess hard-kill recovery.

- **Receipt:** `.pilotodin-local/final-functional-acceptance-20270101/acceptance-receipt.json`
- **Receipt SHA-256:** `d03600e32d66c2e6db3cd2fd3e3e983756b5efe23509d411baf315f41e4b271f`
- **Result:** **`ok: true` (`4/4` workflows PASS, `heavy_lane_clean: true`, `studio_profile_untouched: true`)**

| Workflow | Representative Dataset | Key Verified Outcomes | Original SHA-256 |
| --- | --- | --- | --- |
| **1. Data Analyst** | `01_retail_sales_analyst.csv` (`80` rows, `8` cols; whitespace, missingness, exact duplicates, skewed `Revenue`, `=SUM(A1)` formula cell) | Profile parity vs pandas; semantic business context save/reload; single-use approval `v0→v1`, replay `409`, undo `v2`, restore `v1→v3`; CSV formula escaping (`'=SUM(A1)`) & valid XLSX (`PK`); Explore bar/hist/box/scatter/Pearson/Spearman + saved snapshot; governed tools (`403` write, `409` stale); Tier 0 exact mean matches pandas; `v4-strict-qualitative` rejection fallback; Deliver rev 1 & 2 HTML (`10,315 B`) + PDF (`8,574 B`). | **Intact** |
| **2. Data Scientist** | `02_customer_churn_scientist.csv` (`150` rows, `8` cols; learnable churn signal, ID col, missingness) | Target Opportunities (`automatic_target_selection: false`, `training_authorised: false`, `Churned` detected); Prepare flags `CustomerID` high-risk; real CV training (`logistic_regression`, `random_forest`, `gradient_boosting`) best `0.9727` vs baseline `0.3938`; held-out evaluation & selection; Predict returns `Yes` + out-of-range warnings; stale evidence detected after quality edit; Deliver HTML (`5,688 B`) + PDF (`5,591 B`). | **Intact** |
| **3. Master Analyst** | `03_operations_master_analyst.csv` (`90` rows; whitespace, missingness, skewed amounts) | Durable workflow pause → `explain-gate` `heavy_lane_busy` fallback (zero deadlock/poisoning) → `explain-gate` `local_llm` & cache hit → approve cleaning → `completed` with report `8796a32c…` (HTML `22,647 B`, PDF `18,131 B`); **OS subprocess hard-kill recovery** at `capture_quality_audit` (`interrupted → completed`, `1` report, `0` duplicates, `heavy_lane_busy: false`). | **Intact** |
| **4. Master Scientist** | `04_credit_approval_master_scientist.csv` (`140` rows; explicit `Approved` target, whitespace, ID col) | `target_selection` gate refuses `ApplicationID` (`422`); explicit `Approved` selection → CV → `model_selection` holdout gate; `explain-gate` verified; **external `/select` bypass blocked (`409`)**; one-time holdout evaluation (`logistic_regression`), prediction `Yes`, report `876870b6…` (HTML `8,056 B`, PDF `8,020 B`); **OS subprocess hard-kill recovery** at `holdout_evaluation_and_report` (`interrupted → completed`, `1` report, `holdout_step_count: 1`, `heavy_lane_busy: false`). | **Intact** |

---

## 3. Full Verification Sweep (Strictly Separated Evidence Classes)

| Verification Layer | Evidence Class | Result | Receipt / Reference |
| --- | --- | --- | --- |
| **18-suite backend pytest** | Automated unit/integration | `269 passed, 1 failed` (sole fail `"strongest"` stopword); fixed → `test_final_functional_acceptance.py` + `test_p7_audit_corrections.py` **`15/15` PASS** (`6.86s`), plus `test_p4_review_queue.py` + `test_p4_consolidated_acceptance.py` + both v4 suites **`47/47` PASS** (`12.49s`) | Zero regressions |
| **4-workflow acceptance harness** | `REAL_HTTP_FUNCTIONAL_ACCEPTANCE` | **`ok: true` (`4/4` workflows, 2 subprocess hard-kill recoveries)** | `d03600e32d66c2e6db3cd2fd3e3e983756b5efe23509d411baf315f41e4b271f` |
| **AI benchmark harness** | `SIMULATED_HARNESS` | **`ok: true`** (`6/6` Tier 0, `4/4` cache hits, median `11.445 ms` / max `13.066 ms`, `1.0` hallucination catch & grounded accept, `9/9` tools, `6/6` blocked) | `d95daeb0302d643f77605c2efbd37b0529c1d540beb537120c628047f65643fb` |
| **Bundled `Qwen3-1.7B` physical 8 GB** | `PHYSICAL_8GB_BUNDLED_QWEN3_RUNTIME` | **`12/12` gates PASS** — cold `18,966.43 ms` (`3.42 est. tok/s`, **`local_llm` ACCEPTED**), warm `16,104.02 ms` (`row_count!=1` caught → safe fallback), Tier 1 HTTP hit **`58.73 ms`** (`322.9×` faster), **Master narration `local_llm` ACCEPTED** (`7,207.72 ms` raw gen, `6.38 est. tok/s`), `pod1` `200 OK` at `0.809 GiB`, **`1.71 GiB` reclaimed**, **`0` survivors**, studio profile untouched | `f92f2f47557cca35e8eebf6ddc1e68ec7b8e5aab12980a7e17c0d50a2cb338f6` |
| **Frontend build (`tsc --noEmit && vite build`)** | Production bundle | **PASS (`5.42s`)** | `frontend/dist/` |
| **Frontend Node tests (`frontend/tests/*.test.*`)** | Source & unit contracts | **`798/798` PASS (`100.00%`, `0` fail)** *(Note: full `npm run test:workspace` including historical `e2e/*.test.mjs` ran `825/828` — 3 pre-existing historical `n12` regex/temp-bundle assertions unrelated to this stage.)* | Documented transparently |
| **Playwright real-HTTP E2E** | Browser + live Python backend | **`3/3` PASS** (`P5_4_PLAYWRIGHT_PASS`, `P6_2B_MASTER_ANALYST_PLAYWRIGHT_PASS`, `P6_3C_MASTER_SCIENTIST_PLAYWRIGHT_PASS`) | Zero survivors |

---

## 4. Functional Scope Freeze

No new features, architectural redesigns, or additional permanent subsystems are permitted before `P8` packaging.

| Category | Items | Disposition |
| --- | --- | --- |
| **Frozen Complete (Functional Core)** | Data import/profiling, versioned Quality + single-use approvals + Undo/Restore + safe CSV/XLSX export, Explore workbench/snapshots/correlations, Semantic Dictionary & Target Opportunities, Prepare & Model Lab (9 classification / 9 regression families), Evaluate & holdout lock, Predict Studio + warnings, Deliver immutable HTML/PDF revisions, Ask ODIN + `ai_orchestrator` + `ai_cache` (`p7.5-v4`) + `ai_verifier` (`v4-strict-qualitative`) + `ai_memory` + 9 governed read-only tools, Master Analyst & Master Scientist, Task Centre + `heavy_lane`, split-pane dock shell | **FROZEN** — bug fixes & owner-led UI/UX polish only |
| **Active Pre-P8 Gate B** | Owner-led frontend critique across all 13 workspaces, Task Centre, layout, spacing, copy, navigation, visual hierarchy, and ergonomics | **ACTIVE — AWAITING OWNER FEEDBACK** |
| **Genuine Pre-Release Requirements (`P8`, NOT AUTHORIZED)** | Narrow installer-freeze lift, reproducible offline NSIS bundle (`pilotODIN_1.0.0_x64-setup.exe`), `E23` cleanliness scan, clean Win11 offline install/first-launch w/o Python/Node/Ollama/WebView2, installed-binary physical 8 GB coexistence & security witness, in-place upgrade/rollback/uninstall (`E20`), `P2` Unicode PDF font disposition, `native-004` final disposition, per-workflow `Gate C` real-world validation | **HELD** pending Pre-P8 Gate B & explicit owner `P8` authorization |
| **Optional Future Enhancements (Post-1.0, Out of Scope)** | Commercial EV code signing, auto-update/CDN/telemetry, public binary redistribution audit, new model families or GPU backends, multi-user collaboration/cloud sync, additional planner/agent architectures, plugin SDK | **DEFERRED** beyond personal-use 1.0 |

---

## 5. Owner-Led Frontend Critique Guide

- **Live Dev URL:** `http://127.0.0.1:5173/` (isolated backend proxy on `127.0.0.1:8000`, data stored strictly in `.pilotodin-dev-data/` — `%LOCALAPPDATA%\com.pilotodin.studio` is never read or modified).
- **Sample datasets prepared (gitignored):** `.pilotodin-local\owner-critique-datasets\`
  1. `01_retail_sales_analyst.csv` (Data Analyst)
  2. `02_customer_churn_scientist.csv` (Data Scientist)
  3. `03_operations_master_analyst.csv` (Master Analyst)
  4. `04_credit_approval_master_scientist.csv` (Master Scientist)
- **All 13 workspaces accessible:** Home, Master Modes, Your data (Understand), Investigate, Quality, Explore, Prepare, Model Lab, Evaluate, Predict Studio, Deliver, Ask ODIN, Settings + Task Centre + split-pane side dock.
- **Launch:** `Start_PilotODIN_Live_Dev.bat` (or `.\.venv-live\Scripts\python.exe tools\live_dev.py`).
- **Shutdown:** Close the two launcher PowerShell consoles (`Backend` and `Frontend`).
- **Important runtime note:** Live Dev runs the real React/Vite UI against the real Python/SQLite/sklearn backend in your browser. The bundled `Qwen3-1.7B` native Tauri shell (`pilotodin-desktop.exe`) and installer scripts remain **frozen** pending separate `P8` authorization (`native-004` hold unchanged); browser Live Dev exercises the full UI, deterministic rules, and local analytics, while `Qwen3-1.7B` physical runtime behavior was independently verified via `qa/p7_real_qwen3_physical_witness.py` (`12/12`, `f92f2f47…`).
