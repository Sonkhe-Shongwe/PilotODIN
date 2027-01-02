# M2-G | Actual graphical trusted data lifecycle PASS

8 December 2026 reconciliation, actual execution 7 December 2026 UTC. Development 0dbd1e3b59cb99d085e74cd89626e374df449148 / 80ef383a6808bbff872f7f59ed389bfe7448446a, state 0d4f27b1afc5f307bc1215f6ea99a5817d80cf26. Exact [owner binding](./PILOTODIN_M2_G_BINDING_2026-12-07.md) 8f712583fd908e4d8821b13a5923449a5d8d8494; activation 81f0d088907add022a5b618031a477b72677b541 / 97bc06f5b07be2b461dbc95d836e7344bff3af98; [run 47918898159](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/47918898159), sole job 146976214426, terminal provider SUCCESS, all three steps success. Product 649ae4bc2fe0c8dd121b73ea6639cd4b3c5f08d9 / 67d78883f8dcf7261ab0af6e09b3a2599edcb57e and QA f2f20f892f01968640253b455266a9d8470104dd / 07bc6df9ca045b9a9ed1d0668efca3337c80b08b. Five task pins matched. No new activation or source change.

## Actual terminal records

Exact source and generated preflight passed. Source 2350 blobs / 32470088 bytes; 80 runtime archive entries, 77 transfers / 126400985 bytes; same-job reviewed Pillow wheel 9939733 bytes SHA256 bf9b8776bcdd8d284a0ab0db2fa4d1dbf5d8412c8c67535ff3bcc27c71582745; 10 builder transfers / 22356638 bytes, 2 git fetches. Browser embedded credits digest 859e6c3a537a2139c2df44245e5ce0c71258aca6003cba357dd61b778a2fe72f. Fresh exact stack and browser admission PASS. Six ordered issuance markers, twelve ordered success records, no stop marker. Actual records:
```text
2026-12-07T21:17:42.8616056Z M2G BROWSER_READY sandbox_requested=true version=158.0.8127.88
2026-12-07T21:17:42.8617049Z M2G_DIAG ISSUED_IMPORT
2026-12-07T21:17:42.8617706Z M2G IMPORT rows=36
2026-12-07T21:17:42.8618292Z M2G_DIAG QUALITY_OPEN
2026-12-07T21:17:42.8618909Z M2G INITIAL version=0 rows=36
2026-12-07T21:17:42.8619751Z M2G_DIAG MISSING_FINDING
2026-12-07T21:17:42.8620438Z M2G_DIAG MEDIAN_PREVIEW
2026-12-07T21:17:42.8620982Z M2G_DIAG ISSUED_MEDIAN
2026-12-07T21:17:42.8621703Z M2G MEDIAN_PREVIEW row=36 median=180 changed_cells=1 version=0
2026-12-07T21:17:42.8622558Z M2G_DIAG CANCEL_MEDIAN
2026-12-07T21:17:42.8623187Z M2G DECLINE version=0 missing_retained=true commit_count=0
2026-12-07T21:17:42.8624288Z M2G_DIAG TRIM_PREVIEW
2026-12-07T21:17:42.8624806Z M2G_DIAG ISSUED_TRIM
2026-12-07T21:17:42.8625263Z M2G TRIM_PREVIEW changed_cells=3 version=0
2026-12-07T21:17:42.8625771Z M2G_DIAG COMMIT_TRIM
2026-12-07T21:17:42.8626138Z M2G_DIAG ISSUED_COMMIT_TRIM
2026-12-07T21:17:42.8626987Z M2G APPROVE version=1 changed_cells=3 missing_retained=true
2026-12-07T21:17:42.8627621Z M2G_DIAG RESTORE_PREVIEW
2026-12-07T21:17:42.8628156Z M2G_DIAG ISSUED_RESTORE
2026-12-07T21:17:42.8628716Z M2G RESTORE_PREVIEW changed_cells=3 version=1
2026-12-07T21:17:42.8629232Z M2G_DIAG COMMIT_RESTORE
2026-12-07T21:17:42.8629636Z M2G_DIAG ISSUED_COMMIT_RESTORE
2026-12-07T21:17:42.8630279Z M2G RESTORE version=2 original_values_restored=true history_retained=true
2026-12-07T21:17:42.8631031Z M2G BROWSER_SETTLED direct_exit=0 group_gone=true
2026-12-07T21:17:42.8632260Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":188,"direct_exit":0,"group_gone":true,"kind":"vite","label":"m2g-vite","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T21:17:42.8634067Z M3 SHUTDOWN {"capture_error":false,"captured_bytes":349,"direct_exit":0,"group_gone":true,"kind":"backend","label":"m2g-backend","overflow":false,"reader_alive":false,"status":"PASS"}
2026-12-07T21:17:42.8635450Z M2G CUSTODY originals=1 versions=3 actions=1 consumed=2 unconsumed=1 fits=0
2026-12-07T21:17:42.8636182Z M2G COMPLETE fit_count=0 acceptance_credit=0
2026-12-07T21:17:44.6264407Z M2G_COMPLETE OWNED_SCRATCH_REMOVED
2026-12-07T21:17:44.6396602Z M2G_ACTIVATION_COMPLETE
```

