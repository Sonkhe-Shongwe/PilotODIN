# P4 | IPD-1 R2 terminal failure reconciliation

5 December 2026. Operation P4-IPD-1-DEMONSTRATION-R2-20261205; issued HEAD a5de922a9b675dff7332078fb674552a902f9ccb, state 14b91ad0db1f0865e7894012353b93c60c760556. [Binding](./P4_IPD_1_R2_DEMONSTRATION_BINDING_2026-12-05.md) blob ec01a2910905398ef50ba860cc45f17d7af1b64a; original failure and diagnosis remain at 236c38760f39aa05188ed49c98c2765625d4a5be. Product 2ffb55d74973ba49357744a3fab4c84053622deb, tree f1c55d2b0213e0cf3811d3ff6a2f247748c112b1. Exact R2 and original armed asset pins verified; no backend/frontend/tests/src-tauri/workflow divergence from integrated product. Issued SHA Actions runs observed: 0.

```text
OPERATION=P4-IPD-1-DEMONSTRATION-R2-20261205
WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c
PRODUCT=2ffb55d74973ba49357744a3fab4c84053622deb
PRODUCT_TREE=f1c55d2b0213e0cf3811d3ff6a2f247748c112b1
WINDOWS_ATTEMPT_RESERVED=YES
RAW_TRANSPORT=PASS blobs=2119 bytes=30264190
WSL_ATTEMPT_RESERVED=YES
SOURCE_BLOBS=2119
WSL_METADATA_ADMISSION=PASS_50_PACKAGES
BACKEND_GROUP=test_ipd1_retail_journey.py tests=1 passed=0 failed=1 errors=0 skipped=0
FIRST_FAILED_TEST=test_integrated_retail_journey
WSL_RETAINED_METADATA=UNCHANGED
PRIOR_WSL_PRESERVATION=UNCHANGED
WSL_STATUS=STOP
WSL_STOP=BACKEND_TEST_FAILURE
STOP_STAGE=wsl_journey
STOP_REASON=WSL_FAILED_OR_INCOMPLETE
STATUS=STOP_NO_REPLAY
```

Owner-reported actual execution 0/1, one failure, zero errors/skips; not an admission failure. Source transport and 50-package admission passed. Retained WSL metadata and prior WSL preservation reported unchanged (R2 guard includes original IPD failure JUnit and witness). Windows final settlement and deliverables not verified. No exact failing assertion or progression beyond earlier Quality failure established. Do not infer corrected assertion passed or attribute failure to product/witness before reading R2 record. R2 consumed, no replay or R3 authority. Keep both original and R2 local markers, logs, receipts, source, and previous DAI evidence. No new execution or product changes.

Next action: read existing bounded R2 JUnit failure only, at `$HOME/PilotODIN-DevBridge-v2/ipd-1-demonstration-r2-20261205/group-1/junit.xml`, with direct WSL printenv/stat/cat utilities (avoid earlier nested shell quoting error), extract named failure message and traceback, redact private paths/secrets. No test rerun. Assess exact failing assertion and review remaining witness contracts before any proposed corrective batch; no speculative retries. IPD 1/3, official P4 14/20, source 15/17, DAI 3/3; six official gates open, installer/P5/release holds unchanged, 87 detached refs retained. No new paid resources requested; billing not audited.
