# PilotODIN Development Bridge v2.1 | Current WSL runbook

Owner-approved setup on 1 December 2026. See [governing policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-consolidated-wsl-development-bridge-v2-preparation). Existing Windows bridge v1 and its reconciled 53/53 receipt remain unchanged.

## Current action (1 December 2026)

**Prepared, not executed:** `P4-WSL-V21-NATIVE-INSTALL-FILE-ONLY-20261201`. [Preparation and verification](./WSL_V21_NATIVE_INSTALL_FILE_ONLY_PREPARATION_2026-12-01.json). New owner-approved exact 60-package local-file-only transaction; original journal retained. Script `tools/wsl_native_install_file_only.py`, blob `f18076e9d48c9db45fa09cfce8abe499eee5e46b`. WSL 3/6; official 14/20 and source 15/17 unchanged.

## Actual owner-reported prerequisites

WSL2 existing Ubuntu 26.04.1 (Python 3.14.4) retained; separate Ubuntu-24.04 installed and account provisioning complete. Owner terminal shows Ubuntu 24.04.5 Noble, x86_64, UID 1000, system Python 3.12.3, both distributions registered as WSL2. Owner reported 160.76 GB free on C before staging. Private runtime installation is reconciled below; complete native toolchain and Linux validation remain outstanding. Do not replace either system Python. Existing Windows bridge uses owner Administrator PowerShell; WSL stages run unprivileged except the separately approved exact Ubuntu-24.04 native transaction, still held.

## Stage 1: complete, do not replay

[Owner terminal receipt](./WSL_V2_STAGING_RESULT_2026-12-01.json): 49/49 non-Pillow archives, 96,633,637 bytes, and CPython 3.11.18 archive SHA256 verified; 145,922,011 total archive bytes. Owner reported 160.76 GB free on C before staging. Staging grant consumed. Preserve private Linux directory `~/PilotODIN-DevBridge-v2`, archive bodies, reviewed-inputs and attempt markers. Do not delete or reacquire these inputs or run the old bootstrap command again. Original staging instructions: [previous runbook](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/4842bdbf3e707592bddd5db3bd4c6b650a5b98df/docs/DEV_BRIDGE_WSL_CURRENT.md).

## Stage 2: provenance and notices reviewed; do not replay

[Build attestation receipt](./WSL_V2_RUNTIME_PROVENANCE_RESULT_2026-12-01.json) and [notice review](./WSL_V2_RUNTIME_NOTICE_REVIEW_2026-12-01.json) support private internal development only. Owner-local verified attestation, exact public immutable release asset and signature/identity/digest match. Self-hosted publisher runner; independent certificate-chain/transparency log verification not repeated. 59 notice files, 29 unique contents, including LGPL-3.0 and MPL-2.0 notices. Preserve all notices and upstream pinned references. No redistribution or release licensing clearance.

## Stage 3: isolated runtime installed; do not replay

[Owner-local fixed receipt](./WSL_V2_RUNTIME_INSTALL_RESULT_2026-12-01.json) reconciled: exact CPython 3.11.18 x86_64, cpython-311-x86_64-linux-gnu, 4,949 archive entries, 150,101,365 expanded bytes, 59 notice paths/29 distinct contents preserved, empty venv PASS. Runtime-only operation consumed. Retain private runtime-cp31118-20261124, staged archives and journal. Application packages NOT_INSTALLED; Pillow HELD. Prior invocation remains in immutable parent 55ff3e475533ceed41bc6dd770069319ff309140. No independent host access or native/application acceptance.

## Stage 4a: native prerequisite plan complete; do not replay

[Inventory](./WSL_V2_NATIVE_PREREQUISITES_2026-12-01.json) and [signed APT plan result](./WSL_V2_NATIVE_PLAN_RESULT_2026-12-01.json): 60 unique packages for all 19 explicit roots; 91,443,642 archive bytes, 330,897,408 estimated installed bytes. At the metadata-only stage no package bodies had been downloaded or installed. Planner consumed; subsequent recovery supersedes acquisition status. Ubuntu keyring/signer match; receipt consistency reviewed, local signature logs and package bytes not independently inspected. Previous planner command retained at 9a968362fb3a5f76a98a413ffff70d9147ef2922.

## Stage 4b: zero-transfer acquisition stop reconciled

