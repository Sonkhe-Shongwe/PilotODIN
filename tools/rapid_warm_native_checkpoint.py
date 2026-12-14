"""Additive native WARM handoff; original producer recipe files stay pinned.
No dispatch, cache action, network, build fallback or permission grant.
The caller must admit the live provider record and exact current restore first.
"""
import json
import os
from pathlib import Path
from rapid_native_checkpoint import NativeCheckpoint, file_digest, require
from rapid_assembly_checkpoint import AssemblyCheckpoint
from rapid_component_inputs import FRONTEND_WARM_CONTROLS, FRONTEND_WARM_CONFIG, frontend_warm_identity
from rapid_frontend_reviewed_reuse import reviewed_frontend_warm_identity
from rapid_frontend_warm_stage import verify_staged, managed_tool_identity, inventory, LICENSES
from rapid_native_settlement import process_snapshot, reject_survivors, await_stage_settlement
from assembly_handoff import checked_output, verify_frontend
from assembly_controller import OP, copy_exact

ADAPTER = 'tools/rapid_warm_native_checkpoint.py'
BRIDGE = 'tools/rapid_warm_native_bridge.mjs'
STAGING = 'tools/rapid_frontend_warm_stage.py'


class WarmFrontendHandoff:
    def __init__(self, binding, control, request, observe_inputs, run, activation, live_admission):
        self.binding, self.control, self.request = binding, Path(control), request
        self.observe_inputs, self.run, self.activation = observe_inputs, run, activation
        self.work = Path(binding.work)
        self.runner = self.work.parent
        self.cache = self.runner / 'rapid-frontend-cache-v1'
        self.root = self.runner / (OP + '-frontend')
        self.proof_path = self.work / 'frontend-warm-provenance.json'
        self.receipt_path = self.root / 'assembly-component-receipt.json'
        self.expected = request['warm_frontend']
        self.live_admission = json.loads(json.dumps(live_admission))
        self.proof = None

    def verify_cache(self):
        w = self.expected
        require(str(w['producerRun']) != self.run and w['producerActivation'] != self.activation, 'WARM_FRESH_RUN')
        require(w['candidate'] == self.request['candidate'] and w['tree'] == self.request['tree'], 'WARM_CANDIDATE_SCOPE')
        plan_path = Path(self.binding.candidate) / 'qa/p4_production_kit/desktop_inputs.RECONCILED.json'
        plan = json.loads(plan_path.read_text(encoding='utf-8'))
        require(len(plan['npm']['rows']) == w['noticePackages'] == 30 and all(r['declared_license'] in LICENSES for r in plan['npm']['rows']), 'WARM_NOTICE_SCOPE')
        require(not any(k.upper().startswith(('VITE_','PILOTODIN_','NODE_OPTIONS','NODE_PATH','NPM_CONFIG_')) for k in os.environ), 'WARM_ENV_OVERRIDE')
        observed = self.observe_inputs()
        source = {'scope':'SOURCE_IDENTITY_ONLY','componentReuseAdmitted':False,
                  'sourceFingerprints':observed['evidence']['sourceFingerprints']}
        recipe = {p: file_digest(self.control / p) for p in sorted(FRONTEND_WARM_CONTROLS)}
        frontend = {'curlSha256':managed_tool_identity(Path(r'C:\Windows\System32\curl.exe'))['sha256'],
                    'nodeArchiveSha256':plan['npm']['node']['sha256'],'npmVersion':plan['npm']['npm_version'],
                    'buildConfig':FRONTEND_WARM_CONFIG,'environmentOverridesAbsent':True}
        # The current observation includes the new consumer control identity;
        # only the existing run-independent producer contract is used for the cache key.
        warm = (reviewed_frontend_warm_identity(source, observed, recipe, frontend, self.request)
                if 'frontend_compatibility_review' in self.request else
                frontend_warm_identity(source, observed, recipe, frontend))
        require(warm['key'] == w['cacheKey'] and file_digest(self.control / STAGING) == w['stageRecipeSha256'], 'WARM_CURRENT_INPUT_DRIFT')
        require(verify_staged(self.cache,w['cacheKey'],w['manifestSha256'],w['payloadBytes']), 'WARM_CACHE_VERIFY')
        m = json.loads(checked_output(self.cache,'manifest.json').read_bytes())
        require(m['inputs']==warm['inputs'] and m['candidate']==w['candidate'] and str(m['producer_run'])==w['producerRun'] and m['producer_attempt']==w['producerAttempt'] and m['activation']==w['producerActivation'], 'WARM_PRODUCER_DRIFT')
        require(m['provenance_sha256']==w['provenanceSha256'] and m['handoff_sha256']==w['handoffSha256'] and m['staging_recipe_sha256']==w['stageRecipeSha256'], 'WARM_PROVENANCE_DRIFT')
        require(m['receipt']['count']==w['distFiles'] and m['receipt']['bytes']==w['distBytes'], 'WARM_DIST_SCOPE')
        for notice,row in zip(m['notices'],plan['npm']['rows'],strict=True):
            require((notice['package'],notice['version'],notice['license'])==(row['id'],row['version'],row['declared_license']), 'WARM_NOTICE_IDENTITY')
            seen={f['original']:f['sha256'] for f in notice['files']}
            require(len(seen)==len(notice['files']) and (not row['prior_review'].get('require_primary_notice') or seen) and all(seen.get(k)==v for k,v in row['prior_review'].get('required_notice_sha256',{}).items()), 'WARM_NOTICE_DRIFT')
        return m

    def capture(self):
        require(self.proof is None and not os.path.lexists(self.root) and not os.path.lexists(self.proof_path),'WARM_OWNED_SCRATCH')
        sample=lambda:process_snapshot(self.binding.pwsh,self.binding.env,self.work)
        before=sample();reject_survivors(before,before)
        seq=self.binding.seq
        m=self.verify_cache()
        front=verify_frontend(self.cache,m['receipt'])
        for name,row in sorted(front['files'].items()):
            dest=self.root/'product/frontend/dist'/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            copy_exact(checked_output(front['path'],name),dest,row)
        with self.receipt_path.open('x',encoding='utf-8') as f:
            json.dump(m['receipt'],f,sort_keys=True)
        require(verify_frontend(self.root,m['receipt'])['files']==front['files'] and self.verify_cache()==m and self.binding.seq==seq,'WARM_HANDOFF_DRIFT')
        settlement=await_stage_settlement(before,sample,on_refusal=lambda d:print('RAPID_WARM_NATIVE_HANDOFF_REFUSED '+json.dumps(d,sort_keys=True),flush=True))
        require(settlement['cleanSamples']==2 and settlement['survivors']==0,'WARM_SETTLEMENT')
        self.proof={'schema':1,'scope':'VERIFIED_FRESH_FRONTEND_WARM_HANDOFF','admission':self.expected,'consumerRun':self.run,'consumerActivation':self.activation,'frontendBuildStarts':0,'liveAdmission':self.live_admission,'settlement':settlement}
        with self.proof_path.open('x',encoding='utf-8') as f:
            json.dump(self.proof,f,sort_keys=True,separators=(',',':')); f.flush(); os.fsync(f.fileno())
        entries={checked_output(self.root/'product/frontend/dist',name):row for name,row in front['files'].items()}
        entries[self.receipt_path]=None;entries[self.proof_path]=None
        for row in inventory(self.cache):
            entries[checked_output(self.cache,row['path'])]={k:row[k] for k in ('bytes','sha256')}
        self.verify()
        return m['receipt'],entries

    def verify(self):
        require(self.proof is not None,'WARM_PROVENANCE_MISSING')
        m=self.verify_cache()
        require(json.loads(checked_output(self.work,self.proof_path.name).read_bytes())==self.proof,'WARM_PROOF_DRIFT')
        require(json.loads(checked_output(self.root,self.receipt_path.name).read_bytes())==m['receipt'],'WARM_HANDOFF_RECEIPT')
        require(verify_frontend(self.root,m['receipt'])['files']==verify_frontend(self.cache,m['receipt'])['files'],'WARM_HANDOFF_DRIFT')
        return True


