import hashlib
from pathlib import Path
import tempfile
import time
import unittest
from wsl_transfer_core import recover, Refusal, write_once


class Recovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.journal = self.root / 'journal'
        self.journal.mkdir()
        self.dest = self.root / 'demo.deb'
        self.row = {'package': 'demo', 'filename': 'pool/main/d/demo/demo.deb', 'bytes': 4,
                    'sha256': hashlib.sha256(b'abcd').hexdigest()}
        self.calls = 0

    def tearDown(self):
        self.tmp.cleanup()

    def run_case(self, outcomes):
        def fake(url, part, size, seconds):
            self.calls += 1
            code, data = outcomes.pop(0)
            part.write_bytes(data)
            return code
        return recover(self.row, self.dest, self.journal, time.monotonic()+120, fake)

    def test_success(self):
        self.assertEqual(self.run_case([(0,b'abcd')]), 'DOWNLOADED')
        self.assertEqual(self.dest.read_bytes(), b'abcd')

    def test_reuse(self):
        self.dest.write_bytes(b'abcd')
        self.assertEqual(self.run_case([]), 'REUSED')
        self.assertEqual(self.calls, 0)

    def test_existing_mismatch(self):
        self.dest.write_bytes(b'xxxx')
        with self.assertRaisesRegex(Refusal,'EXISTING_BODY_MISMATCH'):
            self.run_case([])
        self.assertEqual(self.calls,0)

    def test_transient(self):
        self.assertEqual(self.run_case([(18,b'a'),(0,b'abcd')]),'DOWNLOADED')
        self.assertEqual(self.calls,2)
        self.assertEqual((self.journal/'demo.1.partial').read_bytes(),b'a')

    def test_exhausted(self):
        with self.assertRaisesRegex(Refusal,'RETRY_EXHAUSTED'):
            self.run_case([(18,b'a'),(28,b'ab')])
        with self.assertRaisesRegex(Refusal,'RETRY_EXHAUSTED'):
            self.run_case([])
        self.assertEqual(self.calls,2)

    def test_integrity(self):
        with self.assertRaisesRegex(Refusal,'BODY_INTEGRITY'):
            self.run_case([(0,b'xxxx')])
        self.assertEqual(self.calls,1)

    def test_http(self):
        with self.assertRaisesRegex(Refusal,'TRANSFER_NOT_RETRYABLE'):
            self.run_case([(22,b'')])
        self.assertEqual(self.calls,1)

    def test_interrupted(self):
        write_once(self.journal/'demo.1.start.json',{'package':'demo','attempt':1,'sha256':self.row['sha256']})
        (self.journal/'demo.1.partial').write_bytes(b'a')
        with self.assertRaisesRegex(Refusal,'UNKNOWN_TRANSFER_NO_REPLAY'):
            self.run_case([])
        self.assertEqual(self.calls,0)

    def test_resume_known(self):
        write_once(self.journal/'demo.1.start.json',{'package':'demo','attempt':1,'sha256':self.row['sha256']})
        (self.journal/'demo.1.partial').write_bytes(b'a')
        write_once(self.journal/'demo.1.result.json',{'code':18,'bytes':1})
        self.assertEqual(self.run_case([(0,b'abcd')]),'DOWNLOADED')
        self.assertEqual(self.calls,1)

    def test_recover_completed(self):
        write_once(self.journal/'demo.1.start.json',{'package':'demo','attempt':1,'sha256':self.row['sha256']})
        (self.journal/'demo.1.partial').write_bytes(b'abcd')
        write_once(self.journal/'demo.1.result.json',{'code':0,'bytes':4})
        self.assertEqual(self.run_case([]),'RECOVERED')
        self.assertEqual(self.calls,0)

    def test_escape(self):
        self.row['filename']='pool/main/../demo.deb'
        with self.assertRaisesRegex(Refusal,'PACKAGE_PATH'):
            self.run_case([])
        self.assertEqual(self.calls,0)

    def test_symlink(self):
        self.dest.symlink_to(self.root/'missing')
        with self.assertRaisesRegex(Refusal,'FILE_IDENTITY'):
            self.run_case([])
        self.assertEqual(self.calls,0)


if __name__ == '__main__':
    unittest.main()
