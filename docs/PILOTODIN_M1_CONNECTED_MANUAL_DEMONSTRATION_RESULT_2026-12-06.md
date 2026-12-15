# M1 | Connected owner-guided graphical witness result

6 December 2026. Source 67b1be95c0587851d4eceda8ee13146eac41eae0; issued restart HEAD 59d2b80b98df954b0788648e349ad883bef13b89; original successful startup and pause retained in [startup observation](./PILOTODIN_M1_CONNECTED_STARTUP_OBSERVATION_2026-12-06.md). [Conditional restart binding](./PILOTODIN_M1_CONNECTED_RESTART_BINDING_2026-12-06.md). No new source changes, replay, installer, model operation or CI dispatch in this reconciliation.

## Observed restart and shutdown

Owner's terminal screenshot transcribed (launcher exit 0, not a separately captured outer native exit):
```json
{
  "operation": "PILOTODIN-M1-MANUAL-CONNECTED-INTEGRATED-20261206",
  "head": "59d2b80b98df954b0788648e349ad883bef13b89",
  "product": "67b1be95c0587851d4eceda8ee13146eac41eae0",
  "restart_id": "b64e26738b214c1bbd83a129fc5f7a62-r1",
  "status": "STARTUP_READY_MANUAL_PENDING",
  "stage": "OWNER_GRAPHICAL_HANDOFF",
  "launch_attempted": true,
  "acceptance_credit": 0,
  "source_files_verified": 595,
  "dependencies": "PASS",
  "prior_session_preflight": "PORTS_FREE_AND_WRITER_LEASE_AVAILABLE",
  "available_memory_mib": 1472,
  "launcher_pid": 16412,
  "launcher_exit": 0
}
```
Launcher reports existing Python and frontend metadata ready, no setup, backend ready after 4 s, Vite ready after 0 s (sequential readiness observations, not a formal startup benchmark). 1472 MiB available before restart, not peak/runtime resource measurement. Prior session ports and writer lease preflight reported pass. Final owner screenshot after requested Ctrl+C shutdown shows Get-NetTCPConnection for ports 8000/5173 with -State Listen -ErrorAction SilentlyContinue returned no rows. Screenshot SHA-256 6bc13195fb0a148ff918be092f142f49e65e5b39a32165c8192f6e3f1cf5e52e. Owner-reported listener settlement only; suppressed errors, all-process exit, workspace lock release and final original dataset byte identity not independently verified. No further launch authorised. Any future launch must independently verify local ownership and ports; preserve existing workspace and all artifacts. Both original and restart allowances consumed/disarmed; no replay.

## Graphical and exported evidence

Owner screenshots of Investigate at loopback show Ready For Review, OBJECTIVE_COVERAGE_VERIFIED, three verified steps of maximum five, evidence saved, v0. The selected synthetic project is PilotODIN_M1_synthetic_retail. Report evidence confirms exact objective Deterministic: Investigate the median of "Sales" across "Region" groups, six rows, four fields, two missing cells, zero exact duplicate rows, 3/3 plan steps, ready_for_review. Overall Sales median 300, matching/usable/excluded 6/5/1. Gauteng 150 (2/2/0), Limpopo 10000 (2/1/1), Mpumalanga 350 (2/2/0); blank grouping unavailable (0/0/0). All match expected. UI shows three available v0 complete-plan artifacts, selected in step order; saved revision 1 and export actions. Uploaded actual HTML/PDF files retain same title Verified M1, report identity, revision, content hash, ordered evidence IDs, receipt hashes, investigation/run identity and narrative. Independent local analysis of uploaded exports used BeautifulSoup HTML evidence rows and pdftotext -layout PDF text, whitespace normalization and wrapped blank-group handling: 44/44 expected analytical rows matched; both exported content identifiers match. These are rendered-content parity checks, not independently recomputing internal canonical report hash. File bytes hashed in scratch container. Actual files remain owner/chat evidence; only metadata/observations recorded in repository (not the raw exports/screenshots).
```json
{
  "report_id": "8ee86d8e3ed94781bcdc22917bd338ac",
  "revision": 1,
  "content_sha256": "0ab166d3185b5ef1f3fefbaeb1fac2b0c0a9f0dbac20135a4c15e55ea6f60879",
  "investigation_id": "e0efc62d87d842e08d47926a6b44f56a",
  "run_id": "529db7fb735f43169b070519b94e4f06",
  "evidence_ids": [
    "c119df4ed0bb447aa329c83a002a9f2f",
    "2747aa98bfc94349af5770eb690eee9f",
    "fb55cac76c5741f3996d60591b227a1d"
  ],
  "receipt_sha256": [
    "a3e4d79a2a974ae4b84f08c298f55ab092eff3d6334edc2ee91caa7c37d5f0be",
    "08505bb5a9c12fbdedcef40aeeb5098ee5e460143a3206db850d864ca260aec5",
    "7ffb1a32dc2ccfcff26c5599f1656df2875b4bcfbf454b735d0c7a5dd3464002"
  ],
  "html": {
    "filename": "pilotodin_report_8ee86d8e3ed9_rev1.html",
    "bytes": 8822,
    "sha256": "0b7d4ba31b64548446da3581bcd61cd9cb576f0338c7b3155c3f873538c98c7b"
  },
  "pdf": {
    "filename": "pilotodin_report_8ee86d8e3ed9_rev1.pdf",
    "bytes": 9432,
    "pages": 5,
    "sha256": "fba07c3eed234db0a19e8248a38b0a6b223d5a7814372763034afb47bcdb353f"
  },
  "analytical_rows_matched": 44,
  "analytical_rows_total": 44,
  "dataset_version": 0
}
```

## Disposition and known limitations

Connected functional witness PASS at observed scope (nine manual checklist items, final one is listener observation only). Source regression 76/76 and exact integrated tree evidence remain separate. No new formal acceptance credit; no new measurement of physical 8 GB peak/coexistence, offline transition, native installer/production, E2 or model transport trace. No inference requested in guided deterministic workflow; no independent transport instrumentation. Original dataset v0 shown and tested in prior synthetic regression, but actual owner-local original bytes not independently hashed after this session; no claim of physical integrity verification. Saved export content proves revision 1 readable via exports, not a fresh app reopen witness. Observations of local data and shutdown bounded to supplied screenshots/files. R0 additional expenditure target; no paid activation by reconciliation, billing not independently inspected.

Presentation issues for separately authorised work:
1. Deterministic grouped aggregate evidence exists and is correct, but main comparison/Key Finding panels still display "No comparison computed yet"/"No finding inferred yet"; likely distinct frontend mapping seam. No source defect diagnosis or fix in this record.
2. PDF page 5 contains only two methodology notes; improve pagination without changing report evidence.
3. Restart friction from one-use command for routine development: owner requested narrow restart and received it; permanent restartable/idempotent workflow proposal not adopted as a general authority.

P4 source 15/17; official 14/20, six open rows unchanged. All prior holds remain. Next policy stage is separately scoped manual offline witness, then representative performance observation and rigorous formal acceptance, subject to owner decision and preconditions. Do not automatically launch or issue offline transition. No further connected replay required by current evidence. Complete repository validator not executed in this reconciliation; exact source/pin/score and detached diff checks used.
