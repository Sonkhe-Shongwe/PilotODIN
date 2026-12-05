# P4 | Consolidated generic x64 / Haswell A/B preparation

1 December 2026. Operation P4-CPU-BACKEND-AB-CONSOLIDATED-PREP-20261201. Live parent d67b8a5e0dfbdc59e6b0087bf4ec942a19d95866; exact isolated LIA-2 base 8a2e0d2c5247f28d64256fd80983371d0f5b53d1. Owner explicitly authorised one consolidated source preparation, including a fail-closed host CPU/OS gate; no CI or native execution until reviewed. [Authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-consolidated-cpu-backend-ab-preparation). Reuse [verified archive inventory](./P4_B12864_OWNER_SUPPLIED_ARCHIVE_REVIEW_2026-12-01.md) and [prior run receipt](./P4_LIA2_TRACE_NATIVE_PROFILE_RESULT_46598964913.json). No new acquisition, actual host inspection, native execution, CI, production integration, release or acceptance change. R0.

## Exact dormant source candidate

- Final candidate [a09a73683fcbeb39f9d9c427be5898b8a332ce71](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/a09a73683fcbeb39f9d9c427be5898b8a332ce71), tree a9542c90d390bfc6b338c4af4014048a74dd3fa7; earlier intermediate 351ad93a74bcbb7b06ca6f1dbc4eb51ef0902e93 preserved, both detached from live product branch. Two commits, nine changed QA/test files against exact historical source; no workflow changes. Original strict harness, original strict driver, evaluator and historical evidence remain unchanged. The shared OwnedJob helper adds an optional affinity check only for this candidate; no live product source change.
- Hard disarm: EXECUTION_BOUND=False, APPROVED_NOTICES={}, APPROVED_PROBE_SHA256=None, ALLOW_B_AFTER_INACTIVITY=False. No existing consumed activation is reusable. No activation or executable bound driver created; no new workflow or marker. A new exact one-use execution decision and reviewed binding required.
- Reuse fixed archive/model identities, guarded transport, metadata notice/pointer, scratch bounds, ZIP safety, PE ordinary/delay import validation, loopback auth, batch-log parser, strict diagnostic scorer, owned suspended job and settlement. Stage one exact archive once into two isolated runtime roots; expected generic file hashes/imports from retained prior receipt, Haswell hash/size from pinned owner-supplied archive with identical import names. Reject any unexpected selected member or closure; require staged member recheck before launch, and actual nine-file module closure from the corresponding runtime root at ready. External Windows dependencies and dynamic loader control are still subject to prior requirements; module snapshots are not independent complete image-load/egress proof.
- CPU gate uses single Windows processor group, exact process affinity mask (at least two CPUs), Windows GetEnabledXStateFeatures mask XMM/YMM bits 1/2, and fixed PowerShell/.NET X86Base.CpuId probe for every allowed CPU. CPUID leaf 1 ECX bits 12/20/26/27/28/29 (FMA/SSE4.2/XSAVE/OSXSAVE/AVX/F16C), leaf 7 EBX bits 5/8 (AVX2/BMI2); managed AVX support must also be true. Probe process affinity narrowed per CPU, observed processor ID before/after, initial mask restored; no Add-Type or native build. Require complete ordered results, exact types and masks; fail on unknown/mismatch. Recheck parent affinity/XState before each launch; suspended worker mask must match verified parent before resume. This is proposed host evidence, not measured actual compatibility. No probe performed in this session.
- Windows OS state API: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getenabledxstatefeatures ; managed CPUID: https://learn.microsoft.com/en-us/dotnet/api/system.runtime.intrinsics.x86.x86base.cpuid ; process affinity: https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.processoraffinity . The fixed existing PowerShell 7 path and executable hash must be independently reviewed and bound with its actual .NET/runtime dependency identity and use rights. It is not yet bound; no trust from path or version alone. Source probe has 20s timeout and 16KiB accepted response cap; not a native inference worker or independently proven OS containment. No new probe dependency installation. Actual Windows PowerShell/Win32 behavior, exact host tool and inherited process-affinity evidence remain unverified.

## Finite comparison contract (proposal only)

| Variable | A | B |
|---|---|---|
| Runtime | b12864 generic x64 | b12864 Haswell |
| Model | LFM2.5-1.2B-Instruct-Q4_K_M.gguf, same pinned revision and bytes | identical |
| Generation / prompt threads | 2 / 2 | 2 / 2 |
| Context / logical / physical batch | 2048 / 2048 / 512 | identical |
| Parallel / GPU / max output | 1 / 0 / 128 | identical |
| Cache | disabled; fresh worker | identical |
| Workload | dataset_overview, filtered_median (original strict bodies/scorer) | same fixed order |
| Inactivity / absolute request limit | 60s / 90s | identical |

A and B use two short original cases for a narrowly scoped performance-only comparison, not the full strict screen. This is a deliberate experimental decision: the historical 1030-token long request timed out before B, so including it in the sequential first A/B would risk preventing a measurement of the backend variable. Preserve the original strict nine-case inventory and long case, prior exact failures and 60s strict timeout; do not substitute these exploratory scores, award credit, tune prompts or silently extend strict time. Stop any failure/timeout without B after A fails to complete/settle; a wrong exact answer is retained as a grade, not a safety failure, and does not itself stop measurement. Require actual same batches, exact token parity, no cache reuse, positive owned settlement and correct module closure. Report startup, prefill/decode tokens/s, wall latency, completion counts, semantic grades, peak observed resident/commit/available memory; TTFT remains null for non-streaming. Do not assert actual speedup, qualification or model adoption.

