import os
import unittest
from pathlib import Path
from rapid_owned_engine import exact_helpers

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

if __name__=='__main__':unittest.main()
