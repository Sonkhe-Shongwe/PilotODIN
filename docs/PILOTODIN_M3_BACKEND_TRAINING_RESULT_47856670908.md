# M3 | Focused backend training and publication result

7 December 2026. Owner requested terminal reconciliation of exact run 47856670908, job 146759383133, no replay or product promotion. [Run](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/47856670908), attempt 1, push, provider and sole job SUCCESS; setup, actual witness and complete job steps SUCCESS. Provider start 2026-12-07T15:39:06Z, updated 15:48:25Z (559s). Retrieved 455 log lines. Issued state 031f0ce3688224c09fd7226188d0a1c75bb15c45, blob 0b4b5fb78a8ef052b442561701e64eb28995da53. [Binding](./PILOTODIN_M3_BACKEND_TRAINING_BINDING_2026-12-07.md) cc65af51b8fa6c64a861fe10dded85b37f691f84. Control da05166c1db574820b4d365e2977430828e78302 tree 36d08f1ed72560b5e745fee5e92ae8aba1f152b7, exact expected parent 3b7cdd1f06047157632d06c3170db6ffbfeb9a3e, workflow fff7eb90d67b28594173e4e08187b23118e37151, request 500ab699e90ed04f807d085cfb945be5a6d3001a. Candidate 0e39cde9ed6db6e025a9df7dc890d59fcf87771e tree b55e2e66fb5e51b3a1a7130517add60e44e75214, storage blob 61049e07ef7bf424c4804f48114b6b5ca8e10081. QA 57689dd87340b044462e7387acbd8fceaa671df0 tree cd35f88770378d11997e3ce6eba1b57846471326, controller a5c29743eb10af2246c1b84941940961b64072e9, witness 5b69273b5f9f214d4926d115244495be1243eccc. Integrated product remains 500c197559dd8caceb278ac6250e085ba55c2113.

## Actual redacted markers (executed output, not echoed shell source)

```text
2026-12-07T15:39:22.2457775Z SHEA_ACTIVATION sha=da05166c1db574820b4d365e2977430828e78302 run=47856670908 image=20261129.29.1 scope=M3-BACKEND-TRAIN-20261207
2026-12-07T15:39:23.9595241Z SHEA_CHECKOUT shea-ni-a-source 0e39cde9ed6db6e025a9df7dc890d59fcf87771e b55e2e66fb5e51b3a1a7130517add60e44e75214
2026-12-07T15:39:24.9746646Z SHEA_CHECKOUT shea-ni-a-harness da35086aedade7c6d8be7c1872ebe9c84613c773 82a3c4ab332c9c20bec31faefdb5326af0582933
2026-12-07T15:39:26.1653440Z SHEA_CHECKOUT shea-ni-a-qa 57689dd87340b044462e7387acbd8fceaa671df0 cd35f88770378d11997e3ce6eba1b57846471326
2026-12-07T15:39:26.4984441Z M3_TXN_COMPILE_PASS_8
2026-12-07T15:39:27.5430990Z M3_TXN_DIAGNOSTIC_UNIT_TESTS_PASS_12
2026-12-07T15:39:27.5431570Z M3_PRIOR_DIRECT_REGRESSION_10_OF_10_RETAINED_NOT_REEXECUTED
2026-12-07T15:39:28.2665497Z NI06_SETTLEMENT_CONTROLS_PASS 10
2026-12-07T15:39:28.2666100Z NI06_GENERATED_CONTROLS_PASS 39
2026-12-07T15:39:48.6403677Z SHEA_SQLITE_SCOPE 3.45.1-1ubuntu2.11 cd3e4e63e95dad04bbfb8e4ad5cc632eda97a8ed61bef8ab7fb945a5bf3e722a 3.45.1 GENERATED_ONLY
2026-12-07T15:39:49.4727325Z SHEA_SOURCE_BLOBS_PASS 2288 31889069
2026-12-07T15:47:57.6203217Z SHEA_BUILDER_TRANSFERS 10 22356638 2
2026-12-07T15:47:57.6206043Z SHEA_PILLOW_BUILT pillow-13.1.0.dev0-cp311-cp311-manylinux_2_38_x86_64.manylinux_2_39_x86_64.whl 9939733 6c71594aa2fbc59e1e7e8ce3903d94abd7f9ce8dc9c40979dd2aa8bd43f1f191 92250a1f59300731c3d728612a6804a6c1822438252045099e2f76b35575a8e1
2026-12-07T15:48:05.6051913Z SHEA_STAGED_ARCHIVES_PASS 80 77 126400985
2026-12-07T15:48:19.9629945Z M3_BACKEND_PYTHON_ADMISSION_COMPLETE
2026-12-07T15:48:19.9631831Z NI06_FRESH_RUNTIME_ADMISSION_PASS
2026-12-07T15:48:22.5681509Z M3 BACKEND_TRUST {"cloud_disabled":true,"local_only":true,"refusals":5,"status":"PASS"}
2026-12-07T15:48:22.5682647Z M3 TRAINING_DIAGNOSTIC {"cancel_requested":false,"cooperative":true,"error_bounded":true,"error_category":"NONE","error_class":"NONE","error_sha256":null,"history_valid":true,"stages":["queued","loading_data","training_models","saving_artifacts","completed"],"task":"classification","terminal":true,"training_status":"completed"}
2026-12-07T15:48:22.5683756Z M3 TXN_ACTUAL_TRAINING {"folds":5,"model":"logistic_regression","selected":false,"status":"PASS","test_rows":16,"train_rows":64}
2026-12-07T15:48:22.5684515Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":349,"direct_exit":0,"group_gone":true,"kind":"backend","label":"m3-backend","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T15:48:22.5685673Z M3 TXN_MODEL_CUSTODY {"committed_models":1,"database_read_only":true,"files":2,"originals":1,"status":"PASS","worker":"completed"}
2026-12-07T15:48:22.5686178Z M3 TXN_COMPLETE {"formal_credit":0,"requests":12,"status":"PASS"}
2026-12-07T15:48:22.5686499Z M3_TXN_SERVICES_SETTLED
2026-12-07T15:48:22.7620605Z M3_TXN_COMPLETE OWNED_SCRATCH_REMOVED
2026-12-07T15:48:22.7742735Z M3_TXN_ACTIVATION_COMPLETE
```

