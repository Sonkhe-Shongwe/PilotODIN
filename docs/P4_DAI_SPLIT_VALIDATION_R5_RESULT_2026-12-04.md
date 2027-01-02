# DAI R5 | Frontend admission and typecheck PASS; legacy regression assertion STOP

4 December 2026. Owner-returned terminal receipt at issued checkpoint ac2e9c38ccc379f81c7696a1ac2d55699855dfad:

```text
OPERATION=P4-DAI-SPLIT-VALIDATION-R5-20261203
WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c
CANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5
CANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435
WINDOWS_NODE=v24.22.0 x64
R2_R3_R4_TERMINAL_MARKERS=VERIFIED_PRESERVED
BACKEND_PRIOR_EVIDENCE=R4_179_PASS_NOT_RERUN
WINDOWS_ATTEMPT_RESERVED=YES
FRONTEND_SOURCE_BLOBS=306
RAW_TRANSPORT=PASS bytes=2511957
WINDOWS_SCOPED_NODE_METADATA=PASS installed=27 optional_absent=60 excluded=3 copied_files=4193 bytes=110129942
PLAYWRIGHT_QUALIFICATION=NOT_RUN_EXCLUDED
STAGE=WINDOWS_FRONTEND_RUNNING
FRONTEND_GROUP=immutable_lock_structure exit=0
FRONTEND_GROUP=scoped_compilation_closure exit=0
SCOPED_COMPILATION_FILES=147
FRONTEND_GROUP=typecheck exit=0
FRONTEND_GROUP=c5-npm-lock tests=14 passed=14 failed=0 cancelled=0 skipped=0 todo=0
FRONTEND_GROUP=p1-primary-canvas-exit tests=4 passed=4 failed=0 cancelled=0 skipped=0 todo=0
FRONTEND_GROUP=column-investigation tests=4 passed=3 failed=1 cancelled=0 skipped=0 todo=0
FIRST_NODE_FAILURE=Your data includes the dedicated full column investigator in place of shallow table
BACKEND_PRIOR_EVIDENCE=R4_179_PASS_NOT_RERUN
FRONTEND_DISPOSITION=NOT_PASSED
WINDOWS_RETAINED_METADATA=UNCHANGED
R2_R3_R4_PRESERVATION=UNCHANGED
STOP_STAGE=frontend
STOP_REASON=FRONTEND_TEST_FAILURE
STATUS=STOP_NO_REPLAY
```

Exact candidate 5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5, tree 612c58301e77cfc792a39e08a27946867a473435; runner 8171efbd80b5efe21d84cbba4847d4f0c151f39a. Owner-reported results, not independent owner-machine observation or raw TAP inspection. R4 backend evidence 179/179 retained, no rerun. R5 verifies 306 frontend source blobs/2,511,957 bytes, scoped metadata and immutable lock, compilation closure 147 files, typecheck exit 0. Frontend 21/22 executed passed (14+4+3; one failed); remaining quality-investigation-staleness, report-workflow-gates and guided/structured witness groups not reached. Playwright not qualified. Catch path reports retained metadata and R2/R3/R4 preservation unchanged; final checkout and source settlement not reached. R5 consumed, preserve all prior and current artifacts, no replay or promotion.

## Exact source diagnosis

Candidate and integrated product have identical App.tsx blob e8327b7329608a65ef31b3afbfddcda8d31bb480, ColumnInvestigation.tsx blob 2f89f8cdf703b04e29792419f86951a76c867323, and column-investigation.test.cjs blob b3c239cd3190b3636a9f964e826b706deb3beea4. Read exact sources at both commits. Independently applied all three assertions of the named failing test to exact candidate App.tsx in agent JS: import PASS, exact self-closing JSX regex FAIL, absence of shallow Column intelligence heading PASS. Lines 621-628 mount ColumnInvestigation in the understand/profile branch with original key=project.id, projectId=project.id and versionToken=qualityVersion and additional onUnsavedChange callback with embedded guard and primary draft edited/cleared notifications. Old regex requires immediate /> after versionToken and rejects any additional prop or multiline formatting. ColumnInvestigation component signature accepts onUnsavedChange. This is a demonstrably stale source-text assertion on unchanged preexisting integration, not evidence that DAI removed the component; actual browser behaviour is not established by static inspection. No raw TAP assertion line independently inspected, but exact reproduction identifies the only failing assertion in the named test. Do not modify production source to appease brittle regex or ignore failure.

## Proposed next decision

One fresh explicitly approved R6 frontend-only QA continuation on identical product candidate/tree. Correct only stale first test assertion in a separate scratch QA witness; preserve original test source and failed receipt. Prefer TS AST verification of actual import and self-closing JSX within understand/profile branch, exact key/projectId/versionToken expressions and existing onUnsavedChange callback, retain absence of shallow heading and all other three column tests. Fixture-test corrected oracle with positive existing source and negatives (missing mount, wrong key/project/version, wrong route, missing callback, shallow heading) before issue. No silent waiver, no candidate product edits; record exact QA witness identity and original test failure. Reconcile R2-R5 prior terminal markers and preserve all scratch including R5 logs; fresh exclusive R6 reservation, exact candidate frontend source bytes and retained metadata/lock/closure/typecheck/settlement admission as appropriate. Retain R4 backend 179 PASS and R5 18 fully passing earlier frontend tests; rerun only corrected four-test column group plus three previously unexecuted groups, with exact original remaining definitions. Distinguish any repeated admission/typecheck from fresh functional counts, do not double count prior three column successes. No WSL/backend rerun, install/download except reviewed sync, native/browser/model/CI, real data, promotion, DAI-3 or official score change. Explicit fresh authority for changed QA evidence and replacement execution required. No additional owner diagnostic necessary to identify the source-test mismatch. R0 target.
