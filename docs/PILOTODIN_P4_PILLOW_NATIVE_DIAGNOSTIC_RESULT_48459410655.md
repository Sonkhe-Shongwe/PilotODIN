# P4 | Targeted native diagnostic terminal result

10 December 2026 SAST. Operation P4-D1-PILLOW-NATIVE-DIAGNOSTIC-01, candidate d06b1119b846afbfc135c08f052b8378394dbe27, tree baa94d029a60a0ab67030fb3f05697ce54b32ab1. Exact [write-ahead](./PILOTODIN_P4_PILLOW_NATIVE_DIAGNOSTIC_WRITE_AHEAD_2026-12-10.md) b595c717988c94ae6ecbd2b5c04bf65b54192945 and [issued receipt](./PILOTODIN_P4_PILLOW_NATIVE_DIAGNOSTIC_ISSUED_48459410655.md) 9b36b1c46e964e10cd3f365932a22a91578e8a09. Development fa8e40741e43aae11226c4a74b8a938194db4c73, state 174bc794857cbb9cf256e4c7985f6f94d6c6d1f1. All eleven task pins matched; fixed register read. Exact control ref d06b1119b846afbfc135c08f052b8378394dbe27; [run 48459410655](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48459410655), push attempt1, job148855680006, terminal failure, created 2026-12-10T02:48:13Z, updated 2026-12-10T02:55:51Z; setup and complete job pass, build step exit1. One-use targeted unknown-cause diagnostic consumed; no replay.

## Actual bounded evidence

Host 20261129.381.1, Python 3.11.9, Python SHA256 5f7b89a612c9b8af1d6456cdfcd1dbe5ca630849e79aebced9bee9a6694952ec, Git 177bc8a9af84fa3a400c694c975fda731d048279c074e1a93947ce8b067ebb48, curl 73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805. Seven actual input hashes passed; total 10257846 direct bytes:
- pip-26.3-py3-none-any.whl | 1950951 | f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13
- packaging-26.4-py3-none-any.whl | 140049 | 81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2
- setuptools-84.2.1-py3-none-any.whl | 876263 | ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2
- pybind11-3.1.0-py3-none-any.whl | 319402 | b8488090f8acffbcb6b5d6a85571a6827a0a2981ffb75e5a0b27b87c4a6b7dd0
- delvewheel-1.13.2-py3-none-any.whl | 60391 | acdb03e1d7040982db65e525065f08163e9dedad54eeb8c7038be61f76c08816
- pefile-2024.8.26-py3-none-any.whl | 74766 | 76f8b485dcd3b1bb8166f1128d395fa3d87af26360c2358fb75b80019b957c6f
- vcpkg.exe | 6836024 | 191ee64b0887af80aad3eff6c5e888ab733d3ef2182885ed4747b4574c201834
Six builder metadata/notice checks passed at scope (pip:43, packaging:5, setuptools:17, pybind11:1, delvewheel:1, pefile:1). Commands1–23 all exited0: downloads, venv, pip installation/check, exact source Git checkouts, vcpkg acquisition. Command24 Python builder exit1 in 432624ms; native vcpkg START then EXIT1. Complete 40360-byte command sample SHA256 f7bc2d1b41742f6251f21625f43b91a4493d9773092fb95fe83662dc9c8d2f39, 513 lines, 33 excerpted, 480 omitted, candidate errors3, first line420. Explicit failed port openjpeg:pilotodin-x64-windows. Installing port20/22, earlier elapsed records include aom, libavif and libwebp; no full per-port inventory or inferred production completion. Exact selected lines:
- 408: Installing 20/22 openjpeg:pilotodin-x64-windows@2.5.4...
- 410: Building openjpeg:pilotodin-x64-windows@2.5.4...
- 418: -- Applying patch pilotodin-osv-2025-219.diff
- 419: -- Using source at [PATH]
- 420: CMake Error at [PATH] (message):
- 421:   PILOTODIN_OPENJPEG_PATCH_IDENTITY
- 422: Call Stack (most recent call first):
- 424: 
- 425: 
- 426: error: building openjpeg:pilotodin-x64-windows failed with: BUILD_FAILED
- 427: See [URL] for more information.
- 428: Elapsed time to handle openjpeg:pilotodin-x64-windows: 958 ms
Four complete port samples, no unbounded raw log upload:
- extract-err.log | 0 bytes | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 | 
- patch-pilotodin-x64-windows-0-err.log | 73 bytes | e6403ddee263380f5eba6877124db1ac6f49ecd3e12e97d101b527c96d19e79e | Checking patch CMakeLists.txt... / Applied patch CMakeLists.txt cleanly.
- patch-pilotodin-x64-windows-1-err.log | 95 bytes | 9e3155da0578e6de41f2494e5ed4cf5af854086ca3ff9eb32afe89867189bde5 | Checking patch thirdparty/CMakeLists.txt... / Applied patch thirdparty/CMakeLists.txt cleanly.
- patch-pilotodin-x64-windows-2-err.log | 87 bytes | d7221cf55d9f0a767a6dea6931734a4381701ddd0eeec3688d3844da8b539f2a | Checking patch src/lib/openjp2/j2k.c... / Applied patch src/lib/openjp2/j2k.c cleanly.
All three patch application logs show clean application, including j2k.c. No PATCH_VERIFIED marker, no OpenJPEG native compilation, no completed wheel/inspection/production rights. Stop {"reason":"COMMAND_FAILED","scratch":"RETAINED_ON_DISPOSABLE_RUNNER","settlement":"UNKNOWN","type":"RuntimeError"}. Provider orphan cleanup is not independent scratch/descendant settlement. Billing uninspected, no paid resources requested. No product/lock/owner device/installer/release change.

