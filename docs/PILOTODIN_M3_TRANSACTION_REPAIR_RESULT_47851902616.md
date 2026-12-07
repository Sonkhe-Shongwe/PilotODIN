# M3 | Targeted transaction repair terminal result

7 December 2026. Owner requested reconciliation of exact run 47851902616, ten direct regression cases, actual application training, committed artifacts and settlement. No replay. [Run](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/47851902616), job 146742487104, attempt 1, provider terminal FAILURE, setup/complete steps success. Started 2026-12-07T15:15:53Z, terminal update 2026-12-07T15:28:03Z; 344 log lines retrieved. Issued checkpoint 8f9717b61f325d7c5ced3561c5bb4149ef5ea084, state c0dcc8c609b2062d694fbd52ffdad04fe9251844. [Binding](./PILOTODIN_M3_TRANSACTION_REPAIR_BINDING_2026-12-07.md) 664094cd6032e7a8d7f6db1a7fa7ce426cdb6eb1. Control 3b7cdd1f06047157632d06c3170db6ffbfeb9a3e, tree 2bc83e6795451df148551c0d1a077bcb888512d3, workflow dff07f8d4d72dd6fcee4b5b58538d687903043b7, request d50beecbbd1212eb11f82b76bfc0045d3591594f. Exact isolated repair candidate 0e39cde9ed6db6e025a9df7dc890d59fcf87771e tree b55e2e66fb5e51b3a1a7130517add60e44e75214 storage 61049e07ef7bf424c4804f48114b6b5ca8e10081; QA 3ad8e67e3d338af4df3994b647a8e297407cc64c tree df49d37b5a06d55aa9b28fdc0bb374692a2cb639. Integrated product 500c197559dd8caceb278ac6250e085ba55c2113 unchanged.

## Actual redacted evidence
```text
2026-12-07T15:15:59.0671409Z SHEA_ACTIVATION sha=3b7cdd1f06047157632d06c3170db6ffbfeb9a3e run=47851902616 image=20261129.29.1 scope=M3-TXN-REPAIR-20261207
2026-12-07T15:16:00.7095590Z SHEA_CHECKOUT shea-ni-a-source 0e39cde9ed6db6e025a9df7dc890d59fcf87771e b55e2e66fb5e51b3a1a7130517add60e44e75214
2026-12-07T15:16:01.8175691Z SHEA_CHECKOUT shea-ni-a-harness da35086aedade7c6d8be7c1872ebe9c84613c773 82a3c4ab332c9c20bec31faefdb5326af0582933
2026-12-07T15:16:03.4435294Z SHEA_CHECKOUT shea-ni-a-qa 3ad8e67e3d338af4df3994b647a8e297407cc64c df49d37b5a06d55aa9b28fdc0bb374692a2cb639
2026-12-07T15:16:03.6053989Z M3_TXN_COMPILE_PASS_8
2026-12-07T15:16:04.0714456Z M3_TXN_DIAGNOSTIC_UNIT_TESTS_PASS_12
2026-12-07T15:16:04.2085147Z M3_TXN_CASE old_failure_reproduced PASS
2026-12-07T15:16:04.2094936Z M3_TXN_CASE active_source PASS
2026-12-07T15:16:04.2101911Z M3_TXN_CASE foreign_project PASS
2026-12-07T15:16:04.2108578Z M3_TXN_CASE config_mismatch PASS
2026-12-07T15:16:04.2127813Z M3_TXN_CASE archived PASS
2026-12-07T15:16:04.2155962Z M3_TXN_CASE stale_version PASS
2026-12-07T15:16:04.2182663Z M3_TXN_CASE cancelled PASS
2026-12-07T15:16:04.2209592Z M3_TXN_CASE timed_out PASS
2026-12-07T15:16:04.2234995Z M3_TXN_CASE terminal PASS
2026-12-07T15:16:04.2250259Z M3_TXN_CASE active_after_refusals PASS
2026-12-07T15:16:04.2254789Z M3_TXN_REGRESSION_PASS_10
2026-12-07T15:16:04.4897900Z NI06_SETTLEMENT_CONTROLS_PASS 10
2026-12-07T15:16:04.4898343Z NI06_GENERATED_CONTROLS_PASS 39
2026-12-07T15:16:04.5640388Z M3_TXN_GENERATED_PREFLIGHT_PASS
2026-12-07T15:16:11.3656367Z SHEA_SQLITE_SCOPE 3.45.1-1ubuntu2.11 cd3e4e63e95dad04bbfb8e4ad5cc632eda97a8ed61bef8ab7fb945a5bf3e722a 3.45.1 GENERATED_ONLY
2026-12-07T15:16:12.5069574Z SHEA_SOURCE_BLOBS_PASS 2288 31889069
2026-12-07T15:27:09.7560081Z SHEA_BUILDER_TRANSFERS 10 22356638 2
2026-12-07T15:27:09.7561927Z SHEA_PILLOW_BUILT pillow-13.1.0.dev0-cp311-cp311-manylinux_2_38_x86_64.manylinux_2_39_x86_64.whl 9939733 46c5c1651a44ca0ffc2afd74b99c80c991204c45570458cfb7da1d65a31e1c01 0a8fe31becb09536e4d1dae3a4fef6869c8a0d7fe466f9195ff594401f9dae9c
2026-12-07T15:27:16.9142339Z SHEA_STAGED_ARCHIVES_PASS 80 77 126400985
2026-12-07T15:27:39.2667120Z C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK
2026-12-07T15:27:39.2667768Z C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK
2026-12-07T15:27:59.1353465Z SHEA_STOP COMMAND_BOUND
```

