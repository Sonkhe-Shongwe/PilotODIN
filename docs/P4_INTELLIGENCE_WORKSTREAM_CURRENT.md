# P4 | Intelligence workstream and progress

**3 December 2026: CLOSED, scoped development, 5/5.** Product source [cfdeb69](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/cfdeb69fb1b29cad2e543deb03a7e4a086b808ad). [Promotion receipt](./P4_PERSISTENT_COMBINED_PROMOTION_RESULT_2026-12-03.json). Current action belongs to [live state](../CONTINUATION_STATE.json); permissions belong to [phase policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md); earned acceptance belongs to [official scorecard](./PROJECT_STATUS_CURRENT.md#p4-engineering-scorecard).

## Progress

| Measure | Result | Meaning |
| --- | --- | --- |
| P4 official engineering acceptance | 14/20 (70%) | Core 4/4, R02 4/6, R03 2/4, R04 2/2, R05 2/2, R06 0/2 |
| P4 source delivery | 15/17 (88.2%) | A/B/C each 5/5, D 0/2 |
| C5 scoped closure | 8/8 | Development/source only |
| Hybrid/autonomous workstream (provisional operational tracker) | 5/5 (100%) | Equal milestone counts; not effort, release readiness or official credit |

Milestones are counted once only at their specified scope. A detached, source-tested candidate is not a promoted product. No combined overall percentage or inference about time remaining.

| Milestone | Status | Evidence |
| --- | --- | --- |
| 1. Hybrid analytical integration | Complete, targeted product verification | [49/49 hosted: 19 admission + 30 backend](./P4_HYBRID_BACKEND_RESULT_46651037780.json), product baseline 4a6ba50 |
| 2. Bounded multi-step planning | Complete, scoped source | [14/14 fixture tests](./P4_AUTONOMOUS_MULTISTEP_SOURCE_2026-12-01.md) |
| 3. Persistent investigation integration | Complete, scoped source | [26/26 fixture tests](./P4_PERSISTENT_AUTONOMOUS_INTEGRATION_2026-12-01.md); owned supervisor, journal and canvas source now integrated by milestone 5 |
| 4. End-to-end integration validation | Complete, owner-accepted composite development evidence | [Combined review](./P4_PERSISTENT_COMBINED_EVIDENCE_REVIEW_2026-12-03.json): 102 distinct scoped checks; prior hosted failures retained, no hosted substitution. |
| 5. Verified product promotion | Complete, scoped development source integration | [Promotion result](./P4_PERSISTENT_COMBINED_PROMOTION_RESULT_2026-12-03.json), exact nine-path overlay at cfdeb69. |

Prior 14/12/4 unchanged-pin hosted evidence plus WSL 19/53 and Windows 53 corroboration accepted for scoped development only. Historical failures retained; no repeated tests counted twice.

## Evidence boundary

102 distinct planned checks: historical hosted 14 planner + 12 SQLite + 4 frontend (offline install, lock identity, typecheck, build); current WSL 19 admission + 53 backend. Windows 53/53 corroborates, not double-counted. [Windows result](./P4_PERSISTENT_OWNER_LOCAL_RESULT_7316251023.json), [WSL result](./WSL_V21_LINUX_VALIDATION_R1_RESULT_2026-12-03.json), [owner-accepted reconciliation](./P4_PERSISTENT_COMBINED_EVIDENCE_REVIEW_2026-12-03.json). Historical hosted [initial failure](./P4_PERSISTENT_AUTONOMOUS_RESULT_46661771261.json) and [corrective preflight failure](./P4_PERSISTENT_CORRECTIVE_RESULT_46665468469.json) remain failures. No claim of terminal hosted 102/102, fresh promoted-commit test, browser rendering, native inference, production or physical acceptance. WSL 6/6; no replay. Exact nine paths integrated, 146 workflows and 81 detached references preserved. No new CI observed at promotion reconciliation.

## Proposed analytical engine optimisation (one-use O1 activation, outcome pending)

O1 baseline preparation is complete; one exact owner-local execution activation is issued, result pending. The proposed O1–O5 workstream is not a new phase, acceptance row or execution grant.

| Milestone | Definition of proposed work |
| --- | --- |
| O1 | Inspect existing benchmark assets, bind promoted source/runtime/hardware and deterministic generated cases; measure baseline only under applicable approval. |
| O2 | Reduce repeated materialisation and copying within existing DATA custody and lifecycle. |
| O3 | Reduce redundant calculations; reuse existing vectorised/grouped registry operations. |
| O4 | Reuse validated plans and intermediate results only with bounded memory, exact version/project/lease/permission invalidation. |
| O5 | Compare same workloads, check exact analytical parity, unchanged refusal and security behavior, measure regressions and improvements; no automatic promotion. |

Likely opportunities (not measured bottlenecks): repeated working-version materialisation and plan compilation in persistent_analysis.advance. Suggested generated workloads: 1k, 10k, 100k rows and 1m only if admitted; vary width, nulls and group cardinality. Record load/plan/calculation/journal timing, sample counts and p50/p95, scoped peak memory, scan/materialisation counts and receipt parity. Existing suggested 30% median latency reduction and 20% peak memory reduction are provisional targets for review after baseline, not achieved results or official thresholds. Exact denominator, null, blank-group, numerical, stale/cancel/failure and evidence semantics must remain intact. No persistent raw-row cache, cross-project reuse, second analytical engine, unbounded search, model/CPU work, new dependency or installer. R0. No O1 execution or implementation authorised by this document.

### 3 December | O1 source inspection and finite baseline proposal

**Disposition: planning complete; O1 measurement not started.** Read-only review at live documentation HEAD `03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7`, promoted product `cfdeb69fb1b29cad2e543deb03a7e4a086b808ad`. All nine promoted blob pins match live tree; all four active references match; score projection 14/20 with exact six open IDs, no missing state paths or pending recorded operations/runs. Current HEAD push/PR run queries returned none. Prior C5 conditional replacement remains held, not eligible. Owner-local state uninspected and 81 detached references preserved.

| Exact source observation | Implication (hypothesis, not measured) |
| --- | --- |
| [autonomy.py:533–577](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7/backend/autonomy.py#L533-L577) loads data to prepare an initial deterministic plan; [319–350](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7/backend/autonomy.py#L319-L350) obtains separate DATA callback for every advance. | Three-step objectives call current_data four times and four-step objectives five times on fresh successful runs, by static control flow; not observed counts. |
| [persistent_analysis.py:107–176](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7/backend/persistent_analysis.py#L107-L176) calls current_data, recompiles, verifies the journal/receipts, computes, and revalidates before atomic publication. | Separate time for materialisation, compilation, calculation and journal/publication. Keep both validation fences and per-step resource handoff. |
| [quality.py:623–667](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7/backend/quality.py#L623-L667), [966–986](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7/backend/quality.py#L966-L986) load original, parse and replay captured actions; [_apply:504–525](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7/backend/quality.py#L504-L525) copies the frame per replayed action. | Likely width/history-sensitive cost. Do not remove original identity checking or alter shared Quality write semantics. |
| [verified_answers.py:190–279](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7/backend/verified_answers.py#L190-L279), [325–370](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/03e5e6b8a6d46e9e6d7b13ce9ad027f56e628ee7/backend/verified_answers.py#L325-L370) use existing grouped registry, per-group finite numeric filtering, missingness, separate labelled/all-row rate scans. | Measure duplicate scans and per-group work before changing any calculation. Group cardinality/blank labels, exact aggregation, denominator and refusal semantics binding. |

Reuse assets, not old execution approvals:
- [measure_local_answers.py](../qa/p4_research/measure_local_answers.py) (260cec35354acbb5bb5cf9706022519ce7afad72): isolated temporary home, fresh child, in-process HTTP, peak working-set/resource capture, five small facts, 60s process cap. Instrumentation reference only; does not scale or exercise persistent journal.
- [Verify_Local_Analytics_Live_Dev.py](../tools/Verify_Local_Analytics_Live_Dev.py) (039af57ac747fbd05f73a3bf7dfc4de4944da90e): five timed round trips on verified four-row fixture. Requires existing running Live Dev; not proposed for this batch.
- [Measure_Local_Analytics_Windows_Native.ps1](../tools/Measure_Local_Analytics_Windows_Native.ps1): native memory sampling reference only, held; no native invocation.
- [test_p4_autonomous_analysis.py](../tests/test_p4_autonomous_analysis.py), [test_p4_persistent_analysis.py](../tests/test_p4_persistent_analysis.py), [test_p4_persistent_owned_http.py](../tests/test_p4_persistent_owned_http.py) are existing analytical, journal, and owned HTTP parity/refusal references. Retain exact candidate-promoted blobs and existing assertions.
- [Closed WSL bridge](./DEV_BRIDGE_WSL_CURRENT.md): existing private nonroot CPython 3.11.18 and admitted retained application/dependencies are the preferred development environment, subject to fresh read-only admission and new exact scope. No old one-use worker/publisher/launcher replay; no installation, fetch, build, repair or new dependency. Windows native/physical evidence remains distinct.

**Proposed one bounded O1 batch (not an execution binding):**
- First authorise preparation of one detached, measurement-only candidate/harness from exact promoted product source; no live runtime edits. Bind live source projection, exact candidate/harness tree and dependency/runtime pins, generated fixture seed and expected receipts; review then obtain applicable execution authority before any benchmark. Use current private WSL environment only if admitted; otherwise stop, do not repair/acquire. No CI.
- Deterministic generated CSV fixtures: 1,000 / 10,000 / 100,000 rows, two profiles per size (8 columns / 2 groups; 50 columns / 24 groups), seeded values, explicit blanks/nulls, finite numeric values and duplicates, one blank group. Include a separately identified small synthetic transformed-version correctness case using established approved fixture helpers only if expressly included in the binding; no owner data. Import and resource limits remain binding, including byte/cell limits and existing admission; 1m rows excluded. Refused cells are recorded, not retried with relaxed limits.
- Three supported objectives: missingness association, median group comparison, and all-versus-labelled rate. One warm-up and five measured runs per cell/objective: at most 108 investigation runs (90 measured, 18 warm-up) plus one separately bounded history control if authorised. Fresh isolated disposable home/process per fixture profile; same repeat protocol for later candidate. Existing 60s run deadline unchanged; proposed 45-minute overall cap, stop on first integrity, policy, parity or resource failure; no retries, no background work. Five-run median/max per cell; p95 only descriptive with small-n caveat, never an SLA. Record completed/refused counts, process peak working set (not system physical acceptance), baseline available memory, source/materialisation/replay/copy counts, plan compilation, calculation, journal and end-to-end elapsed times, and generated fixture/receipt hashes. No raw rows, private paths, credentials or logs in public receipts.
- Correctness before speed: exact ordered facts, scope, canonical evidence digest and step/status/stop reason parity against existing registry and expected fixture facts (exclude generated UUID/time fields from comparison); null/blank group, all/labelled denominator, finite numeric, cardinality refusal, cancellation, stale version, foreign receipt, journal drift, archive and interrupted/reopen controls stay binding. Never drop validation fences to meet performance numbers. Existing tests are references; any actual test execution needs the new applicable binding.
- O2 only if measurement shows materialisation/replay dominates: investigate eliminating unnecessary copies inside the existing DATA stage on a privately owned frame, preserving source validation, version checks and original immutability. No frame retained across lease release. O3 only if calculation dominates: use existing grouped/vectorised operations; preserve exact receipt arithmetic and ordering. O4 only if compilation/scan reuse demonstrably matters: bounded metadata/validated aggregate reuse with exact project/version/lease/permission invalidation, no cross-lease raw cache. O5 same-case baseline/candidate comparison and separate promotion decision. No second engine, dependencies, native/model/CPU, installer or phase change. Provisional 30% median latency / 20% peak memory aspirations remain unmeasured; confirm or revise after baseline. No extra acceptance rows.

Next owner decision: authorise the finite O1 measurement-only preparation above (or decline); actual execution remains separately bound and reviewed. No benchmark, tests, dependency transfer or product change occurred in this planning checkpoint. O1–O5 remains proposed, no optimisation milestone or official/source credit awarded. R0 target, no billing attestation.

### 3 December | O1 held measurement candidate prepared

Owner approved one preparation-only batch in [phase policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#3-december-2026--owner-approves-bounded-o1-measurement-only-preparation). [Exact held binding](./P4_O1_MEASUREMENT_BINDING_2026-12-03.json) pins detached candidate [d2b788ff](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/d2b788ff07ae8c5e13c5abba5e734aebb00cf6fb), tree `766e26e308c4fa0d8968e33a75b263bdebea0f72`, worker/controller identities, original 2,017 product blobs unchanged, two QA additions only. 146 workflows unchanged. Initial draft 437d95a8 preserved, not eligible for activation. No source promotion.

The proposed batch retains six generated fixture profiles, three objectives, 90 measured and 18 warm-up runs, 45-minute limit, current 60-second investigation deadline. Independent scalar fixture oracle checks ordered facts, exact receipt digest, committed journal, scope/version, original checksum and lease exit; actual guest resource admission used. Timings and sampled RSS are scoped estimates, not physical Windows evidence; journal read/validation and residual including publication are distinct, not a direct commit timer. No transformed-version control or new regression suite included. No dependencies acquired, no installation, no benchmark, no syntax compiler or regression execution. Retained WSL app, prior archive/native custody checks and original licensing restrictions bound; prior one-use workers remain consumed. No public publication of local data or logs.

**Next:** explicit review/approval of exact one-use O1 execution scope, including activation-only controller projection, source-object availability, syntax preflight and fresh read-only WSL admission. Controller is hard-held; no owner-local command issued. Any subsequent activation must be recorded and separately verified before invocation. O1–O5 remains 0/5 measured, official and source scores unchanged.

### 3 December | O1 exact one-use activation issued

Owner explicitly approved one local O1 benchmark; [authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#3-december-2026--owner-approves-one-exact-o1-baseline-execution). [Exact activation](./P4_O1_EXECUTION_ACTIVATION_2026-12-03.json) `5bbba3ad7cef14e59a81a815a73a2f1e478d2437`, held candidate d2b788ff and original worker unchanged. [Active controller](../tools/o1_active_controller.py) `c533cfa5a3fce31b8f439cdb5763af378707ebeb` differs from held controller only by HELD and ACTIVATION constants. [Local gate](../tools/o1_local_gate.py) `8b77ecf19fa95ae79d131f309944c73a7001571d`; [PowerShell launcher](../tools/o1_run_once.ps1) `a23b3c02955ce56ef873cd49d9399a8aa2068b69`. Exact static Git blob readback and activation-only comparison passed; no product or workflow edits. Combined preparation call exceeded connector call budget; live HEAD readback confirmed no publication, prepared exact blobs recovered by SHA, no owner-local invocation.

The issued operation is owner-local only, one invocation. Clean reviewed ff-only sync, exact HEAD/launcher/authority pins, Windows and WSL source checks, private canonical source view to avoid line-ending drift, fresh retained Python 3.11.18 compile-only syntax preflight, one missing-source-only Git fetch if confirmed required, write-once Windows and WSL reservations, controller custody/admission checks, 2700s/108-investigation bound and 90+18 planned counts. No dependency acquisition or reinstallation, CI, owner data, replay or promotion. Bounded clipboard output carries exact receipt hash and 18 digest-checked aggregate rows including phase medians; no public posting. If any gate fails, preserve all private journals and reconcile exact failure before any new decision. Do not repeat the command. No owner-local invocation, syntax result, runtime test or benchmark result observed at publication; O1–O5 remains 0/5 measured. Historical macro rights remain unresolved. R0 target; no billing attestation.

### 3 December | O1 preflight STOP, local custody reconciliation pending

[Owner-reported exact STOP](./P4_O1_PREFLIGHT_STOP_2026-12-03.json): WSL DIRTY_CHECKOUT, exit 1; launcher PREFLIGHT_BINDING is secondary because the STOP response omits candidate/head. Windows checks precede WSL preflight; first preflight precedes reservation, exact-source retrieval and benchmark invocation. No benchmark or transfer reported. Root cause unconfirmed: WSL gate deliberately suppresses global/system Git configuration, so differing filemode/EOL handling or real changes must be distinguished by bounded read-only diagnostics. No checkout edits, cleanup, reset, stash, config change or replay. Preserve issued source and authority pins until local reservation evidence is reconciled; do not pull new checkpoint into unverified local checkout. No correction or replacement authorised. O1–O5 remains 0/5 measured; official and source unchanged.

### 3 December | O1 preflight failure reconciled and disarmed

[Exact owner diagnostic and reconciliation](./P4_O1_PREFLIGHT_RECONCILIATION_2026-12-03.json): both Windows and WSL HEAD `6fc3fe4f84c532bf040ad44b64a4f23baffc7be0`; Windows status zero, normal/restricted WSL 2,001 unstaged modifications, filemode=false unchanged, autocrlf=true zero, combined zero; exit 0. All three invocation/launch/benchmark reservation paths absent. Evidence supports Git line-ending normalization mismatch, not filemode; no benchmark or source fetch reached. Owner-reported local evidence, not independent remote machine attestation. Secondary PREFLIGHT_BINDING is a launcher error-reporting defect, not a second failure.

Original activation, controller, gate and launcher disarmed; exact issued versions retained at [immutable issued commit](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/6fc3fe4f84c532bf040ad44b64a4f23baffc7be0). No replay or automatic corrected invocation. Candidate d2b788ff unchanged. Proposed narrow correction, subject to fresh explicit owner approval: command-scoped core.autocrlf=true for WSL cleanliness status only, preserve filemode and genuine change checks, exact raw Git object/tree checks, handle STOP before success binding, review full replacement launcher/gate and retained source-view Git context; no global Git settings, checkout mutation, dependency work or changed workload. 45 minutes, 108 investigations, all admission/licensing/acceptance conditions remain. O1–O5 0/5; official 14/20, source 15/17 unchanged. No CI or additional paid action; R0 target.

## Sequence after this workstream

P4 still has six open official checks (R02.5, R02.6, R03.3, R03.4, R06.1, R06.2), D 0/2, G2 blocked, G3/G4 pending, N12 and Gate C unverified, physical 8 GB/native/model/CPU and release obligations held. After bounded optimisation disposition, return to remaining P4 requirements; no P5 or later phase advancement without explicit approval. [Roadmap](./PILOTODIN_CONSOLIDATED_ROADMAP_COMPLEXITY_LAST.md) and [architecture](./PILOTODIN_LOCAL_INTELLIGENCE_ARCHITECTURE_AND_PERFORMANCE_SPEC_CURRENT.md) retain the original sequence.

## Historical section links

The prior full document is preserved at [the immutable pre-audit revision](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/985f91703836001a13b2cff6e2f0f06222788930/docs/P4_INTELLIGENCE_WORKSTREAM_CURRENT.md). These anchors are archive navigation, not active instructions.

<a name="1-december-wsl-update"></a>
- [1-december-wsl-update](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/985f91703836001a13b2cff6e2f0f06222788930/docs/P4_INTELLIGENCE_WORKSTREAM_CURRENT.md#1-december-wsl-update)
<a name="immediate-disposition"></a>
- [immediate-disposition](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/985f91703836001a13b2cff6e2f0f06222788930/docs/P4_INTELLIGENCE_WORKSTREAM_CURRENT.md#immediate-disposition)
<a name="audit-provenance"></a>
- [audit-provenance](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/985f91703836001a13b2cff6e2f0f06222788930/docs/P4_INTELLIGENCE_WORKSTREAM_CURRENT.md#audit-provenance)
<a name="wsl-evidence-routing"></a>
- [wsl-evidence-routing](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/985f91703836001a13b2cff6e2f0f06222788930/docs/P4_INTELLIGENCE_WORKSTREAM_CURRENT.md#wsl-evidence-routing)
