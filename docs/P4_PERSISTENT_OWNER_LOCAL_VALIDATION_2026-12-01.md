# P4 | Owner-local persistent candidate validation (prepared)

Scope: one owner-invoked isolated Windows synthetic development attempt. This is neither hosted Linux acceptance nor a promotion. The previous run 46665468469 remains FAIL_PREFLIGHT (curl 28); its approval remains consumed/disarmed.

Exact corrected source: c3878a1de50d985345991e05ff0c4bd289506de1; tree 65e529e6cb63b18afd31593574a170c7c9ce339c. Selector binding: [corrective binding](./P4_PERSISTENT_CORRECTIVE_BINDING_2026-12-01.json), blob 59cca2148167d6a9b5f2cb1e20a574252d2ef8c5. All 16 source/test pins and the Windows lock blob 92303177614bf0fa659c51814298e293c4a9edf9 verified against Git tree. The candidate Windows lock is unchanged from the previously reviewed local C5 source 107918b873b54c5221fcd952faf93ae3a0b137c2. Runner source compiled in Linux Python and four pure binding controls passed (valid fixture, wrong source, wrong tree, wrong selector counts). Exact verified runner blob 84fa229374fbc7cfd5953d673b30d87fc0c54408. No Windows runtime execution yet.

## Owner invocation

From a clean checkout of the active branch, pull this checkpoint in GitHub Desktop (do not discard unknown work). Open ordinary PowerShell in that checkout. Fetch the exact candidate object once if needed; the runner never downloads dependencies, installs anything or activates CI.

```powershell
git fetch --no-tags origin c3878a1de50d985345991e05ff0c4bd289506de1
py -3 -I -B -u tools/p4_persistent_local.py
```

Use standard user privileges. Do not retry after a failure; share the bounded terminal line and, on success, the generated summary.json only. The prior approved C5 environment, Stage A receipts and Stage B wheelhouse must still exist at their established paths. The runner refuses mismatches; missing inputs are a blocker, not permission to reacquire. No owner data or installed application access; the environment is isolated by paths/configuration, not an OS sandbox.

## Execution scope

Reuse prior exact reviewed Windows archive/notice/metadata/native dependency validation and original local pytest subtest adapter, 19 historical Stage A checks retained separately, no fresh Stage A test claim. Revalidate all 50 archived Python inputs, lock, resolution, installed inventory, pip check, PDFium DLL and ReportLab static context. In fresh per-group disposable homes run collection/execution with exact scope and strict receipt matching. No private input or raw exception text; only selected synthetic failure identity, phase, source line and exception category. Six group sizes: 6 + 9 + 21 + 5 + 8 + 4 = 53. Finite child timeouts: 180 seconds collection, 300 seconds execution per group; no repeat. Retain scratch under %LOCALAPPDATA%\PilotODIN-C5\p4-persistent-local-20261201, including attempt marker, admission and completed group receipts. Never remove prior state; refuse repeat if marker directory exists.

## Disposition

Runner prepared, not executed on owner device. Zero new application or acceptance checks earned; P4 14/20 official, 15/17 source, intelligence 3/5. Local success can identify/correct the previous fixture problem and support a review of the next Linux validation/promotion route, but cannot establish hosted Linux acceptance or automatic promotion. Prior planner/SQLite/frontend pins retain historical scope only. Native/model/CPU, installer, physical 8 GB and phase holds unchanged.
