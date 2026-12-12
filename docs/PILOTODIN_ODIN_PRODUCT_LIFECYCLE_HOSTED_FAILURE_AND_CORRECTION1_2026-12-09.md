# PilotODIN | Hosted lifecycle failure and causal correction 1

9 December 2026. [Actual failed run 48315034640](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48315034640), job 148342038553, attempt1, head 63f28e7a4ad7912681ee6453466f4b5af80f1b9b, terminal failure at 2026-12-09T13:50:52Z. [Prior activation](./PILOTODIN_ODIN_PRODUCT_LIFECYCLE_HOSTED_ACTIVATION_2026-12-09.md) 8073218c1e50c70fe7f84119de9ac3e5fcaea41c. Owner scope unchanged; AGME permits two evidenced causal corrections, this is correction1. No blind rerun of prior activation.

## Actual failure and retained positive evidence

Actual job log retrieved (27686 characters,365 lines). Setup succeeded, managed tool identities5/5 and image20261129.29.1; exact source2356 regular files/32511127 bytes verified. Pillow same-job wheel 9939792 bytes SHA256 1d0b9f57df67a38c92fd5993045a3b4f5cdead3ee299855c7991104d7c0258e3, metadata9e7bde5a1d3ec5057fe54bda5d0526e9e138c9c3278c85505ce1bf4c1b43067b, notice d78d36db2ed6962dc1960c227d49dd114bd3de4b00c06c95e114c6d269dea8b7, Brotli checks passed. Staged archives80,77 direct GETs,126400985 body bytes. Python install and frontend npm graph/typecheck successful. Actual relevant lines:
```
2026-12-09T13:41:15.1141655Z P4_MANAGED_INPUTS_PASS 5 20261129.29.1
2026-12-09T13:41:17.3176486Z SHEA_SOURCE_BLOBS_PASS 2356 32511127
2026-12-09T13:50:09.4854620Z SHEA_STAGED_ARCHIVES_PASS 80 77 126400985
2026-12-09T13:50:46.8083095Z P4_FRONTEND_TYPECHECK_PASS
2026-12-09T13:50:48.3648719Z SHEA_COMMAND 184 python 2
2026-12-09T13:50:48.3650730Z P4_TEST_OUTPUT_SHA256 3bcbf1f6f76847fda0f692fe7ae546a247f3b942a4f3436e399b7827c5a1778e
2026-12-09T13:50:48.3653422Z P4_TEST collecting ... collected 12 items / 2 errors
2026-12-09T13:50:48.3667702Z P4_TEST E   RuntimeError: Invalid paired Live Dev network mode
2026-12-09T13:50:48.3680355Z P4_TEST ============================== 2 errors in 1.15s ===============================
2026-12-09T13:50:48.3680762Z SHEA_STOP COMMAND_FAILED_184
2026-12-09T13:50:50.8166361Z P4_HOST_SETTLED exit=1 scratch_removed=true no_artifacts=true
```
Pytest exited2 during collection, outer1. Zero functional cases executed; frontend source contract tests not reached; no actual supervisor pass or failure proved. GitHub terminal job failure, zero artifacts, scratch settlement observed. Prior synthetic journal remains valid within own scope. Full raw logs provider-held; selected exact excerpts retained. No new data/model work.

## Causal correction (harness only)

Exact product network_policy.py fa0503b21a004b4b998cd7487b2180ba6f2cc3e9, parse_network_mode requires explicit network mode local-only or standard together with dev server mode, exact loopback origin http://127.0.0.1:5173, port8000, fresh 64-hex capability, absence of hosted-native auth and desktop session. Existing prior QA script set only network mode. This is an agent-authored harness configuration defect; product fail-closed behavior correct. No product guard edits, no standard/cloud fallback. Corrected QA b94176c71cab212dbd54ad4486ca00a6b9254ed1, tree edaa3bb242f64bbbf847781b65503c8bb7d77eb8, script blob 347c40d381fcc11f27e9cfaf824d58845ad7160b (one file changed from 702b5fdaee4193b870605b56da7a1380ce3167cb). Exact full paired local-only environment, generated ephemeral fixture capability never printed, clean inherited environment, direct runpy of exact network policy before dependency transfers, requires local_only and EXPLICIT_MODE. Same environment passed to pytest. No OS isolation claim. Source 62172ae07b56b56133edb066b2c0a6a0421f3850, tree 1a0ab7f2dbdc34fe776869d839e130ef65e451d3, frozen tests, dependency catalogue and all expectations unchanged. Same reviewed public standard Ubuntu24.04 one job25min, 300s pytest, 30 backend +2 frontend tests/typecheck. R0 public repository rechecked; no paid resource, artifact, persistent cache; account billing uninspected. Reprovision fresh reviewed dependencies in disposable runner only. New control activation 84b337e70a0118349a82c2fa1d1595bafe1e6a94, expected parent 63f28e7a4ad7912681ee6453466f4b5af80f1b9b, tree 51e63b4539039f48f7b9f9aae3bb51abdf1c8f6b, workflow b4f7c010f3d551339a957fadabf3fc78933e4997, request42bde3a6668ec8a8088a7e3bb58663d18e104f42, two paths only. First run reconciled and no replay; exact correction issued only once after write-ahead. If new failure, diagnose actual first cause; one remaining causal correction within original boundaries, not arbitrary retries.

P4 package03/12 previous/current2/4(50%), packages passed2/12, excepted0; next03.3 actual model quality/safety. Official14/20(70%), source15/17(88.2%), D0/2, M01 parked6/8, C01–C04 16/16. New/reopened checks0, deltas0, maximum immediate credit0. Independent formal qualification and six original open checks unchanged. No active product promotion, actual model, fit, user data, owner-device, phase advance, installer or release. Prior M01/06/08 suspended. Full validator not run; targeted state/diff/readback. 