[Failure receipt](./WSL_V2_NATIVE_ARCHIVES_STOP_2026-12-01.json) retained. [Recovery receipt](./WSL_V2_NATIVE_ARCHIVES_RECOVERY_2026-12-01.json): owner reports original marker, receipt and archive directory absent. Source requires marker and directory before first network request; zero transfers established within the observed implementation, not independent host inspection. Original parser bug reproduced on Linux; owner autoconf-archive query was exit 1/empty, already handled, so exact triggering package/exception remains unknown. Original attempt closed without replay. R1 later stopped at locales BODY_SHORT; [custody receipt](./WSL_V2_NATIVE_ARCHIVES_R1_CUSTODY_2026-12-01.json) retained five verified bodies and the partial. Both attempts consumed; successful v2.1 recovery supersedes outstanding count. No installation.

## Native recovery and notices collected; APT simulation STOP

[Recovery](./WSL_V21_NATIVE_RECOVERY_RESULT_2026-12-01.json) PASS 60/60; [notice and simulation receipt](./WSL_V21_NATIVE_NOTICE_SIMULATION_RESULT_2026-12-01.json) records 30 unique full texts independently rehashed, 29 archive plus existing GCC-14 base. Licence scope private internal only, no redistribution clearance. APT simulation exit 100, no event set, stderr discarded by prior script. Actual cause unknown; no installation. No repeat acquisition or notice collection.

Prepared P4-WSL-V21-APT-DIAGNOSTIC-20261201, script tools/wsl_apt_diagnostic.py blob 00c6ba8ff075ce904622f8d87146524d240d77e5. Read-only nonroot Ubuntu-24.04 exact local archive APT simulation with detailed diagnostics; try existing system configuration then original private signed index if needed, no update, download, sudo or installation. Verify unchanged installed inventory and exact package set. No unrelated inventory publication. Owner screenshot reconciled: both modes exit 100, no events, unchanged installed inventory. Do not replay. The new local-only simulation removes competing repository candidates using a temporary empty source/index configuration, retains --no-download and all exact transaction guards. Generated fixture command tests on APT 3.0.3: valid local archive exit 0, missing dependency exit 100; actual Noble wrapper not tested. Owner subsequently reported local-only solver PASS 60/60; actual installation not performed. Existing installation authority unchanged. No acceptance change.

## Exact source and transport binding

Existing reviewed harness da35086aedade7c6d8be7c1872ebe9c84613c773: manifest ea4de3f3123bba0f952b76327a3ab8f3d6d8e206, disposition b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754, Linux lock 736a27560eccd492d817ccf26c56d3f0836c6ee4 and eight unchanged pure verifier modules. All 11 source pins match current Git tree. Copy only those exact bytes into private Linux-owned source staging, check inventory and import origins, reuse original archive metadata/notice and lock graph validation. No hosted driver execution or environment-marker spoofing.

