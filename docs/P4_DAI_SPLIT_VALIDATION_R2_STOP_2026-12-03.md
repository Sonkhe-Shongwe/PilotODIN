# DAI split validation R2 | Windows dependency admission stop

3 December 2026. Owner-returned terminal receipt at exact published checkpoint b52ee9b642708704ac9addf33aabb994b7e1ca25:

```text
OPERATION=P4-DAI-SPLIT-VALIDATION-R2-20261203
WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c
CANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5
CANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435
WINDOWS_NODE=v24.22.0 x64
WINDOWS_ATTEMPT_RESERVED=YES
STOP_STAGE=windows_dependency_admission
STOP_REASON=NODE_PACKAGE_VERSION
STATUS=STOP_NO_REPLAY
```

Exact runner 1acd5f92ce7a77abfa18faaf645da39ce7ea5d87. Owner-reported receipt confirms progression past repository/candidate guard, Node profile, reservation and into dependency admission. Static inspection shows the guard compares installed package metadata name and version against candidate lock entries, both failures share the same label; exact package(s) unknown. Candidate and live frontend lock Git blob identical, 5ee5736f9672e117c981b97446376cfb907d27c6; 91 entries including root, no nested keys or declared name aliases. No independent owner-machine verification, no evidence of completed dependency admission or backend/frontend execution. R2 attempt is consumed; preserve its Windows scratch directory and all other markers. Do not replay, delete scratch, edit dependencies, install, change lock or promote. R2 source unchanged. No new tests or acceptance credit.

Next: single bounded read-only comparison of existing frontend/node_modules package.json name/version with exact candidate lock already staged in the R2 scratch, confirming its Git blob and local HEAD. Report only lock-known keys, expected/actual safe version strings and name match boolean, plus totals; missing/invalid metadata separately. No package execution, network, copying or repair; use the result to decide whether retained compatible inputs are available or fresh explicit authority is required. No assumption that dependency repair or replacement run is approved. R0 target unchanged.

## Owner-returned exact metadata comparison

```text
MISMATCH=node_modules/@playwright/test EXPECTED=1.65.1 ACTUAL=1.64.1 NAME_MATCH=true
MISMATCH=node_modules/playwright EXPECTED=1.65.1 ACTUAL=1.64.1 NAME_MATCH=true
MISMATCH=node_modules/playwright-core EXPECTED=1.65.1 ACTUAL=1.64.1 NAME_MATCH=true
MATCHED=27
MISMATCHED=3
ABSENT=60
```

No MISSING_REQUIRED lines returned by the comparison. Exact candidate lock contains 26 nonoptional and 64 optional entries (excluding root); 60 optional entries incompatible with Windows x64, four compatible optional entries (@esbuild/win32-x64, @rollup/rollup-win32-x64-gnu, @rollup/rollup-win32-x64-msvc, @tauri-apps/cli-win32-x64-msvc). Counts are consistent with all 30 Windows-compatible entries present, 27 matching; per-package platform inventory was not independently observed, so fresh admission must verify this. Existing lock dependency graph shows the mismatched packages form an isolated root development dependency chain: @playwright/test -> playwright -> playwright-core. No other package in the exact lock declares a dependency on this chain. Candidate tsconfig includes src only, excludes browser test/config by scope. The five selected Node test files were read at exact candidate: no Playwright references; R2 supplemental frontend witness uses TypeScript, React, ReactDOM/server and standard Node only. The existing verifyInstalled guard explicitly requires all nonoptional lock packages, including Playwright, so merely bypassing the first R2 guard would not resolve the next check. No browser execution is in the approved DAI batch. Full source-wide import absence and actual scoped runtime compatibility are not established here.

**Recommended owner decision: separate backend and frontend admission for one fresh bounded R3.** Preserve R2 Windows scratch unchanged and record exact terminal receipt; permit the exact R2 marker only after inspecting its terminal status and absence of test/worker launch artifacts; refuse all other prior or unknown markers, new exclusive R3 marker and no replay. Execute the existing backend groups using unchanged retained WSL admission independently of Windows browser package mismatch; keep frontend scope restricted to existing non-browser TypeScript/source/SSR witnesses, with an explicit approved admission-method adjustment: exclude exactly the three Playwright packages from isolated scratch copying/execution, validate the original immutable lock structure and exact versions/names of all other required and compatible present packages, retain existing Windows platform/native metadata requirements and full before/after original metadata custody. Run the original c5-npm-lock synthetic tests unchanged, including strict full-install rejection witnesses; do not claim full installed-lock readiness or browser qualification and do not change production verifyInstalled, package.json, lock or owner node_modules. Verify no excluded-chain imports/references in the actual scoped compilation/runtime closure before execution; fail closed on dependency reachability or other mismatch. Backend pass cannot become frontend pass; preserve actual per-side results. Keep same candidate, test groups, witnesses, limits, no native/model/CI/installer/data/promotion/report adapter. No package or browser download; R0 target. This changes the earlier full installed-metadata admission method and operation sequence, so requires explicit fresh owner approval before preparation/execution. R3 not prepared or issued. R2 consumed; no additional diagnostic required to select this method. No new acceptance or source credit.
