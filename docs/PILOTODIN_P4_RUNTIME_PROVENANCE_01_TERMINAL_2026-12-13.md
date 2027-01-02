# P4 | Runtime provenance 01 terminal failure

13 December 2026. Actual [run 49129634227](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/49129634227), job 151129449112, push attempt1, source 071935804ecfd83cca372b419b7a00d4745d72de, activation 40d9dea619335fa4637d7bc4a07ac966c3f87c59, write-ahead 8c7661225151de61677d3d9036c782e02e56b4ec. Provider completed/failure, one job, zero artifacts. Exact 11 pins passed and JS syntax step preceded Python. Ten tests all failed in fixture setUp at first component stamp: Python 3.11 Windows path lstat versus open descriptor fstat tuple equality (COMPONENT_OPEN_DRIFT). No provenance assertions executed, five downstream journal cases not started. Actual first failure in existing stamp, not evidence of changed runtime or product. Exact mismatch fields not yet measured. No native session, product build/launch, model, runtime acquisition, cache, transfer or formal credit. No replay. Existing historical native UNKNOWN settlement preserved. Correct Windows-specific path/handle identity using independent Win32 file IDs and stable same-view metadata checks without removing link/alias/byte checks; verify adverse cases and actual Windows regression on fresh activation. Existing native candidate/common input evidence preserved. Tracker6/10 (60%), gate0/5, official14/20, source15/17,06 3/4,07 1/5,D0/2,packages2/12 zero exceptions. No earned/reopened IDs, maximum immediate credit0, NEXT unknown.

```text
2026-12-13T15:45:12.0582772Z RAPID_RUNTIME_PROVENANCE_SOURCE_PINS_PASS count=11
2026-12-13T15:45:15.2032271Z test_asset_drift (__main__.RuntimeProvenanceTests.test_asset_drift) ... ERROR
2026-12-13T15:45:15.2062540Z test_capture_and_reobserve (__main__.RuntimeProvenanceTests.test_capture_and_reobserve) ... ERROR
2026-12-13T15:45:15.2087778Z test_duplicate_source (__main__.RuntimeProvenanceTests.test_duplicate_source) ... ERROR
2026-12-13T15:45:15.2113153Z test_log_drift (__main__.RuntimeProvenanceTests.test_log_drift) ... ERROR
2026-12-13T15:45:15.2138755Z test_missing_handoff (__main__.RuntimeProvenanceTests.test_missing_handoff) ... ERROR
2026-12-13T15:45:15.2163686Z test_output_drift (__main__.RuntimeProvenanceTests.test_output_drift) ... ERROR
2026-12-13T15:45:15.2188822Z test_qualification_missing (__main__.RuntimeProvenanceTests.test_qualification_missing) ... ERROR
2026-12-13T15:45:15.2215668Z test_receipt_drift (__main__.RuntimeProvenanceTests.test_receipt_drift) ... ERROR
2026-12-13T15:45:15.2240708Z test_tool_drift (__main__.RuntimeProvenanceTests.test_tool_drift) ... ERROR
2026-12-13T15:45:15.2265821Z test_unsettled_refused (__main__.RuntimeProvenanceTests.test_unsettled_refused) ... ERROR
2026-12-13T15:45:15.2278147Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2283180Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2287904Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2292477Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2297201Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2301803Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2306435Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2311043Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2315496Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2320460Z RuntimeError: COMPONENT_OPEN_DRIFT
2026-12-13T15:45:15.2321003Z Ran 10 tests in 0.045s
2026-12-13T15:45:15.2321204Z FAILED (errors=10)
```
