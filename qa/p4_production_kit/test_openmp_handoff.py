import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import engine_handoff as handoff
import engine_openmp_selection as selection

FONT = {'state':'NOT_APPROVED_LEGACY_ENGINE_ONLY','include_font_resources':False,'sidecar_pdf_unicode':'DISABLED','release_approval':'NOT_GRANTED'}
ANCHOR = "print('PILOT_SYSTEM_RUNTIME_REMOVED', len(_pilot_system_runtime_removed), flush=True)\n"

class HandoffTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name).resolve()
        self.calls=[]
        self.preflight=selection.MARKER
        self.build_marker=selection.MARKER
        self.stub=types.ModuleType('engine_system_runtime')
        self.stub.rewrite_spec=lambda content, helper: content+ANCHOR
        self.context=patch.dict(sys.modules, {'engine_system_runtime':self.stub})
        self.context.start()
        self.addCleanup(self.context.stop)
    def run_stub(self, args, *, cwd, seconds, native=False):
        self.calls.append((args, native))
        if len(args)>4 and args[3]=='-c' and 'm[\'identity\']' in args[4]:
            return self.preflight
        if len(args)>4 and args[3]=='-c' and 'makespec' in args[4]:
            (self.work/'pilotodin-engine.spec').write_text('# generated test spec\n', encoding='utf-8')
            return ''
        if native:
            return 'PILOT_SYSTEM_RUNTIME_REMOVED 44\n'+self.build_marker
        raise AssertionError(args)
    def invoke(self, flag=False):
        return handoff.freeze_private_system_runtime(Path('python.exe'), self.work, self.work, FONT, self.run_stub, locked_openmp=flag)
    def test_default_preserves_existing_path(self):
        self.assertEqual(self.invoke(),44)
        self.assertEqual(len(self.calls),2)
        self.assertNotIn('_pilot_openmp', (self.work/'pilotodin-engine.spec').read_text())
    def test_opt_in_preflight_and_spec(self):
        self.assertEqual(self.invoke(True),44)
        self.assertEqual(len(self.calls),3)
        self.assertFalse(self.calls[0][1]);self.assertTrue(self.calls[-1][1])
        spec=(self.work/'pilotodin-engine.spec').read_text()
        self.assertIn("a.binaries = _pilot_openmp['select_installed'](a.binaries)", spec)
        self.assertEqual(spec.count(ANCHOR),1)
        self.assertEqual((self.work/'pilotodin-engine-original.spec').read_text(),'# generated test spec\n')
        compile(spec,'<fixture>','exec')
    def test_missing_preflight_stops_before_generation(self):
        self.preflight='missing'
        with self.assertRaisesRegex(ValueError,'LOCKED_OPENMP_PREFLIGHT'):self.invoke(True)
        self.assertEqual(len(self.calls),1)
        self.assertFalse((self.work/'pilotodin-engine.spec').exists())
    def test_missing_spec_marker_stops_before_native(self):
        self.stub.rewrite_spec=lambda content, helper: content
        with self.assertRaisesRegex(ValueError,'LOCKED_OPENMP_SPEC_ANCHOR'):self.invoke(True)
        self.assertEqual(len(self.calls),2)
        self.assertFalse(any(native for _,native in self.calls))
    def test_missing_build_witness_refuses(self):
        self.build_marker='missing'
        with self.assertRaisesRegex(ValueError,'LOCKED_OPENMP_SPEC_WITNESS'):self.invoke(True)
    def test_private_scope_guard(self):
        with self.assertRaisesRegex(ValueError,'LOCKED_OPENMP_PRIVATE_ONLY'):
            handoff.consume(*([None]*11),private_locked_openmp=True)

if __name__=='__main__': unittest.main(verbosity=2)
