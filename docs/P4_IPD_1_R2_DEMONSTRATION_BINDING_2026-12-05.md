# P4 | One approved IPD-1 R2 witness correction and demonstration

5 December 2026. Operation P4-IPD-1-DEMONSTRATION-R2-20261205; starting HEAD 236c38760f39aa05188ed49c98c2765625d4a5be, product 2ffb55d74973ba49357744a3fab4c84053622deb, tree f1c55d2b0213e0cf3811d3ff6a2f247748c112b1. [Authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#5-december-2026--owner-approves-ipd-1-witness-correction-and-one-r2-execution) blob 8f28956f176b8e89ce061ade21aadf0f3b4ecae0. [First-failure cause](./P4_IPD_1_FAILURE_CAUSE_2026-12-05.md) blob 3a611001753368a1f13c61e485c60be038c9be5d; [original terminal failure](./P4_IPD_1_DEMONSTRATION_RESULT_2026-12-05.md) blob 44677c752112540fc44180316bbb27717cf91538. Original armed assets unchanged, first operation consumed.

Exact R2 assets:

- `tools/ipd1_r2_demonstration.cjs` 13ae9ffb9510d32a15f8c0fda962886410130744
- `tools/ipd1_r2_worker.py` 1b56d8a557d6c480ef8ead230a9337c38dca0fb6
- `tools/ipd1_r2_retail_journey.py` 459c23e465bff6369f36bd8cb63bc4c4811a4cfa

## Exact witness-only change

```diff
-    assert issues[("outliers","Sales")]==1
+    # Quality requires at least 20 finite and 6 distinct values; five Sales values are insufficient.
+    assert ("outliers","Sales") not in issues
```

Reversing this single assertion/comment replacement recovers the original witness byte-for-byte. All other witness bytes, dataset, independent expected values, five investigations/14 steps, six selected exhibits, two saved revisions and six deliverable file requirements unchanged. Product source unchanged. Correct negative check retains the original Quality rule; the numeric distribution and report still require one descriptive IQR outlier. No new test results inferred.

R2 coordinator and worker derived from exact issued original, distinct R2 repo assets and scratch paths (Windows TEMP `PilotODIN-IPD-1-R2-20261205`, WSL `ipd-1-demonstration-r2-20261205`). Pin corrected witness and worker, guard original Windows terminal receipt plus prior DAI receipt snapshots, original WSL failed JUnit identity/name/message, witness blob and prior marker/JUnit snapshots. Compare preservation before/after; original failed attempt remains untouched. Windows reservation assigned only after successful exclusive directory creation, no receipt write to an already-existing reserved attempt. Same product 2119 blobs, 30,264,190 bytes, same exact Node and 50-package metadata admission, same worker 120s and WSL 240s caps. No detached fetch. Coordinator V8 syntax parsed; Python sources not compiled or executed here. Prior Windows final settlement and actual local custody still require fresh admission and final checks. Existing first failure extraction did not execute any product.

One owner invocation via bound PowerShell command at issued HEAD, no replay. On success transfer only six generated files to the new TEMP deliverables directory. Verify terminal test, steps/revisions and hash receipts; do not claim GUI, actual process restart, network containment, native, physical, production or release qualification. No new paid resource requested, billing not audited. IPD 1/3; P4 14/20; source 15/17; DAI 3/3; all six official gates open, installer frozen, P5 held, 87 detached refs preserved.
