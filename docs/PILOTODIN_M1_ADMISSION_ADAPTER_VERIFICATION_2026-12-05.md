# M1 | Admission adapter verification and focused integration test coverage

5 December 2026. Reviewed live HEAD `d0665de02f668c2c1b9c0a0a10bd87a00247a914` and [scoped resumption](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#5-december-2026--owner-resumes-scoped-m1-supervisor-correction). No CI dispatch, owner-local launch, installation, source promotion or release/acceptance action. Prior connected witness remains consumed.

## Actual isolated runtime result

Exact candidate `d254c13babab1f1ee97561585e861ca8b8b3bf2d`, `backend/resource_session.py` blob `5951b08cba9fe5bd21e02f966f49410c533d3376`. Extracted only the complete _LiveDevBinding class (5,478 ASCII bytes including trailing newlines); connector-side SHA-256 implementation validated against the abc test vector, independent scratch hashlib SHA-256 matched `019b5938f862f9ff6ba28a467e1cdabc110fd550408f6dbbc0dc8cba0e6d2c9a`. Exact excerpt compiled and executed in the scratch runtime with existing Python 3.13.5, AnyIO 4.13.0, Starlette 0.50.0, real synthetic SQLite tables and real async ASGI dispatch; simulated coordinator, owner and persisted-mode classifier; stub LaunchRefused class. No dependency install, repository clone, model or network calls. This is not the pinned Python 3.11 source-test environment, actual product imports, complete application, actual owner worker drain, native or formal acceptance.

12/12 observed PASS:
1. Deterministic scope injection and handoff release.
2. Legacy model scope unchanged.
3. Resume classification and journal refusal.
4. Active deterministic worker excludes work, allows cancellation/status.
5. Legacy request blocks deterministic until full return.
6. Legacy thread and durable training/ODIN states exclude admission.
7. Pending handoff excludes competing work.
8. Cancelled legacy ASGI request clears reservation.
9. Cancelled owned handoff clears request reservation.
10. Shutdown stops admission and drains exact simulated owner.
11. Unconfirmed drain fails closed.
12. Duplicate ownership rejected.

Scratch probe script SHA-256 `136c5d222970605100ad2e56dbe26c3fcf6fae5e672f3766e02ed1d164fd28cd`; 7,568 bytes; scratch-only, not a tracked reproducible runner. Observed receipt: status PASS, checks 12, full_application_executed false, model_or_network_calls 0. No application test count or official credit inferred.

## Focused integration verification candidate

New detached candidate `53fce655f5f9e6226c2702b90ec8016e6206b86c`, tree `174cf6399ecfa133a992713f820ed4d08548273b`, parent `d254c13babab1f1ee97561585e861ca8b8b3bf2d`. Complete tree comparison confirms exactly one changed test file versus prior candidate: `tests/test_owned_server.py` blob `503e54bba336662c6405903e189a20f4ed8746d2`. The previous six-file source scope is retained; product files unchanged from that draft. Actual ordinary-factory regression now includes legacy upload lifetime exclusion, all three report evidence artifacts, independent overall/grouped results and HTML/PDF content/identity/revision checks using already locked pypdfium2, actual active DATA advance during shutdown, interrupted journal settlement, fresh-process model-disabled resume without duplicated evidence and preserved original bytes. These additional actual-factory assertions are written but NOT executed, and have no runtime credit. Full source compile and lock-pinned suite remain outstanding.

## Execution feasibility and next action

Account billing usage/budget endpoint queries refused by connector URL allowlist; included minutes and effective R0 spending stop cannot be established. No callable GitHub Actions dispatch method surfaced in current connector inventory. Existing C5 source-regression workflow is explicitly disarmed; live-dev-backend-tests.yml broad unpinned setup is not admissible for exact scoped test. Do not re-query unchanged unavailable endpoints or activate an old workflow. Existing Windows/Linux hash locks and prior reviewed local C5 source-test inputs may be reused within exact bound verification, no acquisitions. Owner-local ordinary .venv-live repair confirmed direct compatibility only; test extras and full lock equality are unverified. If the cloud route is unavailable, one explicitly bound isolated no-install synthetic regression on existing reviewed owner-local test environment is the practical fallback, with exact candidate SHA/tree, clean repository/source identity, version/lock/preflight, fresh temporary fixture, bounded test execution, durable stage/exit receipt, no real product launch or owner data and stop on mismatch. No owner-local operation issued now. Next is execution-route admission and actual focused suite, not another standalone source draft or repeated speculative audit. Current score 14/20, source 15/17, P4 open gaps unchanged, release uncertified; R0 additional paid resources requested, actual billing unverified.
