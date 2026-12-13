"""Focused independent settlement controls, real Windows file handles."""
import ctypes
import os
from pathlib import Path
import tempfile
import shutil
import unittest
from rapid_native_settlement import checked_process_rows,reject_survivors,inventory,exclusive_digest,job_witness

class SettlementTests(unittest.TestCase):
    def test_live_managed_process_inventory(self):
        from rapid_native_settlement import process_snapshot
        pwsh=Path(shutil.which('pwsh')).resolve(strict=True)
        with tempfile.TemporaryDirectory() as td:
            rows=process_snapshot(pwsh,dict(os.environ),Path(td).resolve())
            self.assertIn(os.getpid(),rows)
            self.assertGreater(len(rows),0)
    def test_container_complete_inventory(self):
        from rapid_native_settlement import container_rows,container_settled
        self.assertEqual(container_rows(b''),{})
        rows=container_rows(('a'*64+'|existing\n').encode())
        self.assertTrue(container_settled(rows,rows,'pilotodin-m01-build-123'))
    def test_container_invalid_inventory(self):
        from rapid_native_settlement import container_rows
        for body in (b'bad|name',('a'*64+'|x\n'+'a'*64+'|y').encode(),
                     ('a'*64+'|x\n'+'b'*64+'|x').encode()):
            with self.assertRaisesRegex(RuntimeError,'RUNTIME_CONTAINER_INVENTORY_SCHEMA'):
                container_rows(body)
    def test_container_owned_survivor_refused(self):
        from rapid_native_settlement import container_settled
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_OWNED_CONTAINER_REMAINS'):
            container_settled({}, {'a'*64:'pilotodin-m01-build-123'},'pilotodin-m01-build-123')
    def test_container_foreign_inventory_drift_refused(self):
        from rapid_native_settlement import container_settled
        for before,after in (({}, {'a'*64:'foreign'}),({'a'*64:'foreign'},{})):
            with self.assertRaisesRegex(RuntimeError,'RUNTIME_CONTAINER_INVENTORY_DRIFT'):
                container_settled(before,after,'pilotodin-m01-build-123')
    def stage_samples(self, rows):
        from rapid_native_settlement import await_stage_settlement
        tick=[0]
        calls=[0]
        def sample():
            i=calls[0];calls[0]+=1
            return rows[min(i,len(rows)-1)]
        def pause(seconds):tick[0]+=seconds
        return await_stage_settlement({1:('1','base.exe')},sample,clock=lambda:tick[0],pause=pause)
    def test_stage_transient_natural_exit(self):
        base={1:('1','base.exe')};extra={**base,2:('2','transient.exe')}
        self.assertEqual(self.stage_samples([extra,base,base]),
                         {'samples':3,'cleanSamples':2,'transientIdentities':1,'survivors':0})
    def test_stage_two_consecutive_clean_required(self):
        base={1:('1','base.exe')};extra={**base,2:('2','transient.exe')}
        self.assertEqual(self.stage_samples([base,extra,base,base])['samples'],4)
    def test_stage_persistent_survivor_refused(self):
        for name in ('unknown.exe','vctip.exe'):
            with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_STAGE_NATURAL_DRAIN_TIMEOUT'):
                self.stage_samples([{1:('1','base.exe'),2:('2',name)}])
    def test_stage_recycled_identity_refused(self):
        with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_STAGE_NATURAL_DRAIN_TIMEOUT'):
            self.stage_samples([{1:('2','base.exe')}])
    def test_identity_and_exclusions(self):
        rows=[{'pid':0,'birth':'','name':'Idle'},{'pid':4,'birth':'','name':'System'},
              {'pid':18,'birth':'2','name':'pwsh.exe'},{'pid':21,'birth':'3','name':'service.exe'}]
        self.assertEqual(checked_process_rows(rows,18),{21:('3','service.exe')})
    def test_new_process_refused(self):
        with self.assertRaisesRegex(RuntimeError,'NEW_SURVIVING_PROCESS'):
            reject_survivors({10:('1','service.exe')},{10:('1','service.exe'),11:('2','other.exe')})
    def test_recycled_pid_refused(self):
        with self.assertRaisesRegex(RuntimeError,'NEW_SURVIVING_PROCESS'):
            reject_survivors({10:('1','service.exe')},{10:('2','service.exe')})
    def test_preexisting_compiler_or_native_role_refused(self):
        for name in ('vctip.exe','pilotodin-engine.exe','pilotodin-desktop.exe','pilotodin-inference.exe'):
            with self.assertRaisesRegex(RuntimeError,'ACTIVE_PRODUCT_OR_BUILD_ROLE'):
                reject_survivors({10:('1',name)},{10:('1',name)})
    def test_known_process_exit_allowed(self):
        self.assertTrue(reject_survivors({10:('1','service.exe'),11:('2','other.exe')},{10:('1','service.exe')}))
    def test_missing_birth_refused(self):
        with self.assertRaisesRegex(RuntimeError,'PROCESS_IDENTITY'):
            checked_process_rows([{'pid':10,'birth':'','name':'service.exe'}],99)
    def test_real_windows_inventory_and_zero_length(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();(root/'empty').touch();(root/'value').write_bytes(b'one')
            before=inventory(root)
            self.assertEqual(before,inventory(root));self.assertEqual(before['bytes'],3)
            (root/'value').write_bytes(b'two')
            self.assertNotEqual(before,inventory(root))
    def test_real_windows_exclusive_handle_refusal(self):
        from ctypes import wintypes as w
        k=ctypes.WinDLL('kernel32',use_last_error=True)
        f=k.CreateFileW;f.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE];f.restype=w.HANDLE
        close=k.CloseHandle;close.argtypes=[w.HANDLE];close.restype=w.BOOL
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();p=root/'value';p.write_bytes(b'one')
            handle=f(str(p),0x80000000,0,None,3,0,None)
            self.assertNotIn(handle,(None,ctypes.c_void_p(-1).value))
            try:
                with self.assertRaisesRegex(RuntimeError,'EXCLUSIVE_OPEN'):
                    exclusive_digest(root,p)
            finally:
                self.assertTrue(close(handle))
            self.assertEqual(exclusive_digest(root,p)[0],3)
    def test_hardlink_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();p=root/'value';p.write_bytes(b'one');os.link(p,root/'alias')
            with self.assertRaisesRegex(RuntimeError,'FILE_SCOPE'):
                inventory(root)
    def test_nonzero_or_unknown_job_refused(self):
        value=dict(schema=1,scope='OWNED_JOB_OBSERVATION_ONLY',identity={'run':'1'},session=1,
                   status='OBSERVED_DRAIN',exitCode=0,repeatedZero=True,total=2,retainedHandles=2)
        job_witness(value,{'run':'1'})
        for key,val in [('exitCode',17),('status','UNKNOWN'),('repeatedZero',False),('identity',{}),('total',0)]:
            with self.assertRaisesRegex(RuntimeError,'JOB_DRAIN'):
                job_witness({**value,key:val},{'run':'1'})

if __name__=='__main__':
    if os.name!='nt':
        raise SystemExit('WINDOWS_FIXTURE_REQUIRED')
    unittest.main(verbosity=2)
