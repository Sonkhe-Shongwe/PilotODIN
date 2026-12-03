# DAI split validation R2 | Windows dependency admission stop

3 December 2026. Owner-returned terminal receipt at exact published checkpoint b52ee9b642708704ac9addf33aabb994b7e1ca25:

```text
OPERATION=P4-DAI-SPLIT-VALIDATION-R2-20261203
WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c
CANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5
CANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435
WINDOWS_NODE=v24.22.0 x64
WINDOWS_ATTEMPT_RESERVED=YES
STOP_STAGE=windows_dependency_admission
STOP_REASON=NODE_PACKAGE_VERSION
STATUS=STOP_NO_REPLAY
```

Exact runner 1acd5f92ce7a77abfa18faaf645da39ce7ea5d87. Owner-reported receipt confirms progression past repository/candidate guard, Node profile, reservation and into dependency admission. Static inspection shows the guard compares installed package metadata name and version against candidate lock entries, both failures share the same label; exact package(s) unknown. Candidate and live frontend lock Git blob identical, 5ee5736f9672e117c981b97446376cfb907d27c6; 91 entries including root, no nested keys or declared name aliases. No independent owner-machine verification, no evidence of completed dependency admission or backend/frontend execution. R2 attempt is consumed; preserve its Windows scratch directory and all other markers. Do not replay, delete scratch, edit dependencies, install, change lock or promote. R2 source unchanged. No new tests or acceptance credit.

Next: single bounded read-only comparison of existing frontend/node_modules package.json name/version with exact candidate lock already staged in the R2 scratch, confirming its Git blob and local HEAD. Report only lock-known keys, expected/actual safe version strings and name match boolean, plus totals; missing/invalid metadata separately. No package execution, network, copying or repair; use the result to decide whether retained compatible inputs are available or fresh explicit authority is required. No assumption that dependency repair or replacement run is approved. R0 target unchanged.
