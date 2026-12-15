import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from rapid_assembly_checkpoint import AssemblyCheckpoint

BRIDGE = Path(__file__).resolve().with_name('rapid_assembly_recovery.mjs')
NODE = Path(shutil.which('node')).resolve()

class FixtureBinding:
    uninstrumented_kit = True
    def __init__(self, root):
        self.work = root / 'binding'
        self.builds = 0
    def preflight(self, candidate, roots):
        self.work.mkdir()
    def run(self, args, cwd, seconds):
        return subprocess.check_output(list(map(str, args)), cwd=cwd, timeout=seconds, stderr=subprocess.STDOUT, text=True)
    def build(self):
        kit = self.work / 'desktop-launch'
        kit.mkdir()
        source = self.work / 'app.c'
        source.write_text('#include <stdio.h>\nint main(void){puts("42");return 0;}\n')
        subprocess.check_call(['cc', str(source), '-o', str(kit / 'app')])
        self.builds += 1
        return {'scope':'UNINSTRUMENTED_PRIVATE_KIT_BUILD_ONLY','desktop_launched':False,'redistribution':False}

def fixture_assemble(runner, candidate, binding):
    binding.preflight(candidate, {})
    return binding.build()

class TestCheckpoint(unittest.TestCase):
    def setup_fixture(self, root):
        b = FixtureBinding(root)
        cfg = dict(operation='fixture',run='run1',attempt=1,candidate='1'*40,tree='2'*40,kitFingerprint='a'*64,qaFingerprint='b'*64,syntheticCorrection=False)
        return b, AssemblyCheckpoint(b,NODE,BRIDGE,cfg)
    def state(self,b):
        return json.loads((b.work/'assembly-recovery.json').read_text())

    def test_local_roles_require_runtime_provenance_before_capture(self):
        binding = FixtureBinding(BRIDGE.parent)
        config = dict(syntheticCorrection=False, componentCapture=True, componentInputBinding=True,
                      componentStageExecution=True, engineResourceProvenance=True,
                      runtimeProvenance=True, ownedCargoBuild=True)
        for role in ('producer', 'consumer'):
            with self.subTest(role=role):
                projection = dict(role=role, processPid=os.getpid())
                admitted = AssemblyCheckpoint(binding, NODE, BRIDGE,
                                               dict(config, localProjection=projection),
                                               observe_inputs=lambda: None)
                self.assertTrue(admitted.runtime_provenance_required)
                self.assertIsNone(admitted.runtime_provenance)
                with self.assertRaisesRegex(ValueError, 'OWNED_CARGO_BUILD_SCOPE'):
                    AssemblyCheckpoint(binding, NODE, BRIDGE,
                                       dict(config, localProjection=projection, runtimeProvenance=False),
                                       observe_inputs=lambda: None)

    def test_actual_assembly_and_qa(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);b,c=self.setup_fixture(root)
            c.assemble(fixture_assemble,root,root)
            exe=b.work/'desktop-launch/app';before=hashlib.sha256(exe.read_bytes()).hexdigest()
            self.assertTrue(c.verify(lambda: subprocess.check_output([exe],text=True).strip()=='42'))
            self.assertEqual(hashlib.sha256(exe.read_bytes()).hexdigest(),before)
            self.assertEqual(b.builds,1);self.assertTrue(self.state(b)['terminal'])
    def test_unknown_native_failure_stops(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);b,c=self.setup_fixture(root);c.assemble(fixture_assemble,root,root)
            with self.assertRaisesRegex(RuntimeError,'NATIVE_VERIFICATION_NOT_PASSED'): c.verify(lambda:False)
            s=self.state(b);self.assertTrue(s['terminal']);self.assertEqual(s['stages']['qa']['failure']['settlement'],'UNKNOWN')
            with self.assertRaises(subprocess.CalledProcessError): c.verify(lambda:True)
            self.assertEqual(b.builds,1)
    def test_drift_refused_before_qa(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);b,c=self.setup_fixture(root);c.assemble(fixture_assemble,root,root)
            (b.work/'desktop-launch/extra').write_text('changed')
            with self.assertRaises(subprocess.CalledProcessError): c.verify(lambda:self.fail('QA must not run'))
    def test_first_build_failure_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);b,c=self.setup_fixture(root)
            def broken(runner,candidate,binding):
                binding.preflight(candidate,{});raise RuntimeError('original failure')
            with self.assertRaisesRegex(RuntimeError,'original failure'): c.assemble(broken,root,root)
            self.assertTrue(self.state(b)['terminal']);self.assertEqual(self.state(b)['stages']['kit']['failure']['settlement'],'UNKNOWN')

if __name__=='__main__': unittest.main(verbosity=2)
