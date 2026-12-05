# M1 | Edge and retained-input observation reconciled

5 December 2026. Reviewed live HEAD 962d4c2f80e3e037f9d21f2fe204ab9beadcc1c6; state 9aaeca4e593a244fa4060a0c6dfd3e3011ea5c27. [Bounded authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#5-december-2026--owner-authorises-bounded-isolated-m1-live-dev-mode); [Edge candidate](./PILOTODIN_M1_EDGE_SOURCE_RESULT_2026-12-05.md). Prior interrupted reconciliation did not advance live branch; no pending runs or operations. Owner-returned receipt, not independently measured in agent environment:

```text
OPERATION=M1-EDGE-INPUT-OBSERVATION
EDGE_ROOT=ProgramFiles(x86)
EDGE_VERSION=158.0.4370.45
EDGE_EXE_SHA256=7b8f341751a1b3ccf73858cf5a5813616976b849748ea3ac6fc796cd93516c0f
EDGE_CORE_SHA256=3044a78c1082a84842adc9ce5e6976653b78de79feae08293cf9a2b800b36934
EDGE_LOCAL_POLICY_SNAPSHOT=PASS
RETAINED_PYTHON=PASS
RETAINED_NODE=PASS
RETAINED_CACHE_MANIFEST=PASS
TOTAL_RAM_MIB=7991
AVAILABLE_RAM_MIB=1238
STATUS=OBSERVATION_COMPLETE
APP_LAUNCHED=NO
BROWSER_LAUNCHED=NO
SETTINGS_CHANGED=NO
ACCEPTANCE_CREDIT=0
```

Separate owner screenshot after memory-only observation shows AVAILABLE_RAM_MIB=2112, increase 874 MiB / 70.6%. Preserve both observations; no raw screenshot or personal paths stored. This is not a rerun of the completed input observation. No further memory-only check requested. Existing deterministic resource admission code at blob 8b8ebf06e4e530bad18799124e1020281c37d3d1 screens non-local-inference operations at 0.75 GiB free, not a predicted peak or E2 qualification; 2112 MiB is above that floor at observation time only, prior to services/browser and actual operation. No inference permitted in M1. Current available RAM may change; retain existing live resource floor and refusal, no threshold changes.

Exact browser pins recorded for potential later binding, not activated. Fingerprints and conservative registry snapshot do not establish executable publisher trust, PE architecture, full retained dependency graph, actual offline state, profile isolation, live process/job compatibility or settlement. Prior Chrome managed refusal preserved. Reviewed held supervisor 630a20406085381f9600d45e491f94b74d6516cd and existing environment helper 0936922325b1f9454474e558ac44cbc41b9510d4: clean child environment redirects user-directory variables, fresh profile specified, but same Windows identity remains. Microsoft documents first-run import (https://learn.microsoft.com/en-us/deployedge/microsoft-edge-browser-policies/autoimportatfirstrun and https://learn.microsoft.com/en-us/microsoft-edge/privacy-whitepaper/) and token-based known-folder resolution (https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/nf-shlobj_core-shgetknownfolderpath). A new user-data-dir, environment variables and offline operation are not evidence that initial browser startup cannot access existing user profiles or other private data. Do not change policies, inspect private profile data, add an account, change ACLs, weaken security, acquire tools, or launch to discover whether protection works. Current candidate remains disarmed. Establish a credible supported isolated identity/environment or equivalent positive protection before execution binding; no automatic workaround or repeated input checks. If no admitted existing route under authority, park. No new source candidate, local command, app/browser launch, CI, acquisition or acceptance credit. All 90 detached refs and unknown local work preserved. P4 source 15/17, official 14/20; E2/M0 and all six checks open, P5 held, installer frozen, release uncertified. R0 additional paid resources requested, billing unaudited. Observed baseline push runs 0.
