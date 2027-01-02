# P4 | Local-first migration macro 2

15 December 2026. Source-only reconciliation, not a product promotion or runtime admission.

## Actual source result

Live parent 056975c9e85ce0a6d2092bf9c83b672daf328bfc; merge base e62c12aeb2f32607591e4d11155d84edab026a6f; named hosted archive 28d3cc625dd66bef13c15a6b354d44206c48d40a; compared history diverged (archive +1, development +431). Archive changed 35 scoped files from merge base; 16 product/regression files selectively recovered because development still matched merge base (including one new publication module). Candidate [e711efdc6c3a88bf24c42a23c7f0a5e6f1a9708b](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/e711efdc6c3a88bf24c42a23c7f0a5e6f1a9708b), tree e1eaaa52b439701e7b9ddf6f778846e749c3845a, named ref `archive/p4-local-first-product-20261215` independently observed at exact commit. 16/16 expected changed blobs, 2979 other existing leaves preserved, zero deletion, zero workflow changes. Three newer live frontend real-HTTP test/config blobs preserved. Parked control d3da5f3d07e5671dcbb09880f89ee1b0c4fd5bb9 contains no additional unique product blobs relative to live/archive. Zero observed candidate branch workflow runs. Exact source list:

- `backend/analytics.py` — `c59f9e104bedbe6283c6a2be92d4e34cf8ad01ea`
- `backend/report_charts.py` — `5b5ec3e4feea71f1d7cd9aaf3f1d265098daaef8`
- `backend/reports.py` — `98174675a718ea2c22d4ea853ab0cac9490baa20`
- `desktop/verify_packaged_engine.py` — `dcf0304b0c23196861799023b8970a2023bd7c30`
- `frontend/src-tauri/src/dataset_file.rs` — `2f43a6eb6660daee8e17dca5ae2ecc4c09faaef5`
- `frontend/src-tauri/src/desktop_profile.rs` — `31c5c6639ce69d5527d954d67f64acbc63c8fd1a`
- `frontend/src-tauri/src/lib.rs` — `bbe1ef2d603ef74cb597a2d5885ed6359ed7d115`
- `frontend/src-tauri/src/publication_boundary.rs` — `873f081e0622e8bdae08076134473e6c34fd9219`
- `frontend/src-tauri/src/report_file.rs` — `af597da443c51fe502a481fb842accd1ebcd012a`
- `frontend/src-tauri/src/resource_integration_fixture.rs` — `cda092efd246dc90a9771d6d86a96aa41ee154f3`
- `frontend/src/App.tsx` — `a9798e3d54e28faff486b8063978960f55736c83`
- `frontend/src/UnifiedShell.tsx` — `311b88db988d7626367815da472a6e358f47f534`
- `tests/test_cf04_quality_commit_transaction.py` — `a444d476496fe765b5ba56fd9169c7ecba74ac4c`
- `tests/test_correlation_matrix.py` — `26771ac507694ecdead3c8b8806314e48ce38357`
- `tests/test_desktop_runner_process_smoke.py` — `9aa3adba176f109164db1bd0348da4fe207c5c1d`
- `tests/test_workspace_boundary.py` — `7b1150375f756a8d91c236b42d5cf9b2d0857b65`

Remaining archive QA assembly/smoke and 22 control-only tool differences are not blindly imported: absent historical hosted assembly paths and different hosted lifecycle/activation machinery are retained at their named refs; select only relevant non-hosted checks after dependency review in M03. No claims that candidate is compiled, tests pass, or old kits are compatible. Existing product baseline and all prior evidence/holds remain authoritative. Local unpushed work uninspected.

## Bounded local incremental route (preparation only)

Preserve original checkout and all ignored .pilotodin-local work. Codex first observes branch, tracked/untracked state, exact HEAD, toolchain, free memory/disk, lock identities and owned artifact receipts. Fetch exact named candidate ref without force, reset, stash, deletion, checkout replacement or external scratch. Follow AGENTS guarded fetch/ff-only rules for development branch; do not fast-forward to the archive candidate or run a native launch. Read-only planner `tools/rapid_hybrid_plan.py --expected-head <verified-live-head> --target e711efdc6c3a88bf24c42a23c7f0a5e6f1a9708b --task source` uses pinned prior component baselines; its route is advisory, no execution authority. Use existing scoped offline Build Doctor `tools/rapid_build_doctor.py --expected-head <verified-live-head>` only within original authority, no --publish. No command here is an owner-device grant. Current frontend, backend and Rust source changes invalidate automatic output reuse; preserve independently verified dependency/cache inputs after exact recipe/lock/toolchain/provenance checks. Rebuild only affected components after actual admission; no fresh downloads, blanket reinstall or historical regression replay. Existing `rapid_local_frontend_build.py --candidate` requires old rapid candidate scope, and native integration requires exact prior frontend/engine pins and native-004 absence; do not bypass those guards. M03 must reconcile current candidate-specific local build/reuse binding without weakening incident/data protection or resource limits. Target focused changed analytics/report/quality and native publication tests, then affected UI contracts; available agent checks first. Actual Windows build/test/native launch requires qualified local environment and applicable separate authority. No hosted activation or cache writes during migration.

## Disposition

M02 product-source reconciliation and bounded route preparation complete. M03: review fixed P4 gaps against named candidate, inspect retained QA/control evidence dependencies, adapt local source-only binding as needed and implement dependency-feasible product fixes with proportionate available verification. M04: lean execution-ready Codex Local handoff. Formal P4 14/20, source 15/17, parked Resume Engine engineering 6/10 and actual 2/5 unchanged. R02.5 next official target; no formal credit this macro. No estimate of official NEXT count without local qualification.