## First decisive failure and distinction

Diagnostic objective succeeded: concrete refusal at guarded OpenJPEG port, not generic unknown vcpkg failure. Exact recipe blob 1e846c0f336680ac7a7fdf36ad81e2679bc99aa0 calls bare git hash-object --no-filters on SOURCE_PATH/src/lib/openjp2/j2k.c, captures stdout and RESULT_VARIABLE, then fails if result is not zero OR stdout differs from expected ad76aca7da90dc9ddd8e106918d15ad4d6b57210. The guard logs neither actual result nor observed digest on failure. Thus failed condition is established; exact reason within guard (Git resolution/exit versus true byte mismatch) remains unobserved. A successful patch application does not prove full file identity. Do not call this a compiler failure, assert CRLF or disable/normalize away the exact byte check. Read-only exact registry source inspection: scripts/cmake/vcpkg_extract_source_archive.cmake 7b090c5eb2a42e18caf04856836556c81c2089e0 extracts, applies patch set, renames; scripts/cmake/z_vcpkg_apply_patches.cmake 9a270ba2b36638932bbb7dd9a44207c86743e91a resolves Git via find_program(GIT NAMES git git.cmd REQUIRED), invokes resolved GIT with core.autocrlf=false and --ignore-whitespace, checks return. Our guard uses bare git rather than that resolved path. Earlier patches 6fb3b0caa49bbac3dd140fb638f884d34c4dde81 and 4cc471bb6b7536810796134581b3799efc2f8a80 affect only CMakeLists files, not j2k.c. Tool-resolution difference and byte/line-ending differences are hypotheses, not proven causes.

## Route disposition

One unknown-cause diagnostic used. New material evidence localizes failure to exact source guard; two earlier causal corrections retained. Per AGME no automatic retry or third correction on speculation. Next authorised preparation: independently reproduce the exact pinned j2k.c patch using upstream source and actual registry Git apply arguments in disposable offline fixture; inspect CMake result comparison, Git path resolution and raw LF/CRLF blob differences; establish whether a distinct justified verifier correction preserves exact source identity, otherwise park. Any eventual hosted acquisition/native execution requires a fresh exact owner grant; no relaxation of patch identity. Nightly alternative remains unadmitted, no generic repeated search. Existing production wheel/rights/kit/GUI host open, PFC06 exhausted, 08.1/Qwen/M01 parked, PFC-D unchanged, installer/release held. No new candidate or acquisition in this transaction.

Package07/12 previous/current0/5 (0%), passed2/12, excepted0, official14/20 (70%), source15/17 (88.2%), D0/2. No newly earned/reopened IDs, delta0, maximum immediate official credit0. Preserve all182 detached and owner-local custody. Full local state validator not run.
