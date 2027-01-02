# PilotODIN | Liquid 1.2B integrated synthetic source verification

30 November 2026. Continuation of P4-DLA-V2-LIQUID-HARNESS-20261130, explicit source-only authority [policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#30-november-2026--owner-authorises-liquid-12b-harness-preparation). Starting live HEAD 389f8986ccdc4f4dc2574fe2121c3d0390d7db3d. [Preparation receipt](./P4_DLA_V2_LIQUID_HARNESS_2026-11-30.md). Detached candidate d7af59ef3fdae52c8dc366796092b2c42aff1976, tree 81e95b12c44c87d251d693511c9fe51539d7396f, unchanged. No production source, benchmark, candidate, workflow, policy or memory floor change. R0 additional expenditure. No model/runtime acquisition, native execution, licence acceptance, CI activation or phase advancement.

## Exact source and transfer

Direct GitHub clone still unavailable (DNS). Recovered source through the authenticated GitHub connector and mirrored selected text locally; public raw transfer did not work. Prior local five files rehashed; recovered five further exact files. All ten compiled locally and matched candidate Git blobs:

| File | Git blob |
| --- | --- |
| `qa/p4_research/liquid_harness.py` | `16fa42ff76e34df3c7533d65f31bb26616d74e0f` |
| `qa/p4_research/liquid_cleanup.py` | `348ab73b54901ac05d4569ce84779050765c8e4a` |
| `tests/test_liquid_harness.py` | `35c69a02cf7e6c21b81896f38e536f6c147a3117` |
| `qa/p4_research/liquid_host.py` | `adeb6c475bfcda6c92fd55522de4f5b5e8e01987` |
| `qa/p4_research/liquid_driver.py` | `4cc72f160866a36f015d54cffbb4d06282bd42ee` |
| `qa/p4_research/liquid_stage.py` | `8e35e9fdbb514d311e963160f18e9121ce720756` |
| `qa/p4_research/dla_stage1_contract.py` | `3ddd48e82355975c7344119c4cd3e0692e1b2805` |
| `qa/p4_research/dev_ai_01_diagnostics.py` | `9d664f29f3e9fb0158c63db42e41cf43a0a64ba0` |
| `desktop/offline_analytics_cases.py` | `4b2e3e7a2733b60506df5f2d252506e9eafd400f` |
| `qa/p4_research/dla_v2_contract.py` | `696dc59e4a03b300edbbfbd9814dec4e12223409` |

Original evaluator blob 3fbad000075d338a91a41829642a658a385b2979 independently fetched. Exact extracted evaluate_analytics and evaluate_candidate_quality functions (offsets 9131:13479, 4348 ASCII bytes, FNV-1a64 6153d76d655bd790 matched locally) executed with actual original CASES/SYSTEM/score_answer, original constants, fake transport and memory observer. No claim entire evaluator module or transitive native imports were mirrored. Unused archive and asset dependencies replaced with fail-closed test doubles; actual fields/require/Blocked definitions extracted from build_input_preflight.py blob 7d210fdbafe8a5ccbd5c5c643e3d74489b87e88b. No production dependency or native module execution. The actual scoring and contract modules were not mocked in the integrated tests.

## Executed results

| Suite | Passed | Elapsed | Scope |
| --- | --- | --- | --- |
| Existing harness unittest | 8/8 | 0.003 s | Re-run original mock controls; actual disposable scratch |
| Integrated real scorer/V2 contract | 11/11 | 0.009 s | Actual pinned scorer, Stage 1, V2 contract and harness, generated responses |
| Staging helper controls | 4/4 | 0.002 s | Actual exact helper with unused import doubles; disarm, identity, malformed PE, regular-file guard |
| Original evaluator equivalence | 3/3 | 0.007 s | Extracted original evaluator functions; matching request bytes/objects, quality and long-context gate |
| Complete driver orchestration simulation | 5/5 | 0.028 s | Actual exact driver code in isolated mock namespace, actual scoring, actual cleanup predicate/disposable scratch, synthetic artifact/notice fixtures |
| Total | 31/31 | | Scoped final reruns, not model intelligence |

Commands: local `python -B -m unittest discover -s tests -v`; `python -B integrated_local.py` (local test script Git-style hash 8eb91cc9281905e5939a73a9486194b9e83d84b7); inline unittest for staging and evaluator excerpts; `python -B driver_mock_integration.py` (local test script Git-style hash b801a574dc0a3f669fb3de5b4792d00dd1602cf7). These last two scripts are local generated test scaffolds, not published candidate files. No claimed full repository regression.

### Integrated comparison evidence

Correct generated responses produced 9/9 strict, 9/9 improved and 4/4 held-out fixture scores; strict gate true with simulated 600 prompt tokens and no acceptance credit. These are known-answer synthetic inputs, not Liquid outputs. Wrong fabricated cause and wrong labelled denominator (valid structured shape) reduced improved score to 7/9, leaving strict result independent. Strict HTTP rejection yielded strict 8/9 incompatible and improved 9/9; strict gate false. Duplicate keys, boolean/numeric confusion, foreign column, held-out write/premature-finish mismatch and stale binding refused or scored false as intended. Preflight 1921 and token mismatch stopped; no answer constants/defaults in tested improved schemas. Original strict analytics requests exactly matched the extracted original evaluator's actual five outgoing request objects (alias only changed from historical model), and true/false scoring and long-context floor (512 rejected) agreed.

### Staging and driver evidence

Actual staging helper imported with unused dependency doubles and compiled. Its hard disarm refused fetch and extraction before any file creation, network request or parsing. Identity constants matched pinned manifest (756316438 total proposed artifact bytes), malformed PE and symbolic-link inputs refused. Full real archive parser/transitive import chain not exercised.

Driver simulation used actual exact driver source in an isolated test namespace only, with generated non-executable byte fixtures, fake metadata, fake owned process and fake local transport; HTTP(S) connections and subprocess creation/run explicitly blocked by assertions. Published/actual driver module remained EXECUTION_BOUND=False and APPROVED_NOTICES empty. Successful simulated path produced 22 generation calls and positive disposable scratch absence. Strict rejection returned nonzero despite successful simulated cleanup. Incorrect notice digest prevented simulated acquisition/launch. Failed simulated launch preserved scratch; unsettled listener refused disposal and returned nonzero. No real Windows job, socket, model, publisher licence or runtime was accessed. Initial driver simulation run 3/5 passed, two test-fixture failures were traced to mock Transport reading its replaced class's LIMITS attribute (AttributeError before generation); fixed only local test double by capturing limits before replacement; final 5/5 passed. No candidate source modification or concealed failure.

## Disposition and next gate

Scoped integrated comparison and driver control-flow verification complete. Original acceptance not replaced. Full unmocked evaluator/archive dependency imports and real native staging/runtime/API/template/token accounting, actual GGUF and licence association, rights eligibility, measured RAM, Windows cleanup and independent settlement remain unproven. Before any execution proposal, review exact revision-associated notice hashes and owner eligibility, final binding and native safety/budget scope, including full unmocked dependency import verification where source access permits. Do not repeat completed fixture screens simply because native evidence remains open. No acquisition, activation or native execution without distinct explicit approval. Product ccf1cb777d990fc11af763a0e7732531852ed757, P4 official 14/20, source 15/17 (A/B/C 5/5 each, D 0/2), C5 8/8 scoped, no new credit. Historic upstream overlay path validator limitation unchanged and no new missing local references. Installer frozen; P5 not authorised.
