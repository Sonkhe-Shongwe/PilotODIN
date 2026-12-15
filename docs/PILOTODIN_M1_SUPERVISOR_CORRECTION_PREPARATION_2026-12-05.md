# M1 | Scoped supervisor correction preparation

5 December 2026. Operation `PILOTODIN-M1-DETERMINISTIC-SUPERVISOR-CORRECTION-20261205`. Owner resumption narrowly recorded at [decision](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#5-december-2026--owner-resumes-scoped-m1-supervisor-correction). Write-ahead HEAD `b7768de1f6130e2bf7fb86f1593be0fa7c85c119`. No replay of consumed connected operation. No changes to live product or owner workspace.

## Source draft

Detached partial candidate `86319f473247c2ef4671078711b6fb17ceb1e6a5`, tree `bbb8de90dda6f89a5c1fe42e83c6057f2184ac0b`, parent `b7768de1f6130e2bf7fb86f1593be0fa7c85c119`. Verified complete tree differs only in:

- `backend/autonomy.py` cf2995f8ddd309fe8bdc9bdbd72f8cabd9854867
- `backend/main.py` 4b649a8a42a76485034aaf5f252f3c0dc839e9e7
- `tests/test_p4_persistent_owned_http.py` a4a9af45fe3d9f36c345f1fb49c0b91491d705b9

Draft adds an explicit trusted-composition-only deterministic supervisor mode, checked against the persisted objective and mode journal before publication/resume; refuses non-deterministic objectives, prevents fallback into the model-planning branch if a deterministic journal is absent, and allows model-disabled start/resume only for this explicit mode. Existing default owned and legacy model gates remain. Added one unexecuted synthetic owned HTTP regression for disabled inference, non-deterministic refusal with model policy on/off, interruption/resume, preserved evidence and dataset version/bytes. Existing fixture's other owner remains idle; actual ordinary Live Dev factory is not exercised by this test. No syntax/runtime/application tests executed, no CI dispatch, no model use, no source promotion. Candidate is a partial source draft, not a deliverable or a verified fix.

## Remaining composition contract

Ordinary dev factory still returns guarded legacy main.app. Need a bounded composition using one deterministic owner and shared DATA admission without reusing the existing native-oriented clone in a way that disables Live Dev deletion or replaces unrelated model/insight behavior. Existing legacy autonomy and training/resource routes require deliberate coexistence/admission decisions; do not allow a model-policy bypass or parallel unowned heavy work. Existing deletion idle predicate checks autonomy._ACTIVE; completed owned worker identity remains until reap, so lifecycle must explicitly reap before eligible deletion or a fresh submission, and drain/settle on shutdown/reload. Preserve RequestGuard, workspace lease, original route behaviors and privacy controls. The current fixture adapter is not ordinary Live Dev and remains disarmed. No change to user-visible product until verified.

Next: finish the narrow actual serving composition and targeted tests in the same authorised package, starting from the preserved draft. Verify actual routing, ownership, model-disabled deterministic admission, model gate, busy/cancel/stale, worker reaping and deletion availability, drain/reload, source preservation, grouped median results/report revision/export parity. Review exact runner/actions/lock inputs, cost allowance and spend-stop before any scoped CI activation. No automatic retry or local launch. R0 additional paid resources requested; billing controls unverified. Original P4 14/20, source 15/17, M0/E2 and other suspensions unchanged; no acceptance delta.