class WarmAssemblyCheckpoint(AssemblyCheckpoint):
    def __init__(self, binding, node, bridge, config, *, observe_inputs, handoff):
        super().__init__(binding,node,bridge,config,observe_inputs=observe_inputs)
        require(self.frontend_provenance_required and self.stage_execution and (not self.hot_post_close or self.hot_external is not None),'WARM_NATIVE_SCOPE')
        self.handoff=handoff

    def frontend(self):
        self.begin_component('frontend')
        receipt,entries=self.handoff.capture()
        self.frontend_provenance=self.handoff
        self.capture.capture('frontend',entries)
        print('RAPID_NATIVE_FRONTEND_WARM_HANDOFF_PASS '+json.dumps(self.handoff.proof,sort_keys=True),flush=True)
        return receipt


class WarmNativeCheckpoint(NativeCheckpoint):
    def __init__(self,binding,candidate,control,git,node,request,*,run,activation,live_admission):
        # This receipt is supplied only by the pinned current provider-admission
        # workflow, not the restored cache or a cached producer assertion.
        require(live_admission=={'consumerRun':run,'consumerActivation':activation,'cacheId':request['warm_frontend']['cacheId'],'cacheKey':request['warm_frontend']['cacheKey'],'producerRun':request['warm_frontend']['producerRun'],'exactHit':True},'WARM_LIVE_ADMISSION')
        require(request.get('frontend_provenance') is True and request.get('component_stage_execution') is True and (request.get('native_hot_post_close') is False or request.get('native_hot_post_close') is True and request.get('native_hot_external') is True),'WARM_NATIVE_SCOPE')
        super().__init__(binding,candidate,control,git,node,request,run=run,activation=activation)
        config=dict(self.checkpoint.config,warmFrontend=self.request['warm_frontend'])
        handoff=WarmFrontendHandoff(binding,self.control,self.request,self.observe_component_inputs,run,activation,live_admission)
        def refuse_frontend_build():
            raise RuntimeError('WARM_FRONTEND_BUILD_FORBIDDEN')
        binding.frontend=refuse_frontend_build
        self.checkpoint=WarmAssemblyCheckpoint(binding,self.node,self.control/BRIDGE,config,observe_inputs=self.observe_component_inputs,handoff=handoff)

    def snapshot(self):
        value=super().snapshot()
        controls = (ADAPTER,BRIDGE,STAGING)
        if 'frontend_compatibility_review' in self.request:
            controls += ('tools/rapid_frontend_reviewed_reuse.py',)
        for path in controls:
            require(self.git_read(self.control,'hash-object','--no-filters','--',path)==self.request['control_pins'][path],'WARM_ADAPTER_PIN')
            sha=file_digest(self.control/path)
            value['build']['control_files'][path]=sha
            value['qa']['control_files'][path]=sha
        return value
