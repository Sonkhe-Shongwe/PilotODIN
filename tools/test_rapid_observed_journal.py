"""Real Python-to-Node observed-input journal integration, synthetic files only."""
import json
import hashlib
import sys
from types import SimpleNamespace
from unittest.mock import patch
import subprocess
import tempfile
import unittest
from pathlib import Path

from rapid_assembly_checkpoint import AssemblyCheckpoint
from rapid_component_inputs import bind_observed_inputs, source_identities
from rapid_component_capture import STAGES
from test_rapid_assembly_checkpoint import FixtureBinding, BRIDGE, NODE
from test_rapid_component_inputs import fixture


class ObservedBinding(FixtureBinding):
    def admit_inputs(self):
        return True


class ObservedJournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.binding = ObservedBinding(self.root)
        self.config = dict(operation='fixture', run='123', attempt=1, candidate='1'*40,
                           tree='2'*40, kitFingerprint='b'*64, qaFingerprint='c'*64,
                           syntheticCorrection=False, componentCapture=True, componentInputBinding=True)
        self.source = source_identities(**fixture())
        self.tools = {k:'a'*64 for k in ('git','node','python','pwsh','cargo','rustc','linker','cl','rc')}
        self.host = {'os':'Windows','arch':'X64','image':'fixture','pythonVersion':'3.11.9'}
        self.checkpoint = AssemblyCheckpoint(self.binding, NODE, BRIDGE, self.config, observe_inputs=self.observe)

    def observe(self):
        return bind_observed_inputs(self.source,self.tools,self.host,self.config['kitFingerprint'])

    def prepare(self):
        self.checkpoint.preflight(self.root,{})
        self.checkpoint.admit_inputs()

    def components(self):
        for stage in STAGES:
            p=self.root/stage
            p.write_bytes(b'component')
            self.checkpoint.capture.capture(stage,{p:None})

    def state(self):
        return json.loads((self.binding.work/'assembly-recovery.json').read_text())

    def test_end_to_end_input_event_and_handoffs(self):
        def assemble(runner,candidate,binding):
            self.prepare()
            self.components()
            binding.check_observed_inputs()
            binding.capture.verify()
            return self.binding.build()
        self.checkpoint.assemble(assemble,self.root,self.root)
        self.assertTrue(self.checkpoint.verify(lambda:subprocess.check_output([self.binding.work/'desktop-launch/app'],text=True).strip()=='42'))
        events=self.state()['events']
        inputs=[e for e in events if e['kind']=='component-inputs']
        self.assertEqual(len(inputs),1)
        self.assertEqual(inputs[0]['componentFingerprints'],self.observe()['componentFingerprints'])
        self.assertEqual([e['inputBinding'] for e in events if e['kind']=='component-capture'],
                         [self.observe()['componentFingerprints'][s] for s in STAGES])
        self.assertEqual(self.binding.builds,1)
        self.assertTrue(self.state()['terminal'])

    def test_tool_drift_before_qa_stops(self):
        self.prepare();self.components();self.binding.build()
        self.checkpoint.command('complete-kit')
        self.tools['rustc']='d'*64
        with self.assertRaisesRegex(RuntimeError,'COMPONENT_INPUT_DRIFT'):
            self.checkpoint.verify(lambda:self.fail('QA must not run'))

    def test_input_receipt_tamper_refused_by_node(self):
        self.prepare();self.components()
        path=self.binding.work/'component-inputs.json'
        path.write_text(path.read_text()+' ')
        self.binding.build()
        with self.assertRaises(subprocess.CalledProcessError):
            self.checkpoint.command('complete-kit')

    def test_opt_in_cannot_be_disabled(self):
        self.prepare()
        path=self.binding.work/'assembly-recovery-config.json'
        altered={**self.config,'componentInputBinding':False}
        path.write_text(json.dumps(altered))
        with self.assertRaises(subprocess.CalledProcessError):
            self.checkpoint.command('verify-kit')

    def resource_fixture(self):
        self.prepare()
        capture=self.checkpoint.capture
        for stage in ('frontend','engine'):
            p=self.root/stage
            p.write_bytes(b'component')
            capture.capture(stage,{p:None})
        runtime=self.root/'fixture-runtime/build/bin/llama-server.exe'
        runtime.parent.mkdir(parents=True)
        runtime.write_bytes(b'runtime')
        identity={'bytes':7,'sha256':hashlib.sha256(b'runtime').hexdigest()}
        capture.capture('runtime',{runtime:identity})
        model=self.root/'model'
        model.write_bytes(b'model')
        notice=self.root/'notice'
        notice.write_bytes(b'notice')
        expected={'server':identity,'model':{'bytes':5,'sha256':hashlib.sha256(b'model').hexdigest()},
                  'notices':{'runtime-notice':{'bytes':6,'sha256':hashlib.sha256(b'notice').hexdigest()}}}
        calls=[]
        def resources(received):
            calls.append(received)
            return model,{'runtime-notice':notice},expected,None
        self.binding.resources=resources
        return runtime,identity,calls

    def test_resources_require_exact_captured_runtime(self):
        runtime,identity,calls=self.resource_fixture()
        with patch.dict(sys.modules,{'assembly_controller':SimpleNamespace(OP='fixture')}):
            self.checkpoint.resources(identity)
        self.assertEqual(calls,[identity])
        self.assertTrue(self.checkpoint.capture.verify())

    def test_wrong_runtime_refused_before_resource_acquisition(self):
        runtime,identity,calls=self.resource_fixture()
        with patch.dict(sys.modules,{'assembly_controller':SimpleNamespace(OP='fixture')}):
            with self.assertRaisesRegex(RuntimeError,'COMPONENT_DEPENDENCY_OUTPUT'):
                self.checkpoint.resources({**identity,'sha256':'0'*64})
        self.assertEqual(calls,[])

    def test_changed_runtime_refused_before_resource_acquisition(self):
        runtime,identity,calls=self.resource_fixture()
        runtime.write_bytes(b'changed')
        with patch.dict(sys.modules,{'assembly_controller':SimpleNamespace(OP='fixture')}):
            with self.assertRaisesRegex(RuntimeError,'COMPONENT_OUTPUT_DRIFT'):
                self.checkpoint.resources(identity)
        self.assertEqual(calls,[])

    def test_runtime_drift_during_resource_acquisition_refused(self):
        runtime,identity,calls=self.resource_fixture()
        previous=self.binding.resources
        def resources(received):
            result=previous(received)
            runtime.write_bytes(b'changed')
            return result
        self.binding.resources=resources
        with patch.dict(sys.modules,{'assembly_controller':SimpleNamespace(OP='fixture')}):
            with self.assertRaisesRegex(RuntimeError,'COMPONENT_OUTPUT_DRIFT'):
                self.checkpoint.resources(identity)
        self.assertEqual(calls,[identity])
        self.assertNotIn('resources',self.checkpoint.capture.receipts)

    def graph_fixture(self):
        self.config['componentStageExecution']=True
        self.checkpoint=AssemblyCheckpoint(self.binding,NODE,BRIDGE,self.config,observe_inputs=self.observe)
        calls=[]
        def put(path,body):
            p=self.root/path
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(body)
            return p,{'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
        def frontend():
            calls.append('frontend')
            p,i=put('fixture-frontend/dist/app.js',b'frontend')
            put('fixture-frontend/assembly-component-receipt.json',b'front receipt')
            return {'path':p.parent,'files':{p.name:i}}
        def engine():
            calls.append('engine')
            p,i=put('fixture-engine/engine/app.exe',b'engine')
            n,ni=put('fixture-engine/engine/rights-evidence/notice.txt',b'notice')
            put('fixture-engine/engine/rights-evidence/inventory.json',json.dumps({'engine':i,'redistribution_admitted':False,'notices':[{'file':n.name,**ni}]}).encode())
            put('fixture-engine/assembly-component-receipt.json',b'engine receipt')
            put('fixture-engine/engine-smoke.json',b'engine smoke')
            return {'path':p,'identity':i}
        def runtime():
            calls.append('runtime')
            p,i=put('fixture-runtime/build/bin/llama-server.exe',b'runtime')
            put('fixture-runtime/assembly-runtime-receipt.json',b'runtime receipt')
            return p,i
        def resources(identity):
            calls.append('resources')
            model,mi=put('model',b'model')
            notice,ni=put('notice',b'notice')
            return model,{'notice':notice},{'server':identity,'model':mi,'notices':{'notice':ni}},None
        def compile_kit(product,manifest):
            calls.append('kit')
            return self.binding.build()
        self.binding.frontend=frontend
        self.binding.engine=engine
        self.binding.runtime=runtime
        self.binding.resources=resources
        self.binding.compile_and_verify=compile_kit
        controller=SimpleNamespace(OP='fixture',runtime_output=lambda root,receipt:receipt)
        handoff=SimpleNamespace(verify_frontend=lambda root,receipt:receipt,
                                verify_engine=lambda root,receipt:receipt,
                                checked_output=lambda root,name:root/name)
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules,{'assembly_controller':controller,'assembly_handoff':handoff}).start()
        def assemble(runner,candidate,binding):
            binding.preflight(candidate,{})
            binding.admit_inputs()
            binding.frontend()
            binding.engine()
            _,identity=binding.runtime()
            binding.resources(identity)
            return binding.compile_and_verify(candidate,{})
        return calls,assemble

    def test_graph_real_adapter_stage_boundaries(self):
        calls,assemble=self.graph_fixture()
        self.checkpoint.assemble(assemble,self.root,self.root)
        s=self.state()
        self.assertEqual(calls,['frontend','engine','runtime','resources','kit'])
        self.assertEqual([x['id'] for x in s['plan']['stages']],[*STAGES,'kit','qa'])
        self.assertEqual(next(x['deps'] for x in s['plan']['stages'] if x['id']=='resources'),['runtime'])
        self.assertEqual([e['stage'] for e in s['events'] if e['kind']=='complete'],[*STAGES,'kit'])
        self.assertEqual([e['stage'] for e in s['events'] if e['kind']=='start'],[*STAGES,'kit'])
        self.assertTrue(self.checkpoint.verify(lambda:subprocess.check_output([self.binding.work/'desktop-launch/app'],text=True).strip()=='42'))
        self.assertTrue(self.state()['terminal'])
        self.assertEqual(self.binding.builds,1)

    def test_graph_failed_component_terminal_and_no_downstream_build(self):
        calls,assemble=self.graph_fixture()
        def fail():
            calls.append('engine')
            raise RuntimeError('first engine failure')
        self.binding.engine=fail
        with self.assertRaisesRegex(RuntimeError,'first engine failure'):
            self.checkpoint.assemble(assemble,self.root,self.root)
        s=self.state()
        self.assertTrue(s['terminal'])
        self.assertEqual(s['stages']['frontend']['status'],'verified')
        self.assertEqual(s['stages']['engine']['failure']['settlement'],'UNKNOWN')
        self.assertEqual(s['stages']['runtime']['status'],'pending')
        self.assertEqual(calls,['frontend','engine'])
        self.assertEqual(self.binding.builds,0)
        with self.assertRaises(subprocess.CalledProcessError):
            self.checkpoint.command('begin-component-engine')

    def test_graph_duplicate_build_refused_before_callback(self):
        calls,assemble=self.graph_fixture()
        self.prepare()
        self.checkpoint.frontend()
        with self.assertRaises(subprocess.CalledProcessError):
            self.checkpoint.frontend()
        self.assertEqual(calls,['frontend'])

    def test_graph_out_of_order_refused_before_callback(self):
        calls,assemble=self.graph_fixture()
        self.prepare()
        with self.assertRaises(subprocess.CalledProcessError):
            self.checkpoint.runtime()
        self.assertEqual(calls,[])

    def test_graph_component_drift_stops_qa(self):
        calls,assemble=self.graph_fixture()
        self.checkpoint.assemble(assemble,self.root,self.root)
        (self.root/'fixture-runtime/build/bin/llama-server.exe').write_bytes(b'drift')
        with self.assertRaisesRegex(RuntimeError,'COMPONENT_OUTPUT_DRIFT'):
            self.checkpoint.verify(lambda:self.fail('QA must not run'))
        self.assertEqual(self.state()['stages']['qa']['status'],'pending')

    def test_graph_post_qa_engine_drift_refused(self):
        calls,assemble=self.graph_fixture()
        self.checkpoint.assemble(assemble,self.root,self.root)
        def qa():
            (self.root/'fixture-engine/engine/app.exe').write_bytes(b'drift')
            return True
        with self.assertRaisesRegex(RuntimeError,'COMPONENT_OUTPUT_DRIFT'):
            self.checkpoint.verify(qa)
        self.assertFalse((self.binding.work/'qa-receipt.json').exists())
        self.assertTrue(self.state()['terminal'])
        self.assertEqual(self.state()['stages']['qa']['failure']['settlement'],'UNKNOWN')

    def test_graph_post_qa_resource_drift_refused(self):
        calls,assemble=self.graph_fixture()
        self.checkpoint.assemble(assemble,self.root,self.root)
        def qa():
            (self.root/'model').write_bytes(b'drift')
            return True
        with self.assertRaisesRegex(RuntimeError,'COMPONENT_OUTPUT_DRIFT'):
            self.checkpoint.verify(qa)
        self.assertFalse((self.binding.work/'qa-receipt.json').exists())
        self.assertTrue(self.state()['terminal'])

    def test_graph_config_downgrade_refused(self):
        calls,assemble=self.graph_fixture()
        self.prepare()
        self.checkpoint.frontend()
        path=self.binding.work/'assembly-recovery-config.json'
        path.write_text(json.dumps({**self.config,'componentStageExecution':False}))
        with self.assertRaises(subprocess.CalledProcessError):
            self.checkpoint.command('begin-kit')

    def test_graph_requires_observed_inputs(self):
        with self.assertRaisesRegex(ValueError,'COMPONENT_EXECUTION_SCOPE'):
            AssemblyCheckpoint(self.binding,NODE,BRIDGE,{**self.config,'componentInputBinding':False,'componentStageExecution':True})


    def hot_fixture(self):
        self.config.update(nativeOwnedJob=True,nativeSettlementWitness=True,nativeHotPostClose=True)
        calls,assemble=self.graph_fixture()
        self.checkpoint.assemble(assemble,self.root,self.root)
        work=self.binding.work
        self.binding.env={}
        self.binding.pwsh=Path('/fixture/pwsh')
        # Exact independently specified synthetic source. Actual Windows lifecycle
        # is mocked here; the six-stage journal and tiny executable are real.
        rows=['OrderID,Segment,Amount,ReviewGroup']
        for i in range(24):
            seg=' North ' if i==2 else ('North' if i%2==0 else 'South')
            group='' if i==4 else ('Green' if i%2==0 else 'Blue')
            rows.append(f'C{i+1:04d},{seg},{(i+1)*7},{group}')
        raw=('\n'.join(rows)+'\n').encode()
        source=work/'rapid_synthetic_revenue.csv'
        digest=hashlib.sha256(raw).hexdigest()
        self.assertEqual(digest,'c3dc6ef24f791c1ce1dea7f2de2de8e4f6d05d64f18aea5519475d27608043d2')
        pair={k:{'bytes':len(raw),'sha256':digest,'endpoint_sha256':x*64}
              for k,x in [('external','a'),('managed','b')]}
        runs=[]
        class Witness:
            def __init__(self, work, env, pwsh, identity):
                self.work=work;self.identity=identity;self.result=None
            def observe(self):
                return dict(schema=1,scope='NATIVE_POST_CLOSE_SAMPLED_SETTLEMENT_ONLY',
                            identity=self.identity,ownedJobDrain=True,newSurvivors=0,
                            profileInventories=[{'entries':1,'bytes':len(raw),'sha256':digest}],
                            source={'bytes':len(raw),'sha256':digest},fullSettlement=False,recoveryAdmitted=False)
            def capture(self):
                self.result=self.observe()
                (self.work/'native-post-close-settlement.json').write_text(json.dumps(self.result))
                return self.result
        def owned(argv, *, work, env, seconds, session, journal_identity):
            runs.append(session)
            self.assertEqual(subprocess.check_output([work/'desktop-launch/app'],text=True).strip(),'42')
            source.write_bytes(raw)
            proof=dict(schema=1,scope='OWNED_JOB_OBSERVATION_ONLY',identity=journal_identity,session=1,
                       status='OBSERVED_DRAIN',total=2,retainedHandles=2,exitCode=0,repeatedZero=True,
                       externalRolesQualified=False,endpointsQualified=False,scratchQualified=False,recoverable=False)
            (work/'native-job-observation.json').write_text(json.dumps(proof))
            return 0,'actual fixture executable returned'
        patch.dict(sys.modules,{'rapid_native_job_session':SimpleNamespace(run_owned_qa=owned),
                                'rapid_native_settlement':SimpleNamespace(NativeSettlementWitness=Witness)}).start()
        def qa():
            return self.checkpoint.run_owned_qa([],seconds=10)[0]==0
        def audit():
            return json.loads(json.dumps(pair))
        return calls,runs,qa,audit

    def test_hot_graph_correction_and_resume_skips_five_builds(self):
        calls,runs,qa,audit=self.hot_fixture()
        before=self.state()['stages']['kit']['manifest']
        self.assertTrue(self.checkpoint.verify(qa,audit_endpoints=audit))
        s=self.state();events=s['events']
        self.assertTrue(s['terminal'])
        self.assertEqual(s['corrections'],1)
        self.assertEqual(s['stages']['kit']['manifest'],before)
        self.assertEqual(calls,['frontend','engine','runtime','resources','kit'])
        self.assertEqual(runs,[1])
        self.assertEqual([e['stage'] for e in events if e['kind']=='reuse'],[*STAGES,'kit'])
        self.assertEqual([e['stage'] for e in events if e['kind']=='start'],[*STAGES,'kit','qa','qa'])
        self.assertEqual([e['code'] for e in events if e['kind']=='failure'],['QA_ASSERTION'])
        self.assertEqual((self.binding.work/'expected.txt').read_bytes(),b'24')
        self.assertEqual(self.binding.builds,1)

    def test_hot_unknown_native_failure_never_corrects(self):
        calls,runs,qa,audit=self.hot_fixture()
        with self.assertRaisesRegex(RuntimeError,'NATIVE_VERIFICATION_NOT_PASSED'):
            self.checkpoint.verify(lambda:False,audit_endpoints=audit)
        s=self.state()
        self.assertTrue(s['terminal']);self.assertEqual(s['corrections'],0)
        self.assertEqual(s['stages']['qa']['failure']['settlement'],'UNKNOWN')
        self.assertEqual(runs,[])

    def test_hot_missing_settlement_refuses_correction(self):
        calls,runs,qa,audit=self.hot_fixture()
        def failed():
            qa()
            def refuse():
                raise RuntimeError('SETTLEMENT_EXCLUSIVE_OPEN')
            self.checkpoint.settlement_witness.capture=refuse
            return True
        with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_EXCLUSIVE_OPEN'):
            self.checkpoint.verify(failed,audit_endpoints=audit)
        self.assertTrue(self.state()['terminal']);self.assertEqual(self.state()['corrections'],0)

    def test_hot_endpoint_drift_before_correction_aborts(self):
        calls,runs,qa,audit=self.hot_fixture()
        count=0
        def changed():
            nonlocal count
            count+=1
            v=audit()
            if count>=3:v['managed']['endpoint_sha256']='d'*64
            return v
        with self.assertRaisesRegex(RuntimeError,'NATIVE_HOT_ENDPOINT_DRIFT'):
            self.checkpoint.verify(qa,audit_endpoints=changed)
        self.assertTrue(self.state()['terminal']);self.assertEqual(self.state()['corrections'],0)
        self.assertEqual((self.binding.work/'expected.txt').read_bytes(),b'23')

    def test_hot_wrong_input_refuses_correction(self):
        calls,runs,qa,audit=self.hot_fixture()
        def changed():
            result=qa()
            (self.binding.work/'expected.txt').write_bytes(b'22')
            return result
        with self.assertRaises(subprocess.CalledProcessError):
            self.checkpoint.verify(changed,audit_endpoints=audit)
        self.assertTrue(self.state()['terminal']);self.assertEqual(self.state()['corrections'],0)
        self.assertEqual((self.binding.work/'expected.txt').read_bytes(),b'22')

    def test_hot_recheck_after_correction_rejects_drift(self):
        calls,runs,qa,audit=self.hot_fixture()
        count=0
        def changed():
            nonlocal count
            count+=1
            v=audit()
            if count>=4:v['managed']['endpoint_sha256']='d'*64
            return v
        with self.assertRaisesRegex(RuntimeError,'NATIVE_HOT_ENDPOINT_DRIFT'):
            self.checkpoint.verify(qa,audit_endpoints=changed)
        s=self.state()
        self.assertTrue(s['terminal']);self.assertEqual(s['corrections'],1)
        self.assertFalse((self.binding.work/'qa-receipt.json').exists())
        self.assertEqual(self.binding.builds,1)

if __name__=='__main__':unittest.main(verbosity=2)
