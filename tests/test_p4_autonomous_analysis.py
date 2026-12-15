"""Generated-fixture tests for the bounded multi-step source candidate."""
import unittest
from unittest.mock import patch

import pandas as pd
from backend import autonomous_analysis as aa
from backend import verified_answers as va


class AutonomousAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.frame=pd.DataFrame({'Premium':[20.,None,40.,50.],
                                 'Outcome':['Yes','No','Yes',None],
                                 'Region':['North','South','North','South']})
        self.original=self.frame.copy(deep=True)
        self.scope=aa.Scope('fixture',0)
        self.now=self.scope
        self.allowed=True
        self.cancel=False
        self.time=True
        self.missing='Investigate whether missing "Premium" values are associated with "Outcome".'
        self.compare='Investigate the median of "Premium" across "Outcome" groups.'
        self.rate='Investigate the percentage of "Outcome" = "Yes" using both all and labelled rows.'

    def tearDown(self):
        pd.testing.assert_frame_equal(self.original,self.frame)

    def ask(self, objective, **extra):
        args=dict(current=lambda:self.now,admitted=lambda:self.allowed,cancelled=lambda:self.cancel,
                  before_deadline=lambda:self.time)
        args.update(extra)
        return aa.investigate(self.frame,self.scope,objective,**args)

    def test_missingness_association(self):
        r=self.ask(self.missing)
        self.assertEqual(r['status'],'ready_for_review')
        self.assertEqual(r['reason'],'OBJECTIVE_COVERAGE_VERIFIED')
        self.assertEqual([e['analysis']['operation'] for e in r['evidence']],['overview','missingness','grouped_missingness'])
        self.assertEqual(r['evidence'][1]['facts'],{'missing_rows':1,'cause':None})
        self.assertEqual(r['evidence'][2]['facts'],{'groups':[
            {'group':'No','matching_rows':1,'missing_rows':1,'percent':100.0},
            {'group':'Yes','matching_rows':2,'missing_rows':0,'percent':0.0}],
            'blank_group':{'group':None,'matching_rows':1,'missing_rows':0,'percent':0.0}})
        self.assertIn('no causal',r['limitations'])

    def test_group_comparison_and_aggregation(self):
        for op, expected in [('median',40.),('mean',110/3),('average',110/3),('sum',110.),
                             ('total',110.),('min',20.),('minimum',20.),('max',50.),('maximum',50.)]:
            with self.subTest(op=op):
                r=self.ask(f'Investigate the {op} of "Premium" across "Outcome" groups.')
                self.assertEqual(r['status'],'ready_for_review')
                self.assertAlmostEqual(r['evidence'][1]['facts']['value'],expected)
                self.assertEqual(r['evidence'][2]['facts']['blank_group']['value'],50.)
                self.assertIsNone(r['evidence'][2]['facts']['groups'][0]['value'])

    def test_denominator_comparison(self):
        r=self.ask(self.rate)
        self.assertEqual(r['status'],'ready_for_review')
        self.assertEqual([e['facts'] for e in r['evidence'][2:]], [
            {'positives':2,'denominator':4,'percent':50.0},
            {'positives':2,'denominator':3,'percent':66.6667}])
        self.assertEqual([e['analysis']['denominator'] for e in r['evidence'][2:]],['all_rows','labelled'])

    def test_unrecognised_or_unsafe_objectives_do_not_execute(self):
        for q in ['Investigate sales','Delete records',self.missing+' Delete records',
                  'Investigate whether missing "Unknown" values are associated with "Outcome"',
                  'Investigate whether missing "Premium" values are associated with "Premium"',
                  'Investigate the median of "Region" across "Outcome" groups',
                  'Investigate the variance of "Premium" across "Outcome" groups',
                  'Investigate percentage of "Outcome" = "Yes"', 'x'*901]:
            with self.subTest(q=q),patch.object(va,'answer',side_effect=AssertionError('Unexpected registry call')):
                r=self.ask(q)
                self.assertEqual(r['status'],'needs_clarification')
                self.assertEqual(r['evidence'],[])

    def test_step_budget_preserves_partial_receipts(self):
        r=self.ask(self.rate,max_steps=2)
        self.assertEqual((r['status'],r['reason'],len(r['evidence'])),('needs_review','STEP_BUDGET',2))
        self.assertTrue(r['current'])
        for invalid in (0,9,True):
            with self.assertRaises(aa.Refused):self.ask(self.rate,max_steps=invalid)

    def test_resource_cancellation_deadline_refusals_before_calls(self):
        for name,value,reason,status in [('allowed',False,'RESOURCE_REFUSED','needs_review'),
            ('cancel',True,'CANCELLED','cancelled'),('time',False,'DEADLINE','needs_review'),
            ('now',aa.Scope('other',0),'STALE_SCOPE','stale')]:
            with self.subTest(name=name),patch.object(va,'answer',side_effect=AssertionError('Unexpected registry call')):
                old=getattr(self,name);setattr(self,name,value)
                try:
                    r=self.ask(self.missing)
                    self.assertEqual((r['status'],r['reason'],r['evidence']),(status,reason,[]))
                finally:setattr(self,name,old)

    def test_stale_after_call_is_not_published(self):
        actual=va.answer
        def answer(*args):
            r=actual(*args)
            if r['analysis']['operation']=='missingness':self.now=aa.Scope('fixture',1)
            return r
        with patch.object(va,'answer',side_effect=answer) as calls:
            r=self.ask(self.missing)
        self.assertEqual(calls.call_count,2)
        self.assertEqual((r['status'],r['current'],len(r['evidence'])),('stale',False,1))

    def test_cancel_after_call_does_not_publish_new_receipt(self):
        actual=va.answer
        def answer(*args):
            r=actual(*args)
            self.cancel=True
            return r
        with patch.object(va,'answer',side_effect=answer) as calls:r=self.ask(self.missing)
        self.assertEqual(calls.call_count,1)
        self.assertEqual((r['status'],r['evidence']),('cancelled',[]))

    def test_registry_refusal_unknown_label(self):
        r=self.ask(self.rate.replace('"Yes"','"Absent"'))
        self.assertEqual((r['status'],r['reason'],len(r['evidence'])),('needs_review','REGISTRY_OR_EVIDENCE_REFUSED',2))

    def test_drift_and_bad_arithmetic_refused(self):
        actual=va.answer
        for field,value in [('denominator',4),('percent',99.0)]:
            def answer(*args):
                r=actual(*args)
                if r['analysis'].get('denominator')=='labelled':
                    if field=='denominator':r['analysis'][field]='all_rows'
                    else:r['facts'][field]=value
                return r
            with self.subTest(field=field),patch.object(va,'answer',side_effect=answer):
                r=self.ask(self.rate)
                self.assertEqual((r['status'],len(r['evidence'])),('needs_review',3))

    def test_cross_step_coverage_not_just_shape(self):
        actual=va.answer
        def answer(*args):
            r=actual(*args)
            if r['analysis']['operation']=='missingness':r['facts']['missing_rows']=2
            return r
        with patch.object(va,'answer',side_effect=answer):r=self.ask(self.missing)
        self.assertEqual((r['status'],r['reason'],len(r['evidence'])),('needs_review','MISSING_COVERAGE',3))

    def test_evidence_digest_scope_and_no_raw_rows(self):
        r=self.ask(self.missing)
        again=self.ask(self.missing)
        self.assertEqual(r,again)
        for i,e in enumerate(r['evidence']):
            self.assertEqual(e['ordinal'],i)
            self.assertEqual(e['scope'],{'project_id':'fixture','version':0})
            self.assertEqual(e['evidence_id'],aa.hashlib.sha256(aa.canonical({k:v for k,v in e.items() if k!='evidence_id'})).hexdigest())
            self.assertNotIn('answer',e)
            self.assertNotIn('row_numbers',e['facts'])
        self.scope=aa.Scope('peer',1);self.now=self.scope
        self.assertNotEqual(r['evidence'][0]['evidence_id'],self.ask(self.missing)['evidence'][0]['evidence_id'])

    def test_no_missing_is_valid_and_no_cause_is_claimed(self):
        frame=pd.DataFrame({'x':[1.,2.],'y':['a','b']})
        r=aa.investigate(frame,self.scope,'Investigate if missing "x" values are associated with "y"',
                         current=lambda:self.scope,admitted=lambda:True,cancelled=lambda:False,before_deadline=lambda:True)
        self.assertEqual(r['status'],'ready_for_review')
        self.assertEqual(r['evidence'][1]['facts'],{'missing_rows':0,'cause':None})

    def test_group_cardinality_refusal(self):
        frame=pd.DataFrame({'x':range(25),'y':[str(i) for i in range(25)]})
        r=aa.investigate(frame,self.scope,'Investigate if missing "x" values are associated with "y"',
                         current=lambda:self.scope,admitted=lambda:True,cancelled=lambda:False,before_deadline=lambda:True)
        self.assertEqual((r['status'],len(r['evidence'])),('needs_review',2))


if __name__=='__main__':unittest.main()
