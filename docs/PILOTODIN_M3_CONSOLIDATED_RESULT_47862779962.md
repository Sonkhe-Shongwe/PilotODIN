# M3 | Consolidated synthetic functional verification terminal result

7 December 2026. Owner requested reconciliation of exact run 47862779962, job 146781015988, all eight M3 cases and both independent audits, no replay, promotion or phase advancement. [Actual run](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/47862779962), attempt 1, push, sole job SUCCESS, setup/witness/complete job steps SUCCESS. Provider start 2026-12-07T16:08:54Z, updated 16:19:59Z (665s). Retrieved 545 log lines. Issued checkpoint ef170e2a09bc0df48776d4a9e5859ba02f9ff4a6, state e1523a06aaab78b7a43df2124334c266eb383646. [Binding](./PILOTODIN_M3_CONSOLIDATED_BINDING_2026-12-07.md) 25ecdf18183d6e55f15046d025cb5af91f14d6f8; [original contract](./PILOTODIN_M3_PREDICTIVE_MODELLING_CONTRACT_2026-12-07.md) 6e1a070e98749b0c923f1a3a8be7bc44a81b56d7. Control 213a5fd254e16314b55673ebbae6d876862a0e86 tree 00efcdf9236aaba1808ba667b492510772d8e3d1, exact expected parent da05166c1db574820b4d365e2977430828e78302, workflow 7720221c00adffdf4c8d6e9351a25cb2bf9db5c5, request f50ed1db01991168ce005de6ff7dfddf23c5e7da. Candidate 0e39cde9ed6db6e025a9df7dc890d59fcf87771e tree b55e2e66fb5e51b3a1a7130517add60e44e75214 storage 61049e07ef7bf424c4804f48114b6b5ca8e10081; QA 62786d42a599f40ab719d29e428e3b6ed121e27d tree b99d85b7fd5a75b858ffc0072d80c879f42a8b3a controller 4a08f796462506cbba36a7f55a58bc62cf266b8f and witness a06488ea01a6f29ff1f8fc823d059fba321c6415. Integrated baseline 500c197559dd8caceb278ac6250e085ba55c2113 unchanged; independent compare confirms candidate adds one line to backend/storage.py only.

## Executed redacted markers (not echoed shell source)

