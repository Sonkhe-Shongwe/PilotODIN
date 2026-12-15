# P4 Package D | Consolidated preparation disposition

30 November 2026. Operation `P4-D-CONSOLIDATED-PREPARATION-20261130`. Exact parent `702e810e7c6f3b21960dce94f0d11295bae5d06d`, tree `b7d943182ea8a54e86f5a2a66d12608f1a159429`, integrated product `ccf1cb777d990fc11af763a0e7732531852ed757`. Owner authorised consolidated D1/D2 preparation only, with no CI, native execution, paid resources, installer or phase advancement without separate approval. This is one finite readiness disposition, not a new acceptance suite, native approval, evidence-method adoption or a work order for more diagnostics.

## D1: current production source and exact input allocation

The 27 November [D1 requirements](./P4_D1_PRODUCTION_JOURNEY_REQUIREMENTS_2026-11-27.md) remain controlling. Current tree identities (Git blobs, not executable digests):

| Path | Identity / finding |
| --- | --- |
| frontend/src-tauri/tauri.conf.json | 0dcf6b0650efb2da8c94e55653df5134980f2f10; com.pilotodin.studio, compiled frontend, engine/inference sidecars and runtime/model/notices; offlineInstaller configuration remains frozen |
| frontend/src-tauri/src/lib.rs | fbb3763dbcb74b39e1f8a066d41df4c5f3650c5d (changed since D1 reference); lines 620–690 verify effective profile, admission, data/scratch pins, unique tokens, owned engine sidecar, current_dir(data_dir), release/debug dev flag, legacy control; lines 1530–1562 production deferred window/profile lease. Source only, no runtime claim. |
| frontend/src-tauri/src/desktop_profile.rs | 6d91128503dc05cf34d2b2be6ba5b30a09b81a2d; unchanged profile policy |
| frontend/src-tauri/src/resource_desktop.rs | 9a8d9e2e2643cd109070e9193ddfb35653e7ed76; dormant POD1 composition retained; do not enable for test |
| backend/desktop_runner.py | e07526d9265be88f4430cd7b00ccfed1401f89c5; production entrypoint, not external Uvicorn |
| backend/server_entry.py | 096a3dd850db944ea57f2fd44c2854bbd3247e69; non-desktop fixture entrypoint |
| desktop/Build_Python_Sidecar.ps1 | de8e804ac6ef56f7c26341847990d8e13d046ba4; unconditional C5_SIDECAR_BUILD_BLOCKED exit 2 |
| desktop/verify_inference_assets.py | ca74928616b07bd3e603713983b8f6a666536333; production verify raises C5_INFERENCE_PROVENANCE_BLOCKED, expected inventory absent |
| frontend/scripts/deny-intermediate-installer.mjs | d56e462d509d6a143315fd8fcb20e792cd6d735a; exit 2, installer freeze |
| qa/p4_research/n12_app_build.py | c765841675b8df1fa29d314cdd4e9bff002a5da0; debug isolated identifier, emptied resources, external Vite peer; cannot establish production equivalence |
| qa/p4_research/n12_app_lifetime.py | 9cbc182f4beaa02983cae2c5bf9eed4afa602823; existing external development lifecycle only |
| desktop/verify_packaged_engine.py | dc898364422cdef6a5ff7d24a09898b608f4972c; direct engine smoke only; prior D1 limits retained |

Exact [build-input policy](../contracts/build_input_policy_v1.json) blob 4199163f024864b4507c9f04133e7b08751bdefe: all seven source path blob/size identities and vendored tree 54514a2feed82db5a61e9c37e8d43f6fe99b7696 match live tree. Production lock definition backend/locks/windows-x64-cp311-production-build.txt c28770c27a8e4add9037c1aeab20044880c4eaef; npm lock 5ee5736f9672e117c981b97446376cfb907d27c6; Cargo lock f635ba1f8257266c242429e2b44ae94b039329b9. All four machine profiles remain BLOCKED. The tracked binaries/resources directories contain only four README files, not an executable/model/runtime kit; no assumption about untracked owner assets. C5 accepted development evidence is not production machine admission.

Use the existing C-D08/C-D09 allocation: first review exact use-specific interpreter/pip/wheel graph and rights, PyInstaller/hooks and frozen sidecar, node/npm and frontend outputs, Rust/MSVC/SDK/linker/redist/crates, independently expected runtime/server/DLL/model/notices, WebView2 as actually consumed. P8-only NSIS and offline installer payload/bundler distribution stay frozen; no change to production profile or bypass of its current guards. Any unpackaged release-mode build route must preserve production identifier, real resource resolution, policy, exact binary inventory and artifact isolation, and receive separate exact approval before build/acquisition. No such runnable admitted kit or route is established here. No replacement model selection, fitting, load or inference; universal model direction and R03 successor mapping remain separate.

