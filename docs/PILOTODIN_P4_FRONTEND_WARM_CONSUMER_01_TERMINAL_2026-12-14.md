# Frontend WARM consumer01 | terminal pre-restore settlement refusal

Run [49379182459](https://github.com/Sonkhe-Shongwe/PilotODIN/actions/runs/49379182459), exact activation d3e257eb69ff2785990e03cfa860a1b9efbd2497, attempt1, provider failure; live record and trusted producer admitted, all 26 control pins, 54 product pins, current compatibility key and staging recipe exact. First failure at pre-restore sampled settlement after input admission: 60 samples, 5 new identities, 0 consecutive clean samples. Identity categories were not recorded; ownership/cause unknown. Restore and handoff steps skipped. No cache write, frontend rebuild or native QA; producer02 scoped evidence remains valid. Preserve UNKNOWN, do not resume failed runner or bypass guard. Distinct fresh route may capture original stage baseline before input admission and use existing redacted diagnostic on refusal (not a claim of cause); retain same positive settlement policy and all admission guards. No new requirements or milestone credit. Engineering6/10, actual0/5, official14/20, source15/17.

```json
{
  "status": "EXACT_COMPATIBILITY_PASS_PRE_RESTORE_SETTLEMENT_REFUSED",
  "run_id": 49379182459,
  "job_id": 151972849573,
  "activation": "d3e257eb69ff2785990e03cfa860a1b9efbd2497",
  "attempt": 1,
  "record": "id=12123506840 archive_bytes=687220 producer=49377726149",
  "admission": "owner_observed_eviction_limit_gb=10 internal_gib=8 observed_bytes=32678093 inventory_count=4 reserved_bytes=33554432",
  "warm": {
    "key": "rapid-frontend-native-v1-23ed7daa95b08050a1eeae0c739e61981301ae8b9ebf0ab9f6b9b203ccebae15",
    "recipeCount": 19,
    "stagingRecipeSha256": "8d0c57172f021eb8953e9402826694fd0d531919d6f6d6b2fb52729919dfed2e"
  },
  "failure": {
    "cleanSamples": 0,
    "observedNewIdentities": 5,
    "samples": 60
  },
  "settlement": "UNKNOWN",
  "error": "SETTLEMENT_STAGE_NATURAL_DRAIN_TIMEOUT",
  "cache_restore": false,
  "frontend_build": false,
  "cache_save": false,
  "formal_credit": 0
}
```
