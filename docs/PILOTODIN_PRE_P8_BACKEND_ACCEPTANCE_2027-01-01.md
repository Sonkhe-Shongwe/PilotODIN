# PilotODIN | Pre-P8 Backend Refinement Acceptance Record (BR1–BR5, 1 January 2027)

Status: **BR1–BR5 COMPLETE & VERIFIED — READY FOR OWNER BACKEND ACCEPTANCE REVIEW (Gate B Frontend Critique & P8 Packaging Remain Deferred/Held)**

- **Baseline HEAD reconciled:** `7eaebb8741671de8c06711e7c8cb23600e02b7a4` (`feature/live-dev-workspace-20261023`, `0 0` with `origin`).
- **Preserved closures & holds:** `P0–P7` closed for bounded development (`P7 = 10/10 = 100.0%`), Gate A functional baseline recorded ([`PILOTODIN_FINAL_FUNCTIONAL_ACCEPTANCE_2027-01-01.md`](PILOTODIN_FINAL_FUNCTIONAL_ACCEPTANCE_2027-01-01.md)), **`P8.0–P8.5` (`0/10 = 0.0%`) NOT AUTHORIZED**, installer frozen, `Gate C` unverified, `native-004` held (`8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998`), `R06.1` archived historical exception (NOT `PASS`), `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`top_level_count: 2` before/after).
- **No frontend redesign, no new providers, no new model families, no third permanent planner, no installers.**

---

## 1. Workstream Dispositions (`BR1–BR5`)

| Workstream | Disposition | Summary of Finding & Verified Fix |
| --- | --- | --- |
| **BR1 · AI factual grounding** | **Corrected and verified** | Reproduced exact `v4-strict-qualitative` defects: `"Revenue is measured in USD."` → `verified=True` and `"The dataset contains confidential customer addresses."` → `verified=True`. Implemented **`VERIFIER_VERSION = "v5-typed-facts-fail-closed"`** in `backend/ai_verifier.py` (`TypedFact`, `extract_typed_facts()`, `render_typed_facts()`, `_collect_evidence_units()`, `_check_unsupported_factual_assertions()` for number-free units/scales, PII/confidentiality, declarative dataset content, provenance, timeframe/geography scope, and ungrounded column semantics; honest `grounding_status` distinguishing `verified_facts`, `advisory_only`, and `rejected`). Bumped `backend/ai_cache.py` `PROMPT_VERSION = "p7.5-v5"` (invalidating `v1`–`v4` cache rows). Reinforced `_NARRATION_SYSTEM_PROMPT` and added honest `grounding_status`, `fact_basis`, and bounded `typed_facts` in `backend/ai_orchestrator.py`. Added ordinary English participle stopwords (`having`, `containing`, etc.) to `_UNQUOTED_COL_STOPWORDS` after real `Qwen3-1.7B` narration caught `"unknown entities: having"`. |
| **BR2 · Analytical & ML integrity** | **Corrected and verified** | Independent NumPy/Pandas/scikit-learn audit (`tests/test_br2_analytical_ml_integrity.py`) surfaced **2 real defects** in `backend/analytics.py`: (1) `chart(kind='bar')` did not replace `inf`/`-inf` with `NaN`, causing `ValueError` / HTTP 500 JSON failure; (2) `chart(kind='auto')` treated booleans as numeric and chose `histogram`/`scatter` instead of `bar`. Both fixed. Verified Spearman tie parity, box quartiles, literal `(Missing)` collision handling, preprocessing fold isolation (no test-set leakage), strict chronological & equal-timestamp-boundary `time` split, zero-overlap `group` split, metric parity, 50/50 baseline tie parity, and bit-for-bit `SEED=42` reproducibility (`5/5` PASS). |
| **BR3 · Resilience & data integrity** | **Corrected and verified** | Real HTTP & SQLite audit (`tests/test_br3_resilience_and_integrity.py`) surfaced **1 real defect** in `backend/engine.py`: `read_csv_with_identifiers()` accepted duplicate raw CSV headers (`A,A` → `201 Created`) because pandas silently mangles them to `A,A.1` before `df.columns.is_unique`. Fixed by validating the raw header row with `csv.reader` before pandas parses (now rejects `422`). Verified malformed uploads (empty, 1-col, dup headers, bad UTF-8 BOM, corrupt XLSX, wrong MIME), concurrent quality approval race (`[200, 409]`, replay `409`, stale fences `409`, original SHA-256 intact), cross-project isolation (reports, `ai_cache`, `ai_memory`), archive mutation fence (`409`), and deletion hygiene (`0` orphan rows across all 11 project-scoped tables; `4/4` PASS). |
| **BR4 · Resource & efficiency** | **Corrected and verified** | Baseline profiler (`qa/br4_efficiency_profile.py before`, SHA-256 `bedfeeea…`) identified correlation duplication (`437 ms` Pearson / `1,406 ms` Spearman at `30k×14`), Python-level `category_labels()`, and full-table `SCAN experiments` + `USE TEMP B-TREE FOR ORDER BY`. Applied upper-triangle `correlation()` + vectorized `category_labels()` (`backend/analytics.py`) and additive SQLite index `ix_experiments_project_created` (`backend/storage.py`). Verified **bit-for-bit `parity_hashes` match** (`after-receipt.json` SHA-256 `4a4feab8…`) with `-42.8%` to `-94.4%` latency reductions (details below). All 8 GB memory safety floors preserved unchanged. |
| **BR5 · Regression & integration** | **PASS (with preserved exceptions)** | Full sequential verification across 35 backend pytest suites (`404/404` PASS), 4-workflow real-HTTP acceptance (`4/4` PASS + 2 OS subprocess hard-kill recoveries), simulated AI benchmark (`ok: true`), real bundled `Qwen3-1.7B` physical 8 GB witness (`12/12` PASS under `v5`), frontend compatibility build (`4.48s`), `frontend/tests/` Node (`798/798` PASS), and 3/3 Playwright E2E (`P5_4`, `P6_2B`, `P6_3C`). |

---

## 2. Exact Before-vs-After Measurements

### BR1 — Exact Reproduced Probes (`dataset_version=0, rows=16, cols=4, missing=1, Revenue(190/180), Score(20/25)`)

| Probe Text | Before (`v4-strict-qualitative`) | After (`v5-typed-facts-fail-closed`) | Grounding Status |
| --- | --- | --- | --- |
| `"Revenue is measured in USD."` | `verified=True` *(defect)* | **`verified=False`** (`unsupported_unit_assertion:USD`) | `rejected` |
| `"The dataset contains confidential customer addresses."` | `verified=True` *(defect)* | **`verified=False`** (`unsupported_content_assertion:sensitive_or_pii`) | `rejected` |
| `"Accuracy is 16."` | `verified=False` | **`verified=False`** (`unsupported_metric:accuracy=16`) | `rejected` |
| `"Mean Revenue is 190."` | `verified=True` | **`verified=True`** | `verified_facts` |
| `"The dataset has 16 rows and 4 columns."` | `verified=True` | **`verified=True`** | `verified_facts` |
| Pure advisory guidance (no factual assertion) | `verified=True` | **`verified=True`** *(honestly labeled)* | `advisory_only` / `advisory_interpretation` |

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
| **35-suite backend pytest** | Automated unit/integration | **`404 passed, 0 failed, 0 errors`** (`193.35s`) | — |
| **4-workflow acceptance** (`qa/final_functional_acceptance.py`) | `REAL_HTTP_FUNCTIONAL_ACCEPTANCE` | **`ok: true` (`4/4` workflows + 2 OS subprocess hard-kill recoveries, `heavy_lane_clean: true`, original SHA-256 intact)** | `432db5ea1713b01975db4c4fba7d78e9e53c3b364f11b27f0b218caf0f400b33` |
| **AI benchmark** (`qa/p7_ai_benchmark.py`) | `SIMULATED_HARNESS` | **`ok: true`** (`6/6` Tier 0, `4/4` cache hits, median `6.622 ms` / max `10.092 ms`, `1.0` hallucination catch & grounded accept, `9/9` tools, `6/6` blocked) | `537e79fe425efd69c3d5f8b6719f09e0bf93f026a61533ec0e9e3e1e0a6448f1` |
| **Bundled `Qwen3-1.7B` physical 8 GB** (`qa/p7_real_qwen3_physical_witness.py`) | `PHYSICAL_8GB_BUNDLED_QWEN3_RUNTIME` | **`12/12` gates PASS** — cold `16,981.09 ms` (`3.92 est. tok/s`, **`local_llm` ACCEPTED**), warm `16,212.35 ms` (`row_count!=1` caught → safe fallback), Tier 1 HTTP hit **`69.59 ms`**, **Master narration `local_llm` ACCEPTED** (`5,415.89 ms` raw gen, `8.68 est. tok/s`), `pod1` `200 OK` at `0.73 GiB`, **`1.583 GiB` reclaimed**, **`0` survivors**, `%LOCALAPPDATA%\com.pilotodin.studio` untouched (`top_level_count: 2`) | `191b19c807f9abfcefe78be8bb542ec846f6011a81ed79ccc5c10fc55596d623` |
| **Frontend compatibility** (`tsc --noEmit && vite build`) | Production bundle (no redesign) | **PASS (`4.48s`)** | `frontend/dist/` |
| **Frontend Node tests** (`frontend/tests/*.test.*`) | Source & unit contracts | **`798/798` PASS (`100.00%`, `0` fail)** *(preserved historical note: unfiltered `npm run test:workspace` incl. `e2e/*.test.mjs` has 3 pre-existing historical `n12` regex/temp-bundle exceptions)* | — |
| **Playwright real-HTTP E2E** | Browser + live Python backend | **`3/3` PASS** (`P5_4_PLAYWRIGHT_PASS`, `P6_2B_MASTER_ANALYST_PLAYWRIGHT_PASS`, `P6_3C_MASTER_SCIENTIST_PLAYWRIGHT_PASS`) | Zero survivors |

---

## 4. Residual Limitations & Preserved Exceptions

- **Bounded factual verification limit:** `ai_verifier` (`v5-typed-facts-fail-closed`) closes the reproduced unit/PII/content/provenance/scope/semantic defect classes and enforces honest `grounding_status` labels, but rule-based verification is **not** a universal formal proof over arbitrary open-ended English prose. Deterministic engine outputs (`Tier 0` / `render_typed_facts()`) remain the sole authoritative source of factual numbers and data facts.
- **Preserved historical exceptions (unchanged, no new full-suite Python run claimed):** `61` unavoidable Python exceptions across `16` files (`3,533 / 3,594 = 98.30%` from H5 reconciliation), `3` historical `e2e/*.test.mjs` exceptions, and `R06.1` archived historical exception (`NOT PASS`).
- **Measured small-N observation:** Vectorized `category_labels()` is `0.64 ms` slower at `1,000` rows (`0.748 → 1.385 ms`) while `3.3×` faster at `10,000` rows and `1.37×` faster at `30,000` rows.
- **Next step:** Owner review & acceptance of this BR1–BR5 backend checkpoint. Only after backend acceptance, resume **Gate B** (owner-led frontend critique across all 13 workspaces + Task Centre). **`P8` (`0/10`), installer freeze, `Gate C` unverified, and `native-004` hold remain unchanged.**
