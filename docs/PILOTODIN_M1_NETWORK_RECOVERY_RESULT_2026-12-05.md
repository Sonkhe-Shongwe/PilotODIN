# M1 | Automatic network recovery trial result

5 December 2026. Owner-returned Windows terminal receipt for issued commit 08aefc90f23f0d42a882923b234b130df02097b6, state 4c89ccb987707d43efadcb73849a903e985bcd1f, script f3a45120b127f2912254e7a9860f7e7a9e80e9f5:

```text
OPERATION=3184f778cab24e3034fca52b5b664710
STATUS=RECOVERY_TRIAL_PASS
STAGE=RESTORE_VERIFICATION
REASON=NONE
TARGET_ADAPTER_COUNT=1
RECOVERY_REGISTERED=True
RECOVERY_ARMED=True
NETWORK_MUTATION_STARTED=True
OFFLINE_PHYSICAL_UP=0
OFFLINE_DEFAULT_ROUTES=0
RESTORED_DEFAULT_ROUTES=1
OFFLINE_SNAPSHOT=True
SCHEDULED_RESTORE=True
ADAPTERS_RESTORED=True
RECOVERY_TASK_REMOVED=True
TASK_LAST_RESULT=0
APP_LAUNCHED=NO
ACCEPTANCE_CREDIT=0
```

Matches the expected scope of [issued trial](./PILOTODIN_M1_NETWORK_RECOVERY_TRIAL_2026-12-05.md), exact operation token and success flags. Owner communication resumed with the receipt. This is owner-reported actual Windows evidence, not independently measured by the agent: one active physical adapter was disabled, zero physical Up/default routes observed, independently scheduled recovery succeeded with task result 0, original adapter and default route restored, task removed. No extra device inspection, no repeated recovery trial. This qualifies the short recovery mechanism under the tested conditions only. Terminal-close/power-loss failure modes, longer deadlines, full M1 integration and full E2/offline compliance are not proven. The previous browser closure requirement and actual application/runtime gates remain separate. No PilotODIN application or browser launched by this trial. No product acceptance credit.

Live branch verified; 0 push runs observed. Close issued trial and disarm live script by an unconditional early throw, exact new blob ae06d563270bce114626246324782519af9c29c5; retain exact executed source in immutable issued commit. All 90 detached refs, prior receipts, integrated product, source 15/17 and official 14/20, other holds and normal 1–1.5 GB available RAM baseline preserved. R0 requested.

Next: integrate the proven recovery pattern with the retained M1 supervisor in a single terminal-first, disk-backed handoff, with offline admission, bounded test deadline, restoration on normal completion and failure, independent recovery at the deadline, no forced termination of unrelated browsers, and distinct specific failure attribution. Ensure all product execution settles before reconnecting on normal path; deadline restoration is fail-safe not acceptance. Do not claim full integrated readiness or issue an unreviewed activation merely from this short successful trial. Separate exact one-use binding for the full demonstration remains required under existing owner authority; no repeat of this trial, new acquisitions, security weakening, phase advancement or scope substitution.
