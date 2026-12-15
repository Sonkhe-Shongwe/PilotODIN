import io
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from wsl_pillow_wheel_review import GITLINK, tree_entries, runtime_root, bounded_command


def record(mode, kind, digest, name):
    return f'{mode} {kind} {digest}\t{name}\0'.encode()


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.gitlink = record('160000', 'commit', GITLINK[1], GITLINK[0])
        self.file = record('100644', 'blob', 'a'*40, 'src/PIL/a.py')
    def tearDown(self):
        self.temp.cleanup()
    def test_exact_gitlink(self):
        self.assertEqual(tree_entries(self.file+self.gitlink, 2), [('src/PIL/a.py','100644','a'*40)])
    def test_unknown_gitlink(self):
        with self.assertRaisesRegex(ValueError,'UNREVIEWED_GITLINK'):
            tree_entries(self.file+record('160000','commit','b'*40,'wheels/multibuild'),2)
    def test_missing_gitlink(self):
        with self.assertRaisesRegex(ValueError,'EXPECTED_GITLINK'): tree_entries(self.file,1)
    def test_escape(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_MEMBER'):
            tree_entries(record('100644','blob','a'*40,'../x')+self.gitlink,2)
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_MEMBER'): tree_entries(self.file*2+self.gitlink,3)
    def test_submodule_member(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_MEMBER'):
            tree_entries(record('100644','blob','a'*40,'wheels/multibuild/x')+self.gitlink,2)
    def test_symlink_refused(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_MEMBER'):
            tree_entries(record('120000','blob','a'*40,'x')+self.gitlink,2)
    def create_runtime(self):
        p=self.root/'runtime-cp31118-20261124'; p.mkdir(mode=0o700)
        r=p/'python'; r.mkdir(mode=0o755); (r/'bin').mkdir()
        exe=r/'bin/python3.11'; exe.write_bytes(b'fixture'); exe.chmod(0o755)
        return r,exe
    def test_runtime_0755(self):
        r,_=self.create_runtime(); self.assertEqual(runtime_root(self.root,lambda p:p),r)
    def test_runtime_writable(self):
        r,_=self.create_runtime(); r.chmod(0o777)
        with self.assertRaisesRegex(ValueError,'RUNTIME_CUSTODY'): runtime_root(self.root,lambda p:p)
    def test_runtime_escape(self):
        _,exe=self.create_runtime(); exe.unlink(); exe.symlink_to(sys.executable)
        with self.assertRaisesRegex(ValueError,'RUNTIME_EXECUTABLE'): runtime_root(self.root,lambda p:p)
    def run_fixture(self, code, cap=4096, seconds=2):
        self.out,self.err=io.BytesIO(),io.BytesIO()
        return bounded_command((sys.executable,'-c',code),self.root,{},self.out,self.err,cap,time.monotonic()+seconds,lambda:None)
    def test_command_success(self):
        self.assertEqual(self.run_fixture('import sys;print(42);print(43,file=sys.stderr)'),0)
        self.assertEqual(self.out.getvalue(),b'42\n'); self.assertEqual(self.err.getvalue(),b'43\n')
    def test_strict_combined_cap(self):
        with self.assertRaisesRegex(ValueError,'COMMAND_OUTPUT_LIMIT'): self.run_fixture('import sys;print("x"*20000);print("y"*20000,file=sys.stderr)',1024)
        self.assertEqual(len(self.out.getvalue())+len(self.err.getvalue()),1024)
    def test_timeout(self):
        with self.assertRaisesRegex(ValueError,'COMMAND_LIMIT'): self.run_fixture('import time;time.sleep(3)',seconds=.15)
    def test_nonzero(self):
        with self.assertRaisesRegex(ValueError,'COMMAND_FAILED'): self.run_fixture('raise SystemExit(7)')
    def test_artifact_not_log_capped(self):
        self.assertEqual(self.run_fixture('open("artifact","wb").write(b"a"*10000)',128),0)
        self.assertEqual((self.root/'artifact').stat().st_size,10000)


if __name__ == '__main__': unittest.main()
