import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from rapid_owned_cargo import BUILD, TEST, TARGET, command_kind, output_path, pe_proof, build_scratch_stamp

class CargoProofTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve(); self.release=self.root/TARGET/'release'; (self.release/'deps').mkdir(parents=True)
        self.exe=self.release/'pilotodin-desktop.exe'; self.testexe=self.release/'deps/pilotodin_desktop-a1b2.exe'
        data=bytearray(1024);data[:2]=b'MZ';struct.pack_into('<I',data,60,128);data[128:134]=b'PE\0\0\x64\x86'
        for p in (self.exe,self.testexe):p.write_bytes(data)
    def record(self, path=None, test=False, success=True, name=None):
        return '\n'.join(map(json.dumps,[{'reason':'compiler-artifact','target':{'name':name or ('pilotodin_desktop' if test else 'pilotodin-desktop')},'profile':{'test':test},'executable':str(path or (self.testexe if test else self.exe))},{'reason':'build-finished','success':success}]))
    def digest(self,p):
        return {'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    def test_command_exact(self):
        self.assertEqual(command_kind(BUILD),'build'); self.assertEqual(command_kind(TEST),'test')
        for args in (BUILD+('--all',),TEST[:-1],('run',),('build',)):
            with self.assertRaisesRegex(RuntimeError,'CARGO_COMMAND_SCOPE'):command_kind(args)
    def test_actual_shape_build(self):self.assertEqual(output_path(self.record(),self.root,'build'),self.exe)
    def test_actual_shape_test(self):self.assertEqual(output_path(self.record(test=True),self.root,'test'),self.testexe)
    def test_terminal_failure_refused(self):
        for log in (self.record(success=False),self.record().splitlines()[0],self.record()+'\n'+json.dumps({'reason':'build-finished','success':True})):
            with self.assertRaisesRegex(RuntimeError,'CARGO_BUILD_FINISHED'):output_path(log,self.root,'build')
    def test_duplicate_executable_refused(self):
        log=self.record();self.assertRaisesRegex(RuntimeError,'CARGO_EXECUTABLE_COUNT',output_path,log.splitlines()[0]+'\n'+log,self.root,'build')
    def test_wrong_target_refused(self):self.assertRaisesRegex(RuntimeError,'CARGO_EXECUTABLE_COUNT',output_path,self.record(name='other'),self.root,'build')
    def test_wrong_path_refused(self):self.assertRaisesRegex(RuntimeError,'CARGO_BUILD_OUTPUT',output_path,self.record(path=self.testexe),self.root,'build')
    def test_test_output_scope(self):self.assertRaisesRegex(RuntimeError,'CARGO_TEST_OUTPUT',output_path,self.record(path=self.exe,test=True),self.root,'test')
    def test_nested_test_output(self):
        nested=self.release/'build'/'pilotodin-desktop'/'a1b2'/'out'/self.testexe.name
        nested.parent.mkdir(parents=True);nested.write_bytes(self.testexe.read_bytes())
        self.assertEqual(output_path(self.record(path=nested,test=True),self.root,'test'),nested)
        self.assertEqual(pe_proof(nested,self.root,None,self.digest)['selected'],nested.relative_to(self.root).as_posix())
    def test_test_outside_target_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            foreign=Path(temp).resolve()/self.testexe.name;foreign.write_bytes(self.testexe.read_bytes())
            with self.assertRaisesRegex(RuntimeError,'CARGO_TEST_OUTPUT'):
                output_path(self.record(path=foreign,test=True),self.root,'test')
    def test_test_directory_refused(self):
        directory=self.release/'pilotodin_desktop-abcdef.exe';directory.mkdir()
        with self.assertRaisesRegex(RuntimeError,'CARGO_TEST_OUTPUT'):
            output_path(self.record(path=directory,test=True),self.root,'test')
    def test_test_unhashed_name_refused(self):
        wrong=self.release/'pilotodin_desktop.exe';wrong.write_bytes(self.testexe.read_bytes())
        with self.assertRaisesRegex(RuntimeError,'CARGO_TEST_OUTPUT'):
            output_path(self.record(path=wrong,test=True),self.root,'test')
    def test_pe(self):self.assertEqual(pe_proof(self.exe,self.root,None,self.digest)['identity'],self.digest(self.exe))
    def test_pe_bad_machine(self):
        data=bytearray(self.exe.read_bytes());data[132:134]=b'\x4c\x01';self.exe.write_bytes(data)
        self.assertRaisesRegex(RuntimeError,'CARGO_PE_X64',pe_proof,self.exe,self.root,None,self.digest)
    def test_pe_internal_hardlink(self):
        link=self.release/'deps/pilotodin-desktop-alias.exe';os.link(self.exe,link)
        self.assertEqual(len(pe_proof(self.exe,self.root,lambda *args:[self.exe,link],self.digest)['aliases']),2)
    def test_pe_foreign_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            link=Path(tmp)/'foreign.exe';os.link(self.exe,link)
            self.assertRaisesRegex(RuntimeError,'CARGO_PE_ALIASES',pe_proof,self.exe,self.root,lambda *args:[self.exe,link],self.digest)
    def test_scratch_exclusive_callback_and_drift(self):
        seen=[];first=build_scratch_stamp(self.root,seen.append);self.assertEqual(set(seen),{self.exe,self.testexe});self.assertEqual(first,build_scratch_stamp(self.root))
        self.exe.write_bytes(self.exe.read_bytes()+b'x');self.assertNotEqual(first,build_scratch_stamp(self.root))
    def test_scratch_link_refused(self):
        (self.release/'alias').symlink_to(self.exe)
        self.assertRaisesRegex(RuntimeError,'CARGO_SCRATCH_ALIAS',build_scratch_stamp,self.root)
    def test_scratch_exclusive_failure_propagates(self):
        def refuse(p):raise RuntimeError('EXCLUSIVE_REFUSED')
        self.assertRaisesRegex(RuntimeError,'EXCLUSIVE_REFUSED',build_scratch_stamp,self.root,refuse)

if __name__=='__main__':unittest.main(verbosity=2)
