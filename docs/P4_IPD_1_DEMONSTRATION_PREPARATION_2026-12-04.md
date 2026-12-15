# P4 | IPD-1 integrated retail demonstration preparation

4 December 2026. Operation P4-IPD-1-PREPARATION-20261204; reviewed live HEAD 739dde524792e08b1cc38d4b6b837df3cf795c67, product 2ffb55d74973ba49357744a3fab4c84053622deb, product tree f1c55d2b0213e0cf3811d3ff6a2f247748c112b1. [Authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#4-december-2026--owner-authorises-bounded-ipd-1-preparation-and-readiness-review) blob 6e34c7ccf85ba5413363428289339e3b78370674. Prior DAI scoped development closure retained. **PREPARED AND DISARMED. NO PRODUCT EXECUTION.**

## User outcome and independent expectations

One generated retail project, one coherent guarded application-API session, five deterministic investigations, 14 completed steps (3+3+4+2+2), six selected evidence exhibits, one saved report with two immutable revisions. Inspect quality without applying changes, select verified results, export both revisions through the actual report API, reopen saved investigation and report records, preserve original bytes and version 0. No separate regression replay. Synthetic fixture, authored here:

```csv
Region,Sales,Cost,Outcome
Gauteng,100,10,Yes
Gauteng,200,20,No
Mpumalanga,300,30,Yes
Mpumalanga,400,40,Yes
Limpopo,10000,1000,
Limpopo,,60,No
```

Independent expected results: 6 rows, 4 columns, 2 missing cells, 0 exact duplicates; Sales and Outcome one missing each. Sales medians Gauteng 150, Mpumalanga 350, Limpopo 10000 (one usable and one excluded), overall 300. Missing Sales among No 1/2=50%, Yes 0/3=0%, blank Outcome 0/1=0%. Three Yes, all denominator 6=50%, labelled denominator 5=60%. Sales finite five observations, sum 11000, mean 2200, min 100, Q1 200, median 300, Q3 400, max 10000, IQR 200, fences -100 and 700, one outlier and one missing exclusion. Sales/Cost Pearson +1.0 across five pairs (Cost=Sales/10 on usable pairs), one excluded. These are fixture expectations, not observed PilotODIN outputs. No imputation, outlier removal, causal or predictive claims. Verify each raw step and selected projection independently; verify actual saved report IDs, receipt hashes, expected numeric/table text and limits in HTML/PDF, second digest distinct and original revision unchanged.

## Prepared exact route

- `tools/ipd1_demonstration.cjs` 1a92485a4a8d712277c4d5da6c9050edd636241f
- `tools/ipd1_worker.py` 85e32ac4026a93b5bef54527a6d6d2e211a61027
- `tools/ipd1_retail_journey.py` 720d2f3ebc96cef43a333155f4d43a6be90bd8ab

Coordinator and worker both have explicit false execution gates; no activation marker, workflow, automatic run or product change. Separate owner decision must bind their exact armed blobs and execution checkpoint; no current runnable command. V8 syntax parse of coordinator succeeded; Python witness/worker reviewed against live functions and known prior successful helpers, not compiled or run. This is static readiness, not a runtime pass.

Reuse: guarded in-process FastAPI HTTP fixture `tests/fixture_http.py` 8a52621f8b3fb3daa1e1ee4576769a43171dd197 (no sockets), owned composition `tests/test_c1_product_integration.py` f17d4ee7de6976d559518a23ae93736f8f159e15, existing report-ready and forbid-inference fixtures, PDF inspector `tools/pdf_test_inspection.py` d8a516c40ae2bb2c2b624d5b2881dfc6e58aefc3. Reuse DAI-3 successful raw transport and exact 50-package metadata admission, nonroot retained CPython 3.11.18, stage lock, separate group-private home/store/temp/config/cache, no installs. Product source is already reachable in branch history, no detached retrieval required: 2119 blobs, 30,264,190 bytes, 64 MiB bound, maximum blob under 2 MiB. Exact Node v24.22.0 x64 hash ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c. One group with 120-second worker deadline, 240-second WSL coordinator timeout; bounded 2 MiB log and artifact sizes. Prior DAI markers/receipts and WSL JUnit hashes compared before and after, retained package metadata and source blobs checked, no checkout changes. Fresh exclusive Windows and WSL markers, stop on failure or uncertain settlement, no replay. Product files unchanged.

Only on verified completion, copy generated CSV, HTML/PDF revisions 1 and 2, and hash/size manifest to new Windows TEMP `PilotODIN-IPD-1-20261204/deliverables` folder, six files total. No fixture DB, user records, logs, or credentials transferred; detailed private logs remain local. Report content IDs and digests plus file hashes; no publication of actual files to GitHub required. Reopen means reread persisted records via API, not process restart qualification. API route uses synthetic consent and memory callbacks; no actual graphical frontend, browser, Tauri, native desktop, physical device, model, hosted, network containment or production qualification. Prior Windows profile explicitly excluded Playwright; browser and executable identity not verified for this scope. Do not claim an interactive demonstration. If an actual graphical journey is chosen later, require distinct admitted browser path and approval, not silent fallback.

## Disposition

Readiness static only; actual retained local paths/metadata, source transport, new witness and output not independently observed or executed. No new paid resource requested; billing not inspected. P4 14/20, source 15/17, DAI integrated 3/3, C5 8/8 scoped, 87 detached references preserved. Original six acceptance gates, installer freeze, P5 hold and release uncertified unchanged. IPD-1 preparation complete, demonstration and verified deliverables pending (one proposed batch, not official acceptance). Next: separately approve one exact guarded API demonstration on the integrated product, with explicit understanding of GUI exclusion, or choose graphical route if actual UI is required.
