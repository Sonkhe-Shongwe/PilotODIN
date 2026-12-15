# PilotODIN | Engineering decision index and cross-cutting decisions

**Historical decision index.** Current requirements are owned by the master/specifications, execution by the directive, scope by the phase policy and standing authority, current operation by live state. Record a material cross-cutting decision here only if no owning specification already contains it; link to the adopted decision and record what it supersedes.

[Exact complete original](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md) (commit `8ad3d3137e34873820c258b960fa67873482db35`, blob `a3f71ee409da0b28cbe5b4620d5cfca48dbcccdd`). No original text or decision is discarded. Historical headings below remain at their original anchors. A source link opens the exact archived lines; archived instructions are not renewed authority. If an older decision remains applicable, recover its exact text and read it in the context of later adopted amendments and the live hold. Historical line-range references must use their original revision, not new line numbers in this index.

## Existing controlling decisions

| Area | Authoritative record |
| --- | --- |
| Product scope and remediation sequence | [Product-first directive](./PILOTODIN_PRODUCT_FIRST_IMPLEMENTATION_DIRECTIVE_CURRENT.md) and [architecture review](./PILOTODIN_PRODUCT_ARCHITECTURE_REVIEW_AND_REMEDIATION_2026-11-24.md) |
| Storage and lifecycle | [Package A specification](./PILOTODIN_PACKAGE_A_STORAGE_LIFECYCLE_IMPLEMENTATION_SPEC_2026-11-24.md) |
| Durable data integrity | [Package B specification](./PILOTODIN_PACKAGE_B_DURABLE_DATA_INTEGRITY_SPEC_2026-11-24.md) |
| Resource/trust and build inputs | [Package C specification](./PILOTODIN_PACKAGE_C_RESOURCE_TRUST_SPEC_2026-11-24.md), [C-D08 build inputs](./PILOTODIN_PACKAGE_C_RESOURCE_TRUST_SPEC_2026-11-24.md#7-c5-reproducible-build-inputs) |
| G2 blocked evidence method | [G2 consolidated decision](./P4_R02_5_G2_CONSOLIDATED_CLOSURE_DECISION_2026-11-24.md) |
| Acceptance and approval boundaries | [Phase policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md), [scorecard](./PROJECT_STATUS_CURRENT.md#p4-engineering-scorecard) |

## CONT-D01 | Interruption-resilient continuation

- **Date / status:** 24 November 2026; adopted by owner request to implement the proposed continuity improvements.
- **Problem:** planned handoff was strong, but important in-flight work might exist only in an interrupted chat. The prior documentation audit demonstrated status drift caused by repeated receipts.
- **Decision:** one replace-in-place work journal, pre-operation intent, stable task and operation IDs, Git evidence reconciliation, and single canonical receipt. The protocol requires a checkpoint before consequential actions and a post-operation checkpoint. Permanent decision rationale stays in its owning specification or this index for cross-cutting process decisions.
- **Alternatives considered:** transcript-dependent recovery (fragile and context-heavy); duplicate full histories in all live documents (drift); new database/service or automatic native operation (unnecessary scope and dependencies). Retain the existing Git-backed documentation and add minimal structured state.
- **Limits:** no guaranteed recovery of private reasoning, unsaved local edits, inaccessible tools, or external actions that leave no verifiable receipt. Expected-HEAD checks are optimistic concurrency controls, not exclusive locks. Ambiguous restricted dispatch is treated as potentially consumed, not permission to retry.
- **Verification:** [recovery checks](./CONTINUATION_RECOVERY_CHECKS.md); [journal](./ACTIVE_WORK_JOURNAL.md); [protocol](./CONTINUATION_PROTOCOL_CURRENT.md). No product or acceptance change.

## Decision recording rule

For a material design, safety, scope or evidence-method decision, record an ID, date, status (proposed/accepted/superseded/blocked), question, selected option, rejected alternatives, rationale, affected invariants, limitations, evidence, approval requirement and reopen condition. Write it before a consequential action where feasible; link from the journal. If an existing specification already owns it, update that specification and add a link here only if cross-cutting navigation needs it. Preserve superseded decisions and point to the replacement. A proposed method or agent recommendation never substitutes for owner acceptance or new authority.

## 27 November | Current scoped decisions and unresolved proposals

[Archived source, lines 31-37](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L31-L37)

## Package C decision references

[Archived source, lines 38-69](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L38-L69)

## CONT-D02 | Continuation v2 progressive state and knowledge routing

Accepted for continuity migration by owner request on 26 November 2026, without changing product or execution policy. [Migration record](./continuation/MIGRATION_20261126.md) explains context, alternatives, measurements, evidence and rollback. [State](../CONTINUATION_STATE.json) owns current task/recovery/permission status; [v2 protocol](./continuation/PROTOCOL.md) governs startup and updates. Existing specifications, evidence ledgers, official scorecard and owner approvals retain authority; all prior bytes remain reachable at [pre-migration commit](https://github.com/Sonkhe-Shongwe/PilotODIN/tree/b9864b70fb9bb5a72d0f79c37f15b94100722192). CONT-D01 substantive safeguards remain binding; only its redundant startup/ownership route is superseded. Reopen if state drift, inaccessible original evidence, or recovery regression is demonstrated. No new restricted operation or acceptance credit.

## 27 November | Owner-approved C5 applicability policy and consolidated Stage A transaction

[Archived source, lines 74-84](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L74-L84)

### Consolidated transaction proposal (disarmed, not execution-ready)

[Archived source, lines 85-100](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L85-L100)

## 27 November | C5 standard provenance route stopping decision

[Archived source, lines 101-110](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L101-L110)

## 27 November | G2 equivalent evidence feasibility and design disposition

[Archived source, lines 111-140](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L111-L140)

## 27 November | Disarmed standalone Windows Stage A functional path

[Archived source, lines 141-150](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L141-L150)

## 27 November | Owned Windows command runner preparation

[Archived source, lines 151-160](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L151-L160)

## 27 November | Standalone Windows A archive staging preparation

[Archived source, lines 161-172](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L161-L172)

## 27 November | C5 pre-use hold and independent legacy desktop shutdown correction

[Archived source, lines 173-184](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L173-L184)

## 27 November | Legacy desktop shutdown source integration and regression

[Archived source, lines 185-194](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L185-L194)

## 27 November | Shutdown regression reconciliation and uncertain startup correction

[Archived source, lines 195-204](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L195-L204)

## 27 November | Milestone-first stop and completed startup regression

[Archived source, lines 205-212](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L205-L212)

## 27 November | Owner-approved Linux-first C5 allocation and exact reduced input plan

[Archived source, lines 213-222](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L213-L222)

## 27 November | Exact Linux two-wheel download attempt blocked by DNS

[Archived source, lines 223-228](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L223-L228)

## 27 November | Actual uploaded Linux Pillow and PDFium inspection

[Archived source, lines 229-238](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L229-L238)

## 27 November | PDFium Brotli source fix traced and official Pillow nightly option

[Archived source, lines 239-246](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L239-L246)

## 27 November | Six uploaded Linux Stage A wheels verified

[Archived source, lines 247-256](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L247-L256)

## 27 November | Disarmed standalone Linux Stage A source candidate

[Archived source, lines 257-266](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L257-L266)

## 27 November | Exact PDFium publisher build chain and managed Linux bootstrap

[Archived source, lines 267-276](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L267-L276)

## 27 November | Stage A generated-fixture applicability and targeted host preflight

[Archived source, lines 277-286](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L277-L286)

## 27 November | C5.5.1 isolated managed operating system review

[Archived source, lines 287-290](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L287-L290)

## 27 November | C5.5 proportionate baseline consolidation

[Archived source, lines 291-298](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L291-L298)

## 27 November | C5.5 exact setup drafts and managed Chrome candidate

[Archived source, lines 299-304](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L299-L304)

## 27 November | Exact Stage A disposition proposal and managed rolling-image activation draft

[Archived source, lines 305-312](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L305-L312)

## 27 November | Owner-approved one-use Linux Stage A execution

[Archived source, lines 313-318](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L313-L318)

## 27 November | Linux Stage A actual 19-test PASS and one-use disarm

[Archived source, lines 319-326](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L319-L326)

## 27 November | Corrected Pillow publisher artifact selected for bounded inspection

[Archived source, lines 327-332](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L327-L332)

## 27 November | Corrected Linux Pillow exact final wheel inspected

[Archived source, lines 333-342](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L333-L342)

## 27 November | Exact Linux full-profile Pillow pin and consolidated verification inventory

[Archived source, lines 343-352](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L343-L352)

## 27 November | Isolated Linux full-profile source overlay and guard binding

[Archived source, lines 353-360](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L353-L360)

## 27 November | Linux Stage B adapter reconciled and finite pre-use boundary

[Archived source, lines 361-370](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L361-L370)

## 27 November | Owner-approved hosted Pillow route preparation

[Archived source, lines 371-378](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L371-L378)

## 27 November | Hosted Pillow access stop and independent backend admission fix

[Archived source, lines 379-388](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L379-L388)

## 27 November | Zero-scope credential route rejected

[Archived source, lines 389-394](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L389-L394)

## 27 November | Disposable Linux environment feasibility stop

[Archived source, lines 395-400](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L395-L400)

## 27 November | Stage B result collision correction recovered and source regression executed

[Archived source, lines 401-408](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L401-L408)

## 27 November | Exact 23-row Linux targeted pre-use review

[Archived source, lines 409-420](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L409-L420)

## 27 November | Engine admission full-source contract replay and legacy CI hold

[Archived source, lines 421-428](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L421-L428)

## 27 November | Owner-approved temporary source CI and engine admission integration

[Archived source, lines 429-436](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L429-L436)

## 27 November | Owner-approved browser-only smoke preparation

[Archived source, lines 437-442](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L437-L442)

## 27 November | Browser smoke pre-use concrete stopping decision

[Archived source, lines 443-448](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L443-L448)

## 27 November | Corrected browser candidate and bounded authenticated route

[Archived source, lines 449-454](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L449-L454)

## 27 November | Exact owner-approved corrected browser smoke write-ahead

[Archived source, lines 455-458](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L455-L458)

## 27 November | Corrected browser smoke actual one-use failure and disarm

[Archived source, lines 459-464](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L459-L464)

## 27 November | Exact owner-approved npm correction browser smoke write-ahead

[Archived source, lines 465-468](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L465-L468)

## 27 November | Corrected npm smoke confirms hosted sandbox prerequisite refusal

[Archived source, lines 469-476](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L469-L476)

## 27 November | GitHub-only development authority and standard Chrome installation write-ahead

[Archived source, lines 477-480](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L477-L480)

## 27 November | Standard Chrome authenticated installation verified; notice-path hold

[Archived source, lines 481-486](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L481-L486)

## 27 November | Per-attempt browser budget approval and embedded credits correction

[Archived source, lines 487-490](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L487-L490)

## 27 November | Authenticated Chrome and Playwright sandboxed browser smoke PASS

[Archived source, lines 491-498](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L491-L498)

## 27 November | Pillow publisher nightly index route established

[Archived source, lines 499-504](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L499-L504)

## 27 November | Owner-approved exact public Pillow nightly verification write-ahead

[Archived source, lines 505-508](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L505-L508)

## 27 November | Public Pillow index reached; pre-download digest unavailable

[Archived source, lines 509-514](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L509-L514)

## 27 November | Owner-approved direct exact Pillow quarantine verification write-ahead

[Archived source, lines 515-518](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L515-L518)

## 27 November | Direct Pillow endpoint returns publisher storage redirect

[Archived source, lines 519-524](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L519-L524)

## 27 November | Owner-approved exact Pillow publisher storage route write-ahead

[Archived source, lines 525-528](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L525-L528)

## 27 November | Pillow controlled storage route refused combined URL predicate

[Archived source, lines 529-534](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L529-L534)

## 27 November | Standard Pillow package verification write-ahead

[Archived source, lines 535-538](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L535-L538)

## 27 November | Exact corrected Pillow public acquisition PASS; archive inventory assertion hold

[Archived source, lines 539-544](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L539-L544)

## 27 November | Consolidated C5 GitHub source recovery and regression preparation

[Archived source, lines 545-552](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L545-L552)

## 27 November | Consolidated C5 finite partition and report regression binding

[Archived source, lines 553-558](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L553-L558)

## 27 November | Consolidated C5 measured staging and retained regression lifecycle

[Archived source, lines 559-564](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L559-L564)

## 27 November | Consolidated C5 staged installer and owned transaction binding

[Archived source, lines 565-570](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L565-L570)

## 27 November | Exact Linux PDFium notice mapping and bounded measured-size review

[Archived source, lines 571-578](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L571-L578)

## 27 November | PDFium actual source-build reconciliation and isolated report fixture binding

[Archived source, lines 579-584](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L579-L584)

## 27 November | Targeted dependency publisher review: seven Linux rows

[Archived source, lines 585-595](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L585-L595)

## 27 November | Targeted dependency publisher review: ten additional Python rows

[Archived source, lines 596-612](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L596-L612)

## 27 November | Targeted dependency publisher review: final six release records

[Archived source, lines 613-625](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L613-L625)

## 27 November | ReportLab security applicability and bounded remediation choice

[Archived source, lines 626-635](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L626-L635)

## 27 November | Scoped HTTP parser, libuv and libyaml advisory reconciliation

[Archived source, lines 636-645](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L636-L645)

## 27 November | Numerical runtime publisher build binding and remaining staged checks

[Archived source, lines 646-656](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L646-L656)

## 27 November | LZMA and Tauri scope evidence and bounded staged notice/loader facts

[Archived source, lines 657-666](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L657-L666)

## 27 November | Independently pinned notice expectations and pre-transfer hold refusal

[Archived source, lines 667-674](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L667-L674)

## 28 November | Shared command deadline, redacted outcomes and conservative group settlement

[Archived source, lines 675-680](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L675-L680)

## 28 November | Bounded Chrome transfer worker and partial acquisition evidence

[Archived source, lines 681-688](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L681-L688)

## 28 November | Transfer replacement fence, exact browser receipts and concrete host holds

[Archived source, lines 689-698](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L689-L698)

## 28 November | Owner-approved isolated ReportLab 5.1.2 projections and metadata holds

[Archived source, lines 699-708](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L699-L708)

## 28 November | ReportLab URL and finite staged facts scope

[Archived source, lines 709-718](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L709-L718)

## 28 November | Retained evidence and reduced static inspection decision

[Archived source, lines 719-726](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L719-L726)

## 28 November | Owner-approved reduced static receipt and custody binding preparation

[Archived source, lines 727-736](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L727-L736)

## 28 November | Reduced static synthetic witness and host method decision

[Archived source, lines 737-744](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L737-L744)

## 28 November | Owner-approved read-only cgroup feasibility preparation

[Archived source, lines 745-752](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L745-L752)

## 28 November | Exact inert cgroup activation and terminal disarm projection

[Archived source, lines 753-760](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L753-L760)

## 28 November | Cgroup trigger audit and exact execution decision

[Archived source, lines 761-768](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L761-L768)

## 28 November | Owner-authorised one-use hosted cgroup feasibility observation

[Archived source, lines 769-772](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L769-L772)

## 28 November | One-use cgroup observation terminal receipt and disarm

[Archived source, lines 773-780](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L773-L780)

## 28 November | Owner-approved isolated method evaluation and system-manager projection

[Archived source, lines 781-790](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L781-L790)

## 28 November | Disarmed system-manager launcher and upstream transient property correction

[Archived source, lines 791-800](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L791-L800)

## 28 November | Generated observer lifecycle witness and exact hosted identity hold

[Archived source, lines 801-810](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L801-L810)

## 28 November | Owner-approved Managed Hosted Tool Assurance and disarmed consolidated candidate

[Archived source, lines 811-832](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L811-L832)

## 28 November | Managed hosted assurance exact bounded activation decision

[Archived source, lines 833-842](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L833-L842)

## 28 November | Owner-authorised one-use managed hosted assurance fixture

[Archived source, lines 843-846](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L843-L846)

## 28 November | Managed hosted assurance terminal refusal and one-use disarm

[Archived source, lines 847-864](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L847-L864)

## 28 November | Upstream-backed pristine slice admission correction

[Archived source, lines 865-874](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L865-L874)

## 28 November | Full pristine regression and fresh inert execution decision

[Archived source, lines 875-880](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L875-L880)

## 28 November | Owner-authorised pristine isolated fixture once

[Archived source, lines 881-884](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L881-L884)

## 28 November | Pristine fixture terminal manager refusal and one-use disarm

[Archived source, lines 885-902](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L885-L902)

## 28 November | Manager stderr correction preparation and scoped generated checks

[Archived source, lines 903-910](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L903-L910)

## 28 November | Full quiet correction regression and fresh inert execution decision

[Archived source, lines 911-916](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L911-L916)

## 28 November | Owner-authorised quiet isolated fixture once

[Archived source, lines 917-920](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L917-L920)

## 28 November | Quiet fixture terminal nonzero manager exit and one-use disarm

[Archived source, lines 921-938](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L921-L938)

## 28 November | Upstream-backed namespace A/B diagnostic preparation

[Archived source, lines 939-946](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L939-L946)

## 28 November | Disarmed A-only diagnostic attempt collector and cleanup preparation

[Archived source, lines 947-952](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L947-L952)

## 28 November | Integrated A-only namespace diagnostic and fresh inert binding

[Archived source, lines 953-960](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L953-L960)

## 28 November | Owner-authorised original namespace A diagnostic once

[Archived source, lines 961-964](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L961-L964)

## 28 November | Namespace A diagnostic confirmed 226; cleanup timeout and one-use disarm

[Archived source, lines 965-982](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L965-L982)

## 28 November | Upstream-backed failed-unit cleanup semantics and owner decision

[Archived source, lines 983-988](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L983-L988)

## 28 November | Owner-approved A cleanup correction and inert execution binding

[Archived source, lines 989-996](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L989-L996)

## 28 November | Owner-authorised exact namespace A cleanup once

[Archived source, lines 997-1000](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L997-L1000)

## 28 November | Namespace A cleanup terminal 226 with complete owned failure cleanup and one-use disarm

[Archived source, lines 1001-1018](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1001-L1018)

## 28 November | Read-only namespace B equivalence assessment and bounded preparation proposal

[Archived source, lines 1019-1032](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1019-L1032)

## 28 November | Owner-approved detached B private-runtime preparation and targeted regression

[Archived source, lines 1033-1044](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1033-L1044)

## 28 November | Combined B generated regression pass and exact inert execution binding

[Archived source, lines 1045-1054](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1045-L1054)

## 28 November | Owner-authorised exact namespace B private runtime once

[Archived source, lines 1055-1058](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1055-L1058)

## 28 November | Namespace B startup observed, cgroup mount-count refusal and one-use disarm

[Archived source, lines 1059-1076](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1059-L1076)

## 28 November | Owner-approved B topology correction and combined regression

[Archived source, lines 1077-1090](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1077-L1090)

## 28 November | Owner-authorised exact namespace B topology once

[Archived source, lines 1091-1094](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1091-L1094)

## 28 November | Topology B startup observed, shared cgroup refusal and one-use disarm

[Archived source, lines 1095-1112](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1095-L1112)

## 28 November | Owner-approved PRODUCT-FIRST V2 architecture and continuation consolidation

[Archived source, lines 1113-1118](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1113-L1118)

## 28 November | PRODUCT-FIRST V2 finite design disposition

[Archived source, lines 1119-1122](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1119-L1122)

## 28 November | Owner-approved E2 and R06 preparation and readiness holds

[Archived source, lines 1123-1126](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1123-L1126)

## 28 November | Owner-held E2 assets confirmed and R06 evidence unavailable

[Archived source, lines 1127-1130](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1127-L1130)

## 28 November | Product-first V2 performance and footprint directive consolidated

[Archived source, lines 1131-1134](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1131-L1134)

## 28 November | O1 audit selects one version-bound Explore snapshot

[Archived source, lines 1135-1138](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1135-L1138)

## 28 November | Explore detached implementation recovered and regression route bounded

[Archived source, lines 1139-1142](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1139-L1142)

## 28 November | Owner-approved isolated Explore source-only binding prepared

[Archived source, lines 1143-1146](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1143-L1146)

## 28 November | Owner authorises one isolated Explore source regression

[Archived source, lines 1147-1150](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1147-L1150)

## 28 November | Isolated Explore source regression succeeds and is disarmed

[Archived source, lines 1151-1154](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1151-L1154)

## 28 November | Owner-approved Qwen3 0.6B finite preparation NO-GO

[Archived source, lines 1155-1164](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1155-L1164)

## 28 November | Universal Local AI direction and audit decision

[Archived source, lines 1165-1168](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1165-L1168)

## 28 November | DLA-A metadata review and evaluation hold

[Archived source, lines 1169-1172](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1169-L1172)

## 28 November | Owner-approved DLA Stage 1 isolated source candidate

[Archived source, lines 1173-1182](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1173-L1182)

## 28 November | DLA Stage 1 private listener source and disarmed regression binding

[Archived source, lines 1183-1192](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1183-L1192)

## 28 November | Owner authorises one isolated DLA Stage 1 source regression

[Archived source, lines 1193-1196](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1193-L1196)

## 28 November | DLA Stage 1 isolated source regression passed and disarmed

[Archived source, lines 1197-1202](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1197-L1202)

## 28 November | DLA independent runtime archive inspection preparation

[Archived source, lines 1203-1214](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1203-L1214)

## 28 November | Owner authorises one independent DLA runtime archive inspection

[Archived source, lines 1215-1218](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1215-L1218)

## 28 November | DLA independent archive inspection refused and disarmed

[Archived source, lines 1219-1224](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1219-L1224)

## 28 November | Product-first DLA course correction and pinned Windows runtime rights concern

[Archived source, lines 1225-1234](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1225-L1234)

## 28 November | Finite DLA build readiness hold and Local analytics coverage candidate

[Archived source, lines 1235-1244](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1235-L1244)

## 28 November | Local ODIN explicit dataset version binding candidate

[Archived source, lines 1245-1254](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1245-L1254)

## 28 November | Consolidated P4 product candidate and Directive 01 hold

[Archived source, lines 1255-1264](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1255-L1264)

## 28 November | DEV-VM-01 owner adoption and consolidated batch preparation

[Archived source, lines 1265-1272](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1265-L1272)

## 28 November | DEV-VM-01 S1 exact static inspection binding

[Archived source, lines 1273-1280](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1273-L1280)

## 28 November | DEV-VM-01 S1 owner-approved write-ahead

[Archived source, lines 1281-1284](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1281-L1284)

## 28 November | DEV-VM-01 S1 static inspection PASS and disarm

[Archived source, lines 1285-1290](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1285-L1290)

## 28 November | DEV-VM-01 S2 exact static projections and mounted test source

[Archived source, lines 1291-1300](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1291-L1300)

## 28 November | DEV-VM-01 mounted dataset version transition test source

[Archived source, lines 1301-1308](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1301-L1308)

## 28 November | DEV-VM-01 C5 closure focus and font witness rebind

[Archived source, lines 1309-1316](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1309-L1316)

## 28 November | DEV-VM-01 consolidated held source overlay and input binding

[Archived source, lines 1317-1324](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1317-L1324)

## 28 November | DEV-VM-01 disarmed functional driver and Windows-first workflow

[Archived source, lines 1325-1332](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1325-L1332)

## 28 November | DEV-VM-01 PDFium notice discrepancy resolved and remaining actual-use holds

[Archived source, lines 1333-1382](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1333-L1382)

## 28 November | DEV-VM-01 affected Pillow projection hold and finite evidence decision

[Archived source, lines 1383-1392](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1383-L1392)

## 28 November | DEV-VM-01 corrected Windows Pillow artifact inspected

[Archived source, lines 1393-1400](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1393-L1400)

## 28 November | DEV-VM-01 S2 two-wheel static source prepared

[Archived source, lines 1401-1406](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1401-L1406)

## 28 November | DEV-VM-01 S2 targeted two-wheel write-ahead

[Archived source, lines 1407-1410](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1407-L1410)

## 28 November | DEV-VM-01 S2 targeted inspection terminal refusal and disarm

[Archived source, lines 1411-1422](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1411-L1422)

## 28 November | DEV-VM-01 S2 font refusal reproduced and disarmed correction

[Archived source, lines 1423-1460](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1423-L1460)

## 28 November | DEV-VM-01 fresh corrected S2 static inspection write-ahead

[Archived source, lines 1461-1464](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1461-L1464)

## 28 November | DEV-VM-01 corrected S2 static inspection pass and disarm

[Archived source, lines 1465-1474](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1465-L1474)

## 28 November | DEV-VM-01 S2 applicability review and corrected Pillow lock projections

[Archived source, lines 1475-1488](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1475-L1488)

## 28 November | Owner-directed fixed three-milestone C5 closure documentation audit

[Archived source, lines 1489-1494](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1489-L1494)

## 28 November | DEV-VM-01 corrected Pillow delivery and coordinated lock binding

[Archived source, lines 1495-1504](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1495-L1504)

## 28 November | DEV-VM-01 Windows PDFium publisher build and intended-use applicability

[Archived source, lines 1505-1514](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1505-L1514)

## 28 November | DEV-VM-01 exact ReportLab source reconciliation and new publisher security fixes

[Archived source, lines 1515-1537](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1515-L1537)

## 28 November | DEV-VM-01 managed-tool observation and version binding

[Archived source, lines 1538-1547](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1538-L1547)

## 28 November | DEV-VM-01 consolidated readiness decision and restored mandatory fixtures

[Archived source, lines 1548-1557](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1548-L1557)

## 29 November | DEV-VM-01 exact target overlay and numerical advisory disposition

[Archived source, lines 1558-1569](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1558-L1569)

## 29 November | DEV-VM-01 exact font notice digest evidence and remaining decision

[Archived source, lines 1570-1585](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1570-L1585)

## 29 November | Owner selects controlled ReportLab 5.1.2 synthetic applicability route

[Archived source, lines 1586-1597](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1586-L1597)

## 29 November | Consolidated C5 execution authorisation and existing source regression write-ahead

[Archived source, lines 1598-1603](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1598-L1603)

## 29 November | Source regression zero-job syntax refusal corrected

[Archived source, lines 1604-1609](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1604-L1609)

## 29 November | Actual source regression failure and canonical checkout correction

[Archived source, lines 1610-1615](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1610-L1615)

## 29 November | Actual checkout correction result and canonical wheelhouse fixture correction

[Archived source, lines 1616-1621](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1616-L1621)

## 29 November | Windows existing source regression 28 of 28 pass and disarm

[Archived source, lines 1622-1627](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1622-L1627)

## 29 November | Owner delegates C5 closure autonomy; four missing input facts write-ahead

[Archived source, lines 1628-1633](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1628-L1633)

## 29 November | Actual primary font digest and two Windows numerical component receipts

[Archived source, lines 1634-1641](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1634-L1641)

## 29 November | Correct specific SciPy diagnostic failure with standard PE tooling

[Archived source, lines 1642-1645](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1642-L1645)

## 29 November | SciPy standard tool compatibility refusal and stop standalone diagnostics

[Archived source, lines 1646-1651](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1646-L1651)

## 29 November | Owner-directed staged pipeline refactor and source regression write-ahead

[Archived source, lines 1652-1657](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1652-L1657)

## 29 November | Staged pipeline correction and 45 Windows source checks pass

[Archived source, lines 1658-1663](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1658-L1663)

## 29 November | Exact font digest correction and retained Chrome identity binding

[Archived source, lines 1664-1671](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1664-L1671)

## 29 November | Conditional Chrome route implementation and targeted source regression write-ahead

[Archived source, lines 1672-1677](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1672-L1677)

## 29 November | Conditional Chrome route six source tests pass and disarm

[Archived source, lines 1678-1683](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1678-L1683)

## 29 November | Owner-directed consolidated readiness evidence and npm digest correction

[Archived source, lines 1684-1687](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1684-L1687)

## 29 November | Consolidated readiness macro success and exact scoped functional binding

[Archived source, lines 1688-1695](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1688-L1695)

## 29 November | Original consolidated functional execution write-ahead

[Archived source, lines 1696-1699](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1696-L1699)

## 29 November | Functional Windows probe failure reconciled and exact correction retained

[Archived source, lines 1700-1703](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1700-L1703)

## 29 November | Corrected Windows environment functional transaction write-ahead

[Archived source, lines 1704-1707](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1704-L1707)

## 29 November | Corrected functional transaction early exit reconciled

[Archived source, lines 1708-1711](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1708-L1711)

## 29 November | Exact Windows early-exit isolation write-ahead

[Archived source, lines 1712-1715](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1712-L1715)

## 29 November | Windows tree guard truncation isolated and corrected

[Archived source, lines 1716-1719](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1716-L1719)

## 29 November | Owner-approved full-tree corrected functional execution write-ahead

[Archived source, lines 1720-1723](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1720-L1723)

## 29 November | Full-tree transaction reaches acquisition; curl response framing defect

[Archived source, lines 1724-1727](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1724-L1727)

## 29 November | Direct curl multiline response correction and source regression write-ahead

[Archived source, lines 1728-1731](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1728-L1731)

## 29 November | Curl response framing correction verified; bounded functional reactivation held

[Archived source, lines 1732-1735](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1732-L1735)

## 29 November | Owner-approved curl-corrected functional execution write-ahead

[Archived source, lines 1736-1739](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1736-L1739)

## 29 November | Curl-corrected functional transaction refuses Pillow publisher status

[Archived source, lines 1740-1743](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1740-L1743)

## 29 November | Pillow status framing correction source regression write-ahead

[Archived source, lines 1744-1747](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1744-L1747)

## 29 November | Pillow status parser regression passes; corrected functional binding held

[Archived source, lines 1748-1751](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1748-L1751)

## 29 November | Owner-approved Pillow-corrected functional execution write-ahead

[Archived source, lines 1752-1755](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1752-L1755)

## 29 November | Pillow-corrected functional run reaches native verification refusal

[Archived source, lines 1756-1759](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1756-L1759)

## 29 November | PDFium binding source regression write-ahead

[Archived source, lines 1760-1763](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1760-L1763)

## 29 November | PDFium binding source regression passes; exact functional proposal held

[Archived source, lines 1764-1767](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1764-L1767)

## 29 November | Owner-approved PDFium-bound functional execution write-ahead

[Archived source, lines 1768-1771](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1768-L1771)

## 29 November | PDFium-bound functional run passes Stage A and partial Stage B

[Archived source, lines 1772-1775](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1772-L1775)

## 29 November | Legacy pagination diagnostics source regression write-ahead

[Archived source, lines 1776-1779](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1776-L1779)

## 29 November | Legacy pagination diagnostics source regression passes; functional proposal held

[Archived source, lines 1780-1783](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1780-L1783)

## 29 November | Owner-approved pagination diagnostic functional execution write-ahead

[Archived source, lines 1784-1787](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1784-L1787)

## 29 November | Legacy observation page assertion isolated

[Archived source, lines 1788-1791](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1788-L1791)

## 29 November | Legacy pagination geometry candidate preserved

[Archived source, lines 1792-1795](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1792-L1795)

## 29 November | Exact bounded BE-030 geometry diagnostic prepared

[Archived source, lines 1796-1799](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1796-L1799)

## 29 November | Approved BE-030 candidate refused before activation; exact import correction prepared

[Archived source, lines 1800-1803](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1800-L1803)

## 29 November | Owner-approved corrected BE-030 diagnostic execution write-ahead

[Archived source, lines 1804-1807](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1804-L1807)

## 29 November | BE-030 diagnostic proves header extraction mismatch on Windows

[Archived source, lines 1808-1811](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1808-L1811)

## 29 November | Held geometry-equivalent BE-030 test correction

[Archived source, lines 1812-1815](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1812-L1815)

## 29 November | Owner-approved BE-030 method and exact consolidated functional batch prepared

[Archived source, lines 1816-1819](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1816-L1819)

## 29 November | Owner-approved consolidated validation execution write-ahead

[Archived source, lines 1820-1823](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1820-L1823)

## 29 November | Consolidated geometry validation stopped at Pillow transport size limit

[Archived source, lines 1824-1827](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1824-L1827)

## 29 November | Temporary hybrid C5 development mandate proposed

[Archived source, lines 1828-1831](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1828-L1831)

## 29 November | HDP mandate adopted, independent initial jobs bound

[Archived source, lines 1832-1835](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1832-L1835)

## 29 November | Independent HDP run confirms both Pillow delivery sizes exceed pins

[Archived source, lines 1836-1839](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1836-L1839)

## 29 November | Stable Pillow metadata review and held consolidated execution proposal

[Archived source, lines 1840-1849](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1840-L1849)

## 29 November | Both exact original corrected Pillow artifacts recovered

[Archived source, lines 1850-1855](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1850-L1855)

## 29 November | Standard Development Mandate adopted and single entry point implemented

[Archived source, lines 1856-1861](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1856-L1861)

## 29 November | Standard same-job Pillow source build implementation

[Archived source, lines 1862-1867](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1862-L1867)

## 29 November | Source-build batch failed; owner-directed project deletion feature

[Archived source, lines 1868-1871](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1868-L1871)

### 29 November | Owner-approved project deletion preview published

[Archived source, lines 1872-1875](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1872-L1875)

### 29 November | Owner-directed integration into the existing Live Dev branch

[Archived source, lines 1876-1879](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1876-L1879)

### 29 November | Compact project management and deletion UX

[Archived source, lines 1880-1883](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1880-L1883)

## 29 November | Owner confirms project manager; C5 source-build correction prepared

[Archived source, lines 1884-1887](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1884-L1887)

## 29 November | Owner-local C5 preparation and original Pillow cache recovered

[Archived source, lines 1888-1891](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1888-L1891)

## 29 November | Owner-local C5 Stage A implementation and approval

[Archived source, lines 1892-1895](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1892-L1895)

## 29 November | Local Stage A elevated-tab launcher correction

[Archived source, lines 1896-1899](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1896-L1899)

## 29 November | Owner-directed direct local Stage A execution

[Archived source, lines 1900-1903](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1900-L1903)

## 29 November | Local Stage A cached Pillow transport correction

[Archived source, lines 1904-1907](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1904-L1907)

## 29 November | Local Stage A PDFium primary notice correction

[Archived source, lines 1908-1911](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1908-L1911)

## 29 November | Owner-local Stage A functional success

[Archived source, lines 1912-1915](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1912-L1915)

## 29 November | Owner-approved local Stage B Python and report runner

[Archived source, lines 1916-1919](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1916-L1919)

## 29 November | Local Stage B subtest receipt correction and recovery

[Archived source, lines 1920-1923](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1920-L1923)

## 29 November | Local Stage B Python success and font validation preparation

[Archived source, lines 1924-1927](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1924-L1927)

## 29 November | Local font DNS timeout and bounded recovery

[Archived source, lines 1928-1931](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1928-L1931)

## 29 November | Local font context refusal and diagnostic continuation

[Archived source, lines 1932-1935](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1932-L1935)

## 29 November | Confirmed font context version mismatch and C5-specific correction

[Archived source, lines 1936-1939](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1936-L1939)

## 29 November | Owner-local font validation success; frontend prerequisites

[Archived source, lines 1940-1943](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1940-L1943)

## 29 November | Local frontend portable Node toolchain preparation

[Archived source, lines 1944-1947](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1944-L1947)

## 29 November | Owner-local portable Node success and frontend runner

[Archived source, lines 1948-1951](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1948-L1951)

## 29 November | Local frontend npm configuration collision and bounded recovery

[Archived source, lines 1952-1955](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1952-L1955)

## 29 November | Local frontend DefinitelyTyped archive-layout correction and cache continuation

[Archived source, lines 1956-1959](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1956-L1959)

## 29 November | Frontend successful build, post-build recovery and remaining execution-path review

[Archived source, lines 1960-1963](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1960-L1963)

## 29 November | Local frontend empty optional platform scope correction

[Archived source, lines 1964-1967](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1964-L1967)

## 29 November | Owner-reported local frontend pass and documentation consolidation

[Archived source, lines 1968-1971](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1968-L1971)

## 29 November | Windows final regression toolchain inventory and held acquisition preparation

[Archived source, lines 1972-1975](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1972-L1975)

## 29 November | Final toolchain acquisition approval and bounded input runner

[Archived source, lines 1976-1979](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1976-L1979)

## 29 November | Owner-reported final toolchain metadata and PowerShell archive pass

[Archived source, lines 1980-1983](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1980-L1983)

## 29 November | Final Rust metadata reconciliation and bounded component acquisition

[Archived source, lines 1984-1987](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1984-L1987)

## 29 November | Owner-reported Rust archive pass and isolated toolchain extraction preparation

[Archived source, lines 1988-1991](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1988-L1991)

## 29 November | Owner-reported toolchain extraction and original Windows final regression preparation

[Archived source, lines 1992-1995](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1992-L1995)

## 29 November | Windows final regression preflight refusal and bounded untracked-path recovery

[Archived source, lines 1996-1999](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L1996-L1999)

## 29 November | Windows final regression completed and uploaded evidence reconciled

[Archived source, lines 2000-2003](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2000-L2003)

## 29 November | Consolidated five hosted compatibility corrections prepared

[Archived source, lines 2004-2007](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2004-L2007)

## 29 November | Consolidated hosted execution binding prepared

[Archived source, lines 2008-2011](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2008-L2011)

## 29 November | Owner approves exact consolidated hosted execution

[Archived source, lines 2012-2015](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2012-L2015)

## 29 November | Approved consolidated hosted validation issued and observed

[Archived source, lines 2016-2019](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2016-L2019)

## 29 November | Consolidated hosted run failed at two concrete dependency blockers

[Archived source, lines 2020-2023](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2020-L2023)

## 29 November | Consolidated dependency correction and early preflight prepared

[Archived source, lines 2024-2027](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2024-L2027)

## 29 November | Exact preflight-corrected consolidated hosted binding prepared

[Archived source, lines 2028-2031](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2028-L2031)

## 29 November | Owner approves exact preflight-corrected consolidated hosted execution

[Archived source, lines 2032-2035](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2032-L2035)

## 29 November | Approved preflight-corrected hosted validation issued and observed

[Archived source, lines 2036-2039](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2036-L2039)

## 29 November | Linux early preflight terminal failure while Windows remains in flight

[Archived source, lines 2040-2043](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2040-L2043)

## 30 November | Windows hosted PASS preserved and Linux preflight failure reconciled

[Archived source, lines 2044-2047](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2044-L2047)

## 30 November | Linux-only standard APT correction and exact hosted binding prepared

[Archived source, lines 2048-2051](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2048-L2051)

## 30 November | Owner approves exact Linux-only authenticated APT execution

[Archived source, lines 2052-2055](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2052-L2055)

## 30 November | Approved Linux-only authenticated APT validation issued and observed

[Archived source, lines 2056-2059](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2056-L2059)

## 30 November | Linux APT and native build passed final backend regression errors

[Archived source, lines 2060-2063](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2060-L2063)

## 30 November | Linux backend regression traced to missing Explore route classification

[Archived source, lines 2064-2067](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2064-L2067)

## 30 November | Focused Linux fixture regression prepared without replay

[Archived source, lines 2068-2071](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2068-L2071)

## 30 November | Corrected Linux-only focused and final validation bound

[Archived source, lines 2072-2075](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2072-L2075)

## 30 November | Owner approves exact corrected Linux-only focused and final execution

[Archived source, lines 2076-2079](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2076-L2079)

## 30 November | Approved corrected Linux-only validation issued and observed

[Archived source, lines 2080-2083](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2080-L2083)

## 30 November | Corrected Linux backend passed; first browser execution failed

[Archived source, lines 2084-2087](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2084-L2087)

## 30 November | Intercepted browser-only diagnostic prepared

[Archived source, lines 2088-2091](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2088-L2091)

## 30 November | Owner approves exact intercepted browser-only diagnostic

[Archived source, lines 2092-2095](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2092-L2095)

## 30 November | Approved intercepted browser-only diagnostic issued and observed

[Archived source, lines 2096-2099](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2096-L2099)

## 30 November | Browser diagnostic stopped by full-profile acquisition guard

[Archived source, lines 2100-2103](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2100-L2103)

## 30 November | Browser diagnostic acquisition guard corrected and offline-tested

[Archived source, lines 2104-2107](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2104-L2107)

## 30 November | Owner approves corrected browser-only diagnostic

[Archived source, lines 2108-2111](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2108-L2111)

## 30 November | Corrected browser-only diagnostic issued and observed

[Archived source, lines 2112-2115](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2112-L2115)

## 30 November | Intercepted web-server environment conflict reconciled and correction prepared

[Archived source, lines 2116-2119](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2116-L2119)

## 30 November | Owner approves exact environment-corrected browser diagnostic

[Archived source, lines 2120-2123](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2120-L2123)

## 30 November | Environment-corrected browser diagnostic issued and observed

[Archived source, lines 2124-2127](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2124-L2127)

## 30 November | Intercepted browser diagnostic passes all 32 and full Linux validation prepared

[Archived source, lines 2128-2131](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2128-L2131)

## 30 November | Owner approves exact environment-corrected full Linux validation

[Archived source, lines 2132-2135](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2132-L2135)

## 30 November | Environment-corrected full Linux validation issued and observed

[Archived source, lines 2136-2139](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2136-L2139)

## 30 November | Full Linux final P4 browser failure reconciled and owner-directed halt

[Archived source, lines 2140-2143](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2140-L2143)

## 30 November | Owner resumes simplified C5 preparation; targeted P4 diagnostic bound

[Archived source, lines 2144-2147](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2144-L2147)

## 30 November | Owner approves exact targeted P4 diagnostic

[Archived source, lines 2148-2151](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2148-L2151)

## 30 November | Targeted P4 diagnostic issued and observed

[Archived source, lines 2152-2155](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2152-L2155)

## 30 November | Targeted P4 diagnostic passes 13 of 13; stop for evidence evaluation

[Archived source, lines 2156-2159](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2156-L2159)

## 30 November | P1 to P4 shared fixture isolation defect confirmed in source

[Archived source, lines 2160-2163](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2160-L2163)

## 30 November | Owner authorises narrow P1 to P4 fixture isolation preparation

[Archived source, lines 2164-2167](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2164-L2167)

## 30 November | Disarmed P1 to P4 fixture isolation correction prepared and verified

[Archived source, lines 2168-2171](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2168-L2171)

## 30 November | Owner authorises targeted P1 export to P4 validation preparation

[Archived source, lines 2172-2175](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2172-L2175)

## 30 November | Exact P1 export to P4 transition validation candidate held

[Archived source, lines 2176-2179](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2176-L2179)

## 30 November | Owner approves exact P1 export to P4 transition diagnostic

[Archived source, lines 2180-2183](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2180-L2183)

## 30 November | Exact P1 export to P4 transition diagnostic issued and observed

[Archived source, lines 2184-2187](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2184-L2187)

## 30 November | P1 export to P4 transition passes 15 of 15 and disarmed

[Archived source, lines 2188-2191](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2188-L2191)

## 30 November | Owner resumes consolidated C5 preparation after transition pass

[Archived source, lines 2192-2195](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2192-L2195)

## 30 November | Corrected original full Linux candidate held and Windows source delta assessed

[Archived source, lines 2196-2199](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2196-L2199)

## 30 November | Owner approves corrected consolidated Linux validation

[Archived source, lines 2200-2203](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2200-L2203)

## 30 November | Corrected consolidated Linux validation issued and observed

[Archived source, lines 2204-2207](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2204-L2207)

## 30 November | Original corrected consolidated Linux profile passes and disarmed

[Archived source, lines 2208-2211](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2208-L2211)

## 30 November | Exact matched Windows validation held after full Linux pass

[Archived source, lines 2212-2215](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2212-L2215)

## 30 November | Owner approves exact matching Windows validation

[Archived source, lines 2216-2219](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2216-L2219)

## 30 November | Exact matching Windows validation issued and observed

[Archived source, lines 2220-2223](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/8ad3d3137e34873820c258b960fa67873482db35/docs/ENGINEERING_DECISIONS_CURRENT.md?plain=1#L2220-L2223)

