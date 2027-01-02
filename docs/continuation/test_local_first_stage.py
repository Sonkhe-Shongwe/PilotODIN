import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from local_first_stage import stage, entries, safe_name, BRANCH

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.git('init','-b',BRANCH)
        self.git('config','user.email','test@example.invalid')
        self.git('config','user.name','Test')
        (self.root/'backend').mkdir()
        (self.root/'backend/a.py').write_bytes(b'x=1\r\n')
        (self.root/'.gitignore').write_text('.pilotodin-local/\n')
        (self.root/'.pilotodin-local').mkdir()
        self.git('add','.')
        self.git('commit','-m','candidate')
        self.c = self.git('rev-parse','HEAD')
        self.t = self.git('rev-parse','HEAD^{tree}')
        self.s = {'task':{'local_first_migration':{'hosted_activation':'SUSPENDED_DURING_MIGRATION','m03':{'candidate':self.c,'tree':self.t,'source_tree_verified':True}}},'pending_runs':[],'pending_operations':[],'operation':{'state':'RECONCILED'},'authority':{'restricted_active':[]}}
        self.update()
    def tearDown(self): self.tmp.cleanup()
    def git(self,*a): return subprocess.check_output(['git',*a],cwd=self.root,stderr=subprocess.DEVNULL,text=True).strip()
    def update(self):
        (self.root/'CONTINUATION_STATE.json').write_text(json.dumps(self.s))
        self.git('add','CONTINUATION_STATE.json'); self.git('commit','-m','state'); self.h=self.git('rev-parse','HEAD')
    def go(self): return stage(self.root,self.h,self.c,self.t)
    def test_exact_source_stage(self):
        r=self.go(); self.assertEqual(r['files'],1); self.assertFalse(r['executionAuthorised']); self.assertEqual(self.git('status','--porcelain'),''); self.assertEqual((self.root/r['workspace']/'source/backend/a.py').read_bytes(),b'x=1\r\n')
    def test_fresh_workspace(self): self.assertNotEqual(self.go()['workspace'],self.go()['workspace'])
    def test_dirty(self):
        (self.root/'backend/a.py').write_text('changed'); self.assertRaisesRegex(ValueError,'LIVE_CHECKOUT',self.go)
    def test_wrong_tree(self): self.assertRaisesRegex(ValueError,'CANDIDATE_SCOPE',stage,self.root,self.h,self.c,'f'*40)
    def test_pending(self): self.s['pending_runs']=[1]; self.update(); self.assertRaisesRegex(ValueError,'UNRECONCILED',self.go)
    def test_halt(self): self.s['task']['owner_directed_halt']={'status':'OWNER_STOP'}; self.update(); self.assertRaisesRegex(ValueError,'OWNER_STOP',self.go)
    def test_path_guards(self):
        for p in ('backend/../a','backend/CON.txt','backend/.env.local','frontend/node_modules/x','backend/a:foo','backend/a.','other/a'):
            with self.subTest(p=p): self.assertRaises(ValueError,safe_name,p)
    def test_case_collisions(self):
        row=lambda p:b'100644 blob '+b'a'*40+b' 1\t'+p+b'\0'
        self.assertRaisesRegex(ValueError,'CASE_COLLISION',entries,row(b'backend/A/x')+row(b'backend/a/y'))
    def test_symlink_tree_entry(self): self.assertRaisesRegex(ValueError,'SOURCE_ENTRY',entries,b'120000 blob '+b'a'*40+b' 1\tbackend/x\0')

if __name__=='__main__': unittest.main()
