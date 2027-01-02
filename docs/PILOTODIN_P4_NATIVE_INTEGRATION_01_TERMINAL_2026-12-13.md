# P4 | Native checkpoint integration 01 terminal admission refusal

13 December 2026. Exact operation P4-RAPID-NATIVE-INTEGRATION-01, [actual run 49102265028](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/49102265028), job 151042869473, attempt 1; activation 27be08b07ead289dbcf384d690c24cc3c6c9b320. One run, terminal FAILURE; admission step failed, assembly/checkpoint/native QA step skipped, zero artifacts. No replay. Exact corrected detached candidate fetched and checked out successfully: 38fbbf51bda90dbe63ddb1171c6535a1c89d67fa / tree 22a28e3e265643d15a9e6f54a79eac9e6ca20105. All 54 source/QA/lock pins required by the executed recipe passed before RAPID_REQUEST_ADMITTED. Git candidate checkout blocker resolved on actual host. Adapter source pins checked at Git API before activation, but later actual Windows adapter syntax/pin gate was not reached. Actual emitted evidence, excluding echoed recipe:

```text
2026-12-13T11:10:46.8394738Z RAPID_EARLY_LOCK_PINS_PASS 2/2
2026-12-13T11:10:49.8370507Z RAPID_ASSEMBLY_FIXTURE_PASS test_assembly_controller.py
2026-12-13T11:10:50.0097926Z RAPID_ASSEMBLY_FIXTURE_PASS test_assembly_handoff.py
2026-12-13T11:10:50.1861908Z RAPID_ASSEMBLY_FIXTURE_PASS test_openmp_handoff.py
2026-12-13T11:10:50.6493603Z RAPID_ASSEMBLY_FIXTURE_PASS test_private_smoke_diagnostics.py
2026-12-13T11:10:50.9601311Z RAPID_ASSEMBLY_FIXTURE_PASS test_quality_receipt_audit.py
2026-12-13T11:10:51.0716480Z RAPID_SYSTEM_RUNTIME_FIXTURES_PASS 8
2026-12-13T11:10:51.2470721Z PILOT_LOCKED_OPENMP_FIXTURES_PASS 8
2026-12-13T11:10:51.6314251Z PDP_NATIVE_TEST_MANIFEST_SYNTAX_PASS
2026-12-13T11:10:55.1062638Z PDP_NATIVE_INTEROP_COMPILE_PASS
2026-12-13T11:10:55.2899402Z PDP_IMPORT_STAGE_CONTROL_PASS dialog
2026-12-13T11:10:55.2903042Z PDP_IMPORT_STAGE_CONTROL_PASS available
2026-12-13T11:10:55.2903542Z PDP_IMPORT_STAGE_CONTROL_PASS click
2026-12-13T11:10:55.2904005Z PDP_IMPORT_STAGE_CONTROL_PASS active
2026-12-13T11:10:55.2904521Z PDP_IMPORT_STAGE_CONTROL_PASS filename
2026-12-13T11:10:55.2905044Z PDP_IMPORT_STAGE_CONTROL_PASS none
2026-12-13T11:10:55.2905842Z PDP_IMPORT_ENDPOINT_ORDER_CONTROL_PASS
2026-12-13T11:10:55.2906835Z PDP_IMPORT_AFFECTED_CONTROLS_PASS
2026-12-13T11:10:55.2930902Z RAPID_REQUEST_ADMITTED P4-RAPID-NATIVE-INTEGRATION-01 candidate=38fbbf51bda90dbe63ddb1171c6535a1c89d67fa tree=22a28e3e265643d15a9e6f54a79eac9e6ca20105
2026-12-13T11:10:58.1457299Z PDP_HOST_READINESS sample=1 activeWindowsLicenses=1 image=20261207.389.1
2026-12-13T11:11:01.8967733Z M01_DOCKER_FAILURE {"exit":1,"stage":"host"}
```

Native import control markers emitted during mocked stage tests, not actual product launch. Five assembly fixture suites, system runtime and OpenMP fixtures, native syntax/interop, six mocked stage controls and endpoint order passed. Windows licence sample1 active=1, image20261207.389.1. Existing exact runtime script 7de0751797782fa2932a12bdb4e4b74341ae40d8 lines8–12,16–31: Dock wraps docker version/info/context inspect with same host-stage label. Actual M01_DOCKER_FAILURE exit1 stage host followed by DOCKER_host. No successful M01_HOST or M01_HOST_ADMISSION_PASS marker. Cannot tell which of three calls failed or why: wrapper intentionally withholds command output and does not identify individual call. Thus host/daemon admission failure, not proven Docker absence/version/licence/image mismatch or product defect. No expensive assembly, application/model acquisition by build step, real kit journal, actual product launch, endpoint measurement, graphical profile, Quality/reopen or native HOT correction. Provider orphan cleanup line is not independent descendant/scratch settlement proof; no settlement inference. No new cache/artifact/paid feature requested; billing uninspected. No formal credit.

NEXT: improve precise read-only Docker host-stage classification (separate version/info/context result codes with bounded allowlisted diagnostics), review existing admitted runtime build route and component reuse eligibility. Do not weaken daemon/image/licence checks, start/modify services or change provider without authority, blindly replay this operation or use a fresh host observation as proof of the historical cause. Actual native integration remains blocked pending distinct applicable host admission; prioritize independently feasible WARM eligible components only with rights/capacity evidence. Preserve original native08/12/13 and unknown settlement; exact corrected candidate remains in custody. No installer/release/model/owner-device work. Official14/20, source15/17, 06 3/4, 07 1/5, D0/2, packages2/12 zero exceptions; new/reopened IDs0, maximum immediate official credit0, NEXT 06.4/R02.5 countdown unknown. Preserve 289 detached records,25 risks, unknown owner-local work and all separate authority restrictions.
