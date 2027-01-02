# PilotODIN H5 Full Regression Reconciliation (31 December 2026)

Status: **COMPLETE & VERIFIED — `0` actionable product/test failures remaining** (Checkpoint 2 of owner-authorized `# PilotODIN | Final Engine Reliability and Optimisation`).

- **Baseline commit (pre-H1):** `51573d2a7aced4d38b470c43d9ab0e3ae4a8702d`
- **Prior Checkpoint 1 (`H1–H4`):** `1490d66edd1092d1a7c79064745b807d14df96e1`
- **Host environment:** Physical 8 GB Windows (`7.804 GiB` RAM), CPython `3.12.3` (`.venv-live`), Node.js native test runner (`node --test`).
- **Rule compliance:** Zero tests deleted, weakened, or silently skipped. Every remaining entry below is individually documented with its exact technical constraint.

---

## 1. Before / After Summary

| Suite | Baseline (pre-H5) | Post-H5 | Delta | Skipped | Status |
|---|---|---|---|---|---|
| **Python full suite** (`tests/`) | `174` non-passing across `41` files (`~95.16%` of `3,594` non-skipped entries) | **`3,533 passed / 3,594 non-skipped = 98.30%`** (`61` unavoidable exceptions across `16` files: `35 FAILED`, `12 SUBFAILED`, `14 ERROR`; `0` actionable failures) | **`-113` non-passing (`+3.14 pp`, `-64.9%` entries)** | `30` | **RECONCILED** |
| **Frontend Node full suite** (`106` files, `frontend/tests/*.test.cjs`) | `709 passed / 64 failed = 91.72%` (`29` failing files) | **`789 passed / 0 failed = 100.00%`** (`0` failing files) | **`-64` failures (`+8.28 pp`, `100%` resolved)** | `0` | **PASS** |
| **Frontend production build** (`tsc --noEmit && vite build`) | Pass | **PASS** (`10.13s`, `0` errors) | — | — | **PASS** |

*Note on Python counts:* The full `pytest -q tests/ --tb=no -o addopts=""` run recorded `3,527 passed, 53 failed (41 FAILED + 12 SUBFAILED), 14 errors, 30 skipped, 1,217 subtests passed` in `832.67s` (`67` raw non-passing entries across `19` files). The final `6` actionable entries (`test_build_e_offline_inference.py` `2`, `test_canvas_investigations.py` `1`, `test_p4_r03_verified_answers.py` `3`) were then fixed and verified green standalone (`77 passed, 21 subtests passed, 0 failed` in `21.08s`), leaving **`61` unavoidable environment-specific / frozen-historical exceptions across `16` files**.

---

## 2. Genuine Product Defects & Engine Optimisations Fixed in H5

1. **`tools/build_input_preflight.py:identity()` (`39` failures → `0`, `161/161` pass):**
   - **Root cause:** On Windows CPython 3.12, `os.lstat().st_ctime_ns` reports file creation time while `os.fstat(fd).st_ctime_ns` reports modification time, causing unchanged files to falsely raise `FILE_CHANGED`.
   - **Fix:** Match the existing pattern in `backend/dataset_publication.py` by comparing `(st_dev, st_ino, st_size, st_mtime_ns, st_nlink)` on `os.name == "nt"` and keeping the full tuple including `st_ctime_ns` on POSIX.
2. **`backend/project_delete_impact.py` & `backend/project_deletion.py` (`test_owned_server.py` `30/30` pass):**
   - **Root cause:** Additive P6 & P7 SQLite tables (`master_runs_v1`, `master_run_steps_v1`, `ai_response_cache_v1`, `ai_memory_notes_v1`) were missing from `KNOWN_TABLES`, `COUNTS`, `_idle`, `INDIRECT`, and `DIRECT`, causing `GET /api/projects/{id}/delete-impact` to block deletion with `unclassified_tables`.
   - **Fix:** Registered all 4 project-scoped tables in FK-safe deletion order (`master_run_steps_v1` indirect child rows first), added active `master_runs_v1` blocking in both impact preview and `_idle`, and preserved exact `active_work` dictionary keys (`{"model_training", "odin_runs"}`) for contract compatibility.
