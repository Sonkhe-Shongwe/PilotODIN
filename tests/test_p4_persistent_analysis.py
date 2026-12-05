"""Real disposable SQLite transactions; trusted host dependencies are doubles."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import uuid

import pandas as pd
from backend import persistent_analysis as pa, autonomous_analysis as aa, verified_answers as va


class Closing(sqlite3.Connection):
    def __exit__(self,*args):
        try:return super().__exit__(*args)
        finally:self.close()


class PersistentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'fixture.sqlite'
        self.frame=pd.DataFrame({'Premium':[20.,None,40.,50.],'Outcome':['Yes','No','Yes',None]})
        self.original=self.frame.copy(deep=True)
        self.objective='Deterministic: Investigate whether missing "Premium" values are associated with "Outcome".'
        self.run_id='a'*32;self.inv_id='b'*32;self.project='fixture';self.version=0;self.tick=0
        with self.connect() as c:
            c.executescript('''CREATE TABLE investigations_v1(id TEXT PRIMARY KEY,project_id TEXT,objective TEXT,dataset_version INTEGER,status TEXT,created_at TEXT,updated_at TEXT);
            CREATE TABLE quality_state(project_id TEXT PRIMARY KEY,current_version INTEGER);
            CREATE TABLE odin_runs(id TEXT PRIMARY KEY,investigation_id TEXT UNIQUE,project_id TEXT,dataset_version INTEGER,status TEXT,max_steps INTEGER,last_error TEXT,stop_reason TEXT,created_at TEXT,updated_at TEXT);
            CREATE TABLE odin_run_steps(id TEXT PRIMARY KEY,run_id TEXT,ordinal INTEGER,intent TEXT,proposal TEXT,status TEXT,evidence_id TEXT,created_at TEXT,UNIQUE(run_id,ordinal));
            CREATE TABLE evidence_v1(id TEXT PRIMARY KEY,investigation_id TEXT,operation TEXT,params TEXT,result TEXT,dataset_version INTEGER,tool_version TEXT,status TEXT,created_at TEXT,execution_key TEXT UNIQUE);''')
            c.execute('INSERT INTO investigations_v1 VALUES (?,?,?,?,?,?,?)',(self.inv_id,self.project,self.objective,0,'draft','0','0'))
            c.execute('INSERT INTO quality_state VALUES (?,?)',(self.project,0))
            c.execute('INSERT INTO odin_runs VALUES (?,?,?,?,?,?,?,?,?,?)',(self.run_id,self.inv_id,self.project,0,'running',5,None,None,'0','0'))
            p=pa.prepare(self.objective,self.frame)
            c.execute('INSERT INTO odin_run_steps VALUES (?,?,?,?,?,?,?,?)',(self.run_id+':0',self.run_id,0,'run_tool',aa.canonical(p).decode(),'proposed',None,'0'))

    def connect(self):
        c=sqlite3.connect(self.path,factory=Closing,timeout=1);c.row_factory=sqlite3.Row;return c

    def now(self):self.tick+=1;return str(self.tick)
    def uid(self):return uuid.uuid4().hex
    def current_data(self,project):
        self.assertEqual(project,self.project)
        with self.connect() as c:v=c.execute('SELECT current_version FROM quality_state WHERE project_id=?',(project,)).fetchone()[0]
        return self.frame.copy(deep=True),v
    def require_active_for_write(self,c,project):
        self.assertTrue(c.in_transaction);self.assertEqual(project,self.project)
    def advance(self,**kw):
        args=dict(storage=self,quality=self,lifecycle=self,deadline=10,clock=lambda:0)
        args.update(kw);return pa.advance(self.run_id,**args)
    def update(self,sql,args=()):
        with self.connect() as c:c.execute(sql,args)
    def rows(self,table):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM '+table+' ORDER BY rowid')]
    def status(self):return self.rows('odin_runs')[0]['status']
    def tearDown(self):pd.testing.assert_frame_equal(self.original,self.frame)

    def test_persistent_completion_and_reopen(self):
        self.assertTrue(self.advance());self.assertTrue(self.advance());self.assertFalse(self.advance())
        self.assertEqual(self.status(),'ready_for_review')
        e=self.rows('evidence_v1');s=self.rows('odin_run_steps')
        self.assertEqual(len(e),3);self.assertEqual([x['evidence_id'] for x in s],[x['id'] for x in e])
        self.assertEqual([x['status'] for x in s],['completed']*3)
        result=pa.json.loads(e[-1]['result']);self.assertEqual(result['facts']['groups'][0]['percent'],100)
        self.assertFalse(self.advance());self.assertEqual(self.rows('evidence_v1'),e)

    def test_interruption_resumes_next_pending_step(self):
        self.assertTrue(self.advance());first=self.rows('evidence_v1')[0]
        self.update("UPDATE odin_runs SET status='interrupted'");self.assertFalse(self.advance())
        self.update("UPDATE odin_runs SET status='running'")
        with patch.object(va,'answer',wraps=va.answer) as calls:
            self.assertTrue(self.advance());self.assertFalse(self.advance())
        self.assertEqual(calls.call_count,2);self.assertEqual(self.rows('evidence_v1')[0],first)
        self.assertEqual(self.status(),'ready_for_review')

    def test_cancel_during_calculation_does_not_publish(self):
        actual=va.answer
        def calc(*args):
            result=actual(*args);self.update("UPDATE odin_runs SET status='cancelled'");return result
        with patch.object(va,'answer',side_effect=calc):self.assertFalse(self.advance())
        self.assertEqual(self.status(),'cancelled');self.assertEqual(self.rows('evidence_v1'),[])

    def test_stale_during_calculation_does_not_publish(self):
        actual=va.answer
        def calc(*args):
            result=actual(*args);self.update('UPDATE quality_state SET current_version=1');return result
        with patch.object(va,'answer',side_effect=calc):self.assertFalse(self.advance())
        self.assertEqual(self.status(),'stale');self.assertEqual(self.rows('evidence_v1'),[])

    def test_archive_refusal_rolls_back(self):
        with patch.object(self,'require_active_for_write',side_effect=ValueError('archived')):self.assertFalse(self.advance())
        self.assertEqual(self.status(),'needs_review');self.assertEqual(self.rows('evidence_v1'),[])

    def test_budget_preserves_partial(self):
        self.update('UPDATE odin_runs SET max_steps=1');self.assertFalse(self.advance())
        self.assertEqual(self.status(),'needs_review');self.assertEqual(len(self.rows('evidence_v1')),1)
        self.update("UPDATE odin_runs SET status='running'")
        with patch.object(va,'answer',side_effect=AssertionError('unexpected replay')):self.assertFalse(self.advance())
        self.assertEqual(len(self.rows('evidence_v1')),1)

    def test_deadline_before_computation(self):
        with patch.object(va,'answer',side_effect=AssertionError('unexpected call')):self.assertFalse(self.advance(deadline=0))
        self.assertEqual(self.status(),'needs_review');self.assertEqual(self.rows('evidence_v1'),[])

    def test_corrupt_prior_receipt_refuses(self):
        self.assertTrue(self.advance());e=self.rows('evidence_v1')[0]
        result=pa.json.loads(e['result']);result['facts']['rows']=99
        self.update('UPDATE evidence_v1 SET result=?',(pa.json.dumps(result),))
        with patch.object(va,'answer',side_effect=AssertionError('unexpected call')):self.assertFalse(self.advance())
        self.assertEqual(self.status(),'needs_review');self.assertEqual(len(self.rows('evidence_v1')),1)

    def test_foreign_receipt_refuses(self):
        self.assertTrue(self.advance());self.update("UPDATE evidence_v1 SET investigation_id='foreign'")
        with patch.object(va,'answer',side_effect=AssertionError('unexpected call')):self.assertFalse(self.advance())
        self.assertEqual(self.status(),'needs_review')

    def test_plan_drift_refuses(self):
        self.update('UPDATE investigations_v1 SET objective=?',(self.objective.replace('Outcome','Premium'),))
        with patch.object(va,'answer',side_effect=AssertionError('unexpected call')):self.assertFalse(self.advance())
        self.assertEqual(self.status(),'needs_review');self.assertEqual(self.rows('evidence_v1'),[])

    def test_failed_insert_rolls_back_both_evidence_and_step(self):
        self.update("CREATE TRIGGER reject_step BEFORE UPDATE ON odin_run_steps BEGIN SELECT RAISE(ABORT,'test rollback'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.advance()
        self.assertEqual(self.rows('evidence_v1'),[]);self.assertEqual(self.rows('odin_run_steps')[0]['status'],'proposed')

    def test_explicit_mode_and_unsupported_objective(self):
        self.assertFalse(pa.requested('Investigate sales'))
        with self.assertRaises(aa.Refused):pa.prepare('Deterministic: delete records',self.frame)
        p=pa.prepare(self.objective,self.frame)
        self.assertTrue(pa.selected({'steps':[{'proposal':p}]}))
        self.assertFalse(pa.selected({'steps':[{'proposal':{'tool':'overview'}}]}))


if __name__=='__main__':unittest.main()
