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

    def post_close_fixture(self, rows, *, scratch_drift=False, bad_job=False):
        from unittest.mock import patch
        import rapid_native_settlement as module
        base={1:('1','base.exe')}
        witness=module.NativeSettlementWitness.__new__(module.NativeSettlementWitness)
        witness.before=base.copy()
        witness.env={};witness.pwsh=Path('unused')
        witness.identity={'run':'fixture'}
        with tempfile.TemporaryDirectory() as td:
            witness.work=Path(td)
            witness.profiles=[witness.work/'profile']
            receipt=dict(schema=1,scope='OWNED_JOB_OBSERVATION_ONLY',identity=witness.identity,
                         session=1,status='OBSERVED_DRAIN',exitCode=1 if bad_job else 0,
                         repeatedZero=True,total=2,retainedHandles=2)
            import json
            (witness.work/'native-job-observation.json').write_text(json.dumps(receipt),encoding='utf-8')
            tick=[0];index=[0];checks=[]
            def sample(*args):
                i=index[0];index[0]+=1;checks.append('sample')
                return rows[min(i,len(rows)-1)]
            def pause(seconds):tick[0]+=seconds
            actual_drain=module.await_stage_settlement
            def drain(before, sample, *, on_refusal):
                self.assertEqual(before,base)
                return actual_drain(before,sample,clock=lambda:tick[0],pause=pause,on_refusal=on_refusal)
            def inspect(path):
                checks.append('scratch')
                return {'entries':1,'bytes':3,'sha256':'a' if not scratch_drift or checks.count('scratch')==1 else 'b'}
            with patch.object(module,'process_snapshot',side_effect=sample), \
                 patch.object(module,'await_stage_settlement',side_effect=drain), \
                 patch.object(module,'inventory',side_effect=inspect), \
                 patch.object(module,'exclusive_digest',return_value=(3,'digest')), \
                 patch.object(module.time,'sleep',side_effect=pause):
                try:
                    result=witness.observe()
                    return result,checks
                finally:
                    self.assertEqual(witness.before,base)
                    self.post_close_checks=checks

    def test_post_close_transient_drains_before_scratch(self):
        base={1:('1','base.exe')};extra={**base,2:('2','transient.exe')}
        result,checks=self.post_close_fixture([extra,base,base,base])
        self.assertEqual(checks,['sample','sample','sample','scratch','scratch','sample'])
        self.assertTrue(result['ownedJobDrain'])
        self.assertFalse(result['fullSettlement'])
        self.assertFalse(result['recoveryAdmitted'])

    def test_post_close_persistent_refuses_before_scratch(self):
        base={1:('1','base.exe')}
        with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_STAGE_NATURAL_DRAIN_TIMEOUT'):
            self.post_close_fixture([{**base,2:('2','unknown.exe')}])
        self.assertNotIn('scratch',self.post_close_checks)

    def test_post_close_final_new_identity_refused(self):
        base={1:('1','base.exe')}
        with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_NEW_SURVIVING_PROCESS'):
            self.post_close_fixture([base,base,{**base,2:('2','unknown.exe')}])
        self.assertEqual(self.post_close_checks,['sample','sample','scratch','scratch','sample'])

    def test_post_close_scratch_drift_refused(self):
        base={1:('1','base.exe')}
        with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_SCRATCH_DRIFT'):
            self.post_close_fixture([base,base,base],scratch_drift=True)

    def test_post_close_invalid_job_refused_before_sampling(self):
        with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_JOB_DRAIN'):
            self.post_close_fixture([{1:('1','base.exe')}],bad_job=True)
        self.assertEqual(self.post_close_checks,[])

    def test_post_close_diagnostic_failure_preserves_refusal(self):
        from unittest.mock import patch
        base={1:('1','base.exe')}
        with patch('builtins.print',side_effect=OSError('fixture')):
            with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_NEW_SURVIVING_PROCESS'):
                self.post_close_fixture([base,base,{**base,2:('2','unknown.exe')}])

    @unittest.skipUnless(os.name=='nt','Windows native observer and exclusive handle fixture')
    def test_live_post_close_witness_natural_child(self):
        # Real native sampling and exclusive scratch I/O; synthetic job receipt
        # exercises this witness only, never actual PilotODIN settlement/admission.
        import hashlib
        import json
        import subprocess
        import sys
        from unittest.mock import patch
        import rapid_native_settlement as module
        with tempfile.TemporaryDirectory() as td:
            work=Path(td).resolve()
            witness=module.NativeSettlementWitness.__new__(module.NativeSettlementWitness)
            witness.work=work;witness.env=dict(os.environ)
            witness.pwsh=Path(shutil.which('pwsh')).resolve(strict=True)
            witness.identity={'run':'controlled-fixture'}
            profile=work/'profile';profile.mkdir()
            (profile/'value').write_bytes(b'one')
            source=work/'rapid_synthetic_revenue.csv';source.write_bytes(b'fixture')
            witness.profiles=[profile]
            receipt=dict(schema=1,scope='OWNED_JOB_OBSERVATION_ONLY',identity=witness.identity,
                         session=1,status='OBSERVED_DRAIN',exitCode=0,
                         repeatedZero=True,total=2,retainedHandles=2)
            (work/'native-job-observation.json').write_text(json.dumps(receipt),encoding='utf-8')
            sample=module.process_snapshot
            baseline=sample(witness.pwsh,witness.env,work)
            module.reject_survivors(baseline,baseline)
            witness.before=baseline.copy()
            child=subprocess.Popen([sys.executable,'-I','-B','-c','import time; time.sleep(3)'],
                                   cwd=work,creationflags=subprocess.CREATE_NO_WINDOW)
            seen=[]
            try:
                live=sample(witness.pwsh,witness.env,work)
                self.assertIn(child.pid,live)
                identity=live[child.pid]
                self.assertNotEqual(baseline.get(child.pid),identity)
                self.assertIsNone(child.poll())
                with self.assertRaisesRegex(RuntimeError,'SETTLEMENT_NEW_SURVIVING_PROCESS'):
                    module.reject_survivors(baseline,live)
                def record(*args):
                    observed=sample(*args)
                    seen.append(observed.get(child.pid)==identity)
                    return observed
                with patch.object(module,'process_snapshot',side_effect=record):
                    value=witness.observe()
                self.assertIn(True,seen)
                self.assertEqual(child.wait(timeout=10),0)
                self.assertEqual(witness.before,baseline)
                self.assertEqual(value['source'],{'bytes':7,'sha256':hashlib.sha256(b'fixture').hexdigest()})
                self.assertEqual(value['profileInventories'],[module.inventory(profile)])
                self.assertFalse(value['fullSettlement'])
                self.assertFalse(value['recoveryAdmitted'])
                print('RAPID_POST_CLOSE_LIVE_WITNESS_PASS syntheticJobReceipt=true actualProduct=false formalCredit=0',flush=True)
            finally:
                child.wait(timeout=10)  # controlled natural exit only, no process termination


if __name__=='__main__':
    if os.name!='nt':
        raise SystemExit('WINDOWS_FIXTURE_REQUIRED')
    unittest.main(verbosity=2)
