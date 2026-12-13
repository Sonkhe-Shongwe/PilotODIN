import unittest
from types import SimpleNamespace
from rapid_owned_cargo import child_exited, observe_child_identity

def missing(_):raise RuntimeError('COMPILER_PROCESS_IMAGE')
def other(_):raise RuntimeError('COMPILER_PROCESS_BIRTH')

class ChildRaceTests(unittest.TestCase):
    def test_already_exited(self):
        job=SimpleNamespace(snapshot=lambda:(2,0,()))
        self.assertIsNone(observe_child_identity(job,2,7,lambda *_:0,missing))
    def test_exit_during_image_read(self):
        waits=iter([258,0,0]);job=SimpleNamespace(snapshot=lambda:(2,0,()))
        self.assertIsNone(observe_child_identity(job,2,7,lambda *_:next(waits),missing))
    def test_live_image_failure_refused(self):
        job=SimpleNamespace(snapshot=lambda:(2,1,(2,)))
        with self.assertRaisesRegex(RuntimeError,'COMPILER_PROCESS_IMAGE'):
            observe_child_identity(job,2,7,lambda *_:258,missing)
    def test_pid_still_active_refused(self):
        job=SimpleNamespace(snapshot=lambda:(2,1,(2,)))
        with self.assertRaisesRegex(RuntimeError,'COMPILER_PROCESS_IMAGE'):
            observe_child_identity(job,2,7,lambda *_:0,missing)
    def test_second_sample_drift_refused(self):
        samples=iter([(2,0,()),(2,1,(2,))]);job=SimpleNamespace(snapshot=lambda:next(samples))
        self.assertFalse(child_exited(job,2,7,lambda *_:0))
    def test_known_identity_preserved_after_exit(self):
        ident=(2,100,'child');job=SimpleNamespace(snapshot=lambda:(2,0,()))
        self.assertEqual(observe_child_identity(job,2,7,lambda *_:0,missing,ident),ident)
    def test_wrong_identity_refused(self):
        job=SimpleNamespace(snapshot=lambda:(2,1,(2,)))
        for observed in ((3,100,'child'),(2,101,'child')):
            with self.assertRaisesRegex(RuntimeError,'CARGO_CHILD_DRIFT'):
                observe_child_identity(job,2,7,lambda *_:258,lambda _:observed,(2,100,'child'))
    def test_other_error_not_suppressed(self):
        waits=iter([258,0,0]);job=SimpleNamespace(snapshot=lambda:(2,0,()))
        with self.assertRaisesRegex(RuntimeError,'COMPILER_PROCESS_BIRTH'):
            observe_child_identity(job,2,7,lambda *_:next(waits),other)
    def test_live_verified_identity(self):
        job=SimpleNamespace(snapshot=lambda:(2,1,(2,)))
        self.assertEqual(observe_child_identity(job,2,7,lambda *_:258,lambda _:(2,100,'child')),(2,100,'child'))

if __name__=='__main__':unittest.main(verbosity=2)
