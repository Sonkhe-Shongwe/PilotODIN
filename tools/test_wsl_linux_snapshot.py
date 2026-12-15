import hashlib, io, os, pathlib, re, subprocess, tarfile, tempfile, unittest
import wsl_persistent_linux_validation as s
s.P=pathlib.Path
s.re=re
s.tarfile=tarfile
s.io=io
s.blob=lambda data: hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
def need(ok, code):
    if not ok: raise ValueError(code)
s.need=need
class Runner:
    def __init__(self,root): self.root=root
    def run(self,label,argv,cwd,env,seconds): return subprocess.check_output(argv,cwd=cwd,env=env,timeout=seconds)
class Snapshot(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name); self.repo=self.root/'repo'; self.repo.mkdir(); s.ROOT=self.repo
        self.env=dict(os.environ,GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_COUNT='0',GIT_TERMINAL_PROMPT='0')
        self.git('init','-q'); self.git('config','user.email','fixture@example.invalid'); self.git('config','user.name','fixture')
        (self.repo/'nested').mkdir(); (self.repo/'nested'/'one.txt').write_bytes(b'one\n'); (self.repo/'two.txt').write_bytes(b'two\n'); self.commit()
        self.runner=Runner(self.root)
    def git(self,*args): return subprocess.check_output(['git','-C',str(self.repo),*args],env=self.env).decode().strip()
    def commit(self):
        self.git('add','.');self.git('commit','-qm','fixture');self.head=self.git('rev-parse','HEAD');self.tree=self.git('rev-parse','HEAD^{tree}')
    def snap(self,count=2,tree=None): return s.snapshot(self.runner,'fixture',self.head,tree or self.tree,count,self.root/'out',self.env)
    def test_exact(self):
        self.assertEqual(set(self.snap()),{'nested/one.txt','two.txt'});self.assertEqual((self.root/'out/nested/one.txt').read_bytes(),b'one\n')
    def test_tree_mismatch(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_TREE'): self.snap(tree='0'*40)
    def test_count(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_COUNT'): self.snap(count=1)
    def test_symlink(self):
        (self.repo/'link').symlink_to('two.txt'); self.commit()
        with self.assertRaisesRegex(ValueError,'SOURCE_MEMBER'): self.snap(count=3)
    def test_export_ignore(self):
        (self.repo/'.gitattributes').write_text('two.txt export-ignore\n');self.commit()
        with self.assertRaisesRegex(ValueError,'ARCHIVE_SET'): self.snap(count=3)
    def test_archive_corruption(self):
        old=self.runner.run
        def run(label,*args):
            data=old(label,*args)
            if label.endswith('_archive'): data=data.replace(b'one\n',b'bad\n')
            return data
        self.runner.run=run
        with self.assertRaisesRegex(ValueError,'ARCHIVE_BLOB'): self.snap()
    def test_no_overwrite(self):
        (self.root/'out').mkdir()
        with self.assertRaises(FileExistsError): self.snap()
if __name__=='__main__': unittest.main(verbosity=2)
