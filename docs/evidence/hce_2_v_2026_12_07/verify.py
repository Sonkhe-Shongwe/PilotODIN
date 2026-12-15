"""HCE-2-V independent bounded synthetic witness; not production integration."""
import dataclasses as dc
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
import types
import unittest
from unittest.mock import patch
from contextlib import ExitStack
import pandas as pd
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
PINS = {
    'backend/analytical_intent_contract.py':'62754a19cd38d7204839e07c1ad7251a8b4ab46a',
    'backend/verified_answers.py':'18ff423efa06d8106029b49b43a30b07b59cca05',
    'backend/baseline_verified_answers.py':'273bc8fbe6971c9fbb51389dfdc62c6543b2fa79',
    'extracts/analytics.py':'e4f1551268f1c241caab0903e127670f6194afb0',
    'extracts/autonomous_analysis.py':'10ce0178fbea904574bf6f1416339683b3f36c90',
    'extracts/autonomy.py':'6fb785fa504e5f10e1b9bb75bffa08cfc6b938e5',
    'extracts/explore_filters.py':'51aa0739bacabd4e760982de9f3c686f468f7eda',
    'extracts/persistent_analysis.py':'792757178137b7ce56421f52f7d7ccb399936dbe',
    'extracts/resource_autonomy.py':'d1124ea743b62d01bddd8eb7f4a5b9fe8f6ec0e7',
}
def git_hash(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
for name, sha in PINS.items():
    assert git_hash((ROOT/name).read_bytes()) == sha, name
print('SOURCE IDENTITIES 9/9; Python',sys.version.split()[0], 'pandas',pd.__version__,'numpy',np.__version__,flush=True)

def audit(event,args):
    if event.startswith(('socket.','subprocess.')) or event in ('os.system','os.posix_spawn','os.exec','ctypes.dlopen'):
        raise RuntimeError('BLOCKED_SIDE_EFFECT:'+event)
sys.addaudithook(audit)

def blocked(*args,**kwargs):
    raise AssertionError('UNEXPECTED_EXECUTION_OR_STORAGE')

def package_module(name):
    m=types.ModuleType(name); m.__package__='backend'; sys.modules[name]=m
    return m
pkg=types.ModuleType('backend');pkg.__path__=[str(ROOT/'backend')];sys.modules['backend']=pkg
storage=package_module('backend.storage');storage.latest_version_training=blocked
admission=package_module('backend.resource_admission');admission.Operation=object

def load(name,path,**injected):
    spec=importlib.util.spec_from_file_location('backend.'+name,ROOT/path)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m
    m.__dict__.update(injected);spec.loader.exec_module(m);return m
analytics=load('analytics','extracts/analytics.py',pd=pd,np=np)
filters=load('explore_filters','extracts/explore_filters.py')
va=load('verified_answers','backend/verified_answers.py')
base=load('baseline_verified_answers','backend/baseline_verified_answers.py')
aa=load('autonomous_analysis','extracts/autonomous_analysis.py')
auto=load('autonomy','extracts/autonomy.py',re=re)
pa=load('persistent_analysis','extracts/persistent_analysis.py')
ra=load('resource_autonomy','extracts/resource_autonomy.py')
c=load('analytical_intent_contract','backend/analytical_intent_contract.py')

D=c.Disposition
F=pd.DataFrame({'Zone':['east','west','east',None], 'Yield':[12.,np.nan,20.,8.],
                'Cost':[2.,4.,6.,8.], 'A Cost':[1.,3.,5.,7.],
                'B Cost':[2.,3.,4.,5.], 'Flag':[True,False,True,False],
                'Batch ID':[101,102,103,104], 'Status':['ripe','raw','ripe',None]})
# Independent ordered schema witness: no calls into candidate/host encoder.
T=[('Zone','categorical'),('Yield','numeric'),('Cost','numeric'),('A Cost','numeric'),
   ('B Cost','numeric'),('Flag','numeric'),('Batch ID','numeric'),('Status','categorical')]
def sha(raw): return hashlib.sha256(raw).hexdigest()
def schema_hash(pairs):
    return sha(json.dumps([{'name':n,'type':t} for n,t in pairs],ensure_ascii=False,separators=(',',':')).encode())
def binding(q, **kwargs):
    defaults=dict(project='greenhouse',version=7,snapshot_sha256='a'*64,schema_sha256=schema_hash(T),
        objective_sha256=sha(q.encode()),permission_sha256='b'*64,request_mode='assistant',
        selected_provider='explicit-local',cloud_intent=False,continuation=False)
    defaults.update(kwargs);return c.Binding(**defaults)

class Checks(unittest.TestCase):
    def classify(self,q,*,frame=None,expected=None,current=None,policy='unassessed',previous=None,**kwargs):
        f=F.copy(deep=True) if frame is None else frame
        if expected is None: expected=binding(q,**kwargs)
        if current is None: current=expected
        before=f.copy(deep=True) if isinstance(f,pd.DataFrame) else None
        # No answer/calculation, data validation, training access, or storage during classification.
        with ExitStack() as s:
            for mod,name in [(va,'answer'),(va,'_execute'),(va,'_follow_up'),(va,'_label_mask'),
                             (va,'training_answer'),(analytics,'dataset_counts'),(analytics,'finite_numeric'),
                             (analytics,'category_labels'),(filters,'label_matches'),(storage,'latest_version_training')]:
                s.enter_context(patch.object(mod,name,blocked))
            try: out=c.classify(f,q,expected=expected,current=current,policy=policy,previous=previous)
            finally:
                if before is not None: pd.testing.assert_frame_equal(f,before)
        self.assertIs(out.binding,current)
        self.assertFalse(hasattr(out,'read_only'));self.assertFalse(hasattr(out,'context_complete'))
        self.assertFalse(hasattr(out,'provider_grant'));self.assertFalse(hasattr(out,'request_bytes'))
        if out.disposition!=D.DETERMINISTIC_CANDIDATE:
            self.assertIsNone(out.analysis_plan);self.assertIsNone(out.investigation_plan)
        return out
    def disposition(self,q,disposition,reason,**kw):
        out=self.classify(q,**kw);self.assertEqual(out.disposition,disposition);self.assertEqual(out.reason,reason);return out
    def refused(self,q,reason,**kw):
        with self.assertRaisesRegex(c.IntentRefused,'^'+reason+'$'): self.classify(q,**kw)
    def test_binding_drift(self):
        q='dataset overview';b=binding(q)
        changes={'project':'other','version':8,'snapshot_sha256':'c'*64,'schema_sha256':'c'*64,
                 'objective_sha256':'c'*64,'permission_sha256':'c'*64,'request_mode':'investigation',
                 'selected_provider':'other','cloud_intent':True,'continuation':True}
        for k,v in changes.items():
            with self.subTest(k=k): self.refused(q,'SCOPE_DRIFT',expected=b,current=dc.replace(b,**{k:v}))
        self.assertEqual(b.s1_identity,('greenhouse',7,'a'*64,schema_hash(T),sha(q.encode()),'b'*64))
    def test_binding_types(self):
        q='dataset overview'
        for k,v in [('project',''),('version',True),('version',-1),('snapshot_sha256','x'*64),
                    ('schema_sha256','A'*64),('objective_sha256',None),('permission_sha256',''),
                    ('request_mode','auto'),('selected_provider',3),('selected_provider',''),
                    ('cloud_intent',1),('continuation',0)]:
            with self.subTest(k=k,v=v): self.refused(q,'BINDING',**{k:v})
    def test_objective_binding_and_bounds(self):
        self.refused('dataset overview ','OBJECTIVE_DRIFT',expected=binding('dataset overview'))
        self.refused('x'*1001,'OBJECTIVE_BOUND')
        self.refused('   ','OBJECTIVE_BOUND')
        b=binding('valid')
        self.refused('\ud800','OBJECTIVE_ENCODING',expected=b)
        self.refused(None,'OBJECTIVE_BOUND',expected=b)
        self.disposition('  dataset overview?  ',D.DETERMINISTIC_CANDIDATE,'ANALYSIS_DATA_VALIDATION_REQUIRED')
    def test_schema_fence(self):
        q='dataset overview'
        for f in [pd.DataFrame(),pd.DataFrame([[1,2]],columns=['Z','Z']),pd.DataFrame({1:[1]}),
                  pd.DataFrame({'x'*201:[1]}),pd.DataFrame([[0]*101],columns=[str(i) for i in range(101)])]:
            with self.subTest(shape=f.shape): self.refused(q,'SCHEMA',frame=f)
        self.refused(q,'SCHEMA',frame='not a frame')
        self.refused(q,'SCHEMA_DRIFT',frame=F.iloc[:,::-1])
        self.refused(q,'SCHEMA_DRIFT',frame=F.assign(Yield=['a']*4))
        self.refused(q,'SCHEMA_BOUND',frame=pd.DataFrame({'\ud800':[1]}))
    def test_typed_resolution(self):
        cases=[('mean "Rainfall"','UNKNOWN_COLUMN'),('mean cost of greenhouse','UNKNOWN_COLUMN'),
               ('mean Yield where ripe','FILTER_UNRESOLVED'),('Percentage of Status equal ripe','AMBIGUOUS_DENOMINATOR'),
               ('mean Zone','NUMERIC_MEASURE'),('mean Flag','NUMERIC_MEASURE')]
        for q,reason in cases:
            with self.subTest(q=q): self.disposition(q,D.CLARIFY,reason)
        f=F.drop(columns=['Cost']);pairs=[x for x in T if x[0]!='Cost']
        self.disposition('mean Cost',D.CLARIFY,'AMBIGUOUS_COLUMN',frame=f,schema_sha256=schema_hash(pairs))
    def test_direct_plans(self):
        cases=[('dataset overview',('overview',None,None,None,None,None)),
          ('training status',('training_status',None,None,None,None,None)),
          ('show missing values by column',('missingness_overview',None,None,None,None,None)),
          ('why is Yield missing',('missingness','Yield',None,None,None,None)),
          ('missingness of "Yield" by "Zone"',('grouped_missingness','Yield','Zone',None,None,None)),
          ('average "Yield" by "Zone"',('mean','Yield','Zone',None,None,None)),
          ('among rows with "Zone" = "east", calculate the sum of "Yield"',('sum','Yield',None,'Zone','"east"',None)),
          ('percentage of all rows with "Status" = "ripe"',('rate','Status',None,None,'"ripe"','all_rows')),
          ('percentage of labelled "Status" equal "ripe"',('rate','Status',None,None,'"ripe"','labelled')),
          ('count rows where "Zone" = "west"',('count',None,None,'Zone','"west"',None))]
        for q,expected in cases:
            with self.subTest(q=q):
                out=self.disposition(q,D.DETERMINISTIC_CANDIDATE,'ANALYSIS_DATA_VALIDATION_REQUIRED')
                self.assertEqual(dc.astuple(out.analysis_plan),expected);self.assertIsNone(out.investigation_plan)
    def test_investigation_families(self):
        cases=[('investigate whether missing "Yield" values are associated with "Zone"','missingness_association',('overview','missingness','grouped_missingness')),
               ('investigate the median of "Yield" across "Zone" groups','group_comparison',('overview','median','median')),
               ('investigate percentage of "Status" = "ripe" using both all and labelled rows','denominator_comparison',('overview','missingness','rate','rate')),
               ('investigate numeric distribution of "Yield"','numeric_distribution',('overview','numeric_distribution')),
               ('investigate spearman correlation between "Yield" and "Cost"','pairwise_relationship',('overview','pairwise_correlation'))]
        for q,kind,ops in cases:
            with self.subTest(q=q):
                out=self.disposition('Deterministic: '+q,D.DETERMINISTIC_CANDIDATE,'INVESTIGATION_DATA_VALIDATION_REQUIRED',request_mode='investigation')
                p=out.investigation_plan;self.assertEqual(p.kind,kind);self.assertEqual(tuple(x.operation for x in p.steps),ops)
                self.assertIsNone(out.analysis_plan)
                if kind=='denominator_comparison': self.assertEqual([s.denominator for s in p.steps[2:]],['all_rows','labelled'])
                if kind=='pairwise_relationship': self.assertEqual((p.steps[1].measure,p.steps[1].group_by,p.steps[1].method),('Yield','Cost','spearman'))
    def test_investigation_refusals(self):
        cases=[('investigate numeric distribution of "Rainfall"',D.CLARIFY,'NUMERIC_MEASURE'),
               ('investigate numeric distribution of "Flag"',D.CLARIFY,'NUMERIC_MEASURE'),
               ('investigate pearson correlation between "Yield" and "Batch ID"',D.UNSUPPORTED,'CORRELATION_FIELDS'),
               ('investigate pearson correlation between "Yield" and "Zone"',D.UNSUPPORTED,'CORRELATION_FIELDS'),
               ('investigate pearson correlation between "Yield" and "Yield"',D.CLARIFY,'COLUMN_SCOPE'),
               ('explore everything',D.UNKNOWN,'UNMATCHED_INVESTIGATION'),('x'*901,D.REFUSED,'INVESTIGATION_CONTRACT')]
        for q,d,r in cases:
            with self.subTest(q=q): self.disposition('Deterministic: '+q,d,r,request_mode='investigation')
    def test_policy_and_mode(self):
        self.disposition('dataset overview',D.PROHIBITED,'HOST_POLICY_PROHIBITED',policy='prohibited')
        self.disposition('delete records',D.PROHIBITED,'HOST_POLICY_PROHIBITED',policy='prohibited')
        self.disposition('dataset overview',D.APPROVAL_REQUIRED,'QUALITY_APPROVAL_REQUIRED',policy='approval_required')
        for q in ['delete rows','dataset overview and remove rows','mean "Clean"']:
            with self.subTest(q=q): self.disposition(q,D.APPROVAL_REQUIRED,'QUALITY_APPROVAL_REQUIRED')
        self.disposition('do not delete records',D.UNKNOWN,'UNMATCHED_ANALYTICAL_GRAMMAR')
        self.disposition('do not delete records but overwrite cells',D.APPROVAL_REQUIRED,'QUALITY_APPROVAL_REQUIRED')
        self.disposition('dataset overview',D.UNKNOWN,'EXPLICIT_DETERMINISTIC_MODE_NOT_SELECTED',request_mode='investigation')
        self.disposition('dataset overview',D.UNKNOWN,'CONTINUATION_NOT_CLASSIFIED',continuation=True)
        self.disposition('invent a new workflow',D.UNKNOWN,'UNMATCHED_ANALYTICAL_GRAMMAR')
        self.refused('dataset overview','POLICY',policy='allow')
        for provider,cloud in [('explicit-cloud',True),('explicit-local',False),(None,False)]:
            with self.subTest(provider=provider):
                out=self.disposition('dataset overview',D.DETERMINISTIC_CANDIDATE,'ANALYSIS_DATA_VALIDATION_REQUIRED',selected_provider=provider,cloud_intent=cloud)
                self.assertEqual((out.binding.selected_provider,out.binding.cloud_intent),(provider,cloud))
    def test_followups(self):
        q='what about west';prior=va.FollowUp('greenhouse',7,'mean "Yield" where "Zone" = "east"')
        out=self.disposition(q,D.DETERMINISTIC_CANDIDATE,'FOLLOW_UP_DATA_VALIDATION_REQUIRED',previous=prior)
        self.assertIsNone(out.analysis_plan);self.assertIsNone(out.investigation_plan)
        for p in [None,dc.replace(prior,project_id='other'),dc.replace(prior,dataset_version=8),
                  dc.replace(prior,dataset_version=True),dc.replace(prior,project_id=7),
                  dc.replace(prior,question='mean Yield'),dc.replace(prior,question='mean Flag where Zone = east'),
                  dc.replace(prior,question='mean Rainfall where Zone = east'),dc.replace(prior,question='delete rows'),
                  dc.replace(prior,question='x'*1001)]:
            with self.subTest(p=p): self.disposition(q,D.CLARIFY,'FOLLOW_UP_SCOPE_REQUIRED',previous=p)
        # A syntactic candidate is not an observed-label witness.
        self.disposition('what about absent',D.DETERMINISTIC_CANDIDATE,'FOLLOW_UP_DATA_VALIDATION_REQUIRED',previous=prior)
    def test_legacy_answers(self):
        queries=['dataset overview','show missing values by column','why is Yield missing',
                 'missingness of "Yield" by "Zone"','mean Yield by Zone','sum Yield where Zone = east',
                 'percentage of all rows with Status = ripe','percentage of labelled Status equal ripe',
                 'count rows where Zone = west','mean Rainfall','mean Yield where ripe',
                 'percentage of Status equal ripe','mean Zone','mean Flag','unknown request',
                 'mean Yield where Zone = absent','mean Yield where Zone = west']
        for q in queries:
            with self.subTest(q=q): self.assertEqual(va.answer(F,7,'greenhouse',q),base.answer(F,7,'greenhouse',q))
        f=F.drop(columns=['Cost']);self.assertEqual(va.answer(f,7,'greenhouse','mean Cost'),base.answer(f,7,'greenhouse','mean Cost'))
        prior='mean Yield where Zone = east';q='what about west'
        self.assertEqual(va.answer(F,7,'greenhouse',q,va.FollowUp('greenhouse',7,prior)),base.answer(F,7,'greenhouse',q,base.FollowUp('greenhouse',7,prior)))
        self.assertEqual(va.answer(F,7,'greenhouse','sum Yield where Zone = east')['facts']['value'],32.0)
        self.assertEqual(va.answer(F,7,'greenhouse','percentage of all rows with Status = ripe')['facts']['percent'],50.0)
        self.assertEqual(va.answer(F,7,'greenhouse','percentage of labelled Status equal ripe')['facts']['percent'],66.6667)
        self.assertEqual(va.answer(F,7,'greenhouse','count rows where Zone = west')['facts']['matching_rows'],1)
        self.assertEqual(va.answer(F,7,'greenhouse','why is Yield missing')['facts']['missing_rows'],1)
        # Only the legacy read-only training path is allowed a synthetic storage return.
        with patch.object(storage,'latest_version_training',lambda p,v:None):
            self.assertEqual(va.answer(F,7,'greenhouse','training status'),base.answer(F,7,'greenhouse','training status'))
    def test_blocked_side_effects(self):
        import socket,subprocess
        with self.assertRaisesRegex(RuntimeError,'BLOCKED_SIDE_EFFECT:socket'): socket.socket()
        with self.assertRaisesRegex(RuntimeError,'BLOCKED_SIDE_EFFECT:subprocess'): subprocess.Popen(['should-not-run'])

if __name__=='__main__': unittest.main(verbosity=2)
