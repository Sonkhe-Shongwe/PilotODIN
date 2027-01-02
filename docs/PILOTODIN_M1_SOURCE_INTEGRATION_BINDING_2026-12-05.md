# M1 | Six-path source integration authority and write-ahead

5 December 2026. Operation `PILOTODIN-M1-SIX-PATH-INTEGRATION-20261205`. Owner states:

> I explicitly authorise the exact six-path M1 source integration from verified candidate 60595a6deb83e996e71c661febff526ab6c0be36 into the live development branch, preserving all unrelated paths, R0 expenditure, existing safeguards and acceptance holds. Verify exact post-integration equivalence, reconcile and publish the checkpoint, and prepare the connected manual demonstration without launching it.

Expected base HEAD `8cf341f3ab0ac246792dd1b0cb70e463d00dc6ad`, tree `5cb2164573bfb097285301a04184d91e376c3df2`. Exact candidate `60595a6deb83e996e71c661febff526ab6c0be36`, tree `4db2a1448031b7f4a1c496e461cb4c46153b23b2`, [E terminal 76/76 owner-reported evidence](./PILOTODIN_M1_REGRESSION_ATTEMPT_E_RESULT_2026-12-05.md). Reconciliation at this base; E consumed, no replay. Live/candidate backend and tests each have 288 regular blobs; 282 identical, exact six mismatches as below. No dependency lock or launcher change.

- `backend/autonomy.py`: `05ab7f05525dc4a35ceb67c9a70ba0f489874b1a`
- `backend/main.py`: `4b649a8a42a76485034aaf5f252f3c0dc839e9e7`
- `backend/resource_session.py`: `5951b08cba9fe5bd21e02f966f49410c533d3376`
- `backend/server_entry.py`: `b8d29fdb642ea19b43b91d25daf71318390bfc05`
- `tests/test_p4_persistent_owned_http.py`: `6f7df8d3e9722c184be1a36c0fb26fe8bac4c1d5`
- `tests/test_owned_server.py`: `ec2de4c51a10956d1b8dd03d0e72b3bab3f27935`

One scoped overlay, not a merge of the detached history. Verify all remaining tree leaves unchanged; compare all backend/tests paths and identities to the tested tree; verify exact detached source commit before moving branch with expected HEAD. Keep former product baseline, all historical approvals, detached custody and formal score. Separate reconciliation commit records source commit SHA and prepares connected manual witness only. No owner-local checkout mutation, launch, acquisition, model, CI dispatch, release, offline or physical witness. Use [skip ci] commits, no workflow changes; preceding live HEAD zero push runs, billing/spend stop not independently verified and no hosted activation allowed. If publication unsettled, check live branch and exact commit/diff/runs before any action; no force or replay. R0 target. Formal P4 14/20, source 15/17, installer frozen. All unrelated holds retained.
