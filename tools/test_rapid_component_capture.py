import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from rapid_component_capture import ComponentCapture, STAGES


class ComponentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.work = self.root / 'binding'
        self.work.mkdir()
        self.events = []
        self.capture = ComponentCapture(self.root, self.work, 'a' * 64, self.events.append)

    def file(self, stage, value=b'payload'):
        p = self.root / stage
        p.write_bytes(value)
        return p

    def all(self):
        for stage in STAGES:
            p = self.file(stage)
            self.capture.capture(stage, {p: {'bytes': 7, 'sha256': hashlib.sha256(b'payload').hexdigest()}})

    def test_all_components_and_receipts(self):
        self.all()
        self.assertTrue(self.capture.verify())
        self.assertEqual(self.events, list(STAGES))
        self.assertTrue(all(not r['reuseAdmitted'] for r in self.capture.receipts.values()))

    def test_wrong_order(self):
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_ORDER'):
            self.capture.capture('engine', {self.file('engine'): None})

    def test_expected_hash_drift(self):
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_EXPECTED_DRIFT'):
            self.capture.capture('frontend', {self.file('frontend'): {'bytes': 7, 'sha256': '0' * 64}})
        self.assertEqual(self.events, [])

    def test_output_drift(self):
        self.all()
        (self.root / 'engine').write_bytes(b'changed')
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_OUTPUT_DRIFT'):
            self.capture.verify()

    def test_receipt_drift(self):
        self.all()
        (self.work / 'component-engine.json').write_bytes(b'{}')
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_RECEIPT_DRIFT'):
            self.capture.verify()

    def test_incomplete(self):
        with self.assertRaisesRegex(RuntimeError, 'COMPONENTS_INCOMPLETE'):
            self.capture.verify()

    def test_hardlink_refusal(self):
        original = self.file('original')
        link = self.root / 'frontend'
        os.link(original, link)
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_FILE_SCOPE'):
            self.capture.capture('frontend', {link: None})

    def test_symlink_refusal(self):
        original = self.file('original')
        link = self.root / 'frontend'
        link.symlink_to(original)
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_ALIAS'):
            self.capture.capture('frontend', {link: None})

    def test_outside_scope(self):
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_PATH_SCOPE'):
            self.capture.capture('frontend', {self.root.parent / 'outside': None})

    def test_interrupted_record_not_overwritten(self):
        def fail(stage):
            raise RuntimeError('journal refused')
        self.capture.record = fail
        p = self.file('frontend')
        with self.assertRaisesRegex(RuntimeError, 'journal refused'):
            self.capture.capture('frontend', {p: None})
        with self.assertRaises(FileExistsError):
            self.capture.capture('frontend', {p: None})


if __name__ == '__main__':
    unittest.main(verbosity=2)
