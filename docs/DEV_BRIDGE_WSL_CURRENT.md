# PilotODIN Development Bridge v2 | WSL staging

Owner-approved setup on 1 December 2026. See [governing policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-consolidated-wsl-development-bridge-v2-preparation). Existing Windows bridge v1 and its reconciled 53/53 receipt remain unchanged.

## Actual owner-reported prerequisites

WSL2 existing Ubuntu 26.04.1 (Python 3.14.4) retained; separate Ubuntu-24.04 installed and account provisioning complete. Owner terminal shows Ubuntu 24.04.5 Noble, x86_64, UID 1000, system Python 3.12.3, both distributions registered as WSL2. Owner reported 160.76 GB free on C before staging. No claim of installed dedicated runtime, complete native toolchain or Linux validation. Do not replace either system Python. Existing Windows bridge uses owner Administrator PowerShell; WSL stage uses the existing unprivileged Linux user, no sudo or added elevation.

## Stage 1: complete, do not replay

[Owner terminal receipt](./WSL_V2_STAGING_RESULT_2026-12-01.json): 49/49 non-Pillow archives, 96,633,637 bytes, and CPython 3.11.18 archive SHA256 verified; 145,922,011 total archive bytes. Owner reported 160.76 GB free on C before staging. Staging grant consumed. Preserve private Linux directory `~/PilotODIN-DevBridge-v2`, archive bodies, reviewed-inputs and attempt markers. Do not delete or reacquire these inputs or run the old bootstrap command again. Original staging instructions: [previous runbook](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/4842bdbf3e707592bddd5db3bd4c6b650a5b98df/docs/DEV_BRIDGE_WSL_CURRENT.md).

## Stage 2: provenance and notices reviewed; do not replay

[Build attestation receipt](./WSL_V2_RUNTIME_PROVENANCE_RESULT_2026-12-01.json) and [notice review](./WSL_V2_RUNTIME_NOTICE_REVIEW_2026-12-01.json) support private internal development only. Owner-local verified attestation, exact public immutable release asset and signature/identity/digest match. Self-hosted publisher runner; independent certificate-chain/transparency log verification not repeated. 59 notice files, 29 unique contents, including LGPL-3.0 and MPL-2.0 notices. Preserve all notices and upstream pinned references. No redistribution or release licensing clearance.

## Stage 3: isolated runtime installed; do not replay

[Owner-local fixed receipt](./WSL_V2_RUNTIME_INSTALL_RESULT_2026-12-01.json) reconciled: exact CPython 3.11.18 x86_64, cpython-311-x86_64-linux-gnu, 4,949 archive entries, 150,101,365 expanded bytes, 59 notice paths/29 distinct contents preserved, empty venv PASS. Runtime-only operation consumed. Retain private runtime-cp31118-20261124, staged archives and journal. Application packages NOT_INSTALLED; Pillow HELD. Prior invocation remains in immutable parent 55ff3e475533ceed41bc6dd770069319ff309140. No independent host access or native/application acceptance.

## Stage 4a: native prerequisite plan complete; do not replay

[Inventory](./WSL_V2_NATIVE_PREREQUISITES_2026-12-01.json) and [signed APT plan result](./WSL_V2_NATIVE_PLAN_RESULT_2026-12-01.json): 60 unique packages for all 19 explicit roots; 91,443,642 archive bytes, 330,897,408 estimated installed bytes. No package bodies downloaded or installed. Exact owner-local result retained in receipt, planner attempt consumed. Ubuntu keyring/signer match; receipt consistency reviewed, local signature logs and package bytes not independently inspected. Previous planner command retained at 9a968362fb3a5f76a98a413ffff70d9147ef2922.

## Stage 4b: zero-transfer acquisition stop reconciled

[Failure receipt](./WSL_V2_NATIVE_ARCHIVES_STOP_2026-12-01.json) retained. [Recovery receipt](./WSL_V2_NATIVE_ARCHIVES_RECOVERY_2026-12-01.json): owner reports original marker, receipt and archive directory absent. Source requires marker and directory before first network request; zero transfers established within the observed implementation, not independent host inspection. Original parser bug reproduced on Linux; owner autoconf-archive query was exit 1/empty, already handled, so exact triggering package/exception remains unknown. Original attempt closed without replay. No installation.

## Current step: corrected exact archive acquisition

