# P4 | DAI-3 terminal validation PASS and integration review

4 December 2026. Owner-returned terminal receipt for issued checkpoint 761067900eca89ba8e0d0b0d8b0579f2b9fe9af1, state blob 0852ae5e16d4cf4c36cf0ca50ce78bb603fc4c57. [Exact binding](./P4_DAI_3_VALIDATION_BINDING_2026-12-04.md) blob 7556b323ef40c9fcc94598d5eb1236292a637d40. [Authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#4-december-2026--owner-approves-one-bounded-dai-3-validation-batch) blob 8ccd469071f8036f624ee79167acc7509b068e25. Candidate 1cef8baabf84e91667ea4ce0a5f67363ce58a809, tree d47fea1d5eaef63cdd074c5db2517624eb4c2752, sole parent 74513047b6b3c7457218ab3f834ed3c19e18cda9. Runner d38740b447b80a0e3d951feacdcd73e1fcb94856, worker 0d940af7ceb19c140a5be5a0f61e1f2b625a40d2, generated witness 91eeed76b01c0575350327659bd428308f8d609c.

```text
OPERATION=P4-DAI-3-VALIDATION-20261204
WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c
CANDIDATE=1cef8baabf84e91667ea4ce0a5f67363ce58a809
CANDIDATE_TREE=d47fea1d5eaef63cdd074c5db2517624eb4c2752
WINDOWS_ATTEMPT_RESERVED=YES
CANDIDATE_RETRIEVAL=ONE_EXACT_GIT_FETCH
RAW_TRANSPORT=PASS blobs=2112 bytes=30185600
STAGE=WSL_BACKEND_RUNNING
WSL_ATTEMPT_RESERVED=YES
SOURCE_BLOBS=2112
WSL_METADATA_ADMISSION=PASS_50_PACKAGES
BACKEND_GROUP=test_p4_dai_report_evidence.py tests=13 passed=13 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_p4_persistent_owned_http.py::test_owned_http_completion_and_verified_report_admission tests=1 passed=1 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_build_e_persistent_reports.py tests=9 passed=9 failed=0 errors=0 skipped=0
BACKEND_GROUP=test_dai3_generated_report.py tests=6 passed=6 failed=0 errors=0 skipped=0
WSL_RETAINED_METADATA=UNCHANGED
PRIOR_WSL_PRESERVATION=UNCHANGED
BACKEND_TOTAL_PASSED=29
WSL_STATUS=PASS
BACKEND_DISPOSITION=PASS
WINDOWS_SCOPED_NODE_METADATA=PASS installed=27 optional_absent=60 excluded=3 copied_files=4193 bytes=110129942
STAGE=WINDOWS_FRONTEND_RUNNING
FRONTEND_GROUP=immutable_lock_structure exit=0
FRONTEND_GROUP=scoped_compilation_closure exit=0
SCOPED_COMPILATION_FILES=147
FRONTEND_GROUP=typecheck exit=0
FRONTEND_GROUP=report_workflow tests=2 passed=2 failed=0 cancelled=0 skipped=0 todo=0
FRONTEND_GROUP=dai_guided_structured tests=4 passed=4 failed=0 cancelled=0 skipped=0 todo=0
FRONTEND_NEW_BATCH_PASSED=6
PRIOR_WINDOWS_PRESERVATION=UNCHANGED
WINDOWS_RETAINED_METADATA=UNCHANGED
LOCAL_WORK_PRESERVED=PASS
STATUS=PASS
```

## Disposition

Owner-reported terminal scoped synthetic PASS: 29/29 WSL backend (13+1+9+6) and 6/6 Windows frontend (2+4), 35/35 fresh reported test cases across six groups. No reported failures, errors, skips, cancellations or todo. Lock structure, scoped compilation closure (147 files) and typecheck passed, not extra functional credit. Exact source retrieval once, raw transport 2112 blobs/30,185,600 bytes, retained metadata admission, prior receipt preservation and local checkout settlement reported PASS. One-use operation consumed and disarmed, no replay. These are owner-returned results, not direct observation of the owner machine. No private detailed logs inspected. New evidence remains separate from the previous 215 distinct DAI-1/2 composite checks; overlap not counted as cumulative unique tests.

Under the bound witnesses, the receipt supports report inclusion of verified v1/v2 evidence, rejection of tampered/foreign/unverified receipts, legacy report regression, independent missingness/group median/denominator/distribution/Pearson facts, generated HTML and PDF text/value parity, partial and historical multi-version provenance, frozen revision stability, frontend eligibility and download contract. No full browser, native desktop, physical device acceptance, Unicode, comprehensive pagination, model, hosted, or release qualification. No additional paid resource requested; billing not audited.

## Read-only exact integration review

Independently verified live HEAD, all four active read refs, runner/worker/witness and official scorecard pins, complete recursive candidate/parent/live trees, exact sole parent, 2112 candidate regular blobs and byte total, 146 unchanged workflow blobs, and zero product-path divergence (backend/frontend/tests/src-tauri) between integrated baseline and live HEAD. No GitHub Actions run at issued checkpoint. Exact seven-path candidate delta (all mode 100644; five modified, two added, zero deleted):

| Path | Before | After |
| --- | --- | --- |
| backend/autonomous_analysis.py | 9a70e7306602de3ad120e6ba138ffa2b1c9f19ab | fc57b2c342755143e97a2b3406cd0279f7c77186 |
| backend/dai_report_evidence.py | absent | 0d0076e77c0df21955610bda10d7893558c54255 |
| backend/reports.py | 2ac24b1291bc12496f04049f78d21979c0f5cc2e | 54395f3bc9beb240551bb5c7c68678affaa8a64d |
| frontend/src/InvestigationCanvas.tsx | 576bc436c3ba735dba7ba384f62df79981e3499a | a574f244168e092a04401093246a1510b93884a3 |
| frontend/src/ReportWorkspace.tsx | c1df12c5c5eb09825d6a816b088df6d9f8da9253 | 543971e0e64ba884bbdb4ce08d0999fe54cc415b |
| tests/test_p4_dai_report_evidence.py | absent | 16943b6a9a27fbfcd90b2a83795afcc614d50b97 |
| tests/test_p4_persistent_owned_http.py | f6a9bc271abd015ded2266a68fe5d15eed6d04ac | 7b761b131af0eaf6eb37d73391b90a75849197e3 |

All live before-blobs match. Recommend one explicit decision accepting the 35 scoped results and authorising exact seven-path development projection onto reviewed live HEAD, preserving docs, existing validation tooling and all workflows. No new product run, no rerun or canonical QA change beyond exact candidate paths; scratch generated witnesses stay in their already published validation tooling. No fresh promoted-SHA test claim. Promotion held; no source or official credit from this receipt. Official P4 14/20, source 15/17, DAI integrated 2/3, C5 8/8 scoped, 87 detached references retained, six original gates open, installer frozen, P5 held and release uncertified. R0 target.
