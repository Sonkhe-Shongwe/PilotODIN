# NI | Local-only development mode: adopted accountability scorecard

6 December 2026. Owner responded "okay lets do it" to the recommendation to adopt the weighted NI scorecard. Adopt the tracking method only. This is not approval of the final enforcement architecture, engineering resumption, Windows account/firewall changes, test execution, CI, acquisition, M2 replay or a substitute for physical offline acceptance. Parent 51fb30e7e239289d4eba4d5f7ede4fed5d6ac2cf; integrated product 67b1be95c0587851d4eceda8ee13146eac41eae0. P4 project-wide halt and exact issued M2 exception preserved.

## Objective and design boundary

Keep ordinary host connectivity (including ChatGPT) while PilotODIN can perform local deterministic work without external services. Distinguish application-controlled local-only functionality, independently evidenced OS-enforced isolation and original physically disconnected offline product acceptance. Research candidate: session network policy with cloud admission refusal before transport; restrictive frontend CSP compatible with loopback API and Vite WebSocket; independently verified scoped Windows enforcement only if exclusive process/user identity is feasible. Existing default browser opening, Python redirectors/reload children, shared Node executables, IPv4/IPv6, UDP, DNS and local proxies/relays, failure recovery and unrelated application access need explicit coverage. Dedicated user identity is a candidate, not an adopted implementation. No global firewall policy changes, security weakening, dependency acquisition, installer changes or modification of saved credentials/data. R0 additional expenditure target.

## Current earned position (7 December 2026)

NI-A 8/8, NI **66/100**, P4 official 14/20 and source 15/17. [A08 reconciliation](./PILOTODIN_NI_A_A08_CONNECTED_RESULT_2026-12-07.md) and [closure audit](./DOCUMENTATION_HEALTH_NI_A_CLOSURE_AUDIT_2026-12-07.md). NI-01 6/10, NI-02 15/15, NI-03 10/10, NI-04 0/25, NI-05 15/15, NI-06 10/15, NI-07 10/10. Remaining 34 points: NI-01 Windows feasibility/final architecture (4), NI-04 five enforcement criteria (25), NI-06 independent Windows verification (5). [NI-06 corrected terminal result](./PILOTODIN_NI_06_T2_R2_RESULT_47822867453.md). No duplicate credit or OS/physical/release qualification. The table below is historical; dated evidence reconciliations control earned points.

## Weighted checklist (100 points) — historical snapshot

| Package | Weight | Independently evidenced criteria (points) | Earned |
| --- | ---: | --- | ---: |
| NI-01 Research and architecture | 10 | Repository networking architecture reviewed (2); isolation methods evaluated (2); risks/failure conditions identified (2); Windows isolation feasibility established (2); final architecture adopted (2) | 6 |
| NI-02 Backend network enforcement | 15 | Runtime local-only policy (5); cloud transport/provider guards (5); backend regression and refusal tests (5) | 15 |
| NI-03 Frontend network protection | 10 | Restrictive CSP (4); local API/WebSocket compatibility (3); external resource refusal tests (3) | 7 |
| NI-04 Windows network isolation | 25 | Exclusive process/user identity (5); scoped IPv4/IPv6 enforcement (5); DNS/UDP/proxy boundaries (5); unaffected host connectivity (5); independent OS enforcement evidence (5) | 0 |
| NI-05 Launcher and lifecycle | 15 | Integrated local-only launch option (5); safe shutdown/interruption recovery (5); repeatable startup without stale restrictions (5) | 0 |
| NI-06 Independent verification | 15 | Automated engineering regression (5); negative and failure-condition tests (5); Windows enforcement verification (5) | 0 |
| NI-07 Functional acceptance | 10 | Complete M2-style analytical journey (5); report exports, settlement and evidence reconciliation (5) | 0 |
| Total | 100 | 24 individual criteria | 28 |

Initial adoption snapshot: research 6/10 provisional, NI 0/100. Current read-only evidence reconciliation below earns 6/100 research-only points, NI-01 6/10. Source implementation, automated verification, Windows functional verification, integration and acceptance remain 0%; delta +6 research points. Scorecard adoption is not final architecture adoption. No points for merely drafting or implementing unverified code; record specified, implemented, executed, verified, integrated and accepted separately. Award each criterion only for evidence at its named scope, record exact source/evidence and limitations, do not count the same result twice as independent verification. Reassess invalidated points. NI-04 enforcement evidence concerns the enforcement primitive; NI-06 concerns independent integrated and failure-path verification. NI-07 is a separate product journey, not formal P4 credit. Report previous/current score, delta, evidence, failures, next dependency. Do not convert estimated effort into earned progress or make NI percentages arbitrary product release gates.

## Evidence and next dependency