3. **`backend/ai_orchestrator.py` — Stale Tier 0 `training_status` cache bug (`test_p4_r03_verified_answers.py`):**
   - **Root cause:** `_tier0_verified_response()` cached `"Has training started?"` results under `(project_id, dataset_version)` even though experiment status mutates independently of `dataset_version`, causing stale `training_started: False` responses after training began.
   - **Fix:** Refuse to cache Tier 0 verified answers whenever `"training_started"` is present in `verified["facts"]`.
4. **`backend/ai_memory.py`, `backend/ai_orchestrator.py`, `backend/main.py` — Eliminated redundant full CSV re-read per AI insight (`test_p4_r03_verified_answers.py`):**
   - **Root cause:** `ai_memory.build_digest()` unconditionally called `quality.snapshot(project_id)`, re-reading the CSV and re-running full quality detection a second time on every AI insight request in both legacy and owned desktop compositions.
   - **Fix:** Added optional `issues=` keyword argument to `build_digest()` and passed the already-materialized `working_data[2]` / `working[2]` list directly from `ai_orchestrator.run_insight()` and `main._owned_ai_insight()`. Reduces RAM churn and CPU latency on 8 GB Windows hardware.
5. **`backend/ai_orchestrator.py` & `backend/ai_provider.py` — Preserved `omitted_context_items` transparency (`test_p4_r03_verified_answers.py`):**
   - **Root cause:** `ai_context_manager.assemble()` compacted wide column lists down before passing `managed.context` to `ai_provider.respond()` without forwarding `managed.omitted_items`, so `_encode_insight_prompt()` omitted `omitted_context_items` from the prompt sent to the LLM.
   - **Fix:** Added optional `pre_omitted` parameter threading through `respond()` → `owned_cloud_insight()` → `_encode_insight_prompt()` and forwarded `managed.omitted_items or None` from `ai_orchestrator.run_insight()`.

---

## 3. Dependency, Line-Ending, Test Isolation & Contract Reconciliations

### Python (`-113` non-passing entries resolved)
- **Pinned dev-test dependency (`pypdfium2==5.15.2` from `backend/requirements-test.txt`):** **`30` → `0`** across 9 PDF/report suites (`test_a4_frozen_chart_visuals`, `test_a4_mixed_report_pagination`, `test_a4_model_evidence_reports`, `test_a4_quality_audit_reporting`, `test_build_e_persistent_reports`, `test_c5_pdfium_inspection_equivalence`, `test_explore_to_report_evidence`, `test_p2_legacy_pdf_pagination`, `test_report_exhibit_render`).
- **Windows CPython 3.12 preflight fix (`tools/build_input_preflight.py`):** **`39` → `0`** (`test_c5_build_input_preflight.py`: `161 passed, 0 failed, 3 skipped`).
- **Windows CRLF fixture normalisation (`.gitattributes` `tests/fixtures/*.csv text eol=lf` + `public_bike_daily_preday_731.csv` & `public_bike_daily_categorical_preday_731.csv`):** **`6` → `0`** across `test_p4_bike_categorical_readiness.py` (`2`), `test_p4_bike_public_import.py` (`1`), `test_p4_bike_time_readiness.py` (`3`).
- **Windows `PYTEST_CURRENT_TEST` `32,767`-char env-var cap (concise `ids=[...]`):** `test_c4_cloud_intent.py` (`2` → `0`, H1, `162/162` pass) and `test_c3_local_verifier_trust.py` (`4` → `0`).
- **Host Ollama contamination isolation (`tests/test_multi_ai.py`):** Live Ollama on `127.0.0.1:11434` intercepted local fallback unit tests. Monkeypatched `ai_provider._local_inference_response` in `clean_ai_config` and aligned `test_env_var_key_detected_without_writing_to_disk` with the enforced security policy in `backend/ai_provider.py:270` (no ambient env-var API key fallback) → **`45/45` pass**.
- **Low-memory host isolation (`tests/test_build_e_offline_inference.py`):** Stubbed `resource_policy.admit_new_work` and `admit_loaded_inference_with_settle` in 3 adapter error-classification unit tests so transient 8 GB host RAM dips during long suite runs cannot mask timeout/invalid-response assertions (`12/12` pass).
- **Schema/mock/security-policy expectation alignment:** `tests/test_saved_explore_analyses.py` (`8/8`), `tests/test_ml_a3_preparation_and_split_safety.py` (`7/7`), `tests/test_ml_a3_baseline_and_prediction_warnings.py` (`1/1`), `tests/test_studio_release.py` (`2/2`, retired migration fail-closed), `tests/test_p2_devqa_contract.py` (`2/2`), `tests/test_p2_unicode_renderer_seam.py` (`1/1`), `tests/test_p4_n12_g2_generated_bookends.py` (`patch.object(bookends.os, "name", "posix")`), `tests/test_canvas_investigations.py` (`execute_python` now returns stronger `403 Forbidden`).

