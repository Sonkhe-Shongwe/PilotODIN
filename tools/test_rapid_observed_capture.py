import tempfile
import unittest
from pathlib import Path
from rapid_component_capture import ComponentCapture, STAGES
from rapid_component_inputs import bind_observed_inputs, source_identities
from test_rapid_component_inputs import fixture


class ObservedCaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.work = self.root / 'binding'
        self.work.mkdir()
        self.events = []
        self.capture = ComponentCapture(self.root, self.work, 'b'*64, self.events.append, require_observed=True)
        self.source = source_identities(**fixture())
        self.tools = {k: 'a'*64 for k in ('git','node','python','pwsh','cargo','rustc','linker','cl','rc')}
        self.host = {'os':'Windows','arch':'X64','image':'fixture','pythonVersion':'3.11.9'}
        self.evidence = self.observe()

    def observe(self):
        return bind_observed_inputs(self.source, self.tools, self.host, 'b'*64)

    def file(self, name):
        p = self.root / name
        p.write_bytes(b'payload')
        return p

    def test_distinct_bound_handoffs(self):
        self.capture.bind_observed(self.evidence)
        for stage in STAGES:
            receipt = self.capture.capture(stage, {self.file(stage): None})
            self.assertEqual(receipt['inputBinding'], self.evidence['componentFingerprints'][stage])
        self.assertTrue(self.capture.verify())
        self.assertTrue(self.capture.verify_observed(self.evidence))
        self.assertEqual(self.events, ['inputs', *STAGES])

    def test_missing_binding_stops_capture(self):
        with self.assertRaisesRegex(RuntimeError,'COMPONENT_INPUTS_UNVERIFIED'):
            self.capture.capture('frontend', {self.file('frontend'): None})

    def test_rebind_refused(self):
        self.capture.bind_observed(self.evidence)
        with self.assertRaisesRegex(RuntimeError,'COMPONENT_INPUT_ORDER'):
            self.capture.bind_observed(self.evidence)

    def test_at_use_tool_drift(self):
        self.capture.bind_observed(self.evidence)
        self.tools['rustc']='c'*64
        with self.assertRaisesRegex(RuntimeError,'COMPONENT_INPUT_DRIFT'):
            self.capture.verify_observed(self.observe())

    def test_receipt_drift(self):
        self.capture.bind_observed(self.evidence)
        (self.work/'component-inputs.json').write_bytes(b'{}')
        with self.assertRaisesRegex(RuntimeError,'COMPONENT_INPUT_DRIFT'):
            self.capture.verify_observed(self.evidence)

    def test_interrupted_input_record_not_overwritten(self):
        def fail(stage):
            raise RuntimeError('journal refused')
        self.capture.record = fail
        with self.assertRaisesRegex(RuntimeError,'journal refused'):
            self.capture.bind_observed(self.evidence)
        with self.assertRaises(FileExistsError):
            self.capture.bind_observed(self.evidence)

if __name__=='__main__':unittest.main(verbosity=2)
