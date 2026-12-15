import unittest
from rapid_owned_compiler_cleanup import cleanup_allowed
class CleanupGateTests(unittest.TestCase):
    def test_gate(self):
        args=dict(root_exit=0,active=(12,),helper_pid=12,total=4,stable_total=4,member=True,identity_match=True,output_match=True)
        self.assertTrue(cleanup_allowed(**args))
        for k,v in [('root_exit',None),('root_exit',1),('active',(12,13)),('active',(13,)),('active',()),('stable_total',5),('member',False),('identity_match',False),('output_match',False)]:
            with self.subTest(k=k,v=v):
                self.assertFalse(cleanup_allowed(**{**args,k:v}))
if __name__=='__main__':unittest.main(verbosity=2)