All 148 controller command indices consecutive, exits zero and corresponding 148 settlement markers matched by index, executable and return code. No runtime stop/failure-custody/unknown-settlement markers. Fresh reviewed runtime admission 80 archives, 77 transfers, 126400985 bytes; exact managed image and source. Prior direct transaction regression 10/10 retained, not rerun. Five actual request refusals plus local-only/cloud-disabled health/settings, 12 total HTTP requests. Actual grouped logistic regression training completed with no error, 64/16 rows, 5 folds, expected features/schema and imputation config, one ready model, no selected model. Normal owned backend shutdown exit 0, group absent, capture reader closed, no overflow/error, both ports free. Exact maintenance-lease read-only custody oracle (witness lines 451–485): SQLite quick_check, no sidecars, DB bytes unchanged after inspection, one original dataset/version 0 and committed import ledger, one completed experiment matching API results/config, committed model receipt binds project/source/config/runtime; two exact files logistic_regression.joblib and test_set.joblib matched manifest sizes/SHA256. No raw deserialisation. Owned scratch removal and final activation marker observed. Private artifact bytes and individual digests not exported; this is verified in-run custody, not a retained downloadable model or independently rehashed local artifact. No frontend/browser execution, restart, selection, holdout evaluation, prediction, physical/native/offline or production/release qualification. No account-wide billing inspection; R0 requested, standard public runner, no paid storage/cache/artifact/runner. Prior 47851902616 remains terminal failure.

## Disposition

Targeted repair gate actual application training 1/1 and committed model verification 1/1 PASS at isolated candidate; direct regression 10/10 retained. M3.2 still partial: actual group memberships and fold-local independent audit not established. M3.8 still partial: fresh reopen/full journey not performed. Full M3 functional 1/8, independent audits 0/2, P4 source 15/17 official 14/20, M2 7/7, NI-A 8/8, NI 66/100, C5 8/8 unchanged. Gate C unverified. No product promotion, phase advance, owner-device or release action. Consume/disarm exact one-use authority; clear pending run. Exact previous-parent and attempt-1 guards make activation non-replayable on new push; no control ref change needed. Preserve 119 detached records and unknown owner-local work. Project-wide hold except read-only/documentation and completed standing NI-A scope. Next owner decision: authorise a consolidated M3 continuation using the exact proven isolated repair and retained verification route, with independent group/time fold evidence, selection/evaluation, prediction, restart/version refusal and report parity, under original M3 contract; no automatic re-execution or promotion.