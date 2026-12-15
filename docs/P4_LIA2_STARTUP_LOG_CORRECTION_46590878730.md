# LIA-2 | Narrow startup-log correction and exact synthetic regression PASS

1 December 2026. Operation P4-LIA2-STARTUP-LOG-SYNTHETIC-ONCE-20261201. [Owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-narrow-lia-2-startup-log-correction). Previous native failure retained in [run 46566843252 receipt](./P4_LIA2_NATIVE_PROFILE_RESULT_46566843252.json). Source-only preparation write-ahead 52a33847e4008de9c2738901bcb5714ce11901e9; prepared verification be0cf96b9390f91ed063714332a7566e61ed04ce; activation 403aea49fe8d356021f4cf71352058b4fe4a8984. Exact corrected detached candidate 7d1a6c02cc44e1c52438d8e83d36b95a18a7e3cc, tree 90fdd0c74c2ef4637f6d12d6db79002be3776fd7, parent 8c4f9b5ed8b62c6869db6f28cc3514c92b3fafef. Four-file delta verified by provider compare:

- qa/p4_research/liquid_profile.py 4dde95aa9014aeab1ec3b8cdbe8e07f494941a0e
- qa/p4_research/liquid_profile_driver.py 8f44ff186a757e998a0d9e9a24e68e67c1a4a478
- tests/test_liquid_profile.py 258fd1ae2bc2c73a08192c86ef2907f1d88290aa
- tests/test_liquid_profile_driver.py 6d1abad4699db57873c447984f6e230a5c3cf444

## Correction

Pinned upstream b12864 commit 2924a0e26b10f75e3f970443d5fca204cea4cae1, common/arg.cpp blob 7b9db4263b73dc455332ac2ba998d6eeec630aab lines 4037–4051 confirms the two negative flags. Prior source review records default enabled prefix/timestamps and file logging formatting. Explicit --no-log-prefix and --no-log-timestamps apply identically to A and B. No cache, thread, batch, model, request, scoring, deadline, security, licensing, resource or acceptance changes. Parser requires actual complete newline-terminated, unique bare n_batch=2048 and n_ubatch=512 evidence in a nonempty bounded 1 MiB log. It rejects observed standard timestamp/info-prefixed fields rather than silently normalising them; distinct fixed redacted per-field codes for missing, duplicate, prefixed, malformed, incomplete and mismatched values. Missing/read-failed log has distinct fixed codes. No raw log, paths, prompts, credentials or arbitrary exception strings retained. No guessing values or skipping batch gate. Fake host tests ensure failure before auth/generation with owned settlement; prior exact original scorer matrix still tested. Native flags remain disarmed, ALLOW_B_AFTER_INACTIVITY false; original strict driver and all 15 other pinned files unchanged.

## Actual source-only verification

[Run 46590878730](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/46590878730), [job 142448142341](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/46590878730/job/142448142341), attempt 1, exactly one completed SUCCESS job. Provider created 2026-12-01T06:29:49Z, updated 2026-12-01T06:30:06Z. Ubuntu 24.04, image 20261122.23.1; CPython 3.12.3. Checkout and clean tree assertions, 19 source pins and compile checks, both disarm guards, 22/22 regression methods (13 profile, 8 fake host binding, 1 original evaluator integration) passed in one run, including two new methods. New parser test exercises 15 negative fixtures; new host test exercises missing/prefixed startup logs, no auth/generation, settlement and disposal. Actual output (not echoed script):

