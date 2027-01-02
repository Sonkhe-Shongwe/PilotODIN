import copy, tempfile, unittest
from pathlib import Path
import wsl_persistent_linux_receipt as p
from wsl_receipt_publication import publish

WORKER='a'*40

def good():
    return dict(schema=1,operation=p.OP,attempt=1,source=p.SOURCE,tree=p.TREE,harness=p.HARNESS,
                harness_tree=p.HARNESS_TREE,binding=p.BINDING,worker=WORKER,wheel_sha256=p.WHEEL,
                status='PASS',admission=19,groups=p.GROUPS[:],backend=53,receipt_sha256='b'*64,
                scope='OWNER_LOCAL_WSL_SYNTHETIC_NOT_HOSTED_ACCEPTANCE',promotion='HELD',acceptance_credit=0)

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.j=p.Journal(Path(self.temp.name)/'journal.sqlite',good(),WORKER)
        self.addCleanup(self.j.close)
        self.comments=[]
        self.posts=0
    def lookup(self,body):
        return self.comments[0][0] if self.comments and self.comments[0][1]==body else None
    def post(self,body):
        self.posts+=1
        self.comments.append((42,body))
        return 42
    def test_schema(self): self.assertIn(p.MARK,p.receipt_body(good(),WORKER))
    def test_extra(self):
        with self.assertRaisesRegex(ValueError,'RECEIPT_FIELDS'): p.receipt_body(dict(good(),raw_log='secret'),WORKER)
    def test_worker(self):
        with self.assertRaisesRegex(ValueError,'WORKER_PIN'): p.receipt_body(dict(good(),worker='f'*40),WORKER)
    def test_counts(self):
        with self.assertRaisesRegex(ValueError,'RECEIPT_COUNTS'): p.receipt_body(dict(good(),backend=52),WORKER)
    def test_skip(self):
        with self.assertRaisesRegex(ValueError,'RECEIPT_COUNTS'): p.receipt_body(dict(good(),admission=18),WORKER)
    def test_credit(self):
        with self.assertRaisesRegex(ValueError,'RECEIPT_SCOPE'): p.receipt_body(dict(good(),acceptance_credit=1),WORKER)
    def test_group_order(self):
        with self.assertRaisesRegex(ValueError,'RECEIPT_COUNTS'): p.receipt_body(dict(good(),groups=list(reversed(p.GROUPS))),WORKER)
    def test_one_post(self):
        self.assertEqual(publish(self.j,self.lookup,self.post),42)
        self.assertEqual(publish(self.j,self.lookup,self.post),42)
        self.assertEqual(self.posts,1)
    def test_lost_response(self):
        def lost(body): self.post(body); raise OSError('lost')
        with self.assertRaises(OSError): publish(self.j,self.lookup,lost)
        self.assertEqual(self.j.row()[0],'POSTING')
        self.assertEqual(publish(self.j,self.lookup,self.post),42)
        self.assertEqual(self.posts,1)
    def test_unknown_no_replay(self):
        def lost(body): self.posts+=1; raise OSError('lost')
        with self.assertRaises(OSError): publish(self.j,self.lookup,lost)
        with self.assertRaisesRegex(ValueError,'PUBLICATION_UNCERTAIN_NO_REPLAY'): publish(self.j,self.lookup,self.post)
        self.assertEqual(self.posts,1)
    def test_published_drift(self):
        publish(self.j,self.lookup,self.post)
        self.comments.clear()
        with self.assertRaisesRegex(ValueError,'PUBLICATION_UNCERTAIN_NO_REPLAY'): publish(self.j,self.lookup,self.post)
        self.assertEqual(self.posts,1)
    def test_hold(self):
        with self.assertRaisesRegex(ValueError,'PUBLICATION_HELD'): p.Publisher(lambda *args: self.fail('API called'))
    def test_owner_and_target(self):
        old=p.HELD,p.TARGET
        self.addCleanup(lambda: (setattr(p,'HELD',old[0]),setattr(p,'TARGET',old[1])))
        p.HELD=False;p.TARGET={'id':99,'number':88}
        def api(method,path,data=None):
            self.assertEqual(method,'GET')
            if path=='user': return {'id':p.OWNER_ID,'login':'Sonkhe-Shongwe'}
            return {'id':99,'number':88,'state':'open','body':p.ISSUE_MARK,'comments':0}
        self.assertEqual(p.Publisher(api).check(),0)
        with self.assertRaisesRegex(ValueError,'GITHUB_OWNER_REQUIRED'): p.Publisher(lambda *a:{'id':0,'login':'other'}).check()
    def test_journal_conflict(self):
        self.j.close()
        with self.assertRaisesRegex(ValueError,'RECEIPT_CONFLICT'):
            p.Journal(Path(self.temp.name)/'journal.sqlite',dict(good(),receipt_sha256='c'*64),WORKER)

if __name__=='__main__': unittest.main(verbosity=2)
