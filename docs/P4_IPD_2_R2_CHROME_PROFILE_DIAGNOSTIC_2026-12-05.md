# IPD-2 R2 | Chrome profile diagnostic reconciliation

5 December 2026. Owner-returned read-only receipt, starting HEAD b3f0ddbe2b0d27d58b068318f50ded592659054d, state 5e6e399543187fbdf9ebf25c83e3af5cb8918b48. Prior [browser failure detail](./P4_IPD_2_R2_BROWSER_FAILURE_DETAIL_2026-12-05.md) and [R2 terminal receipt](./P4_IPD_2_ADMIN_COMPATIBLE_R2_RESULT_2026-12-05.md) preserved; exact active read and four R2 asset pins matched.

```text
OPERATION=IPD2_CHROME_PROFILE_DIAGNOSTIC
LocalMachine_Registry64_USER_DATA_DIR_POLICY=False
LocalMachine_Registry64_REMOTE_DEBUGGING_ALLOWED=NOT_CONFIGURED
LocalMachine_Registry32_USER_DATA_DIR_POLICY=False
LocalMachine_Registry32_REMOTE_DEBUGGING_ALLOWED=NOT_CONFIGURED
CurrentUser_Registry64_USER_DATA_DIR_POLICY=False
CurrentUser_Registry64_REMOTE_DEBUGGING_ALLOWED=NOT_CONFIGURED
CurrentUser_Registry32_USER_DATA_DIR_POLICY=False
CurrentUser_Registry32_REMOTE_DEBUGGING_ALLOWED=NOT_CONFIGURED
PRIVATE_DEFAULT_CHROME_DIRECTORY_EXISTS=False
PRIVATE_TEMP_DIRECTORY_EXISTS=True
```

## Finding and limits

No UserDataDir or RemoteDebuggingAllowed values at the four inspected HKLM/HKCU Chrome policy registry views. Private default Chrome directory absent; synthetic temp directory exists. This rules out these specific registry values, not all Chrome management mechanisms or directory creation failures. Does not prove actual effective path or that private profile environment caused refusal. Chrome's R2 exit with default-directory debugging rejection despite an explicit temporary directory remains the observed failure. No product test body executed; no official acceptance or settlement credit.

## Recommended R3 correction (proposal, not execution authority)

Keep Administrator PowerShell direct invocation, exact retained Chrome and package graph, scoped loopback, sandbox, synthetic data, source identity, original UI assertions and all independent acceptance criteria. Prepare fresh pre-created and validated synthetic profile outside the synthetic default-profile tree, using documented Playwright chromium.launchPersistentContext(userDataDir, options) rather than relying solely on the implicit temporary context. Maintain private child environment and no real profile access. Use a single owned context/page and close explicitly; retain browser launch/handshake evidence and test/settlement markers. Verify profile identity, no redirects, no original browser data, no policy/settings changes; do not use a second arbitrary --user-data-dir argument or disable protections. Reference Google Chrome developer blog https://developer.chrome.com/blog/remote-debugging-port and Playwright https://playwright.dev/docs/api/class-browsertype#browser-type-launch-persistent-context . This is a targeted documented method, not a proven fix. If the same Chrome refuses the dedicated directory, stop; a pinned automation browser such as Chrome for Testing may be a later separately authorised option, no automatic acquisition or fallback. No more registry inventories or privilege experiments. Prior R2 grant consumed; separate owner approval needed for R3 preparation/execution as applicable. Existing scope remains read-only reconciliation. IPD-2 1/3, official P4 14/20, source 15/17, IPD-1 3/3, 87 detached refs and all prior attempts preserved. No production changes or new paid resources requested.