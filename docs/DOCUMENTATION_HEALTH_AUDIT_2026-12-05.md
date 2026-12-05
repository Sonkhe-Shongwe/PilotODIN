# PilotODIN | Documentation health baseline and consolidation audit

5 December 2026. Verified branch HEAD 74d94f00647361f1f056d01a09a9d72d6751ca26, tree 7160b068c03bac5d5f25e4e3a8efbccbbb3fa30b. Owner requested documentation audit/health and adoption of GitHub Actions directive. Scope: full tracked-tree inventory, targeted active navigation/state/scorecard/authority and relevant workflow review, not semantic certification of every historical document or external master. No product code or workflow execution.

## Findings and baseline health

728 files under docs/ (501 Markdown; 725 text-format files, 11,578,255 bytes); 146 workflow YAML definitions. State 254,330 bytes against 262,144-byte validator cap (97.02%, 7,814 remaining). All 929 state path occurrences exist in tree, including 905 path/blob pairs (574 match live tree, 331 differ, zero missing). Nonmatching historical pins are not broken links or evidence of corruption. Active task.read 6/7 current blob matches; old workspace reuse authority anchor remains in current policy. Eight sampled core documents, 288 relative Markdown link occurrences, zero missing local targets (path-only, not comprehensive anchor/external checks). Scorecard 20 unique rows, 14 earned and six open; source sums 15/17, C5 8/8. Zero pending operations/runs, latest operation reconciled, conditional C5-HDP-01 retained under hold, 90 detached refs. Connector cannot prove owner-local state, detached object retention or billing. Existing validator accepts blocked action kinds OWNER_DECISION/MISSING_EVIDENCE/MISSING_ACCESS/RECONCILE, but state used HOLD; correct without broadening authority.

Provisional weighted rubric: 0 absent, 1 weak, 2 partial, 3 mostly sound, 4 fully demonstrated within dimension. Evidence-limited heuristic, not product/acceptance score.

| Dimension | Weight | Rating /4 | Weighted points | Basis |
| --- | ---: | ---: | ---: | --- |
| Accuracy/source alignment | 20 | 2 | 10 | M1 partial witness missing from active status/roadmap |
| Consistency | 15 | 2 | 7.5 | HOLD schema conflict and stale active pin |
| Continuation readiness | 15 | 2 | 7.5 | Entry point works but invalid action/cap pressure |
| Maintainability | 10 | 1 | 2.5 | Large state and current-named historical ledgers |
| Evidence integrity | 10 | 3 | 7.5 | Scope-separated evidence, matching score; local proof limited |
| Requirements traceability | 10 | 3 | 7.5 | Original E/W mapping; external master not re-audited |
| Discoverability | 10 | 3 | 7.5 | Canonical index and sampled links valid |
| Conciseness/redundancy | 5 | 1 | 1.25 | Accumulated history and references |
| Historical preservation | 5 | 3 | 3.75 | Immutable parent/pins, no all-object reachability check |
| Total | 100 | | 55 | Baseline estimate, not acceptance |

## Consolidation

