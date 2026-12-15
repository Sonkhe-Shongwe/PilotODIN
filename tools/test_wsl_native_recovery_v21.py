"""Offline integration tests of exact draft. No network or installation."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

DRAFT = Path(__file__).with_name('wsl_native_recovery_v21.DRAFT.py')
spec = importlib.util.spec_from_file_location('recovery_draft', DRAFT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


@unittest.skipUnless(os.environ.get("FIXTURE_HOME"), "Requires isolated synthetic fixture home")
class Wrapper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures = tempfile.TemporaryDirectory()
        cls.root = Path(cls.fixtures.name)
        cls.rows = []
        for original in m.ROWS:
            r = dict(original)
            pkg = r['package']
            build = cls.root / ('build-' + pkg)
            (build/'DEBIAN').mkdir(parents=True)
            (build/'DEBIAN/control').write_text(f'Package: {pkg}\nVersion: {r["version"]}\nArchitecture: {r["architecture"]}\nMaintainer: Fixture <fixture@example.invalid>\nDescription: Synthetic test only\n')
            doc = build/'usr/share/doc'/pkg
            doc.mkdir(parents=True)
            (doc/'copyright').write_text('Format: synthetic fixture\nLicense: MIT\n')
            target = cls.root/r['filename'].rsplit('/',1)[1]
            subprocess.run(['/usr/bin/dpkg-deb','--build','--root-owner-group',str(build),str(target)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            data = target.read_bytes()
            r.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
            cls.rows.append(r)
        cls.total = sum(r['bytes'] for r in cls.rows)
        cls.remaining = sum(r['bytes'] for r in cls.rows if r['package'] not in m.RETAIN)

    @classmethod
    def tearDownClass(cls):
        cls.fixtures.cleanup()

    def setUp(self):
        self.home = Path(os.environ['FIXTURE_HOME'])
        assert self.home.parent == Path('/home') and self.home.name.startswith('pilotodin-fixture.')
        assert self.home.resolve() == self.home and self.home.stat().st_uid == os.getuid()
        assert not self.home.stat().st_mode & 0o077
        self.base = self.home/'PilotODIN-DevBridge-v2'
        self.base.mkdir(mode=0o700)
        self.old = self.base/'native-archives-20261201'
        self.old.mkdir(mode=0o700)
        (self.old/'debs').mkdir(mode=0o700)
        self.attempts = self.base/'attempts'
        self.attempts.mkdir(mode=0o700)
        (self.base/'stage.lock').write_text('ok')
        for row in self.rows:
            if row['package'] in m.RETAIN:
                name = row['filename'].rsplit('/',1)[1]
                shutil.copyfile(self.root/name,self.old/'debs'/name)
                (self.old/(row['package']+'.json')).write_text('{}')
        self.part = b'partial witness'
        (self.old/'debs'/m.PARTIAL_NAME).write_bytes(self.part)
        (self.attempts/(m.PREVIOUS_OP+'.started.json')).write_text(json.dumps({'operation':m.PREVIOUS_OP,'count':60,'bytes':self.total}))
        self.calls = []
        self.behaviour = {}
        self.baseline = {r['package']:r['previous'] for r in self.rows}
        self.original_read = Path.read_text
        original_recover = m.recover
        def fake_transfer(url, part, size, seconds):
            name = url.rsplit('/',1)[1]
            self.calls.append(name)
            code = self.behaviour.get(name, [0]).pop(0) if name in self.behaviour else 0
            data = (self.root/name).read_bytes()
            if code == 18:
                data = data[:len(data)//2]
            elif code == 99:
                raise KeyboardInterrupt()
            elif code == 22:
                data = b''
            part.write_bytes(data)
            return code
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.multiple(m,ROWS=self.rows,TOTAL=self.total,RECOVERY_BYTES=self.remaining,PARTIAL_SIZE=len(self.part),PARTIAL_HASH=hashlib.sha256(self.part).hexdigest()))
        self.stack.enter_context(patch.object(m.platform,'release',return_value='fixture-microsoft-standard-wsl2'))
        self.stack.enter_context(patch.dict(os.environ,WSL_DISTRO_NAME='Ubuntu-24.04'))
        self.stack.enter_context(patch.object(m.pwd,'getpwuid',return_value=type('User',(),{'pw_dir':str(self.home)})()))
        self.stack.enter_context(patch.object(m.shutil,'disk_usage',return_value=type('Disk',(),{'free':10*1024**3})()))
        self.stack.enter_context(patch.object(Path,'read_text',lambda p,*a,**k: 'ID=ubuntu\nVERSION_ID="24.04"\n' if str(p)=='/etc/os-release' else self.original_read(p,*a,**k)))
        self.stack.enter_context(patch.object(m,'current_version',side_effect=lambda n:self.baseline[n]))
        self.stack.enter_context(patch.object(m,'recover',side_effect=lambda r,d,j,t:original_recover(r,d,j,t,fake_transfer)))
        self.work = self.base/'native-recovery-v21-20261201'

    def tearDown(self):
        self.stack.close()
        shutil.rmtree(self.base)

    def run_main(self):
        with contextlib.redirect_stdout(io.StringIO()) as out,contextlib.redirect_stderr(io.StringIO()):
            m.main()
        return json.loads(out.getvalue())

    def test_full_plan(self):
        result = self.run_main()
        self.assertEqual((result['package_count'],result['retained_original'],result['parser_checks']), (60,5,12))
        self.assertEqual(len(self.calls),55)
        self.assertTrue(all(x['notices'][0]['license_fields']==['License: MIT'] for x in result['packages']))
        self.assertEqual((self.old/'debs'/m.PARTIAL_NAME).read_bytes(),self.part)
        with self.assertRaisesRegex(ValueError,'TERMINAL_RECEIPT_NO_REPLAY'):
            self.run_main()
        self.assertEqual(len(self.calls),55)

    def test_transient_full_plan(self):
        name=self.rows[5]['filename'].rsplit('/',1)[1]
        self.behaviour[name]=[18,0]
        self.assertEqual(self.run_main()['status'],'PASS_ARCHIVES_STAGED_NOTICE_REVIEW_PENDING')
        self.assertEqual(self.calls.count(name),2)
        self.assertEqual(len(self.calls),56)
        self.assertTrue((self.work/'journal/locales.1.partial').exists())

    def test_unknown_interruption(self):
        name=self.rows[6]['filename'].rsplit('/',1)[1]
        self.behaviour[name]=[99]
        with self.assertRaises(KeyboardInterrupt): self.run_main()
        self.assertEqual(len(self.calls),2)
        with self.assertRaisesRegex(m.Refusal,'UNKNOWN_TRANSFER_NO_REPLAY'): self.run_main()
        self.assertEqual(len(self.calls),2)

    def test_baseline_drift(self):
        self.baseline['libc6']='unexpected'
        with self.assertRaisesRegex(ValueError,'INSTALLED_BASELINE_DRIFT'): self.run_main()
        self.assertEqual(self.calls,[])
        self.assertFalse(self.work.exists())

    def test_partial_drift(self):
        (self.old/'debs'/m.PARTIAL_NAME).write_bytes(b'X'*len(self.part))
        with self.assertRaisesRegex(ValueError,'PRIOR_PARTIAL_CHANGED'): self.run_main()
        self.assertEqual(self.calls,[])

    def test_retained_corruption(self):
        row=self.rows[0]; p=self.old/'debs'/row['filename'].rsplit('/',1)[1]
        p.write_bytes(b'X'*row['bytes'])
        with self.assertRaisesRegex(ValueError,'RETAINED_BODY_MISMATCH'): self.run_main()
        self.assertEqual(self.calls,[])

    def test_http_nonretryable(self):
        name=self.rows[5]['filename'].rsplit('/',1)[1]
        self.behaviour[name]=[22]
        with self.assertRaisesRegex(m.Refusal,'TRANSFER_NOT_RETRYABLE'): self.run_main()
        self.assertEqual(len(self.calls),1)
        with self.assertRaisesRegex(m.Refusal,'PRIOR_TRANSFER_NOT_RETRYABLE'): self.run_main()
        self.assertEqual(len(self.calls),1)

    def test_notice_conflict(self):
        name=self.rows[6]['filename'].rsplit('/',1)[1]
        self.behaviour[name]=[99]
        with self.assertRaises(KeyboardInterrupt): self.run_main()
        (self.work/'notices/libc6.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'NOTICE_RECEIPT_CONFLICT'): self.run_main()
        self.assertEqual(len(self.calls),2)


if __name__=='__main__': unittest.main(verbosity=2)
