# PilotODIN | Liquid token and template parity correction (source-only)

30 November 2026. Operation P4-DLA-V2-LIQUID-TOKEN-PARITY-CORRECTION-20261130. Live parent ec7a4bde74062fff23f24143cabceb4d33cd43ff. Owner continuation after failure diagnostic interpreted narrowly as source correction only; [authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#30-november-2026--owner-continues-narrow-liquid-token-parity-correction), blob 6a644fa04a642163d7e4bfa3d9e42ae81df2f19b. Previous [terminal receipt](./P4_DLA_V2_LIQUID_NATIVE_RESULT_46518080379.json) preserved, approval consumed and workflow disarmed. Native evidence: exact publisher match, one launch, HTTP 200, 129 rendered versus 130 usage tokens, 781.1 MiB peak observed resident, cleanup/scratch removed, no case grade.

## Corrections

- Upstream pinned b12864 server-context.cpp blob 7a234a6f543891de06fc01987baae963968334d5, lines 5333-5339 and 6420-6429: text completion tokenization uses add_special=true and parse_special=true. Preflight now explicitly uses both, with exact equality unchanged. No arbitrary +1 tolerance.
- Same upstream /apply-template invokes same OAI parser (6394-6408); server-common.cpp blob 18564b6e47cbe51d323b9ab2fb2e361df13e486d lines 1525-1599 includes response_format/json_schema. Forward entire unchanged fixed benchmark request to template endpoint, not reduced messages-only body. Request cap and exact existing routes remain. Native schema-rendering and special-token parity remain unproven until actual run.
- Record bounded finish_reason (allowlisted values or OTHER) and token_delta before exact mismatch abort; never raw answer. Preserve strict failure isolation, original semantic scorers and all 22 requests, acquisition limits and lifecycle.

Corrected detached QA source 6a1567855f4fa07b756114f70aa0c65224a3f5e5, tree 34f277b72c160cbf335f6a344b430303bbb48b00, parent 8027c1df2d3e7bfa6a581a9e3ffa706f2b4a4a79. Exact three-file delta: liquid_host.py, liquid_harness.py, tests/test_liquid_harness.py. No driver, stage, original scorer or model/runtime identity change. 14/14 local exact blob hashes and Python compile verified. Existing 8 harness tests + 3 new targeted methods = 11/11 in 0.035 s. Actual stage1/evaluator/V2 modules used for all 22 fixed request constructions; real LocalTransport serialization inspected via fake HTTP connection (44 POSTs, 22 template + 22 tokenize, no real socket or generation). Verified full request equality and no mutation, both special-token flags, cap refuses 23rd preflight, deliberate 129/130 mismatch retains diagnostic counts without raw answer and stops before grade, template HTTP 400/422 distinct from 401/500. Not real runtime tokenizer or a full native regression. No previous suite repeated beyond affected harness tests.

Exact corrected pins:
- qa/p4_research/liquid_harness.py: d020794c83cb5fac90bcf010ce7d9c2f71cc9b5b
- qa/p4_research/liquid_cleanup.py: 348ab73b54901ac05d4569ce84779050765c8e4a
- tests/test_liquid_harness.py: 55723fca45f6d1b32d5d6f80e061f936304ff319
- qa/p4_research/liquid_host.py: bce1fdb72fb598b9834498fb6e683be0baed9fad
- qa/p4_research/liquid_driver.py: 4cc72f160866a36f015d54cffbb4d06282bd42ee
- qa/p4_research/liquid_stage.py: ac78e75a50b265726f30f8a3d56f5b3c9cca5c70
- qa/p4_research/dla_stage1_contract.py: 3ddd48e82355975c7344119c4cd3e0692e1b2805
- qa/p4_research/dev_ai_01_diagnostics.py: 9d664f29f3e9fb0158c63db42e41cf43a0a64ba0
- desktop/verify_live_bundled_inference.py: 3fbad000075d338a91a41829642a658a385b2979
- desktop/offline_analytics_cases.py: 4b2e3e7a2733b60506df5f2d252506e9eafd400f
- qa/p4_research/dla_v2_contract.py: 696dc59e4a03b300edbbfbd9814dec4e12223409
- desktop/verify_inference_assets.py: ca74928616b07bd3e603713983b8f6a666536333
- tools/c5_archive_preflight.py: 0f5b2d16b2b406f30dc87100594e1b400714e974
- tools/build_input_preflight.py: 7d210fdbafe8a5ccbd5c5c643e3d74489b87e88b

## Held corrected one-use proposal

Detached workflow df1e33cc5e8b3cd77579912e90c50dbf8477be35, tree 24cf7e0e85a62dbfaf49e0f7215029fd5179a468, parent ec7a4bde74062fff23f24143cabceb4d33cd43ff; .github/workflows/p4-liquid-1-2b-parity-one-use.yml blob 42df1784baa2fec37859d0330cbb90d2679a5cfa. Exact local workflow Git blob matched; YAML parsed, single disabled job, read-only contents, push-only marker qa/p4_research/LIQUID_1_2B_PARITY_ONE_USE_20261130.txt, embedded Python compiled. New marker not created, old marker untouched. Exact corrected source checkout and 14 source pins updated; exact bound driver 570de2f229415aaaaefec3bae9178bd72a8a2bd4 unchanged (driver source unchanged). Independent readback confirms false guard, zero workflow runs on both detached commits. Future one-use activation must bind fresh write-ahead parent, exact push/branch/message/attempt-1 guard, new marker and separate authority; verify matching triggers, no replay of old run. Existing model revision 012803cf70d6cdcf698f0c65fa8f9b7175128770 and owner-supplied licence SHA-256 5188f2b355da20647257a3156db5834c794e5fb5e6d8dc4d4cdbb3180e75b85b previously matched live, must still verify on next run before artifact bodies. Same prior scope: one standard hosted Windows job 30 min, 24 min internal with cleanup reserve, 756316438 artifact bytes max, metadata 1 MiB, 20 HTTPS hops, 128 loopback requests, 22 generation max, 2 CPU threads, 2048 context/1920 prompt cap/128 output, 2 GiB admission, no retries, R0 target. No actual execution, paid resources, approval reuse, integration or acceptance credit. P4 official 14/20, source 15/17. Source defect correction verified locally; actual native parity, 22-case results and sustained memory still unverified.
