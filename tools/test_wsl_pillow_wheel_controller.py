import os, sys, tempfile, unittest, hashlib, json
from pathlib import Path
from types import SimpleNamespace
from wsl_pillow_wheel_controller import materialize, JournalRunner, bind_wheel

def plan(root):
    result=[]
    for d in ('include','lib'):
        for p in sorted((root/d).rglob('*')):
            if p.is_symlink(): result.append((p.relative_to(root).as_posix(),'link',os.readlink(p)))
            elif p.is_file(): result.append((p.relative_to(root).as_posix(),'file',hashlib.sha256(p.read_bytes()).hexdigest()))
    return result

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.src=self.root/'src'; self.src.mkdir(); (self.src/'include').mkdir(); (self.src/'lib').mkdir()
        (self.src/'include/a.h').write_bytes(b'a'); (self.src/'lib/a.so.1').write_bytes(b'b'); (self.src/'lib/a.so').symlink_to('a.so.1')
        self.scratch=self.root/'scratch'; self.scratch.mkdir(mode=0o700)
        self.prep=SimpleNamespace(native_projection_plan=plan)
    def tearDown(self): self.tmp.cleanup()
    def test_materialize(self):
        out=materialize(self.src,self.scratch,self.prep)
        self.assertEqual(plan(out),plan(self.src)); self.assertNotEqual((out/'lib/a.so.1').stat().st_ino,(self.src/'lib/a.so.1').stat().st_ino)
        self.assertTrue((self.scratch/'projection.json').is_file())
    def test_replay_projection(self):
        materialize(self.src,self.scratch,self.prep)
        with self.assertRaisesRegex(ValueError,'PROJECTION_EXISTS'): materialize(self.src,self.scratch,self.prep)
    def test_drift(self):
        rows=plan(self.src); rows[0]=(rows[0][0],'file','0'*64)
        with self.assertRaisesRegex(ValueError,'FILE_DRIFT'): materialize(self.src,self.scratch,SimpleNamespace(native_projection_plan=lambda _:rows))
    def test_nonprivate(self):
        self.scratch.chmod(0o755)
        with self.assertRaisesRegex(ValueError,'PRIVATE_SCOPE'): materialize(self.src,self.scratch,self.prep)
    def runner(self, code, seconds=5, cap=4096):
        cmd=(sys.executable,'-c',code); return JournalRunner(self.scratch,{'fixture':cmd},seconds=seconds,log_cap=cap),cmd
    def test_success_and_replay(self):
        r,cmd=self.runner('print(42)'); self.assertEqual(r.run('fixture',cmd,self.scratch,{},2),0)
        self.assertEqual((r.logs/'fixture.log').read_text().strip(),'42')
        self.assertEqual(json.loads((r.logs/'fixture.exit.json').read_text())['exit'],0)
        with self.assertRaises(FileExistsError): r.run('fixture',cmd,self.scratch,{},2)
    def test_command_binding(self):
        r,cmd=self.runner('print(42)')
        with self.assertRaisesRegex(ValueError,'COMMAND_BINDING'): r.run('fixture',cmd+('x',),self.scratch,{},2)
        self.assertFalse((r.logs/'fixture.issued.json').exists())
    def test_failure(self):
        r,cmd=self.runner('raise SystemExit(7)')
        with self.assertRaisesRegex(ValueError,'COMMAND_FAILED'): r.run('fixture',cmd,self.scratch,{},2)
        self.assertEqual(json.loads((r.logs/'fixture.exit.json').read_text())['exit'],7)
    def test_timeout(self):
        r,cmd=self.runner('import time; time.sleep(5)')
        with self.assertRaisesRegex(ValueError,'COMMAND_FAILED'): r.run('fixture',cmd,self.scratch,{},0.1)
        self.assertTrue(json.loads((r.logs/'fixture.exit.json').read_text())['timeout'])
    def test_cap(self):
        r,cmd=self.runner('print("x"*20000)',cap=1024)
        with self.assertRaisesRegex(ValueError,'COMMAND_FAILED'): r.run('fixture',cmd,self.scratch,{},2)
        self.assertLessEqual((r.logs/'fixture.log').stat().st_size,1024)
    def test_binding(self):
        old='a'*64; new='b'*64; wheel=self.root/'new.whl'; wheel.write_bytes(b'fixture')
        profile={'wheels':[{'name':'pillow','filename':'old.whl','sha256':old,'version':'13.1.0.dev0'}], 'wheel_lock_blob':'original'}
        reviewed={'archives':{'old.whl':{'sha256':old}}}; calls=[]
        prep=SimpleNamespace(OLD_WHEEL_SHA=old,PILLOW_COMMIT='p',REGISTRY_COMMIT='r',substitute_lock=lambda raw,digest:raw.replace(old.encode(),digest.encode()),blob=lambda raw:'new-lock')
        operations=SimpleNamespace(verify_staged_archive=lambda *a:calls.append('archive'))
        stage=SimpleNamespace(check_lock=lambda *a:calls.append('lock'))
        rec={'filename':'new.whl','bytes':7,'sha256':new,'metadata_sha256':'c'*64,'notice_sha256':'d'*64}
        lock,p,d=bind_wheel(wheel,rec,old.encode(),profile,reviewed,prep,operations,stage)
        self.assertEqual(calls,['lock','archive','lock']); self.assertEqual(lock,new.encode()); self.assertEqual(profile['wheels'][0]['sha256'],old); self.assertEqual(p['wheels'][0]['sha256'],new); self.assertIn('new.whl',d['archives'])

if __name__=='__main__': unittest.main()
