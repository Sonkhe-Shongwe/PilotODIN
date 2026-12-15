# M3 R2 | Terminal failure reconciled; confirmed transaction root cause

7 December 2026. [Run 47847556278](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/47847556278), job 146727285912, attempt 1, terminal FAILURE, setup/cleanup success, execution step failed; 2026-12-07T14:54:50Z to 2026-12-07T15:04:54Z. 345 log lines. Issued development d4df9fcd6f88962a6395103734865a19aa65c67d, state 342944a38902c35c1f0b753185a62532143ac9c1. [Exact activation binding](./PILOTODIN_M3_R2_DIAGNOSTIC_FIRST_ACTIVATION_BINDING_2026-12-07.md) 0960a9b0fde493215cfeb74afa1abdfec6045622. Product 500c197559dd8caceb278ac6250e085ba55c2113 unchanged; control 2fcbd95d7456eee0e36ce7d29eb191468b3f5733; QA d8ddeaf8489d72b72986449f6792bf5b5d998bc6. No replay or new execution. Owner asked why repeated failure and what the functional objective is.

## Actual evidence
```text
2026-12-07T14:55:07.0818915Z SHEA_ACTIVATION sha=2fcbd95d7456eee0e36ce7d29eb191468b3f5733 run=47847556278 image=20261129.29.1 scope=M3-R2-DIAGNOSTIC-FIRST-20261207
2026-12-07T14:55:08.8901099Z SHEA_CHECKOUT shea-ni-a-source 500c197559dd8caceb278ac6250e085ba55c2113 09595c8ce9cea43724ff5f3042751fe13b820fe9
2026-12-07T14:55:09.8498092Z SHEA_CHECKOUT shea-ni-a-harness da35086aedade7c6d8be7c1872ebe9c84613c773 82a3c4ab332c9c20bec31faefdb5326af0582933
2026-12-07T14:55:10.9885416Z SHEA_CHECKOUT shea-ni-a-qa d8ddeaf8489d72b72986449f6792bf5b5d998bc6 3f452d96074a42115a50a2d0b2e337cc9eb374e1
2026-12-07T14:55:11.4293266Z M3_R2_COMPILE_PASS_6
2026-12-07T14:55:12.7327979Z M3_R2_DIAGNOSTIC_UNIT_TESTS_PASS_12
2026-12-07T14:55:13.5387158Z NI06_SETTLEMENT_CONTROLS_PASS 10
2026-12-07T14:55:13.5387544Z NI06_GENERATED_CONTROLS_PASS 39
2026-12-07T14:55:13.6014562Z M3_R2_GENERATED_PREFLIGHT_PASS
2026-12-07T14:55:39.9336620Z SHEA_SQLITE_SCOPE 3.45.1-1ubuntu2.11 cd3e4e63e95dad04bbfb8e4ad5cc632eda97a8ed61bef8ab7fb945a5bf3e722a 3.45.1 GENERATED_ONLY
2026-12-07T14:55:40.7666196Z SHEA_SOURCE_BLOBS_PASS 2288 31889030
2026-12-07T15:04:02.6181626Z SHEA_BUILDER_TRANSFERS 10 22356638 2
2026-12-07T15:04:02.6182545Z SHEA_PILLOW_BUILT pillow-13.1.0.dev0-cp311-cp311-manylinux_2_38_x86_64.manylinux_2_39_x86_64.whl 9939733 fcae0070fb2abab9b619dd358e783560278226595a38e3fe4cc2ae0548d814fd ca20a9079177f2ffed847d3c48844e9907c9700fbc602ce4cb32bfccf6f7e8d3
2026-12-07T15:04:10.5077894Z SHEA_STAGED_ARCHIVES_PASS 80 77 126400985
2026-12-07T15:04:24.5642823Z C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK
2026-12-07T15:04:24.5643359Z C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK
2026-12-07T15:04:46.2105500Z NI06_FRESH_RUNTIME_ADMISSION_PASS
2026-12-07T15:04:47.5128608Z M3_PROBE_CUSTODY {"direct_exit": 0, "group_gone": true, "output_bounded": true, "scratch_removed": false}
2026-12-07T15:04:47.5130308Z M3 NUMERICAL_RUNTIME {"groups_parameter":true,"metadata_routing":false,"threadpool_count":3,"versions":{"joblib":"1.6.0","numpy":"2.4.6","pandas":"2.3.3","scikit-learn":"1.9.1","scipy":"1.17.1","threadpoolctl":"3.8.0"}}
2026-12-07T15:04:47.5132059Z M3 GROUP_ENGINE_DIAGNOSTIC {"cv_calls":2,"holdout_evaluated":false,"imputer_fits":22,"pipeline_fits":11,"publication":false,"status":"PASS"}
2026-12-07T15:04:47.5133022Z M3 TIME_PARSE_DIAGNOSTIC {"iso_agrees":true,"rows":70,"status":"PASS"}
2026-12-07T15:04:47.5133906Z M3 ENGINE_DIAGNOSTIC {"cv_calls":2,"holdout_evaluated":false,"imputer_fits":22,"pipeline_fits":11,"publication":false,"status":"PASS"}
2026-12-07T15:04:47.5134725Z M3_PROBE_SETTLED
2026-12-07T15:04:50.7196522Z M3 M3_1 {"abstained":true,"pre_admission_denials":3,"projects":4,"status":"PASS"}
2026-12-07T15:04:50.7198113Z M3 TRAINING_DIAGNOSTIC {"cancel_requested":false,"cooperative":true,"error_bounded":true,"error_category":"UNCLASSIFIED","error_class":"RuntimeError","error_sha256":"7d48d756c722292294912001fb2b635c43f93b8254129f5d0e4a4a63ead16d43","history_valid":true,"stages":["queued","loading_data","failed"],"task":"classification","terminal":true,"training_status":"failed"}
2026-12-07T15:04:50.7199681Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":34,"direct_exit":0,"group_gone":true,"kind":"vite","label":"m3-vite","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T15:04:50.7200495Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":349,"direct_exit":0,"group_gone":true,"kind":"backend","label":"m3-backend","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T15:04:50.7201858Z M3 FAILURE_CUSTODY {"groups_gone":true,"model_directories":0,"originals_verified":4,"ports_free":true,"project_count":4,"publication_counts":{},"safe_directory_names":true,"scratch_removed":false,"started":2,"status":"OBSERVED","worker_counts":{"failed":1},"workspace":"LEASE_READ_ONLY"}
2026-12-07T15:04:50.7202644Z M3_STOP M3_TRAIN_FAILED
2026-12-07T15:04:50.7203109Z M3_CONTROLLER_FAILURE_CUSTODY {"failure_receipts": 1, "ports_free": true, "scratch_removed": false, "witness_exit": 1, "witness_group_gone": true}
2026-12-07T15:04:50.7203642Z SHEA_STOP M3_WITNESS_EXIT
```

