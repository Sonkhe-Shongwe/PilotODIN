# P4 | Second causal Pillow correction, full-script offline simulation and exact binding

9 December 2026. Owner directed "okay lets do that" after recommendation to correct and review full scripts and simulate before another hosted run. Preparation only, no new acquisition/native activation authority. Starting development HEAD cbe480bfe399be4236e70feea03c63f15ea9954e, state 9bae3869888462a99fe1ce763c7bfda4a147200e, product 88d5f01c278aac7267b8e5b4e8b918787c7c9cbe. Prior candidate 5b1a447aff40a3243bfe87ad620a6b30e08567a3, run48411336957/job148687471977 terminal refusal, consumed/disarmed. All nine live pins matched; fixed register read; no pending operations. First metadata failure resolved in actual second run: all seven direct input hashes, six builder metadata checks and builder setup passed; vcpkg rejected the patch filename as triplet. Exact prior receipt 44128eb244b4ad2b1e09088f01899933fef2fe8d.

## Correction and independent offline verification

Exact old builder Git blob 4efead5a03559a14a5b7fc13e05f6df4dec1c60d and controller 4afa800cbc2ae6e8bf47df85a6e266152cbb8f1d copied from connector into disposable local test sandbox and independently rehashed before use. The sandbox could not resolve raw GitHub hostname, so exact source text was transcribed from verified connector results, and Git blob equality confirmed. Change only loop binding `for name, target, digest` to `for name, overlay_filename, digest` and destination `dest / target` to `dest / overlay_filename`. The original triplet target remains single-assignment and original metadata-root correction unchanged. Controller only changes operation ID; workflow and marker rebind exact new IDs/pins. Reverse substitutions reconstruct exact original files.

Actual CPython 3.13.5 offline tests, final rerun 15/15:
1. Full corrected builder source compiles.
2. Full corrected controller source compiles.
3. Old AST shows two target stores.
4. Corrected AST shows one target store.
5. Old builder reproduces exact wrong --triplet argument.
6. Corrected full builder function completes mocked install/wheel/repair/receipt; asserts correct Windows triplet and installed prefix, manifest/dependencies, overlay filenames/bytes, disabled cache/metrics, release/dynamic settings, zlib alias, feature settings, environment roots, raw/repair commands, receipt hashes and combined four native notices.
7. Reject wrong overlay port identity before any build command.
8. Reject missing native notice after simulated install.
9. Reject missing raw wheel before repair.
10. Full controller main completes simulated 26 external calls: seven downloads, six real synthetic ZIP metadata/notice checks (including nested setuptools metadata), builder venv and pip flags/lock, twelve Git commands with exact commit arguments, builder argument routing, synthetic patched source/wheel/RECORD receipt, offline exact wheel lock, inspection marker and scratch removal.
11. Reject bad downloaded archive identity.
12. Reject bad checkout revision.
13. Reject failed native build command.
14. Reject bad wheel RECORD digest.
15. Reject missing inspection pass marker.
Negative controller cases require STOP, no RESULT and retained simulated scratch. Actual external subprocess calls replaced with deterministic mocks, Windows host/platform/version emulated, synthetic pinned input/patch identities substituted in test fixtures (not in source), synthetic native/PE and inspection outputs are not native evidence. Real filesystem, ZIP, metadata, RECORD, hashes and Python branching exercised in owned disposable test directories. Full builder/controller reviewed; checked all eleven inspection feature names against pinned upstream Pillow features.py a7cf7318eaa2926b979c8d40dc355b65add4b77f and FreeType version 2.15.0 against pinned vcpkg manifest b377aa04563d7e69d397851c32231206890dda33. No remaining proven analogous variable collision. Native CMake/Windows loader, actual patched source, actual repaired wheel and inspection script runtime not tested. Full PowerShell/YAML syntax parser and full repository state validator not run. Local test harness SHA256 6364d9090002fff9a74b559e01c8c9e1d6ba03cec7207e8e597b63ba66409238 (sandbox-only, not a Git-retained harness); exact tested corrected builder SHA256 6b9328d858a5b90dc9f96c85bad1fdc34765f6e91d66bd4bb141cf0ebc96595b; controller SHA256 a7c9284782ee94e5ff1b75d0e987d20519efc7fb5edb6570031d7238ed16128b. Tested Git identities matched candidate creation and readback.

## Exact detached control

Candidate [cc3d44474df37d487360b23ccd42312707def3df](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/cc3d44474df37d487360b23ccd42312707def3df), tree 20f1ece09b13e115840e1002ad785fcd2e1d633f, parent 5b1a447aff40a3243bfe87ad620a6b30e08567a3. Four changed paths only:
- qa/hosted-engineering/pillow-corrected/build.py 3cfd9e2177595b269d67a4c2d346b701eb21d830
- qa/hosted-engineering/pillow-corrected/controller.py 0aba046d465e899b10e6e5384981bcca859ad7e9
- .github/workflows/standing-hosted-engineering.yml ccc9505e4c88f4525e0e5402daf708a539b4a9c9
- qa/hosted-engineering/request.json 3271b80ce2db4f223ca5f0eb291df588cba1a018
All other inputs identical (inspection, OpenJPEG patch, guarded port recipe). Connector verification 13/13: exact parent/tree, unchanged control, four paths, all input pins, unchanged other inputs, unchanged limits/scope/source route, zero run count, one-use gates, exact tested builder and controller, unrelated workflow unchanged, marker identity. No activation or native work. 181 known detached records, all historic and owner-local custody preserved.

## Next owner decision

Approve P4-D1-PILLOW-CORRECTED-03 exact candidate cc3d44474df37d487360b23ccd42312707def3df for one bounded Windows hosted acquisition, compilation and inspection under identical recorded restrictions. This is second causal correction within AGME; no replay. One standard public windows-2022 runner max85min, controller4500s, outer3300s/native3240s, seven direct downloads, max eight direct GETs, expected10257846 direct bytes, three shallow Git fetches, pinned vcpkg transitive traffic time-bounded but not independently aggregate byte/GET capped, R0 target, no paid resources requested, cache, upload, cross-run transfer, secrets, owner device, OS/security changes, product integration, ReportLab acquisition, redistribution, installer or release. Billing uninspected. Before activation verify exact live HEAD/parent/candidate zero runs, publish write-ahead, one expected-parent non-force update. Stop on first material failure, reconcile actual terminal evidence and reassess rather than blind replay or a third causal correction. Actual wheel, production rights/kit/GUI host remain unadmitted.

Package07/12 0/5 to 0/5, passed2/12 excepted0, official14/20 (70%), source15/17 (88.2%), D0/2. No newly earned/reopened checks, delta0, max immediate official credit0. No active product/lock/workflow changes. PFC06 exhausted, 08.1 and Qwen/M01 parked, PFC-D unchanged, P5/installer/release held.
