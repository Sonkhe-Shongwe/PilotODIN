# LIA-2 | Exact level-4 trace verbosity correction and source-only regression PASS

1 December 2026. Operation P4-LIA2-TRACE-VERBOSITY-SYNTHETIC-ONCE-20261201. [Owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-targeted-lia-2-trace-verbosity-correction). [Prior corrected native failure](./P4_LIA2_CORRECTED_NATIVE_PROFILE_RESULT_46595572629.json) and [prior source correction](./P4_LIA2_STARTUP_LOG_CORRECTION_46590878730.md) retained. Write-ahead 1142fdcc644f6cb8f7e1ecba903604aea3568be2, prepared verification 8e80af26bac8e3226d2dfbef601c6d5b4749d8a3, activation 034085df940f55b63477c80648bb28790f9915c8. Exact detached candidate 8a2e0d2c5247f28d64256fd80983371d0f5b53d1, tree 71a8b5c6d22e51fee8deabab3eb3d5d3719fb2e5, parent 7d1a6c02cc44e1c52438d8e83d36b95a18a7e3cc. Verified three-file provider compare:

- qa/p4_research/liquid_profile.py 4216722199c5424fceee28f0b93f25f783f4f718
- tests/test_liquid_profile.py 3a88aeb9c2a08e2199ef4e2730c855ab2dfc15c4
- tests/test_liquid_profile_driver.py 347805ab14ddf3771f1b847155b3a5bb7f73e034

## Source-supported cause and narrow correction

Pinned upstream b12864 commit 2924a0e26b10f75e3f970443d5fca204cea4cae1. common/common.h blob aa454944c98bd82f722f3b9ab231138016ff6638 line 563 defaults verbosity to 3. common/arg.cpp blob 7b9db4263b73dc455332ac2ba998d6eeec630aab line 793 sets threshold from params; lines 4021–4036 set it from --log-verbosity. common/log.h blob 93ea58e76158add30c7050032d641261317af800 lines 23–33 define INFO 3 and TRACE 4. common/log.cpp blob 25f12684e7a7d67382e8b1e760f895b796124549 lines 548–566 maps GGML_LOG_LEVEL_INFO to TRACE and drops messages above threshold. src/llama-context.cpp blob 35308bf3eb300660f35e40bbd1fc797c7417159e lines 443–446 emits both required fields through LLAMA_LOG_INFO. This explains why default level 3 cannot emit these fields through that callback. Prior raw native logs not retained, so exact observed cause and future runtime success not independently proven.

Only fixed --log-verbosity 4 added equally to both launch configurations; both prior no-prefix/no-timestamp flags retained. Two existing test methods assert exact option/level for both configurations and fake host launch; core assertion rejects unlimited/alternate verbosity options. No parser, driver, stage, strict benchmark, numerical batch requirements, prompt, scoring, authority gate, privacy, acquisition or resource limit changes. Prior 1 MiB startup log cap and 1 GiB scratch cap remain; increased trace output might reach those caps in actual use, causing fail-closed refusal. Private raw log remains unretained, no raw log output or weakening of evidence requirements. Both drivers remain dormant; ALLOW_B_AFTER_INACTIVITY false. Exact new 19 source pins derive from previous correction pin map overlaid with three-file delta above.

## Actual regression evidence

[Run 46598079980](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/46598079980), [job 142472109377](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/46598079980/job/142472109377), one completed SUCCESS job attempt 1; created 2026-12-01T07:24:24Z, updated 2026-12-01T07:24:36Z. Standard Ubuntu 24.04 public runner image 20261122.23.1, CPython 3.12.3. 19/19 source identity/compile checks, both native drivers disarmed, 22/22 existing regression methods (13 core, 8 fake host, 1 original evaluator integration), now including exact trace option assertions. Zero uploaded artifacts. Actual log:

