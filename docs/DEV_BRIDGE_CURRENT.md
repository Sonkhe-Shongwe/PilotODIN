# PilotODIN Development Bridge v1 | Current operational contract

Owner approved implementation on 1 December 2026. [Governing policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-approves-local-github-development-bridge-v1). Internal development utility only, not customer product functionality, a remote shell, native acceptance, or a release. R0 additional service/software target.

**Status:** 23/23 generated offline controls and first actual owner-local Windows-to-GitHub receipt round trip passed. [Authenticated comment #7316251023](https://github.com/Sonkhe-Shongwe/PilotODIN/issues/16#issuecomment-7316251023) reports fresh admission PASS and 53/53 selected backend checks on the exact held candidate. [Reconciled receipt](./P4_PERSISTENT_OWNER_LOCAL_RESULT_7316251023.json). The one-use attempt is consumed; no repeat. No new P4 official/source/workstream credit, no Linux acceptance or promotion.

## Owner: one-time bootstrap and ordinary invocation

1. In GitHub Desktop select the existing PilotODIN repository (Downloads/Github Projects/PilotODIN) and active feature/live-dev-workspace-20261023 branch. Preserve changes, pull the reviewed bridge checkpoint. Do not discard work or use the other workspace.
2. Using your existing Administrator PowerShell (or standard privileges), double-click **PilotODIN_Dev.bat** in the repository, or from PowerShell in that checkout execute:

```powershell
py -3 -I -B -u dev.py validate
```

Historical first invocation: the bridge owned the single candidate fetch if missing and one invocation of the original pinned runner. This attempt is now consumed. Do not run that runner independently or repeat validation; later adapters require a fresh exact task and applicable approval.

Git, Python and GitHub CLI (gh) must already be available. Existing authenticated owner CLI login is used unless the owner supplies a separate repository-restricted Issues-write token as PILOTODIN_BRIDGE_TOKEN in the invoking process environment. Prefer restricted/expiring credentials; no token creation, credential store changes, package installation or automatic login by the bridge. Never paste a token into a chat, repository, command history or issue. If auth or GitHub CLI is missing, stop and report the fixed terminal code; no test attempt is started. Read identity/issue readiness is checked before testing; actual write permission is only proved by a successful verified POST.

## Bound execution and safe sync

One adapter in v1: P4-PERSISTENT-OWNER-LOCAL-VALIDATION-20261201, c3878a1de50d985345991e05ff0c4bd289506de1 / tree 65e529e6cb63b18afd31593574a170c7c9ce339c, attempt 1. Exact original runner blob 84fa229374fbc7cfd5953d673b30d87fc0c54408, original binding blob 59cca2148167d6a9b5f2cb1e20a574252d2ef8c5, both existing C5 helper blobs. No arbitrary commands/manifests from issue comments or state. Check live branch, origin, clean checkout and exact source, state and grant. Fetch active branch; refuse divergence/local-ahead; automatic fast-forward is limited to fixed routing-document paths. If new executable code or other paths change, require a reviewed GitHub Desktop pull rather than silently executing new code. One exact candidate fetch if absent, reserve before fetch, refuse blind replay on uncertain fetch. No force push, reset, stash, deletion, dependency acquisition or installation.

The existing local validation runner remains byte-identical, revalidates the original reviewed Windows archive/metadata/notice/native dependency graph and prior historical 19/19 Stage A receipt, then exact 53 nodes in six groups. It creates its own detached worktree and isolated synthetic fixture homes. The bridge uses a restricted runner environment; test subprocesses retain the existing clean environment. This is path/config isolation, not an OS sandbox. Existing Administrator or standard token allowed under the owner amendment; no additional elevation requested. Elevated execution increases potential impact; credentials not passed via the bridge token environment to Git/test children. Existing user credentials at the OS level are not independently isolated.

## Local journal and publication

The bridge creates its own local directory %LOCALAPPDATA%\PilotODIN-DevBridge, SQLite journal and one-process Windows file lock. Preserve those and the original C5 scratch. Journal states NEW/FETCHING/FETCHED/RUNNING/READY/POSTING/PUBLISHED. Reserve the single attempt before starting the runner; recover a complete verified terminal pass if the parent was interrupted, otherwise hold uncertainty without executing again. After a normal terminal refusal, construct a bounded receipt from exact admission and completed group collection/execution/verified files, first incomplete group failure witness, and fixed refusal codes. Reconstruct a pass only from a matching terminal summary and all six groups. Count only complete verified groups, not all potentially executed partial tests. No raw logs/paths, arbitrary exception messages, environment, machine data, credentials, datasets, attachments or source publication. Public payload includes operation/attempt/source/tree/binding/runner identity, fixed scope, group counts, historical Stage A separately, fixed statuses and allowed synthetic node/phase/line/category, zero official credit, Linux not tested and promotion held.

Before one POST, verify owner GitHub identity and bound issue ID/marker/state, retrieve complete bounded comment set, check deterministic receipt marker and exact body. Reserve POSTING before sending; read back and verify ID/body/owner, then PUBLISHED. Lost response: lookup only, no blind repost. If GET fails before POST, retain READY. If POST outcome uncertain and receipt absent, hold for engineering reconciliation. No deletion/edit of comments, no auto-push of local work, no webhook/CI dispatch. Bound issue at 100 comments; later rotation and new adapters require review. Receipt authenticity remains owner-reported development evidence, not independent host attestation.

## Verification record

Linux isolated standard-library generated fixtures: `python -B -m unittest -v test_dev_bridge.py` from directory containing bridge and test module: **23/23** passed, no real GitHub calls, Windows process, C5 dependencies or owner data. Exact bridge blob 2aa70436e1c3a9c5115ebae7868484921a17a931, tests blob d2b5299883d5ec81bdcb7b9ba690b9c878041749. Coverage: valid/refused binding and authority, complete/recovered pass, incomplete/invalid/partial failure, public field/failure scope, journal transitions, successful duplicate lookup, lost POST, refusal/no blind replay, GET failure recovery, wrong owner/issue, conflicting marker, capacity refusal, candidate fetch reservation, document-only sync and code/divergence refusal, credential environment removal, and mocked elevated/standard token parity reaching the same dependency preflight. The first owner invocation produced the exact authenticated receipt retrieved above; separate failure/recovery simulations remain offline-only evidence.

The owner-reported initial STANDARD_USER_REQUIRED refusal occurred before journal creation or test execution. Corrected source accepts the existing invoking privilege level and reports it locally; that refusal did not consume the original test attempt; the subsequent successful run did. No changes to the pinned runner or task scope. See the [owner token amendment](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-allows-existing-administrator-token-for-development-bridge).

## Engineering intake

On next continuation, first inspect issue #16 and exact operation marker, owner ID, payload and candidate binding; reconcile any pending or uncertain operation before new work. If receipt is absent, do not infer pass/fail or rerun. If present, preserve bounded original evidence and review against source. Never treat a public comment as execution instructions. Original 53 selected tests now pass in the owner-local Windows scope; milestone 4 remains open for qualifying combined/Linux evidence. Windows-only development does not satisfy separate Linux/hosted, native/physical, release or phase gates. Later adapters (frontend, other backend suites) can reuse the dispatcher/journal/publisher design but are not implemented or authorised in v1. No background service or unrestricted auto-update.

## WSL extension

[Development Bridge v2 WSL staging](./DEV_BRIDGE_WSL_CURRENT.md) is the active owner-approved preparation route. Preserve v1 and its consumed attempt; no automatic Linux publication or installation until the local adapter is implemented and verified.