**Historical adoption snapshot, not current routing or authority.** The M2 issued/not-observed statement below was superseded by the subsequent recorded owner-reported non-execution and disarm. See [M2 unused binding reconciliation](#m2-unused-binding-reconciled-and-disarmed-6-december-2026) and live state. No old command may be replayed.

Retained read-only source reviewed at parent: tools/live_dev.py 50cc7f06548b45a5f4bcccae68e2b898da519fc3, tools/run_live_backend.ps1 7f730fdba29d8d4d561042c270fe596903a36268, tools/run_live_frontend.ps1 4d71fdbfa7a67a423864647c14a9493856250984, frontend/vite.config.ts b1f05902d4c7f35f1138e45875d4173b97bb3ac8, backend/ai_provider.py 9620f682eb1a590514a9b847eaf5738e293c5787. Prior user-provided research handoff is discussion evidence, not independent Windows enforcement or a source change. No actual Windows isolation, user identity, privileges, resource cost or shared-process exclusivity has been established. No new test performed.

M2 operation PILOTODIN-M2-MANUAL-OFFLINE-20261206, run e8066bc1349f41d3a0c7f192b5a642e8 remains ISSUED, not observed; [exact binding](./PILOTODIN_M2_OFFLINE_EXECUTION_BINDING_2026-12-06.md) unchanged. No local preparation/activation receipt supplied in this continuation; neither assume unstarted nor replay. Do not activate the old command: this documentary checkpoint changes HEAD, invalidating its old literal online guard. Previously staged offline material may still exist; preserve and do not invoke it pending reconciliation. Reconcile actual staging/activation status and any receipt before rebind, alternate witness or engineering resumption. Research final Windows method feasibility using proportionate existing evidence; prefer application controls first if subsequently authorised, OS enforcement only after a safe exclusive identity is established. No scope expansion or new operation grant by scorecard adoption.

P4 source 15/17, official 14/20, C5 8/8, all six gaps, installer freeze and release uncertified unchanged. Preserve 95 detached candidate records and unknown owner-local work. No new source, workflow, dependency, model, test, installer or owner-device changes. Documentation-only checkpoint with [skip ci]; five relevant workflow definitions inspected (four manual, including disarmed C5, and Build E branch-specific push/PR plus manual); preceding HEAD zero observed push runs. No dispatch or paid resource requested; billing not independently verified. Full Node repository validator not executed.


## NI-01 evidence reconciliation and finite feasibility review (6 December 2026)

Parent ab334c6c11160fb706514077e4baca168de5b743. Owner "next" continues read-only NI research under recorded scope, not engineering or OS activation. Reconcile the first three research criteria: 2 points for source review (five exact live launch/transport blobs listed above re-read); 2 for supported isolation method comparison; 2 for risk/failure conditions tied to existing source and historical network evidence. NI-01.4 remains OPEN: documented Windows capabilities are not device-specific feasibility. NI-01.5 remains OPEN: no final architecture adopted. No source/test/functional/acceptance points. P4 unchanged.

Primary references reviewed:
- Microsoft WFP ALE application/user identity: https://learn.microsoft.com/en-us/windows/win32/fwp/application-layer-enforcement--ale-
- NetSecurity LocalUser, Program, RemoteAddress, Protocol, Direction and Action parameters: https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallrule
- Rule precedence and process identity tagging: https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/rules
- Python venv Windows redirectors: https://docs.python.org/3.11/library/venv.html
- Alternate user executable/directory access and profile/environment requirements: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createprocesswithlogonw
- DNS client service resolution: https://learn.microsoft.com/en-us/windows-server/networking/dns/queries-lookups
- AppContainer capability/launch and loopback complexity: https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer ; https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/troubleshooting-uwp-firewall

Documented SID-based filtering is a candidate, not demonstrated policy enforcement across all processes and delegated DNS. Current live launcher opens default browser and creates two service consoles; Uvicorn reload, venv redirectors and npm/node complicate path exclusivity. Existing workspace boundary (backend/workspace_boundary.py 8a2eacbf262fb2346e96c66b68e80dd035221870) requires actual directory identity and exclusive writer lease; do not grant alternate identity broad access to owner's home or copy private settings/credentials. No new account, shared executable rule, runtime duplicate, AppContainer exemption or global firewall policy change. AppContainer and custom WFP deferred; VM disproportionate to retained memory baseline. Existing native test receipt qa/p4_research/N12_APP_JOURNEY_RESULT_44838416004.md blob 82ae38bd899ded41a367137174250d7626b2d6ed: network FAIL, four non-loopback WebView events (three UDP, one TCP; DNS and HTTPS), four unexpected loopbacks; one UDP/443 unattributed; no service-host exception. Existing qa/p4_research/n12_egress.py 8f629d7f1c3125eac71a2956ae9db7496e126158 re-read: scoped PersistentStore rule/ActiveStore validation, ordinary finally cleanup, IPv4 TCP denial code 10013. Not full child lifetime, delegated DNS, IPv6/UDP, unexpected local relay or forced termination proof. Prior R02.6 review dated 3 December remains no-go/held; no replay.

Recommended delivery grouping (proposal only, does not alter weights): NI-A application-level local-only mode first (NI-02, NI-03 and relevant NI-05 launcher interface), NI-B independently enforced Windows isolation (NI-04 and remaining lifecycle/NI-06), NI-C functional demonstration (NI-07). NI-A must refuse cloud before transport even with previously stored consent, preserve normal mode/settings and existing auth/workspace controls, permit only required local browser assets/API/HMR and report application-controlled status, not OS isolation. NI-B requires dedicated/exclusive identity, effective policy across profiles, baseline positive and independently attributed negative controls for IPv4/IPv6/TCP/UDP/DNS/QUIC, local relay and child process coverage, host connectivity, interruption and owned-rule cleanup; do not install or test until scope and authority are established. No substitute for physically disconnected E/W/P4 acceptance. No further speculative comparison loop: unresolved device feasibility needs an exact safe, authorised, bounded Windows witness; prefer NI-A once authorised and M2 reconciled, without depending on that witness. NI-01.4 and NI-01.5 are not awarded. Retain M2 ISSUED not observed; no receipt supplied, no activation or replay, old HEAD guard remains invalid. No engineering resumption or solicitation of system changes. This is research and documentation only. No paid resources requested, billing uninspected; no full validator execution or Windows testing.


## Adopted NI-A application-level implementation contract (6 December 2026)

Owner: "i approve next" directly in response to the proposal to consolidate and adopt NI-A. Approve this application-level architecture and contract; not final NI-B enforcement architecture, execution, candidate preparation, Windows changes or general lifting of halt. Parent 91a302af8cfc36661a6d8432d55b81e3cf80e044. Product 67b1be95c0587851d4eceda8ee13146eac41eae0 remains unchanged. M2 outcome still unknown to agent; reconcile before any implementation/rebinding. NI-A is one coherent delivery objective: ordinary connected Live Dev can run a deterministic investigation and reports with explicit application-controlled network restrictions, while normal browser connectivity and standard-mode consent controls remain unaffected.

### Required behaviour

- Launch option: explicit opt-in `--local-only` (interface target), propagated by the paired launcher as a validated server-owned session value `PILOTODIN_NETWORK_MODE=local-only` to both owned children. No runtime mode toggle, no persisted mode or consent edits. Standard invocation remains standard and preserves existing authentication, dependency/offline npm checks, loopback origin/port, workspace lease and resource boundaries. Unknown/malformed or mismatched explicit mode fails closed before serving; an untrusted browser flag/header cannot enable or bypass the policy. No automatic fallback to standard mode. No OS network changes or extra dependencies.
- Backend: central admission refusal before project prompt construction, credential lookup, worker scheduling, DNS/transport creation or socket operations. All existing provider insight and test-connection paths use the same policy; defense-in-depth at actual transport entry and permit validation; direct internal bypass attempts refuse too. Passive status must never launch probes or imply cached cloud connectivity is available in this session. Return an explicit local-only reason, not busy, failed-provider or fake success. Preserve prior saved settings/keys, existing normal-mode consent checks and generation revocation semantics. Existing deterministic analytics, quality approval invariants and report exports remain usable; no model generation or provider test transmission in this witness. Local model/IPC policy not expanded.
- Frontend: enforce CSP HTTP response header in the real paired Vite serving composition; not just a meta tag or report-only policy. Deny external script, style, font, image, frame, fetch, WebSocket, form and object destinations. Permit actual same-origin assets and required local HMR WebSocket at the exact admitted origin/port; use only narrowly justified inline/style/blob/data allowances for existing React/Vite and report/chart rendering, never general https/http/ws wildcards, arbitrary loopback ports or unsafe-eval as a shortcut. Test actual current assets before adopting precise directives. Restrict base and framing; preserve the existing server-side capability and proxy checks, never expose capability to browser JS. CSP does not control browser background networking, top-level navigation or all native traffic; no OS isolation claim. Do not change intercepted/hosted/native/production profiles as collateral.
- User status: distinguish "Application local-only mode (OS isolation not verified)" from normal mode and future OS-isolated status. Both child readiness/policy identities must agree before READY; a readiness failure must not be advertised as a restricted session. Avoid broad browser profile automation. Ordinary default browser may remain connected, including ChatGPT. Do not claim zero egress.
- Lifecycle: reuse existing launcher and dependency graph, no new service, installer, account, firewall or model. Preserve unknown processes and local work. Failed startup stops new activity, records actual owned-child status and offers bounded recovery; do not kill unknown processes. Closing owned consoles normally, confirming ports/lease before another ordinary launch, and no persistent network rules are required; absence of a listener alone is not proof all children exited. Repeatable routine launch requires a separately adopted execution policy; no replay of consumed/unreconciled M2.

### Exact source seams and review evidence

At parent, read tools/live_dev.py 50cc7f06548b45a5f4bcccae68e2b898da519fc3 (no current mode argument; shared child env; normal readiness and default browser); Start_PilotODIN_Live_Dev.bat 493fca35937df989a40b4a4cc65a6c2899202ff3 (does not currently pass arguments); tools/run_live_backend.ps1 and tools/run_live_frontend.ps1 pins above; backend/ai_provider.py 9620f682eb1a590514a9b847eaf5738e293c5787 (owned_cloud_insight, owned_test_connection, _cloud_admission, _CloudPermit, _call_provider and passive provider status); backend/main.py 4b649a8a42a76485034aaf5f252f3c0dc839e9e7 (settings, health and provider API routes); backend/server_entry.py b8d29fdb642ea19b43b91d25daf71318390bfc05 (owned factory); frontend/vite.config.ts b1f05902d4c7f35f1138e45875d4173b97bb3ac8 and frontend/scripts/live-dev-api-proxy.mjs 46de167dd858016319f87d29d03aa652452c0b8b (paired-only middleware, distinct fixtures); frontend/index.html a2b7094a7a0f7e7f4e014d23923a436bf2fcbd42 and frontend/package.json f221df76e7d1093f628bb0acd8c31153b4a66564. Map tests to existing relevant provider/serving regression suite; exact changed-file list and test inventory to be verified at candidate preparation, not presumed here. UI wiring may need narrow additional source paths; no unrelated refactor. All source observations are read-only.

### Independent acceptance contract for NI-A (not executed)

| ID | Stimulus | Required independent result |
| --- | --- | --- |
| A01 | Standard launch and explicit local-only launch config; invalid/mismatched mode | Both valid profiles preserve ownership/auth; invalid mode refused; no silent standard downgrade |
| A02 | Stored cloud consent enabled, all supported providers, explicit insight and connection test | Deterministic fallback or explicit policy refusal; zero prompt preparation, credential lookups, worker/open/DNS calls on restricted paths, unchanged settings |
| A03 | Direct transport/permit bypass attempt and concurrent consent generation edge | Refused before external transport; no extra slot or worker, normal consent/revoke tests still pass |
| A04 | Passive health/settings/status, cached connected provider | Session policy accurately reported, zero probes, no key disclosure or settings mutation |
| A05 | Actual paired Vite HTML/JS/API/HMR requests with CSP | Enforced header, authorized API and HMR working, forbidden external resource/connect/form/frame controls evidenced with browser-side refusal, not a timeout; no capability exposed |
| A06 | Bad origin, invalid capability, untrusted header, existing intercepted/hosted fixture | Existing auth/fixture contracts unchanged; no browser-controlled mode bypass |
| A07 | Synthetic logistics fixture with 10 rows, 4 fields, 2 missing values, 5 Delivered, 8 labelled | Four verified steps, 50% all rows, 62.5% labelled, version 0, ready for review; revision 1 HTML/PDF matching content; preserve all other projects |
| A08 | Startup policy mismatch or owned-service failure; normal shutdown; subsequent permitted launch | No misleading READY, no unsafe cleanup/unknown process termination; actual owned settlement and fresh checks; no stale persistent network restrictions |

A01-A06 targeted synthetic source/integration checks; use existing dependency-reviewed workflows only when separately admissible under verified R0 controls, no hosted substitution for owner graphical witness A07/A08. Negative frontend probes use harmless synthetic targets/interception with no real data or credential transmission; distinguish CSP enforcement from DNS/server failure. A07/A08 use an independently authorised connected application-local-only witness, not the old physical M2 binding. NI-02 and NI-03 each award only their actual named checks, NI-05 launcher criterion only when integrated and verified, NI-06 integrated/negative criteria only for distinct evidence and no Windows enforcement credit until NI-B. No new official points at specification adoption, NI-A adopted but whole NI architecture incomplete (NI-01.4/5 open); score 6/100, source/test/functional 0. No formal P4 credit. NI-B not required to prepare NI-A after applicable resumption; final NI completion still requires NI-B and full original gates.

### Routing and stop condition

No further standalone architecture research required for NI-A. Immediate outstanding fact is whether M2 online staging and/or offline activation occurred; preserve any receipts and existing files, never run the stale binding. Once actual status is reconciled, use exact scoped owner authority before source preparation/execution, consolidate candidate and targeted verification under contract-first/terminal-first/cloud-first rules, then checkpoint; no speculative testing or automatic approval solicitation. No change to existing issued M2, restricted grants, pending lists, detached custody, product/source/official scores or phase. Documentation-only; [skip ci], unchanged workflow bytes from prior verified parent, no dispatch, no paid resources requested (billing uninspected). Full validator and product/runtime tests not executed.


## M2 unused binding reconciled and disarmed (6 December 2026)

Owner was asked whether either the previous M2 online preparation or offline activation command had been executed, or whether the session moved directly into research. Owner replied: "no i havent". Treat both commands as owner-reported not executed, not an independent device inspection. Parent bb3f5c66cbf74b21878debcbbd38b810a06c4510, state blob 72a3307e88dbdd79ba0df561695c3ade6886143c; exact issued operation PILOTODIN-M2-MANUAL-OFFLINE-20261206, run e8066bc1349f41d3a0c7f192b5a642e8, original binding blob 693654f4df2621d8f01699a889353463247fc064. Reconcile as OWNER_REPORTED_NOT_EXECUTED_DISARMED; remove only the matching M2 grant from active authority and retire it without replay. Count the retired grant in the combined consumed/disarmed counter; no claim it was executed. Retain all original source, guide, fixture, binding, M1 evidence, exact historical operation and approval in immutable parent state, and preserve owner-local files. No cleanup or device inspection needed for this reported non-execution. Repository disarm is not a guarantee that stale local clones cannot run historic scripts; do not invoke either old command. No physical offline witness or new acceptance credit. No change to R02.6 or NI-B.

NI-A contract adopted; the M2 reconciliation dependency is now resolved at owner-report scope. Next objective is one consolidated NI-A source candidate covering backend policy, frontend CSP and paired launcher integration, only under explicit scoped engineering resumption. This factual reply does not itself grant resumption, product launch, CI, integration, firewall/account changes, model use, installation or alternate witness. Existing project-wide engineering halt remains, with the unused M2 exception removed. No further M2 diagnostics or replay. NI research 6/10; NI overall 6/100; source/test/functional 0; P4 15/17 source, 14/20 official; all original gates unchanged. Documentation-only [skip ci], no workflow edit or dispatch, no paid resources requested; billing and full validator unverified.


## NI-A authorised source candidate and partial synthetic verification (6 December 2026)

Owner explicit scoped resumption: "I authorise consolidated NI-A source implementation and targeted synthetic verification at R0, within the adopted contract. All unrelated engineering holds remain in force." Scope: one detached application-level source candidate and targeted inert synthetic checks, no ordinary product or model launch, CI, acquisition, Windows firewall/account/OS policy changes, promotion, phase advance or physical acceptance. Parent 8ea6d3c7e35cabfd0a6d49f945683fc4f8d022ed; product 67b1be95c0587851d4eceda8ee13146eac41eae0. M2 non-execution reconciled and disarmed in parent; no replay. Source candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f, exact single commit over parent, 12 changed paths, no dependencies/workflows changed. Intermediate review commit c705a9fb0b2e7cbd569d96525c81fe0d480397db, tree bf4fc27cf42be22cd0b07788d2bc9a71c3405462 retained as superseded, not a second delivery or candidate to execute. Two initial strict edit-anchor/inspection stops occurred before Git object creation (ambiguous import anchor and missing os import); corrected without changing baseline. Final review added early authenticated HTTP refusal before project context preparation and settings mutation; neither version promoted.

| Exact changed path | Candidate blob |
| --- | --- |
| Start_PilotODIN_Live_Dev.bat | 26b270cd27c80c11156f5c03ee612356858ff271 |
| backend/ai_provider.py | 675aae5f5358081efaa513a5fac23d7f5b074900 |
| backend/main.py | ffc9f5ed8b852952ecb8c1520c6a233fd7bdcdda |
| backend/network_policy.py | fa0503b21a004b4b998cd7487b2180ba6f2cc3e9 |
| backend/server_entry.py | ce4e53763b8b39fb89aaeae2dce25977591f32a3 |
| frontend/scripts/local-only-policy.mjs | dc0f71202a259708971f46013cde4595580076f7 |
| frontend/src/AIWorkspace.tsx | eb03e24593dedc0ff498ee8aedb85346b00d2947 |
| frontend/tests/ni-local-only-policy.test.mjs | 70f5a7eb1ff69b618caabbb9ff84ca5443af39ba |
| frontend/vite.config.ts | 616226dc37d6c372e13e8f50b39006221cd28a36 |
| tests/test_ni_local_only.py | e7c59334e5e3633d1b35c9d2f598973ca2d9c837 |
| tests/test_ni_network_mode.py | 58e8b4d45afd25460dd37b80a709c857aa2f8a73 |
| tools/live_dev.py | 2122f4669f09522077944799f7a2cdb5b9453301 |

Source candidate: explicit --local-only paired launcher, inherited-mode conflict rejection, immutable process policy, cloud admission/consent/worker/transport/HTTPS checks, provider status policy-blocked, credential/settings read-only in restricted session with no secret read for passive policy status, named cloud HTTP requests refused before project context, verified local-only status and CSP header witness required before launcher READY. CSP limited to same-origin assets and exact local HMR, no external connect/script/form/frame destination; inline styles for React/Vite and data/blob images for local charts; same-origin sandboxed srcdoc report preview must still be verified in actual browser. Existing standard mode and trust checks retained in source; no runtime claim. Launcher reports started console PIDs on failure rather than killing unrelated processes; full child settlement and no-serving mismatch guarantees not proven. User status appears in launcher and AI settings. No local model policy expansion; deterministic witness must explicitly use no inference. Application restriction only, not browser-process or OS isolation.

### Actual verification

Scratch Linux environment, no repository network access, no installations, no external or provider traffic, no product launch. Exact candidate module/test copies manually transferred from connector output and verified with git hash-object before execution. Python launcher copy initially mismatched a punctuation character; corrected and hash matched before test. Container could not resolve raw.githubusercontent.com, so full candidate application dependency graph was unavailable there.

- `python -m pytest -q -p no:cacheprovider tests/test_ni_network_mode.py`: 17 passed, 0 failed. Python source pins backend/network_policy.py fa0503b21a004b4b998cd7487b2180ba6f2cc3e9; tools/live_dev.py 2122f4669f09522077944799f7a2cdb5b9453301; tests/test_ni_network_mode.py 58e8b4d45afd25460dd37b80a709c857aa2f8a73. Mode parser, conflict/invalid profile and mocked HTTP readiness only; no real sockets or subprocesses.
- `node --test frontend/tests/ni-local-only-policy.test.mjs`: 9 passed, 0 failed. Exact pins frontend/scripts/local-only-policy.mjs dc0f71202a259708971f46013cde4595580076f7 and frontend/tests/ni-local-only-policy.test.mjs 70f5a7eb1ff69b618caabbb9ff84ca5443af39ba. Header generation, explicit mode and invalid trust checks only, not Vite/browser runtime.
- Total 26/26 executed targeted pure tests passed. These five exact blobs are unchanged between intermediate and final candidate. Added provider/HTTP tests in tests/test_ni_local_only.py e7c59334e5e3633d1b35c9d2f598973ca2d9c837 not executed; existing cloud consent/settings, full owned-serving and frontend regression not executed; no compile claim for entire source. No real browser CSP negative controls, HMR/API or report preview proof, no Windows process settlement. No CI dispatch or paid resource requested; billing uninspected. Full continuation validator not run.

A01 partially verified by pure config and mocked readiness tests; actual paired serving and mismatch enforcement still unverified. A02/A03/A04 implemented, provider and HTTP regression pending; A05 partially verified at header generation only; A06 existing trust source preserved, actual regression pending; A07/A08 pending separate functional witness and lifecycle evidence. No full A01-A08 scenario earned; no full NI-02/03/05 or NI-06 criteria credited from limited tests alone, as adopted. NI overall 6/100 research-only unchanged; NI-01 6/10, 0/8 complete NI-A scenarios, source candidate exists but not integrated. P4 source 15/17 and official 14/20 unchanged. No NI-B or Windows isolation credit.

Next: complete exact-candidate targeted synthetic provider/HTTP and normal-mode regressions using retained reviewed inputs at R0, and paired Vite/browser synthetic evidence where admissible. No additional source/verification approval needed within this owner grant, but exact local test handoff or CI authority/cost controls remain distinct. Full graph unavailable in this scratch container; prefer retained no-install environment with exact candidate checkout/source pins and isolated synthetic workspace, no ordinary launch or live data. Preserve unknown local work and 95 preceding detached candidates plus both current source snapshots; do not promote or replay M2. Documentation-only expected-HEAD checkpoint, [skip ci]; no workflow activation marker or edit.


## NI-A backend synthetic regression binding A (6 December 2026)

Owner "next" continues the existing explicit NI-A source implementation/targeted synthetic verification grant recorded above. One owner-invoked, no-install, synthetic backend/HTTP verification operation NI-A-SYNTHETIC-20261206-A; exact parent 9d65281d1827bd348715212b6ff2259ffc09e685, candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f. No CI dispatch, acquisition, real provider/model transmission, ordinary product launch, promotion, firewall/account/OS policy changes, M2 replay, acceptance or unrelated engineering. This is an issued handoff, not a test result. Prior E retained CPython 3.11 x64 C5 environment is historical owner-reported evidence, not current admission. Scratch container still cannot resolve GitHub/raw host; no full source graph or retained exact dependency environment there.

Reuse the retained M1 raw Git blob runner design (tools/m1_scoped_source_regression.py b8b1ec68fadfb6ccfd1389e8871946c3b4689927); leave M1/M2 tools, markers, receipts and grants untouched. NI-specific script tools/ni_a_scoped_source_regression.py blob 38000bbfccce2a6d42d1290f5fb18f087624f66a. Bootstrap uses verified local origin/branch/clean checkout, observed exact issued remote HEAD, fetch + verified fast-forward only, raw script Git object hash check and execution from exact bytes. Runner independently reserves exclusive new TEMP/PilotODIN-NI-A-SYNTHETIC-20261206-A directory, verifies current remote/local HEAD, binding and exact candidate tree; extracts 292 regular raw Git blobs under backend/tests plus tools/live_dev.py, 3,770,550 bytes; verifies each object, no checkout of detached candidate into owner workspace. Lock backend/locks/windows-x64-cp311-source-test.txt 92303177614bf0fa659c51814298e293c4a9edf9; no-install retained C5 dependency metadata equality, pip check and Python compile. Disposable TEMP/profile/APPDATA/PILOTODIN_HOME; no ambient provider tokens, user plugins or original data. Inert Python audit guard refuses non-loopback connection/resolution and child process creation in test process (not a native/OS firewall, does not prove all possible native traffic). Test suite:

- tests/test_ni_local_only.py
- Supplementary generated tests/test_ni_guarded_http_witness.py, exact contents bound by runner blob, outside 292 candidate files; real RequestGuard + in-process TestClient for legacy/owned composition, unauthenticated 401, authenticated policy refusal before project/context/mutation, status and provider checks; no socket-bound service.
- tests/test_c4_cloud_intent.py, tests/test_c4_ai_settings.py, tests/test_c4_settings_http.py, tests/test_c1_product_integration.py.

Stop at first failure, no automatic replay. On timeout/interruption/missing receipt classify UNKNOWN, preserve scratch and reconcile. Native exit 0 and all tests passed without skips required; receipt.json, pip-check.log and pytest.log retained; no personal paths/credentials pasted in chat. Source verification is not browser/OS proof. Previous 26/26 pure tests and 6/100 research score unchanged; no new score prior to terminal evidence. Actual Vite/HMR/browser CSP and report preview, ordinary graphical investigation and settlement remain unexecuted. The new runner is static-reviewed from the retained script and exact candidate inputs; full runner syntax/runtime not independently exercised on owner Windows. Prior HEAD has zero observed push-associated runs; unchanged 146 workflow definitions, no activation marker, skip-ci checkpoint. No additional paid resources requested, billing not verified; no full state validator run. No broad resumption. 


## NI-A backend synthetic regression A reconciled PASS (6 December 2026)

Owner returned the following exact terminal runner receipt. Outer PowerShell EXIT_CODE line was not separately supplied; receipt reports terminal PASS and native pytest exit 0. Record as owner-reported scoped synthetic PASS, not independently observed Windows execution. No replay to recover the omitted outer line. Original binding preserved at bebc6eda26a19253c522941d9034a7f882df0964; runner 38000bbfccce2a6d42d1290f5fb18f087624f66a.

```json
{
  "operation": "NI-A-SYNTHETIC-20261206-A",
  "head": "bebc6eda26a19253c522941d9034a7f882df0964",
  "candidate": "65b1893a920e9e4dd4db4bfea82aaa073606f326",
  "status": "NI_BACKEND_SYNTHETIC_PASS",
  "stage": "FOCUSED_PYTEST",
  "acceptance_credit": 0,
  "source_expected_bytes": 3770550,
  "source_files_verified": 292,
  "lock_entries": 49,
  "lock_matches": 49,
  "mismatch_names": [],
  "extra_names": [],
  "pip_check_exit": 0,
  "compiled": 281,
  "supplemental_test_blob": "11ab8f0e8b25df75568a94c51273da3c840eda36",
  "test_exit": 0,
  "test_summary": [
    "260 passed in 24.50s"
  ],
  "failed_test": []
}
```

Independent read-only reconciliation: issued HEAD, operation and candidate match. Candidate tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f complete recursive inventory: 292 admitted regular blobs, 3,770,550 bytes, 281 Python files, exact lock blob 92303177614bf0fa659c51814298e293c4a9edf9. Extracted supplementary witness literal from exact runner, independently recomputed Git SHA-1 (self-test abc passed): 11ab8f0e8b25df75568a94c51273da3c840eda36, 2,388 ASCII bytes, matches receipt. Owner reports 49/49 installed version metadata matches, no extras, pip check 0, 281 compiled, 260 passed in 24.50s, no failures/skips. Prior 17 Python mocked/parser + 9 Node pure tests remain distinct: cumulative 286 successful executions, not 286 unique product tests. No claim of installed-byte provenance, independent device inspection, continuous egress monitoring, physical/offline acceptance or actual paired browser serving. Attempt A terminal and retired; keep all receipts/logs and marker, no replay.

### Earned NI delivery delta

NI-02 cloud transport/provider guards (5/5): candidate direct provider/worker transport refusal and all named-provider admission/consent tests passed under restricted fixture; credential/prompt/worker/opener sentinels and source-reviewed permit/HTTPS checks support the scoped backend guard criterion. NI-02 backend regression/refusal tests (5/5): 260/260 focused suite incl guarded ASGI legacy/owned unauthenticated 401 and authenticated 403, read-only settings/keys, passive status, normal consent/auth/credential/product regression. No double counting these tests for NI-06. NI-02 runtime local-only policy (0/5) still needs actual paired worker immutable-mode capture and mismatch/refusal evidence (in-process fixture monkeypatches SESSION_MODE). A02 and A04 complete at synthetic scope. A03 partial: direct transport/worker and normal revision regression passed, direct restricted permit check not separately exercised. A01 partial, A05 partial, A06 backend authentication passed but frontend origin/capability/fixture regression pending; A07/A08 not run. Complete NI-A scenarios 2/8. NI-01 6/10, NI-02 10/15, other packages 0; previous overall 6/100, current 16/100, delta +10. This is the NI workstream's verified candidate-level scoped score; no integration or formal P4 credit. NI-03 header unit tests alone not sufficient for actual CSP enforcement. P4 15/17 source, 14/20 official, C5 and release/installer unchanged.

Next coherent objective: prepare the bounded, no-install paired Vite/browser synthetic verification using retained reviewed frontend dependencies/browser inputs, exact candidate source and a disposable workspace. Include actual immutable session readiness/mismatch checks and a direct restricted permit negative check where feasible, actual CSP negative browser evidence (not DNS failure), local API/HMR/report preview, existing auth/fixture compatibility. No ordinary product launch, CI activation, acquisition or promotion; no additional source/synthetic verification approval required inside existing scope. If retained frontend/browser inputs unavailable, stop at exact missing prerequisite, no install or substitution. NI-B, physical witness and other holds remain. Documentation-only reconciliation, previous issued HEAD zero observed push-associated runs, unchanged workflows, [skip ci], no paid resources requested (billing uninspected); full state validator not run.


## NI-A paired non-browser synthetic verification binding B (6 December 2026)

Owner "next" continues the recorded NI-A scoped source and targeted synthetic authority. Parent 3f4bc992c076273811a339656f2ccb0f7256432d, unchanged source candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f. A terminal PASS retained, no replay. Material browser prerequisite evidence recovered: docs/P4_IPD_2_LOCAL_INVENTORY_RESULT_2026-12-05.md 11dde96ed37ba63e76e78cf2edd7d72ea5471217; docs/P4_IPD_2_CACHE_PREPARATION_RESULT_2026-12-05.md a523bfdf06354eb7e022b11a7b81ac371618ca42 (30 packages staged, 4334 files, 122453052 bytes); docs/P4_IPD_2_EXPLICIT_PROFILE_R3_RESULT_2026-12-05.md 4c3575fa6cc494231622c767294cfe7b7f325806 (installed Chrome profile debugging refused); docs/P4_IPD_2_CFT_ACQUISITION_RESULT_2026-12-05.md 013ba68413664f537282b95653d81ab5f8dbe0d3 (CfT cached trust refused). Both historical browser execution routes remain parked; no reactivation, browser acquisition, trust/security changes or unsupported substitute. Browser CSP refusal, actual browser WebSocket/HMR and report preview remain open. Reuse only the independently rechecked retained package graph as ordinary NI synthetic dependency input; preserve historical IPD2 grants, workspaces, receipts and artifacts.

Issue one owner-local operation NI-A-PAIRED-SYNTHETIC-20261206-B, runner tools/ni_a_paired_synthetic.py blob 84ff1dc62cbf3d771693cd392beab6096c6d8cbb. It derives raw source extraction, cache admission and process Job containment/settlement helpers from qa/ipd2/local_graphical_r3_execute.py 420bc82b3812e2da243e73ad512492e9b8c93f51, not the historical activation. Bootstrap exact origin/branch/clean checkout, observed issued HEAD, fetch and fast-forward only, raw script Git hash. Runner verifies live binding, uses exclusive attempt directory, exact candidate tree, 343 regular source blobs in backend/frontend except src-tauri plus tools/live_dev.py, 3,188,127 source bytes; rechecks retained manifest SHA256 e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a and each of 4334 file hashes against exact lock 5ee5736f9672e117c981b97446376cfb907d27c6, copies admitted bytes into new disposable source; no install, package-manager writes or modification of old cache. Exact retained Python and Node executable SHA256 from historical inventory, 49-package Python lock 92303177614bf0fa659c51814298e293c4a9edf9 and pip check. Not independent installed Python byte provenance. Run TypeScript check, three existing frontend source suites (ni-local-only-policy, desktop-ai-boundaries, saved-report-html-preview). Real Vite createServer with actual candidate config and real ordinary owned factory in disposable synthetic workspace only, no ordinary launcher or graphical application/user data. Test standard then local-only pair, immutable capture, same-process changed-mode factory refusal, invalid Vite config refusal, direct restricted permit negative, matched and wrong expected-mode readiness using exact launcher helper, header equality and local served assets/API, named-provider policy refusal, 401/403 missing/invalid origin/credential controls, intercepted fixture no mode/CSP and deny unhandled API. Python audit guard nonloopback refusal and inert model/provider seams; no OS isolation claim. No real browser or WebSocket handshake; Vite client asset/CSP declaration is not HMR connectivity proof. Normal owned stdin stop, process exit/Job descendant settlement and port availability checks; never terminate unknown processes. First failure/timeout/unknown retained, no replay. Runner statically reviewed only, not compiled or executed on owner machine; local command-failure.log and per-service logs retained, share only bounded non-private receipt. Expected result NI_PAIRED_SYNTHETIC_PASS plus outer native exit 0, checks and settlement; no source integration/acceptance. All unrelated holds remain; no CI dispatch, additional paid resources, OS/firewall changes or new dependency acquisition. Billing and full validator unverified. Prior HEAD no observed push runs, workflows unchanged, skip-ci.

Current NI 16/100, NI-02 10/15, complete A scenarios 2/8; no credit for prepared operation. If PASS, assess exact earned criteria individually; browser-dependent checks remain unawarded. Stop if retained inputs unavailable or job/port ownership fails. Browser admission requires distinct viable evidence/authority, not retry of failed historical route. P4 source 15/17 and official 14/20 unchanged.


## NI-A paired attempt B terminal STOP and corrected attempt C binding (6 December 2026)

Exact owner-returned receipt:
```json
{
  "operation": "NI-A-PAIRED-SYNTHETIC-20261206-B",
  "head": "60d79475341bed7f4923ce17ef10edb8eb5eccb4",
  "candidate": "65b1893a920e9e4dd4db4bfea82aaa073606f326",
  "status": "STOP",
  "stage": "STATIC",
  "acceptance_credit": 0,
  "checks": [
    "TYPESCRIPT"
  ],
  "source_files_verified": 343,
  "source_expected_bytes": 3188127,
  "cache_manifest_sha256": "e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a",
  "cache_files_verified": 4334,
  "cache_bytes_verified": 122453052,
  "lock_matches": 49,
  "reason": "NODE_TEST_SUMMARY"
}
```
Reconcile B as owner-reported terminal STOP, consumed for retry purposes, never replay. Outer PowerShell exit line omitted; no claim of independently observed Windows execution. Historical issued HEAD 60d79475341bed7f4923ce17ef10edb8eb5eccb4, runner 84ff1dc62cbf3d771693cd392beab6096c6d8cbb and all prior evidence preserved. 343 source blobs and 4,334 cache files revalidated, 49 Python version matches, pip check and TypeScript exited zero per runner path; no paired services or browser stage reached. The Node summary guard is after run() which returns only on native child exit zero. Which suite's output failed the summary check and exact summary text are not in receipt. Crucial runner flaw: default Node reporter not explicitly selected; output saved only after summary gate. The decisive output was not retained by that path. Alternative reporter is a plausible supported explanation, not a confirmed Windows root cause. No product failure demonstrated or new verified NI acceptance point earned.

Corrective action within existing targeted synthetic authority: new operation NI-A-PAIRED-SYNTHETIC-20261206-C, new runner tools/ni_a_paired_synthetic_c.py blob c678cf79c3d09556e15de53a459fa0122cc66308, original B runner untouched. Exact reversal comparison proves only operation/path identifiers, new summary/logging helper and Node stage changed from B. Explicit --test-reporter=tap, strict one-of-each tests/pass/fail/cancelled/skipped/todo footer counts, positive test count, all pass, no skipped/cancelled/todo, exact NI policy count 9; native exit must be zero. Write both streams before validation (also partial streams on timeout); return suite identity, version, exit, stream sizes, stdout SHA256, counts and status where available, not private logs. B's outputs/attempt directory must be preserved. Correction tested with copied exact parser/helper logic in scratch Linux Node v22.16.0: 10 parser fixture checks (TAP success, spec rejection despite exit zero, skipped, todo, failure, cancellation, CRLF, duplicate, zero-test and missing footer); 4 real Node helper checks with synthetic files (9 pass, wrong count, native fail and skip with both log files and digest verified). 14/14 harness-only checks passed, not product test executions. Original default reporter in scratch Node was TAP, so actual owner reporter remains unknown. One preparatory edit failed anchor matching; another generated an unintended JS substitution expansion, caught by size/structure checks and discarded before commit. Final exact reversal checked. No full runner Windows execution or full state validator observed.

Issue C once, fresh exclusive TEMP/PilotODIN-NI-A-PAIRED-SYNTHETIC-20261206-C directory, same candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f; same source/cache/lock bounds, same existing Python/Node inputs, paired standard/local-only synthetic HTTP, CSP header, readiness, auth, restricted permit, intercepted-fixture and owned settlement checks as B. Revalidate inputs to detect changes, never reuse B activation or overwrite logs/cache. Expected NI_PAIRED_SYNTHETIC_PASS plus outer native exit 0 and complete checks; terminal STOP/UNKNOWN on failure/interruption, no replay. No browser launch, actual CSP enforcement, WebSocket handshake, rendered preview, OS/firewall/account changes, trust-policy changes, install, provider/model transmission, ordinary launcher, promotion or CI. Browser blocker remains. NI 16/100 (NI-02 10/15), 2/8 NI-A complete at synthetic scope, previous 286 successful product/pure executions distinct from 14 harness controls. P4 source 15/17, official 14/20 unchanged. No paid resources requested; billing uninspected. B issued HEAD had zero observed push-associated runs; workflows unchanged, skip-ci. This checkpoint reconciles B and writes ahead the distinct corrected C binding.


## NI-A corrected paired attempt C reconciled PASS (6 December 2026)

Owner returned exact terminal receipt and separate native shell EXIT_CODE=0. Binding HEAD 75542e261714a376f31c405a500464cf09660eb7, candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f, runner c678cf79c3d09556e15de53a459fa0122cc66308.

```json
{
  "operation": "NI-A-PAIRED-SYNTHETIC-20261206-C",
  "head": "75542e261714a376f31c405a500464cf09660eb7",
  "candidate": "65b1893a920e9e4dd4db4bfea82aaa073606f326",
  "status": "NI_PAIRED_SYNTHETIC_PASS",
  "stage": "SETTLEMENT",
  "acceptance_credit": 0,
  "checks": [
    "TYPESCRIPT",
    "FRONTEND_STATIC_REGRESSIONS",
    "INVALID_VITE_REFUSED",
    "REAL_STANDARD_PAIR",
    "REAL_LOCAL_ONLY_PAIR",
    "INTERCEPTED_FIXTURE"
  ],
  "source_files_verified": 343,
  "source_expected_bytes": 3188127,
  "cache_manifest_sha256": "e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a",
  "cache_files_verified": 4334,
  "cache_bytes_verified": 122453052,
  "lock_matches": 49,
  "node_version": "v24.22.0",
  "node_suites": [
    {
      "suite": "ni-local-only-policy.test.mjs",
      "reporter": "tap",
      "exit": 0,
      "stdout_bytes": 1141,
      "stderr_bytes": 0,
      "stdout_sha256": "64c135d26094c94b7d980ed16dfc983948d1f17faecada87e3abb9c76647a82a",
      "status": "PASS",
      "tests": 9,
      "pass": 9,
      "fail": 0,
      "cancelled": 0,
      "skipped": 0,
      "todo": 0
    },
    {
      "suite": "desktop-ai-boundaries.test.cjs",
      "reporter": "tap",
      "exit": 0,
      "stdout_bytes": 9541,
      "stderr_bytes": 0,
      "stdout_sha256": "4ac2f89f1ebcc6ad8ff91a25a44d62762e22ba008c7e2832c8866444b7eb8add",
      "status": "PASS",
      "tests": 40,
      "pass": 40,
      "fail": 0,
      "cancelled": 0,
      "skipped": 0,
      "todo": 0
    },
    {
      "suite": "p2-saved-report-html-preview.test.cjs",
      "reporter": "tap",
      "exit": 0,
      "stdout_bytes": 1405,
      "stderr_bytes": 0,
      "stdout_sha256": "25d731c5591910c14ba8a94b76b853a89947ba67c0dd8ee52285353e7db7f384",
      "status": "PASS",
      "tests": 6,
      "pass": 6,
      "fail": 0,
      "cancelled": 0,
      "skipped": 0,
      "todo": 0
    }
  ],
  "descendants_settled": true,
  "browser_launched": false
}
```
```text
EXIT_CODE=0
```

Independent connector reconciliation: matching live issued identity and runner, complete tree inventory 343 regular blobs, 3,188,127 bytes, lock frontend/package-lock.json 5ee5736f9672e117c981b97446376cfb907d27c6. Expected retained package manifest and 4,334 file/122,453,052-byte bounds match receipt. 49 Python metadata matches and pip check/TypeScript exit zero by successful runner path. Node v24.22.0, explicit TAP 9+40+6=55/55, no failures/cancelled/skipped/todo or stderr bytes; stdout digest formats valid, raw logs not independently accessed or rehashed. Exact test blobs 70f5a7eb1ff69b618caabbb9ff84ca5443af39ba, 3fb0b5cf82ab2797311abfee360731aedfdefc8f and 9df972e4e91a2f37f0bdcb3123f9bfcb8138856a. Six expected check markers, descendants settled, no browser, native outer 0. Previous 286 successful product/pure test executions plus 55 = 341 cumulative executions including repeated tests, not unique cases. 14 harness checks separate. C terminal, preserve B/C private logs and attempt directories, never replay. C resolves summary blocker, not exact historical B reporter format.

### Earned criteria and contract status

NI-02 runtime local-only policy +5: actual isolated worker immutable capture, factory refuses changed mode, real standard/local-only backend/frontdoor readiness and opposite-mode refusal, passive status, named provider refusal and direct restricted permit negative. NI-02 now 15/15. NI-03 restrictive CSP +4: actual paired Vite HTTP response exact expected policy in restricted mode, no policy in standard/intercepted fixture, local main/client assets served, no capability in inspected assets. Served policy only, NOT browser enforcement. Local API/WebSocket compatibility (3) and external resource refusal tests (3) remain open; HMR handshake/rendered report preview not demonstrated. NI-05 no credit: helper and synthetic supervisor normal settlement verified, actual launcher integration/repeat/recovery not demonstrated. NI-06 no credit, avoid double counting; integrated/failure-path scope outstanding. NI-01 6/10, other packages unchanged. Previous NI 16/100, current 25/100, delta +9. A01 passed at synthetic configuration/pair/readiness scope (not full batch/PowerShell launch); A02/A04 previously passed; A03 now passed at scoped permit/consent regression level. A05 partial (header/local HTTP, no browser), A06 partial (backend/actual frontdoor auth, intercepted fixture, hosted runtime and additional browser-side controls not independently exercised), A07/A08 pending. Complete synthetic scenarios 4/8. No integration, OS isolation, physical offline or P4 acceptance credit.

Next objective: review feasibility and prepare minimal independently observable owner-guided ordinary installed browser synthetic witness in disposable candidate workspace at R0, if safe bounded contract and applicable distinct authority established. Proposed route, not execution grant. Avoid historically refused automated Chrome profiles, unadmitted CfT binaries, acquisition, trust-policy relaxation or CI. Precise negative CSP controls, HMR and report preview; actual browser/user actions, ordinary launcher/promotion require distinct applicable scope. No redundant synthetic replay. NI-B held; full NI architecture not adopted, M2 retired. No product source/workflow changes; P4 source 15/17 official 14/20 unchanged. Prior HEAD zero observed push-associated runs. Documentation-only expected-HEAD checkpoint [skip ci], no paid resources requested; billing/full repository validator not checked. Owner-reported execution reconciled against binding/source, not independently witnessed. Initial checkpoint construction stopped before commit on unavailable TextEncoder helper; corrected with conservative byte-length bound and rechecked HEAD, no branch update occurred in failed construction.


## Proposed NI-A ordinary-browser synthetic witness contract (6 December 2026)

Parent 3c3f5d13fcd2878394164192b8bb5bace4527eae; verified detached candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f; owner "next" continues preparation, not permission to run a browser, ordinary launcher, integrate source or change security. C is terminal and cannot be replayed. NI 25/100, NI-02 15/15, NI-03 4/10, 4/8 completed synthetic contract scenarios. Objective is narrowly to close the remaining NI-03 browser-specific criteria, not to restart M2 or award formal P4 acceptance.

### Feasibility and source review

Previous ordinary owner-guided M1 browser session succeeded (docs/PILOTODIN_M1_CONNECTED_MANUAL_DEMONSTRATION_RESULT_2026-12-06.md 305c74f55744b73ea03b99334514bdb0761fd3d9); that is historical feasibility, not current browser admission. Previous installed Chrome automated profile refusal (docs/P4_IPD_2_EXPLICIT_PROFILE_R3_RESULT_2026-12-05.md 4c3575fa6cc494231622c767294cfe7b7f325806) and retained CfT trust refusal (docs/P4_IPD_2_CFT_ACQUISITION_RESULT_2026-12-05.md 013ba68413664f537282b95653d81ab5f8dbe0d3) remain parked. Use a normal manually opened tab or ordinary private window in already installed, normally trusted browser, only if its existing policy permits; no remote debugging, automation/profile flags, extensions or trust/security changes, certificate operations, browser acquisition, process termination or forced disconnection. ChatGPT and other browser tabs may stay open. Record browser family/version from owner observation, not assumed current identity. Stop if there is insufficient headroom for the additional tab or if fresh browsing context cannot safely be established. Use existing 0.75 GiB preflight floor as minimum for this no-model witness, retain actual headroom; no performance or coexistence certification.

Candidate source inspected: frontend/vite.config.ts 616226dc37d6c372e13e8f50b39006221cd28a36, frontend/scripts/local-only-policy.mjs dc0f71202a259708971f46013cde4595580076f7, frontend/index.html a2b7094a7a0f7e7f4e014d23923a436bf2fcbd42, frontend/src/main.tsx 2586c24eaadf028d09978c4f98779bea31f448e6, frontend/package.json f221df76e7d1093f628bb0acd8c31153b4a66564. Actual config has no React refresh plugin; root module is external same-origin and no inline script in source HTML; transformed runtime and font/style/JS success still need observation. Preview frontend/src/ReportWorkspace.tsx 543971e0e64ba884bbdb4ce08d0999fe54cc415b and frontend/src/reportSavedPreview.ts c27ba0a681714e0a986704645c2b8913c7faeabc: authenticated immutable HTML revision retrieved as Blob, helper injects restrictive meta CSP, iframe sandbox="" with no-referrer and srcDoc; no download. Browser CSP inheritance may restrict the nested preview further, not grounds to weaken it. Public method references reviewed: https://developer.mozilla.org/en-US/docs/Web/API/Document/securitypolicyviolation_event ; https://developer.mozilla.org/en-US/docs/Web/API/SecurityPolicyViolationEvent/effectiveDirective ; https://developer.mozilla.org/en-US/docs/Web/API/SecurityPolicyViolationEvent/disposition ; https://developer.mozilla.org/en-US/docs/Web/API/SecurityPolicyViolationEvent/blockedURI ; https://www.w3.org/TR/CSP/ (srcdoc CSP inheritance); https://v6.vite.dev/config/server-options (HMR fallback). No new browser or OS test executed.

### Proposed bounded operation (not issued)

After distinct owner authority for this ordinary-browser witness, prepare one exact candidate/runner/fixture binding. Reuse C's admitted 343-blob candidate extraction, 4,334 verified retained JS cache members, 49 Python metadata checks, isolated home and owned service containment. Revalidate all material identities/ports/headroom/clean working tree; no install or live checkout alteration beyond verified doc fast-forward. Do not use C's attempt directory, reopen historic attempts, or assume its runtime persists. Add only narrowly scoped QA assets in the new disposable copy, hash and distinguish them from unchanged candidate; no product config rewrite, CSP override, debug API, service-worker interception or new product dependency. Use actual candidate Vite config and owned Python factory; synthetic no-model restrictions and safe settlement from C. Before startup verify exclusive free 8000/5173 and proposed probe 5189. Fixed loopback sink 127.0.0.1:5189, allowlisted inert path/query identifiers per attempt/directive, bounded requests/logs, no redirects, no secrets, no external hostnames or traffic, no arbitrary proxy. Sink logs actual per-case arrivals. Browser probe is a same-origin HTML page with same-origin external module, served by actual candidate policy middleware; not an alternative CSP implementation. The standard mode supplies a positive control against the same live sink, local-only mode supplies negative control; phase-specific case IDs prevent cached responses and old hits. Use no-store and exact CORS for the synthetic fetch control. The sink is local but outside the permitted origin; tests establish cross-origin resource refusal, not physical egress. No browser-side test ever contacts a real internet origin or uses owner data. If sink, positive control or browser policy witness unavailable, stop rather than infer blocking.

| ID | Owner-guided observable / automated independent checks | PASS requirement |
| --- | --- | --- |
| B01 | Standard control page and sink | Browser-originated cross-origin fetch, script, stylesheet, image and frame controls arrive and behave as expected; local same-origin assets/API also succeed. WebSocket negative target must have a successful standard-mode handshake if counted. Separate harmless form/font/object controls only if positive evidence method implemented and supported; unsupported is recorded, not inferred. |
| B02 | Restricted page under actual candidate headers | Same-origin probe and real application root load; actual browser document captures enforced securitypolicyviolation events for each tested denied directive, with expected effectiveDirective and blockedURI (origin-only redaction permitted by browser), disposition enforce, matching case ID and zero corresponding sink arrivals. Cover cross-origin connect (HTTP and WS), script, style, image, frame, font and form; test base/object refusal by supported harmless evidence with no arbitrary navigation, plugin install or actual external destination. No timeout, generic fetch error or console message alone counts. Explicitly classify unsupported controls; do not grant criterion if required coverage incomplete. |
| B03 | Actual app tab, local API and Vite HMR | Visible PilotODIN shell and application local-only settings note; browser-initiated same-origin authenticated health/settings succeeds via ordinary browser marker and no private capability exposure. DevTools Network WS status 101 for actual Vite client connection at 127.0.0.1:5173 and an observed inert scratch-module HMR update without reload if feasible; no external fallback. Never copy capability or HMR query token to chat. A different manually created socket is not Vite-client proof. |
| B04 | Saved HTML preview | Prefer real ReportWorkspace component on exact synthetic saved revision via existing authenticated API fixture or minimal deterministic synthetic workflow, preserve originals. Verify visible revision/title/known escaped text, inline style/chart, sandbox without scripts/allow-same-origin, no unexpected blocked required resource, no download or write from preview action. If only QA harness using exact helper and sandbox is practical, label component compatibility partial and keep actual UI criterion open; do not confuse generated fixture with authentic persisted report. |
| B05 | Terminal settlement and evidence | Owner closes only test tabs, issues one STOP/DONE action in durable terminal guide; supervisor stops owned services/sink and checks owned descendants, free ports and preserved original repository/workspaces; no kill of ordinary browser. Fixed bounded timeout, failure receipt or unknown on interruption; no replay. |

The browser reports normalized per-case results to the test supervisor through an exact local-only QA evidence channel (design to be bound; never expose capability, add a product endpoint or allow arbitrary file/network access); if that cannot be implemented without changing candidate policy, use limited owner screenshots of local test page and DevTools plus terminal sink logs. Event summaries, positive/sink counts, selected UI evidence and native exit must agree; logs or screenshots alone are owner-reported, not independently observed OS enforcement. Keep raw logs local, provide bounded receipt and cropped evidence without private URLs/tokens. Standard and restricted test tabs must not be active concurrently against different phases on the same reused origin; close test tab before controlled phase switch. Any unexpected connection, required app resource refusal, missing evidence or mismatched runtime identity stops the operation and records exact scope. No automatic security relaxation or fallback. Browser background/extension/top-level navigation/native traffic is outside this policy proof. No claim of total no-egress. No model calls or real provider operations. No NI-05 full launcher/recovery, NI-07 complete analytical journey, NI-B or P4 credit from this witness.

NI-03 local API/WebSocket compatibility +3 only if actual local browser API and HMR connection plus required preview compatibility evidenced; external resource refusal +3 only if B01/B02 required control coverage is evidenced. A05 may close only with both; A06 residual hosted compatibility separately assessed, no unverified credit. Candidate remains detached until separately authorised integration. Potential NI score 31/100 if both remaining criteria pass; current 25/100 unchanged. No new test/runner created, no activation issued. Next step is exact scoped owner decision on the proposed ordinary-browser witness; after approval prepare/verify minimal QA harness and issue one bound operation, not a generic research loop. No approval beyond proposed scope requested. No new paid resources requested, billing uninspected, full state validator not run. Prior HEAD zero observed push-associated runs; unchanged workflows, documentation checkpoint only [skip ci].


## NI-A ordinary-browser witness D authorised and issued (6 December 2026)

Owner explicit decision: "I authorise preparation and execution of the bounded NI-A manual browser synthetic witness at R0, using my existing browser. All unrelated engineering holds remain in force." Adopt exactly the proposed contract above for one ordinary-browser synthetic operation; authority does not cover automation, an ordinary launcher, acquisition, changing security/trust/profile policy, CI, source promotion, OS/account/firewall changes, real model/cloud requests, M2 replay, NI-B or formal acceptance. Parent d0dedf6d87d6cfe15933d08139813643396514d3; unchanged candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f; C terminal PASS and B STOP preserved. Owner performs actual graphical actions, not agent-side browser automation. Historical automation/trust refusals remain held.

One-use runner tools/ni_a_browser_witness.py blob 51d87b1ddd311bd769b4f2464922525c53aaa80b, operation NI-A-BROWSER-SYNTHETIC-20261206-D. Inherits C's exact raw-blob extraction, cache, environment and owned Job settlement code (C runner c678cf79c3d09556e15de53a459fa0122cc66308); new disposable attempt, never C/B/IPD2 activation replay. Exact candidate 343 source blobs / 3,188,127 bytes, retained manifest e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a, 4,334 cache files / 122,453,052 bytes, exact executable pins and 49-package lock, pip check; minimum 768 MiB available before witness/each phase. New synthetic HTML/module and evidence middleware only in scratch copy, no product file/config modification. Same actual Vite config, backend factory and inert model/provider seams as C; exact local header checked. Fresh ordinary private window with no prior PilotODIN browser state required; probe stops if existing pilotodin-* localStorage keys present, writes only synthetic selection keys after owner click. Browser may remain connected; no remote debugging or automatic browser process launch/kill. No claims about private-context identification beyond owner observation and key-presence guard. Owner may keep normal tabs/ChatGPT open.

Ten controls in standard and local-only phases: HTTP fetch, cross-origin WebSocket, script, stylesheet, image, frame, font (retained Inter package member), form, object, base. Exact token/phase/case paths at inert loopback sink :5189, no external network destination or arbitrary proxy. Nine network positive controls and base URI change without network, matching restricted enforced event (directive and target or browser-redacted origin) and zero matching sink hits, base not changed. Strict evidence fails on absent positive control, unsupported or incomplete result, report-only event, wrong directive, timeout-only negative, unexpected arrival or failed local health/settings. Source-specific actual browser events can redact URI to origin; sequential per-case listeners minimize attribution ambiguity; not independent OS no-egress evidence. Browser version is bounded reduced UA family/version observation. QA-only Vite middleware accepts fixed per-attempt evidence paths, same-origin loopback POST only, 16 KiB max, exclusive phase/kind result files, no capability supplied/exposed or arbitrary output path. Does not replace candidate CSP or API proxy. Vite HMR positive control requires actual update callback in scratch module following supervised change, not just opening a socket. User opens real app on restricted phase only, checks local-only note and authentic saved HTML preview, closes only test tabs. Runner creates one disposable project, deterministic compare artifact and saved revision 1 via actual authenticated API using documented report test sequence (frontend/e2e/p2-real-http-guided-report-persistence.spec.ts 9c221e91ad298bcd71f4891a7baec4b235181c7d; tests/test_build_e_persistent_reports.py 6c882cf1e43fb33ce0c698abcc52d91af5a4eb61). Exact title NI Browser Synthetic Report, marker "Synthetic preview marker: West and East; <safe> & evidence.", synthetic 3 rows, no source/owner data. Compare output and actual report content/hash must be preserved on finish. Owner screenshot of rendered actual saved revision and AI Settings local-only note required before awarding browser compatibility; Vite scratch HMR evidence is distinct from observing actual app WebSocket Network entry, record that distinction, no query tokens/private URLs. Receipt success label NI_BROWSER_SYNTHETIC_CONTROLS_PASS_OWNER_PREVIEW_PENDING intentionally leaves visual verification unreconciled. No PDF/complete M2 journey or launcher acceptance.

Actual scratch verification: final exact validator function Git blob b7eb8b8ce8fbca255e7d4f7aa04d97cc4e8f912c copied, hash-matched and compiled: 13/13 positive and negative fixture checks (two positive phase inventories, missing sink hit, failed standard WS, failed base, restricted unexpected arrival, missing event, report-only, wrong directive, base changed, missing case, local settings false, non-boolean loaded). Final exact browser JS 4e127c4252e82bdcb731b9a3775e878f55dc9d69 and Vite wrapper e1eb63716b8a8780b8d7d8440b19ba4d534b85d6 copied/hash-matched, Node v22.16.0 syntax 2/2 PASS. Sink fragment 57832fd84b7e9e3f870a05920c922016bfa8c03c copied/hash-matched, compiled and tested with Linux-only bind adaptation (Windows exclusive socket option not executable here): eight inert HTTP resource controls, raw valid WS handshake/close-frame, unmatched path 404, exact counters, thread shutdown, 12/12 PASS. PNG also decoded 1x1 in scratch; do not add score. 27/27 harness checks only, not actual browser/Windows product tests. Final generated runner reviewed but not fully compiled/executed; candidate/dependency environment absent in scratch. Intermediate JS edit syntax error before creation corrected; final pin verified. Browser resource loading/event behavior, exact cache font availability and real report creation/preview remain execution-dependent. No guarantee all browsers expose required controls; STOP rather than reduce criterion. If any required control fails, keep raw receipts/logs and no replay. Terminal bounded 600s per owner-evidence wait, 60s HMR, first failure/unknown reconciliation; actual timeout not future promise. Verify owned descendant settlement, port release, original checkout clean; no kill unknown process. On interrupted/failure run preserve temporary files and stop; owner closes test tabs only. No independent OS proof.

Score 25/100 unchanged; maximum +6 only after evidence reconciliation, visual screenshot and actual required criteria. Prior C result 341 cumulative successful product/pure test executions, 14 earlier harness checks, now 27 separate harness checks. P4 15/17 source and 14/20 official, NI-B and all other holds unchanged. One issued D operation only; no promotion or ordinary launcher. Zero observed push runs on prior HEAD, unchanged workflow files, [skip ci]. R0 additional paid resources requested, billing and full validator uninspected.


## NI-A ordinary-browser witness D reconciled preflight STOP (6 December 2026)

Exact owner-reported terminal receipt:
```json
{
  "operation": "NI-A-BROWSER-SYNTHETIC-20261206-D",
  "head": "afdf8efb666c2498e68a59316d981b04553c4b16",
  "candidate": "65b1893a920e9e4dd4db4bfea82aaa073606f326",
  "status": "STOP",
  "stage": "PREFLIGHT",
  "acceptance_credit": 0,
  "checks": [],
  "source_files_verified": 343,
  "source_expected_bytes": 3188127,
  "cache_manifest_sha256": "e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a",
  "cache_files_verified": 4334,
  "cache_bytes_verified": 122453052,
  "lock_matches": 49,
  "available_memory_mib": 732,
  "reason": "MEMORY_HEADROOM"
}
```
```text
EXIT_CODE=1
```
Issued HEAD afdf8efb666c2498e68a59316d981b04553c4b16; candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326; runner 51d87b1ddd311bd769b4f2464922525c53aaa80b. Receipt matches issued source/cache bounds. Exact runner sequence shows the owned Job attachment and pip check precede the memory check, and ports, sink, browser probe assets, backend and Vite launch and report creation follow it. The memory check rejected 732 MiB available against the mandatory 768 MiB floor (36 MiB shortfall). No test services or browser controls reached according to the receipt and bound control flow; no independent inspection of local processes, logs, memory or settlement. No evidence of product/browser failure, nor runtime coexistence success. 343 source blobs, 4334 cache files and 49 package metadata matches retained as owner-reported admission evidence. Exit 1, no acceptance credit. D terminal and one-use authority consumed, preserve exclusive attempt marker, source/cache copy and receipt; no replay or deletion. No threshold relaxation or resource termination.

Next dependency is adequate memory headroom with the ordinary existing browser available. Owner can save work and close only voluntarily chosen unused tabs/applications, or use a normal restart after saving work if practical; no forced process termination, Windows policy changes, installs, cache deletion, or disconnection. Read-only memory observation (e.g. PowerShell Get-CimInstance Win32_OperatingSystem FreePhysicalMemory in KiB divided by 1024, or Task Manager Available) may establish readiness; aim for at least 1024 MiB, preferably 1536 MiB, as planning margin, not new mandatory gate or guarantee. Preserve the existing 768 MiB preflight and each-phase floor. If sustained margin is unavailable, park browser witness and reassess feasibility rather than repeat unsuccessful operations. D one-use grant retired, no replacement activation issued. A fresh exact one-use browser operation requires distinct owner authority after readiness; no generic next reactivation, no replay of historic automated profile or untrusted CfT paths. NI-A source/synthetic authority otherwise unchanged; no NI-B, ordinary launcher, promotion, CI, M2 replay or unrelated engineering.

NI stays 25/100; NI-02 15/15, NI-03 4/10, 4/8 synthetic scenarios; 341 previous product/pure test executions and 41 harness-only checks unchanged. P4 source 15/17 and official 14/20 unchanged. Documentation-only reconciliation, no product or workflow changes; prior issued HEAD zero observed push-associated runs; no additional paid resources requested, billing uninspected, full state validator not run.


## NI-A fresh ordinary-browser witness E authorised after memory readiness (6 December 2026)

Owner directed that resource preparation must be communicated BEFORE every testing handoff, so that unnecessary browsers, tabs and applications can be closed before consuming an attempt. Agent accepts this standing preparation requirement: before owner-local execution, communicate necessary application/service/tab closures (owner-selected only, save work), whether ChatGPT and connectivity must remain available, memory minimum and recommended margin, and a lightweight read-only pre-admission check outside the exclusive attempt marker. No forced termination, deletion, trust/policy changes or disconnected test unless independently authorised. D's resource warning was not communicated sufficiently prominently before issuing the command; D stopped correctly and remains retired.

Owner provided a PowerShell screenshot showing rounded available physical memory 1919 MiB after resource preparation (owner-reported visual observation, not continuous or independent device telemetry). This exceeds the 1536 MiB preferred planning margin and 768 MiB mandatory runtime floor. Owner explicit grant: "I authorise one fresh NI-A manual browser witness attempt E at R0, under the existing contract and unchanged safeguards." Grant covers exactly one new manual witness, not replay of D. Parent 1ab2bf2fb2f6faa583f0ef12a9208737aef61e58; same candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f, same cache, exact 343 source blobs, 4334 cache files, 49 locked Python packages and existing normally trusted ordinary browser. All prior holds unchanged except the one-use E scope.

New runner tools/ni_a_browser_witness_e.py blob 23a75ba9b84e3e10780a4c66f64d3367241a18b0; exact reverse comparison to D runner 51d87b1ddd311bd769b4f2464922525c53aaa80b proves only operation ID and script path changed. Both 768 MiB preflight and per-phase checks retained, no alteration to product, probe or service code. Previous 27 harness checks applicable to unchanged harness logic, not rerun; D reached only preflight and actual browser behavior remains untested. E exclusive directory TEMP/PilotODIN-NI-A-BROWSER-SYNTHETIC-20261206-E. Preserve D marker/logs/cache copy, never replay D. Before E command, keep only ChatGPT and PowerShell and voluntarily selected essential applications open, close unused tabs, save work, keep internet connected; stop any existing owned PilotODIN test services normally if running, no unknown process kill. Open private browser window only when runner instructs. Bootstrap checks available RAM before Python invocation: if below recommended 1536 MiB, do not start the runner or consume attempt; no new runtime criterion, only conservative pre-admission margin. Recheck after sync immediately before invoking runner if possible. Fresh observation does not guarantee later headroom. All existing exact repository identity, expected HEAD, raw script hash, no local divergence and one-use checks remain. Receipt/native exit and cropped synthetic report preview/local-only settings screenshots as D contract. No acquisition, installs, browser automation, trust changes, model/provider transmission, ordinary launcher, CI, promotion, OS/firewall changes, NI-B, M2 replay or unrelated engineering. If E stops, reconcile and park if insufficient memory, no replay.

NI score unchanged 25/100, NI-02 15/15, NI-03 4/10, prior 341 test executions and 41 harness checks retained. No new product or harness test executed. R0 additional paid resources requested; billing not independently checked. Full state validator not run; expected-HEAD checkpoint only [skip ci], no workflow changes. D terminal receipt and authority preserved by exact parent state reference.


## NI-A ordinary-browser witness E terminal STOP with earned browser refusal evidence (6 December 2026)

Owner-returned terminal receipt (normalized JSON, same values) and native shell exit:
```json
{
  "operation": "NI-A-BROWSER-SYNTHETIC-20261206-E",
  "head": "3265dfda59f52d4d5479763a178959bbb9a7c915",
  "candidate": "65b1893a920e9e4dd4db4bfea82aaa073606f326",
  "status": "STOP",
  "stage": "BROWSER_LOCAL_ONLY",
  "acceptance_credit": 0,
  "checks": [
    "B01_STANDARD",
    "B02_RESTRICTED",
    "B03_BROWSER_API_AND_HMR"
  ],
  "source_files_verified": 343,
  "source_expected_bytes": 3188127,
  "cache_manifest_sha256": "e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a",
  "cache_files_verified": 4334,
  "cache_bytes_verified": 122453052,
  "lock_matches": 49,
  "available_memory_mib": 2256,
  "standard_controls": {
    "browser": "Chrome 158.0.0.0",
    "cases": {
      "fetch": {
        "loaded": true,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "ws": {
        "loaded": true,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "script": {
        "loaded": true,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "style": {
        "loaded": true,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "image": {
        "loaded": true,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "frame": {
        "loaded": null,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "font": {
        "loaded": true,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "form": {
        "loaded": null,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "object": {
        "loaded": null,
        "enforced_events": 0,
        "sink_hits": 1
      },
      "base": {
        "loaded": true,
        "enforced_events": 0,
        "sink_hits": 0
      }
    }
  },
  "synthetic_report": {
    "project": "a8b7c667f226419685a7817607b9212f",
    "id": "982a63fe528241c1bd6fdf2e03bc06a5",
    "title": "NI Browser Synthetic Report",
    "revision": 1,
    "content_sha256": "e8d2a7103623d53a6bd4debd438556d61cac268827c939f5bf1d8bc7a99f76b9",
    "html_sha256": "1ce88b75ebd8536f6a8ed1f535deb9d6b75214e5c85efa35fc40012983f4fcba",
    "evidence": "f81b5ca31e87431ba25fc673f308bd85"
  },
  "local_only_controls": {
    "browser": "Chrome 158.0.0.0",
    "cases": {
      "fetch": {
        "loaded": false,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "ws": {
        "loaded": false,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "script": {
        "loaded": false,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "style": {
        "loaded": false,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "image": {
        "loaded": false,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "frame": {
        "loaded": null,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "font": {
        "loaded": false,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "form": {
        "loaded": null,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "object": {
        "loaded": null,
        "enforced_events": 1,
        "sink_hits": 0
      },
      "base": {
        "loaded": false,
        "enforced_events": 1,
        "sink_hits": 0
      }
    }
  },
  "reason": "OWNER_BROWSER_STOP",
  "sink_counts": {
    "standard": {
      "fetch": 1,
      "ws": 1,
      "script": 1,
      "style": 1,
      "image": 1,
      "frame": 1,
      "font": 1,
      "form": 1,
      "object": 1,
      "base": 0
    },
    "local-only": {
      "fetch": 0,
      "ws": 0,
      "script": 0,
      "style": 0,
      "image": 0,
      "frame": 0,
      "font": 0,
      "form": 0,
      "object": 0,
      "base": 0
    }
  },
  "sink_unexpected": []
}
```
```text
EXIT_CODE=1
```

Issued HEAD 3265dfda59f52d4d5479763a178959bbb9a7c915, runner 23a75ba9b84e3e10780a4c66f64d3367241a18b0, candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f. Exact source/cache/lock receipt bounds match issued identity. Owner-reported pre-admission terminal screenshot 2398 MiB and runner preflight 2256 MiB; both prior 1536 MiB planning and 768 MiB floor met. No memory stop. Standard controls complete (9 positive network arrivals, base changed without network). Restricted 10/10 controls each one enforced security policy violation, zero corresponding sink hits, base unchanged, final sink counts unchanged, no unexpected sink observations. Real browser same-origin health/settings and Vite scratch-module update completed (B03 marker). Chrome reduced UA 158.0.0.0, not independent binary version verification. All 10 controls established at named cross-origin loopback scope; no real internet destination, OS isolation or physical offline claim.

Graphical evidence reviewed in conversation; preserve screenshots with owner, do not publish raw browser bookmarks/addresses or other private content. SHA256 of supplied mounted screenshot bytes computed: 056cfae3fd9e6f8b19019226e2d3c4a54e1959d42c3914135b0bc14f53f58453 (actual rendered NI Browser Synthetic Report, revision 1, matching synthetic report ID and literal escaped text <safe> & evidence); 5d4cdd254e53c2c282a14c26a2e66a19ccb486b96909780b786222371abca448 (rendered verified-local Compare evidence table, median, not sampled/truncated, bar type, dataset v0; actual chart drawing not shown); d6982c4053973417bb6e1d629d0615196794b6beaa284d4ccb5a20f0c762338d (exact Application local-only mode (OS isolation not verified) notice, stored preferences and credentials preserved statement); 24d36183f6120c6242d2856c1322b92b9a02fcfc0fbc9e7b5e926ddb2575b069 (terminal controls/HMR progressed to owner report instructions). Screenshot content observed, underlying execution owner-reported. No raw screenshot publication. Actual app tab WebSocket Network 101 not separately captured; HMR callback proved scratch module's actual update.

Terminal STOP OWNER_BROWSER_STOP is explicit wait_evidence stop-marker existence path; browser's main().catch renders a Stop witness button that writes a stop marker. Neither actual trigger/error text, owner click sequence nor stop/finish marker chronology is established by receipt. Do not blame owner or infer product defect, reload, timeout, successful finish or full settlement. Runner finally blocks attempt owned service settlement and sink shutdown, but final report re-fetch/hash check, normal marker checks, Job descendant count and final port/checkout checks not reached as terminal PASS. Exact persisted artifact integrity and current listeners may be inspected read-only from retained E directory; no relaunch, report writes, repair, cache deletion, new browser execution or retroactive PASS. An independently observed later port absence is not original complete descendant settlement.

Earn NI-03 external resource refusal criterion +3 (B01/B02 complete and final sink counts independently scoped to criterion), NI-03 7/10, NI overall 28/100 (previous 25, delta +3). Do not award local API/WebSocket compatibility remaining +3 yet: HMR/API and real rendered preview/notice have substantial positive evidence, but chart visual and post-preview preservation/final checks incomplete under contract. B03 recorded as completed runner marker at scratch HMR/browser API scope, B04 visual partially verified (no actual chart visual, post-preview integrity missing), B05 not completed. A05 partial, A06 partial, 4/8 full synthetic scenarios unchanged. E entire operation STOP, not full PASS, no extra credit for regression repetitions, NI-05/06/07/OS/P4 none. NI-02 15/15, P4 source 15/17 official 14/20 unchanged. D retired, E consumed terminal STOP, preserve evidence and no replay. No replacement activation issued. Next: bounded read-only recovery of E's phase stop/finish/HMR markers, service settlement markers, current listener counts and immutable synthetic report snapshot SHA256/revision count via SQLite read-only URI at source/.pilotodin-dev-data/pilotodin.sqlite3 (exact backend/storage.py and backend/reports.py schema). No raw logs, capability, private data or process IDs need be returned; if DB sidecar exists or identity/path unsafe, stop DB check. No inference of original live HTML hash or all descendant settlement from later disk observation. If needed, assess exact residual acceptance dependency, not repeat all browser controls. Any new execution needs separately applicable authority. No source changes, CI or promotion. Prior HEAD zero observed push-associated runs; [skip ci], R0 additional paid resources requested, billing and full state validator uninspected.


## NI-A E read-only evidence recovery reconciled (6 December 2026)

Parent 28a93111045af69d173eb9b43a591a4b7163ea9c; E terminal receipt and one-use authority remain unchanged, consumed and never replayed. Owner supplied the following bounded recovery receipt (whitespace normalized; integer timestamps preserved as received):
```json
{
  "operation": "NI-A-E-READ-ONLY-RECOVERY",
  "status": "READ_ONLY_RECOVERY_COMPLETE",
  "listeners": [
    {"listeners": 0, "port": 8000},
    {"listeners": 0, "port": 5173},
    {"listeners": 0, "port": 5189}
  ],
  "markers": {
    "standard-controls": {"exists": true, "phase_matches": true, "mtime_ns": 1796564541789162600, "done": null, "stopped": null, "updated": null},
    "standard-hmr": {"exists": false},
    "standard-finish": {"exists": true, "phase_matches": true, "mtime_ns": 1796564564082346400, "done": true, "stopped": null, "updated": null},
    "standard-stop": {"exists": false},
    "local-only-controls": {"exists": true, "phase_matches": true, "mtime_ns": 1796564627113482100, "done": null, "stopped": null, "updated": null},
    "local-only-hmr": {"exists": true, "phase_matches": true, "mtime_ns": 1796564628472188700, "done": null, "stopped": null, "updated": true},
    "local-only-finish": {"exists": false},
    "local-only-stop": {"exists": true, "phase_matches": true, "mtime_ns": 1796564832942297100, "done": null, "stopped": true, "updated": null}
  },
  "service_logs": {
    "standard-backend": {"exists": true, "settlement_marker": true},
    "standard-vite": {"exists": true, "settlement_marker": true},
    "local-only-backend": {"exists": true, "settlement_marker": true},
    "local-only-vite": {"exists": true, "settlement_marker": true}
  },
  "report": {
    "revision_count": 1,
    "project_matches": true,
    "revision_matches": true,
    "title_matches": true,
    "snapshot_project_matches": true,
    "stored_hash_matches": true,
    "recomputed_hash_matches": true,
    "snapshot_sha256": "e8d2a7103623d53a6bd4debd438556d61cac268827c939f5bf1d8bc7a99f76b9"
  },
  "original_status": "STOP",
  "original_reason": "OWNER_BROWSER_STOP"
}
```
```text
EXIT_CODE=0
```

The read-only handoff used retained attempt files, queried listeners, checked regular non-reparse paths and stable file metadata, refused database sidecars, opened the exact disposable SQLite database via mode=ro&immutable=1 and query_only, and compared project/revision/title/snapshot provenance and stored/recomputed SHA-256. No server or browser activation, data repair, report write, package installation or deletion. Owner reports six identity/hash booleans true, exactly one revision and unchanged original snapshot SHA-256 matching the bound E receipt. Report snapshot integrity recovered at persisted artifact scope; the original live HTML re-fetch/hash comparison was not executed, nor is regenerated HTML evidence supplied. Four normal service settlement markers reported present across both backend/Vite pairs; all three ports (8000, 5173, 5189) zero listeners at recovery observation. This is strong later evidence of service shutdown, not independent original Windows Job descendant-count proof or proof no other process remains. No raw local files or process inspection by agent.

Marker order: standard controls then finish; no standard stop; restricted controls then HMR, no restricted finish, explicit restricted stop 204.470 seconds after HMR marker. Exact mtime values are file metadata, not proof of who clicked or why an error/stop action occurred. The stop-marker path is now corroborated; triggering browser error or owner interaction remains unknown. E remains terminal STOP exit 1, distinct from recovery exit 0. Previous actual report preview and restriction notice screenshots retained; report chart itself not visible. No repeated browser-control run required.

NI remains 28/100, NI-02 15/15, NI-03 7/10, full NI-A scenarios 4/8. Saved revision integrity gap closed; local API and HMR plus real preview text/table/style verified at scoped level. Remaining +3 local compatibility criterion retained unearned because actual chart rendering/complete preview compatibility and original live HTML equality not fully evidenced; actual app WS Network 101 not separately captured. B05 partial: four shutdown markers and later listener absence, original Job descendant and final preservation check not observed. Do not retroactively award full operation PASS or add new criteria. Next coherent objective is review a minimal residual preview/HTML and lifecycle evidence route using retained candidate and existing successful browser evidence, within authorised preparation/read-only scope; no standalone repeat of the ten controls, no browser activation or integration without applicable distinct authority. If a new witness is materially needed, consolidate only residual evidence with the next separately authorised operation where feasible, preserve advance resource preparation. NI-B, ordinary launcher, promotion, CI, M2 replay and unrelated holds remain. P4 15/17 source, 14/20 official unchanged. No new activation. R0 additional paid resources requested; billing and full state validator not checked. Prior HEAD zero observed push-associated runs; documentation-only [skip ci] checkpoint.


## NI-A residual preview compatibility witness F authorised and issued (6 December 2026)

Owner responded "okay lets do that" directly to the proposed single targeted final NI-03 compatibility operation (isolated local-only candidate, chart-bearing saved report, actual application WebSocket status, live HTML/hash before and after preview, complete owned service settlement, simplified terminal finalisation, advance resource preparation). Interpret approval only as one fresh bounded residual synthetic ordinary-browser witness F at R0. No broad resumption, integration/promotion, ordinary launcher, CI, acquisition, browser automation, security changes, model/provider transmission, NI-B or M2 replay. E consumed terminal STOP and recovery PASS remain historical; no reuse of E data or marker. No rerun of standard/negative ten browser controls or prior regression suites. Current NI 28/100, NI-03 7/10, potential +3 only upon adequate evidence, no points yet.

Parent 0ea94a438030023b8952dffcdc770bd5293f0996; same detached candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f, exact retained 343 source files/3,188,127 bytes, admitted dependency cache manifest e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a, 4,334 files/122,453,052 bytes, locked Python 49 metadata matches and pip check, exact Python/Node executable identities. Runner tools/ni_a_preview_witness_f.py blob e794b801665976a4984c3bed639a9ebb0616a2e6, derived from E runner 23a75ba9b84e3e10780a4c66f64d3367241a18b0. Verified unchanged shared raw source/cache/identity/Job containment and service helpers by exact segment comparison. Removed standard phase, probe sink, all browser control and HMR/finish/stop evidence endpoint code. Preserve prior E evidence. New QA-only fixed same-origin bootstrap URL http://127.0.0.1:5173/ni-preview-witness/index.html, no token copying required, no write-capable browser evidence channel; only fresh private browsing context, refuse preexisting pilotodin-* localStorage keys, same-origin health/settings check then seed only synthetic project selection and navigate actual app. Use actual candidate Vite middleware and owned Python factory, unchanged provider/model sentinels and audit guard. One isolated local-only pair, all prior safeguards retained; 5189 remains an unused port pre/post check, no sink. No product source modification.

Synthetic CSV rows West 120, East 240, West 180. Exact existing verified compare tool uses median bar chart (backend/investigations.py 16f2b79d1540ccfda61563b5876e0480cf43657a; backend/analytics.py 5f06cfff46dc03b8fded76c883ca776e91c550bb), expected East 240, West 150. Exact report renderer and static SVG code inspected. Before owner interaction require expected title/content digest/escaped text and saved chart SVG markers, median caption and exact two point titles; after preview re-fetch revision 1 and require same project, content hash, sole revision [1], byte-identical exported HTML hash and expected chart markers. Actual rendered chart and app WebSocket status 101 require owner-provided screenshots (crop out query token, private tabs); generated SVG presence alone does not prove visual rendering. Same-origin API/HMR and actual restriction notice evidence from E retained. Owner opens fixed URL in fresh private window, F12 Network WS then Open synthetic report; select existing saved report revision 1, Preview saved HTML, scroll inside preview to Saved chart visualization, screenshot chart and app WS status 101 without query token. No edit/download. Close private test window and type DONE then Enter directly in PowerShell only when both observations obtained; STOP if failed. No browser finalisation buttons. Console wait bounded 600s; verifies child liveness, explicit typed command, timeout/interrupt recorded; normal service stop markers, Job active count only supervisor, three ports bind free and clean local checkout required. Native exit 0 and status NI_PREVIEW_RESIDUAL_PASS_OWNER_SCREENSHOTS_PENDING is still conditional on screenshot reconciliation, not a full NI acceptance claim. No replay on terminal failure.

Advance preparation before starting: save work, voluntarily close unused apps/browser tabs, close old private PilotODIN windows, stop owned services normally, keep ChatGPT and PowerShell and connectivity. Read-only memory planning gate 1536 MiB before bootstrap and runner itself before exclusive marker, mandatory existing runtime and phase floor 768 MiB unchanged. No forced process stop; occupied ports stop. No current memory observation assumed. Exclusive TEMP/PilotODIN-NI-A-PREVIEW-SYNTHETIC-20261206-F. Native console keyboard input via msvcrt, independent of redirected source stdin; no real Windows console interaction exercised yet. Syntax checked exact JS blobs 5efc31831a45a16a2507781ceabea353a7ea76ab and bcaf8c0b31c2891fe1bf249b1bcd702535dc16af with Node in scratch after git hash match, 2/2. Exact helper blob 59f333c6d61518c40f56c8ca7ff64f9d39dfc6e8 git hash matched; compiled and exercised six chart-marker controls (complete plus five missing) and seven mocked console paths (DONE, STOP, invalid input, backspace, timeout, child exit, interrupt), 13/13. Total 15 new harness-only checks, no new product test execution. Complete runner Windows behavior and real browser proof outstanding; owner console availability and chart actual rendering unverified. No full state validator or billing inspection; previous HEAD zero observed push-associated runs, workflow definitions unchanged [skip ci]. P4 official 14/20 and source 15/17 unchanged. R0 additional paid resources requested.


## NI-A residual F terminal chart fixture STOP (6 December 2026)

Owner supplied a terminal screenshot showing this receipt (transcribed, not independently retrieved from local disk):
```json
{
  "operation": "NI-A-PREVIEW-SYNTHETIC-20261206-F",
  "head": "1baf3c8826d90cf8c488afaa9352ec811c9121b8",
  "candidate": "65b1893a920e9e4dd4db4bfea82aaa073606f326",
  "status": "STOP",
  "stage": "PREVIEW_SETUP",
  "acceptance_credit": 0,
  "checks": [],
  "source_files_verified": 343,
  "source_expected_bytes": 3188127,
  "cache_manifest_sha256": "e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a",
  "cache_files_verified": 4334,
  "cache_bytes_verified": 122453052,
  "lock_matches": 49,
  "available_memory_mib": 2154,
  "reason": "SEED_CHART_EXPECTED_VALUES"
}
```
```text
EXIT_CODE=1
```
Issued HEAD 1baf3c8826d90cf8c488afaa9352ec811c9121b8, runner e794b801665976a4984c3bed639a9ebb0616a2e6, unchanged detached candidate 65b1893a920e9e4dd4db4bfea82aaa073606f326, tree 1ac3cd5f164a21a28b66c580b53a86914c569c4f. All recorded source/cache/lock bounds match. Memory 2154 MiB, no memory stop. Exact F control flow reaches chart assertion only after owned backend starts, seed project/investigation/report API success and successful basic HTML export identity/escaped-text checks. F stopped before receipt synthetic_report assignment, frontend launch, browser interaction, live post-preview comparison and Job settlement check. Runner finally attempts owned service shutdown; actual shutdown not confirmed by receipt. No new acceptance credit. Preserve F workspace and all prior evidence, terminal one-use grant consumed, no replay.

Source-level cause identified: backend/investigations.py 16f2b79d1540ccfda61563b5876e0480cf43657a lines 142–166 uses analytics.chart for compare and persists its raw chart result. backend/reports.py 54395f3bc9beb240551bb5c7c68678affaa8a64d lines 397–408 collects that result directly, whereas HTML chart rendering around lines 837–842 requires art.result.visual. The Saved Explore path _explore_evidence around lines 84–154 converts the verified saved snapshot chart into result.visual. F incorrectly assumed Investigation Compare evidence emitted this nested chart projection. The fixture selection is wrong for this witness; no CSP/browser regression shown. Exact F HTML bytes and failed marker inventory not returned, so source explanation is not an independent inspection of actual F HTML. Prior mocked marker tests exercised fabricated expected markup, not the production fixture-to-report pipeline; that coverage gap caused an avoidable owner-local test failure. No product change proposed merely to satisfy the wrong fixture.

Corrective route: reuse documented candidate API /api/projects/{project_id}/explore/saved (backend/main.py ffc9f5ed8b852952ecb8c1520c6a233fd7bdcdda around 1064), with title, expected_version 0, x Region, y Revenue, kind bar, aggregation median, bins 12, correlation_method pearson, filters []; use returned saved snapshot ID for /reports. Existing tests/test_explore_to_report_evidence.py 761a24a96f73dd66d3f08ceafad836f2145dc60b establishes this reporting route and provenance; no test execution newly claimed. backend/report_charts.py 766f18caa5f154648cede680752336c9116fdf54 confirms expected SVG markup/caption. Require production-path evidence of chart projection and expected East 240 / West 150, HTML assertion and preservation checks before new graphical handoff. Correct fixture in QA only, not product; avoid prior ten-control replay. First assess a bounded non-browser production-path precheck with retained environment and exact inputs, and obtain applicable distinct authority for any fresh browser activation. No new runner/activation issued here. Current NI 28/100, NI-03 7/10, NI-02 15/15; no P4 change (15/17 source, 14/20 official). No source integration, CI, acquisition, security changes, ordinary launch or unrelated engineering. Prior issued HEAD zero observed push-associated runs. Documentation-only expected-HEAD checkpoint [skip ci]; R0 additional paid resources requested, billing and full state validator not checked.


## NI-A extended hosted residual witness PASS (7 December 2026)

[Exact terminal receipt](./PILOTODIN_SHEA_NI_A_EXTENDED_RESULT_47718986623.md), run 47718986623/job 146301905017, product 65b1893a920e9e4dd4db4bfea82aaa073606f326. Award the outstanding NI-03 local API/WebSocket compatibility +3, on actual paired authenticated API, chart pixel/geometry, two WS101, exact saved HTML and original CSV preservation, with owned browser/services/scratch settlement. Prior E external refusals and served CSP remain valid at their recorded scope; no replay. NI-03 10/10 (previous 7/10), NI total **31/100** (previous 28/100, delta +3). NI-01 6/10; NI-02 15/15; NI-04/05/06/07 zero. A05 complete across retained and new evidence, 5/8 complete NI-A scenarios; A06/A07/A08 remain open. Historic table above is the adoption snapshot, not the current score. No extra points for the same result, no physical/Windows isolation or formal P4 credit; product candidate detached. Explicit integration decision required before any promotion. P4 source 15/17, official 14/20 unchanged. Owner grant consumed and reconciled; R0 additional paid resources requested, billing uninspected.


## NI-A A06 R3 terminal PASS (7 December 2026)

[Exact R3 evidence](./PILOTODIN_NI_A_A06_R3_RESULT_47789582250.md), run 47789582250/job 146528208857, fresh integrated source 500c197559dd8caceb278ac6250e085ba55c2113. A06 complete at targeted synthetic compatibility scope across R3 and retained A/C candidate-equivalent backend, paired/intercepted evidence. Actual eight hosted HTTP assertions, request-idle, Vite close, guarded route count and owned settlement passed; no full hosted analytical factory/native/browser execution in R3. A01-A06 6/8 complete (previous 5/8, +1 scenario), A07/A08 open. Weighted NI remains 31/100 (delta 0), NI-01 6/10, NI-02 15/15, NI-03 10/10, NI-04/05/06/07 zero. No duplicate or official P4 credit; 14/20 official, 15/17 source. Earlier failed runs preserved. Next review distinct A07/A08 owner graphical and launcher acceptance, no ordinary launcher activation under SHEA alone.


## NI-A A07 recovery and functional closure (7 December 2026)

[Exact reconciliation](./PILOTODIN_NI_A_A07_READONLY_RECOVERY_RESULT_2026-12-07.md) binds original graphical/report witness and actual owner read-only recovery to integrated source 500c197559dd8caceb278ac6250e085ba55c2113. One interrupted same-fixture validation_failed publication without project, one committed target; original exact delta not reconstructed. All eight target checks and DB byte preservation during recovery passed. Original before/after pre-existing project row/schema/file/directory comparisons passed before later count assertion; actual four-step 50%/62.5% v0 journey and 55/55 HTML/PDF parity retained. A07 complete at adopted functional scope; original STOP retained; no replay. A01–A07 7/8, A08 open. Weighted NI-05 integrated launch option +5 and NI-07 complete M2-style analytical journey +5 based on distinct actual launcher and analytical evidence. NI-01 6/10, NI-02 15/15, NI-03 10/10, NI-04 0/25, NI-05 5/15, NI-06 0/15, NI-07 5/10: NI **41/100** (previous 31, delta +10). NI-07 combined report exports/settlement/evidence criterion still held for actual owned descendant settlement; NI-05 failure/relaunch and NI-06 separate checks held. No OS/physical/native or official P4 credit; P4 14/20 official, 15/17 source. Next A08 targeted lifecycle verification review; no ordinary local launch authorised.


## NI-A A08 lifecycle and scoped completion (7 December 2026)

[Exact A08 result](./PILOTODIN_NI_A_A08_CONNECTED_RESULT_2026-12-07.md): actual owner Windows receipt, integrated source 500c197559dd8caceb278ac6250e085ba55c2113. Conflict exit 1 expected/no READY, local-only/standard exit 0, correct actual policies and two owned listeners per positive session; final Job active=1 monitor only, monitor exit=0, zero limit terminations, free ports, lease and 33 rows/2 files/3 directories preserved after all three. A08 complete at adopted mismatch/normal settlement/relaunch scope; NI-A 8/8. NI-05 +10 to 15/15; NI-07 +5 to 10/10 using distinct A07 report/export/recovery and actual A08 settlement on identical source, not retrospective A07 original descendant proof or reconstructed delta. NI-01 6/10, NI-02 15/15, NI-03 10/10, NI-04 0/25, NI-05 15/15, NI-06 0/15, NI-07 10/10 = **56/100** (previous 41, +15). No duplicate NI-06 credit, mid-start crash, OS/physical/native or official P4 qualification. P4 14/20 official, 15/17 source. Grant consumed/disarmed; no replay. Next read-only closure/requirements/continuity audit and next decision; no automatic NI-B or phase advance. Preserve workspace-only custody and deferred UX.


## NI-06 independent regression and failure-condition closure (7 December 2026)

[Exact corrected terminal PASS](./PILOTODIN_NI_06_T2_R2_RESULT_47822867453.md), run 47822867453/job 146641574786, integrated source 500c197559dd8caceb278ac6250e085ba55c2113. R1–R5 and F1–F5 all passed, five owned shutdowns, original fixture and logical manifest preserved, 39 generated controls and fresh runtime admission passed, scratch removed. Award NI-06 +10 (10/15); overall NI **66/100** (previous 56). Windows enforcement independent verification 0/5, NI-04 0/25 and final feasibility/architecture 4 points remain. No duplicate credit or P4, native/physical, installer or release acceptance. Prior FAIL retained, one-use approval consumed.
