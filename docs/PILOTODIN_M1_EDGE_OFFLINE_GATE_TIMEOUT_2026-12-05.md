# M1 | Offline gate timeout before supervisor

5 December 2026. Owner-returned receipt:

```text
STATUS=STOP_NO_RETRY
FAILED_STAGE=AUTOMATIC_OFFLINE_DETECTION
REASON=OFFLINE_OR_BROWSER_CLOSURE_TIMEOUT
```

Operation PILOTODIN-M1-EDGE-CONSOLE-LOCAL-20261205, run 0d7a57b509aa0e827cd841258dfff476, issued HEAD af866e8a6285de3e94fd0aab9940c20d1388335a. The supplied wrapper reaches this stage after source sync and supervisor/Python identity checks; those earlier passes are inferred from the reported stage. The wrapper required all three counts to be zero (physical adapters Up, default IPv4/IPv6 routes, and chrome/msedge processes) simultaneously for admission. The combined timeout does not identify which condition remained nonzero, whether the owner had disconnected, or the actual final counts. No Python supervisor invocation, product or browser launch on this receipt. The corrected direct-console prompts were not reached. Verified live branch and 0 observed push runs. The wrapper's insufficient failure attribution is a defect; do not diagnose a specific cause from this receipt alone.

Close and disarm this attempt without replay; restore prior exact disarmed supervisor 630a20406085381f9600d45e491f94b74d6516cd. Retain corrected console source in issued Git history af866e8a6285de3e94fd0aab9940c20d1388335a, blob 28b33cea14a994e5ff83f2372fe22b552809b5cc; all other assets and product unchanged. No further full execution wrapper until feasibility is resolved; no speculative diagnostics, forced process termination, network/policy changes or acquisition. Ask whether the owner actually disconnected and closed browser windows; if needed, one targeted read-only snapshot of the three gate conditions may distinguish a persistent blocker but cannot reconstruct the prior state. Consider proportionate alternative demonstration method only within applicable explicit authority; do not silently substitute an API-only witness for the visible contract or relax offline criteria. Preserve normal memory 1–1.5 GB, E2, 15/17 source, 14/20 official, all 90 detached refs, other holds and R0. No actual runtime or acceptance credit.