Prepared replacement P4-WSL-V2-NATIVE-ARCHIVES-20261201-R1, within the unchanged [owner-approved exact scope](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-exact-ubuntu-2404-native-toolchain-transaction). One owner-local unprivileged acquisition and notice inventory of exactly 60 pinned .deb bodies (91,443,642 bytes) from archive.ubuntu.com HTTPS; zero redirects/retries, per-body 180s and batch 1800s application deadlines, 30s socket timeout, private exclusive destination and attempt marker, exact pre-existing package-version guard, SHA256/size/package/version/architecture checks, bounded temporary tar inspection only. No sudo or installation at this stage. Preserve archives and notices; reconcile before reviewed offline exact installation. No other distribution/Windows/system Python/data changes, hosted replay, product/native/model/installer execution, redistribution or acceptance change. R0 target.

Exact [corrected acquisition script](../tools/wsl_native_archives_r1.py) blob 7f32ba39215795cf92ea154a34cd1a995e7cf306. Original 60 package rows unchanged. 12/12 parser regression cases passed on extracted identical parser in Linux container, including real dpkg-query status checks and a generated deb field witness. Full revised acquisition not independently executed. Before downloads, embedded tests run, old and new markers/receipts and work directory must be absent, all 60 current versions must match baseline. STOP identifies stage/package/exception class and bounded HTTP or subprocess exit codes when applicable. No blind replay after marker or uncertain outcome.

Invoke once from existing PowerShell in repository by fetching live branch, verifying preparation commit and script blob, then piping exact source to Ubuntu-24.04 non-root system Python. Copy fixed JSON to clipboard. No sudo or installation. On PASS review notices and prepare offline package-manager transaction; existing explicit scoped authorisation remains valid. On STOP preserve all artifacts, reconcile specific stage and package.

## Exact source and transport binding

Existing reviewed harness da35086aedade7c6d8be7c1872ebe9c84613c773: manifest ea4de3f3123bba0f952b76327a3ab8f3d6d8e206, disposition b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754, Linux lock 736a27560eccd492d817ccf26c56d3f0836c6ee4 and eight unchanged pure verifier modules. All 11 source pins match current Git tree. Copy only those exact bytes into private Linux-owned source staging, check inventory and import origins, reuse original archive metadata/notice and lock graph validation. No hosted driver execution or environment-marker spoofing.

49 reviewed files (pip 26.3 plus 48 of 49 application wheels, excluding Pillow) from exact files.pythonhosted.org URLs: 96,633,637 accepted body bytes. No archive redistribution, arbitrary URL or package resolution. One additional runtime body 49,288,374 bytes, release 20261124, asset 788324768, full filename cpython-3.11.18+20261124-x86_64-unknown-linux-gnu-install_only.tar.gz, SHA256 ef0764e884b5e123692281b91bf388f8ebfd0afb41d6a212bb4f2779e51abf0e. Publisher [immutable release](https://github.com/astral-sh/python-build-standalone/releases/tag/20261124) metadata and tag commit 48d61fcd7d85d7013b95576f62f779008c316a63 observed through GitHub; runtime archive retained; private runtime identity and empty venv PASS per owner receipt; build attestation and internal-use notice review reconciled. Do not infer equivalence to managed runner binary. Total accepted archive bodies 145,922,011 bytes (excluding protocol overhead and later native inputs). At most 50 new archive transfers plus one runtime redirect; no automatic transfer replay. Direct HTTPS, identity encoding, bounded exact sizes/hashes, 30-second socket inactivity timeout, 180-second per-body and 1800-second batch deadlines checked while reading. These are application bounds, not independent egress/time enforcement. Stage lock and exclusive transfer marker protect against normal duplicate execution; same-user/environment trust is not an OS sandbox.

## Verification

Exact script blob c7a2ff11e22b02742df42d279c178f6d2bef2178; exact test blob 30a9c6b00f802792de5f6b5afed14680fbc0fd6a. Ten generated offline Python controls executed in isolated Linux container, 10/10 passed: successful download and verified reuse, short body and no replay, excess body, wrong digest, bad cache, redirect scope, path escape, symlink, source identity and unsafe directory. Subsequent owner terminal receipt reports successful WSL staging of all exact archive bodies; no independent filesystem inspection. Actual reviewed graph count, size, publisher host and use decisions independently inspected via GitHub connector. Source/runtime/environment scope and existing bridge v1 untouched. Runtime-only installation now reconciled above; full native dependency graph remains unverified.

## Remaining within consolidated scope

Adapt previously reviewed Pillow source build and native prerequisite delivery to WSL without altering hosted guards or weakening applicable notices, hashes, build features or original admission predicates. Retain reviewed native/toolchain inputs privately with separate exact identities. Implement Linux execution/receipt adapter in the existing bridge, then separately bind approved 19 admission and 53 backend synthetic validation nodes. No hosted acceptance substitution or promotion without distinct applicable authority. Official/source/workstream score remains unchanged.