```text
2026-12-07T16:08:59.0329523Z SHEA_ACTIVATION sha=213a5fd254e16314b55673ebbae6d876862a0e86 run=47862779962 image=20261129.29.1 scope=M3-CONSOLIDATED-20261207
2026-12-07T16:09:00.9120355Z SHEA_CHECKOUT shea-ni-a-source 0e39cde9ed6db6e025a9df7dc890d59fcf87771e b55e2e66fb5e51b3a1a7130517add60e44e75214
2026-12-07T16:09:02.4214980Z SHEA_CHECKOUT shea-ni-a-harness da35086aedade7c6d8be7c1872ebe9c84613c773 82a3c4ab332c9c20bec31faefdb5326af0582933
2026-12-07T16:09:04.2341613Z SHEA_CHECKOUT shea-ni-a-qa 62786d42a599f40ab719d29e428e3b6ed121e27d b99d85b7fd5a75b858ffc0072d80c879f42a8b3a
2026-12-07T16:09:04.3785794Z M3_TXN_COMPILE_PASS_8
2026-12-07T16:09:04.8129246Z M3_TXN_DIAGNOSTIC_UNIT_TESTS_PASS_12
2026-12-07T16:09:04.8130360Z M3_PRIOR_DIRECT_REGRESSION_10_OF_10_RETAINED_NOT_REEXECUTED
2026-12-07T16:09:05.1242397Z NI06_SETTLEMENT_CONTROLS_PASS 10
2026-12-07T16:09:05.1243080Z NI06_GENERATED_CONTROLS_PASS 39
2026-12-07T16:09:05.2009661Z M3_TXN_GENERATED_PREFLIGHT_PASS
2026-12-07T16:09:10.2369785Z SHEA_SQLITE_SCOPE 3.45.1-1ubuntu2.11 cd3e4e63e95dad04bbfb8e4ad5cc632eda97a8ed61bef8ab7fb945a5bf3e722a 3.45.1 GENERATED_ONLY
2026-12-07T16:09:11.1041031Z SHEA_SOURCE_BLOBS_PASS 2288 31889069
2026-12-07T16:18:51.6032519Z SHEA_BUILDER_TRANSFERS 10 22356638 2
2026-12-07T16:18:51.6035882Z SHEA_PILLOW_BUILT pillow-13.1.0.dev0-cp311-cp311-manylinux_2_38_x86_64.manylinux_2_39_x86_64.whl 9939733 e632c37a141d567962f333e16772a46f57caf71553615d88dbda3ff199927cfe fed712f75ee734bd07ad4b2eb951f8e82f5446e01c482dbfda9ae28005a3e1d2
2026-12-07T16:19:00.4697474Z SHEA_STAGED_ARCHIVES_PASS 80 77 126400985
2026-12-07T16:19:42.2110206Z M3_FULL_STACK_ADMISSION_COMPLETE
2026-12-07T16:19:42.2112592Z NI06_FRESH_RUNTIME_ADMISSION_PASS
2026-12-07T16:19:53.1264770Z M3 M3_1 {"abstained":true,"pre_admission_denials":3,"projects":4,"status":"PASS"}
2026-12-07T16:19:53.1266452Z M3 TRAINING_DIAGNOSTIC {"cancel_requested":false,"cooperative":true,"error_bounded":true,"error_category":"NONE","error_class":"NONE","error_sha256":null,"history_valid":true,"stages":["queued","loading_data","training_models","saving_artifacts","completed"],"task":"classification","terminal":true,"training_status":"completed"}
2026-12-07T16:19:53.1268607Z M3 TRAINING_DIAGNOSTIC {"cancel_requested":false,"cooperative":true,"error_bounded":true,"error_category":"NONE","error_class":"NONE","error_sha256":null,"history_valid":true,"stages":["queued","loading_data","training_models","saving_artifacts","completed"],"task":"regression","terminal":true,"training_status":"completed"}
2026-12-07T16:19:53.1271022Z M3 TRAINING_DIAGNOSTIC {"cancel_requested":false,"cooperative":true,"error_bounded":true,"error_category":"EQUAL_TIME_BOUNDARY","error_class":"ValueError","error_sha256":"a3aa8d825628583ab07bd0809105df5f39aea1a846dd0b0f90348fa4a28b301c","history_valid":true,"stages":["queued","loading_data","training_models","failed"],"task":"chronology_boundary_negative","terminal":true,"training_status":"failed"}
2026-12-07T16:19:53.1272384Z M3 TRAINING_BATCH {"boundary_refused":1,"completed":2,"status":"PASS"}
2026-12-07T16:19:53.1272929Z M3 EVALUATION_HTTP {"classification_macro_f1":1.0,"regression_mae":2583.85714,"status":"PASS"}
2026-12-07T16:19:53.1274037Z M3 PREDICTION_HTTP {"experimental_only":true,"invalid_refusals":4,"status":"PASS","warnings":true}
2026-12-07T16:19:53.1274653Z M3 INITIAL_REPORT_PARITY {"cross_project_refused":true,"revisions":2,"status":"PASS"}
2026-12-07T16:19:53.1275468Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":34,"direct_exit":0,"group_gone":true,"kind":"vite","label":"m3-vite","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T16:19:53.1276492Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":349,"direct_exit":0,"group_gone":true,"kind":"backend","label":"m3-backend","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T16:19:53.1277550Z M3 AUDIT {"actual_membership":true,"categorical_fits":11,"cv_calls":2,"folds":5,"numeric_fits":11,"status":"PASS","task":"classification","test_rows":16,"train_rows":64,"verified_artifact":true}
2026-12-07T16:19:53.1278693Z M3 AUDIT {"actual_membership":true,"categorical_fits":0,"cv_calls":2,"folds":3,"numeric_fits":7,"status":"PASS","task":"regression","test_rows":14,"train_rows":56,"verified_artifact":true}
2026-12-07T16:19:53.1279840Z M3 INSPECTOR_SETTLED {"capture_error":false,"captured_bytes":384,"direct_exit":0,"group_gone":true,"overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T16:19:53.1280545Z M3 M3_2 {"folds":5,"groups":10,"status":"PASS","test":16,"train":64}
2026-12-07T16:19:53.1281034Z M3 M3_3 {"boundary_refused":true,"folds":3,"status":"PASS","test":14,"train":56}
2026-12-07T16:19:53.1281632Z M3 M3_4 {"classification_baseline":0.33333,"macro_f1":1.0,"mae":2583.85714,"regression_baseline":105,"status":"PASS"}
2026-12-07T16:19:53.1282323Z M3 M3_5 {"experimental_only":true,"invalid_refusals":4,"status":"PASS","warnings":true}
2026-12-07T16:19:53.1282894Z M3 M3_6 {"reopened":true,"stale_refusals":3,"status":"PASS","version":1}
2026-12-07T16:19:53.1283661Z M3 M3_7 {"cross_version":true,"html_pdf_numeric_parity":true,"report_revisions":3,"status":"PASS"}
2026-12-07T16:19:53.1284503Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":34,"direct_exit":0,"group_gone":true,"kind":"vite","label":"m3-reopen-vite","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T16:19:53.1285577Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":349,"direct_exit":0,"group_gone":true,"kind":"backend","label":"m3-reopen-backend","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T16:19:53.1286453Z M3 M3_8 {"models":2,"originals":4,"report_revisions":3,"status":"PASS","terminal_experiments":3}
2026-12-07T16:19:53.1287008Z M3 COMPLETE {"acceptance_credit":0,"cases":8,"requests":84,"status":"PASS"}
2026-12-07T16:19:53.1287567Z M3_SERVICES_SETTLED
2026-12-07T16:19:55.7275840Z M3_COMPLETE OWNED_SCRATCH_REMOVED
2026-12-07T16:19:55.7398179Z M3_TXN_ACTIVATION_COMPLETE
```

