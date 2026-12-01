# PilotODIN Development Bridge v2 | WSL staging

Owner-approved setup on 1 December 2026. See [governing policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-consolidated-wsl-development-bridge-v2-preparation). Existing Windows bridge v1 and its reconciled 53/53 receipt remain unchanged.

## Actual owner-reported prerequisites

WSL2 existing Ubuntu 26.04.1 (Python 3.14.4) retained; separate Ubuntu-24.04 installed and account provisioning complete. Owner terminal shows Ubuntu 24.04.5 Noble, x86_64, UID 1000, system Python 3.12.3, both distributions registered as WSL2. Owner reported 160.76 GB free on C before staging. No claim of installed dedicated runtime, complete native toolchain or Linux validation. Do not replace either system Python. Existing Windows bridge uses owner Administrator PowerShell; WSL stage uses the existing unprivileged Linux user, no sudo or added elevation.

## Stage 1: complete, do not replay

[Owner terminal receipt](./WSL_V2_STAGING_RESULT_2026-12-01.json): 49/49 non-Pillow archives, 96,633,637 bytes, and CPython 3.11.18 archive SHA256 verified; 145,922,011 total archive bytes. Owner reported 160.76 GB free on C before staging. Staging grant consumed. Preserve private Linux directory `~/PilotODIN-DevBridge-v2`, archive bodies, reviewed-inputs and attempt markers. Do not delete or reacquire these inputs or run the old bootstrap command again. Original staging instructions: [previous runbook](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/4842bdbf3e707592bddd5db3bd4c6b650a5b98df/docs/DEV_BRIDGE_WSL_CURRENT.md).

## Stage 2: provenance and notices reviewed; do not replay

[Build attestation receipt](./WSL_V2_RUNTIME_PROVENANCE_RESULT_2026-12-01.json) and [notice review](./WSL_V2_RUNTIME_NOTICE_REVIEW_2026-12-01.json) support private internal development only. Owner-local verified attestation, exact public immutable release asset and signature/identity/digest match. Self-hosted publisher runner; independent certificate-chain/transparency log verification not repeated. 59 notice files, 29 unique contents, including LGPL-3.0 and MPL-2.0 notices. Preserve all notices and upstream pinned references. No redistribution or release licensing clearance.

## Current step: one owner-invoked isolated runtime installation

Prepared operation P4-WSL-BRIDGE-V2-RUNTIME-INSTALL-20261201. One owner-invoked offline private runtime-only installation and empty --without-pip virtual environment on exact Ubuntu-24.04 WSL2 x86_64. Exact previously staged CPython 3.11.18 archive; 49288374 bytes and SHA256 pin; 100000 members/2 GiB expanded bound, 8 GiB free floor, data-filtered extraction to exclusive new private directory, retain notices and attempt marker. Two runtime identity smoke checks (90 seconds each) and one empty venv creation (120 seconds). No download, application dependency or Pillow installation, sudo, system Python changes, native product/model/CPU/installer, owner data, redistribution, hosted run, promotion or phase/acceptance changes. R0 target; no retry after marker.

Reviewed [installer](../tools/wsl_runtime_install.py) blob de7d4b0791b92e55ebb2f09b25739faef372bc0e; [synthetic tests](../tools/test_wsl_runtime_install.py) blob d6dded5325e5028930fa9daace20fc017371c6b5, 11/11 passed in isolated Linux CPython 3.13.5. Actual Ubuntu 24.04 system Python 3.12 and signed runtime execution not yet observed. Use a verified live preparation commit and exact Git blob; no working-tree overwrite. Run once from existing Windows PowerShell in the repository, with WSL default unprivileged user:

```powershell
& {
    git fetch origin feature/live-dev-workspace-20261023
    if ($LASTEXITCODE -ne 0) { return }
    $checkpoint = (git rev-parse FETCH_HEAD).Trim()
    $blob = (git rev-parse "${checkpoint}:tools/wsl_runtime_install.py").Trim()
    if ($blob -ne 'de7d4b0791b92e55ebb2f09b25739faef372bc0e') { throw 'Unexpected installer blob' }
    # Confirm the fetched live HEAD is the prepared operation before executing.
    $state = git show "${checkpoint}:CONTINUATION_STATE.json" | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $state.operation.id -ne 'P4-WSL-BRIDGE-V2-RUNTIME-INSTALL-20261201' -or $state.operation.state -ne 'PREPARED') { throw 'Operation not prepared' }
    $result = git show "${checkpoint}:tools/wsl_runtime_install.py" | wsl -d Ubuntu-24.04 -- python3 -I -B -
    $exit = $LASTEXITCODE
    $result | Set-Clipboard
    $result
    Write-Host "Exit code: $exit; receipt copied to clipboard"
}
```

Report the fixed JSON result. A STOP or uncertain outcome is not authority to retry; preserve the private destination and local marker/receipt. No application packages or Pillow in this operation. No independent host access or full native dependency admission claimed.

## Exact source and transport binding

Existing reviewed harness da35086aedade7c6d8be7c1872ebe9c84613c773: manifest ea4de3f3123bba0f952b76327a3ab8f3d6d8e206, disposition b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754, Linux lock 736a27560eccd492d817ccf26c56d3f0836c6ee4 and eight unchanged pure verifier modules. All 11 source pins match current Git tree. Copy only those exact bytes into private Linux-owned source staging, check inventory and import origins, reuse original archive metadata/notice and lock graph validation. No hosted driver execution or environment-marker spoofing.

49 reviewed files (pip 26.3 plus 48 of 49 application wheels, excluding Pillow) from exact files.pythonhosted.org URLs: 96,633,637 accepted body bytes. No archive redistribution, arbitrary URL or package resolution. One additional runtime body 49,288,374 bytes, release 20261124, asset 788324768, full filename cpython-3.11.18+20261124-x86_64-unknown-linux-gnu-install_only.tar.gz, SHA256 ef0764e884b5e123692281b91bf388f8ebfd0afb41d6a212bb4f2779e51abf0e. Publisher [immutable release](https://github.com/astral-sh/python-build-standalone/releases/tag/20261124) metadata and tag commit 48d61fcd7d85d7013b95576f62f779008c316a63 observed through GitHub; runtime archive is staged only; build attestation and internal-use notice review are reconciled above. Exact extracted/runtime identity remains outstanding. Do not infer equivalence to managed runner binary. Total accepted archive bodies 145,922,011 bytes (excluding protocol overhead and later native inputs). At most 50 new archive transfers plus one runtime redirect; no automatic transfer replay. Direct HTTPS, identity encoding, bounded exact sizes/hashes, 30-second socket inactivity timeout, 180-second per-body and 1800-second batch deadlines checked while reading. These are application bounds, not independent egress/time enforcement. Stage lock and exclusive transfer marker protect against normal duplicate execution; same-user/environment trust is not an OS sandbox.

## Verification

Exact script blob c7a2ff11e22b02742df42d279c178f6d2bef2178; exact test blob 30a9c6b00f802792de5f6b5afed14680fbc0fd6a. Ten generated offline Python controls executed in isolated Linux container, 10/10 passed: successful download and verified reuse, short body and no replay, excess body, wrong digest, bad cache, redirect scope, path escape, symlink, source identity and unsafe directory. Subsequent owner terminal receipt reports successful WSL staging of all exact archive bodies; no independent filesystem inspection. Actual reviewed graph count, size, publisher host and use decisions independently inspected via GitHub connector. Source/runtime/environment scope and existing bridge v1 untouched. No claimed installation or verified native dependency graph.

## Remaining within consolidated scope

After runtime-only installation reconciliation: adapt previously reviewed Pillow source build and native prerequisite delivery to WSL without altering hosted guards or weakening applicable notices, hashes, build features or original admission predicates. Retain reviewed native/toolchain inputs privately with separate exact identities. Implement Linux execution/receipt adapter in the existing bridge, then separately bind approved 19 admission and 53 backend synthetic validation nodes. No hosted acceptance substitution or promotion without distinct applicable authority. Official/source/workstream score remains unchanged.