Adopt cloud-first engineering/local-first product validation in existing phase policy and [product directive](./PILOTODIN_PRODUCT_FIRST_IMPLEMENTATION_DIRECTIVE_CURRENT.md#cloud-first-engineering-and-local-first-product-validation). Align AGENTS, README, index, status, roadmap, Live Dev and compatibility route with actual partial M1 result, consumed launch and current hold. Preserve formal scorecard. Compact only 24 historical fields (closed WSL authority, historical read list, old audit and compaction record); exact parent and JSON pointers in context.latest_compaction. Retain all active restricted authority, current M1/repair evidence, risks, product and detached custody. Replace active read list with current entry/authority/directive/audit/integration review. Fix blocked action kind. Existing validator retained; connector-equivalent checks rather than local Node execution. Working target <=220,000 UTF-8 bytes through safe future compaction, not a product criterion; never expand cap to hide growth.

## GitHub Actions disposition

| Definition reviewed | Finding/disposition |
| --- | --- |
| live-dev-smoke.yml | Manual Windows 20m, syntax/launcher checks and npm install; not exact lock-preserving setup or actual investigation composition. Candidate for selective Tier 1 consolidation after review. |
| live-dev-backend-tests.yml | Manual Windows 35m, requirements-test install, focused tests but no actual same Live Dev composition witness; reuse relevant tests with reviewed inputs. |
| frontend-compile.yml | Manual Windows 25m, lock guard/npm ci, tests/build; existing frontend starting point, review runner/action/input identity and rights. |
| build-e-verification.yml | Push/PR build-e, manual dispatch, two Windows jobs 35m each; not automatic feature-branch verification; broad, not routine. |
| c5-functional-source-regression-once.yml | Explicitly disarmed; historical, no reactivation. |

146 definitions counted, five inspected in detail; no complete enabled/trigger audit of remaining workflows. No workflow edits, dispatch, CI activation, acquisition or billing changes. R0 expenditure target remains; included allowance/spend-stop controls unverified. Standard runner targets are proposed, not measured. First intended CI use: narrow supervisor correction and actual serving-composition test before local handoff. Documentation checks in existing approved Tier 1, not another full CI. Formal acceptance unchanged.

## Next priorities

1. M1 supervisor correction remains primary and blocked pending explicit scoped resumption; verify hosted inputs, cost controls and exact CI scope first. No more owner-local troubleshooting until coherent candidate is verified.
2. Assess remaining workflow definitions as needed for consolidation; no blanket deletion. Original master, full anchors and historical semantics need on-demand review. No comprehensive semantic certification.
3. Every meaningful checkpoint validates active schema, pins, score, operation/authority and links; reuse existing validator, no new audit per minor edit. Re-score only against comparable evidence.


## Follow-up | 90% per-dimension target

Owner requests improvement so every dimension reaches 90%. Retain baseline rubric and require demonstrated evidence for each dimension, not an arbitrary 90% score. Verified pre-follow-up HEAD 36fd78fbf38a7182e017f6ceea7fb6954fb80597. Expanded checks: 461 relative link occurrences across 11 core documents, zero missing paths; 69 section anchors resolved in fetched targets, zero missing, 67 remaining target-anchor occurrences not checked. All five active pins and their heading anchors match. Actual original pure validator executed in connector isolate: state validation passes, but selfTests crashes on empty baseline product.verification. This is a real documentation-tool defect; correction seeds an independent synthetic valid run only for the two CI negative tests, adds invalid blocked-action kind negative test, retains existing validation and hard cap. No application code/CI execution.

Original owner-provided master reconstruction blueprint reopened: SHA-256 6a5774fcc6b400b651cd6b4142a407617ed0bf72cc391798008ffde3ef96e094; section 4 J1–J4, 14 W01–W10, 16/17 E-01–E-24 compared with roadmap. 34/34 IDs and four journeys represented; W03/W06/W07/W08 summary tightened, original full wording remains normative. This is a targeted scenario trace review, not certification of every paragraph, original screen inventory, external amendments or implementation. The original approval criteria and scorecard are unchanged.

Live-state contradictions corrected: primary and route still referenced consumed automatic offline M1; active task scope still described old connected run; context.protocol pin outdated. Refresh active route and pins. Archive explicitly historical isolated-mode object (all its execution bindings consumed or not executed), settled historical consumed records and older evidence index entries only with exact parent/JSON pointers. Do not archive active approvals or uncertain ops; retain current manual/repair records, risks, product and all 90 detached references. Sampled eight detached SHAs at evenly spaced indices 0/12/24/36/48/60/72/89; all eight retrievable at audit time, not a retention guarantee for all 90.

Workflow filename inventory: 4 general development, 52 C5, 5 P1, 6 P2, 2 P3, 71 P4, 6 other = 146. Classification only, not enabled/authority assessment. Five exact definitions previously reviewed. Keep prior directive, no automatic CI, new acquisition, workflow edit/dispatch, billing change or source development.

### Per-dimension exit evidence for >=90%

| Dimension | Required evidence to reach 4/4 (>=90% under retained scale) |
| --- | --- |
| Accuracy | Active claims source-/receipt-aligned, including explicit unverified/held conditions; relevant master and product source review |
| Consistency | State and authority agree; exact active pins and headings; no material contradiction across scoped current records |
| Continuation readiness | Pure validator and negative tests pass; one active task, known settlement, exact recovery and authority; repeatable fresh-session recovery |
| Maintainability | State below working target, scoped reading and explicit archive recovery; no redundant current authority; sustainable health process demonstrated |
| Evidence integrity | Scope-separated claim/receipt trace; material evidence available, no invented passes; source/run identities and limits |
| Requirements traceability | Original mandatory scenarios and journeys mapped with exact source identity; full relevant constraints and changes traceable |
| Discoverability | Core navigation paths and section anchors valid, canonical routes and exact historical recovery |
| Conciseness | Active context sized for routine use; closed history retrieved on demand; no duplicate authority or unnecessary new records |
| Historical preservation | Exact archived field recovery, all custody references retained, representative and ultimately complete required artifact/object retrieval verification |

No automatic 90% claim. Reassess using the same 0–4 scale and comparable verified evidence; all remaining scope limitations remain visible.

### Follow-up verification and disposition

Prepared candidate `f2c55e0b8e38e6a201aba81f461028c6533d5747` verified before publication. 466 relative Markdown link occurrences in the 11 reviewed documents, including the existing docs/archive directory target; zero missing paths. All 139 local section-link occurrences resolved across the reviewed targets (72 internal to core set, 67 across 18 additional target documents); zero missing headings using GitHub-style heading slug/explicit-anchor checks. All five active document fingerprints and section pins exact. Existing validator pure state function returns zero errors; corrected pure self-test suite passes 31/31 in the connector isolate using exact reviewed source. This is not an actual Node filesystem CLI execution, new CI run, or independent fresh-session recovery test.

Live state `193258` UTF-8 bytes (previous 229,844, initial 254,330), below 220,000 working target and 262,144 hard cap. Ten historical JSON fields/values recoverable at exact parent `36fd78fbf38a7182e017f6ceea7fb6954fb80597`, original state blob `fc7d11e64254df515a160317d40b636a4e6e1387`; all prior product/phase/operation/authority/unpublished/risk/pending records unchanged, current manual witness and repair unchanged. Full exact-SHA read-only retrieval of all 90 detached Git commit objects succeeded in five batches of 18. This verifies present retrieval, not permanent retention or complete binary/artifact recovery. Existing scorecard and original acceptance unchanged. Workflow definitions, CI authority and R0 controls unchanged.

Comparable provisional re-assessment (same baseline 0–4 rubric, not inflated to the requested target):

| Dimension | Baseline /4 | Follow-up /4 | Remaining evidence for 4/4 |
| --- | ---: | ---: | --- |
| Accuracy/source alignment | 2 | 3 | Complete relevant active source/receipt cross-check and unresolved claim review |
| Consistency | 2 | 3 | Full scoped semantic contradiction review, including conditional records |
| Continuation readiness | 2 | 3 | Independent fresh-session recovery and actual Node CLI witness |
| Maintainability | 1 | 3 | Sustain maintenance procedure at subsequent engineering checkpoints |
| Evidence integrity | 3 | 3 | Verify all material evidence and artifact availability, not just Git object identities |
| Requirements traceability | 3 | 3 | Expand original master comparison beyond 34 scenarios and four journeys to all material active requirements/amendments |
| Discoverability | 3 | 4 | Core navigation and its local section targets verified at this checkpoint; external/historical universe not certified |
| Conciseness/redundancy | 1 | 3 | Further reduce duplicate live context where safe and show stable routine reading budget |
| Historical preservation | 3 | 3 | 90/90 commit retrieval and archived field recovery verified; independent full artifact/restore and durability proof still absent |
| Weighted score | 55% | 77.5% | At least 90% in every dimension remains a target, not achieved |

Keep this assessment scoped; 4/4 is required by the adopted rubric to exceed 90%. Do not change scales or grant credit merely because new documents exist. Do not turn document health into a blocker on product work beyond material continuity defects; apply remaining checks alongside authorised delivery. The cloud-first engineering directive remains adopted; no workflow dispatch or automatic scheduling, no application code changes, no new spend or acceptance credit. The M1 correction is still held pending explicit scoped resumption.