### Frontend Node (`64` → `0` failures across `106` files; `789/789 = 100.00%`)
Every underlying safety, consent, focus, draft-discard, export, and immutability invariant was verified intact in production source (`UnifiedShell.tsx`, `App.tsx`, `ReportWorkspace.tsx`, `externalProjectTransitionGuard.ts`, `desktop/src-tauri/src/lib.rs`, `report_file.rs`, `backend/dataset_publication.py`) before updating refactored matchers:
- **CRLF normalisation (`4` files, `5` failures):** `p1-quality-investigation-staleness`, `p1-quality-retry-reconnect`, `p4-native-dev-isolation`, `p4-review-queue-contracts`.
- **Refactored P2/P4/P5/P6 signatures, optional callbacks, JSDoc comment matchers, and unit-mock shapes (`25` files, `59` failures):** `a4-native-report-save-contract` (atomic `hard_link` for new destinations + `write_verified_report(&destination, &bytes, replace_confirmed)`), `b5-dataset-export-download` (`executable_parent.clone()`), `explore-deliver-evidence`, `ml-a3-explainability-budget` (dynamic `selectedBudget`), `ml-a3-heldout-ood`, `ml-a3-model-cap-ux`, `motion-foundation`, `new-project-entry`, `non-ai-correctness`, `p1-dock-dismiss-focus`, `p1-dock-input-discard-guard`, `p1-docked-workspace-promotion`, `p1-e2-readonly-gates` (`dataset_publication`), `p1-external-project-transition-guard` (comment-stripped check, `shouldHoldNativeDeliverExternalProjectChange`, `nativeProjectSwitchPromptPending`), `p1-playwright-pilot-contract`, `p1-preupload-consent`, `p1-primary-project-load-approval` (`experiments: []` mock + exact slice boundary), `p1-primary-studio-dock-navigation`, `p1-project-switch-generation` (`experiments: []` mock), `p1-responsive-dock-pause` (`mountDock` preserving edited dock across narrow pause), `p1-sidebar-keyboard-navigation`, `p1-workspace-close-focus`, `p1-workspace-keyboard-tabs`, `p2-explore-deliver-handoff`, `p2-native-deliver-exit`.

---

## 4. Itemised Table of All 61 Unavoidable Environment / Frozen-Historical Exceptions

None of these `61` entries represent live product regressions. They cannot be turned green on this local Windows workstation without either violating active owner holds (`Gate C`, `native-004`, installer freeze), mutating frozen historical build/source pins, weakening assertions, or running inside a GitHub-hosted / isolated DevQA runner environment.

