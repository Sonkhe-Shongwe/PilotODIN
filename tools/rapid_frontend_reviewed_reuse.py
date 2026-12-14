"""Exact one-producer compatibility review; never an alias or a generic waiver.

Current source, tools, host, build configuration and all 20 current recipe
digests must reproduce the observed current key. Reconstruct the original
19-file producer input dictionary from seven reviewed changed-file digests
and one added channel file. The historical producer key remains immutable.
The caller must independently admit the live cache and verify its complete
manifest, bytes, notices, provenance and current handoff settlement.
"""
import json
from rapid_component_inputs import frontend_warm_identity, sha, require

REVIEW_ID='FRONTEND_PRODUCER_02_EXACT_CONTROL_DELTA_04'
PRODUCER_RUN='49377726149'
PRODUCER_ACTIVATION='a6d8d949a01b6908725d46a908fb20d39eb68337'
CANDIDATE='28d3cc625dd66bef13c15a6b354d44206c48d40a'
TREE='0275f51f5fa5312f4abde288987b8dc58f808a29'
OLD_KEY='rapid-frontend-native-v1-23ed7daa95b08050a1eeae0c739e61981301ae8b9ebf0ab9f6b9b203ccebae15'
CURRENT_KEY='rapid-frontend-native-v1-8558a69bfb70fb39c5e66d1e41712fa2e295340475b9917c01ba0caeb4c38513'
MANIFEST='ce7036c06e43cec9234b9a0a6def1f28c933b9b50770e10427b1c6666cff40e8'
STAGING='8d0c57172f021eb8953e9402826694fd0d531919d6f6d6b2fb52729919dfed2e'
CURRENT_GIT_PINS=json.loads(r'''{"tools/rapid_component_inputs.py":"09f79f5125f7a08b71b5d581c3a165376034fa4e","tools/rapid_native_checkpoint.py":"0b7ef4dc85cd7f7dcc9d6b330615c002f17e842d","tools/rapid_assembly_checkpoint.py":"68bc02fe1bd7d32c244d4e8f43dcbcd52de148bd","tools/rapid_assembly_recovery.mjs":"408f2356eee7c25f67be8b7b7d5c7f919f6332f2","tools/rapid_recovery.mjs":"4ab0528ded37d8055729a48ff0db2ed932584375","tools/rapid_recovery_channel.mjs":"31aa4902d5bbe9621e08588a10eeb3f15eca84a3","tools/rapid_component_capture.py":"a44e6a7414867268981a6aa5fb1d748d05cd6861","tools/rapid_runtime_provenance.py":"a13478f629dde9baf7d50c4d1e4e00c8cbfebd80","tools/rapid_engine_resource_provenance.py":"9504fd8a7debec9062a1806832e6961f2a61e3a6","tools/rapid_frontend_provenance.py":"480d37bfab25b1e8fa9703c610ce0a0ebcb8688e","tools/rapid_owned_job_observer.py":"7bd1d033ce0cce6e46332a56e7ca834cfbb81edc","tools/rapid_native_job_session.py":"0acdbb470607470df88b4451141d2b2415ddbdac","tools/rapid_native_settlement.py":"229d17a1df522c0f163bc70058d4e7508a47371e","tools/rapid_owned_cargo.py":"c6daef48e046b916b54d02a5d5f9c4944306d17c","tools/rapid_owned_build_observer.py":"b094a9b6608844161c3aa5355142cd5db359f295","tools/rapid_owned_compiler_cleanup.py":"dc7d6814b98cf36aa1a8952fb53a7de6db077ff7","tools/rapid_owned_engine.py":"d89def78561d49e2ed2985d4b306a4a05d086012","tools/rapid_frontend_acquisition.py":"0712e6ae49113e417f338d59826f4efa336429b5","tools/rapid_settlement_diagnostics.py":"4a6a07a7f7f7d6da302ce156f4cceeb01df667d0","tools/rapid_native_process_probe.py":"b409bcfdc9fac2c235c6ae03cdd9f9e8a0b0d4cf"}''')
OLD_DIGESTS={
    'tools/rapid_component_inputs.py':'b3c24f175ae78d65c2369f66b62cd71ea0509dfa4dd43627089e8327c5cef857',
    'tools/rapid_native_checkpoint.py':'06bb4382058852a979eb51e4ee0cd5905d78ea1d2d8b424aea933707b7787fa0',
    'tools/rapid_assembly_checkpoint.py':'57b2d0389297e534186a0e21af513b4cf8367f76d3dfae58988447b7be6c7317',
    'tools/rapid_assembly_recovery.mjs':'a538f675af53e973ef8804ff2937d38012177226b0e63fa3f4d2f5bf48ccee7b',
    'tools/rapid_runtime_provenance.py':'94f7fe14505546a10802a14eff9eefd10b4677002aaf0e46e333918dc57911fc',
    'tools/rapid_native_settlement.py':'25936734897ddf699e6829b55d76d94a24bd976fa67ea56f42c934d36530c639',
    'tools/rapid_frontend_acquisition.py':'0f14640a402ef5cce0f102196a0de9e71b510deabab3a44b6f34418509528a05',
}

def reviewed_frontend_warm_identity(source, observed, recipe, frontend, request):
    require(request.get('frontend_compatibility_review')==REVIEW_ID and
            request.get('candidate')==CANDIDATE and request.get('tree')==TREE,
            'WARM_REVIEW_SCOPE')
    w=request.get('warm_frontend')
    if w is None:
        require(str(request.get('producer_run'))==PRODUCER_RUN and
                request.get('producer_activation')==PRODUCER_ACTIVATION and
                request.get('cache_key')==OLD_KEY and request.get('manifest_sha256')==MANIFEST and
                request.get('stage_recipe_sha256')==STAGING, 'WARM_REVIEW_PRODUCER')
    else:
        require(w.get('producerRun')==PRODUCER_RUN and w.get('producerActivation')==PRODUCER_ACTIVATION and
                w.get('cacheKey')==OLD_KEY and w.get('manifestSha256')==MANIFEST and
                w.get('stageRecipeSha256')==STAGING, 'WARM_REVIEW_PRODUCER')
    require(all(request['control_pins'].get(p)==v for p,v in CURRENT_GIT_PINS.items()),'WARM_REVIEW_CONTROL_PIN')
    warm=frontend_warm_identity(source,observed,recipe,frontend)
    require(warm['key']==CURRENT_KEY and set(recipe)==set(CURRENT_GIT_PINS),'WARM_REVIEW_CURRENT_RECIPE')
    historical=dict(recipe)
    require(historical.pop('tools/rapid_recovery_channel.mjs',None) is not None,'WARM_REVIEW_CHANNEL')
    historical.update(OLD_DIGESTS)
    projected=dict(warm['inputs'],recipe=historical)
    require(len(historical)==19 and 'rapid-frontend-native-v1-'+sha(projected)==OLD_KEY,'WARM_REVIEW_HISTORICAL_KEY')
    return dict(schema=1,scope='REVIEWED_HISTORICAL_FRONTEND_INPUT_COMPATIBILITY',
                key=OLD_KEY,inputs=projected,currentKey=CURRENT_KEY,review=REVIEW_ID,
                componentReuseAdmitted=False,formalCredit=0)