```text
2026-12-01T06:30:02.8321412Z LIA2_STARTUP_CORRECTION_SOURCE_COMPILE=19/19
2026-12-01T06:30:02.8322118Z LIA2_BOTH_NATIVE_DRIVERS_DISARMED=CONFIRMED
2026-12-01T06:30:02.8322689Z CPYTHON_VERSION=3.12.3
2026-12-01T06:30:03.0851481Z test_all_caps (test_liquid_profile.MatrixTests.test_all_caps) ... ok
2026-12-01T06:30:03.0852552Z test_fixed_flags_and_owned_settlement (test_liquid_profile.MatrixTests.test_fixed_flags_and_owned_settlement) ... ok
2026-12-01T06:30:03.0856274Z test_hard_failures_stop_matrix (test_liquid_profile.MatrixTests.test_hard_failures_stop_matrix) ... ok
2026-12-01T06:30:03.0858575Z test_matrix_order_same_bodies_and_redaction (test_liquid_profile.MatrixTests.test_matrix_order_same_bodies_and_redaction) ... ok
2026-12-01T06:30:03.0874491Z test_startup_batch_diagnostic_codes (test_liquid_profile.MatrixTests.test_startup_batch_diagnostic_codes) ... ok
2026-12-01T06:30:03.0878348Z test_startup_batch_requires_actual_log (test_liquid_profile.MatrixTests.test_startup_batch_requires_actual_log) ... ok
2026-12-01T06:30:03.0882070Z test_timeout_retains_grade_and_requires_settlement_and_explicit_b (test_liquid_profile.MatrixTests.test_timeout_retains_grade_and_requires_settlement_and_explicit_b) ... ok
2026-12-01T06:30:03.0883939Z test_topology_skip_and_replay (test_liquid_profile.MatrixTests.test_topology_skip_and_replay) ... ok
2026-12-01T06:30:03.0888235Z test_body_drip_and_job_deadline (test_liquid_profile.TransportTests.test_body_drip_and_job_deadline) ... ok
2026-12-01T06:30:03.0889713Z test_inactivity_and_absolute_headers (test_liquid_profile.TransportTests.test_inactivity_and_absolute_headers) ... ok
2026-12-01T06:30:03.0891018Z test_loopback_and_auth_and_json (test_liquid_profile.TransportTests.test_loopback_and_auth_and_json) ... ok
2026-12-01T06:30:03.0894060Z test_response_framing_and_truncation (test_liquid_profile.TransportTests.test_response_framing_and_truncation) ... ok
2026-12-01T06:30:03.0894715Z test_valid_chunked (test_liquid_profile.TransportTests.test_valid_chunked) ... ok
2026-12-01T06:30:03.0907037Z test_asset_tampering_refuses_before_launch (test_liquid_profile_driver.BindingTests.test_asset_tampering_refuses_before_launch) ... ok
2026-12-01T06:30:03.0907803Z test_failure_redaction (test_liquid_profile_driver.BindingTests.test_failure_redaction) ... ok
2026-12-01T06:30:03.0910077Z test_hard_disarm (test_liquid_profile_driver.BindingTests.test_hard_disarm) ... ok
2026-12-01T06:30:03.0922379Z test_invalid_startup_batch_or_auth_settles (test_liquid_profile_driver.BindingTests.test_invalid_startup_batch_or_auth_settles) ... ok
2026-12-01T06:30:03.0929279Z test_shared_staging_two_settled_workers (test_liquid_profile_driver.BindingTests.test_shared_staging_two_settled_workers) ... ok
2026-12-01T06:30:03.0938180Z test_startup_log_failure_before_auth (test_liquid_profile_driver.BindingTests.test_startup_log_failure_before_auth) ... ok
2026-12-01T06:30:03.0942267Z test_uncertain_launch_retains_scratch (test_liquid_profile_driver.BindingTests.test_uncertain_launch_retains_scratch) ... ok
2026-12-01T06:30:03.0947177Z test_unsettled_listener_blocks_disposal (test_liquid_profile_driver.BindingTests.test_unsettled_listener_blocks_disposal) ... ok
2026-12-01T06:30:03.1156811Z test_original_matrix (test_liquid_profile_driver.OriginalScorerTests.test_original_matrix) ... ok
2026-12-01T06:30:03.1157716Z Ran 22 tests in 0.031s
2026-12-01T06:30:03.1158111Z OK
2026-12-01T06:30:03.1576834Z LIA2_STARTUP_CORRECTION_REGRESSION=PASS
```

Original workflow blob 744a01e76d84a1aff5de1ceff799da40f114b3ce; marker ce3d05f81601e48de570380286be7fb31ee1c707; disarmed workflow blob 5e2bdd6a202833f04bc4778252ab2e68df46906e. Zero uploaded artifacts; no native model/runtime acquisition or execution, no package installation, no product integration, no retries. Standard public runner, no additional runner charge expected; account billing not independently inspected. Source-only verification used one standard public Linux job because direct exact-source local access was unavailable in the isolated session. No model/runtime startup observation in this job. The prior startup log was not retained, so source-supported format mismatch is not conclusively proven as the actual prior failure. Synthetic pass verifies source logic, not the effective batch or actual model behavior on Windows. No further workflow activation under this approval.

## Disposition

Source correction verified. Native profiling remains held pending fresh explicit owner decision, not automatically retried. If owner authorises a new finite experiment, bind corrected candidate 7d1a6c02cc44e1c52438d8e83d36b95a18a7e3cc, tree 90fdd0c74c2ef4637f6d12d6db79002be3776fd7, revised exact profiling driver 8f44ff186a757e998a0d9e9a24e68e67c1a4a478, original notice hash and fresh one-use workflow/marker. Preserve earlier exact finite proposal: one standard public Windows x64 job attempt 1, 30 min outer/24 min internal with 30 s reserve, 90 s absolute/60 s inactivity, two sequential launches maximum, one active owned worker, 2 GiB available floor, A 2/2 and B 2/4 with four-CPU reviewed topology and settled A; no B after A timeout; three fixed original cases each, max six generations, <=142 loopback requests, exact model/runtime acquisition once at most 756316438 bytes, metadata <=1 MiB, <=20 HTTPS requests, scratch <=1 GiB, redacted receipt <=65536 B, no retries or paid resource, no changes to strict evaluation, owner data, distribution or integration. No native approval inferred from this receipt. If not authorised, park the candidate. Official P4 14/20, source 15/17, C5 8/8 scoped, D0/2; zero new acceptance credit. All other holds and historical receipts preserved.
