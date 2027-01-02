import hashlib
import os
import tempfile
import unittest
from unittest import mock
from pathlib import Path
from rapid_component_capture import (ComponentCapture, STAGES, RETAINED_STAGES, stamp,
                                     _windows_identity, _windows_path_identity)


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

    @unittest.skipUnless(os.name == 'nt', 'native Windows file identity')
    def test_windows_independent_path_identity(self):
        import msvcrt
        p = self.file('frontend')
        other = self.file('other')
        with p.open('rb') as stream:
            descriptor = _windows_identity(msvcrt.get_osfhandle(stream.fileno()))
            self.assertEqual(descriptor, _windows_path_identity(p))
            self.assertNotEqual(descriptor[:2], _windows_path_identity(other)[:2])
        self.assertEqual(stamp(self.root, p)['sha256'], hashlib.sha256(b'payload').hexdigest())

    @unittest.skipUnless(os.name == 'nt', 'native Windows file identity')
    def test_windows_wrong_native_identity_refused(self):
        p = self.file('frontend')
        other = self.file('other')
        with mock.patch('rapid_component_capture._windows_path_identity', return_value=_windows_path_identity(other)):
            with self.assertRaisesRegex(RuntimeError, 'COMPONENT_OPEN_DRIFT'):
                stamp(self.root, p)

    @unittest.skipUnless(os.name == 'nt', 'native Windows file identity')
    def test_windows_post_read_path_identity_drift_refused(self):
        p = self.file('frontend')
        other = self.file('other')
        with mock.patch('rapid_component_capture._windows_path_identity',
                        side_effect=[_windows_path_identity(p), _windows_path_identity(other)]):
            with self.assertRaisesRegex(RuntimeError, 'COMPONENT_PATH_DRIFT'):
                stamp(self.root, p)

    def test_read_metadata_drift_refused(self):
        p = self.file('frontend')
        original = hashlib.file_digest
        def mutate(stream, name):
            result = original(stream, name)
            with p.open('ab') as writer:
                writer.write(b'changed')
            return result
        with mock.patch('rapid_component_capture.hashlib.file_digest', side_effect=mutate):
            with self.assertRaisesRegex(RuntimeError, 'COMPONENT_READ_DRIFT'):
                stamp(self.root, p)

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

    def test_selective_consumer_reobserves_producer_files_before_recording_restore(self):
        work = self.root / 'consumer'
        work.mkdir()
        evidence = {'scope': 'OBSERVED_INPUT_EVIDENCE_ONLY', 'runtimeToolchainQualified': False,
                    'componentReuseAdmitted': False, 'componentFingerprints':
                    {k: 'a' * 64 for k in (*STAGES, 'kit', 'qa')}}
        producer = ComponentCapture(self.root, self.work, 'a' * 64, self.events.append,
                                    require_observed=True, local_projection='producer')
        consumer = ComponentCapture(self.root, work, 'a' * 64, self.events.append,
                                    require_observed=True, local_projection='consumer')
        for capture in (producer, consumer):
            capture.bind_observed(evidence)
        for stage in RETAINED_STAGES:
            producer.capture(stage, {self.file(stage): None})
        self.assertTrue(producer.verify())
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_FRESH_BUILD_REFUSED'):
            consumer.capture('engine', {self.root / 'engine': None})
        for stage in RETAINED_STAGES[:2]:
            manifest = stamp(self.root, self.work / ('component-' + stage + '.json'))
            consumer.restore(stage, self.work, manifest)
        (self.root / 'resources').write_bytes(b'corrupt')
        manifest = stamp(self.root, self.work / 'component-resources.json')
        with self.assertRaisesRegex(RuntimeError, 'COMPONENT_OUTPUT_DRIFT'):
            consumer.restore('resources', self.work, manifest)
        self.assertFalse((work / 'component-resources.json').exists())
        self.assertEqual(self.events[-2:], ['restore-engine', 'restore-runtime'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
