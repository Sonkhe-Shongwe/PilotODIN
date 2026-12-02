"""Synthetic binding integration only; never activates the WSL orchestrator.

Run from a clone that already contains the exact pinned Git blobs.
No fetch, package installation, payload execution or owner-data access.
"""
import copy, hashlib, os, re, stat, subprocess, sys, tempfile, types, unittest, zipfile
from email.parser import BytesParser
from pathlib import Path


def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pin):
    raw=subprocess.check_output(['git','cat-file','blob',pin],
        cwd=Path(__file__).resolve().parents[1],timeout=10)
    need(len(raw)<=2*1024**2 and blob(raw)==pin,'FIXTURE_SOURCE_PIN')
    return raw.decode('utf-8')


def load_fixture_fragments():
    def fragment(pin,start,end):
        s=source(pin)
        return s[s.index(start):s.index(end,s.index(start))]
    witness=types.ModuleType('fixture_witness')
    witness.hashlib=hashlib
    exec(fragment('1b50dc2665f99e3f93c86b2b8581de36dfc8465f','def need(','def require_live'),witness.__dict__)
    exec(fragment('1b50dc2665f99e3f93c86b2b8581de36dfc8465f','def blob(','def strict_json'),witness.__dict__)
    common=dict(w=witness,hashlib=hashlib,re=re,Path=Path,os=os,stat=stat)
    stage=types.ModuleType('fixture_stage')
    stage.__dict__.update(common,SHA256=re.compile('[a-f0-9]{64}'),MAX_WHEEL=36607512)
    exec(fragment('98449dd6526613e0470be8f6651f106f0e958381','def need(ok, reason):','def exact_inventory'),stage.__dict__)
    pkg=types.ModuleType('fixture_pkg'); pkg.__path__=[]; sys.modules[pkg.__name__]=pkg
    notice=types.ModuleType('fixture_pkg.notice_policy');sys.modules[notice.__name__]=notice
    exec(source('ad012e1b2fe5c1e10ede0385d9b1cf0e56bf01be'),notice.__dict__)
    ops=types.ModuleType('fixture_pkg.ops'); ops.__dict__.update(common,p=stage)
    exec(fragment('2b5fcf1684527f40af2efeee686276e9063b0b2e','def require_stage_use','class ProfileOperations'),ops.__dict__)
    prep=types.ModuleType('fixture_prep')
    exec(source('eeedbadd5cc8dc8189d1da33d0dd849485421fb0'),prep.__dict__)
    ctl=types.ModuleType('fixture_ctl')
    exec(source('98f9ef0b6a2b0bf86380fabe72d85454ead242d1'),ctl.__dict__)
    return stage,ops,prep,ctl

stage,ops,prep,ctl=load_fixture_fragments()

class BindingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.wheel=self.root/'pillow-13.1.0.dev0-cp311-cp311-manylinux_2_39_x86_64.whl'
        self.notice=b'fixture license\n\n===== brotli =====\nfixture\n===== freetype =====\nfixture'
        self.metadata=b'Metadata-Version: 2.4\nName: pillow\nVersion: 13.1.0.dev0\nLicense-Expression: MIT-CMU\nLicense-File: LICENSE\n\n'
        self.old={'name':'pillow','version':'13.1.0.dev0','filename':'old.whl','bytes':1,'sha256':prep.OLD_WHEEL_SHA,'metadata_sha256':'a'*64,'license_files':['LICENSE'],'license_expression':'MIT-CMU'}
        self.other={'name':'fixture','version':'1.0','filename':'fixture.whl','bytes':1,'sha256':'b'*64,'metadata_sha256':'c'*64}
        self.lock=(f'--no-index\n--only-binary=:all:\n--require-hashes\nfixture==1.0 --hash=sha256:{self.other["sha256"]}\npillow==13.1.0.dev0 --hash=sha256:{prep.OLD_WHEEL_SHA}\n').encode()
        self.profile={'wheel_lock_blob':blob(self.lock),'wheels':[self.other,self.old]}
        self.reviewed={'archives':{'old.whl':{'use':'REVIEWED','security':'REVIEWED','licence_use':'REVIEWED','notice_disposition':'RETAINED_REQUIRED_NOTICES','require_primary_notice':True,'required_notice_sha256':{},'sha256':prep.OLD_WHEEL_SHA},'fixture.whl':{}}}
        # Only the original lock pin is set to the generated two-row fixture.
        prep.LOCK_BLOB=blob(self.lock)
        self.make_wheel()
    def tearDown(self): self.tmp.cleanup()
    def make_wheel(self,notice=None,metadata=None,extra=None,missing=False):
        with zipfile.ZipFile(self.wheel,'w') as z:
            z.writestr('pillow-13.1.0.dev0.dist-info/METADATA',self.metadata if metadata is None else metadata)
            z.writestr('pillow-13.1.0.dev0.dist-info/licenses/LICENSE',self.notice if notice is None else notice)
            z.writestr('pillow.libs/libbrotlidec.so',b'not executable')
            if not missing: z.writestr('pillow.libs/libbrotlicommon.so',b'not executable')
            if extra: z.writestr(extra,b'fixture')
    def bind(self,rec=None):
        return ctl.bind_wheel(self.wheel,rec or prep.verify_repaired_wheel(self.wheel,self.notice),self.lock,self.profile,self.reviewed,prep,ops,stage)
    def test_binding(self):
        old=copy.deepcopy(self.profile); review=copy.deepcopy(self.reviewed)
        new,p,r=self.bind(); row=p['wheels'][1]
        self.assertEqual(new,self.lock.replace(prep.OLD_WHEEL_SHA.encode(),row['sha256'].encode()))
        self.assertEqual(self.profile,old); self.assertEqual(self.reviewed,review)
        self.assertEqual(stage.check_lock(new,p),new); self.assertEqual(p['wheels'][0],self.other)
        self.assertIn(self.wheel.name,r['archives']); self.assertNotIn('old.whl',r['archives'])
    def test_wrong_notice(self):
        self.make_wheel(notice=b'wrong')
        with self.assertRaisesRegex(ValueError,'WHEEL_NOTICE'): self.bind()
    def test_wrong_metadata(self):
        self.make_wheel(metadata=self.metadata.replace(b'13.1.0.dev0',b'13.2.0'))
        with self.assertRaisesRegex(ValueError,'WHEEL_METADATA'): self.bind()
    def test_macro_member(self):
        self.make_wheel(extra='share/xcb_util_common.m4')
        with self.assertRaisesRegex(ValueError,'MACRO_IN_WHEEL'): self.bind()
    def test_missing_brotli(self):
        self.make_wheel(missing=True)
        with self.assertRaisesRegex(ValueError,'WHEEL_BROTLI'): self.bind()
    def test_path_escape(self):
        self.make_wheel(extra='../escape')
        with self.assertRaisesRegex(ValueError,'WHEEL_MEMBER_PATH'): self.bind()
    def test_archive_hash(self):
        rec=prep.verify_repaired_wheel(self.wheel,self.notice); rec['sha256']='d'*64
        with self.assertRaisesRegex(ValueError,'WHEEL_HASH'): self.bind(rec)
    def test_archive_notice(self):
        rec=prep.verify_repaired_wheel(self.wheel,self.notice);rec['notice_sha256']='d'*64
        with self.assertRaisesRegex(ValueError,'STAGED_PRIMARY_NOTICE_HASH'): self.bind(rec)
    def test_archive_metadata(self):
        rec=prep.verify_repaired_wheel(self.wheel,self.notice);rec['metadata_sha256']='d'*64
        with self.assertRaisesRegex(ValueError,'STAGED_WHEEL_METADATA'): self.bind(rec)
    def test_held_decision(self):
        self.reviewed['archives']['old.whl']['licence_use']='HELD'
        with self.assertRaisesRegex(ValueError,'PRE_USE_HELD'): self.bind()
    def test_lock_drift(self):
        self.lock+=b'\n'
        with self.assertRaisesRegex(ValueError,'LOCK_BLOB'): self.bind()
    def test_wrong_resolution_and_inventory(self):
        _,p,_=self.bind(); rows=p['wheels']; pip='e'*64
        doc={'install':[{'metadata':{'name':r['name'],'version':r['version']},'download_info':{'url':(self.root/r['filename']).as_uri(),'archive_info':{'hashes':{'sha256':r['sha256']}}},'is_direct':False} for r in rows]}
        stage.validate_resolution(doc,rows,self.root)
        items=[(r['name'],r['version'],r['metadata_sha256']) for r in rows]+[('pip','26.3',pip)]
        stage.validate_inventory(items,rows,pip)
        doc['install'][0]['download_info']['url']='file:///unbound.whl'
        with self.assertRaisesRegex(ValueError,'PIP_IDENTITY'): stage.validate_resolution(doc,rows,self.root)
        with self.assertRaisesRegex(ValueError,'INSTALLED_INVENTORY'): stage.validate_inventory(items[:-1],rows,pip)
    def test_pip_args(self):
        args=stage.pip_arguments(self.root/'python',self.root,self.root/'lock',self.root/'report')
        for flag in ('--no-index','--require-hashes','--only-binary=:all:','--no-cache-dir'): self.assertIn(flag,args['install'])
        self.assertIn('--dry-run',args['dry_run']);self.assertIn('--ignore-installed',args['dry_run'])

if __name__=='__main__': unittest.main(verbosity=2)