49 reviewed files (pip 26.3 plus 48 of 49 application wheels, excluding Pillow) from exact files.pythonhosted.org URLs: 96,633,637 accepted body bytes. No archive redistribution, arbitrary URL or package resolution. One additional runtime body 49,288,374 bytes, release 20261124, asset 788324768, full filename cpython-3.11.18+20261124-x86_64-unknown-linux-gnu-install_only.tar.gz, SHA256 ef0764e884b5e123692281b91bf388f8ebfd0afb41d6a212bb4f2779e51abf0e. Publisher [immutable release](https://github.com/astral-sh/python-build-standalone/releases/tag/20261124) metadata and tag commit 48d61fcd7d85d7013b95576f62f779008c316a63 observed through GitHub; runtime archive retained; private runtime identity and empty venv PASS per owner receipt; build attestation and internal-use notice review reconciled. Do not infer equivalence to managed runner binary. Total accepted archive bodies 145,922,011 bytes (excluding protocol overhead and later native inputs). At most 50 new archive transfers plus one runtime redirect; no automatic transfer replay. Direct HTTPS, identity encoding, bounded exact sizes/hashes, 30-second socket inactivity timeout, 180-second per-body and 1800-second batch deadlines checked while reading. These are application bounds, not independent egress/time enforcement. Stage lock and exclusive transfer marker protect against normal duplicate execution; same-user/environment trust is not an OS sandbox.

## Verification

Exact script blob c7a2ff11e22b02742df42d279c178f6d2bef2178; exact test blob 30a9c6b00f802792de5f6b5afed14680fbc0fd6a. Ten generated offline Python controls executed in isolated Linux container, 10/10 passed: successful download and verified reuse, short body and no replay, excess body, wrong digest, bad cache, redirect scope, path escape, symlink, source identity and unsafe directory. Subsequent owner terminal receipt reports successful WSL staging of all exact archive bodies; no independent filesystem inspection. Actual reviewed graph count, size, publisher host and use decisions independently inspected via GitHub connector. Source/runtime/environment scope and existing bridge v1 untouched. Runtime-only installation now reconciled above; native archive identities reconciled; exact transaction simulation and installation remain unverified.

## Protected installation (attempted; STOP)

One owner-invoked scoped sudo exact offline Ubuntu-24.04 installation of 60 reviewed local package bodies (57 new, three exact upgrades, zero removals). Protected root-owned staging, original notice and hash binding, exact APT simulation, preinstall path-set and baseline guard, durable journal, actual inventory delta, unprivileged compiler and tool smoke checks. No new package acquisition, other distributions, model/native product/installer, hosted runs or acceptance changes.

Static exact source and signed plan comparison; previous pure guard/stage checks retained. Exact new wrapper could not be copied into agent container for syntax execution (network unavailable); owner command compiles source before invoking. No actual APT hook or privileged execution yet; fail closed, preserve root-owned journal; no replay.

Journal reservation precedes root staging and issued marker precedes APT; protected local-only configuration and preinstall hook guard the exact transaction. Root worker receives reviewed source via stdin with no root imports from checkout; APT package maintainer scripts remain allowed under the exact approval. No independent network sandbox or independent host attestation. Keep all root journal files and owner cache. On STOP do not retry or run repair commands until reconciled. Owner runs guarded fast-forward, exact blob/HEAD and syntax checks, execution, clipboard in one PowerShell block. Original installation authority was exercised; do not reuse. Read-only recovery only; owner syntax preflight, exact pinned worker, bounded APT errors and inventory comparison. Privileged journal read is confined to this existing transaction; no mutation or repair.

## Reconciled installation refusal and proposed correction

Owner recovery shows hook exit 71, APT 100, unchanged inventory and clean dpkg audit. Hook input was not recorded. Agent isolated APT 3.0.3 reproduction with two generated packages and fake dpkg shows --no-download yields empty hook input; file-only method directory with no --no-download yields both exact local paths, and deliberate hook refusal prevents any dpkg execution. [Evidence](./WSL_V21_NATIVE_INSTALL_RECONCILIATION_2026-12-01.json). Not actual Noble verification. Propose one fresh exact transaction using file-only APT acquisition (only root-owned file method exposed, no remote sources/methods), retaining protected hashes, exact solver, full preinstall path set, baseline, durable journal, post-delta and tool smoke checks. Preserve original failed journal; no removal, repair or replay. New privileged attempt and changed acquisition configuration require distinct owner authority; no new archive download or broader OS change.

## Corrected file-only installation (current)

One fresh owner-invoked protected offline Ubuntu-24.04 transaction for exact previously reviewed 60 archive bodies, 91,443,642 bytes, 57 new packages, three disclosed upgrades, zero removals; local-file-only APT method, empty repository configuration, no remote acquisition, exact original solver, archive, licensing, preinstall and inventory guards; preserve old journal; no replay or other package changes. [New owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-approves-one-corrected-file-only-native-installation). [Preparation evidence](./WSL_V21_NATIVE_INSTALL_FILE_ONLY_PREPARATION_2026-12-01.json): independent generated fixture reproduces empty input with --no-download and exact two paths with file-only acquisition. Deliberately refused before mutating dpkg calls; fake dpkg queried foreign architectures only. New worker static review; exact full script syntax preflight and actual installation pending. New root-owned journal distinct from failed original, compare complete prior baseline, expose only file method, no remote methods or package sources, original guard preserved. No replay or repair on STOP.

## Clipboard convention

For requested owner terminal output, keep it visible and copy the bounded result using PowerShell `Set-Clipboard`. Never capture credentials or unrelated private logs.

## Remaining within consolidated scope

Adapt previously reviewed Pillow source build and native prerequisite delivery to WSL without altering hosted guards or weakening applicable notices, hashes, build features or original admission predicates. Retain reviewed native/toolchain inputs privately with separate exact identities. Implement Linux execution/receipt adapter in the existing bridge, then separately bind approved 19 admission and 53 backend synthetic validation nodes. No hosted acceptance substitution or promotion without distinct applicable authority. Official/source/workstream score remains unchanged.
