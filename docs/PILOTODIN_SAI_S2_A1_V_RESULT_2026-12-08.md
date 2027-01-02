# SAI-S2-A1-V | Generated-only static inspection verification

8 December 2026. Owner: "Authorise SAI-S2-A1-V: bounded independent synthetic verification of the detached static inspection mechanism using generated non-model inputs. Correct demonstrated defects within scope, preserve R0 and all safeguards, and publish exact reconciled evidence. No binary acquisition, hosted workflow activation, model execution, training or integration."

Reviewed HEAD bf32b60ad4ed3a63fcd33ee0e0af91fc2d6dc369, state 27a41c555b12e9018a2b0c8d3d3ca28cbfd02d11, integrated product 649ae4bc2fe0c8dd121b73ea6639cd4b3c5f08d9. [A1 receipt](./PILOTODIN_SAI_S2_A1_STATIC_PREPARATION_2026-12-08.md) 71c785ad2be4994541d865075d0281bace4e458b. R03.3 prerequisite only, R03.4 downstream, formal max credit zero. No other P4 gate or scope reopened.

## Actual execution and independent fixture oracles

Disposable ChatGPT Linux analysis container, Python 3.13.5, standard library only; no owner-device access. Exact original source copied from GitHub and independently Git-hashed locally: 06f92517e285b862bd359de7365d98aa5d651ee2. No real model weights, tensor arrays or runtime archive bytes. Independent struct-packed little-endian metadata, literal expected hashes of encoded values and UTF-8 template, independently constructed expected manifest and generated ZIP member hashes; archive fixture 51 members, 47057248 expanded bytes of repeated inert byte patterns, not executables. Test substitutes only expected model/archive size and digest constants for fixture identities, never changes structural bounds. Audit hook after source import denies socket/subprocess/ctypes and listed shell/spawn operations; socket creation refusal checked. No actual acquisition function invoked, no OS-level egress certification. No workflow activation, dependency install, native binaries, inference or training.

Actual runs:
1. Initial fixture run exit 1, 26 tests in 1.218 s, 17 failures and 2 errors (7 passed); anonymous TemporaryFile had zero links, triggering existing FILE_IDENTITY guard before parsing. Some negative tests accepted any Blocked, so this is fixture-invalid, not a parser score. Corrected fixture to NamedTemporaryFile, not product guard. Raw log Git blob hash c00ec40a90fc52caf330555c6bd6b584e7d518e8.
2. Original exact source with corrected fixture: python -I -B test_static.py original.py; exit 1, 26 tests in 1.719 s, 20 passed, 5 failures, 1 error. Raw log Git blob hash 281f61e588cb15f347afcd9a7a56eb28caccadc0.
3. Corrected exact source with identical test: python -I -B test_static.py corrected.py; exit 0, 26 tests in 1.385 s, 26 passed. Raw log Git blob hash 07a2baf383785cf2e8787ef88597b380e5ddf3e9. Timings are local synthetic test durations, not product performance. Log hashes identify observed local logs; raw traceback/log files not uploaded. This receipt preserves exact labelled results and observed exit codes, tested source and reproducible test code. No claim of independent second execution agent or OS-level isolation.

## Per-case evidence

| Test | Original | Corrected |
| --- | --- | --- |
| test_01_fingerprint | PASS | PASS |
| test_02_bad_magic | PASS | PASS |
| test_03_bad_version | PASS | PASS |
| test_04_truncated | PASS | PASS |
| test_05_duplicate | PASS | PASS |
| test_06_missing_template | PASS | PASS |
| test_07_bad_array | PASS | PASS |
| test_08_big_string | PASS | PASS |
| test_09_counts | PASS | PASS |
| test_10_hash | PASS | PASS |
| test_11_deadline | PASS | PASS |
| test_12_model_type | FAIL: Blocked not raised | PASS |
| test_13_eos_type | FAIL: Blocked not raised | PASS |
| test_14_eos_range | FAIL: Blocked not raised | PASS |
| test_15_invalid_utf8 | ERROR: UnicodeDecodeError | PASS |
| test_16_empty_model | FAIL: Blocked not raised | PASS |
| test_17_wrong_array_type | PASS | PASS |
| test_18_bad_bool | PASS | PASS |
| test_19_archive_valid | PASS | PASS |
| test_20_archive_hash | PASS | PASS |
| test_21_archive_traversal | PASS | PASS |
| test_22_archive_symlink | PASS | PASS |
| test_23_archive_wrong_method | PASS | PASS |
| test_24_archive_count | PASS | PASS |
| test_25_archive_reserved | FAIL: Blocked not raised | PASS |
| test_26_network_guard | PASS | PASS |

Six demonstrated defects corrected: enforce nonempty string tokenizer model field; parse UINT32 EOS field and enforce type/range against vocabulary count; normalise invalid UTF-8 to Blocked META_UTF8; reject Windows reserved DOS device member names. No thresholds relaxed. Existing exact publisher identities, 64 MiB metadata/4 MiB strings/1M array/4096-key/16 MiB member limits, same-file verification and default main refusal remain intact. No changes to transfer or actual runtime use policy. Correction only to observed defects.

## Exact detached custody

[Corrected candidate df514cad88ef77acb07664f33e4ccfdc4ac8087b](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/df514cad88ef77acb07664f33e4ccfdc4ac8087b), tree 29b2c6253037689360fde89c3e510873104522a2, parent 05d1524b7440eb42fc21e0c296783f1b64d80b05. Remote blob identities match independently computed tested local Git hashes. Exact diff two files:
- [Static inspector](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/df514cad88ef77acb07664f33e4ccfdc4ac8087b/qa/hosted_engineering/sai_s2_a1_static.py) 59e7051587a5353f81f9a29dac1ec50b49a3bf47
- [Generated test suite](https://github.com/Sonkhe-Shongwe/PilotODIN/blob/df514cad88ef77acb07664f33e4ccfdc4ac8087b/qa/hosted_engineering/test_sai_s2_a1_static.py) 3d7735d224013e0185d365991a441581151fffff
- Retained inventory 965c741029241ea70c3aeef1a90d3cff8d608783 and inactive workflow f279b89b1f6d3a49860b1b84b155593e4a6e23f3 unchanged; literal false and non-workflow path retained.

## Limits and next decision

SCOPED_SYNTHETIC_PASS_HELD. No actual GGUF or archive acquisition, actual metadata coverage, render/tokenizer parity, model quality or physical performance established. No exhaustive malformed format coverage, full GGUF tensor validation, independent Windows archive loader/rights verification, acquisition transport/redirect/timeout testing, executable wrapper or host settlement qualification. Exact model-only acquisition rights, pinned isolated R0 runner and bounded reviewed wrapper remain prerequisites. Reuse historical 51-member runtime evidence, no unnecessary runtime transfer. Next consider model-only rights and route admission plus exact wrapper preparation only under separate scope; if no material admission route, stop. No replay or auto-activation. Source-only plus generated parser verification does not change S1/HCE-3 hold, production source, official score, authority, E09 terminal failure or pending lists. P4 14/20 (70%), source 15/17 (88.2%), D0/2, C5 8/8 scoped. R0 additional paid resources requested; billing uninspected. Prior 132 detached records plus corrected candidate, owner-local uninspected. Documentation checkpoint only; structural and diff verification, full state validator not executed.
