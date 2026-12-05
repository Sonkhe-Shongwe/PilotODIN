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
