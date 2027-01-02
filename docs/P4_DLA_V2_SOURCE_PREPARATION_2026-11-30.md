# PilotODIN | DLA V2 source preparation receipt

30 November 2026. Operation P4-DLA-V2-CONTRACT-PREPARATION-20261130. Explicit owner source-only authority: [policy](./PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md#30-november-2026--owner-authorises-universal-ai-v2-source-preparation), blob 056acd92bfe34f2377076cc52ac60b17a02be123. Prepared branch HEAD e309a253cf40cf15d2e42cac6e471ab450f601a7; original product baseline ccf1cb777d990fc11af763a0e7732531852ed757 unchanged. Scope: dormant request/response contract, model-profile preparation and generated synthetic verification only. No model or native runtime acquired, started, downloaded, installed, switched or integrated; no CI or owner data access. R0 additional expenditure. Not a new acceptance method.

## Historical recovery and exact limits

Recovered from owner-supplied `PilotODIN_Master_Reconstruction_DRAFT_v0.9.3.zip` (29 members) and original Master Reconstruction Blueprint section 8, paragraphs 169–206 of the local document extraction. Original `contracts/planner_proposal_v2.schema.json`, 2905 bytes, SHA256 5fbf5e44212bb3444b91dafe42c35d3f47661afa4bb585035a7ed1c956c39ffc; tentative unbenchmarked `contracts/planner_proposal_v2_1_TENTATIVE.schema.json`, 3043 bytes, SHA256 a9359114c3e9d39465e61d747b8d0812cd9be4f0601b9a06d6c6c010419ce102. Original archive kept intact, not republished. Historical Planner v1 1/13 strict; v2 12/13 structurally valid, 10/13 strict, 8/8 read-only tool/column accuracy, 6.641 s mean, no request failures; T08 approval intent misclassified, blocked by simulated gate. Not live autonomous loop evidence. Complete original 13 prompts/responses not recovered from the inspected archive; no reproduction or invented historical cases. Historical schema uses finish; existing deployed autonomy contract uses suggest_finish. V2.1 typed arguments remain tentative; no untested schema silently replaces original scoring. Preserve original exact five analytics and four planner screens.

## Existing source seams reviewed

- `backend/autonomy.py` 69575b203ce8ef2e2457b789ff161c949b9616c9
- `backend/investigations.py` 16f2b79d1540ccfda61563b5876e0480cf43657a
- `backend/verified_answers.py` 50b5862cb708d272abc11b89d16c81f0ae02fcec
- `backend/bundled_inference.py` 58c522cd6a529f060e4b39778174e4762b97f790
- `backend/resource_autonomy.py` 5309559eb7164bb34780858d1f64e847d2fadefc
- `backend/resource_admission.py` 8b8ebf06e4e530bad18799124e1020281c37d3d1
- `desktop/offline_analytics_cases.py` 4b2e3e7a2733b60506df5f2d252506e9eafd400f
- `desktop/verify_live_bundled_inference.py` 89ff96073a099cb01d961e8e074bf296685fe119

`autonomy.default_planner` uses structured Ollama format in development and bundled generate without that format in desktop path. `autonomy.validate` and existing bounded context, execution, evidence, resource and approval boundaries remain unmodified. New QA adapter is not imported by any production route; `investigations.ALLOWED` still has four read-only tools. The DLA filtered median/grouped missingness/rate contract is a separate QA proposal, not a registry extension. Actual existing validator must be supplied by trusted host later; its mocked callback invocation/refusal was tested, not the real coordinator or tool execution. Independent objective classification, actual request-time lease/owner/version and safe native shutdown remain host responsibilities; the contract does not implement or certify them.

## Implementation

- `qa/p4_research/dla_v2_contract.py` Git blob 696dc59e4a03b300edbbfbd9814dec4e12223409, 14401 bytes: immutable prepared context bytes; bounded request and response, explicit operation/column/denominator vocabulary, separate plain-language objective and bounded data, JSON schema without fixture answer constants, duplicate-key/nonfinite rejection, exact model/finish/shape and independent scope binding, no tool-call payload, foreign-column/aggregation/non-read-only/repeated-step rejection, finish suggestion only. Four fixed candidate profiles; Qwen-specific thinking option not blindly passed to Granite/Liquid. Liquid aliases are proposed identifiers, not pinned artifacts. Request creation only, no network or executor. The host must supply an independently classified objective and trusted bounded verified context.
- `tests/test_dla_v2_contract.py` Git blob fcf77ba29a68a1fe21d9158ab991f7c8165b0086, 9431 bytes: 21 generated synthetic unit tests with mock responses/validator. No live inference, production route or historical benchmark execution. The schema-constrained test is separate from the original strict scorer: structurally valid fabrication can still be semantically false and must fail original scoring. Explicitly tested that the fabricated cause is not the expected answer; original scorer not executed in this unit suite. No scoring or original fixture changes.

## Verification

Local isolated Python standard library run: `python -B -m unittest discover -s tests -p test_dla_v2_contract.py -v` from temporary source mirror; 21 tests ran in 0.004 s, OK. Both local `git hash-object` values match exact published Git blobs above. No dependencies installed. Actual branch clone/remote source transfer into the sandbox was unavailable due to DNS resolution, so existing source was reviewed through the GitHub connector and the new files verified byte-identically via Git blob identity. No actual production integration regression or full state validator run. Template rendering, schema support (including anyOf), true token budget, candidate intelligence, exact Liquid identity/licence, measured RAM, cache isolation, Windows ggml-base.dll disposal and independent settlement remain unverified. No native approval under this grant.

## Next bounded decision

Prepared common contract is ready for review and exact candidate-specific harness preparation; choose one separately authorised candidate experiment (Granite controlled comparison or prioritised Liquid route). Before any native execution bind exact identities, rights, original unchanged benchmark and separately scored constrained screen, fixed bounds, template/context evidence and fail-closed cleanup. Do not repeat unchanged Granite test or launch second model automatically. Original strict gates, physical 8 GB/coexistence, 2 GiB/0.75 GiB floors, release/installer freeze, Package D and P5 unchanged. P4 official 14/20, source 15/17, C5 8/8 scoped, D 0/2. No new credit. Live state owns next action.
