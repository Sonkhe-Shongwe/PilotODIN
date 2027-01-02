# IPD-2 | Administrator-compatible R2 terminal result

5 December 2026. Owner-returned receipt, issued HEAD c9d54078a6087799567b66600b2d260f32790c9c, state cec400ef2de4732130fcc080611eea1b00152123, product 2ffb55d74973ba49357744a3fab4c84053622deb, tree f1c55d2b0213e0cf3811d3ff6a2f247748c112b1. Exact [binding](./P4_IPD_2_ADMIN_COMPATIBLE_R2_BINDING_2026-12-05.md), authority and all four execution asset pins matched. Official scorecard unchanged (713e705baf83ef0874dafcec698d2130b3c3e704). No observed hosted push runs.

```text
OPERATION=P4-IPD-2-LOCAL-GRAPHICAL-R2-20261205
HEAD=c9d54078a6087799567b66600b2d260f32790c9c
SOURCE_VALIDATION=PASS
IPD2_STAGE=SOURCE_AND_DEPENDENCIES
IPD2_STAGE=RUNTIME_ADMISSION
IPD2_STAGE=STATIC_VALIDATION
IPD2_ADMISSION=PASS scoped_python_metadata_wheels_native node_and_cache_bytes app_typescript js_syntax chrome_cached_trust
IPD2_STAGE=GRAPHICAL_JOURNEY
{"operation":"P4-IPD-2-LOCAL-GRAPHICAL-R2-20261205","status":"STOP_NO_REPLAY","stage":"GRAPHICAL_JOURNEY","reason":"GRAPHICAL_TEST_FAILED","acceptance_credit":0}
EXIT_CODE=1
```

## Interpretation and disposition

Owner-reported terminal failure, exit 1, but material progress: direct Administrator-compatible invocation admitted; no privilege manipulation. Exact supervisor 00252811ef8fb4bbbe8e8e4e431f1fb2ad66b480 lines 320–359 reaches source and staged graph verification, Python metadata/wheel/native admission, Chrome cached trust and application TypeScript/JS/Python checks. Admission marker and GRAPHICAL_JOURNEY stage imply exclusive port preflight passed. Lines 364–373 require actual backend health, missing/wrong capability rejection, Vite proxy health and missing-header rejection before invoking exact Playwright CLI. GRAPHICAL_TEST_FAILED occurs only when that subprocess returns nonzero, not during startup/admission. Receipt does not establish browser launch, discovered or executed test count, failed test step, assertion, browser sandbox runtime, downloads, or final worker/process/source settlement. Finally block attempts service cleanup, but success-only final checks at lines 387–400 were not reached; no independent filesystem or process inspection. No P4 acceptance delta. Credit IPD-2 preparation milestone 1 only (prepared and admitted through real authenticated services and graphical runner invocation); remaining two milestones not earned. Scoped IPD-2 1/3, official P4 14/20, source 15/17, IPD-1 3/3.

Consume/disarm R2; preserve %TEMP%/PilotODIN-IPD-2-Graphical-R2-20261205 and previous attempts, cache graph and 87 detached refs. Next action: read only retained journey-result.json and/or journey.log from exact R2 directory, bounded redacted error and test-step evidence; no backend/other logs unless material, no raw credentials, no rerun. Diagnose actual error before proposing targeted correction. No new acquisition, OS settings changes, privilege gate or speculative retry. Any changed execution requires distinct authority. No production changes, no additional paid resources requested; billing not audited. Installer frozen, P5 held.