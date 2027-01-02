# PilotODIN | R06.1 PR1-D Prerequisite Verification & Written Residual-Risk Assessment

**Date:** 29 December 2026  
**Branch / Starting HEAD:** `feature/live-dev-workspace-20261023` / `1ce21dae`  
**Governing authority:**
- Adopted **PR-1 / PR1-D** ([PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#7-december-2026--owner-adopts-pr-1-directive-and-phase-rationalisation), immutable proposal blob `fba116c93596fee8f6d0ebcfab11d91e733e2d99`)
- **12 December 2026 Practical Data Protection (PDP) & Personal-Use amendments** ([PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#12-december-2026--practical-data-protection-amendment))
- **9 December 2026 PFC-B** ([PILOTODIN_P4_PREVENTION_FIRST_ADOPTION_AND_PRIMITIVE_PREPARATION_2026-12-09.md](./PILOTODIN_P4_PREVENTION_FIRST_ADOPTION_AND_PRIMITIVE_PREPARATION_2026-12-09.md))
- Fixed 12-Package Register ([PILOTODIN_P4_FIXED_CLOSURE_REGISTER_2026-12-08.md](./PILOTODIN_P4_FIXED_CLOSURE_REGISTER_2026-12-08.md))

> **ADOPTED BY EXPLICIT OWNER DECISION (29 December 2026): `OWNER-ACCEPTED HISTORICAL RESIDUAL EXCEPTION, NOT PASSED` (`11.3` EVIDENCED; `Package 11 = EXCEPTION`).**  
> `R06.1` remains **`0/5`** official points (denominator `20`). Official P4 remains **`17/20 (85.0%)`**; Fixed 12-Package Register **`7/12 passed (58.3%)`**, **`1/12 separately excepted`** (`Package 11`). Historical `STRICT FAIL`, writer `UNKNOWN`, `74` differences, and `native-004` hold remain unchanged.

---

## 1. Preserved historical incident facts

No retroactive harmlessness claim, writer attribution, or new historical search is made or proposed absent material new incident-time evidence:

- **Historical original-tree comparison (`R06.1`):** **`STRICT FAIL`**, writer **`UNKNOWN`**, **`74` differences** (`30` additions, `40` modifications, `4` missing; `320` baseline vs `346` observed). The original EXE and backup matched, and the earlier protected project-store comparison showed zero differences ([P4_80_ACCEPTANCE_WORKLIST_AND_EVIDENCE_INTAKE_2026-11-12.md](./P4_80_ACCEPTANCE_WORKLIST_AND_EVIDENCE_INTAKE_2026-11-12.md)). Documentary disposition is complete.
- **Separate `native-004` owner-PC incident hold:** binary SHA-256 `8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998`. Historical freeze cause and owned-process settlement remain **`UNKNOWN`**. The held binary remains untouched and excluded from relaunch/build.

---

## 2. PR1-D prerequisite verification (11.1 PASS)

Under adopted PR1-D, eligibility to request a conditional `R06.1` historical residual-risk exception requires independently verified prospective passes for `R06.2` and the applicable filesystem, network, and production-lifecycle safety gates (`R02.5`, `R02.6`, `D1–D2`). All prerequisites are now independently verified and reconciled on disk:

| Prerequisite | Operation & Commit | Verified Pins / Receipt | Key Observed Evidence | Exact Scope Boundary |
| --- | --- | --- | --- | --- |
| **Filesystem / production lifecycle** (`06.1–06.4`, `07.1–07.5`, `D1–D2`, revised **`R02.5`**) | `P4-06-4-LOCAL-NATIVE-20261239` (`be6c4fc0`) | `desktop=570a6598…`, `engine=8eaef5da…`, static-b12864 `inference=910fed37…`, `auditScript=bfa80f00…` ([receipt](./PILOTODIN_P4_RAPID_WINDOWS_EXECUTION_CURRENT.md#29-december-2026--p4-064-and-072-075-r025-local-windows-native-pass)) | `73/73` Rust lib tests, `7/7` endpoint fixtures, Python 3.11/3.12 `_same_metadata` test; `admission`/`first`/`reopen` clean settlement (`11/11/10`); real `24×4` import; Quality `v0→cancel→v1→undo v2→restore v3`; Save As CSV v3 & XLSX v0; `FULL_JOURNEY_AUDIT_PASS version=3 exports=2`; owner profile restored | PDP application-level assurance only (not OS confinement or historic G2/G3/G4/original-N12-44838416004 PASS) |
| **Offline & local IPC network boundary** (`08.1–08.4`, `09.1–09.4`, revised **`R02.6`**) | `P4-09-OFFLINE-LOCAL-20261242` (`6e8cee1b`) | Receipt `f43ac4dd2aef6571b7b477f7d8a5f2801b12442d81c88cf00cc50c71be03382b` (`10/10` PFC-B gates; reused Wave 1 kit; [receipt](./PILOTODIN_P4_RAPID_WINDOWS_EXECUTION_CURRENT.md#29-december-2026--p4-082-084-and-091-094-r026-local-windows-offline-witness-pass)) | `pre_positive` (`47.0 ms`) & `post_positive` (`109.0 ms`) on `10.189.80.119:53`; `offline_before`/`offline_after` (`physical_up=[]`, `default_routes=[]`, `non_loopback_dns=[]`, `error_code=10065`, `timeout_only=false`); `4/4` loopback-only socket stages (`nonLoopback=0`); `13/13` live unauthenticated IPC negative refusals on port `51940`; full offline journey; `survivors=0`; owner profile restored | PFC-B disconnected/application-local assurance only (not NI-B connected-host OS enforcement or NI `66/100`) |
| **Prospective owner-device preservation** (`10.1–10.4`, revised **`R06.2`**) | `P4-10-R062-OWNER-20261248` (`fa3b499d`) | Workspace-only receipt `c24d42b29b4717135133777f8474efb138994457c2e9416322e212324adc9840` (`8/8` PDP `R06.2` gates; isolated `custom-protocol` `desktop=718b559a…`, `r06_prospective_fingerprint=953b199b…`, `r06_prospective_witness=a66b2fdf…`; [receipt](./PILOTODIN_P4_RAPID_WINDOWS_EXECUTION_CURRENT.md#29-december-2026--p4-101-104-r062-local-windows-prospective-preservation-pass)) | Real original-tree endpoints `MATCH`, `data_subtree_match=true`, `readable_files=250`, `data_files=7`, `data_unreadable_files=0`; transparent `acl_restricted_webview_files=9` & `acl_restricted_webview_dirs=9` confirmed Win32 `CreateFileW` `ERROR_ACCESS_DENIED (5)` and matched by NTFS metadata digest (zero ACL changes); canary sensitivity PASS; `3` positive + `10/10` negative engine controls + reopen recovery PASS; clean single `WM_CLOSE`; `handles_observed=9`, `handles_unsettled=0`, `survivors=0` | PDP endpoint preservation only (endpoint equality does not prove absence of every transient OS write or OS-enforced confinement) |

All raw owner-profile captures (`before.json`, `after.json`, raw `r062-receipt.json`) remain strictly inside ignored local scratch (`.pilotodin-local/p4-10-r062-20261248/`); zero private paths or filenames are published here.

---

## 3. Written residual-risk assessment and follow-up controls (11.2 PASS)

### Residual risks retained if an exception is granted

1. **Unknown historical writer (`R06.1`):** The `74` differences recorded in the historical original-tree comparison cannot be retroactively attributed or cleared without new incident-time evidence.
2. **Unknown historical freeze/settlement (`native-004`):** The cause and complete descendant settlement of the historical owner-PC `native-004` incident remain unresolved.
3. **Scoped prospective assurance limits:** Prospective PDP and PFC-B passes establish application-level protections, loopback-only offline IPC/socket behavior, and endpoint equality on tested workflows — they do **not** establish OS-enforced confinement, connected-host NI-B firewall enforcement, or absence of every transient OS write.

### Mandatory ongoing mitigations and follow-up controls

1. Maintain read-only external import, immutable managed source until explicit consented deletion, versioned working copies, guarded publication, authenticated loopback IPC, and fail-closed refusal checks across all future changes.
2. Keep `.pilotodin-local/desktop/native-004` (`8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998`) permanently held and excluded from relaunch or build reuse.
3. Retain workspace-only custody for raw owner-profile captures and raw witness receipts; publish redacted-only summaries in Git.
4. Re-run non-destructive prospective original-tree preservation checks whenever future desktop or storage changes modify profile/storage boundaries (including prior to any P8 personal-use delivery).

### Strict non-waiver clause

Adopting a PR1-D exception changes **only** the P4 phase-exit blocking consequence of `R06.1` to **`OWNER-ACCEPTED HISTORICAL RESIDUAL EXCEPTION, NOT PASSED`**:

- **`R06.1` official points:** **`0/5`** (denominator stays **`20`**; maximum possible official P4 score with all other checks passed is **`19/20 = 95%`**).
- **Package `11` status:** **`EXCEPTION`** (never `PASS`, always counted separately from passed packages).
- **Unchanged gates:** Does **not** waive `R03.3`, `R03.4`, Gate C (required before real-world prediction use), the installer freeze, or separate P5/P8 owner signoff.

---

## 4. Separate explicit owner decision record (11.3 ADOPTED — EXCEPTION)

- **Decision status:** **`ADOPTED` (`Package 11 = EXCEPTION`, `3/3` checks evidenced at exception scope).**
- **Date / starting HEAD:** `29 December 2026` / `ebb0c20236b6c82fd238e09293e3b4c125967884` (`feature/live-dev-workspace-20261023`).
- **Exact owner approval:** `"Approve R06.1 PR1-D conditional exception"`
- **Resulting disposition:** `R06.1` phase-exit consequence is **`OWNER-ACCEPTED HISTORICAL RESIDUAL EXCEPTION, NOT PASSED`** (`0/5` official points, denominator `20`). Fixed 12-Package Register: **`7/12 passed (58.3%)`**, **`1/12 separately excepted`** (`Package 11`, never counted as `PASS`). All mandatory ongoing mitigations, preserved historical uncertainty (`74` differences, writer `UNKNOWN`, `native-004` hold `8301035d…`), and strict non-waiver clauses in Section 3 (`R03.3`, `R03.4`, Gate C, installer freeze, P5/P8 signoff) remain binding.
