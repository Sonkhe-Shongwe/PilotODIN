# P4 | IPD-1 terminal failure reconciliation

5 December 2026 (owner receipt after local midnight). Operation P4-IPD-1-DEMONSTRATION-20261204, issued checkpoint 85f5468cdcfb23570b001ed7c179de3dbd13c55a, state blob 78f66f144ff68eaa032d4f894da8536fefeaf4c0; [execution binding](./P4_IPD_1_DEMONSTRATION_BINDING_2026-12-04.md) blob ba741923d3eff49327aa8b00fd0f38d31d72b06a. Product 2ffb55d74973ba49357744a3fab4c84053622deb, tree f1c55d2b0213e0cf3811d3ff6a2f247748c112b1. Exact original armed assets: tools/ipd1_demonstration.cjs 6a36ca4fc071749814a06d1a2c40d3ffd13f0a6d; tools/ipd1_worker.py 9db15856d22f492f159b360e88c1700ffd792a14; tools/ipd1_retail_journey.py 720d2f3ebc96cef43a333155f4d43a6be90bd8ab.

```text
OPERATION=P4-IPD-1-DEMONSTRATION-20261204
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

## Disposition

Actual owner-reported test execution, 0/1 passed, 1 failed, no errors or skips. Not zero-job admission failure. Source transport (2119 blobs/30,264,190 bytes) and retained 50-package admission passed; WSL metadata and prior WSL marker/JUnit preservation reported unchanged. Exact product/asset pins and recursive product and workflow identities independently checked against GitHub. Windows prior-receipt/final checkout settlement and output hash verification did not reach their final PASS markers; therefore those are unverified for this attempt, not assumed drift or preservation. No generated deliverables credited. First assertion, actual/expected difference and cause not included in receipt. Do not attribute to product versus witness until evidence. Prior DAI scoped evidence and integration remain intact, not replayed or rescored. No additional CI dispatched or observed at issue checkpoint. One-use authority consumed, no retry, no correction or execution authorised. Original armed blobs retained for provenance, local exclusive markers must remain; do not execute the old command.

## Minimal next action

Read only the existing failure record at WSL `$HOME/PilotODIN-DevBridge-v2/ipd-1-demonstration-20261204/group-1/junit.xml` (2 MiB cap) and extract the single named test failure message and bounded traceback. No rerun, new test, installation, data mutation or private log publication; redact local identifiers and secrets before sharing. Review exact failed assertion against the pinned witness/product and propose only the evidenced correction, separately authorised if needed. If evidence absent, hold; no speculative retry. Preserve all historical evidence and 87 detached references. IPD milestones remain 1/3, official P4 14/20 and source 15/17; six original gates remain open, P5 held, installer frozen, release uncertified. R0 additional paid resources requested; billing not audited.
