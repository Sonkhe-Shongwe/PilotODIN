import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from rapid_native_checkpoint import NativeCheckpoint
from test_rapid_assembly_checkpoint import FixtureBinding, fixture_assemble, NODE

HERE = Path(__file__).resolve().parent
GIT = Path(shutil.which('git')).resolve()


def git(root, *args):
    return subprocess.check_output([str(GIT), '-C', str(root), *args], stderr=subprocess.DEVNULL, text=True).strip()


def commit(root):
    git(root, 'init', '-q'); git(root, 'add', '.'); git(root, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture')
    return git(root, 'rev-parse', 'HEAD')


class NativeBindingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.candidate = self.root / 'candidate'; self.candidate.mkdir()
        self.control = self.root / 'control'; self.control.mkdir()
        for p in ('qa/native.ps1', 'frontend/package-lock.json', 'backend/app.py'):
            x = self.candidate / p; x.parent.mkdir(parents=True, exist_ok=True); x.write_text('fixture\n')
        head = commit(self.candidate)
        self.req = dict(operation='fixture',candidate=head,tree=git(self.candidate,'rev-parse','HEAD^{tree}'),journey='fixture',pins={'qa/native.ps1':git(self.candidate,'hash-object','qa/native.ps1')},source_pins={'backend/app.py':git(self.candidate,'hash-object','backend/app.py')},lock_pins={'frontend/package-lock.json':git(self.candidate,'hash-object','frontend/package-lock.json')})
        for p in ('.github/workflows/standing-hosted-engineering.yml','qa/hosted-engineering/request.json'):
            x=self.control/p; x.parent.mkdir(parents=True,exist_ok=True); x.write_text('fixture\n')
        (self.control/'tools').mkdir()
        for p in ('rapid_native_checkpoint.py','rapid_assembly_checkpoint.py','rapid_assembly_recovery.mjs','rapid_recovery.mjs'):
            shutil.copyfile(HERE/p,self.control/'tools'/p)
        self.activation=commit(self.control)
        self.binding=FixtureBinding(self.root)
    def make(self):
        return NativeCheckpoint(self.binding,self.candidate,self.control,GIT,NODE,self.req,run='123',activation=self.activation)
    def test_real_git_bound_assembly_and_qa(self):
        n=self.make(); n.assemble(fixture_assemble,self.root)
        exe=self.binding.work/'desktop-launch/app'; old=exe.read_bytes()
        self.assertTrue(n.verify(lambda:subprocess.check_output([exe],text=True).strip()=='42'))
        self.assertEqual(exe.read_bytes(),old); self.assertEqual(self.binding.builds,1)
    def test_wrong_pin(self):
        self.req['pins']['qa/native.ps1']='0'*40
        with self.assertRaisesRegex(RuntimeError,'RECOVERY_PIN_DRIFT'): self.make()
    def test_candidate_drift_after_assembly(self):
        n=self.make(); n.assemble(fixture_assemble,self.root)
        (self.candidate/'qa/native.ps1').write_text('different')
        with self.assertRaisesRegex(RuntimeError,'RECOVERY_TRACKED_DRIFT'): n.verify(lambda:self.fail('must not execute'))
    def test_control_drift_before_assembly(self):
        n=self.make(); (self.control/'tools/rapid_recovery.mjs').write_text('different')
        with self.assertRaisesRegex(RuntimeError,'RECOVERY_TRACKED_DRIFT'): n.assemble(fixture_assemble,self.root)
        self.assertEqual(self.binding.builds,0)
    def test_qa_failure_still_terminal(self):
        n=self.make(); n.assemble(fixture_assemble,self.root)
        with self.assertRaisesRegex(RuntimeError,'NATIVE_VERIFICATION_NOT_PASSED'): n.verify(lambda:False)
        with self.assertRaises(subprocess.CalledProcessError): n.verify(lambda:True)
        self.assertEqual(self.binding.builds,1)

if __name__=='__main__': unittest.main(verbosity=2)
