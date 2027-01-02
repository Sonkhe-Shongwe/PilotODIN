# Isolated Git cleanup verification result

Date: 2026-12-10. Operation: P4-D1-GIT-CLEANUP-ISOLATED-01. Terminal: PASS (isolated cleanup only).

## Authority and identity

Owner approved preparation and verification of an isolated Windows Git cleanup test only; no Pillow recompilation, dependency acquisition, owner-device access or reopening the custom build route. Write-ahead: docs/PILOTODIN_P4_ISOLATED_GIT_CLEANUP_WRITE_AHEAD_2026-12-10.md (a5993eea0cefa981a0dfb717d6122e508db1e1f3), development bdfbf794b31f2189690cb9634c635dc544cfca57. Exact one-use control candidate c07a375fccbd090332c81b5fc835927cede39e93, tree 6149a342b1511f6ca89d1e1e1816078cb767962a. Non-force expected-parent activation succeeded. Exactly one push run, [48496809672](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48496809672), attempt 1, job 148981007531; provider completed/success. Created 07:34:34 UTC, completed/updated 07:34:41 UTC. Setup, synthetic local Git cleanup only, and complete job steps all succeeded.

## Actual evidence

Exact script Git blob a7af2f339e53e18e2a46c546b3b1d75d29dededb, runner-reported SHA256 06f6b840d8577639940cfde7d49f8c9cc2e1d6219eb3fe409b486ded1384a277. Local Linux Python 3.13.5 test: 10/10; Windows runner Python 3.11.9 (win32): 15/15. Actual Windows log markers in execution order:
- CLEANUP_CHECK PASS real-loose-git-object
- CLEANUP_CHECK PASS old-pack-only-classifier-refuses-loose
- CLEANUP_CHECK PASS malformed-object-rejected
- CLEANUP_CHECK PASS unrelated-path-rejected
- CLEANUP_CHECK PASS extra-depth-rejected
- CLEANUP_CHECK PASS root-scope-refused
- CLEANUP_CHECK PASS windows-readonly-loose
- CLEANUP_CHECK PASS original-loose-cleanup-refusal
- CLEANUP_CHECK PASS corrected-loose-tree-removed
- CLEANUP_CHECK PASS real-git-pack-files
- CLEANUP_CHECK PASS windows-readonly-pack
- CLEANUP_CHECK PASS pack-tree-removed
- CLEANUP_CHECK PASS unrelated-readonly-refused
- CLEANUP_CHECK PASS negative-fixture-removed
- CLEANUP_CHECK PASS isolated-root-removed

Terminal log: CLEANUP_RESULT WINDOWS_PASS. All 15 exact expected unique runtime markers independently matched; source-echo lines excluded. Original classifier refusal was reproduced on a genuine synthetic read-only loose Git object, not on the unavailable historical object. Corrected bounded deletion removed genuine loose and packed Git fixtures, and refused unrelated read-only files and malformed/out-of-scope paths. The isolated root was removed. No checkout, downloads, Pillow compilation, dependency acquisition, owner-device access, native product execution, product change, or OS/security configuration change. No replay.

## Disposition

The isolated method is verified on Windows. Historical run 48492879148 remains failed at outer cleanup; its private build/inspection pass is preserved. This does not establish historical settlement, supply the missing wheel, admit a production kit, or authorize use of the new helper in the parked custom build route. The route remains parked under the owner's stop rule. Next: owner-level 07.1 dependency strategy decision using materially supported options without weakening requirements. No new execution authorization. Package 07 remains 0/5; official P4 14/20 (70%), source 15/17 (88.2%); no acceptance credit. Full repository validator and account billing not inspected. All prior detached and owner-local work preserved; 185 detached entries including the isolated candidate. P5, installer, release and existing holds unchanged.