Once admitted, reuse the original D1 witness matrix in one genuinely disposable Windows environment, with original source/fixtures intact. Ordered sequence: (1) prove fresh environment and exact artifact/production profile, no owner root and no developer override; (2) independently witness lease/UDF, duplicate launch refusal, engine ownership/cwd/temp and authenticated loopback, deny missing/wrong token and foreign origin; (3) exercise generated N12 import/Quality edit, stale refusal, Undo, zero experiments, immutable source and endpoint snapshots; (4) close refusal/cancel then consent, actual owned descendants/listener settlement and lease release, same binary reopen with state intact; (5) compare independently attributed filesystem/network interval and original protected endpoints. No model start in analytics-only journey. No external Vite/uvicorn, changed app identifier, forced exit counted as graceful, timeout treated as listener refusal, owner device, altered acceptance predicates or source modification simply to make a test pass.

**D1 disposition: BLOCKED BEFORE BUILD/LAUNCH.** Existing guard and input readiness are material dependencies; no executable candidate, no exact execution request. C5 pins remain closed in scoped evidence.

## D2: consolidated G2 evidence disposition

Keep [eleven-blocker closure decision](./P4_R02_5_G2_CONSOLIDATED_CLOSURE_DECISION_2026-11-24.md) and subsequent equivalent-evidence feasibility NO-GO (see [product-first directive](./PILOTODIN_PRODUCT_FIRST_IMPLEMENTATION_DIRECTIVE_CURRENT.md#5-authority-verification-and-stopping-rules)). Existing tools are usable only at their demonstrated scope. Do not restart G2.26, ObTrace/PSS experiments or generated controls merely to accumulate tests.

| Existing blockers | Required disposition |
| --- | --- |
| B01–B03 | Complete original process and child lifetime/hierarchy; exact handle/ETW witness plus Sysmon corroboration is candidate-only where timestamp semantics differ; no arbitrary tolerance or changed predicate |
| B04–B07 | Effective UDF and operation-time physical object/volume, exact request/completion and original issuing handle under current method; original handle acquisition and physical target are hard blockers, no foreign duplication, lexical/reopen equivalence or self-attestation |
| B08–B09 | Entire mutation stream, 125 network path gaps within 4,921 unresolved credits, all classes and unattributed/background work; no credit for 102 lexical candidates |
| B10–B11 | Same-capture independent loss/coverage, calibration, privacy, bounded redacted output, positive cleanup and distinct source-pinned permission; zero reported loss alone insufficient |

Prior #45342345634 remains BLOCKED: 23 prohibited operations, 4,921 unresolved, 125 network gaps, 102 lexical candidates, nine strict Sysmon exit mismatches, unverified UDF/child inventory. Earlier full N12 filesystem/network FAIL remain. Existing operation-level equivalent proposal has already been assessed without a credible complete witness; minifilter is an unproven candidate, not an approved driver or method. DEV-VM-01 is scoped C5 development policy, not transferable to D2. No method adopted or criterion amended. G2 may only pass with complete evidence even if fully attributed prohibited mutations remain for G3; G4 requires zero prohibited/unresolved under complete evidence. Preserve 74 historical original-data differences (unknown writer); endpoint match alone does not establish interval preservation.

**D2 disposition: BLOCKED on existing physical-file-object/handle and whole-stream evidence method.** No new collector, driver, injection, native test or evidence-method change is justified. If an independently supported equivalent method becomes available, bind its exact feasibility, full eleven outcomes, privacy/cleanup and separate owner method decision before implementation; separately approve any execution. Otherwise retain the formal blocked disposition rather than repeat failed routes.

## Finite next decision and preserved gates

Preparation is complete at the available source-review scope; both implementation/acceptance rows stay 0/2. Next useful route: park the current unworkable G2 proof route without waiving it and choose the already documented early E2/R06 independent readiness track, or provide a distinct supported D2 method plus the exact D1 input/admission plan. Do not request blind CI/native approval. E2/R06 preparation is not execution or evidence credit; fresh exact approvals govern any acquisition, physical model test or owner-device operation. Gate C still required for real prediction use. P4 official 14/20, source 15/17 (A5/5 B5/5 C5/5 D0/2), C5 8/8, R02.5 0/5, N12 0/2, G1 1/4, mutation preparation 3/4, G2 BLOCKED, G3/G4 PENDING. P5 unauthorised, installer frozen, release not certified. Original E/W acceptance unchanged.

No product/QA code, tests, locks, workflow, permissions, data, model, binary, network/acquisition, native or CI action taken. 137 workflow definitions left byte-identical; checked relevant production, native N12, frozen-engine, C5 and source workflow triggers/guards; documentation-only checkpoint uses skip-CI and no activation paths. Parent exact-head workflow query returned zero runs. Historical provider failure 46437622460 (terminal cap) and unresolved settlement 46427483652 retained. Unknown owner-local work and all detached references preserved. Post-publication exact tree/diff and head-associated run query required. The historical engineering ledger returned a blob identity but empty text via connector; relied on the controlling current directive and G2 decision, not invented ledger content.
