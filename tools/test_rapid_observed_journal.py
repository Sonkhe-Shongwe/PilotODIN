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

if __name__=='__main__':unittest.main(verbosity=2)
