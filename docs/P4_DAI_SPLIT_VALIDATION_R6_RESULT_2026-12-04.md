# DAI R6 | Corrected column and quality groups PASS; legacy report assertion STOP

4 December 2026. Owner-returned terminal receipt at issued checkpoint 2a3d9323318f6a8d873d647ebe9f4adb374d9f41:

```text
OPERATION=P4-DAI-SPLIT-VALIDATION-R6-20261204
WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c
CANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5
CANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435
WINDOWS_NODE=v24.22.0 x64
R2_R3_R4_R5_TERMINAL_MARKERS=VERIFIED_PRESERVED
FRONTEND_PRIOR_EVIDENCE=R5_18_FULL_GROUP_PASS_NOT_RERUN
BACKEND_PRIOR_EVIDENCE=R4_179_PASS_NOT_RERUN
WINDOWS_ATTEMPT_RESERVED=YES
FRONTEND_SOURCE_BLOBS=306
RAW_TRANSPORT=PASS bytes=2511957
WINDOWS_SCOPED_NODE_METADATA=PASS installed=27 optional_absent=60 excluded=3 copied_files=4193 bytes=110129942
PLAYWRIGHT_QUALIFICATION=NOT_RUN_EXCLUDED
COLUMN_QA_BLOB=8d6810f2762584d6d5b0f696e29fcea87501889d
STAGE=WINDOWS_FRONTEND_RUNNING
FRONTEND_GROUP=immutable_lock_structure exit=0
FRONTEND_GROUP=scoped_compilation_closure exit=0
SCOPED_COMPILATION_FILES=147
FRONTEND_GROUP=typecheck exit=0
FRONTEND_GROUP=column_investigation_corrected tests=4 passed=4 failed=0 cancelled=0 skipped=0 todo=0
FRONTEND_GROUP=p1-quality-investigation-staleness tests=9 passed=9 failed=0 cancelled=0 skipped=0 todo=0
FRONTEND_GROUP=report-workflow-gates tests=2 passed=1 failed=1 cancelled=0 skipped=0 todo=0
FIRST_NODE_FAILURE=HTML fallback filename never falsely uses pdf extension
BACKEND_PRIOR_EVIDENCE=R4_179_PASS_NOT_RERUN
FRONTEND_DISPOSITION=NOT_PASSED
WINDOWS_RETAINED_METADATA=UNCHANGED
R2_R3_R4_R5_PRESERVATION=UNCHANGED
STOP_STAGE=frontend
STOP_REASON=FRONTEND_TEST_FAILURE
STATUS=STOP_NO_REPLAY
```

Exact candidate 5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5, tree 612c58301e77cfc792a39e08a27946867a473435, runner e109db3909749c1d7f257ef8e0a359c95953528e. Owner-reported evidence, not independent machine observation. R4 179/179 backend retained, R5 18 fully passing frontend retained. R6 admission, source 306 blobs, closure 147 files and typecheck PASS. R6 fresh 14/15 tests passed (4 corrected column, 9 quality, 1 report); 32/33 distinct scoped frontend tests executed passed counting retained 18 and R6 14, excluding earlier repeated column attempts. Four complete frontend groups total 31 passing tests; report 1/2 partial; DAI guided/structured 3-test witness not reached. Original R5 column failure retained with corrected witness PASS. R6 terminal STOP; no final checkout/source settlement, no browser qualification, no replay or promotion. Preserve all prior and current scratch.

## Report failure diagnosis

Exact candidate and integrated parent share api.ts blob f594a03df006d9d2aca4187e0a42f74af89680e2, ReportWorkspace.tsx blob c1df12c5c5eb09825d6a816b088df6d9f8da9253, report-workflow-gates.test.cjs blob 4b1b3e991c9acc9d7e14251a90037eb3466bd465. Old second test expects regex /pilotodin_report\.\$\{format\}/, independently evaluated false against exact api.ts. Existing downloadReportFile constructs pilotodin_report_<first12 report id>_rev<revision>.<format>, requires exact report/revision URL, exact response filename, format-specific MIME and content signature, returns expectedFilename, rejects mismatch rather than silently falling back. Existing report UI invokes explicit HTML/PDF endpoints. No DAI product change caused this mismatch. Static diagnosis and independent agent V8 exercise of extracted exact function body (removed only TS export/type signature, mock fetchLocal/authHeaders/check and response headers/blob slice/text; no network, product runtime or native/browser execution) produced eight expected outcomes: valid HTML and PDF accepted; HTML named PDF, PDF returning HTML, absent filename, wrong revision, invalid HTML signature, invalid PDF signature rejected. This demonstrates the legacy assertion is outdated for the scoped contract, not exhaustive report validation. Original raw TAP failure retained on owner machine; no general native/browser qualification or official credit.

## Proposed next decision

One fresh expressly approved R7 frontend-only QA continuation on same candidate/tree. Preserve 179 backend and 31 fully passing frontend tests (18 R5, 13 R6); report 1/2 historical partial, do not double count. Replace only the stale report regex in separate scratch QA witness, preserve original first report test and original test/source bytes and failure history. Use exact extracted downloadReportFile with TypeScript transpilation and controlled synthetic responses to exercise actual filename/MIME/signature checks, including eight observed cases and malformed URL/HTTP failure as appropriate. Independently test revised witness and negative controls before issuance; count the replacement as one logical test with subcases separately, not extra official acceptance. Execute corrected two-test report group and unchanged three-test DAI guided/structured witness only. Fresh admission and final settlement; reconcile exact R2-R6 terminal receipts and prior log counts, preserve previous Windows scratch, fresh exclusive marker, no backend/Wsl or complete passing group reruns. Consider any source changes as new candidate requiring evidence review; no production code edits proposed. No installation/download beyond approved sync, native/browser/model/CI, real data, promotion, DAI-3 or official score change. Explicit fresh approval for changed QA evidence and one replacement invocation required. R0 additional expenditure target.