Six compile checks, twelve diagnostic tests, four retained admission tests and 39 generated controls including ten settlement passed; 184/184 admitted commands exit 0, 80 archives. Independent group engine probe passed on exact retained numerical stack, two CV calls, eleven top-level pipeline fits and twenty-two imputer fits; no holdout evaluation or publication. 70/70 ISO dates agree. Probe exit 0/group absent. Actual served M3.1 passed again, no new credit. Actual served training terminal failed before training_models: history queued,loading_data,failed; RuntimeError, category UNCLASSIFIED, hash 7d48d756c722292294912001fb2b635c43f93b8254129f5d0e4a4a63ead16d43. No model publication or model directory. No later functional cases or independent persisted-artifact audits.

## Confirmed root cause

Exact source backend/main.py ffc9f5ed8b852952ecb8c1520c6a233fd7bdcdda lines 295-325: train_background claims queued experiment, calls check_training_interruption then storage.model_training_source before df_for and before training_models stage. Exact backend/storage.py 8acfa3ac194b53862d4cdcefd540d0f084193a6e lines 740-773: model_training_source opens fresh connect() then _model_publication_context, which invokes require_active_for_write. No BEGIN IMMEDIATE in caller. Exact backend/project_lifecycle.py c11229fbb18b6b1f94a41d3c09f0237f4a9cc870 lines 73-81: require_active_for_write refuses if not con.in_transaction, with exact RuntimeError("Archive write fence requires BEGIN IMMEDIATE"). Exact storage.connect() uses default SQLite connection semantics, read-only checks/foreign-key configure. Local isolated standard-library Python SHA256 of the full worker error string "RuntimeError: Archive write fence requires BEGIN IMMEDIATE" equals recorded R2 hash exactly. Local in-memory SQLite reproduction: before SELECT in_transaction False; after SELECT False; after BEGIN IMMEDIATE True. No product imported or fitted for this local check. The exact recorded error fingerprint, source path, stage and transaction semantics establish the R2 cause; R1 generic failure consistent with same bug but original hash unavailable, so R1 exact cause not independently proven. This is product transaction defect, not a numerical library/fixture fault. Private error text itself was not retrieved; hash match reconstructs known fixed source literal.

## Recommended narrow correction (not implemented or authorised in this reconciliation)

Start a short explicit BEGIN IMMEDIATE inside model_training_source before _model_publication_context. Release on context exit before loading/fitting. Retain archive, cancellation, version, source/config and publication checks and existing transactional publication helpers. Do not loosen require_active_for_write or change global connection behaviour, dependencies or fixtures. Review all _model_publication_context callers for the same missing lock; direct regression with actual fresh project and queued/running experiment plus archive/version/config/cancellation refusals, verify lock release and no writes/artifacts from source provenance lookup. Use exact isolated candidate, then one bounded real served training acceptance with safe fixed error mapping before continuing the eight-case journey. Prior full numerical preflight is already earned engineering evidence; do not repeat broad diagnostics absent a material changed runtime. Further implementation and hosted verification require separate owner decision; no promotion.

## Settlement and scope

Two normal services exit 0, groups absent, readers closed/no capture errors or overflow. Controller witness group absent and ports free. Read-only existing maintenance lease, database integrity and unchanged four originals verified by actual failure-custody receipt; one failed worker, no committed or pending model publications, no model directories. Scratch not removed; disposable runner teardown not independently inspected. Full M3.8 not earned. R2 consumes exact one-use authority; no pending run after reconciliation, historical authority not reused. Scoped M3 1/8 and independent audits 0/2, engine probe PASS is separate engineering evidence, no duplicate or formal credit. M2 7/7 NI-A 8/8 NI 66/100 C5 8/8 P4 source15/17 official14/20 unchanged. Gate C UNVERIFIED, no real-world predictions, native/owner-device/security/installer/product/phase changes, NI-B parked. R0 additional paid resources requested; billing uninspected. Preserve 117 detached candidates. M3 purpose: actual import, chosen target, leakage-safe training, evaluation, compatible prediction, versioned saved model and report/restart integrity, not an exercise in repeated infrastructure runs.