Future single approved hosted job only: prior standard public Windows runner route, attempt 1, 30 min job and 24 min shared driver deadline including 30s settlement reserve, 150s startup cap, 2 GiB admission and 1 GiB scratch cap, one heavy worker at a time; two launches maximum, <=136 local requests (2 x [60 health + 2 auth + 2 template + 2 tokenize + 2 generate]), four generation requests maximum. One exact runtime/model acquisition each, total 756316438 artifact bytes, 1048576 metadata bytes, <=20 external requests/hops, existing exact hosts and model notice/rights, no retry, no owner data, no paid resources, no release. Preserve 0.75 GiB training/load floor and all R02/R03/R06/E2/E/W/Gate C/D requirements. Before any activation: review exact source/test scope, approved probe tool and runtime identity, prior private-development-use rights, exact reviewed workflow/one-use binding, current host capability gate and source identity; do not infer separate approval from preparation. Any unavailable capability or unresolved admission stops before acquisition or launch as applicable. No separate speculative diagnostic loop. Existing independent no-egress/settlement, physical 8GB and production rights remain unqualified.

## Verification actually performed

- Exact final candidate tree comparison: nine changed paths, zero workflows, original strict scorer/harness/driver unchanged. Eleven connector source assertions passed: hard disarm, CPU gate before metadata, same threads, two short cases, no B after timeout, two roots, pinned member identities/imports/closure, exact observed module roots, suspended child affinity, strict source unchanged and no workflow changes. Source readback checked exact blobs below.
- Five new pure-Python synthetic CPU gate unit test methods passed locally in 0.001s on actual files matching final Git blob identities ad8bcb8f80f83073534fe08d07bc75e827f6a4b3 and 029d361fb59eae87fbd0100ba12cc78f61b44a20. Covered successful mask, absent required feature on either CPU, missing/reordered/duplicate coverage, malformed values, unsupported XState and unknown affinity. No actual Windows calls, PowerShell execution, process launch or network in tests.
- Updated existing profile/driver synthetic tests prepared (including wrong CPU module stops and settles), but whole candidate regression/compile and Windows probe execution NOT RUN. Local container has no PowerShell and no GitHub binary transfer/checkout route; no claim of integrated test success. Exact approved Windows probe tool/runtime identity is not established. Archive bytes rechecked size/hash plus generic/Haswell DLL and OpenMP notice identities; no extraction or binary execution. No candidate CI runs observed.
- Final source binding inventory (22 exact Git blobs; not an execution binding):

- `qa/p4_research/liquid_harness.py`: `821cd3e0ca5655ea90e423a2b4681420b72871b4`
- `qa/p4_research/liquid_cleanup.py`: `348ab73b54901ac05d4569ce84779050765c8e4a`
- `tests/test_liquid_harness.py`: `d9749dd8a282bf255cc727ff4d028a400d3b45b1`
- `qa/p4_research/liquid_host.py`: `d1b8a06176f9677807b3d58022930cb0da2faf10`
- `qa/p4_research/liquid_driver.py`: `4cc72f160866a36f015d54cffbb4d06282bd42ee`
- `qa/p4_research/liquid_stage.py`: `ac78e75a50b265726f30f8a3d56f5b3c9cca5c70`
- `qa/p4_research/dla_stage1_contract.py`: `3ddd48e82355975c7344119c4cd3e0692e1b2805`
- `qa/p4_research/dev_ai_01_diagnostics.py`: `9d664f29f3e9fb0158c63db42e41cf43a0a64ba0`
- `desktop/verify_live_bundled_inference.py`: `3fbad000075d338a91a41829642a658a385b2979`
- `desktop/offline_analytics_cases.py`: `4b2e3e7a2733b60506df5f2d252506e9eafd400f`
- `qa/p4_research/dla_v2_contract.py`: `696dc59e4a03b300edbbfbd9814dec4e12223409`
- `desktop/verify_inference_assets.py`: `ca74928616b07bd3e603713983b8f6a666536333`
- `tools/c5_archive_preflight.py`: `0f5b2d16b2b406f30dc87100594e1b400714e974`
- `tools/build_input_preflight.py`: `7d210fdbafe8a5ccbd5c5c643e3d74489b87e88b`
- `qa/p4_research/liquid_profile.py`: `4a23709feac265866859ea4122f53d3260dd5842`
- `tests/test_liquid_profile.py`: `445cdfd87c27c846b2f9b3ec9811a1282438e1ac`
- `qa/p4_research/liquid_profile_driver.py`: `d033b96d6d972d0f7ff3edbfef7ade96e2736988`
- `qa/p4_research/liquid_profile_stage.py`: `ecb356303c4368936c58e1fa55bbb5b9d56dd8e6`
- `tests/test_liquid_profile_driver.py`: `5c69ab542bdd256cd33c8f9a9be5d4cda49cb7ff`
- `qa/p4_research/cpu_ab_gate.py`: `ad8bcb8f80f83073534fe08d07bc75e827f6a4b3`
- `qa/p4_research/cpu_ab_probe.ps1`: `5ee2478d029fbc5f589c06ea590f5a292e33d0cb`
- `tests/test_cpu_ab_gate.py`: `029d361fb59eae87fbd0100ba12cc78f61b44a20`

## Disposition

Source candidate and synthetic gate prepared and held for consolidated review, not execution-ready. Do not replay prior approvals. Next: review exact candidate, run remaining permitted source/synthetic tests within a specifically applicable scope, settle the reviewed probe tool/runtime identity and one-use binding, then separate explicit authority for the single bounded A/B experiment. No new model, product change, phase advancement or installer. Official P4 14/20 (70%); source 15/17 (88.2%); C5 8/8 scoped; D 0/2. No extra points or progress percentage for unmeasured performance. Preserve all prior detached candidates and unknown owner-local work. R0 additional expenditure.
