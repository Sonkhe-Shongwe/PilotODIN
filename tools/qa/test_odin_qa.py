"""Controller regression tests: real temporary Git worktree, no PilotODIN product."""
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

MODULE = Path(__file__).resolve().with_name('odin_qa.py')
if not MODULE.exists():
    MODULE = Path(__file__).resolve().parents[1] / 'odin_qa.py'
spec = importlib.util.spec_from_file_location('odin_qa', MODULE)
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.repo = base / 'controller'
        self.repo.mkdir()
        self.root = base / 'sandbox'
        self.git('init', '-q')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'user.name', 'QA fixture')
        self.git('remote', 'add', 'origin', 'https://github.com/sonkhe-shongwe/pilotodin')
        (self.repo / 'tests').mkdir()
        (self.repo / 'tests' / 'sample.py').write_text('def test_sample():\n    assert True\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture')
        head = self.git('rev-parse', 'HEAD').strip()
        self.patcher = patch.multiple(qa, CONTROL=self.repo, BASELINE=head,
                                     SUITES={'sample': ('tests/sample.py',)})
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True)

    def test_reusable_worktree_preserves_edits(self):
        qa.controller_check()
        qa.initialise(self.root)
        source = qa.source_check(self.root)
        target = source / 'tests/sample.py'
        target.write_text('changed\n')
        qa.initialise(self.root)
        self.assertEqual(target.read_text(), 'changed\n')
        self.assertTrue(qa.source_stamp(source)['dirty'])
        self.assertFalse(qa.source_stamp(self.repo)['dirty'])

    def test_incomplete_allocation_refuses_without_overwrite(self):
        self.root.mkdir()
        (self.root / 'keep').write_text('original')
        with self.assertRaises(OSError):
            qa.initialise(self.root)
        self.assertEqual((self.root / 'keep').read_text(), 'original')

    def test_run_fail_correct_retest_and_preserve_both_results(self):
        qa.initialise(self.root)
        source = qa.source_check(self.root)
        target = source / 'tests/sample.py'
        target.write_text('def test_sample():\n    assert False\n')
        # Windows-only dependency, RAM and advisory lock are replaced for this
        # Linux controller test. The Git worktree, pytest and receipts are real.
        with patch.object(qa, 'run_lock', lambda root: contextlib.nullcontext()), \
             patch.object(qa, 'interpreter_check', return_value='fixture-lock'), \
             patch.object(qa, 'available_memory_mib', return_value=2048):
            self.assertEqual(qa.run_test(self.root, 'sample'), 1)
            first, fail = qa.latest(self.root, failure=True)
            self.assertEqual(fail['status'], 'FAIL')
            self.assertTrue((first / 'junit.xml').exists())
            target.write_text('def test_sample():\n    assert True\n')
            self.assertEqual(qa.run_test(self.root, 'sample'), 0)
            second, passed = qa.latest(self.root)
            self.assertNotEqual(first, second)
            self.assertEqual(passed['status'], 'PASS')
            self.assertEqual(qa.find_run(self.root, first.name)[1]['status'], 'FAIL')
            self.assertNotEqual(fail['source']['tracked_diff_sha256'], passed['source']['tracked_diff_sha256'])
            self.assertEqual(qa.latest(self.root, failure=True)[0], first)
            self.assertTrue((first / 'test.log').exists() and (second / 'test.log').exists())

    def test_wrong_origin_refused(self):
        self.git('remote', 'set-url', 'origin', 'https://example.invalid/not-pilotodin')
        with self.assertRaisesRegex(RuntimeError, 'origin'):
            qa.controller_check()

    def test_invalid_run_id_refused(self):
        with self.assertRaisesRegex(RuntimeError, 'identifier'):
            qa.find_run(self.root, '../owner-data')

    def test_junit_hostname_does_not_spawn_windows_metadata_child(self):
        import xml.etree.ElementTree as ET
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            probe = root / 'test_probe.py'
            probe.write_text(
                "import subprocess, socket, pytest\n"
                "def test_guard():\n"
                "    with pytest.raises(RuntimeError, match='QA child execution refused'):\n"
                "        subprocess.Popen(['never-execute'])\n"
                "    with pytest.raises(RuntimeError, match='QA external DNS refused'):\n"
                "        socket.getaddrinfo('example.invalid', 80)\n", encoding='utf-8')
            # Simulate Windows platform.node falling back to a shell.
            prefix = ("import platform, subprocess\n"
                      "platform.node = lambda: subprocess.check_output(['never-execute'])\n")
            report = root / 'junit.xml'
            proc = subprocess.run(
                [os.sys.executable, '-I', '-B', '-c', prefix + qa.CHILD, '-q',
                 '-p', 'no:cacheprovider', '--junitxml', str(report), str(probe)],
                cwd=root, env={**os.environ, 'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1'},
                capture_output=True, timeout=60)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            suite = ET.parse(report).find('testsuite')
            self.assertEqual(suite.get('hostname'), 'pilotodin-synthetic-qa')
            self.assertEqual(suite.get('tests'), '1')
            self.assertEqual(suite.get('failures'), '0')

    def test_guard_refuses_external_socket(self):
        child = qa.CHILD.split('sys.path.insert', 1)[0] + '\nimport socket\nsocket.getaddrinfo("example.invalid", 80)\n'
        proc = subprocess.run([os.sys.executable, '-I', '-B', '-c', child], capture_output=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(b'QA external DNS refused', proc.stderr)


if __name__ == '__main__':
    unittest.main()
