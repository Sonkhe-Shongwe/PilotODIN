# P4 | Autonomous multi-step analytical intelligence source

1 December 2026. Operation P4-AUTONOMOUS-MULTISTEP-SOURCE-20261201. [Owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-autonomous-multi-step-analytical-intelligence-source). Finite source and generated-fixture validation only. No live product activation, new CI/dependency acquisition, model/native inference, CPU, installer, acceptance or phase changes.

## Exact source and implementation

Detached candidate 9910ed4af00b51aa33e6a8ec90c3fbe593a96e67, tree e69b6b7577dc098045329d2db5eb9e36e4ebd673, parent 0d9dea3163143d2c0254bd0d04dc2ef5c39655ac. Two new files:
- backend/autonomous_analysis.py: 15c404591f246d15003ffc0265e5f7d890cf16e0
- tests/test_p4_autonomous_analysis.py: c53af457f403b93388b1d4c5035e26422d07ba8e

Existing product baseline 4a6ba50a5a39200fabfdfb06669ca8142cce807d remains unchanged. Previous 49/49 hosted evidence retained, not transferred to the candidate.

One supported objective compiles into a frozen typed three- or four-step plan. Three families: missingness association (overview, total missingness, grouped missingness); numeric group comparison (overview, overall and grouped median/mean/sum/min/max, including aliases); explicit all-row versus labelled-row rate comparison (overview, label missingness, both rates). Exact quoted fields/labels; full-match bounded grammar refuses unsupported, ambiguous and write-shaped requests before registry calls. All arithmetic remains in verified_answers.answer.

Checks expected operation/arguments and fact shape, row/missingness coverage, numeric usable/excluded counts, explicit denominator and percentage consistency, group identity and blank groups. Content hashes bind project/version, objective family, ordinal, analysis and aggregate facts; not signatures or durable custody. No free-text or raw-row payload. Maximum eight steps, 64 KiB aggregate receipts, schema at most 100 columns; current families use three or four steps. Gates before/after each call and before completion. Stale, cancelled, resource/deadline refusal, unknown labels, unsupported operations and incomplete/contradictory coverage cannot be marked ready. No retry or data mutation; partial results explicitly incomplete. Descriptive observations only; no causal or missingness-mechanism inference.

## Actual verification

Local disposable Linux Python 3.13, installed pandas 2.2.3 and NumPy 2.3.5. Exact verified_answers.py matched Git blob 273bc8fbe6971c9fbb51389dfdc62c6543b2fa79; isolated actual helper extracts finite_numeric, category_labels, label_matches and dataset_counts, storage sentinel. No full backend import. Both changed files compiled, exact tested Git hashes read back from candidate. **14/14 selected unittest methods passed in 0.053s**, not a product latency benchmark. Zero model calls or downloads. Generated frames unchanged. Missingness fixture: four rows, three columns, two missing cells; Premium missing 1, Outcome No 1/1 missing, Yes 0/2, blank 0/1. Nine numeric aggregation spellings; all-row 2/4=50%, labelled 2/3=66.6667%; no-missing case. Nine unsupported/unsafe subcases, invalid budget, initial refusal with no calls, stale/cancel after call before publication, unknown-label partial result, group-cardinality refusal, plan/percentage drift, cross-step contradiction, evidence digest scope separation, no raw-row payload.

## Limitations and next action

Not general natural-language or adaptive planning. Host must supply immutable frame custody, independent project/version, DATA lease, approval and cancellation/deadline witnesses; callbacks do not prove them. Checks are cooperative at step boundaries, no preemptive interruption. Evidence is transient and mutable after return; no durable persistence, crash recovery, cross-request resume, actual resource admission, owned-session integration or full app regression. Coverage verifies counts and specified arithmetic, not independent recomputation of every fact. A later label refusal may follow earlier read-only calls. Reuse existing persistent autonomy.py/investigations.py journal, execution keys and AutonomyStages DATA lease for next integration; preserve existing manual/model routes. Product activation and hosted execution require applicable distinct authority. P4 14/20 official, 15/17 source, C5 scoped 8/8 unchanged. No paid resources requested; billing not independently verified. CPU and native parked.
