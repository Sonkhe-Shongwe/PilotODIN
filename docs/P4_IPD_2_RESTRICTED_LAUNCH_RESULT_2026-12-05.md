# IPD-2 | Restricted-token launch terminal refusal

5 December 2026. Owner-returned receipt for P4-IPD-2-LOCAL-GRAPHICAL-20261205, issued HEAD 5a57e5e8284f6ed186c09a4533d7bfb89316b872, state 31750372c41db038051539fa88124836420ed733. Exact [restricted launch binding](./P4_IPD_2_RESTRICTED_LAUNCH_BINDING_2026-12-05.md), original graphical binding, authority and five execution asset pins matched. Product 2ffb55d74973ba49357744a3fab4c84053622deb, tree f1c55d2b0213e0cf3811d3ff6a2f247748c112b1; unchanged official scorecard blob 713e705baf83ef0874dafcec698d2130b3c3e704. No observed hosted push runs.

```text
OPERATION=P4-IPD-2-LOCAL-GRAPHICAL-20261205
HEAD=5a57e5e8284f6ed186c09a4533d7bfb89316b872
LAUNCHER_SYNTAX=PASS
RESTRICTED_LAUNCH_STOP=TOKEN_ELEVATED_OR_UIACCESS
EXIT_CODE=1
```

## Interpretation and disposition

Owner-reported terminal refusal, exit 1. Repository/source and Python AST checks preceded the launcher. Exact launcher 3b94732fd8256d0f60dca00f436302dfa696bf49 line 100 checks TokenElevation==0 AND TokenUIAccess==0; combined error does not identify which failed. Line 149 reserves the launch directory, line 164 checks derived token before process creation, line 184 checks actual suspended child before resume; on failed suspended proof line 187 requests termination and waits without verifying return codes. No RESTRICTED_PROCESS_STARTED or RESTRICTED_TOKEN_ADMISSION marker. Cannot distinguish parent proof failure from suspended child proof failure; no evidence application supervisor or browser ran, and no independent proof of suspended process settlement or actual local filesystem state. Do not assert zero child creation or precise UAC configuration. Preserve original TEMP/PilotODIN-IPD-2-Restricted-Launch-20261205 and any graphical attempt, earlier payloads, private logs and cache; no deletion or replay. Earlier repository-origin refusal was separate, not product failure.

Consume/disarm operation authority after terminal refusal; no further speculative privilege handoffs or changes to elevation/UIAccess admission, UAC, browser sandbox or system settings. Original execution assets and staged 30-package graph unchanged; historical source recoverable. No product failure demonstrated, no runtime admission or IPD-2 credit. Prior design choice and incompatible handoff routes are engineering limitations, not user error. No additional paid resources requested; billing not audited.

Recommendation: park local GUI route; owner decision on demonstrably non-elevated existing execution environment (including a genuine standard user if available), or redirect to a materially actionable existing P4 prerequisite. Changed execution route or restricted work requires separate authority and evidence, no speculative acquisition or rerun. No further command required for reconciliation. P4 14/20, source 15/17, IPD-1 3/3, IPD-2 0/3, 87 detached references and unknown local work preserved; installer frozen and P5 held.