## Evidence reconciliation

All 184 command indices consecutive and exits zero, all 184 settlement markers matched by command index/executable/return code. 8 compile checks, 12 diagnostic unit tests, retained 10/10 direct transaction regression (not re-executed), 39 generated controls including 10 settlement, fresh full-stack admission 80 archives/77 transfers/126400985 bytes, exact source 2288 blobs/31889069 bytes. Admission marker ~643s after activation within 840s allowance. No runtime stop, unknown settlement or failure custody markers. Prior focused actual training/custody result remains retained, not relabelled as new independent evidence.

| Case | Actual result |
|---|---|
| M3.1 | PASS: 4 synthetic projects, abstention, 3 pre-admission denials, original read-only target/preparation checks. |
| M3.2 | PASS: real grouped fit 64/16, 10 groups, 5 folds; independent actual membership, 2 CV calls, 11 numeric and 11 categorical imputer fits, verified saved artifacts. |
| M3.3 | PASS: chronological fit 56/14, 3 folds, independent actual membership, 2 CV calls, 7 numeric imputer fits, saved holdout canary; equal timestamp negative terminal refusal (ValueError, exact error SHA in log). |
| M3.4 | PASS: actual selection/evaluation, independently recomputed metrics, baseline checks and warnings, idempotent selection, no pre-selection predictions. |
| M3.5 | PASS: synthetic experimental-only, four invalid input refusals and compatibility warnings. |
| M3.6 | PASS: reopened, reproducible model/prediction, v1 after exact approved five-cell trim, three stale refusals. |
| M3.7 | PASS: three immutable report revisions, cross-project refusal, cross-version labels and numerical HTML/PDF parity. |
| M3.8 | PASS: four originals, two committed models, three terminal experiments, three revisions, verified read-only database and manifest preservation, complete scoped settlement. |

Both independent audit markers PASS with actual partition membership and verified artifacts; inspector direct exit zero, group gone, reader closed, no capture error/overflow. Four exact backend/Vite service shutdowns direct exit zero, groups gone, readers closed, no capture error/overflow; controller confirms ports free and witness settled. Owned scratch removed and final activation complete. 84 HTTP requests. Two actual successful training jobs and one intentional negative worker refusal, not three successful fits. Model artifacts checked under existing verified loader, not raw arbitrary deserialization; independent fold-local fitting performed in separate inspector, not instrumentation in served app. Logs attest executed assertions; private artifact bytes, per-artifact digests and reports not retained after scratch removal for later reinspection.

## Predictive usefulness is separate from functional correctness

Synthetic grouped classifier macro F1 1.0 against baseline 0.33333. Synthetic chronological regression MAE 2583.85714 against baseline 105 (about 24.61 times baseline error), substantially worse; intended held-out canary shift and actual baseline/warning contract were exercised. A functional pass does not mean that either model is useful for real prediction; no model tuning, holdout fishing, or new fitting authorised. Gate C remains UNVERIFIED, no real decision use. This is scoped hosted synthetic evidence, not native/graphical E-13, physical offline 8GB, production qualification or release. Standard public runner with R0 requested; account-wide billing uninspected.

## Disposition

M3 consolidated functional 8/8, independent audits 2/2 on exact isolated candidate, scoped delta +7/8 and +2/2 relative to previous evidence. Prior failed runs and targeted repair receipt retained. Formal acceptance delta 0 (explicit COMPLETE marker), P4 source 15/17 official 14/20 unchanged, M2 7/7, NI-A 8/8, NI 66/100, C5 8/8 retained. No product promotion, source integration, phase advancement, owner-device/native/installer/security/release action. Consume/disarm one-use authority, clear pending run, preserve all 121 detached records and owner-local unknown work. Exact previous-parent/attempt-1 guard prevents replay, no new control ref update needed. Project-wide hold except read-only/documentation and completed standing NI-A scope. Next owner decision: bounded integration readiness review of the exact one-line repair against live integrated baseline and retained acceptance evidence; separately authorise integration if appropriate. No M4/P5 advancement or rerun by this receipt.