# P4 07.1 | Four-path correction terminal result

10 December 2026 SAST. Operation P4-D1-TWO-WHEEL-PATH-FIX-01, exact owner authority at fe54fd6be7dda515739b5ffbe994e176784b8b30, state def2701cecf54b4341c74c80b10286c2c4422f33, write-ahead f30c3bba5202b61205dc3042f848d3b38ab3fef3. Candidate f6a4de9af410de897e539c4e45170d38a19654c4, tree cff3a426bb7d04c75f017c8a7382cde8d1b19252, parent 3265965a90b7b7648ade1ca42974774530bb0f4c, workflow d4f5fd4a4e419d70894f2e545ac3745053d77412, marker ea34f64edae6600498112f6232af0a491f6be9eb. Seven active read pins and ten marker input pins matched; exact six-path diff, public repo, other workflow manual only, candidate initially zero runs. One expected-parent nonforce activation, matching control HEAD and one run verified. [Run 48513532305](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48513532305), job 149037588229, workflow443247064, run83 attempt1, terminal FAILURE, created 2026-12-10T09:20:32Z, updated 2026-12-10T09:20:45Z, elapsed13s. Setup and complete job success; corrected inspection step exit1. Reconciled from write-ahead, no replay.

## Actual results and cumulative integrity evidence

64/64 v2 tests (0.099s), 11/11 v3 tests (0.010s); all 75 individual OK markers. Both exact bodies passed size/hash gates (37,483,775 bytes) before inspection output, as established by the pinned driver order; only SciPy reached full v3 integrity PASS including embedded metadata and RECORD. SciPy receipt independently matched exact manifest filename, body length/hash, metadata hash, and observed exact member path. 1,532 regular members, 115 explicit directories, 110,123,098 expanded bytes. Setuptools advanced beyond UNSAFE_PATH to DIST_INFO_IDENTITY; metadata/RECORD and full integrity not established. The sole occurrence of DIST_INFO_IDENTITY in exact v3 checks (a) three expected top-level control paths present, (b) no nested .dist-info components, (c) no foreign top-level .dist-info. The logs do not identify which predicate or exact path failed. Vendored metadata is a plausible explanation, not a verified cause. No new relaxation.

Prior v2 40 exact archive passes retained (43,202,086 body bytes, 7,742 regular members, 296 directories, 138,363,216 expanded bytes). Plus SciPy v3 = 41/42 cumulative archive-integrity receipts (97.6%), 79,809,598 verified body bytes, 9,274 regular members, 411 directories, 248,486,314 expanded bytes. This is cumulative evidence, not a fresh 42-body run or graph/production admission. Remaining exact setuptools body 876,263 bytes, SHA256 ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2, expected metadata SHA256 24939b84ead30ff4581918c8d5a95aafd377f6a8afc61f30ea18358a8786bfa4. Prior diagnostics and original failures retained. No repeat SciPy or other 40 standalone.

Actual output (test totals, receipts and settlement):
```text
2026-12-10T09:20:41.4619060Z Ran 64 tests in 0.099s
2026-12-10T09:20:41.4620157Z OK
2026-12-10T09:20:41.6804938Z Ran 11 tests in 0.010s
2026-12-10T09:20:41.6805599Z OK
2026-12-10T09:20:43.3165088Z PATH_FIX_ROW {"bytes": 36607512, "directory_entries": 115, "exact_member_paths": ["scipy/io/tests/data/Transparent Busy.ani"], "expanded_bytes": 110123098, "filename": "scipy-1.17.1-cp311-cp311-win_amd64.whl", "members": 1532, "metadata_sha256": "3a61ac02d145c9ca53f53d3f6f58d09017727a317731d0af02909730d4403e32", "sha256": "d30e57c72013c2a4fe441c2fcb8e77b14e152ad48b5464858e07e2ad9fbfceff", "status": "PASS"}
2026-12-10T09:20:43.4147100Z PATH_FIX_ROW {"filename": "setuptools-84.2.1-py3-none-any.whl", "reason": "DIST_INFO_IDENTITY", "status": "REFUSED"}
2026-12-10T09:20:43.4178642Z PATH_FIX_SCRATCH_REMOVED {"removed": true}
2026-12-10T09:20:43.4179863Z PATH_FIX_SUMMARY {"expanded_bytes": 110123098, "expected": 2, "passed": 1}
2026-12-10T09:20:43.4343068Z RuntimeError: PATH_FIX_INCOMPLETE
2026-12-10T09:20:43.5528469Z PATH_FIX_CONTROL_REMOVED
2026-12-10T09:20:43.5996310Z ##[error]Process completed with exit code 1.
```

Scratch removed true; control removal observed; provider cleanup completed. No independent descendant settlement claim. No extraction, installation, native compile, engine, upload, owner-device or production change. R0 requested, no paid resources requested; billing uninspected.

## Next and accountability

Grant consumed/disarmed. Checkpoint 07.1 remains open: seek existing exact-wheel retained evidence for setuptools dist-info predicate first; if absent, bind one 876,263-byte read-only diagnostic identifying missing controls and exact foreign/nested entries, no replay of prior two-body operation or other bodies. Prefer a combined evidence-supported correction and integrity test if exact prior evidence suffices; do not invent an exception or treat suspected vendored metadata as proof. Retain 41 pass receipts and hash-matched graph declarations, no fresh graph qualification or native build yet. Package07/12 previous/current0/5 (0%), passed2/12 (16.7%), excepted0; official14/20 (70%), source15/17 (88.2%), D0/2 unchanged; no earned/reopened acceptance IDs, max immediate credit0. Preserve192 detached records, unknown owner-local work, all existing holds. Full repository validator not run; selected state, pin, diff and provider result checks.
