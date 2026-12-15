"""Synthetic offline-staging tests only; no pip, native library or browser invocation."""
import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

from qa.c5_managed_dev import python_stage as p, validation_witnesses as w, profile_operations as o


def plan():
    return w.read_plan((Path(__file__).parent/'dev_vm_01_functional_inputs.PROPOSED.json').read_bytes())


class PythonStageTest(unittest.TestCase):

    def test_reportlab_preuse_receipt_and_environment(self):
        from unittest.mock import Mock, patch
        with tempfile.TemporaryDirectory() as tmp:
            scratch=Path(tmp).resolve()
            python=scratch/'python'
            env={'PYTHONNOUSERSITE':'1'}
            run=Mock(return_value=b'REPORTLAB_512_STATIC_CONTEXT_OK\n')
            with patch.object(p,'require_live'), patch.object(w,'host_scratch',return_value=scratch):
                p.reportlab_preuse(python,scratch,env,run)
                argv=run.call_args.args[0]
                self.assertEqual(argv[:4],(str(python),'-I','-B','-c'))
                compile(argv[4],'<reportlab-preuse>','exec')
                self.assertIn('reportlab.local_rl_settings',argv[4])
                self.assertNotIn('import reportlab\n',argv[4])
                for bad in ({},dict(env,RL_std14Embed='1'),dict(env,rl_toColorCanUse='rl_safe_eval')):
                    run.reset_mock()
                    with self.assertRaisesRegex(ValueError,'REPORTLAB_ENV'):
                        p.reportlab_preuse(python,scratch,bad,run)
                    run.assert_not_called()
                run.return_value=b'unexpected\n'
                with self.assertRaisesRegex(ValueError,'REPORTLAB_CONTEXT_REFUSED'):
                    p.reportlab_preuse(python,scratch,env,run)

    def test_stage_use_refuses_held_decisions_before_transfer(self):
        from unittest.mock import Mock
        row={'filename':'generated.whl'}
        reviewed={'archives':{'generated.whl':dict(use='REVIEWED',security='REVIEWED',
            licence_use='REVIEWED',notice_disposition='RETAINED_REQUIRED_NOTICES')}}
        o.require_stage_use(reviewed,[row])
        for key in ('use','security','licence_use','notice_disposition'):
            changed=copy.deepcopy(reviewed)
            changed['archives']['generated.whl'][key]='HELD'
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,'PRE_USE_HELD'):
                o.require_stage_use(changed,[row])
            obj=object.__new__(o.ProfileOperations)
            obj.profile={'pip':row};obj.python=None;obj.reviewed=changed
            obj.pip_dir=Path(tempfile.gettempdir());obj.acquire=Mock()
            with self.assertRaisesRegex(ValueError,'PRE_USE_HELD'):
                obj.prepare_a(obj.profile,[], '')
            obj.acquire.assert_not_called()

    def test_standard_staged_wheel_metadata_and_notice(self):
        import zipfile
        meta=b'Name: generated\nVersion: 1\nLicense-File: LICENSE\n\n'
        notice=b'generated notice fixture'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp).resolve()/'generated-1-py3-none-any.whl'
            with zipfile.ZipFile(path,'w') as wheel:
                wheel.writestr('generated-1.dist-info/METADATA',meta)
                wheel.writestr('generated-1.dist-info/licenses/LICENSE',notice)
            sha=lambda b:hashlib.sha256(b).hexdigest()
            row=dict(filename=path.name,bytes=path.stat().st_size,sha256=sha(path.read_bytes()),metadata_sha256=sha(meta))
            decision=dict(use='REVIEWED',security='REVIEWED',licence_use='REVIEWED',
                          notice_disposition='RETAINED_REQUIRED_NOTICES',
                          required_notice_sha256={'generated-1.dist-info/licenses/LICENSE':sha(notice)})
            o.verify_staged_archive(path,row,decision)
            for bad in (dict(row,metadata_sha256='0'*64),dict(row,sha256='0'*64)):
                with self.assertRaises(ValueError):
                    o.verify_staged_archive(path,bad,decision)
            with self.assertRaisesRegex(ValueError,'STAGED_NOTICE_HASH'):
                o.verify_staged_archive(path,row,dict(decision,required_notice_sha256={'generated-1.dist-info/licenses/LICENSE':'0'*64}))

    def test_lock_graph(self):
        for profile in plan()['profiles']:
            profile = copy.deepcopy(profile)
            raw = ('--no-index\n--only-binary=:all:\n--require-hashes\n\n'+''.join(
                r['name']+('[standard]' if r['name']=='uvicorn' else '')+'=='+r['version']+' --hash=sha256:'+r['sha256']+'\n'
                for r in profile['wheels'])).encode()
            profile['wheel_lock_blob'] = w.blob(raw)
            self.assertEqual(p.check_lock(raw.replace(b'\n',b'\r\n'),profile),raw)
            bad = raw.replace(b'--no-index',b'--index-url https://example.invalid')
            profile['wheel_lock_blob'] = w.blob(bad)
            with self.assertRaisesRegex(ValueError,'LOCK_FLAGS'):
                p.check_lock(bad,profile)

    def test_resolution(self):
        rows = plan()['profiles'][0]['wheels'][:2]
        with tempfile.TemporaryDirectory() as d:
            # Match the owned, canonical wheelhouse used by the production adapter.
            house = Path(d).resolve(strict=True)
            doc = {'install':[{'metadata':{'name':r['name'],'version':r['version']},
                    'download_info':{'url':(house/r['filename']).as_uri(),'archive_info':{'hashes':{'sha256':r['sha256']}}},
                    'is_direct':False} for r in rows]}
            p.validate_resolution(doc,rows,house)
            for bad in ({'install':doc['install'][:1]}, {'install':doc['install']*2},
                        {'install':[dict(doc['install'][0],is_direct=True),doc['install'][1]]},
                        {'install':[dict(doc['install'][0],download_info=dict(doc['install'][0]['download_info'],url=(house/'wrong.whl').as_uri())),doc['install'][1]]}):
                with self.assertRaises(ValueError):
                    p.validate_resolution(bad,rows,house)

    def test_inventory(self):
        rows = plan()['profiles'][0]['wheels']
        pin = 'a'*64
        observed = [[r['name'],r['version'],r['metadata_sha256']] for r in rows]+[['pip','26.3',pin]]
        p.validate_inventory(observed,rows,pin)
        for bad in (observed[:-1],observed+[observed[0]],observed+[['other','1',pin]]):
            with self.assertRaises(ValueError):
                p.validate_inventory(bad,rows,pin)

    def test_stream_above_32_mib(self):
        size = 33*1024**2
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'generated.bin'
            chunk = b'\0'*65536
            h = hashlib.sha256()
            with path.open('wb') as f:
                for _ in range(size//len(chunk)):
                    f.write(chunk); h.update(chunk)
            row = {'bytes':size,'sha256':h.hexdigest()}
            self.assertEqual(p.file_digest(path,row),row['sha256'])
            with self.assertRaisesRegex(ValueError,'WHEEL_HASH'):
                p.file_digest(path,dict(row,sha256='0'*64))

    def test_commands_offline(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            args = p.pip_arguments(root/'python',root/'wheels',root/'lock',root/'report')
            for key in ('dry_run','install'):
                self.assertTrue({'--no-index','--require-hashes','--only-binary=:all:','--no-cache-dir'} <= set(args[key]))
            self.assertIn('--ignore-installed',args['dry_run'])
            self.assertNotIn('--ignore-installed',args['install'])

    def test_disarmed(self):
        with self.assertRaisesRegex(ValueError,'PYTHON_STAGE_DISARMED'):
            p.require_live()
        with self.assertRaisesRegex(ValueError,'PROFILE_ADAPTER_DISARMED'):
            o.run_profile(None,None,None,None,None,None)
        with self.assertRaisesRegex(ValueError,'DISPOSITION_UNRESOLVED'):
            o.disposition(b'{}',None,None,None,None)