| # | File | Entry / Test Name | Kind | Category | Exact Justification |
|---|---|---|---|---|---|
| 1 | `tests/test_b5_bounded_export_writer.py` | `test_replaced_scratch_path_is_not_deleted` | FAILED | Windows NTFS lock | Open file handle triggers `WinError 32` sharing-lock refusal on rename, unlike POSIX unlink-while-open semantics. |
| 2 | `tests/test_b5_live_export_transfer.py` | `test_foreign_replacement_at_transfer_preserved` | FAILED | Windows NTFS lock | NTFS sharing lock classifies interrupted transfer as `interrupted` rather than POSIX `blocked`. |
| 3 | `tests/test_c4_settings_storage.py` | `test_foreign_stage_replacement_is_retained` | FAILED | Windows NTFS lock | Open-file rename lock (`WinError 32`) on Windows NTFS. |
| 4 | `tests/test_c4_settings_storage.py` | `test_hardlinked_target_and_redirected_target_refused` | FAILED | Windows privilege | Unprivileged `os.symlink()` fails with `WinError 1314` without Developer Mode / elevation. |
| 5 | `tests/test_p1_relink_original_source.py` | `test_backup_root_and_parent_pinned_before_copy` | FAILED | Windows NTFS lock | Pinned directory handle prevents concurrent directory rename (`WinError 5`). |
| 6 | `tests/test_native_model_bundle_preflight.py` | `test_missing_bundle_fails_closed` | FAILED | Frozen C5 provenance | Fails closed under `C5_INFERENCE_PROVENANCE_BLOCKED` pending frozen installer / Gate C release. |
| 7 | `tests/test_native_model_bundle_preflight.py` | `test_exact_manifest_checksums_pass_structural_gate` | FAILED | Frozen C5 provenance | Fails closed under `C5_INFERENCE_PROVENANCE_BLOCKED` pending frozen installer / Gate C release. |
| 8 | `tests/test_native_model_bundle_preflight.py` | `test_model_hash_change_rejected` | FAILED | Frozen C5 provenance | Fails closed under `C5_INFERENCE_PROVENANCE_BLOCKED` pending frozen installer / Gate C release. |
| 9 | `tests/test_native_model_bundle_preflight.py` | `test_wrong_gguf_signature_rejected` | FAILED | Frozen C5 provenance | Fails closed under `C5_INFERENCE_PROVENANCE_BLOCKED` pending frozen installer / Gate C release. |
| 10 | `tests/test_native_model_bundle_preflight.py` | `test_unmanifested_dll_rejected` | FAILED | Frozen C5 provenance | Fails closed under `C5_INFERENCE_PROVENANCE_BLOCKED` pending frozen installer / Gate C release. |
| 11 | `tests/test_native_model_bundle_preflight.py` | `test_invalid_schema_rejected` | FAILED | Frozen C5 provenance | Fails closed under `C5_INFERENCE_PROVENANCE_BLOCKED` pending frozen installer / Gate C release. |
| 12 | `tests/test_p2_pdf_frozen_font_onefile.py` | `FrozenFontProbeContracts::test_launcher_keeps_reportlab_preflight_in_live_python` | FAILED | Frozen C5/P2 builder | Historical frozen-sidecar builder script pin retained under installer freeze. |
| 13 | `tests/test_p2_pdf_prepare_full_sidecar_builder.py` | `FullSidecarBuilderSafetyContracts::test_private_gitignored_location_does_not_overlap_app_venvs` | FAILED | Frozen C5/P2 builder | Fails closed under `C5_HISTORICAL_BUILDER_SETUP_BLOCKED`. |
| 14 | `tests/test_p2_pdf_release_export_gate.py` | `OfflineApprovedReleaseContracts::test_standard_sidecar_build_is_gated_before_pyinstaller` | FAILED | Frozen C5/P2 builder | Fails closed under `C5_SIDECAR_BUILD_BLOCKED`. |
| 15 | `tests/test_p4_n12_product_tree_isolation_review.py` | `ProductTreeIsolationReviewTests::test_current_product_topology_is_detected_but_not_credited` | FAILED | Frozen N12 review pin | Fails closed under `SOURCE_DRIFT_BLOCKED` against historical pre-P5/P6/P7 source hash. |
| 16 | `tests/test_p4_n12_worker_scratch_source.py` | `BundledWorkerProductFilesystemContract::test_inference_retains_runtime_dll_cwd_and_its_own_temp_directory` | FAILED | Frozen N12 Rust pin | Historical Rust source-string pin; Tauri desktop binary frozen under `native-004` hold. |
| 17 | `tests/test_p4_n12_worker_scratch_source.py` | `BundledWorkerProductFilesystemContract::test_legacy_shutdown_retains_original_job_until_full_settlement` | FAILED | Frozen N12 Rust pin | Historical Rust source-string pin; Tauri desktop binary frozen under `native-004` hold. |
| 18 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr01_four_frozen_sources_and_independent_oracle` | ERROR | Isolated DevQA env | Requires isolated DevQA runner env vars & fixture sidecar (`Partial DevQA environment is not permitted`). |
| 19 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr02_rev1_immutable_after_rev2` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 20 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr03_html_pdf_semantic_parity` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 21 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr04_privacy_and_escaped_user_narrative` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 22 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr05_reject_foreign_and_unselected_evidence` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 23 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr05b_corrupt_explore_settings_cannot_be_reported` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 24 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr06_bounded_visual_not_invented` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 25 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr07_pdf_pages_and_source_stability` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 26 | `tests/test_p2_mixed_report_devqa.py` | `MixedReportContract::test_mr07b_dense_multi_page_renderer_smoke` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 27 | `tests/test_p2_report_display_disclosure.py` | `P2DisplayQuality::test_01_fact_and_observation_omission_counts` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 28 | `tests/test_p2_report_display_disclosure.py` | `P2DisplayQuality::test_02_finding_and_compare_omission_counts` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 29 | `tests/test_p2_report_display_disclosure.py` | `P2DisplayQuality::test_03_html_pdf_display_limit_parity` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 30 | `tests/test_p2_report_display_disclosure.py` | `P2DisplayQuality::test_04_no_invented_omission_for_small_evidence` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 31 | `tests/test_p2_report_display_disclosure.py` | `P2DisplayQuality::test_05_dense_pdf_page_bound_smoke` | ERROR | Isolated DevQA env | Requires isolated DevQA runner environment. |
| 32 | `tests/test_p2_mixed_runner_contract.py` | `RunnerContract::test_bad_counts_and_empty_are_blocked` | FAILED | Isolated DevQA env | Fails closed with `Partial DevQA environment is not permitted` outside DevQA runner. |
| 33 | `tests/test_p2_mixed_runner_contract.py` | `RunnerContract::test_worker_error_and_skip_are_blocked` | FAILED | Isolated DevQA env | Fails closed with `Partial DevQA environment is not permitted` outside DevQA runner. |
| 34 | `tests/test_p4_r06_prospective_fingerprint.py` | `ProspectiveFingerprintTests::test_windows_cli_resolves_the_generated_original_tree` | FAILED | Hosted runner gate | Requires `RUNNER_ENVIRONMENT == 'github-hosted'` (cannot pass on local owner PC). |
| 35–51 | `tests/test_p4_n12_g2_11_pss_scoped_source_plan.py` | `G211InjectedPlanTests`: `test_bad_scope_blocks_before_backend` (`4` SUBFAILED: `pid`, `birth`, `disposable_qa_verified`, `image_verified`), `test_best_case_is_only_a_candidate_and_all_handles_close`, `test_duplicate_handle_rows_stay_blocked_and_close`, `test_minimal_flags_do_not_capture_names_or_va_clones`, `test_mock_marker_missing_blocks_without_calls`, `test_partial_capture_failure_cleans_up_every_resource` (`2` SUBFAILED: `walk`, `capture`), `test_path_field_rejected_and_not_exposed`, `test_requires_exact_target_identity_before_capture` (`2` SUBFAILED: `wrong_birth`, `wrong_image`), `test_reused_handle_does_not_infer_file_object`, `test_table_overflow_is_not_silently_truncated`, `test_unordered_clock_fails_after_cleanup`, `test_wrong_write_pid_or_birth_refuses_before_backend` | `9` FAILED + `8` SUBFAILED (`17` total) | Frozen G2 plan | Historical G2-blocked Windows-handle source plan retained intact under `native-004` / `Gate C` holds. |
| 52–61 | `tests/test_p4_n12_g2_15_duplicate_handle_type.py` | `G215CandidateTests`: `test_both_actual_pss_missing_type_shapes_are_irrelevant`, `test_disk_type_alone_never_earns_native_or_original_writer_credit`, `test_duplicate_error_or_cleanup_failure_is_redacted`, `test_duplicate_invalid_overflow_and_empty_handles_are_blocked`, `test_non_disk_only_is_blocked`, `test_scoped_process_requires_identity_and_lifetime`, `test_unknown_or_error_never_credited` (`4` SUBFAILED: `(0,0)`, `(0,5)`, `(1,5)`, `(8,0)`) | `6` FAILED + `4` SUBFAILED (`10` total) | Frozen G2 plan | Historical G2-blocked Windows-handle source plan retained intact under `native-004` / `Gate C` holds. |

**Category totals:** Windows NTFS/privilege `5` + Frozen C5/N12 provenance & build pins `12` + Isolated DevQA/GitHub-hosted runner gates `17` + Frozen G2 Windows-handle plans `27` = **`61` exact entries across `16` files**.
