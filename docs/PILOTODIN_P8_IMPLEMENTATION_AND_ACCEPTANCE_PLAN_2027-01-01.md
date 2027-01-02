# PilotODIN P8 Implementation & Acceptance Plan — Personal-Use Offline Windows 1.0 (1 January 2027)

Status: **P8.0 ASSESSED AND CANDIDATE INPUTS QUALIFIED IN PART · P8.0 ACCEPTANCE BLOCKED (`0/10 = 0.0%`) · P8.1–P8.5 HELD · INSTALLER FROZEN · `Gate C` UNVERIFIED · `native-004` HELD**

## Staged Pre-P8 Acceptance Gates

Backend reliability refinement (BR1–BR5) is **APPROVED & CLOSED (`v5.1-typed-facts-fail-closed` / `p7.5-v5.1`)** and the **backend functional scope is FROZEN** as of 1 January 2027. **Pre-P8 Gate B is closed for bounded browser frontend acceptance** at `7241314a5ca63f253cbfcc2f774c28a7ba376ed4`. The owner authorized P8.0 assessment from that exact checkpoint. [Readiness assessment and blockers](PILOTODIN_P8_0_RELEASE_READINESS_2027-01-02.md)

| Pre-P8 Gate | Scope | Status | Evidence / Reference |
| --- | --- | --- | --- |
| **Pre-P8 Gate A** | Final Functional Acceptance (`ai_verifier v4-strict-qualitative`, `p7.5-v4` cache invalidation, `4/4` real-HTTP workflows w/ subprocess hard-kill recovery, `12/12` real bundled `Qwen3-1.7B`, `798/798` frontend tests, `3/3` Playwright E2E) & Functional Scope Freeze | **COMPLETE (1 January 2027)** | [PILOTODIN_FINAL_FUNCTIONAL_ACCEPTANCE_2027-01-01.md](PILOTODIN_FINAL_FUNCTIONAL_ACCEPTANCE_2027-01-01.md) · Receipts `d03600e3…`, `d95daeb0…`, `f92f2f47…` |
| **Backend reliability refinement (BR1–BR5)** | Targeted evidence-led backend audit, `v5.1-typed-facts-fail-closed` / `p7.5-v5.1` grounding fix, analytical/resilience fixes, BR4 efficiency parity & backend functional scope freeze | **CLOSED — OWNER-APPROVED (1 January 2027; BACKEND SCOPE FROZEN)** | [Acceptance & Gate B Handoff](PILOTODIN_PRE_P8_BACKEND_ACCEPTANCE_2027-01-01.md) · [Refinement Record](PILOTODIN_PRE_P8_BACKEND_REFINEMENT_CURRENT.md) · Receipts `4a4feab8…`, `432db5ea…`, `9affd8b8…`, `8ddd0477…` |
| **Pre-P8 Gate B** | Owner-led visual refinement, bounded browser frontend acceptance and physical Windows Narrator walkthrough with synthetic data | **CLOSED (BOUNDED FRONTEND)** | [Gate B closure](PILOTODIN_GATE_B_FRONTEND_REFINEMENT_CURRENT.md#gate-b-closure) · [Odin Eye brand specification](branding/PILOTODIN_ODIN_EYE_BRAND_SPECIFICATION.md) |
| **`P8.0`** | Release inputs, provenance, rights and clean-machine readiness | **CANDIDATE QUALIFIED IN PART · ACCEPTANCE BLOCKED** | [P8.0 release disposition](PILOTODIN_P8_0_RELEASE_DISPOSITION_2027-01-02.md) |
| **`P8.1–P8.5`** | Personal-use offline Windows 1.0 packaging, clean-machine install, installed-binary physical 8 GB & upgrade/rollback acceptance | **NOT AUTHORIZED (`0/10 = 0.0%` total earned)** | Production-input acceptance and separate explicit owner decisions in Section 5 |

- **Authoritative prerequisite closed:** `P0–P7` closed for bounded development (`P7` & `H1–H6` closed 1 January 2027 at **`10/10 = 100.0%`**; verified engine baseline commit `6936e2d1bf1d73e3d2120110c405e4c17a59f335`; QA Issue #2 `#issuecomment-8263078744`; final independent audit corrections `5668ee00c791fece8d2b321f67fbfceebfa2d13c`, `#issuecomment-8274821353`; Pre-P8 Gate A reconciled 1 January 2027).
- **Governing scope:** [12 December 2026 personal-use & portfolio directive](PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#12-december-2026--personal-use-and-portfolio-development-directive), [12 December 2026 practical data-protection amendment](PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#12-december-2026--practical-data-protection-amendment), and [reconstructed Master Specification](PILOTODIN_MASTER_SPECIFICATION_RECONSTRUCTED_2026-12-09.md) (`E01–E24`, `W01–W10`, Build F).
- **Preserved H5 baseline:** [PILOTODIN_H5_REGRESSION_RECONCILIATION_2026-12-31.md](PILOTODIN_H5_REGRESSION_RECONCILIATION_2026-12-31.md) (`3,533 / 3,594 = 98.30%`, `61` unavoidable Python exceptions across `16` files; `789 / 789 = 100.00%` frontend Node).

> **Authority is bounded to P8.0 readiness assessment and remediation.** Production packaging, installer work, native-004 use and real-world prediction authority remain held.

---

## 1. Adopted Personal-Use Delivery Scope vs Deferred Obligations

| In Active `P8` Scope (Personal-Use Windows 1.0 + Portfolio) | Explicitly Deferred (Only If Public Distribution Is Later Proposed) |
|---|---|
| Single-user local-first offline Windows NSIS installer (`pilotODIN_1.0.0_x64-setup.exe`) | Commercial / public EV Authenticode code-signing programme |
| Complete self-contained bundled runtime (`pilotodin-desktop.exe`, `pilotodin-engine.exe`, `pilotodin-inference.exe`, `llama-runtime/*.dll`, `qwen3-1.7b-q4_k_m.gguf`, `model-manifest.json`, offline WebView2 Evergreen Standalone Installer, applicable notices/licenses) | Commercial auto-update server, CDN, or telemetry infrastructure |
| Safe personal in-place upgrade, SQLite migration, interrupted-upgrade rollback, and clean uninstall without losing user projects/DPAPI secrets | Recipient-source redistribution bundle & final public-binary SBOM certification |
| Unchanged normal Windows trust, authenticated localhost IPC, single-use approvals, zero private data/DB/secrets in packaged artifacts (`E23`) | Full third-party public binary redistribution entitlement audit |
| Clean-machine offline install & first-launch proof without Python, Node, Ollama, or internet (`W01–W03`, `E01`, `E24`) | Legal adoption of final first-party non-commercial source-available license text |
| Installed-binary physical 8 GB coexistence, idle RAM unload, lifecycle/recovery, DPI/keyboard, and practical original-data protection (`W04–W10`, `E02–E22`) | OS-sandbox / special restricted-account confinement (replaced by adopted PDP application-level assurance) |

*Note:* Actual third-party rights and license notices (`Qwen3` Apache-2.0, `llama.cpp` MIT, Python/Node dependencies used in the personal bundle, and any actually included font) remain **mandatory** for `P8`.

---

## 2. Exact Frozen Guards & Non-Waived Holds (Must Remain Untouched Until Separately Authorized)

| Guard / Hold | Current File / Reference | Enforcement | Lift Requirement |
|---|---|---|---|
| Tauri build installer guard | `frontend/scripts/deny-intermediate-installer.mjs` (`frontend/src-tauri/tauri.conf.json` `beforeBuildCommand`) | `exit 2` before any EXE/MSI/NSIS build | Separate owner `P8` authorization & narrow reviewed lift |
| Installer builder script | `desktop/Build_Windows_Installer.ps1` | `exit 2` immediately | Separate owner `P8` authorization & reviewed exact-input builder |
| Installed verifier script | `desktop/Verify_Installed_PilotODIN.ps1` | `C5_INSTALLER_VERIFICATION_BLOCKED`, `exit 2` | Separate owner `P8` authorization for clean-machine verification |
| Inference staging script | `desktop/Stage_Bundled_Inference.ps1` | `C5_AI_STAGING_BLOCKED`, `exit 2` | Reviewed exact-input manifest + separate owner `P8` authorization |
| Inference provenance verifier | `desktop/verify_inference_assets.py` | `C5_INFERENCE_PROVENANCE_BLOCKED` | Reviewed manifest with pinned SHA-256s + owner `P8.0` approval |
| CI installer-freeze contract | `frontend/tests/p4-review-queue-contracts.test.cjs` | Asserts installer freeze stays active | Separate owner authorization for the exact packaging guard lift |
| `native-004` owner-PC hold | `8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998` | Blocks owner-PC install/relaunch | Separate disposition **after** clean-machine `P8.2–P8.4` pass |
| `Gate C` real-world decision gate | [13 Nov 2026 decision](PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#13-november-2026--owner-decision-on-gate-c) | **UNVERIFIED** | Required per real-world prediction workflow even after `P8` closes |
| Owner runtime profile | `%LOCALAPPDATA%\com.pilotodin.studio` | Strictly isolated / untouched | Never modified by tests or clean-machine QA |
| `R06.1` historical exception | [PR1-D exception](PILOTODIN_R061_PR1D_RESIDUAL_RISK_ASSESSMENT_2026-12-29.md#4-separate-explicit-owner-decision-record-113-adopted--exception) | `EXCEPTION`, NOT `PASS` (writer `UNKNOWN`, `74` diffs) | Permanent historical record; PR1-D mitigations remain active |

---

## 3. Sequenced `P8` Implementation & Verification Stages (`P8.0–P8.5`)

### `P8.0` — Scope Authorization, Input Provenance & Freeze-Lift Contract (`W01`)
- The completed read-only assessment records the owner grant at `7241314a`. The remaining acceptance predicates include a positive production-input admission and separate approval for any guard lift. [P8.0 result](PILOTODIN_P8_0_RELEASE_READINESS_2027-01-02.md)
- The subsequent owner-authorized remediation qualified the candidate Python wheelhouse, canonical worker and model identities, signed WebView2 payload and exact NSIS tooling. The release review settled the pinned Pillow findings, scoped the ReportLab and worker dispositions, qualified a pinned local WebView2 selector in isolation, and screened external guest options. Production input admission and clean guest access remain blocked. [Prior input qualification](PILOTODIN_P8_0_INPUT_QUALIFICATION_2027-01-02.md) · [Remaining owner decisions](PILOTODIN_P8_0_RELEASE_DISPOSITION_2027-01-02.md#remaining-owner-decisions)
- Obtain explicit owner authorization for `P8` implementation and narrow lifting of the 6 frozen installer/staging guards above.
- Lock reproducible build inputs with exact SHA-256 manifests (`tools/build_input_preflight.py`, `desktop/verify_inference_assets.py`):
  - Frontend production bundle (`tsc --noEmit && vite build` from verified `HEAD`).
  - Canonical Odin Eye native and release assets. Bind the owner-kit identity, artwork, Windows ICO frames and supplied notice to the input manifest. [Brand specification](branding/PILOTODIN_ODIN_EYE_BRAND_SPECIFICATION.md)
  - Python 3.12 pinned runtime wheels & PyInstaller inputs for `pilotodin-engine.exe` (including all `H1–H6` engine fixes: `ai_orchestrator`, `ai_verifier` (latest independently verified version), `ai_memory` single-materialization fix, `ai_cache`, `pre_omitted` transparency, `resource_policy.unified_floor_resolver`, `project_delete_impact`/`project_deletion` P6/P7 tables).
  - Pinned AVX2 `llama-server.exe` (`c46c30064f5139616a03409ff1a39a84b3b8c472b3db230af2544a364ce39d5d`) + exact `llama-runtime/*.dll` list.
  - Pinned `qwen3-1.7b-q4_k_m.gguf` (`1,223.03 MiB`, `d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5`, Apache-2.0).
  - Required license notices (`Qwen3-Apache-2.0-LICENSE.txt`, `llama.cpp-MIT-LICENSE.txt`, applicable Python/Node dependency notices).
  - Offline WebView2 installer payload matching `frontend/src-tauri/tauri.conf.json` (`bundle.windows.webviewInstallMode.type = "offlineInstaller"`).
- Retain the adopted initial-1.0 Unicode PDF font deferral, `P2-UNICODE-1.0-DEFER-2026-11-06`. Any scope change requires a separate owner decision. [Font disposition](P2_PDF_FONT_RELEASE_OWNER_DECISION.md)
- Admit a disposable clean Windows 11 x64 AVX2 guest with supported offline control and clean WebView2-present and WebView2-absent states. Preserve the separate physical 8 GB Windows laptop witness for `W07`.

### `P8.1` — Reproducible Offline Windows Component & NSIS Packaging (`W01`, `E23`)
- Rebuild production frontend dist (`frontend/dist`).
- Build isolated `pilotodin-engine.exe` sidecar (`desktop/Build_Python_Sidecar.ps1` / `tools/rapid_local_packaged_engine.py`) and smoke-test via `desktop/verify_packaged_engine.py`.
- Stage & cryptographically verify bundled inference assets (`pilotodin-inference-x86_64-pc-windows-msvc.exe`, `llama-runtime/*.dll`, `qwen3-1.7b-q4_k_m.gguf`, `model-manifest.json`, `licenses/`) using the reviewed `P8.0` manifest.
- Compile Tauri `pilotodin-desktop.exe` (with `pod1` + `H1–H6` integrated) and assemble the offline personal NSIS installer (`pilotODIN_1.0.0_x64-setup.exe`).
- Embed the canonical Windows ICO in the executable and apply the approved branding to NSIS, Start menu and installed shortcuts. Verify the packaged icon resources and rendered installer assets against the pinned inputs.
- Execute **`E23` artifact cleanliness scan**: verify zero private datasets, rows, SQLite DBs, credentials, user profiles, debug logs, or owner-local paths inside the installer and extracted payload. Emit SHA-256 release inventory manifest.

### `P8.2` — Clean-Machine Offline Installation & First-Launch Acceptance (`W02`, `W03`, `E01`, `E24`)
- On a **clean Windows 11 target with NO Python, NO Node, NO Ollama, and NO internet access** (and a controlled image lacking WebView2 Evergreen to prove `offlineInstaller` completes without network download):
  - Execute silent (`/S /D=...`) and interactive NSIS installation.
  - Run `desktop/Verify_Installed_PilotODIN.ps1` checking PE MZ headers, single unambiguous binary identities, exact SHA-256 matches for `qwen3-1.7b-q4_k_m.gguf`, `pilotodin-inference.exe`, `llama-runtime/*.dll`, license files, and authenticated `pilotodin-engine.exe` startup.
  - Launch the **installed** app offline: verify bundled model discovery without external Ollama or hidden download (`W03`, `W10`), confirm zero non-loopback sockets, and complete the full offline journey: `import → Quality → Explore → Prepare → Train → Evaluate → Predict → Master Analyst & Master Scientist → Deliver HTML/PDF → close → relaunch` (`E01`, `E24`).
  - Witness Odin Eye during native startup, the startup failure and retry path, and handoff to the workspace offline. Confirm the installed EXE, Start menu shortcut and Windows taskbar show the approved eye, and record interactive installer branding.

### `P8.3` — Installed Native Runtime, Lifecycle, Security & Physical 8 GB Acceptance (`W04–W10`, `E02–E22`)
Execute against the **installed** `pilotODIN.exe` binary (not unpackaged dev):
- **Lifecycle & crash recovery (`W04`, `W08`, `E12`, `E13`):** normal close, relaunch, hard-kill of `pilotodin-inference` and `pilotodin-engine` mid-run, checkpoint resumption without duplicate artifacts or false completion, `0` surviving processes.
- **Security & approvals (`W05`, `E10`, `E22`):** authenticated localhost IPC, foreign-origin/Host/CORS/unauthenticated `401`/`403` refusals, single-use version-bound quality/training/model-selection approvals, typed no-arbitrary-execution (`execute_python` `403`).
- **Offline AI & honest failure (`W06`, `W10`, `E06–E08`):** bounded multi-step local investigation with verified numeric claims, prompt-injection resistance, current verifier rejection → deterministic fallback, disabled Ollama / blocked network / missing binary / damaged checkpoint honest errors.
- **Physical 8 GB coexistence (`W07`, `E02`):** on the physical 8 GB Windows machine, measure idle, cold load, warm inference, Tier 1 cache hit, heavy ML training + ODIN coexistence, responsive HWND/UI, cancellation, and real idle RAM unload reclaim (recording WS, PeakWS, Private bytes, PageFaultCount without double-counting shared pages).
- **Data integrity & exports (`W08`, `E03–E05`, `E09`, `E11`, `E14–E19`):** CSV leading zeros/mixed dates/NA, multi-sheet XLSX & excessive-compression refusal, interrupted import rollback, rejection audit, stale evidence labelling, time/group split leakage protection, HTML/PDF revision parity, CSV/XLSX export formula escaping, independent endpoint identity/byte check (`R02.5`/`R06.2` parity).
- **Accessibility & viewport (`W09`, `E21`):** `1366×768` at `100%` and `125%` DPI scaling, keyboard-only navigation, focus restoration, live task status while queued. Witness native startup and taskbar icon legibility at both scales, with appropriate theme and reduced-motion behavior in the installed UI.

### `P8.4` — Safe Personal Upgrade, Migration, Rollback & Uninstall (`E20`, `W08`)
- Install baseline build (`v1.0.0-rc1`) into an isolated profile, create projects spanning `projects`, `quality_*`, `experiments`, `reports_v1`, `master_runs_v1`, `ai_response_cache_v1`, `ai_memory_notes_v1`, and DPAPI settings/preferences.
- Execute in-place upgrade (`v1.0.0-rc1 → v1.0.0`) and verify **zero data/credential loss** and intact SQLite schema/FK integrity.
- Verify EXE, shortcut and taskbar branding after upgrade and relaunch, including any cached icon still displayed by Windows.
- Execute **simulated interrupted upgrade/migration failure** (`E20`): verify rollback restores prior working version, projects, and secrets intact with zero corruption.
- Execute clean **uninstall**: verify binaries/shortcuts removed, `0` surviving processes, and user data preserved (or deleted only on explicit user confirmation).

### `P8.5` — Final Release Reconciliation, Exception Disposition & Owner Signoff
- Reconcile all 10 fixed `P8` checks below.
- Reconcile the `61` preserved local-dev Python exceptions ([H5 report](PILOTODIN_H5_REGRESSION_RECONCILIATION_2026-12-31.md#4-itemised-table-of-all-61-unavoidable-environment--frozen-historical-exceptions)):
  - Confirm disposition of the `12` frozen C5/N12 provenance & builder pins once `P8.0–P8.1` replace frozen stubs with reviewed P8 manifests.
  - Retain permanent environment-specific documentation for `5` Windows NTFS/privilege entries, `17` DevQA/GitHub-hosted runner entries, and `27` frozen G2 historical plans (never deleted/weakened).
- Explicitly restate **`Gate C` remains UNVERIFIED** (per-workflow real-world prediction gate) and **`R06.1` remains an archived historical exception** (`NOT PASS`).
- Present personal-use Windows 1.0 release manifest, checksums, and clean-machine receipts for explicit owner **`P8` closure & personal-use release signoff** (and separate disposition of `native-004` before any install onto the owner's primary PC).

---

## 4. Fixed `P8` Acceptance Register (`0/10 = 0.0%` — P8.0 ACCEPTANCE BLOCKED)

| ID | Stage | Requirement & Predicates | Objective Verification Gate | Status |
|---|---|---|---|---|
| `P8.0` | Auth & Inputs | Explicit `P8` owner auth, narrow freeze lift, pinned build inputs, notices & WebView2 offline payload (`W01`) | Owner approval + SHA-256 input manifest + positive production `build_input_preflight.py` check + font decision recorded | **QUALIFIED_IN_PART_ACCEPTANCE_BLOCKED** |
| `P8.1a` | Packaging | Reproducible `pilotodin-engine.exe`, `pilotodin-inference.exe`, `pilotodin-desktop.exe` & offline NSIS installer with canonical Odin Eye assets (`W01`) | Clean build exit `0` + `verify_packaged_engine.py` + `verify_inference_assets.py` + release SHA-256 inventory and packaged icon identity | **NOT_AUTHORIZED** |
| `P8.1b` | Cleanliness | Artifact free of private data, DBs, rows, models/results, secrets, debug logs (`E23`) | Automated archive/payload scan PASS (`0` prohibited hits) | **NOT_AUTHORIZED** |
| `P8.2a` | Clean Install | Silent + interactive offline NSIS install on clean Win11 w/o Python/Node/Ollama/WebView2 (`W02`, `W03`) | `Verify_Installed_PilotODIN.ps1` PASS + offline WebView2 install receipt + `0` network traffic | **NOT_AUTHORIZED** |
| `P8.2b` | First Launch | Full offline import → Train → Master → Deliver HTML/PDF → restart journey on installed app (`E01`, `E24`) | Clean-machine offline end-to-end receipt + `0` external Ollama / hidden downloads + native startup, taskbar, shortcut and installer brand witness | **NOT_AUTHORIZED** |
| `P8.3a` | Lifecycle & Sec | Owned child reap, hard-kill recovery, IPC/origin/approval/no-exec security (`W04`, `W05`, `E10`, `E12`, `E13`, `E22`) | Installed-binary adverse/crash/recovery harness PASS (`0` survivors) | **NOT_AUTHORIZED** |
| `P8.3b` | AI & Data | Offline AI/verifier/fallback, HTML/PDF parity, CSV/XLSX/R02.5 data integrity (`W06`, `W08`, `W10`, `E03–E09`, `E11`, `E14–E19`) | Installed-binary functional & integrity witness PASS (all source hashes intact) | **NOT_AUTHORIZED** |
| `P8.3c` | 8 GB & UX | Installed app physical 8 GB coexistence/unload + `1366×768` `100%/125%` DPI & keyboard (`W07`, `W09`, `E02`, `E21`) | Physical 8 GB Windows receipt (`0` survivors, WS/Private/PageFault logged) + DPI/a11y check | **NOT_AUTHORIZED** |
| `P8.4` | Upgrade/Rollback | In-place upgrade preserves DB/secrets; interrupted upgrade rolls back; clean uninstall (`E20`, `W08`) | Isolated profile upgrade + fault-injected rollback + uninstall verification receipt (`0` lost records) | **NOT_AUTHORIZED** |
| `P8.5` | Signoff | Final `P8` reconciliation, `61`-exception disposition, `Gate C`/`R06.1`/`native-004` separation & owner signoff | Updated governance docs + validated `CONTINUATION_STATE.json` + explicit owner release signoff | **NOT_AUTHORIZED** |

---

## 5. Owner Decisions Before Packaging and Installed Acceptance

1. **Authorize `P8` implementation & narrow installer-freeze lift** (permitting edits to the 6 frozen guard/builder entrypoints in Section 2 strictly for personal-use Windows 1.0 packaging).
2. **Confirm clean Windows 11 offline verification environment** (e.g., Windows Sandbox / local Hyper-V VM / disposable hosted Windows runner for `P8.2`, plus the physical 8 GB Windows laptop for `P8.3c` `W07`).
3. **P2 Unicode PDF font disposition recorded.** The previously adopted personal-use deferral applies. Separate authority is required to change it.
4. **Confirm `native-004` hold timing** (recommend keeping `native-004` active until clean-machine `P8.2–P8.4` pass, then separately approving personal-PC installation).
5. **Confirm `Gate C` separation** (remains `UNVERIFIED` and required per specific real-world prediction workflow even after `P8` closes).
