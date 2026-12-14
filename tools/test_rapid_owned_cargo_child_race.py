import unittest
from types import SimpleNamespace
from rapid_owned_cargo import observe_child_identity
from rapid_owned_engine import exact_helpers, require_child_absent
from pathlib import Path
import os

def refusal(code=5):
    def read(_):
        e=RuntimeError('COMPILER_PROCESS_IMAGE')
        e.winerror=code
        raise e
    return read

class ChildRaceTests(unittest.TestCase):
    def setUp(self):
        self.stats={}
        self.ident=(2,100,os.path.normcase('vctip.exe'))
        self.job=SimpleNamespace(contains=lambda _:True)
        self.identity=SimpleNamespace(pid=lambda _:2,read=lambda _:self.ident)
        self.status=258
        self.wait=lambda *_:self.status

    def observe(self, known=None, *, first=True):
        return observe_child_identity(self.job,2,7,self.identity,self.wait,
                                      known,self.stats,first=first)

    def test_already_exited(self):
        self.status=0
        self.identity.read=refusal()
        self.assertIsNone(self.observe())

    def test_exit_during_image_read(self):
        waits=iter([258,0])
        self.wait=lambda *_:next(waits)
        self.identity.read=refusal(6)
        self.assertIsNone(self.observe())
        self.assertEqual(self.stats,{'6:258:0':1})

    def test_live_refusal_permanently_ineligible(self):
        self.identity.read=refusal()
        known=self.observe()
        self.assertIsNone(known)
        self.assertEqual(self.stats,{'5:258:258':1})
        self.identity.read=lambda _:self.ident
        self.assertIsNone(self.observe(known,first=False))
        self.assertFalse(exact_helpers((2,),{2:(7,known)},Path('vctip.exe'),
                         1,self.job.contains,self.identity.read,self.wait))
        self.status=0
        self.assertIsNone(self.observe(known,first=False))

    def test_known_refusal_revokes_identity(self):
        self.identity.read=refusal()
        self.assertIsNone(self.observe(self.ident,first=False))
        self.assertEqual(self.stats,{'5:258:258':1})

    def test_wrong_pid_refused(self):
        self.identity.pid=lambda _:3
        with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_HANDLE'):
            self.observe()

    def test_membership_refused(self):
        self.job.contains=lambda _:False
        with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_MEMBERSHIP'):
            self.observe()

    def test_active_unknown_membership_rechecked(self):
        self.job.contains=lambda _:False
        with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_MEMBERSHIP'):
            self.observe(None,first=False)

    def test_identity_drift_refused(self):
        for observed in ((3,100,'child'),(2,101,'child')):
            self.identity.read=lambda _:observed
            with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_DRIFT'):
                self.observe(self.ident,first=False)

    def test_other_error_not_suppressed(self):
        def fail(_):raise RuntimeError('COMPILER_PROCESS_BIRTH')
        self.identity.read=fail
        with self.assertRaisesRegex(RuntimeError,'COMPILER_PROCESS_BIRTH'):
            self.observe()

    def test_invalid_wait_refused(self):
        self.status=0xffffffff
        with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_HANDLE'):
            self.observe()

    def test_live_verified_identity(self):
        self.assertEqual(self.observe(),self.ident)
        self.assertEqual(self.observe(self.ident,first=False),self.ident)

    def test_known_identity_preserved_after_exit(self):
        self.status=0
        self.identity.read=refusal()
        self.assertEqual(self.observe(self.ident,first=False),self.ident)

    def test_open_refusal_live_pid_not_absence(self):
        self.job.snapshot=lambda:(2,1,(2,))
        with self.assertRaisesRegex(RuntimeError,'ENGINE_CHILD_OPEN'):
            require_child_absent(self.job,2,10,clock=lambda:0)

if __name__=='__main__':unittest.main(verbosity=2)
