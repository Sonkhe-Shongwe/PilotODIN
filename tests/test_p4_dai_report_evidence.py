"""Synthetic DAI report source tests; definitions only until admitted execution."""
import hashlib
import json
import sqlite3
import unittest
from dataclasses import asdict
from unittest.mock import patch

from backend import autonomous_analysis as aa, persistent_analysis as pa
from backend import dai_report_evidence as dre, reports

PID='a'*32
INV='b'*32
RUN='c'*32
E0='d'*32
E1='e'*32
OBJECTIVE=pa.PREFIX+'Investigate pearson correlation between "x" and "y"'
PLAN=aa.Plan('pairwise_relationship',(
    aa.Step('overview','What is the dataset overview?'),
    aa.RelationshipStep('pairwise_correlation',OBJECTIVE[len(pa.PREFIX):],'x','y',method='pearson')
))


class ReportReceiptProjection(unittest.TestCase):
    def setUp(self):
        self.con=sqlite3.connect(':memory:')
        self.addCleanup(self.con.close)
        self.con.row_factory=sqlite3.Row
        self.con.executescript("""
        CREATE TABLE investigations_v1(id TEXT PRIMARY KEY,project_id TEXT,objective TEXT,dataset_version INTEGER);
        CREATE TABLE quality_versions(project_id TEXT,version INTEGER,PRIMARY KEY(project_id,version));
        CREATE TABLE odin_runs(id TEXT PRIMARY KEY,investigation_id TEXT,project_id TEXT,dataset_version INTEGER,status TEXT,max_steps INTEGER,stop_reason TEXT);
        CREATE TABLE odin_run_steps(id TEXT PRIMARY KEY,run_id TEXT,ordinal INTEGER,intent TEXT,proposal TEXT,status TEXT,evidence_id TEXT);
        CREATE TABLE evidence_v1(id TEXT PRIMARY KEY,investigation_id TEXT,operation TEXT,params TEXT,result TEXT,dataset_version INTEGER,tool_version TEXT,status TEXT,created_at TEXT,execution_key TEXT);
        CREATE TABLE explore_snapshots_v1(id TEXT,project_id TEXT);
        CREATE TABLE experiments(id TEXT,project_id TEXT,config TEXT,results TEXT,final_results TEXT,status TEXT,selected_model TEXT,created_at TEXT);
        CREATE TABLE report_quality_audits_v1(id TEXT,project_id TEXT);
        """)
        self.con.execute('INSERT INTO investigations_v1 VALUES (?,?,?,?)',(INV,PID,OBJECTIVE,0))
        self.con.execute('INSERT INTO quality_versions VALUES (?,?)',(PID,0))
        self.con.execute('INSERT INTO odin_runs VALUES (?,?,?,?,?,?,?)',(RUN,INV,PID,0,'ready_for_review',5,'OBJECTIVE_COVERAGE_VERIFIED'))
        first={'analysis':{'operation':'overview'},'facts':{'rows':4,'columns':2,'missing_cells':1,'exact_duplicate_rows':0}}
        second={'analysis':{'operation':'pairwise_correlation','measure':'x','group_by':'y','method':'pearson'},
                'facts':{'r':-1.0,'matching_rows':4,'usable_pairs':3,'excluded_rows':1}}
        for n,(eid,data) in enumerate(((E0,first),(E1,second))):
            sid=f'{RUN}:{n}'
            body={'scope':{'project_id':PID,'version':0},'objective_kind':'pairwise_relationship','ordinal':n,**data}
            body['evidence_id']=hashlib.sha256(aa.canonical(body)).hexdigest()
            self.con.execute('INSERT INTO odin_run_steps VALUES (?,?,?,?,?,?,?)',(sid,RUN,n,'run_tool',json.dumps(pa.proposal(PLAN,OBJECTIVE,n)),'completed',eid))
            self.con.execute('INSERT INTO evidence_v1 VALUES (?,?,?,?,?,?,?,?,?,?)',(eid,INV,pa.TOOL,aa.canonical(asdict(PLAN.steps[n])).decode(),aa.canonical(body).decode(),0,pa.EXPANDED_TOOL_VERSION,'completed','fixture',sid))

    def collect(self,ids):
        return reports._collect(self.con,PID,'Synthetic report','User narrative',ids)

    def test_negative_coefficient_counts_and_no_data_read(self):
        with patch.object(aa,'execute_step',side_effect=AssertionError('unexpected computation')), patch.object(aa,'compile_objective',side_effect=AssertionError('unexpected frame admission')):
            art=dre.project(self.con,PID,E1)
            summary=art['result']['summary']
            self.assertEqual(summary['Correlation coefficient'],-1.0)
            self.assertEqual((summary['Usable pairs'],summary['Excluded rows']),(3,1))
            self.assertEqual(summary['Investigation coverage'],'Complete plan')
            self.assertIn('not causation',art['result']['note'])
            raw,digest=self.collect([E1,E0])
        self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(),digest)
        report=json.loads(raw)
        self.assertEqual([a['id'] for a in report['evidence']],[E1,E0])
        self.assertEqual(report['dataset_versions'],[0])
        report.update(id='f'*32,revision=1,content_sha256=digest)
        self.assertIn(b'-1.0',reports.render_html(report))
        facts,_,_,_=reports._exhibit_with_disclosure(report['evidence'][0])
        self.assertIn(('Correlation coefficient','-1.0'),facts)
        pdf=reports.render_pdf(report)
        self.assertTrue(pdf.startswith(b'%PDF') and pdf.rstrip().endswith(b'%%EOF'))

    def test_distribution_projection_independent_values(self):
        objective=pa.PREFIX+'Investigate the numeric distribution of "x"'
        plan=aa.Plan('numeric_distribution',(PLAN.steps[0],aa.Step('numeric_distribution',objective[len(pa.PREFIX):],'x')))
        self.con.execute('UPDATE investigations_v1 SET objective=?',(objective,))
        first={'analysis':{'operation':'overview'},'facts':{'rows':6,'columns':1,'missing_cells':1,'exact_duplicate_rows':0}}
        second={'analysis':{'operation':'numeric_distribution','measure':'x'},
                'facts':{'matching_rows':6,'usable_rows':5,'excluded_rows':1,'min':1,'q1':2,'median':3,'q3':4,'max':100,'mean':22,'outliers_by_iqr':1}}
        for n,(eid,data) in enumerate(((E0,first),(E1,second))):
            body={'scope':{'project_id':PID,'version':0},'objective_kind':'numeric_distribution','ordinal':n,**data}
            body['evidence_id']=hashlib.sha256(aa.canonical(body)).hexdigest()
            self.con.execute('UPDATE odin_run_steps SET proposal=? WHERE ordinal=?',(json.dumps(pa.proposal(plan,objective,n)),n))
            self.con.execute('UPDATE evidence_v1 SET params=?,result=? WHERE id=?',(aa.canonical(asdict(plan.steps[n])).decode(),aa.canonical(body).decode(),eid))
        summary=dre.project(self.con,PID,E1)['result']['summary']
        self.assertEqual((summary['Median'],summary['Mean'],summary['IQR outliers'],summary['Excluded rows']),(3,22,1,1))

    def test_partial_completed_step_only(self):
        self.con.execute("UPDATE odin_runs SET status='needs_review',stop_reason='DEADLINE'")
        self.con.execute("UPDATE odin_run_steps SET status='proposed',evidence_id=NULL WHERE ordinal=1")
        self.assertEqual(dre.project(self.con,PID,E0)['result']['summary']['Investigation coverage'],'Partial investigation')
        with self.assertRaises(aa.Refused):dre.project(self.con,PID,E1)

    def test_reject_foreign_version_and_unsettled_run(self):
        with self.assertRaises(aa.Refused):dre.project(self.con,'f'*32,E1)
        self.con.execute("UPDATE odin_runs SET status='running'")
        with self.assertRaises(aa.Refused):dre.project(self.con,PID,E1)
        self.con.execute("UPDATE odin_runs SET status='ready_for_review'")
        self.con.execute("DELETE FROM quality_versions")
        with self.assertRaises(aa.Refused):dre.project(self.con,PID,E1)

    def test_digest_and_cross_step_forgery_rejected(self):
        raw=self.con.execute('SELECT result FROM evidence_v1 WHERE id=?',(E1,)).fetchone()[0]
        data=json.loads(raw)
        data['facts']['r']=1.0
        self.con.execute('UPDATE evidence_v1 SET result=? WHERE id=?',(json.dumps(data),E1))
        with self.assertRaises(aa.Refused):dre.project(self.con,PID,E1)
        data=json.loads(raw)
        data['facts'].update(matching_rows=5,excluded_rows=2)
        data.pop('evidence_id')
        data['evidence_id']=hashlib.sha256(aa.canonical(data)).hexdigest()
        self.con.execute('UPDATE evidence_v1 SET result=? WHERE id=?',(json.dumps(data),E1))
        with self.assertRaises(aa.Refused):dre.project(self.con,PID,E1)

    def test_plan_ordinal_tool_version_and_size_refusals(self):
        checks=[("UPDATE odin_run_steps SET ordinal=7 WHERE ordinal=1",()),
                ("UPDATE evidence_v1 SET tool_version='verified-analysis.v1' WHERE id=?",(E1,)),
                ("UPDATE evidence_v1 SET params=? WHERE id=?",(' '* (pa.MAX_PLAN_BYTES+1),E1)),
                ("UPDATE evidence_v1 SET execution_key='other' WHERE id=?",(E1,)),
                ("UPDATE odin_runs SET stop_reason='DEADLINE'",())]
        for statement,args in checks:
            with self.subTest(statement=statement):
                self.con.execute('SAVEPOINT variant')
                try:
                    self.con.execute(statement,args)
                    with self.assertRaises(aa.Refused):dre.project(self.con,PID,E1)
                finally:self.con.execute('ROLLBACK TO variant');self.con.execute('RELEASE variant')

    def test_unavailable_not_zero_and_saved_projection_not_recomputed(self):
        data=json.loads(self.con.execute('SELECT result FROM evidence_v1 WHERE id=?',(E1,)).fetchone()[0])
        data['facts']['r']=None
        data.pop('evidence_id')
        data['evidence_id']=hashlib.sha256(aa.canonical(data)).hexdigest()
        self.con.execute('UPDATE evidence_v1 SET result=? WHERE id=?',(aa.canonical(data).decode(),E1))
        raw,digest=self.collect([E1])
        self.assertEqual(json.loads(raw)['evidence'][0]['result']['summary']['Correlation coefficient'],'Unavailable')
        self.con.execute('INSERT INTO quality_versions VALUES (?,?)',(PID,1))
        self.assertEqual(self.collect([E1]),(raw,digest))
        self.con.execute("UPDATE evidence_v1 SET result='{}' WHERE id=?",(E1,))
        with self.assertRaises(reports.ReportError):self.collect([E1])
        self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(),digest)

    def test_escaped_labels_in_shared_exhibit(self):
        raw,digest=self.collect([E1])
        report=json.loads(raw)
        report.update(id='f'*32,revision=1,content_sha256=digest)
        report['evidence'][0]['result']['summary']['Measure']='<script>alert(1)</script>'
        html=reports.render_html(report)
        self.assertNotIn(b'<script>alert(1)</script>',html)
        self.assertIn(b'&lt;script&gt;alert(1)&lt;/script&gt;',html)


if __name__=='__main__':
    unittest.main()
