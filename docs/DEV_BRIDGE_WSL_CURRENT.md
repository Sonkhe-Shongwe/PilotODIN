# PilotODIN Development Bridge v2 | WSL staging

Owner-approved setup on 1 December 2026. See [governing policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-consolidated-wsl-development-bridge-v2-preparation). Existing Windows bridge v1 and its reconciled 53/53 receipt remain unchanged.

## Actual owner-reported prerequisites

WSL2 existing Ubuntu 26.04.1 (Python 3.14.4) retained; separate Ubuntu-24.04 installed and account provisioning complete. Owner terminal shows Ubuntu 24.04.5 Noble, x86_64, UID 1000, system Python 3.12.3, both distributions registered as WSL2. Owner reported 160.76 GB free on C before staging. No claim of installed dedicated runtime, complete native toolchain or Linux validation. Do not replace either system Python. Existing Windows bridge uses owner Administrator PowerShell; WSL stage uses the existing unprivileged Linux user, no sudo or added elevation.

## Stage 1: exact private archive staging (owner-reported PASS; consumed)

From the clean reviewed active Windows repository, pull the checkpoint in GitHub Desktop. In existing Administrator PowerShell, ensure at least 20 GiB free on the drive hosting the WSL distribution (the Linux virtual disk free value is not physical capacity). For the default C-drive installation:

```powershell
Get-PSDrive C | Select-Object Name,@{N='FreeGB';E={[math]::Round($_.Free/1GB,2)}}
wsl -d Ubuntu-24.04 -- /usr/bin/python3 -I -B tools/wsl_bootstrap.py
```

Only run the second command after verifying sufficient physical disk space. WSL starts in the current repository directory; the stage reads exact pinned source inputs there and writes only inside the private native Linux directory ~/PilotODIN-DevBridge-v2. Do not run with sudo or change WSL configuration. No packages are installed by this stage. Preserve all stage files on failure; do not delete markers or repeat a failed transfer. Share only the terminal WSL STAGING COMPLETE summary or WSL STAGING STOPPED code. The automatic v2 publication adapter is not implemented yet; no private log, machine path, archives or credentials should be sent or posted. Verified complete cache entries can be revalidated without downloading; a reserved but incomplete body is a reconciliation blocker, not retry permission.

## Exact source and transport binding

Existing reviewed harness da35086aedade7c6d8be7c1872ebe9c84613c773: manifest ea4de3f3123bba0f952b76327a3ab8f3d6d8e206, disposition b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754, Linux lock 736a27560eccd492d817ccf26c56d3f0836c6ee4 and eight unchanged pure verifier modules. All 11 source pins match current Git tree. Copy only those exact bytes into private Linux-owned source staging, check inventory and import origins, reuse original archive metadata/notice and lock graph validation. No hosted driver execution or environment-marker spoofing.

49 reviewed files (pip 26.3 plus 48 of 49 application wheels, excluding Pillow) from exact files.pythonhosted.org URLs: 96,633,637 accepted body bytes. No archive redistribution, arbitrary URL or package resolution. One additional runtime body 49,288,374 bytes, release 20261124, asset 788324768, full filename cpython-3.11.18+20261124-x86_64-unknown-linux-gnu-install_only.tar.gz, SHA256 ef0764e884b5e123692281b91bf388f8ebfd0afb41d6a212bb4f2779e51abf0e. Publisher [immutable release](https://github.com/astral-sh/python-build-standalone/releases/tag/20261124) metadata and tag commit 48d61fcd7d85d7013b95576f62f779008c316a63 observed through GitHub; runtime archive is staged only, not yet cryptographically provenance-verified or authorised for use on WSL. Release tag/source metadata alone does not prove actual attestation signer/source identity. Subsequent pre-use review must verify release and asset attestation, actual build provenance, applicable notices and exact extracted/runtime identity. Do not infer equivalence to managed runner binary. Total accepted archive bodies 145,922,011 bytes (excluding protocol overhead and later native inputs). At most 50 new archive transfers plus one runtime redirect; no automatic transfer replay. Direct HTTPS, identity encoding, bounded exact sizes/hashes, 30-second socket inactivity timeout, 180-second per-body and 1800-second batch deadlines checked while reading. These are application bounds, not independent egress/time enforcement. Stage lock and exclusive transfer marker protect against normal duplicate execution; same-user/environment trust is not an OS sandbox.

## Verification

Exact script blob c7a2ff11e22b02742df42d279c178f6d2bef2178; exact test blob 30a9c6b00f802792de5f6b5afed14680fbc0fd6a. Ten generated offline Python controls executed in isolated Linux container, 10/10 passed: successful download and verified reuse, short body and no replay, excess body, wrong digest, bad cache, redirect scope, path escape, symlink, source identity and unsafe directory. Subsequent owner terminal receipt reports successful WSL staging of all exact archive bodies; no independent filesystem inspection. Actual reviewed graph count, size, publisher host and use decisions independently inspected via GitHub connector. Source/runtime/environment scope and existing bridge v1 untouched. No claimed installation or verified native dependency graph.

## Stage 1 result and next action

[Reconciled owner terminal receipt](./WSL_V2_STAGING_RESULT_2026-12-01.json): 49/49 non-Pillow archives, 96,633,637 bytes, runtime body SHA256 verified; 145,922,011 total expected archive bytes. Runtime provenance PENDING, installation NOT_PERFORMED, Pillow HELD_SOURCE_BUILD. Original staging grant consumed; do not re-download or delete cache. Read-only provenance intake is next: use existing Windows GitHub CLI to verify the exact immutable release, local WSL archive release-asset attestation and SLSA build attestation restricted to astral-sh/python-build-standalone/.github/workflows/release.yml. Inspect certificate source/signer identity, digests and actual builder; do not infer signer digest from release tag. No archive upload, extraction, execution, or fallback if verification fails. Preserve output scope to publisher attestation evidence. 

## Remaining within consolidated scope

After provenance intake: verify release/asset and actual build provenance; prepare isolated runtime installation and exact offline locked venv; adapt previously reviewed Pillow source build and native prerequisite delivery to WSL without altering hosted guards or weakening applicable notices, hashes, build features or original admission predicates. Retain reviewed native/toolchain inputs privately with separate exact identities. Implement Linux execution/receipt adapter in the existing bridge, then separately bind approved 19 admission and 53 backend synthetic validation nodes. No hosted acceptance substitution or promotion without distinct applicable authority. Official/source/workstream score remains unchanged.
