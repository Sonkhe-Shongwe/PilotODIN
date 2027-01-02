# LIA-2 | Exact original-source synthetic verification PASS

1 December 2026. Operation P4-LIA2-ORIGINAL-SOURCE-SYNTHETIC-ONCE-20261201. [Owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-one-lia-2-original-source-synthetic-verification); [exact verification proposal](./P4_LIA2_FINAL_SOURCE_VERIFICATION_2026-12-01.md). Activation a83b17cd13dfacea51920ebab17bc972c9d5d0b8; source 8c4f9b5ed8b62c6869db6f28cc3514c92b3fafef; tree ba40fbf1c7259090ca2867f42b5d46f23a26e5df. Prepared parent 36379b5598dbb35761f7a06b4bc3bf3043e93b48. Original workflow blob 94f6e5d033081195dfe19ee39c4b33df867ed7f0; marker blob 9128f322143e2562aee268740ff17b5aa854451d; terminal disarmed workflow blob ccfd2cac16d218d8cac4136df1e4fa24715af091.

## Terminal evidence

[Run 46559545939](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/46559545939), attempt 1, push, completed SUCCESS. Exactly one job [142343175100](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/46559545939/job/142343175100), original-source-synthetic, SUCCESS; checkout, verification and cleanup steps successful. Provider run created 2026-12-01T02:14:26Z; updated 2026-12-01T02:14:40Z. Ubuntu 24.04.5 / image ubuntu-24.04 / 20261122.23.1; CPython 3.12.3. Exact source/tree checks and clean checkout assertions passed. Actual output lines (not echoed script text):

```text
2026-12-01T02:14:38.1023121Z LIA2_SOURCE_IDENTITY_AND_COMPILE=19/19
2026-12-01T02:14:38.1023675Z LIA2_NATIVE_DISARM=CONFIRMED
2026-12-01T02:14:38.1023964Z CPYTHON_VERSION=3.12.3
2026-12-01T02:14:38.3023655Z test_original_matrix (test_liquid_profile_driver.OriginalScorerTests.test_original_matrix) ... ok
2026-12-01T02:14:38.3025052Z Ran 1 test in 0.022s
2026-12-01T02:14:38.3025302Z OK
2026-12-01T02:14:38.3208398Z LIA2_ORIGINAL_MODULE_SYNTHETIC=PASS
```

19/19 exact source identity and compilation checks passed. One previously outstanding original-module integration test passed in 0.022s with the actual original scorer modules and six fixture responses, including the intentionally wrong plan. Together with the earlier 19/19 scoped local synthetic methods this gives 20/20 identified synthetic tests across the two environments; not a single combined-suite run. Native driver flags remained disarmed. Artifact inventory zero; no model/runtime acquisition, dependency setup, native execution, retries or product integration. No additional standard runner charge expected: repository independently verified public and standard runner confirmed free by https://docs.github.com/en/actions/reference/runners/github-hosted-runners; account billing inaccessible, not independently audited. Provider emitted checkout Node.js 20 deprecation warning (forced Node.js 24); nonblocking, all steps succeeded. No new workflow run authorised by this receipt. Original strict benchmark unchanged.

## Disposition and next decision

LIA-2 source preparation and scoped synthetic verification complete. Native performance remains unmeasured. The consumed one-use approval must not be replayed; disarm exact workflow while preserving marker and historical source. P4 official 14/20 (70%), product source 15/17 (88.2%), C5 8/8 scoped, D0/2; zero new acceptance/package credit.

Next owner decision: a separate finite exploratory native comparison of the exact verified candidate 8c4f9b5ed8b62c6869db6f28cc3514c92b3fafef on a standard public Windows x64 runner, conditional on review and exact write-ahead execution binding. Proposed scope is the already documented LIA-2 matrix (2/2 vs 2/4 generation/prompt threads, three original cases each, maximum six generations; cache disabled in both; context 2048, logical batch 2048, physical batch 512; one active owned worker, two sequential launches maximum, 2 GiB available admission, B only if CPU/topology and settlement permit). Keep ALLOW_B_AFTER_INACTIVITY false unless explicitly authorised separately; any timeout stops that config and no second launch after A timeout under current default. One job attempt 1, 30-minute outer limit, 24-minute internal deadline with 30s final settlement reserve, 90s exploratory request absolute and 60s inactivity limit, <=142 loopback calls, exact previously pinned model/runtime bodies at most once (756316438 bytes), metadata 1 MiB, <=20 HTTPS hops, 1 GiB scratch, 65536-byte redacted receipt, no retries, no paid resources, no new dependencies, owner data, redistribution, strict benchmark changes or product integration. A separately reviewed exact bound driver/notice map, workflow/marker hashes and owner approval required before activation; no native execution authority in this receipt. Actual startup log format, topology, model quality, timings, settlement and physical 8 GB acceptance not yet verified; no claim that the exploratory run qualifies production. Preserve original evidence, installer freeze, all other holds, and unpublished work.
