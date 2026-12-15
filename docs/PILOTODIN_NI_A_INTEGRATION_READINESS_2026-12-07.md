# NI-A | Bounded development integration readiness

7 December 2026. Read-only review under current NI-A standing scope. Owner "next" continues review, not promotion authority. Live parent 193b2642f26d34cd7f58d7806803e8aaf88f26b6, state 0a1b73fe37032d8b2d67c1cefa04468ba7759bee, integrated product 67b1be95c0587851d4eceda8ee13146eac41eae0 tree 2fff2d23dcd35ed398642babdb03a58697d09e96, detached tested candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326 tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f. Actual successful hosted residual run 47718986623/job 146301905017, receipt docs/PILOTODIN_SHEA_NI_A_EXTENDED_RESULT_47718986623.md c581788ddb3f0de108df7d1fe436991dae75fb22. No pending operations/runs or active restricted approval. Control HEAD unchanged; no observed push runs on development parent. Preserve unknown owner-local work.

## Exact proposed overlay

Non-truncated recursive Git tree inventories: integrated baseline 2235 leaves, tested candidate 2253, current HEAD 2281. All 12 declared candidate blobs and modes match exact tree; all twelve base-to-current path identities unchanged (including absence of five new files). Zero source conflicts. Proposed in-memory overlay only (no new source tree/commit): 7 replacements, 5 additions, zero removals, 2274 pre-existing leaves unchanged. 618/618 projected backend/frontend/desktop/tests and explicit batch/Python/PowerShell launcher path/type/mode/blob identities equivalent to tested candidate. Neither full candidate merge nor historical state restoration needed. All current QA, docs, workflows, locks, unrelated source preserved. Remaining non-document differences relative to candidate are retained later QA/controller additions and README: README.md, odin.cmd, tools/ni_a_browser_witness.py, tools/ni_a_browser_witness_e.py, tools/ni_a_paired_synthetic.py, tools/ni_a_paired_synthetic_c.py, tools/ni_a_preview_witness_f.py, tools/ni_a_scoped_source_regression.py, tools/odin_qa.py, tools/qa/test_odin_qa.py, tools/qa/test_saved_chart.py. This is not whole-tree equivalence.

| Path | Expected current blob or absence | Exact candidate blob |
| --- | --- | --- |
| `Start_PilotODIN_Live_Dev.bat` | 493fca35937df989a40b4a4cc65a6c2899202ff3 | 26b270cd27c80c11156f5c03ee612356858ff271 |
| `backend/ai_provider.py` | 9620f682eb1a590514a9b847eaf5738e293c5787 | 675aae5f5358081efaa513a5fac23d7f5b074900 |
| `backend/main.py` | 4b649a8a42a76485034aaf5f252f3c0dc839e9e7 | ffc9f5ed8b852952ecb8c1520c6a233fd7bdcdda |
| `backend/network_policy.py` | NEW | fa0503b21a004b4b998cd7487b2180ba6f2cc3e9 |
| `backend/server_entry.py` | b8d29fdb642ea19b43b91d25daf71318390bfc05 | ce4e53763b8b39fb89aaeae2dce25977591f32a3 |
| `frontend/scripts/local-only-policy.mjs` | NEW | dc0f71202a259708971f46013cde4595580076f7 |
| `frontend/src/AIWorkspace.tsx` | dea25bba10c02db6a36a448ee1698839fb7ede00 | eb03e24593dedc0ff498ee8aedb85346b00d2947 |
| `frontend/tests/ni-local-only-policy.test.mjs` | NEW | 70f5a7eb1ff69b618caabbb9ff84ca5443af39ba |
| `frontend/vite.config.ts` | b1f05902d4c7f35f1138e45875d4173b97bb3ac8 | 616226dc37d6c372e13e8f50b39006221cd28a36 |
| `tests/test_ni_local_only.py` | NEW | e7c59334e5e3633d1b35c9d2f598973ca2d9c837 |
| `tests/test_ni_network_mode.py` | NEW | 58e8b4d45afd25460dd37b80a709c857aa2f8a73 |
| `tools/live_dev.py` | 50cc7f06548b45a5f4bcccae68e2b898da519fc3 | 2122f4669f09522077944799f7a2cdb5b9453301 |

All paths regular 100644. Runtime source review: immutable explicit paired dev network mode with validation of origin, port and capability; cloud refusal at provider/admission/transport and API boundaries, no change to saved preference on mode selection; standard default remains and explicit standard readiness reports mode. Vite serves scoped restrictive CSP only in local-only, existing trusted API proxy unchanged. AI settings UI communicates OS isolation not verified. Batch forwards args to Python launcher, which checks both child modes/readiness and reports owned consoles on failure. Actual ordinary Windows launcher recovery, repeated startup, and physical offline remain unverified; existing PowerShell invocation policy unchanged. No security/OS/account/firewall changes.

## Evidence sufficiency and limits

Same candidate retained 26/26 pure, owner-reported 260/260 backend synthetic and 55/55 paired tests with 6/6 checks; E negative control 10/10 scoped external resource refusals (original E STOP remains STOP), corrected actual hosted paired API/chart browser witness terminal PASS, 8/8 harness preflight. No double counting or reclassification of earlier failures. Existing candidate application behavior sufficient for proposed exact scoped development integration, NOT production/native/physical acceptance. NI-02 15/15, NI-03 10/10, overall NI 31/100, A01-A05 evidenced (5/8); A06 residual fixture compatibility, A07 owner graphical journey, A08 ordinary launcher lifecycle remain open. NI-05/06/07 and Windows OS isolation unearned. P4 14/20 official, 15/17 source, installer frozen, release false. No new product test, no promotion, no local access, no paid resource requested, account billing uninspected. Full continuation validator not run. 

## Proposed owner decision (not issued)

Approve only exact 12-file NI-A scoped development source integration from 65b1893a920e9e4dd4db4bfea82aaa073606f326 onto the then-current verified development branch, with expected-HEAD non-force publication, exact absence/current blob checks, unchanged other paths and candidate runtime identity comparison after overlay. Recheck actual tree and absence of pending operations, existing trigger paths before publication. Preserve all later QA/docs, original requirements and unknown owner-local state. Separate source commit and terminal reconciliation; no full merge, force, reset, workflow activation, owner-device access or ordinary launch. No fresh browser replay needed solely for identical source transfer. No additional acceptance credit, no NI-B, P5, installer or release authority. After integration, review remaining A06/A07/A08 under applicable authority; do not imply completion of NI-A. This readiness record does not itself authorise integration.