```text
2026-12-01T07:24:33.6989713Z LIA2_TRACE_VERBOSITY_SOURCE_COMPILE=19/19
2026-12-01T07:24:33.6990446Z LIA2_BOTH_NATIVE_DRIVERS_DISARMED=CONFIRMED
2026-12-01T07:24:33.6990948Z CPYTHON_VERSION=3.12.3
2026-12-01T07:24:33.9174419Z test_all_caps (test_liquid_profile.MatrixTests.test_all_caps) ... ok
2026-12-01T07:24:33.9175517Z test_fixed_flags_and_owned_settlement (test_liquid_profile.MatrixTests.test_fixed_flags_and_owned_settlement) ... ok
2026-12-01T07:24:33.9179409Z test_hard_failures_stop_matrix (test_liquid_profile.MatrixTests.test_hard_failures_stop_matrix) ... ok
2026-12-01T07:24:33.9182474Z test_matrix_order_same_bodies_and_redaction (test_liquid_profile.MatrixTests.test_matrix_order_same_bodies_and_redaction) ... ok
2026-12-01T07:24:33.9196968Z test_startup_batch_diagnostic_codes (test_liquid_profile.MatrixTests.test_startup_batch_diagnostic_codes) ... ok
2026-12-01T07:24:33.9200330Z test_startup_batch_requires_actual_log (test_liquid_profile.MatrixTests.test_startup_batch_requires_actual_log) ... ok
2026-12-01T07:24:33.9203921Z test_timeout_retains_grade_and_requires_settlement_and_explicit_b (test_liquid_profile.MatrixTests.test_timeout_retains_grade_and_requires_settlement_and_explicit_b) ... ok
2026-12-01T07:24:33.9205388Z test_topology_skip_and_replay (test_liquid_profile.MatrixTests.test_topology_skip_and_replay) ... ok
2026-12-01T07:24:33.9208817Z test_body_drip_and_job_deadline (test_liquid_profile.TransportTests.test_body_drip_and_job_deadline) ... ok
2026-12-01T07:24:33.9209571Z test_inactivity_and_absolute_headers (test_liquid_profile.TransportTests.test_inactivity_and_absolute_headers) ... ok
2026-12-01T07:24:33.9211888Z test_loopback_and_auth_and_json (test_liquid_profile.TransportTests.test_loopback_and_auth_and_json) ... ok
2026-12-01T07:24:33.9214788Z test_response_framing_and_truncation (test_liquid_profile.TransportTests.test_response_framing_and_truncation) ... ok
2026-12-01T07:24:33.9215530Z test_valid_chunked (test_liquid_profile.TransportTests.test_valid_chunked) ... ok
2026-12-01T07:24:33.9227095Z test_asset_tampering_refuses_before_launch (test_liquid_profile_driver.BindingTests.test_asset_tampering_refuses_before_launch) ... ok
2026-12-01T07:24:33.9227897Z test_failure_redaction (test_liquid_profile_driver.BindingTests.test_failure_redaction) ... ok
2026-12-01T07:24:33.9229863Z test_hard_disarm (test_liquid_profile_driver.BindingTests.test_hard_disarm) ... ok
2026-12-01T07:24:33.9241482Z test_invalid_startup_batch_or_auth_settles (test_liquid_profile_driver.BindingTests.test_invalid_startup_batch_or_auth_settles) ... ok
2026-12-01T07:24:33.9248423Z test_shared_staging_two_settled_workers (test_liquid_profile_driver.BindingTests.test_shared_staging_two_settled_workers) ... ok
2026-12-01T07:24:33.9257256Z test_startup_log_failure_before_auth (test_liquid_profile_driver.BindingTests.test_startup_log_failure_before_auth) ... ok
2026-12-01T07:24:33.9261734Z test_uncertain_launch_retains_scratch (test_liquid_profile_driver.BindingTests.test_uncertain_launch_retains_scratch) ... ok
2026-12-01T07:24:33.9266778Z test_unsettled_listener_blocks_disposal (test_liquid_profile_driver.BindingTests.test_unsettled_listener_blocks_disposal) ... ok
2026-12-01T07:24:33.9471784Z test_original_matrix (test_liquid_profile_driver.OriginalScorerTests.test_original_matrix) ... ok
2026-12-01T07:24:33.9472745Z Ran 22 tests in 0.030s
2026-12-01T07:24:33.9473013Z OK
2026-12-01T07:24:34.0078198Z LIA2_TRACE_VERBOSITY_REGRESSION=PASS
```

Original workflow 7570e99728ae00f5aa1d518efa29db21e28d50ef, marker 4f73697ce017fdf026821e56bca8ebc9ef2ed931, disarmed workflow 515e90600c700517d05065680579ab6bbf7a0b65. No native execution or model/runtime acquisition, no additional dependencies, retries, product integration or phase advancement. Selected standard public Linux runner for exact source-only testing; expected R0 additional runner charge, private account billing not independently inspected. Native Windows behavior not verified; no new performance, semantic quality or actual batch evidence. No further activation under this approval.

## Disposition

Exact source correction and regression verification complete. A new native experiment is not authorised. If explicitly approved later, review and bind exact candidate 8a2e0d2c5247f28d64256fd80983371d0f5b53d1, tree 71a8b5c6d22e51fee8deabab3eb3d5d3719fb2e5, unchanged dormant profiling driver 8f44ff186a757e998a0d9e9a24e68e67c1a4a478, prior approved LICENSE hash and fresh one-use workflow/marker. All prior finite comparison limits apply unchanged, including log cap, scratch cap and ALLOW_B_AFTER_INACTIVITY false; no automatic replay or retry. Park if not approved. Official P4 14/20; source 15/17; C5 scoped 8/8; D0/2. Zero new acceptance credit. Preserve all unrelated holds and prior receipts.
