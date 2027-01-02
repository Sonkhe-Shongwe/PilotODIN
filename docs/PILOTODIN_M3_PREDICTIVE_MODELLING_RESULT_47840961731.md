# M3 | Actual hosted synthetic modelling failure, terminal reconciliation

7 December 2026. [Run 47840961731](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/47840961731), job 146704175123, attempt 1, terminal provider FAILURE, setup and completion steps success, M3 execution step failure, start 14:21:43Z, terminal update 14:33:49Z. 325 log lines retrieved. Issued development 44b0fc0fa19c214b08aa0c463e16bd9d1f60584e, state 051a8d51a7080402f9791119cf3150300f05c732. [Exact binding](./PILOTODIN_M3_PREDICTIVE_MODELLING_ACTIVATION_BINDING_2026-12-07.md) 676f9b74bd7eaad665f9e1e01c4ed4d5146ee3ee. Product 500c197559dd8caceb278ac6250e085ba55c2113 unchanged. Control 896d39f90337467a62c589c3483ca497ce0a32ad, tree 12d47800287314b45b6190126a75a05fc2452828, workflow ed0abc18861be61a45db60f1f64d563b6e1d7fa8, request 277e6c74696eb14fb029d970b31b48568880843d. QA a70d1299a328da3c67b9a36ce570dc98b212b60b tree 1365ea4d4ab0ac361a4ccd448468290c0d41af05, controller 09b1a659a048ec61ae1198e4b1111fe18bb5a07f, witness 0aa4f9869c84b0039015c42881aadcd6caa5f741, fixture 7a7512e8eb1429dc55ca63f5e9ca9c356a4ad256. No replay or new workflow.

## Actual redacted markers

```text
2026-12-07T14:21:47.8063834Z SHEA_ACTIVATION sha=896d39f90337467a62c589c3483ca497ce0a32ad run=47840961731 image=20261129.29.1 scope=M3-PREDICTIVE-MODELLING-20261207
2026-12-07T14:21:49.4387360Z SHEA_CHECKOUT shea-ni-a-source 500c197559dd8caceb278ac6250e085ba55c2113 09595c8ce9cea43724ff5f3042751fe13b820fe9
2026-12-07T14:21:50.4652965Z SHEA_CHECKOUT shea-ni-a-harness da35086aedade7c6d8be7c1872ebe9c84613c773 82a3c4ab332c9c20bec31faefdb5326af0582933
2026-12-07T14:21:51.6938486Z SHEA_CHECKOUT shea-ni-a-qa a70d1299a328da3c67b9a36ce570dc98b212b60b 1365ea4d4ab0ac361a4ccd448468290c0d41af05
2026-12-07T14:21:52.0296555Z NI06_SETTLEMENT_CONTROLS_PASS 10
2026-12-07T14:21:52.0297057Z NI06_GENERATED_CONTROLS_PASS 39
2026-12-07T14:21:52.1120691Z M3_GENERATED_PREFLIGHT_PASS
2026-12-07T14:21:57.1619489Z SHEA_SQLITE_SCOPE 3.45.1-1ubuntu2.11 cd3e4e63e95dad04bbfb8e4ad5cc632eda97a8ed61bef8ab7fb945a5bf3e722a 3.45.1 GENERATED_ONLY
2026-12-07T14:21:58.2385810Z SHEA_SOURCE_BLOBS_PASS 2288 31889030
2026-12-07T14:32:43.2647824Z SHEA_BUILDER_TRANSFERS 10 22356638 2
2026-12-07T14:32:43.2651347Z SHEA_PILLOW_BUILT pillow-13.1.0.dev0-cp311-cp311-manylinux_2_38_x86_64.manylinux_2_39_x86_64.whl 9939733 beebd651c29a2f2f2d2794c308a7b8eb93f1527671d05df47a913b17e65d1170 39faf511de2e69c5183effec4f5bd761e9df02fe2e19542410abb43b764c4513
2026-12-07T14:32:51.3943507Z SHEA_STAGED_ARCHIVES_PASS 80 77 126400985
2026-12-07T14:33:11.9241076Z C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK
2026-12-07T14:33:11.9241704Z C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK
2026-12-07T14:33:41.4074236Z NI06_FRESH_RUNTIME_ADMISSION_PASS
2026-12-07T14:33:45.1130635Z M3 M3_1 {"abstained":true,"pre_admission_denials":3,"projects":4,"status":"PASS"}
2026-12-07T14:33:45.1134849Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":34,"direct_exit":0,"group_gone":true,"kind":"vite","label":"m3-vite","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T14:33:45.1136631Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":349,"direct_exit":0,"group_gone":true,"kind":"backend","label":"m3-backend","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T14:33:45.1137515Z M3_STOP M3_TRAIN_FAILED
2026-12-07T14:33:45.1137784Z SHEA_STOP M3_WITNESS_EXIT
```

