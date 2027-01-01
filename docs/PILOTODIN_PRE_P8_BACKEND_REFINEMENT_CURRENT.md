# PilotODIN | Pre-P8 backend reliability and product refinement

Owner direction, 1 January 2027: “do a full document health improvmenet and cleaning. first the we will start by continuing the backend improvemnt front end will be last”.

**Status (1 January 2027):** **CLOSED — OWNER-APPROVED BOUNDED BACKEND ACCEPTANCE & BACKEND FUNCTIONAL SCOPE FROZEN (`v5.1-typed-facts-fail-closed` / `p7.5-v5.1`)** ([Acceptance Record](PILOTODIN_PRE_P8_BACKEND_ACCEPTANCE_2027-01-01.md)). **ACTIVE:** **Pre-P8 Gate B — owner-led frontend and usability refinement (continuation in Codex)**. **Held:** P8 packaging/release (0/10, not authorized), installer freeze, Gate C unverified, native-004. This is a priority correction within the existing product-first scope, not a new numbered phase, formal acceptance denominator, or authorization for restricted execution.

## Verified baseline and limits

- Source checkpoint [`e2341738`](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/e2341738530b43644ded8ebdb7299353dd848e16/README.md); P0–P7 closed for bounded development. [Gate A record](PILOTODIN_FINAL_FUNCTIONAL_ACCEPTANCE_2027-01-01.md) is dated evidence, not a claim of production readiness.
- Reported Gate A: real HTTP workflows 4/4, 2 subprocess hard-kill recoveries; physical 8 GB bundled Qwen3 witness 12/12; core frontend 798/798, workspace 825/828 (3 historical exceptions), Playwright 3/3. Historical Python reconciliation 3533/3594 non-skipped (98.30%), 61 exceptions; no new full-suite run claimed.
- Independent direct execution of `backend/ai_verifier.py` from the source checkpoint, using dataset version 0, row_count 16, column_count 4, missing_cells 1, and columns Revenue(mean 190, median 180), Score(mean 20, median 25): “Revenue is measured in USD.” and “The dataset contains confidential customer addresses.” both return verified=True without supporting evidence. Positive controls “Mean Revenue is 190.” and “The dataset has 16 rows and 4 columns.” pass; “Accuracy is 16.” rejects. This bounded reproducible defect remains OPEN despite v4 hardening. Do not equate a regex verifier with universal factual verification.
- No new native, Windows, model or integration execution in this documentation checkpoint. Historical R06.1 remains EXCEPTION, not PASS.

## Execution priorities

| Workstream | Initial status | Acceptance / next action |
| --- | --- | --- |
| BR1 AI factual grounding | **Accepted & closed (`v5.1`)** | Exact probes (`USD`, `confidential customer addresses`) rejected under `v5.1-typed-facts-fail-closed` + `p7.5-v5.1` cache key + typed facts & honest `grounding_status` (`deterministic_verified` / `evidence_checked_llm` / `advisory_interpretation` with `fact_basis: llm_advisory`; mere column mentions no longer promote advisory text to `verified_facts`). Verified by `test_br1_ai_factual_grounding.py`, `50/50` targeted pytest, `SIMULATED_HARNESS` (`9affd8b8…`), and real bundled `Qwen3-1.7B` (`12/12`, `8ddd0477…`). |
| BR2 Analytical and ML integrity | **Accepted & closed** | Fixed `analytics.py` `bar` `inf/-inf` JSON failure and boolean `kind='auto'` routing. Independent reference parity, fold isolation, split governance, tie parity & `SEED=42` reproducibility verified (`test_br2_analytical_ml_integrity.py` `5/5`). |
| BR3 Resilience and integrity | **Accepted & closed** | Fixed `engine.py` raw CSV duplicate-header detection (`A,A` → `422` before pandas mangling). Concurrent approvals (`[200, 409]`), replay/stale fences, cross-project isolation, archive fence & `0`-orphan deletion verified (`test_br3_resilience_and_integrity.py` `4/4`). |
| BR4 Resource/efficiency | **Accepted & closed** | Bit-for-bit parity verified (`before` `bedfeeea…` → `after` `4a4feab8…`): Pearson `-79.3%` to `-94.4%`, Spearman `-42.8%` to `-87.0%`, `category_labels` `-69.5%` (`10k`) / `-27.0%` (`30k`), SQLite `experiments` moved from full `SCAN` + temp B-tree sort to `ix_experiments_project_created` index. |
| BR5 Regression and integration | **Accepted & closed (exceptions preserved)** | `a57851c1` baseline (`35` suites `404/404`, `REAL_HTTP` `432db5ea…` `4/4` + 2 hard-kill recoveries, build `4.48s`, Node `798/798`, Playwright `3/3`) + `v5.1` refreshed (`50/50` targeted pytest, `SIMULATED_HARNESS` `9affd8b8…`, `PHYSICAL` Qwen3-1.7B `8ddd0477…` `12/12`). `61` Python & `3` historical `e2e/*.test.mjs` exceptions preserved. |

Use approved synthetic/generated datasets; no owner data, arbitrary code execution by AI, unrestricted cloud transmissions, new providers or third permanent planner. No new model families or features absent a demonstrated necessary correction. Prefer existing tools and test suites. No arbitrary stress on owner PC, process termination, native build, installer, new model acquisition or consequential execution outside applicable authority. Stop when a separate grant or evidence is needed; name the exact blocker.

## Exit and sequencing

1. Finish BR1 then advance highest material confirmed gaps across BR2–BR5. Report each disposition (PASS, corrected and verified, measured limitation, deferred with rationale, or blocked). No invented progress percentages.
2. Present verified backend checkpoint and residual risks for owner review. Only after backend acceptance, return to Gate B: owner personally critiques all 13 workspaces and Task Centre; Codex applies incremental UX changes. No decorative redesign now; only essential compatibility fixes needed for backend correctness.
3. After user-led frontend refinement and final integrated regression, request separate explicit P8 authorization per [P8 plan](PILOTODIN_P8_IMPLEMENTATION_AND_ACCEPTANCE_PLAN_2027-01-01.md). Keep Gate C independent, native-004 held and installer frozen.

## Documentation health and ownership

Inventory of baseline Git tree: 3,187 entries, 1,103 non-third-party Markdown files, 1,077 under docs/. Historical records are retained, not mass deleted or globally marked current. Read [AGENTS](../AGENTS.md), [continuation state](../CONTINUATION_STATE.json), this active plan, [current status](PROJECT_STATUS_CURRENT.md) and [P8 plan](PILOTODIN_P8_IMPLEMENTATION_AND_ACCEPTANCE_PLAN_2027-01-01.md). [Index](DOCUMENTATION_INDEX.md) distinguishes current route from dated evidence. [Master specification](PILOTODIN_MASTER_SPECIFICATION_RECONSTRUCTED_2026-12-09.md) and [phase policy](PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md) retain governing requirements.

Baseline audit: README was still declaring P4 active; legacy handoff/index/roadmap routes advertised P4; Gate B prematurely active; P8 build text referenced verifier v2; live-state P6 percentage/signoff and P7 blueprint status were stale; a task.read scorecard blob pin differed from live HEAD. Reconcile current projections without erasing dated evidence or awarding new acceptance credit. Exact original files are available at [baseline tree](https://github.com/Sonkhe-Shongwe/PilotODIN/tree/e2341738530b43644ded8ebdb7299353dd848e16). This is an active-document health pass and full inventory, not a line-by-line review or proof of every historical record.
