# PilotODIN | Codex Local handoff (M04)

15 December 2026. Final preparation macro. **Prepared, not execution-admitted.** Open in the existing PilotODIN checkout on Windows. Codex Local is the next executor, not a new grant. Do not start a hosted workflow or rebuild merely for documentation. Owner native-004 relaunch/build restriction remains active; no inferred approval from migration. Save work, close unnecessary applications selected by owner, keep terminal and required connectivity available before any separately authorised intensive work. R0, one heavy lane, original resource floors, rights/trust and actual settlement remain mandatory.

**Post-M04 rationalisation:** [phase and tooling decision](PILOTODIN_LOCAL_FIRST_RATIONALISATION_2026-12-15.md) owns the active versus historical route. The live branch now carries the exact M03 migration planner/guards and `odin plan EXACT_LIVE_HEAD EXACT_CANDIDATE` is the read-only source route, using a verified retained C5 interpreter only if present. Legacy local build, freezer, native integration and C5 QA mutation routes remain held; no ready-to-run replacement build pipeline is claimed. The [owner-adopted local-equivalent recovery method](PILOTODIN_PRODUCT_FIRST_IMPLEMENTATION_DIRECTIVE_CURRENT.md#15-december-2026--owner-adopts-local-equivalent-recovery-verification) now replaces hosted transport; all five actual predicates remain binding. Actual local qualification, gate evidence and execution authority remain separate.

## 1. Exact source custody

- Development branch feature/live-dev-workspace-20261023, prior verified checkpoint 56b5e4f2946557f3d5f52a6f0f373345f3d4e10c. For the actual handoff, independently verify the published live HEAD against ChatGPT's final receipt; do not use the prior checkpoint as latest. Live AGENTS/state are authoritative, never the older state on the candidate branch.
- Candidate [a683f938e6e7ff723be671058fd0bca478ad7076](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/a683f938e6e7ff723be671058fd0bca478ad7076), tree 283d7d20b742f4015fb39c6e91375d9443eac2ab, named ref archive/p4-local-first-product-20261215. M02 16 recovered product/regression blobs; M03 five tooling blobs. Candidate not promoted.
- Source stage utility [local_first_stage.py](continuation/local_first_stage.py), blob a50a381bb64c46df0bf216b8dbe80cbc4574c042, and [portable tests](continuation/test_local_first_stage.py), blob a4ec63ac046994b446676a8dec09d02da1c907b4. Nine synthetic local-Git tests passed on agent Linux: exact raw bytes, separate fresh workspaces, dirty checkout, wrong tree, owner halt, pending operation, unsafe names, case collisions and symlink entries. Actual candidate inventory: 667 normal blobs, 6,672,642 bytes, zero detected invalid names/modes or case collisions. No actual Windows stage, compile, launch or owner-machine test.
- M03 [receipt](PILOTODIN_P4_LOCAL_FIRST_MIGRATION_M03_2026-12-15.md) owns the earlier 8/8 binding, 7/7 planner and 25/25 correlation checks. No need to replay those as independent milestones.

## 2. Codex first action: lightweight qualification

Read AGENTS.md, CONTINUATION_STATE.json (compact validator view), this handoff, the 15 December local-first directive, current practical data-protection amendment and fixed register/scorecard. Verify live branch/candidate and all holds; inspect actual local branch and status, unpublished/untracked work, exact Git origin and trusted Git/config/hooks, .pilotodin-local ordinary directory/ignore scope, available toolchain, local dependency receipts, available RAM/commit and disk. Do not inspect private datasets, credentials or installed application data. Report observed identities and redacted counts, not paths/secrets. If dirty/diverged, missing dependency, unavailable scratch or unknown authority/settlement, stop at that exact boundary; preserve everything. First obtain applicable scope before owner-device mutation, stage, tests or builds; existing narrowly authorised Build Doctor only within its recorded scope. Do not use elevated privileges unless explicitly scoped.

Once owner-local Git update/staging is applicable, use this guarded PowerShell block from the existing repository root. Replace EXPECTED_LIVE_HEAD with the independently verified M04 publication SHA (or later exact live state after reconciling it). No force, reset, stash, deletion or new checkout. Do not run a block blindly.

```powershell
$ErrorActionPreference = 'Stop'
$branch = 'feature/live-dev-workspace-20261023'
$archive = 'archive/p4-local-first-product-20261215'
$expected = 'EXPECTED_LIVE_HEAD'
$candidate = 'a683f938e6e7ff723be671058fd0bca478ad7076'
$tree = '283d7d20b742f4015fb39c6e91375d9443eac2ab'
if ($expected -notmatch '^[0-9a-f]{40}$') { throw 'EXACT_LIVE_HEAD_REQUIRED' }
if ((git branch --show-current) -cne $branch -or $LASTEXITCODE -ne 0) { throw 'BRANCH' }
$dirty = @(git status --porcelain)
if ($LASTEXITCODE -ne 0 -or $dirty.Count -ne 0) { throw 'PRESERVE_LOCAL_WORK' }
git -c http.version=HTTP/1.1 fetch --no-tags origin "refs/heads/${branch}:refs/remotes/origin/${branch}" "refs/heads/${archive}:refs/remotes/origin/${archive}"
if ($LASTEXITCODE -ne 0) { throw 'FETCH_FAILED' }
if ((git rev-parse "refs/remotes/origin/$branch") -cne $expected -or $LASTEXITCODE -ne 0) { throw 'LIVE_REF_MISMATCH' }
if ((git rev-parse "refs/remotes/origin/$archive") -cne $candidate -or $LASTEXITCODE -ne 0) { throw 'CANDIDATE_REF_MISMATCH' }
if ((git rev-parse "${candidate}^{tree}") -cne $tree -or $LASTEXITCODE -ne 0) { throw 'CANDIDATE_TREE_MISMATCH' }
git merge-base --is-ancestor HEAD $expected
if ($LASTEXITCODE -ne 0) { throw 'LOCAL_DIVERGENCE' }
git merge --ff-only $expected
if ($LASTEXITCODE -ne 0 -or (git rev-parse HEAD) -cne $expected) { throw 'LIVE_HEAD_MISMATCH' }
$dirty = @(git status --porcelain)
if ($LASTEXITCODE -ne 0 -or $dirty.Count -ne 0) { throw 'PRESERVE_LOCAL_WORK' }
# End here if actual source staging is not within applicable authority.
# Once scoped, use an already verified Python interpreter; no install or new toolchain.
# Run from repository root, not the archive branch.
# python -B docs/continuation/local_first_stage.py --expected-head $expected --candidate $candidate --tree $tree
```

Stage helper creates a fresh ignored .pilotodin-local/migration-source-* directory, copies only the eight source roots (backend, frontend, desktop, tests, contracts, third_party, examples, fixtures) as canonical Git blobs, verifies each SHA-1 and records SHA-256 and size. Excludes governance, workflows, local tools, dependency trees and product data. No checkout/filter conversion, no links, no overwrite, no launch. Expected SOURCE_STAGE_VERIFIED, files=667, bytes=6672642; manifest SHA256 and relative workspace returned. Absence of receipt means no valid stage; preserve partial workspace, don't reuse unknown output. This is a source subset, not a full production kit. Additional test/QA assets must be selected with exact pins, not copied blindly. No source-stage success equals a native acceptance.

## 3. Shortest conditional route to 06.4 and 07.2

Before expensive ordinary native integration, satisfy the adopted local-equivalent five-predicate engineering gate. Bind actual candidate-specific plan and receipts; reuse historical proof only at its verified compatible scope. Consolidate actual recovery proof with the named product prerequisite where possible; no separate hosted campaign, synthetic substitution or automatic replay.

Actual authority and existing incident disposition are mandatory before any consequential step. Do not run the old rapid_local_reuse.py or rapid_local_frontend_build.py against obsolete hosted pins; M03 candidate explicitly holds those entry points during migration. The historical rapid_local_native_integration.py still binds frontend-001 and packaged-003, and native-004 hold; never bypass or remove those guards. Source stage and this plan are not a replacement qualified native pipeline. Prefer focused, source-specific corrections to existing recipes after inspection, not a second framework.

| Stage | Concrete next action after applicable admission | Evidence and stop |
| --- | --- | --- |
| A | Inspect exact existing Python/Node/npm/Rust/MSVC and WebView2 versions; no install or downloads. Verify locked dependency inputs and available bytes, rights and actual ownership. Compare exact Git stage to retained manifests and recipe. Use existing offline Build Doctor only within narrow approval. | Report actual versions/lock digests, capacity and compatibility. Missing or ambiguous input stops its component. |
| B | In staged source, use existing admitted Python environment; scope TEMP/TMP/TMPDIR, PILOTODIN_HOME and pytest basetemp to a fresh owned directory in ignored workspace, scrub inherited app/provider/Python settings. Start focused correlation and CF04 quality transaction tests (tests/test_correlation_matrix.py, tests/test_cf04_quality_commit_transaction.py). No owner files. Then separately scoped workspace boundary and desktop-runner process tests only when their synthetic subprocess authority and settlement method are admitted. | Exact test identities, first failure, independent source/endpoint bytes and known process settlement. Stop on unexpected test environment or unsafe/unknown lifecycle. |
| C | Frontend: unchanged package.json, lock, verifier; verify installed lock metadata, stage existing dependency copies using reviewed original staging recipe (no junctions, 1 GiB/120s copy bound); use admitted Node with direct verifier, TypeScript --noEmit and Vite production build into candidate-specific output. Python engine: existing freezer recipe and dependency environment are only prospective reuse; source changed. Freeze once only after resource/authority checks and current recipe binding, no fresh install; don't run the old smoke/launch by implication. | Retain candidate tree, source/lock/toolchain/recipe/rights/producer identity and per-file SHA256/size, build result and independent process settlement. No old binary substitution. |
| D | Rust: Cargo.lock/Toml/build.rs/vendored shell unchanged, source changed. Preserve verified registry cache; use pinned 1.99.1 x86_64-pc-windows-msvc only if observed, CARGO_NET_OFFLINE=true, CARGO_BUILD_JOBS=1, --locked/--offline or --frozen as applicable. No native build/relaunch on owner machine while incident hold applies. Review candidate-specific sidecar/config/staging and existing private-use kit binding before any separately authorised compile. | Actual focused publication contract, retained dependency and current source manifest, scoped resources and independent settlement. No automatic reuse of previous desktop/engine/frontend binaries or old kit. |
| E | After incident disposition and actual local authority, qualify current uninstrumented kit and one real independent 06.4 application-level protection witness, then 07.2 import/Quality/refusal/restore/close/reopen journey (coordinate shared evidence rather than repeat whole build). | Independently match original/protected endpoint identity and bytes, no unsafe overwrite or redirect, versioned changes only, observed owned lifecycle, applicable resource/trust/rights and complete settlement. Retain first failure; no automatic retry. |

Dependency comparison M03: frontend 6 changed paths, backend 3, Rust/third_party 8; checked dependency pins unchanged, not local byte proof. Exact lock Git blobs: npm 5ee5736f9672e117c981b97446376cfb907d27c6, Cargo f635ba1f8257266c242429e2b44ae94b039329b9, Python requirements c3f0978a31913c60f88a21d6af277260402bfbe4, test requirements 3254e52ba68ce80e46b663f6d9291dc134d8271c. Reuse installed dependencies only when actual identity is established. Preserve historical results and accepted baselines. No paid resources, model generation/training, installer, release, public binary transfer, security changes or new formal methods. No automatic advancement to P5.

Order checked using existing validateIntegrationPlan against a conditional illustrative 06.4 plan: ["head","authority","source","lock","host","licence","image","rights","resource","reuse_identity","focused_changed_contracts","verified_dependencies_only","affected_outputs","host_at_use","rights_at_use","resource_at_use","06.4_integrated_protection","independent_actual_witness","retain_outcomes_and_settlement"]. Structural check passed; no guard observation or execution admission. Rebind the actual plan to current HEAD, candidate and actual execution recipe, not this stage helper, before any expensive work; do not run if actual authority/guards absent.

## 4. Handoff completion and evidence

M04 preparation complete 4/4. Local machine uninspected; actual checkout/toolchain/capacity/rights and execution admission unknown. First executable objective is the read-only local qualification and exact owner/incident boundary review; request only precise missing authority after that. Source staging after applicable scope. Report actual results, record candidate-specific evidence and exact failure/settlement; return to ChatGPT with sanitised results or use existing explicitly previewed evidence publication only within scope. 06.4 first measurable checkpoint; 07.2 next, R02.5 first official target. P4 14/20, source 15/17, packages 2/12 passed (0 exceptions), package 06 3/4 and 07 1/5; parked Resume Engine engineering 6/10, actual 2/5. Zero formal points earned or reopened. No remaining preparation macro; actual phase-closure NEXT count is not forecastable. M01–M03 receipts preserved in evidence navigation and exact Git history.