Exact retained main-project synthetic CSV 36 rows / 4 columns, original fixture SHA256 5fbfbefcd178f56f91c0a8a6f5022385e08bcdd23a329863ed71d3c0e6c492ee, checked by pinned runtime. UI showed proposed median 180 for row 36 missing Revenue; Cancel retained missing value and v0, no median commit. Exact whitespace proposal rows 19–21, three cells changed at v1; approved restore created v2 with original values and retained v1 history. Witness independently compared all 36 original/working rows before/after each stage, and independent final HTTP read plus read-only maintenance SQLite inspection established one exact original, one committed import, three versions, one trim action, three receipts (two consumed, median unconsumed), zero experiments/model publications, integrity and unchanged DB bytes. Browser and both services direct exit 0, group absent, capture settled, no remaining listener; owned scratch removed. No artifacts retained, so raw DB and UI bodies not available for separate reinspection. Verification is based on actual logs of pinned witness and provider status, not a separate Windows/native witness. No LLM/fit authorised or issued. No paid resources requested; billing not inspected.

**Scope:** M2 graphical 1/1, prior M2 connected HTTP 7/7 remains. Cancel is not an explicit recorded rejection decision; no original E09 closure. No concurrent race, physical/offline/native or full release qualification. M3 8/8 plus audit 2/2, source integration 1/1, graphical 1/1 preserved. P4 source 15/17, official 14/20, D 0/2, NI 66/100, NI-A 8/8, C5 8/8, all original gaps and Gate C/E2/P5+ held unchanged. All 129 detached refs and unknown owner-local work preserved. Consume/disarm exact one-use M2-G activation; no replay.

## Next product decision

A concrete remaining user-facing E09 gap is distinguished from the passing cancellation contract. Exact frontend/src/QualityWorkspace.tsx d471c83cd69a2106e5f7d22f05bd3ce828026fb1 lines 261–270, 369–377: missingness treatment offers Review and approve median fill; Reject is conditional on issue.proposal; numeric missingness has no direct proposal (backend/quality.py 9be6bd257d5fa66d2b02a4215d131211320b513b). Modal Cancel only dismisses a pending approval. Backend/main.py ffc9f5ed8b852952ecb8c1520c6a233fd7bdcdda lines 600–605 already supports version-bound rejection; prior M2 recorded rejection via actual HTTP. The original E09 requirement includes a recorded rejection, not just no mutation. Proposed finite next step E09-G: separately authorised, minimal user-facing explicit decline-and-record path for a reviewed median treatment, preserve ordinary Cancel as no decision, preserve version/bytes and existing stale/approval semantics, independently verify correct receipt and recorded decision, distinguish decision to decline from receipt revocation. No claim that existing backend records proposal-specific rejection; examine binding semantics before implementing and fail closed if not safely expressible. No general UX rewrite, repeated full M2 suite, fit, LLM, native, integration or phase advancement. This is a real product gap, not an additional formal P4 point. Distinct owner authorisation required; do not infer it from M2-G PASS or generic next.

Critical path remains the six formal P4 checks: [M0 decision](./PILOTODIN_M0_FEASIBILITY_DECISION_2026-12-05.md) db5d1cdd307679c60817c8fbc665ab3186672979, [P4 priority](./PILOTODIN_P4_FUNCTIONAL_PRIORITY_DECISION_2026-12-07.md) 1678469174f9c74f7039b391ffd2057c58aec0df; NI-B B1 actual admission blocked before mutation d3d763d5d6c9d1ea1dcb8e79a8087b290268f4ce, no material new qualifying route. No repetitive calibration or model hunt. Prioritise concrete qualifying prerequisite when established. No formal exception or change to offline 8 GB/R0 contract. Read-only selection only; no new source or execution.
