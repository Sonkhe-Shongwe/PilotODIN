# PilotODIN | Second hosted lifecycle failure: diagnostic and prepared correction

9 December 2026. Owner asks "failed check and fully diagnose". Exact adopted Section4 a64f5d0341e7cfedf26814ea6d45e0e94f272795 and hosted extension unchanged. Starting HEAD 19320fb4be64a811968106438ce010ba39a44623, state be799b664b34cd0e6e0bd3a886f62727e3187b1b; all 16 task.read pins verified. [First failure](./PILOTODIN_ODIN_PRODUCT_LIFECYCLE_HOSTED_FAILURE_AND_CORRECTION1_2026-12-09.md) retained.

## Actual outcome

[Run 48317943487](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48317943487), job148352331923, activation 84b337e70a0118349a82c2fa1d1595bafe1e6a94, attempt1, terminal FAILURE at 14:06:09Z. Setup and cleanup successful, zero artifacts. Decoded job log 30189 characters,389 lines. Python exit2, outer1. Key actual lines:
- 13:56:54.2186368Z P4_MANAGED_INPUTS_PASS 5 20261129.29.1
- 13:57:01.5479552Z SHEA_SOURCE_BLOBS_PASS 2356 32511127
- 13:57:01.9145118Z P4_PAIRED_LOCAL_ONLY_PREFLIGHT_PASS
- 14:05:31.9994198Z SHEA_STAGED_ARCHIVES_PASS 80 77 126400985
- 14:06:06.0100849Z P4_FRONTEND_TYPECHECK_PASS
- 14:06:07.4678039Z SHEA_COMMAND 185 python 2
- 14:06:07.4678668Z P4_TEST_OUTPUT_SHA256 4e530c2be1321212719877d4fe0e104c15555160a28fc88cbf12abe6fdc8462f
- 14:06:07.4681806Z P4_TEST collecting ... collected 0 items / 3 errors
- 14:06:07.4689195Z P4_TEST E   backend.workspace_boundary.WorkspaceBoundaryError: Runtime workspace requires writer ownership
- 14:06:07.4712456Z SHEA_STOP COMMAND_FAILED_185
- 14:06:07.7654828Z P4_HOST_SETTLED exit=1 scratch_removed=true no_artifacts=true

All three collection errors trace storage.py line27 -> workspace_boundary.py storage_home line602 -> _reject_unleased_runtime line573. First attempt 12 collected/2 errors, second zero collected/3 errors; zero backend cases executed in either. Both dependency provisioning/typecheck passed, second paired-network probe passed. Pillow same-job wheel 9939792 bytes SHA256 1a73e3c6f31bbe940a8aa40735f1003567c4ced5cbb1a2fd6a25b8d4de92d23b. Builder10 GETs/22356638 reserved bytes/2 fetches. No persistent cache or paid resource; billing dashboard uninspected.

## Root cause and remaining risks

Exact unchanged candidate 62172ae07b56b56133edb066b2c0a6a0421f3850, tree 1a0ab7f2dbdc34fe776869d839e130ef65e451d3. Both errors are harness errors from mixing runtime launch with established in-process regression fixtures.
- network_policy.py fa0503b21a004b4b998cd7487b2180ba6f2cc3e9 requires explicit local-only/standard mode to be paired with dev mode, loopback origin/port and fresh capability. First harness set only network mode.
- workspace_boundary.py 8a2eacbf262fb2346e96c66b68e80dd035221870 lines565-633 refuses runtime variables in unleased process. Correction1 supplied paired dev mode to pytest. storage.py 61049e07ef7bf424c4804f48114b6b5ca8e10081 correctly refuses.
- server_entry.py ce4e53763b8b39fb89aaeae2dce25977591f32a3 admits serving trust and exact workspace, holds writer lease, then imports main. Acquiring lease for this pytest suite would conflict with per-case storage.HOME/DB_PATH redirection. Do not bypass or fake guard/lease.
- tests/conftest.py 72137a41fda857b6188946bdc000668d26775f9a, fixture_http.py 8a52621f8b3fb3daa1e1ee4576769a43171dd197 and test_c1_product_integration.py f17d4ee7de6976d559518a23ae93736f8f159e15 establish disposable in-process fixture, actual RequestGuard/TestClient and owned DATA supervisor, no network listener. Existing live-dev-backend-tests.yml b457fe945d40e3862340205cf7f8f84c19cf170a uses explicit temporary PILOTODIN_HOME without runtime-mode variables. This is not full runtime-factory/physical writer-lease acceptance.
- Frozen 30 cases: 12 disposable SQLite callback, seven existing owned HTTP, 11 adaptive owned HTTP (eight functions, parameterized). Actual collection incomplete, not a test pass. Existing autouse forbid_inference denies planner/provider/Ollama/bundled generation; adaptive tests reuse it. Reviewed launch, journal, report reconstruction, resource lease block/terminal/reap, and frozen test contract. DB failure test checks exempt status and directly inspects disposable DB rather than accessing DATA route with blocked lane. No additional observed functional failure; cannot rule out latent defects before execution. Source review and TypeScript check are not runtime qualification.

## Prepared final causal correction, not activated

Detached QA 1c1ce18eaece1ccebf93e4b7c5a98baf4e0d2c58, tree 4573499600ab4afcaf2504ac35fdc5faffdd1f0a, script 0c929ef22c4320db7ae2df79838b9942405cb90d. Exact one-file change relative to b94176c71cab212dbd54ad4486ca00a6b9254ed1; product, tests, arithmetic expectations, locks, dependency graph unchanged. Separate paired local-only policy process from clean explicit disposable fixture environment with runtime keys absent. Positive real workspace admission and negative real paired-unleased refusal before expensive dependency acquisition. Fixture uses existing standard test mode (not local-only runtime), retains provider/generation denial and adds Python audit hook refusing socket connection/sendto/DNS events before pytest import; not OS/native isolation. One pytest invocation unchanged selection/flags/300s, single threads. Backend execution before frontend install/typecheck. Exact script readback and one-file compare verified, not executed. No production guard changes. Audit hook is an additional harness design choice; any incompatibility must be diagnosed, not bypassed blindly.

Owner requested full diagnosis, no third activation issued. Both prior attempts consumed/no replay; one remaining evidenced causal correction under existing macro authority. Next continuation bind exact prepared correction to fresh source/dependency/runner eligibility, one new non-force control activation, inspect actual positive/negative probes and terminal results. Stop if unresolved or last correction fails. No fourth blind retry. No model, user data, owner device, promotion, phase advancement, installer or release. Full continuation validator not executed.

P4 package03/12 previous/current2/4(50%), passed2/12, excepted0, next03.3 actual model quality/safety. Official14/20(70%), source15/17(88.2%), D0/2, M01 parked6/8, C01-C04 16/16. New/reopened formal/source checkpoints0, deltas0, max immediate official credit0. Six original open checks and independent formal requirements unchanged. Prior M01/06/08 suspended.
