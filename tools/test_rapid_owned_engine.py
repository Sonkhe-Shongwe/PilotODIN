import os
import unittest
from pathlib import Path
from rapid_owned_engine import exact_helpers, observe_engine_child, root_completion

class HelperPolicy(unittest.TestCase):
    def test_exact_set(self):
        helper=Path('vctip.exe');ident=(2,20,os.path.normcase(str(helper)))
        witnesses={2:(200,ident),3:(300,(3,21,'other.exe'))}
        reads={200:ident,300:witnesses[3][1]}
        member=lambda h:True
        read=lambda h:reads[h]
        wait=lambda h,t:258 if h==200 else 0
        def check(ids=(2,),w=witnesses,m=member,r=read,wt=wait,birth=10):
            return exact_helpers(ids,w,helper,birth,m,r,wt)
        self.assertTrue(check())
        self.assertFalse(check(ids=()))
        self.assertFalse(check(ids=(2,2)))
        self.assertFalse(check(ids=(2,4)))
        self.assertFalse(check(ids=(2,3)))
        self.assertFalse(check(m=lambda h:False))
        self.assertFalse(check(r=lambda h:(2,21,ident[2])))
        self.assertFalse(check(wt=lambda h,t:258))
        self.assertFalse(check(birth=21))
        self.assertFalse(check(w={2:(200,None)}))
    def test_multiple_exact(self):
        helper=Path('vctip.exe');name=os.path.normcase(str(helper))
        witnesses={2:(200,(2,20,name)),3:(300,(3,21,name))}
        self.assertTrue(exact_helpers((2,3),witnesses,helper,10,lambda h:True,
            lambda h:witnesses[h//100][1],lambda h,t:258))

class ObservationPolicy(unittest.TestCase):
    def test_root_completion_is_independent(self):
        self.assertIsNone(root_completion(lambda h,t:258,lambda h:99,200))
        self.assertEqual(root_completion(lambda h,t:0,lambda h:0,200),0)
        with self.assertRaisesRegex(RuntimeError,'ENGINE_COMPILER_NONZERO'):
            root_completion(lambda h,t:0,lambda h:1,200)
        with self.assertRaisesRegex(RuntimeError,'ENGINE_ROOT_WAIT'):
            root_completion(lambda h,t:0xffffffff,lambda h:0,200)
    def test_unknown_permanent_and_no_termination(self):
        from types import SimpleNamespace
        status=[258];calls=[];stats={}
        def refusal(h):
            calls.append(h)
            e=RuntimeError('COMPILER_PROCESS_IMAGE');e.winerror=31;raise e
        identity=SimpleNamespace(pid=lambda h:2,read=refusal)
        job=SimpleNamespace(contains=lambda h:True)
        wait=lambda h,t:status[0]
        self.assertIsNone(observe_engine_child(job,2,200,identity,wait,None,stats,first=True))
        self.assertEqual(stats,{'31:258:258':1})
        identity.read=lambda h:(2,20,'vctip.exe')
        self.assertIsNone(observe_engine_child(job,2,200,identity,wait,None,stats,first=False))
        self.assertFalse(exact_helpers((2,),{2:(200,None)},Path('vctip.exe'),10,job.contains,identity.read,wait))
        status[0]=0
        self.assertIsNone(observe_engine_child(job,2,200,identity,wait,None,stats,first=False))
        self.assertEqual(calls,[200])
    def test_refusal_at_exit_and_drift(self):
        from types import SimpleNamespace
        statuses=iter((258,0));stats={}
        def refusal(h):
            e=RuntimeError('COMPILER_PROCESS_IMAGE');e.winerror=6;raise e
        identity=SimpleNamespace(pid=lambda h:2,read=refusal)
        job=SimpleNamespace(contains=lambda h:True)
        self.assertIsNone(observe_engine_child(job,2,200,identity,lambda h,t:next(statuses),None,stats,first=True))
        self.assertEqual(stats,{'6:258:0':1})
        identity.read=lambda h:(2,21,'other')
        with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_DRIFT'):
            observe_engine_child(job,2,200,identity,lambda h,t:258,(2,20,'other'),{},first=False)
        with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_HANDLE'):
            observe_engine_child(job,3,200,identity,lambda h,t:258,None,{},first=True)
        job.contains=lambda h:False
        with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_MEMBERSHIP'):
            observe_engine_child(job,2,200,identity,lambda h,t:258,None,{},first=True)
    def test_known_refusal_revokes_eligibility(self):
        from types import SimpleNamespace
        def refusal(h):raise RuntimeError('COMPILER_PROCESS_IMAGE')
        identity=SimpleNamespace(pid=lambda h:2,read=refusal)
        job=SimpleNamespace(contains=lambda h:True)
        self.assertIsNone(observe_engine_child(job,2,200,identity,lambda h,t:258,(2,20,'vctip.exe'),{},first=False))

if __name__=='__main__':unittest.main()
