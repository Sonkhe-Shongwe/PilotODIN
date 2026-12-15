# P4-01 | First attempt settlement and official publisher transport correction

8 December 2026. Parent 439cad3be3fb6834079ccee113e7be9118c784c9, state 5222d9409b6db368e4bcf83dce363df31a610a5f. [Owner-authorised package binding](./PILOTODIN_P4_01_EQUIVALENCE_EXECUTION_BINDING_2026-12-08.md) c484825ed3c91dc403ee1abcf2718569494529e0. Owner explicitly authorised scoped corrections without intermediate approvals. No new scope or formal credit.

## Attempt 1 terminal result

[Run 48033525979](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/48033525979), job 147364338508, attempt 1, activation 2de7d2aa0799677e23ca74909d82070b82c15450, provider terminal failure. Exact actual emitted markers:

```text
2026-12-08T09:50:38.4534905Z P401_EQ_HOST {"file_cap":134217728,"image":"20261129.29.1","python":"3.11.18","ram_cap":4294967296,"uid":1001}
2026-12-08T09:50:38.9738097Z P401_EQ_STOP {"reason":"UNAPPROVED_URL","stage":"ASSETS"}
2026-12-08T09:50:38.9744899Z P401_EQ_SETTLEMENT {"exit":2,"inference":false,"integration":false,"model_weights":false,"scratch_removed":true,"stage":"ASSETS"}
```

First stop ASSETS, custom transport URL validation refused redirect; specific redirect host not recorded, no claim of its identity. No completed asset set, dependency install, fingerprint comparison or reference. Scratch removal observed and provider job terminal; no weights, inference or integration. Host preflight alone does not qualify full environment. Consume/disarm attempt 1, no replay. Old operation exact record at 439cad3be3fb6834079ccee113e7be9118c784c9 state 5222d9409b6db368e4bcf83dce363df31a610a5f /operation. Package remains 4/8, 0/12 packages, 70% official, 15/17 source.

## Distinct causal correction (R2)

Use the standard publisher HF Hub client for pinned asset transport, instead of maintaining custom redirect handling. Exact [Hub source v2.6.0 file download](https://github.com/huggingface/huggingface_hub/blob/v2.6.0/src/huggingface_hub/file_download.py) blob ddf4ee69b5a9275525fb4b2ec57edbaa5b0156fd, [constants](https://github.com/huggingface/huggingface_hub/blob/v2.6.0/src/huggingface_hub/constants.py) blob 291f5898bbdeaa4db586e18fe5df21c929236761: supported revision/filename/repo/local_dir/token/endpoint and disable Xet/implicit token controls. Reorder already authorised wheel setup before eight pinned file retrieval, use only official public Hub endpoint, token=False, Xet and telemetry disabled, normal TLS, local scratch and exact byte/hash checks before tokenizer load. Separate bounded acquisition subprocess and offline compute subprocess. No arbitrary download, no bypass of trust, no production/model/owner access. Exact historical metadata comparison and risk mitigation code unchanged. Same public runner, time/resource bounds, pinned root packages and wheel digest checks. Normal publisher client transport is proportionate; no independent egress audit or exact wire cap asserted. First failure/no replay; only material correction under owner grant.

New exact activation 911e0b0cd83c8c48bbf7a74f87730a26327430f0, control parent 2de7d2aa0799677e23ca74909d82070b82c15450, tree af033f8f2910aafd709e109f282110729d7c0ca0, workflow fc17742225d61f272b7fa2d1ac8abf4d0112d2d7, request ccbd97460852bc8f22077f1171b2627b6ebb1139, attempt 1. Only two control paths changed; readback exact. No current run for new candidate at binding. Expected actual dependency inventory/check, verified 8/8 assets, structure validation, fingerprint and reference receipts, terminal status and positive scratch settlement. Award only independently evidenced checkpoints, no advance credit. Retain original activation and failure, 136 detached refs, all governing acceptance and R0. Write-ahead precedes activation. 
