# PilotODIN Live Development Workspace

**Purpose:** iteratively polish PilotODIN's fonts, colours, navigation, charts, ODIN interactions, and Python analytics without waiting for a new Windows NSIS installer after every change.

For active phase and task see [live state](../CONTINUATION_STATE.json). For validation and automated receipts use [Development Bridge](./DEV_BRIDGE_CURRENT.md); for current Linux setup use [WSL v2](./DEV_BRIDGE_WSL_CURRENT.md). Browser preview is separate. This guide describes the existing source-preview mechanism, not authorisation to perform setup or run any restricted operation. Reuse an already prepared environment; dependency acquisition, actual native/model activity, owner-data operations and installer work remain separately governed. Use disposable projects for development and reuse a prepared development environment where available. The owner’s intermediate installer freeze applies through P4–P7. [Phase policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md)

**Current position (5 December 2026):** engineering suspended; prior manual-first M1 binding consumed. [Integration review](./PILOTODIN_M1_LIVE_DEV_INTEGRATION_REVIEW_2026-12-05.md) records refusal; no relaunch authorised. [Cloud-first directive](./PILOTODIN_PRODUCT_FIRST_IMPLEMENTATION_DIRECTIVE_CURRENT.md#cloud-first-engineering-and-local-first-product-validation) governs future approved verification. [Live state](../CONTINUATION_STATE.json) owns next action, [functional roadmap](./PILOTODIN_CONSOLIDATED_ROADMAP_COMPLEXITY_LAST.md#functional-delivery-roadmap) owns delivery view and [scorecard](./PROJECT_STATUS_CURRENT.md#p4-engineering-scorecard) owns acceptance. No command or historical next step below is independent authority. For the manual connected witness use only the exact issued scope and a disposable clone-local dev store (existing test-only data may be reused under the [subsequent owner decision](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#5-december-2026--owner-permits-existing-disposable-live-dev-workspace-reuse); no reset or overwrite, use a new synthetic project); keep internet connected, operate the browser yourself, use synthetic input only and close only the two owned service consoles. No profile automation, model/cloud calls or dependency setup. Ordinary preview is not formal offline, isolation or release evidence.

**Preview versus D1:** the browser preview is not the production-equivalent desktop. D1 must use the real production identifier, compiled frontend, bundled engine and disposable Windows storage profile; see [D1 requirements](./P4_D1_PRODUCTION_JOURNEY_REQUIREMENTS_2026-11-27.md). Do not run it on owner data or use preview results as D1 acceptance.

## Start (existing prepared environment only)

1. In GitHub Desktop, clone PilotODIN and check out `feature/live-dev-workspace-20261023` (this work sits on the Build E offline-fix branch). Keep a separate clone from any existing installed release or older production Studio directory.
2. Reuse an already prepared, reviewed compatible Python/Node environment. Historical broad Python 3.11+/Node 20+ guidance is not a qualified toolchain pin or install permission. Acquisition and setup require applicable separate authority; no Rust or Visual Studio Build Tools are required for the ordinary browser UI/backend preview.
3. In the root of this clone, double-click **`Start_PilotODIN_Live_Dev.bat`**.
4. The launcher checks the existing `.venv-live`, prior requirements fingerprints, npm lock and Windows x64 installed package metadata. It refuses missing or changed prerequisites without creating a venv, installing packages or rewriting stamps; separately reviewed setup is required. These compatibility checks do not prove complete installed-byte provenance. With ready inputs it starts the existing two consoles and opens **http://127.0.0.1:5173** after both respond.
5. Keep the two consoles running while you edit. Save a React/CSS file for Vite hot reload; save a Python file for backend reload. **Neither operation produces an installer.**

The launcher shows elapsed startup time at five-second intervals; this is actual elapsed time, **not** an invented percentage. It reports failures instead of silently proceeding. The backend readiness probe uses a fresh private capability passed to both launcher children. The browser uses the same-origin Vite API proxy at `http://127.0.0.1:5173/api/`; opening the backend health URL directly without the private capability is intentionally refused.

### Files to edit

| Goal | Source |
|---|---|
| Brand colours and application font | `frontend/src/design-tokens.css` |
| Shell layout, tab bar, navigation | `frontend/src/unified-shell.css`, `frontend/src/UnifiedShell.tsx` |
| Other workspace styles | `frontend/src/studio.css`, `frontend/src/styles.css` |
| Explore charts | `frontend/src/ExploreWorkspace.tsx` |
| Investigation and Ask ODIN | `frontend/src/InvestigationCanvas.tsx`, `frontend/src/AssistantWorkspace.tsx`, `frontend/src/AIWorkspace.tsx` |
| Backend analytics and APIs | `backend/analytics.py`, `backend/main.py`, other `backend/*.py` |

Some older workspaces still have hard-coded colours and typography. Check the central design tokens and the affected workspace before a scoped style edit.

## Strict separation from production

- This launcher uses only `<clone>/.pilotodin-dev-data` for SQLite, datasets, trained models, settings and AI keys. This is a development-only workspace, not a copied production database. Under the bounded manual-first reuse decision, existing disposable test data may remain; normal startup recovery can update local records.
- The installed Tauri app's app-local-data store is **not** opened or migrated by this workflow.
- Development env `.venv-live`, cache `.pilotodin-dev-cache` and the dev data folder are gitignored.
- Never put production credentials or confidential datasets in test projects. Do not copy a production `data` directory into this folder.
- Backend binds to `127.0.0.1:8000`; frontend binds to `127.0.0.1:5173`. The paired Live Dev launcher now authenticates the backend with a separate ephemeral capability held in the child environments, never the frontend bundle or URL. Vite is a trusted loopback development frontdoor, checks the exact browser origin and explicit request marker, and injects the private capability only to the fixed local backend. It is not protection against another same-user local process forging local request headers. Keep this developer server on your own trusted computer; do not expose it to your network. Browser development remains separate from the authenticated Tauri production shell.
- Browser Vite exercises the development ODIN settings and local rules. The bundled Qwen3 path requires separately approved native evidence for Rust resource verification, model launch and session authentication. Installer-based validation is reserved for the final release stage under the phase policy.
- The [Local analytics smoke check](#local-analytics-smoke-check) reuses the synthetic Ask ODIN project in Live Dev. Current-source physical desktop measurements require an isolated app build on the approved Windows route.
- Developer dependency installation and runtime model loading are separate operations. Live reload does not update an already-installed EXE.

## Local analytics smoke check

Pull the active branch, start Live Dev, and leave both launcher consoles open. In a separate PowerShell window at the checkout root, run the following against the existing four-row project at working version 0.

```powershell
py -3 .\tools\Verify_Local_Analytics_Live_Dev.py
```

If the project has a different name, pass it as one quoted argument. On systems with only the `python` command, use it in place of `py -3`. The check verifies the fixture before submitting the five questions from the [acceptance examples](./P4_LOCAL_ANALYTICS_IMPLEMENTATION_PLAN_2026-11-15.md#milestone-acceptance-examples). It prints a single JSON result with pass status, round-trip milliseconds, the checkout SHA and system memory snapshots before and after the workload. It uses the existing loopback API and creates no project or output file.

To observe the UI on the same run, open **Ask ODIN**, select **Local analytics**, ask for the median premium for Yes outcomes, then immediately ask **What about No?** Confirm that the first result is 30 and that the second shows one matching row and zero usable values. Record any visible lag or error alongside the JSON. These are Windows Live Dev observations. Full desktop process memory and WebView2 measurements belong to the isolated native run.

## Quick quality checks (no NSIS build)

Historical local commands, not the current validation route. Use only with an explicitly approved disposable test environment. The pip install line requires applicable dependency-acquisition authority; routine C4 hosted synthetic CI is separate. Do not execute these commands merely because this guide exists.

```powershell
.\.venv-live\Scripts\python.exe -m pip install -r backend\requirements-test.txt
.\.venv-live\Scripts\python.exe -m pytest -q tests
cd frontend
npm.cmd run build
npm.cmd run test:workspace
```

When a feature changes, verify the live preview first, then run regression tests before opening a pull request. Only run Tauri/NSIS bundling at an intentional release milestone.

## Troubleshooting

- **Port already in use:** close both previous development PowerShell windows. The launcher will not kill or replace an existing server.
- **Launcher failed before opening browser:** inspect its explicit error and the two PowerShell consoles. Python/Node missing or incomplete initial dependencies are common causes.
- **A view says backend unavailable:** restart both paired launcher consoles and check their readiness diagnostics. A direct unauthenticated request to `:8000/api/health` should fail.
- **Edits don't appear:** confirm you edited the checked-out branch and the source folder used by the launcher, not the already-installed PilotODIN EXE. Hard refresh the browser if needed.
- **Need the native Tauri shell during development.** `npm run desktop:dev` refuses by default; five historical P2/P3 native overlays now refuse before setup, and the existing reviewed launch plan only admits its specific isolated P4/A4 configurations. No historical approval is reusable. Any fresh approved route uses the isolated `com.pilotodin.p4isolatednativedev` identity only with its own recorded owner approval and local opt-in. The previous direct `tauri dev` command could reach the production `com.pilotodin.studio` app-data and WebView directories. The default Tauri configuration has source-level hooks that refuse raw development and packaging commands. The completed Local analytics session used its own approved runner and disposable workspace. For its tested scope, see the [physical Windows session record](./P4_LOCAL_ANALYTICS_IMPLEMENTATION_PLAN_2026-11-15.md#physical-windows-session-record). Use `Start_PilotODIN_Live_Dev.bat` for routine source preview. The installer freeze applies through P4–P7.
- **Stopping:** close the backend and frontend PowerShell windows. Do not delete `.pilotodin-dev-data` unless you intentionally want to reset only your isolated development projects.

## Development rhythm

**Edit → live preview → test → commit → review.** Keep package validation for the separately approved final release stage.
