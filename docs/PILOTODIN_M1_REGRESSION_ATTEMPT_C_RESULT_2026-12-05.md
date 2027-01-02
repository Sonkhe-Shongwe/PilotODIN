# M1 | Attempt C source admission passed; focused application regression failed

5 December 2026. Owner returned the following receipt, matching the issued binding at `86078000e4b40493e8d8823ceb2917b38cdfc014`:

```json
{
  "operation": "M1-SOURCE-REGRESSION-20261205-C",
  "head": "86078000e4b40493e8d8823ceb2917b38cdfc014",
  "candidate": "53fce655f5f9e6226c2702b90ec8016e6206b86c",
  "status": "STOP",
  "stage": "FOCUSED_PYTEST",
  "acceptance_credit": 0,
  "source_expected_bytes": 3746722,
  "source_files_verified": 288,
  "lock_entries": 49,
  "lock_matches": 49,
  "mismatch_names": [],
  "extra_names": [],
  "pip_check_exit": 0,
  "compiled": 277,
  "test_exit": 1,
  "test_summary": [
    "1 failed in 17.42s"
  ],
  "failed_test": [
    "FAILED tests/test_owned_server.py::M1OrdinaryLiveDevTests::test_real_dev_factory_deterministic_journey_and_reopen"
  ],
  "reason": "FOCUSED_TESTS_FAILED"
}
```

Owner-reported execution evidence: source verification reached 288/288 exact candidate blobs, aggregate expected bytes 3,746,722; retained environment 49/49 locked versions, no unexpected distributions, pip check exit 0; 277 Python files compiled; first targeted ordinary Live Dev integration test failed, pytest exit 1 after 17.42 seconds. This validates the corrected raw-object transport on the reported Windows execution and scoped installed metadata consistency, not installed-byte provenance or formal acceptance. Pytest was configured fail-fast; no pass is claimed for subsequent tests. Neither the outer native shell exit nor the traceback was supplied. No independent local filesystem or process settlement observation; preserve receipt, logs, and all local work. C execution allowance consumed and disarmed; no replay.

Candidate unchanged: `53fce655f5f9e6226c2702b90ec8016e6206b86c`, tree `174cf6399ecfa133a992713f820ed4d08548273b`, script blob `8e943dfb62011992c956a6cfe4e42906391fe82c`, lock `92303177614bf0fa659c51814298e293c4a9edf9`. Candidate test file `tests/test_owned_server.py` blob 503e54bba336662c6405903e189a20f4ed8746d2 inspected at exact candidate: method launches isolated connected and reopen Python children in order, then asserts child return code with stage and final 6,000 stderr characters. The supplied summary identifies the test but not which child stage, assertion, traceback or error caused failure. Product defect, test fixture error and contract mismatch remain distinct possibilities; no corrective hypothesis selected or new candidate prepared on this evidence alone.

Next: read existing `%TEMP%/PilotODIN-M1-SOURCE-REGRESSION-20261205-C/pytest.log` only; return bounded failure tail including final traceback, stage and assertion, redacting owner path/credentials if any. No new test, application launch, acquisition, dependency repair or CI; no need for fresh execution approval merely to return existing log. Review exact candidate code against actual failure before deciding correction scope and any new one-use binding. Preserve A/B/C markers and artifacts. No automatic retry.

P4 source 15/17, official 14/20, integrated product remains unchanged, installer frozen, R0 additional expenditure; no promotion, native/physical/production or release credit. All unrelated holds retained.
