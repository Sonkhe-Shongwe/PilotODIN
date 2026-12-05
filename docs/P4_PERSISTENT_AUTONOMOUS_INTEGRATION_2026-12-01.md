# P4 | Persistent autonomous investigation integration

1 December 2026. Operation P4-PERSISTENT-AUTONOMOUS-INTEGRATION-20261201. [Owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-persistent-autonomous-investigation-integration). Finite source integration and synthetic validation. No new hosted execution, native/model inference, CPU, installer, release or acceptance change.

## Candidate

Detached candidate 3774b5f771347b17ac940af377d58a791fe2a02e, tree c2c3e40cb5c77adec012b70110f80869dd11d5f3, parent 06ce8e05277b701b369b9a9d931ad87b41b4066e. Existing verified product baseline 4a6ba50a5a39200fabfdfb06669ca8142cce807d remains unchanged; prior hosted 49/49 evidence is not transferred. Seven changed files and unchanged existing registry:

- backend/autonomous_analysis.py: 28686df95aa597bd3490211610d9d2801ab01484
- backend/persistent_analysis.py: d8d3b5c0fd763ef4f2cd17b077293974bef7a017
- backend/autonomy.py: ac0483a7d0b0fe0362fb6b741f39020f45d7a1b9
- backend/reports.py: 2ac24b1291bc12496f04049f78d21979c0f5cc2e
- frontend/src/InvestigationCanvas.tsx: fb68f2db33ec92df3c499af1f0d077819e3b7c27
- tests/test_p4_autonomous_analysis.py: c53af457f403b93388b1d4c5035e26422d07ba8e
- tests/test_p4_persistent_analysis.py: 9097d8212b24e9b6a4357c838f2de6879ed653a4
- backend/verified_answers.py: 273bc8fbe6971c9fbb51389dfdc62c6543b2fa79

The existing owned autonomy supervisor gets an explicit deterministic mode selected by the case-sensitive objective prefix "Deterministic: ". The existing start/consent/offline-inference-enabled and owned-session gates remain unchanged. Unsupported explicit objectives refuse rather than fall back to a model. Ordinary model/manual behaviour is retained; legacy starts/resumes cannot run deterministic mode. Owned preparation compiles the supported plan under DATA admission, rechecks version, project, objective and lifecycle under writer transaction, and publishes the queued run plus first proposed journal step atomically. Mode and typed plan are bound into existing journal entries, no new tables or migrations. Resume refuses mode drift.

One synchronous advance per existing DATA lease. Verified registry performs calculations; previous receipts are revalidated against project/version, plan/ordinal, exact journal/execution key, aggregate fact contracts and SHA-256 content identity. Cancellation/version/lifecycle/unchanged journal fenced before publication. Existing evidence_v1 and odin_run_steps records committed together with next pending step or terminal status; rollback prevents half-completed step. Resume reads the next pending step, not completed computations; no automatic retry. A 60-second cooperative worker invocation deadline and existing step budget apply; no preemptive cancellation. Prior data and receipts retained on incomplete or interrupted runs. All three original deterministic families supported, no native/model calls.

Canvas candidate labels verified_analysis evidence explicitly and displays aggregate facts; report collection and evidence options exclude this new type until report rendering contract is supported. Manual tool allowlist unchanged. Existing UI objective field accepts the explicit prefix, not a new route or a new permission bypass.

## Verification

Local disposable Linux Python 3.13.5, pandas 2.2.3. Exact planner/adapter and both test-file blobs match locally verified files. Exact verified_answers.py matches prior live registry blob; isolated existing analytics/explore helper extracts and storage sentinel as in prior source receipt. Real SQLite disposable databases with matching journal column contracts and uniqueness constraint, trusted host dependency doubles, not production full schema/FK/lifecycle or actual DATA coordinator. **26/26 selected unittest methods passed** in final run 0.285 seconds (not product latency): 14 prior objective tests and 12 new persistence tests. New tests cover durable completion/reopen, interrupted continuation without duplicate, cancellation and stale version during calculation before receipt, archive refusal, partial budget/no replay, deadline before calls, corrupted and foreign receipts, objective drift, transaction rollback via failing SQLite trigger, explicit-mode refusal. Generated frames unchanged; no downloads/model/CI. Source/test compilation performed locally for adapter; exact imports retested after package/top-level compatibility patch. All eight listed Git identities verified at candidate. Unique source-anchor patch checks for actual supervisor, reports and canvas. Actual supervisor _owned_identity/_owned_prepare extract 5126 characters FNV-1a 1e2480ee and dispatch 623 characters c88da86c inspected; not executed in full application.

## Limits and next action

No actual full app or owned resource-supervisor end-to-end execution, UI typecheck/build, report route test, production schema/FK or restart/recovery test; simulated interruption uses durable DB status transition and reopened connections, not process kill. The new module uses the existing trusted version/lease/quality contracts and does not independently authenticate snapshot bytes; hashes are integrity identifiers, not signatures. Deadline is per invocation and cooperative. Refusal after budget exhaustion preserves evidence; resume cannot silently increase budget. Three strict quoted objective families, not unrestricted adaptive planning. Candidate remains detached pending targeted full-app integration and UI/report regression. Next prepare and execute exact targeted synthetic owned-start/resume/cancel/version/resource/report regression under applicable authority; include existing manual/model-route tests and frontend typecheck, no actual inference or model downloads. No product promotion until reviewed test evidence. P4 official 14/20, source 15/17, C5 scoped 8/8 unchanged. R0 target, no paid resource requested, billing unverified.
