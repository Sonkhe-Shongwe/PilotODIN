import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from rapid_component_inputs import git_inventory, bind_observed_inputs, source_identities, STAGES
from test_rapid_component_inputs import fixture

GIT = Path(shutil.which('git')).resolve()


def git(root, *args):
    return subprocess.check_output([str(GIT), '-C', str(root), *args], stderr=subprocess.DEVNULL).decode().strip()


class BoundInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        git(self.root, 'init', '-q')
        (self.root / 'source.py').write_text('original\n')
        git(self.root, 'add', '.')
        git(self.root, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture')
        self.head = git(self.root, 'rev-parse', 'HEAD')
        self.tree = git(self.root, 'rev-parse', 'HEAD^{tree}')
        self.source = source_identities(**fixture())
        self.tools = {k: 'a'*64 for k in ('git','node','python','pwsh','cargo','rustc','linker','cl','rc')}
        self.host = {'os':'Windows','arch':'X64','image':'fixture','pythonVersion':'3.11.9'}

    def observe(self):
        return bind_observed_inputs(self.source, self.tools, self.host, 'b'*64)

    def test_actual_git_inventory(self):
        result = git_inventory(self.root,GIT,self.head,self.tree)
        self.assertEqual(result['files'], {'source.py':git(self.root,'hash-object','source.py')})
        self.assertEqual(result['modes'], {'source.py':'100644'})

    def test_tracked_drift_refused(self):
        (self.root/'source.py').write_text('changed')
        with self.assertRaisesRegex(ValueError,'INVENTORY_DIRTY'):
            git_inventory(self.root,GIT,self.head,self.tree)

    def test_untracked_input_refused(self):
        (self.root/'extra.py').write_text('changed')
        with self.assertRaisesRegex(ValueError,'INVENTORY_DIRTY'):
            git_inventory(self.root,GIT,self.head,self.tree)

    def test_wrong_tree_refused(self):
        with self.assertRaisesRegex(ValueError,'INVENTORY_IDENTITY'):
            git_inventory(self.root,GIT,self.head,'0'*40)

    def test_unpinned_source_change_invalidates(self):
        x=fixture(); before=source_identities(**x)['sourceFingerprints']
        x['candidate']['files']['unlisted.py']='c'*40
        after=source_identities(**x)['sourceFingerprints']
        self.assertTrue(all(before[k]!=after[k] for k in STAGES))

    def test_observation_produces_distinct_keys_not_admission(self):
        result=self.observe()
        self.assertEqual(len(set(result['componentFingerprints'].values())),6)
        self.assertFalse(result['componentReuseAdmitted'])
        self.assertFalse(result['runtimeToolchainQualified'])

    def test_tool_drift_invalidates(self):
        before=self.observe()['componentFingerprints'];self.tools['rustc']='c'*64
        after=self.observe()['componentFingerprints']
        self.assertTrue(all(before[k]!=after[k] for k in STAGES))

    def test_host_drift_invalidates(self):
        before=self.observe()['componentFingerprints'];self.host['image']='other'
        after=self.observe()['componentFingerprints']
        self.assertTrue(all(before[k]!=after[k] for k in STAGES))

    def test_missing_tool_refused(self):
        del self.tools['rc']
        with self.assertRaisesRegex(ValueError,'BIND_TOOL_SCOPE'):self.observe()

    def test_non_windows_evidence_refused(self):
        self.host['os']='Linux'
        with self.assertRaisesRegex(ValueError,'BIND_HOST_SCOPE'):self.observe()

if __name__=='__main__':unittest.main(verbosity=2)
