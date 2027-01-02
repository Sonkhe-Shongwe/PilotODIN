"""Unexecuted generated-fixture definitions for the held DAI source candidate."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import uuid

import pandas as pd
from backend import autonomous_analysis as aa, persistent_analysis as pa


DIST = 'Investigate the numeric distribution of "x"'
PAIR = 'Investigate pearson correlation between "x" and "y"'
SPEARMAN = 'Investigate spearman correlation between "x" and "y"'
V1 = 'Investigate the median of "x" across "group" groups'
SCOPE = aa.Scope('fixture', 0)


def ask(frame, objective, **overrides):
    controls = dict(current=lambda: SCOPE, admitted=lambda: True,
                    cancelled=lambda: False, before_deadline=lambda: True)
    controls.update(overrides)
    original = frame.copy(deep=True)
    result = aa.investigate(frame, SCOPE, objective, **controls)
    pd.testing.assert_frame_equal(frame, original)
    return result


class ExpandedObjectives(unittest.TestCase):
    def test_distribution_independent_expected_values(self):
        frame = pd.DataFrame({'x': [1., 2., 3., 4., 100., None]})
        result = ask(frame, DIST)
        self.assertEqual(result['status'], 'ready_for_review')
        self.assertEqual(len(result['evidence']), 2)
        self.assertEqual(result['evidence'][1]['facts'],
                         {'matching_rows': 6, 'usable_rows': 5, 'excluded_rows': 1,
                          'min': 1., 'q1': 2., 'median': 3., 'q3': 4., 'max': 100.,
                          'mean': 22., 'outliers_by_iqr': 1})

    def test_pairwise_positive_inverse_and_ties(self):
        for objective in (PAIR, SPEARMAN):
            for ys, expected in [([2., 4., 6., None], 1.),
                                 ([6., 4., 2., None], -1.)]:
                with self.subTest(objective=objective, ys=ys):
                    result = ask(pd.DataFrame({'x': [1., 2., 3., 4.], 'y': ys}), objective)
                    self.assertEqual(result['status'], 'ready_for_review')
                    self.assertEqual(result['evidence'][1]['facts'],
                                     {'matching_rows': 4, 'usable_pairs': 3,
                                      'excluded_rows': 1, 'r': expected})
        # Tied ranks: x ranks 1.5,1.5,3,4; y ranks 1,2.5,2.5,4.
        # The centered rank dot product is 3.75, each squared sum 4.5.
        result = ask(pd.DataFrame({'x': [1.,1.,2.,3.], 'y': [1.,2.,2.,3.]}), SPEARMAN)
        self.assertEqual(result['status'], 'ready_for_review')
        self.assertEqual(result['evidence'][1]['facts']['r'], 0.83333)

    def test_nonfinite_constant_and_insufficient_pairs(self):
        for frame, n in [(pd.DataFrame({'x':[1.,2.,float('inf')], 'y':[2.,4.,6.]}), 2),
                         (pd.DataFrame({'x':[1.,1.,1.], 'y':[2.,4.,6.]}), 3)]:
            result = ask(frame, PAIR)
            self.assertEqual(result['status'], 'ready_for_review')
            self.assertEqual(result['evidence'][1]['facts']['usable_pairs'], n)
            self.assertIsNone(result['evidence'][1]['facts']['r'])
        result = ask(pd.DataFrame({'x':[1.,2.,float('inf'),None]}), DIST)
        self.assertEqual(result['evidence'][1]['facts']['usable_rows'], 2)
        result = ask(pd.DataFrame({'x':[float('nan'),float('inf')]}), DIST)
        self.assertEqual((result['status'], len(result['evidence'])), ('needs_review', 1))

    def test_invalid_fields_methods_and_resource_refusal(self):
        frame = pd.DataFrame({'x':[1,2,3], 'y':[True,False,True], 'record_id':[1,2,3]})
        for objective in (PAIR, DIST.replace('"x"','"y"'),
                          PAIR.replace('"y"','"record_id"'), PAIR.replace('"y"','"x"'),
                          PAIR.replace('pearson','kendall'), DIST+'; delete rows'):
            with self.subTest(objective=objective), patch.object(aa,'execute_step',side_effect=AssertionError('unexpected execution')):
                result=ask(frame,objective)
                self.assertEqual(result['status'],'needs_clarification')
                self.assertEqual(result['evidence'],[])
        with patch.object(aa,'execute_step',side_effect=AssertionError('unexpected execution')):
            self.assertEqual(ask(frame,DIST,admitted=lambda:False)['reason'],'RESOURCE_REFUSED')
            self.assertEqual(ask(frame,DIST,cancelled=lambda:True)['reason'],'CANCELLED')
            self.assertEqual(ask(frame,DIST,before_deadline=lambda:False)['reason'],'DEADLINE')
            self.assertEqual(ask(frame,DIST,current=lambda:aa.Scope('other',1))['reason'],'STALE_SCOPE')

    def test_shape_and_cross_step_count_refusals(self):
        frame=pd.DataFrame({'x':[1.,2.,3.], 'y':[2.,4.,6.]})
        plan=aa.compile_objective(PAIR,frame)
        first=aa.checked(plan.steps[0],aa.execute_step(frame,SCOPE,plan.steps[0]))
        second=aa.execute_step(frame,SCOPE,plan.steps[1])
        second['facts']['r']=1.1
        with self.assertRaises(aa.Refused): aa.checked(plan.steps[1],second)
        second['facts'].update(r=1.,matching_rows=4,excluded_rows=1)
        checked=aa.checked(plan.steps[1],second)
        with self.assertRaises(aa.Refused): aa.coverage(plan,[first,checked])
        self.assertEqual(ask(frame,PAIR,max_steps=1)['reason'],'STEP_BUDGET')

    def test_v1_serialized_shape_and_v2_version_marker(self):
        frame=pd.DataFrame({'x':[1.,2.,3.], 'group':['A','A','B'], 'y':[2.,4.,6.]})
        legacy=pa.prepare(pa.PREFIX+V1,frame)
        self.assertNotIn('tool_version',legacy)
        self.assertEqual(set(legacy['plan']['steps'][0]),
                         {'operation','question','measure','group_by','label','denominator'})
        self.assertEqual(legacy['plan']['kind'],'group_comparison')
        self.assertEqual(pa.tool_version(aa.compile_objective(V1,frame)),'verified-analysis.v1')
        for objective in (DIST,PAIR):
            proposal=pa.prepare(pa.PREFIX+objective,frame)
            self.assertEqual(proposal['tool_version'],'verified-analysis.v2')
            self.assertTrue(pa.selected({'steps':[{'proposal':proposal}]}))


class Closing(sqlite3.Connection):
    def __exit__(self,*args):
        try: return super().__exit__(*args)
        finally: self.close()


class ExpandedJournal(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'fixture.sqlite'
        self.frame=pd.DataFrame({'x':[1.,2.,3.,4.], 'y':[2.,4.,6.,None], 'group':['A','A','B','B']})
        self.run='a'*32
        self.inv='b'*32
        self.tick=0
        objective=pa.PREFIX+PAIR
        with self.connect() as c:
            c.executescript("""CREATE TABLE investigations_v1(id TEXT PRIMARY KEY,project_id TEXT,objective TEXT,dataset_version INTEGER,status TEXT,created_at TEXT,updated_at TEXT);
            CREATE TABLE quality_state(project_id TEXT PRIMARY KEY,current_version INTEGER);
            CREATE TABLE odin_runs(id TEXT PRIMARY KEY,investigation_id TEXT UNIQUE,project_id TEXT,dataset_version INTEGER,status TEXT,max_steps INTEGER,last_error TEXT,stop_reason TEXT,created_at TEXT,updated_at TEXT);
            CREATE TABLE odin_run_steps(id TEXT PRIMARY KEY,run_id TEXT,ordinal INTEGER,intent TEXT,proposal TEXT,status TEXT,evidence_id TEXT,created_at TEXT,UNIQUE(run_id,ordinal));
            CREATE TABLE evidence_v1(id TEXT PRIMARY KEY,investigation_id TEXT,operation TEXT,params TEXT,result TEXT,dataset_version INTEGER,tool_version TEXT,status TEXT,created_at TEXT,execution_key TEXT UNIQUE);""")
            c.execute('INSERT INTO investigations_v1 VALUES (?,?,?,?,?,?,?)',(self.inv,SCOPE.project_id,objective,0,'draft','0','0'))
            c.execute('INSERT INTO quality_state VALUES (?,?)',(SCOPE.project_id,0))
            c.execute('INSERT INTO odin_runs VALUES (?,?,?,?,?,?,?,?,?,?)',(self.run,self.inv,SCOPE.project_id,0,'running',5,None,None,'0','0'))
            c.execute('INSERT INTO odin_run_steps VALUES (?,?,?,?,?,?,?,?)',
                      (self.run+':0',self.run,0,'run_tool',aa.canonical(pa.prepare(objective,self.frame)).decode(),'proposed',None,'0'))

    def connect(self):
        c=sqlite3.connect(self.path,factory=Closing,timeout=1)
        c.row_factory=sqlite3.Row
        return c
    def now(self):
        self.tick+=1
        return str(self.tick)
    def uid(self): return uuid.uuid4().hex
    def current_data(self,project):
        self.assertEqual(project,SCOPE.project_id)
        with self.connect() as c: version=c.execute('SELECT current_version FROM quality_state WHERE project_id=?',(project,)).fetchone()[0]
        return self.frame.copy(deep=True),version
    def require_active_for_write(self,c,project):
        self.assertTrue(c.in_transaction)
        self.assertEqual(project,SCOPE.project_id)
    def advance(self):
        return pa.advance(self.run,storage=self,quality=self,lifecycle=self,deadline=10,clock=lambda:0)
    def rows(self,table):
        with self.connect() as c: return [dict(x) for x in c.execute('SELECT * FROM '+table+' ORDER BY rowid')]
    def update(self,sql):
        with self.connect() as c: c.execute(sql)

    def test_v2_completion_resume_and_immutable_prior(self):
        self.assertTrue(self.advance())
        first=self.rows('evidence_v1')[0]
        self.update("UPDATE odin_runs SET status='interrupted'")
        self.assertFalse(self.advance())
        self.update("UPDATE odin_runs SET status='running'")
        self.assertFalse(self.advance())
        self.assertEqual(self.rows('odin_runs')[0]['status'],'ready_for_review')
        rows=self.rows('evidence_v1')
        self.assertEqual(rows[0],first)
        self.assertEqual([r['tool_version'] for r in rows],['verified-analysis.v2']*2)
        self.assertEqual(json.loads(rows[1]['result'])['facts']['r'],1.)
        for r in rows:
            payload=json.loads(r['result'])
            digest=payload.pop('evidence_id')
            self.assertEqual(hashlib.sha256(aa.canonical(payload)).hexdigest(),digest)

    def test_v1_version_substitution_is_rejected(self):
        self.assertTrue(self.advance())
        self.update("UPDATE evidence_v1 SET tool_version='verified-analysis.v1'")
        with patch.object(aa,'execute_step',side_effect=AssertionError('unexpected calculation')):
            self.assertFalse(self.advance())
        self.assertEqual(self.rows('odin_runs')[0]['status'],'needs_review')
        self.assertEqual(len(self.rows('evidence_v1')),1)

    def test_stale_version_no_new_receipt(self):
        self.assertTrue(self.advance())
        self.update('UPDATE quality_state SET current_version=1')
        with patch.object(aa,'execute_step',side_effect=AssertionError('unexpected calculation')):
            self.assertFalse(self.advance())
        self.assertEqual(self.rows('odin_runs')[0]['status'],'stale')
        self.assertEqual(len(self.rows('evidence_v1')),1)


if __name__=='__main__':
    unittest.main()
