# DAI split validation R3 | Archive integrity stop

3 December 2026. Owner-returned terminal receipt at published checkpoint 4f835f195543f8d8e75fdabc420047859a5b7aeb:

```text
OPERATION=P4-DAI-SPLIT-VALIDATION-R3-20261203
WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c
CANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5
CANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435
WINDOWS_NODE=v24.22.0 x64
R2_TERMINAL_MARKER=PRESERVED_VERIFIED_NO_TEST_ARTIFACTS
WINDOWS_ATTEMPT_RESERVED=YES
STAGE=WSL_BACKEND_RUNNING
WSL_ATTEMPT_RESERVED=YES
WSL_STATUS=STOP
WSL_STOP=ARCHIVE_SIZE
BACKEND_DISPOSITION=NOT_PASSED
FRONTEND_DISPOSITION=NOT_PASSED
R2_PRESERVATION=UNCHANGED
STOP_STAGE=wsl_backend
STOP_REASON=WSL_FAILED_OR_INCOMPLETE
STATUS=STOP_NO_REPLAY
```

Exact runner 723f7254012f6cb00fd294cf56daad5e75d1388e; worker 9749b35b57a9873648142d87c6132e89a8d62bc1. Static inspection confirms the archive size guard compares tar member byte count with exact ls-tree blob size in the first read-only archive pass, before materialisation, Python metadata admission, test process invocation and frontend admission. Owner-reported receipt establishes terminal stop at that guard; no independent owner machine access. Both R3 scratch reservations consumed, R2 preservation owner-reported unchanged. Keep all markers, logs and archives; no replay, deletion, renaming or repair. No functional tests or new acceptance credit.

Independent disposable local Git fixture executed in agent environment, not owner machine or product repository: committed LF bytes alpha\\nbeta\\n (11 bytes); git cat-file blob returned 11; git archive --format=tar with core.autocrlf=false yielded 11, with true yielded 13 (CRLF). Demonstrates that archive generation can apply checkout conversion and violate raw blob identity. Candidate .gitattributes pins LF only for qa/c5_managed_dev/*.json and tools/p2_pdf_font_candidates.json. Exact owner's offending member and configuration not established. Do not diagnose by mutating owner Git settings or weakening size/hash checks.

Recommended fresh owner decision: one bounded replacement R4, with byte-exact transport using raw git cat-file --batch blobs, not git archive or worktree filters. Build a bounded manifest-driven archive or equivalent stream with raw object bytes; compare every size and SHA-1 Git blob against original exact tree before transfer, then retain independent WSL-side validation before materialisation. Demonstrate transport end-to-end with generated fixtures (LF/CRLF, binary, spaces, unsafe member and corrupt data rejection) in agent environment before issuing owner execution; do not claim owner-runtime qualification. Bind exact R2 and R3 Windows and R3 WSL terminal markers, receipt and pre-test artifact custody, permit only those proven consumed attempts without modifying them; refuse unknown markers, use fresh exclusive R4 reservations. Preserve approved R3 backend-first and scoped non-browser frontend admission, original candidate, witnesses, limits, security, data and lock; no package downloads, install, native/model, CI, promotion, report adapter or acceptance change. No further owner diagnostic needed to select raw transport. R4 preparation/execution not authorised by R3 approval; explicit fresh decision required. R0 additional expenditure target unchanged.
