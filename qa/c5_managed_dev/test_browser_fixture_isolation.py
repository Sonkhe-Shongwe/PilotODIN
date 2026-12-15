"""Generated fixtures only; no product, browser, live sockets or acquisition."""
from contextlib import closing
import errno
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from .functional_regression import isolate_p4_home


@unittest.skipUnless(os.name == 'posix', 'Linux fixture boundary only')
class BrowserFixtureIsolationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.runner = Path(temp.name).resolve()
        self.scratch = self.runner / 'pilotodin-c5-generated'
        self.scratch.mkdir(mode=0o700)
        self.home = self.runner / 'pilotodin-p1-real-http-123'
        self.home.mkdir()
        self.db = self.home / 'pilotodin.sqlite3'
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('CREATE TABLE projects (id TEXT)')
            conn.executemany('INSERT INTO projects VALUES (?)', [('p1-a',), ('p1-b',)])
        (self.home / 'original.csv').write_bytes(b'id,value\n1,2\n')
        self.env = dict(CI='true', GITHUB_ACTIONS='true', GITHUB_RUN_ATTEMPT='1',
                        GITHUB_RUN_ID='123', RUNNER_TEMP=str(self.runner),
                        P1_REAL_HTTP_E2E='1', PILOTODIN_HOME=str(self.home))
        environment = patch.dict(os.environ, self.env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        listener = patch('qa.c5_managed_dev.functional_regression.socket.socket')
        self.listener = listener.start()
        self.addCleanup(listener.stop)
        self.probe = self.listener.return_value.__enter__.return_value
        self.probe.connect_ex.return_value = errno.ECONNREFUSED
        self.retained = self.scratch / 'p1-browser-home'

    def isolate(self):
        isolate_p4_home(self.env, self.scratch)

    def refusal(self, reason):
        with self.assertRaisesRegex((ValueError, OSError), reason):
            self.isolate()

    def test_preserves_p1_and_reopens_fresh_p4(self):
        before = self.db.read_bytes()
        with closing(sqlite3.connect(self.db)) as restarted:
            self.assertEqual(restarted.execute('SELECT count(*) FROM projects').fetchone()[0], 2)
        self.isolate()
        self.assertFalse(self.home.exists())
        self.assertEqual((self.retained / self.db.name).read_bytes(), before)
        self.assertEqual((self.retained / 'original.csv').read_bytes(), b'id,value\n1,2\n')
        self.home.mkdir()
        with closing(sqlite3.connect(self.db)) as fresh, fresh:
            fresh.execute('CREATE TABLE projects (id TEXT)')
            self.assertEqual(fresh.execute('SELECT count(*) FROM projects').fetchone()[0], 0)
        self.assertEqual([c.args[0] for c in self.probe.connect_ex.call_args_list],
                         [('127.0.0.1', 8000), ('127.0.0.1', 5178)])

    def test_refuses_other_home(self):
        self.env['PILOTODIN_HOME'] = str(self.runner / 'owner-data')
        self.refusal('BROWSER_HOME_SCOPE')
        self.assertTrue(self.db.exists())

    def test_refuses_wrong_run(self):
        self.env['GITHUB_RUN_ID'] = '124'
        self.refusal('BROWSER_ISOLATION_SCOPE')
        self.assertTrue(self.db.exists())

    def test_refuses_non_ci(self):
        self.env['GITHUB_ACTIONS'] = 'false'
        self.refusal('BROWSER_ISOLATION_SCOPE')
        self.assertTrue(self.db.exists())

    def test_refuses_wrong_attempt(self):
        self.env['GITHUB_RUN_ATTEMPT'] = '2'
        self.refusal('BROWSER_ISOLATION_SCOPE')
        self.assertTrue(self.db.exists())

    def test_refuses_missing_source(self):
        self.home.rename(self.runner / 'saved')
        with self.assertRaises(FileNotFoundError):
            self.isolate()
        self.assertFalse(self.retained.exists())

    def test_refuses_scratch_outside_runner(self):
        with tempfile.TemporaryDirectory() as outside:
            with self.assertRaisesRegex(ValueError, 'OWNED_PATH'):
                isolate_p4_home(self.env, Path(outside))
        self.assertTrue(self.db.exists())

    def test_refuses_source_link(self):
        outside = self.runner / 'other'
        self.home.rename(outside)
        self.home.symlink_to(outside, target_is_directory=True)
        self.refusal('LINKED_PATH|OWNED_PATH')
        self.assertTrue((outside / self.db.name).exists())

    def test_refuses_destination_link(self):
        self.retained.symlink_to(self.runner / 'absent', target_is_directory=True)
        self.refusal('LINKED_PATH|OWNED_PATH')
        self.assertTrue(self.db.exists())

    def test_refuses_existing_destination(self):
        self.retained.mkdir()
        self.refusal('BROWSER_RETAINED_HOME_EXISTS')
        self.assertTrue(self.db.exists())

    def test_refuses_nonprivate_scratch(self):
        self.scratch.chmod(0o755)
        self.refusal('BROWSER_HOME_IDENTITY')
        self.assertTrue(self.db.exists())

    def test_refuses_listener_or_uncertain_probe(self):
        for result in (0, errno.ETIMEDOUT, errno.EACCES):
            with self.subTest(result=result):
                self.probe.connect_ex.side_effect = [errno.ECONNREFUSED, result]
                self.refusal('BROWSER_LISTENER_NOT_CONFIRMED_CLOSED')
                self.assertTrue(self.db.exists())
                self.assertFalse(self.retained.exists())

    def test_refuses_repeat(self):
        self.isolate()
        self.home.mkdir()
        self.refusal('BROWSER_RETAINED_HOME_EXISTS')
        self.assertTrue(self.home.is_dir())
        self.assertTrue((self.retained / self.db.name).exists())


if __name__ == '__main__':
    unittest.main()