Eight compile checks, twelve diagnostic tests, ten direct transaction regressions, 39 generated controls including ten settlement passed. Four retained admission unit tests were also passed by the workflow before the twelve-test marker. Actual regression used AST-extracted exact product provenance/fence helpers and fixture connection/schema adapter, real generated SQLite file, not entire application. Original failure reproduced with matching SHA256; nine fixed-path cases proved correct result/refusals and unchanged DB bytes, released lock and absent sidecars. Test removes exact generated database and requires empty scratch; subsequent shell rmdir succeeded as later markers observed. All ten cases earned at direct-regression level. No claim of complete application training.

## First failure and infrastructure limitation

180 consecutive controller commands exited zero; previous admitted full path had 184 commands. Pillow source build completed at 15:27:09Z, approximately 11m10s after activation, 80 archives admitted, 77 transfers, 126400985 bytes, Python/Pillow pre-use features passed. Last completed command 180 node exit 0 at 15:27:56Z. SHEA_STOP COMMAND_BOUND at 15:27:59.1353465Z. No fresh runtime admission marker; source controller d335faba0e3e8a7142c95da5c3112e08ceea6ff8 calls frontend_witness before final fresh admission. Workflow sets monotonic hard deadline +1320s; controller subtracts 600s witness reserve, leaving 720s for checkout/preflight/admission. Activation 15:15:59.0671409Z to stop 15:27:59.1353465Z = about 720.07s, strongly consistent with admission deadline exhaustion during frontend preparation. COMMAND_BOUND combines min(global admission deadline, per-command deadline), output <=16MiB and free disk >=8GiB; actual specific failed subcondition and command-181 details were not retained. Do not assert exact subcondition as proven. No evidence of another application defect. Existing controller's run finally calls settle(child); absence of native settlement marker for failed command means its exact process-group outcome is not independently proven. Provider job terminal and cleanup step success, not proof of scratch deletion or full child custody.

## Application and settlement

No actual application training, no served model artifacts, no M3 functional/audit markers, no application service startup, no full scratch-removal marker. Controller stops prior to witness creation/launch gate, so application settlement is not applicable; no claim of verified final model custody or full runner settlement. Direct regression DB removed and lock release proven. Provider cleanup observed, remaining infrastructure scratch disposal not independently inspected. No replay or new run. Retain one-line candidate and QA via exact operation/receipt references, preserve 117 existing detached records. Consume/disarm one-use authority and clear terminal pending run.

## Disposition and next engineering decision

M3 direct transaction regression 10/10, actual repaired application training 0/1, committed model verification 0/1, M3 functional 1/8, audits 0/2. No formal score change; M2 7/7 NI-A 8/8 NI 66/100 C5 8/8 P4 source15/17 official14/20, Gate C unverified, NI-B parked. R0 additional paid resources requested, account billing uninspected. No product promotion, phase, native, owner-device, security or installer change. Do not repeat broad diagnostics or change the tested source repair. Before any fresh execution, review a proportionate bounded verification route with realistic admission budget and distinct bounded deadline/output/disk diagnostics. Consider direct authenticated backend-only witness if existing trust/lease/source/runtime and retained dependency admission permit it, rather than unrelated frontend build/report workflow; no relaxation of existing controls, no unreviewed acquisition or paid persistent cache. Any fresh run requires exact applicable owner authority. Do not proceed into full M3 until actual repaired application training and model publication verified.