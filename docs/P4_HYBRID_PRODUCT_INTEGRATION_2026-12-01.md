# P4 | Hybrid analytical intelligence: product registry integration

1 December 2026. Operation P4-HYBRID-PRODUCT-INTEGRATION-20261201. [Owner authority](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#1-december-2026--owner-authorises-consolidated-hybrid-product-integration): "i authorize" in direct response to the consolidated product integration request. R0 source and synthetic-test scope. No new native/model/installer work, paid CI, acceptance or phase change.

## Implemented source

Exact source commit [4a6ba50a5a39200fabfdfb06669ca8142cce807d](https://github.com/Sonkhe-Shongwe/PilotODIN/commit/4a6ba50a5a39200fabfdfb06669ca8142cce807d), tree a9782a0aad33054d9e1bf5e7628b6d6b8d694a7d; parent 767e14f09a32c478765bd0f6c647c417032394d3. Two files changed: backend/verified_answers.py (33 additions, 1 deletion), tests/test_p4_hybrid_integration.py (167 additions). Existing main.py and analytical registry execution functions remain unchanged.

The earlier QA controller's deterministic-first intent-routing principle is integrated into the actual shared registry by extending its existing _clean normalization seam. Four full-match bounded grammar families cover reversed filtered numeric summaries (median/mean/average/sum/total/min/minimum/max/maximum), grouped missingness, all-row percentages and explicitly labelled-row percentages. Exact quoted identifiers and labels are preserved. Unmatched text follows the previous resolver unchanged; no invented operation, denominator, column or label. Existing summary follow-up semantics use canonical wording and retain project/version binding. The existing verified_answers.answer call sites serve both ordinary and owned local paths and existing provider fallbacks. Explicit model selection, consent, security and resource fences remain unchanged. No separate arithmetic implementation, model API, free-text generation, data mutation, training or new endpoint introduced. Scope is single-question registry integration, not migration of the earlier QA multi-step controller or presentation interface into production.

## Exact verification

- `backend/verified_answers.py`: `273bc8fbe6971c9fbb51389dfdc62c6543b2fa79`
- `tests/test_p4_hybrid_integration.py`: `e2019105532314c70bd198433db0349f23b5881b`
- `backend/main.py`: `910a00f927c24d8a75c8d57100997c9beb1fd2f9`
- `backend/analytics.py`: `5f06cfff46dc03b8fded76c883ca776e91c550bb`
- `backend/explore_filters.py`: `0310b2bae256d6717691324ca800c52fb52b62c4`

Local disposable Linux source reconstruction: original verified_answers.py exactly matched Git blob 50b5862cb708d272abc11b89d16c81f0ae02fcec before the patch; final product and test blobs matched actual compiled/tested files. Existing helper extracts finite_numeric, category_labels, label_matches retained from the earlier exact pinned source reconstruction (FNV-1a 41aa0e74, fb31012c, c7b42288); storage dependency sentinel. No full backend import. Existing installed pandas 2.2.3, FastAPI 0.128.2, HTTPX 0.28.1, Pydantic 2.13.5; no dependency install or model calls.

- **7/7** selected HybridRegistryTests passed (final run 0.038s), including nine aggregation spellings, null median, labelled versus all-row percentages, grouped and blank missingness, cross-project/version follow-up refusal, nine unsupported/ambiguous/adversarial cases, quoted labels treated as data, legacy operation checks. Generated frames unchanged. Python compilation passed for both changed files.
- **5/5** isolated in-process HTTP handler methods passed (0.126s). Actual main.py request schema, version-fence functions and direct insight handler reconstructed from exact connector text; source extracts matched FNV-1a 02de528b (906 characters), fa2a41be (1957), 33485701 (5703). FastAPI TestClient with dependency doubles for storage, authentication, quality, provider, owned session and unrelated analytics. Verified direct Local Analytics numerical result, provider bypass, denominator/missingness, project separation, version conflict, follow-up refusal, explicit model selection using a mock, cloud consent refusal and deterministic fallback. Generated frame unchanged. No actual sockets, native/model execution or CI. Not the full application or authentication/security acceptance; owned-session dispatch and full production dependencies not exercised.
- Two additional full-application HybridHTTPTests are added and compiled, using the existing disposable HTTP fixture. **Not executed** here: exact complete backend checkout and its dependencies are not available to the isolated local environment. No credit for those two tests. Existing full backend/browser regression not run.
- Prior CSI-4 native quality 2/8, CPU stop, physical 8 GB, N12/R02, R06, Gate C and all original E/W obligations remain. No native acceptance, latency or model quality claims from this work.

## Publication and next action

Scoped source promotion to the active development branch, not a release or full product acceptance. Original product baseline ccf1cb777d990fc11af763a0e7732531852ed757 retained in state and immutable history. Matching broad P4 target-ranking push filter contains backend/verified_answers.py; all its job guards remain false under temporary C5 hold; one-use CSI-4 marker unchanged and consumed workflow disabled. Source/checkpoint commits use [skip ci]; no dispatch, installer or workflow edits. Verify live branch and observed new runs after publication.

Next action: run the two actual full-app tests plus the existing verified-answer regression in the established disposable test profile, with a complete pinned checkout and approved dependencies. No new native/model/CPU work; any hosted activation requires applicable exact scope and trigger review. Broader grammar and multi-step/durable orchestration are not silently assumed. Official P4 14/20 (70%); source 15/17 (88.2%); A/B/C 5/5, D 0/2 and C5 8/8 scoped unchanged. No acceptance credit awarded.