184/184 controller commands exit zero, 39 generated controls including 10 settlement passed, 80 admitted archives, 77 transfers and 126400985 bytes, actual fresh runtime admission passed. Four synthetic projects imported, target abstention and three pre-admission denials verified by M3_1 PASS. No M3_2..8, independent AUDIT, INSPECTOR_SETTLED or COMPLETE marker. Functional progress 1/8, full witness FAIL.

## First decisive failure and diagnostic limitation

M3_STOP M3_TRAIN_FAILED; outer controller SHEA_STOP M3_WITNESS_EXIT and process exit 1. Exact witness train() first invokes classification (group-based logistic regression) immediately after M3_1; it requires HTTP 202, queued identity, poll until not queued/running, project/version/selected-model binding, then status == completed AND error is None. Thus the first failed predicate is that successful terminal training conjunction; precise actual status and error field were not printed. No evidence of a timeout, dependency admission failure, bad HTTP status or fold leakage. Cannot conclude the underlying cause, actual publication status, or whether training failed during fitting, source/version checking or artifact publication. backend/main.py ffc9f5ed8b852952ecb8c1520c6a233fd7bdcdda train_background records exception class and bounded message in experiment error; engine.py 44ddf813c7c8315ae2416fb80144731aea5984e6 has generic all-model failure and baseline/CV paths, plus publication path. The witness discarded the returned terminal diagnostic and private logs/DB were not retained as accessible artifacts. This is a confirmed QA observability defect, not a confirmed product root cause.

## Settlement and custody

Two actually started services (m3-vite and m3-backend) both normal direct exit 0, group absent, reader closed, no capture error or overflow. Exact source finally invokes ordinary stop, no forced service termination; successful shutdown requires no remaining listener for explicit stop() but failure-finally does not emit the full normal final no-listener/DB/lease check. No SETTLEMENT_UNKNOWN marker. Reopen services and independent inspector never reached. Controller stopped before M3_SERVICES_SETTLED, M3_COMPLETE OWNED_SCRATCH_REMOVED and M3_ACTIVATION_COMPLETE. Full scratch removal, DB/source integrity, model artifact publication/worker/lease state not independently verified; provider job is terminal, disposable runner cleanup not independently observed. Record scoped service settlement only; no claim full M3.8. No owner-device/native/security/installer/phase changes; no additional paid resources requested, billing uninspected. No Gate C change, no real-world prediction use.

## Reconciliation and next decision

Consume/disarm one-use binding, clear terminal pending provider run, preserve 117 detached records, unknown owner-local custody and all formal safeguards. M3 1/8 earned scoped checks; M2 7/7, NI-A 8/8, NI 66/100, C5 8/8, P4 source 15/17, official 14/20 unchanged. Gate C UNVERIFIED, original M3/J4 acceptance open, P5 held. No new run. Recommended separate owner-authorised diagnostic/source review and QA observability correction first: inspect exact fixture, worker and publication paths and retained dependency versions; preserve safe allowlisted terminal status/error category/progress and publication-state receipt before failure; distinguish generic all-model failure from actual fit exception, preserve private raw logs without publishing secrets/paths; review all remaining witness API/metric/loader/report assertions against source. No blind replay, no weakening gates, no assumed product patch. If root cause remains unresolved after source review, propose one distinct bounded diagnostic-first execution only under fresh authority and admission. Earlier issued checkpoint validator self-test 79/80 had known no-op ISSUED mutation; direct actual change rejection checked. Reconcile state without changing validator or product.
