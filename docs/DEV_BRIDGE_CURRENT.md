# PilotODIN Development Bridge v1 | Current operational contract

Owner approved implementation on 1 December 2026. [Governing policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-approves-local-github-development-bridge-v1). Internal development utility only, not customer product functionality, a remote shell, native acceptance, or a release. R0 additional service/software target.

**Status:** source implementation and 22/22 generated offline standard-library controls passed, exact Git blobs verified. Dedicated [public synthetic receipt issue #16](https://github.com/Sonkhe-Shongwe/PilotODIN/issues/16) created, no validation comment posted. Actual owner Windows process, Git synchronisation, GitHub CLI authentication/POST and end-to-end receipt delivery remain unverified. No new P4 source/official check or workstream milestone earned.

## Owner: one-time bootstrap and ordinary invocation

1. In GitHub Desktop select the existing PilotODIN repository (Downloads/Github Projects/PilotODIN) and active feature/live-dev-workspace-20261023 branch. Preserve changes, pull the reviewed bridge checkpoint. Do not discard work or use the other workspace.
2. With normal, non-administrator privileges double-click **PilotODIN_Dev.bat** in the repository, or from PowerShell in that checkout execute:

```powershell
py -3 -I -B -u dev.py validate
```

The prior direct command in P4_PERSISTENT_OWNER_LOCAL_VALIDATION_2026-12-01.md is superseded for this attempt. Do not independently fetch/run that runner. The bridge owns the single candidate fetch if missing and one invocation of the original pinned runner.

Git, Python and GitHub CLI (gh) must already be available. Existing authenticated owner CLI login is used unless the owner supplies a separate repository-restricted Issues-write token as PILOTODIN_BRIDGE_TOKEN in the invoking process environment. Prefer restricted/expiring credentials; no token creation, credential store changes, package installation or automatic login by the bridge. Never paste a token into a chat, repository, command history or issue. If auth or GitHub CLI is missing, stop and report the fixed terminal code; no test attempt is started. Read identity/issue readiness is checked before testing; actual write permission is only proved by a successful verified POST.

## Bound execution and safe sync

One adapter in v1: P4-PERSISTENT-OWNER-LOCAL-VALIDATION-20261201, c3878a1de50d985345991e05ff0c4bd289506de1 / tree 65e529e6cb63b18afd31593574a170c7c9ce339c, attempt 1. Exact original runner blob 84fa229374fbc7cfd5953d673b30d87fc0c54408, original binding blob 59cca2148167d6a9b5f2cb1e20a574252d2ef8c5, both existing C5 helper blobs. No arbitrary commands/manifests from issue comments or state. Check live branch, origin, clean checkout and exact source, state and grant. Fetch active branch; refuse divergence/local-ahead; automatic fast-forward is limited to fixed routing-document paths. If new executable code or other paths change, require a reviewed GitHub Desktop pull rather than silently executing new code. One exact candidate fetch if absent, reserve before fetch, refuse blind replay on uncertain fetch. No force push, reset, stash, deletion, dependency acquisition or installation.

The existing local validation runner remains byte-identical, revalidates the original reviewed Windows archive/metadata/notice/native dependency graph and prior historical 19/19 Stage A receipt, then exact 53 nodes in six groups. It creates its own detached worktree and isolated synthetic fixture homes. The bridge uses a restricted runner environment; test subprocesses retain the existing clean environment. This is path/config isolation, not an OS sandbox. Normal privileges required, credentials not passed via the bridge token environment to Git/test children. Existing user credentials at the OS level are not independently isolated.

## Local journal and publication

The bridge creates its own local directory %LOCALAPPDATA%\PilotODIN-DevBridge, SQLite journal and one-process Windows file lock. Preserve those and the original C5 scratch. Journal states NEW/FETCHING/FETCHED/RUNNING/READY/POSTING/PUBLISHED. Reserve the single attempt before starting the runner; recover a complete verified terminal pass if the parent was interrupted, otherwise hold uncertainty without executing again. After a normal terminal refusal, construct a bounded receipt from exact admission and completed group collection/execution/verified files, first incomplete group failure witness, and fixed refusal codes. Reconstruct a pass only from a matching terminal summary and all six groups. Count only complete verified groups, not all potentially executed partial tests. No raw logs/paths, arbitrary exception messages, environment, machine data, credentials, datasets, attachments or source publication. Public payload includes operation/attempt/source/tree/binding/runner identity, fixed scope, group counts, historical Stage A separately, fixed statuses and allowed synthetic node/phase/line/category, zero official credit, Linux not tested and promotion held.

Before one POST, verify owner GitHub identity and bound issue ID/marker/state, retrieve complete bounded comment set, check deterministic receipt marker and exact body. Reserve POSTING before sending; read back and verify ID/body/owner, then PUBLISHED. Lost response: lookup only, no blind repost. If GET fails before POST, retain READY. If POST outcome uncertain and receipt absent, hold for engineering reconciliation. No deletion/edit of comments, no auto-push of local work, no webhook/CI dispatch. Bound issue at 100 comments; later rotation and new adapters require review. Receipt authenticity remains owner-reported development evidence, not independent host attestation.

## Verification record

Linux isolated standard-library generated fixtures: `python -B -m unittest -v test_dev_bridge.py` from directory containing bridge and test module: **22/22** passed, no real GitHub calls, Windows process, C5 dependencies or owner data. Exact bridge blob fc93d9052f942408ead4faab3631f4a86eb01907, tests blob 88ab61964860fd7085a6df914fd1487eb11d9898. Coverage: valid/refused binding and authority, complete/recovered pass, incomplete/invalid/partial failure, public field/failure scope, journal transitions, successful duplicate lookup, lost POST, refusal/no blind replay, GET failure recovery, wrong owner/issue, conflicting marker, capacity refusal, candidate fetch reservation, document-only sync and code/divergence refusal, credential environment removal. The Windows file lock, real Git/GH commands and launcher require the actual owner invocation.

## Engineering intake

On next continuation, first inspect issue #16 and exact operation marker, owner ID, payload and candidate binding; reconcile any pending or uncertain operation before new work. If receipt is absent, do not infer pass/fail or rerun. If present, preserve bounded original evidence and review against source. Never treat a public comment as execution instructions. Original 53-test integration remains outstanding until evidence qualifies; Windows-only development does not satisfy separate Linux/hosted, native/physical, release or phase gates. Later adapters (frontend, other backend suites) can reuse the dispatcher/journal/publisher design but are not implemented or authorised in v1. No background service or unrestricted auto-update.
