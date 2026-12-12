# M1 | Attempt D partial regression pass and owned fixture correction

5 December 2026. Owner returned native EXIT_CODE=1, exact receipt and failure log:

```json
{
  "operation": "M1-SOURCE-REGRESSION-20261205-D",
  "head": "b8ead76246e0b1ee704dc66d0715fafb84302f55",
  "candidate": "31017df80872afebf277451bd3409638f51f291e",
  "status": "STOP",
  "stage": "FOCUSED_PYTEST",
  "acceptance_credit": 0,
  "source_expected_bytes": 3747480,
  "source_files_verified": 288,
  "lock_entries": 49,
  "lock_matches": 49,
  "mismatch_names": [],
  "extra_names": [],
  "pip_check_exit": 0,
  "compiled": 277,
  "test_exit": 1,
  "test_summary": [
    "1 failed, 7 passed in 18.82s"
  ],
  "failed_test": [
    "FAILED tests/test_p4_persistent_owned_http.py::test_explicit_deterministic_only_owner_does_not_require_model"
  ],
  "reason": "FOCUSED_TESTS_FAILED"
}
```

Failure tail: `tests/test_p4_persistent_owned_http.py:285` first=artifacts(client,inv); helper line 64 expected 200 but actual 503, {"detail":{"code":"resource_busy","operation":"data","message":"Local resources unavailable. Review status before retrying.","available_gib":null,"required_free_gib":0.75,"retryable":true}}. Seven preceding tests passed, including the first ordinary Live Dev factory deterministic journey/reopen test, and six prior persistent owned tests, under the existing fail-fast ordered invocation. Owner-reported source/environment/compile checks passed again. Subsequent suites not reached, no full regression pass, no independent local filesystem observation. D consumed/disarmed, no replay.

Exact source review: candidate test blob a4a9af45fe3d9f36c345f1fb49c0b91491d705b9 lines 249-301 starts TRAINING lease after first committed advance, joins and checks interrupted status, then requests artifacts before finally releasing the training lease. resource_routes.py blob 5eef1533e57d848ec22c3fd7fdca35f1c4973919 lines 84/86 classify investigation detail as request/data and autonomy state as integrity_status/None. resource_session.py blob 5951b08cba9fe5bd21e02f966f49410c533d3376 routes request/data through OwnedHTTP; coordinator resource_admission.py blob 8b8ebf06e4e530bad18799124e1020281c37d3d1 denies any second lane acquisition while lease held. Same test file lines 137-174 releases training before evidence fetch; tests/test_c1_product_integration.py blob f17d4ee7de6976d559518a23ae93736f8f159e15 lines 107-121 explicitly require 503 for competing DATA. Actual 503 matches existing safety contract; test expectation was incorrect. No product defect or need for bypass established. No separate executable reproduction run claimed.

Detached test-only correction 60595a6deb83e996e71c661febff526ab6c0be36, tree 4db2a1448031b7f4a1c496e461cb4c46153b23b2, parent 31017df80872afebf277451bd3409638f51f291e; only tests/test_p4_persistent_owned_http.py changed (blob 6f7df8d3e9722c184be1a36c0fb26fe8bac4c1d5). Strengthens checks: interrupted status and same identity while TRAINING held, first completed step and proposed successor, evidence ID, explicit 503 resource_busy/data with training still active; release lease in finally, assert idle, retrieve exact single committed artifact, then existing resume/identity/no-model/original-data checks. Existing ordinary Live Dev fixture correction and four product source pins unchanged. 288 files, aggregate 3,748,248 bytes. Corrected full regression unexecuted. D pass evidence scoped to exact D tree, unchanged product pins and ordinary fixture preserved; no official acceptance credit.

Distinct E prepared, not issued. Script blob b8b1ec68fadfb6ccfd1389e8871946c3b4689927; same retained lock 92303177614bf0fa659c51814298e293c4a9edf9, raw Git object extraction and focused test list. Require A absent, B recorded fields match, C and D exact full receipts, E marker absent; preserve predecessor directories. No replay A/B/C/D. Fresh explicit owner approval and expected-HEAD binding required before E. R0 target, no install, CI, model, ordinary product launch, promotion, phase or release. P4 source 15/17, official 14/20, installer frozen. All other holds preserved.
