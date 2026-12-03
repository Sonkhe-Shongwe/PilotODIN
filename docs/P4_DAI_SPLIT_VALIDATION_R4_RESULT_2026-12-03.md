# DAI R4 | Backend PASS; frontend closure STOP

3 December 2026. Owner-returned terminal receipt at checkpoint ba818aafc48d67425d296d0eb36313bcd43348f8:

```text
OPERATION=P4-DAI-SPLIT-VALIDATION-R4-20261203
WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c
CANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5
CANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435
WINDOWS_NODE=v24.22.0 x64
R2_R3_TERMINAL_MARKERS=PRESERVED_VERIFIED_NO_TEST_ARTIFACTS
WINDOWS_ATTEMPT_RESERVED=YES
RAW_TRANSPORT=PASS blobs=2018 bytes=29210425
STAGE=WSL_BACKEND_RUNNING
R3_WSL_MARKER=PRESERVED_VERIFIED_EMPTY_PRETEST
WSL_ATTEMPT_RESERVED=YES
SOURCE_BLOBS=2018
WSL_METADATA_ADMISSION=PASS_50_PACKAGES
BACKEND_GROUP=test_p4_dai_expansion.py tests=19 passed=19 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_p4_autonomous_analysis.py tests=38 passed=38 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_p4_persistent_analysis.py tests=12 passed=12 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_p4_persistent_owned_http.py tests=6 passed=6 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_p4_r03_verified_answers.py tests=42 passed=42 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_c1_resource_admission.py tests=31 passed=31 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_c1_resource_autonomy.py tests=29 passed=29 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_dai_r1_owned_http_generated.py tests=2 passed=2 failed=0 errors=0 skipped=0
WSL_RETAINED_METADATA=UNCHANGED
R3_WSL_PRESERVATION=UNCHANGED
BACKEND_TOTAL_PASSED=179
WSL_STATUS=PASS
BACKEND_DISPOSITION=PASS
WINDOWS_SCOPED_NODE_METADATA=PASS installed=27 optional_absent=60 excluded=3 copied_files=4193 bytes=110129942
PLAYWRIGHT_QUALIFICATION=NOT_RUN_EXCLUDED
STAGE=WINDOWS_FRONTEND_RUNNING
FRONTEND_GROUP=immutable_lock_structure exit=0
FRONTEND_GROUP=scoped_compilation_closure exit=1
BACKEND_DISPOSITION=PASS
FRONTEND_DISPOSITION=NOT_PASSED
WINDOWS_RETAINED_METADATA=UNCHANGED
R2_R3_PRESERVATION=UNCHANGED
STOP_STAGE=frontend
STOP_REASON=FRONTEND_TYPECHECK_OR_ADMISSION_FAILURE
STATUS=STOP_NO_REPLAY
```

Exact candidate 5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5, tree 612c58301e77cfc792a39e08a27946867a473435; R4 runner 50147bb372f93a873594bf63737846fef27e9d03, worker 4bbd3846d0ae3515f61ee26df2803fdaf3ba708a. Sum of eight reported backend group counts independently recomputed: 179 passed, zero failures, errors or skips. Owner-reported evidence, not independent observation of the machine or inspection of raw JUnit logs. Raw transport and WSL source verification both report 2018 blobs, 29,210,425 bytes transported, 50-package metadata admission, retained metadata unchanged. Retain this scoped backend PASS as evidence for this exact candidate; no routine repetition of backend checks to resolve a frontend-only guard failure. No aggregation with prior 102-check batch or official acceptance credit. Windows scoped dependency metadata and immutable lock structural guard passed, 27 included packages, 60 absent, three explicitly excluded, 4193 files/110129942 bytes copied. Playwright not run. Actual typecheck and frontend functional tests not reached. R4 terminal STOP at custom closure probe exit 1; exact exception unknown. R4 catch path reports Windows retained metadata and R2/R3 preservation unchanged; final checkout settlement was not reached, so no complete local work preservation claim. No promotion, DAI-3, browser/native/production qualification or score change. Preserve all R2/R3/R4 scratch and logs, no replay.

Next authorised evidence action: read only the bounded retained R4 scoped_compilation_closure.err log, optionally its matching .out, report a sanitized exception label and relevant stack frame without exposing unrelated paths or data. Do not invoke the probe again, change package versions, remove scratch or run tests. Review exact cause and propose fresh explicit approval for a frontend-only continuation on the same candidate, preserving independently earned backend result and requiring fresh scoped frontend source/metadata admission and prior marker/receipt reconciliation. If candidate or relevant backend inputs change, review evidence applicability rather than assume reuse. R0 target unchanged.
