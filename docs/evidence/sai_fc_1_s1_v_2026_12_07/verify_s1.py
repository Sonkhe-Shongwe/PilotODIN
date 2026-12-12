"""S1-V finite synthetic predicate witness; no real renderer, model or transport."""
import ast, copy, dataclasses, hashlib, importlib.util, json, math, pathlib, sys, types, unittest
from dataclasses import replace
ROOT=pathlib.Path(__file__).resolve().parent
B=ROOT/'backend'
EXPECTED={'planner_context_contract.py':'8076c6a82dd6c318fff0a184eddf64c6c930cddc','resource_autonomy.py':'5309559eb7164bb34780858d1f64e847d2fadefc'}
def git_hash(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
for p,h in EXPECTED.items():
 assert git_hash((B/p).read_bytes())==h,(p,'source drift')
for p,h in [('autonomy_extract.py','28dbdfa9'),('bundled_inference_extract.py','a1233e38')]:
 v=2166136261
 for x in (B/p).read_bytes():v=((v^x)*16777619)&0xffffffff
 assert f'{v:08x}'==h,(p,'extract drift')
# Dependency extraction intentionally excludes product import-time database init,
# transport, resource coordination and data access. No stand-in validator.
pkg=types.ModuleType('backend');pkg.__path__=[];sys.modules['backend']=pkg
for name,file in [('autonomy','autonomy_extract.py'),('bundled_inference','bundled_inference_extract.py')]:
 m=types.ModuleType('backend.'+name);sys.modules[m.__name__]=m;setattr(pkg,name,m)
 exec(compile((B/file).read_bytes(),file,'exec'),m.__dict__)
r=types.ModuleType('backend.resource_autonomy');sys.modules[r.__name__]=r;setattr(pkg,'resource_autonomy',r)
t=ast.parse((B/'resource_autonomy.py').read_bytes());allowed={'MAX_CONTEXT_BYTES','MAX_CONTEXT_NODES','MAX_CONTEXT_DEPTH','ContextLimit','bounded_context_bytes'}
body=[n for n in t.body if (isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in allowed) or (isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in allowed)]
assert len(body)==5
r.__dict__.update(json=json,math=math);exec(compile(ast.Module(body=body,type_ignores=[]),'resource_autonomy.py:exact selected AST','exec'),r.__dict__)
# Block any process or socket activity at Python audit boundary; this is not OS isolation.
def guard(event,args):
 if event.startswith(('socket.','subprocess.')) or event in ('os.system','os.exec','os.posix_spawn','os.fork','os.spawn'):
  raise AssertionError('unexpected side effect: '+event)
sys.addaudithook(guard)
c=types.ModuleType('backend.planner_context_contract');sys.modules[c.__name__]=c;setattr(pkg,'planner_context_contract',c)
exec(compile((B/'planner_context_contract.py').read_bytes(),'planner_context_contract.py','exec'),c.__dict__)
# Independently define canonical expectation rather than using candidate helpers.
def wire(x):return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
def digest(x):return hashlib.sha256(x).hexdigest()
def context():return {'objective':'  Compare median revenue by région; exclude “unknown”.\nKeep denominator unchanged.  ','dataset_version':4,'schema':[{'name':'région','type':'categorical'},{'name':'revenue','type':'numeric'},{'name':'irrelevant','type':'categorical'}],'verified_evidence':[],'already_completed_steps':[],'limits':{'remaining_steps':3}}
def scope(x):return c.Scope('synthetic-project',4,'1'*64,digest(wire(x['schema'])),digest(x['objective'].encode()),'2'*64,digest(wire(x)))
PROFILE=c.RenderProfile('pilotodin-qwen3-1.7b','3'*64,'4'*64,'5'*64,'6'*64,'7'*64)
def prep(x=None,**kw):
 x=context() if x is None else x
 opts={'scope':kw['scope'] if 'scope' in kw else scope(x),'profile':PROFILE,'objective_class':'read_only','context_complete':True,'resolved_columns':('revenue','région'),'aggregation':'median'};opts.update(kw)
 return c.prepare_next_step(x,**opts)
def receipt(p,n=300):return c.RenderReceipt(p.scope,p.profile,digest(p.request_bytes),'8'*64,n)
def response(p=None,plan=None,**kwargs):
 if plan is None:plan={'intent':'run_tool','tool':'compare','columns':['région','revenue'],'reason':'Compare median revenue by region'}
 out={'model':PROFILE.model_alias,'usage':{'prompt_tokens':300,'completion_tokens':40},'choices':[{'finish_reason':'stop','message':{'content':json.dumps(plan,ensure_ascii=False)}}]};out.update(kwargs);return out
def admitted(p,r=None,**kw):
 opts={'current_scope':p.scope,'admitted_profile':p.profile};opts.update(kw);return c.admit_rendered(p,receipt(p) if r is None else r,**opts)
def validated(p,x=None,**kw):
 opts={'current_scope':p.scope,'admitted_profile':p.profile};opts.update(kw);return c.validate_next_step(p,receipt(p),response(p) if x is None else x,**opts)
class Contract(unittest.TestCase):
 def refused(self,fn,code=None):
  with self.assertRaises(c.ContextRefused) as cm:fn()
  if code:self.assertEqual(str(cm.exception),code)
 def test_01_objective_verbatim(self):
  x=context();before=copy.deepcopy(x);p=prep(x);req=json.loads(p.request_bytes);self.assertEqual(json.loads(req['messages'][1]['content'])['objective'],before['objective']);self.assertEqual(x,before)
 def test_02_selected_schema_original_order(self):
  p=prep();self.assertEqual(p.selected_columns,('région','revenue'));self.assertEqual(json.loads(json.loads(p.request_bytes)['messages'][1]['content'])['schema'],context()['schema'][:2])
 def test_03_no_resolution_preserves_all(self):
  self.assertEqual(prep(resolved_columns=None).selected_columns,('région','revenue','irrelevant'))
 def test_04_prior_preserves_full_schema_and_evidence(self):
  x=context();x['verified_evidence']=[{'id':'e1','result':{'warning':'incomplete coverage','value':None}}];x['already_completed_steps']=[{'tool':'overview','columns':[],'status':'completed'}];p=prep(x);d=json.loads(json.loads(p.request_bytes)['messages'][1]['content']);self.assertEqual(d,x)
 def test_05_request_exact_and_bounded(self):
  p=prep();q=json.loads(p.request_bytes);self.assertEqual(q['max_tokens'],128);self.assertEqual(q['model'],PROFILE.model_alias);self.assertFalse(q['stream']);self.assertLessEqual(len(p.request_bytes),4096);self.assertEqual(p.request_sha256,digest(p.request_bytes));self.assertEqual(q['response_format']['schema']['required'],['intent','tool','columns','reason'])
 def test_06_context_unresolved(self):self.refused(lambda:prep(context_complete=False),'OBJECTIVE_OR_CONTEXT_UNRESOLVED')
 def test_07_write_not_admitted(self):self.refused(lambda:prep(objective_class='write'),'OBJECTIVE_OR_CONTEXT_UNRESOLVED')
 def test_08_exact_context_drift(self):
  x=context();s=scope(x);x['objective']+=' altered';self.refused(lambda:prep(x,scope=s),'CONTEXT_DRIFT')
 def test_09_objective_digest_independent(self):
  x=context();self.refused(lambda:prep(x,scope=replace(scope(x),objective_sha256='f'*64)),'OBJECTIVE_DRIFT')
 def test_10_schema_digest_independent(self):
  x=context();self.refused(lambda:prep(x,scope=replace(scope(x),schema_sha256='f'*64)),'SCHEMA_DRIFT')
 def test_11_version_type_and_drift(self):
  x=context();x['dataset_version']=True;self.refused(lambda:prep(x),'VERSION_DRIFT')
 def test_12_scope_version_drift(self):
  x=context();self.refused(lambda:prep(x,scope=replace(scope(x),version=5)),'VERSION_DRIFT')
 def test_13_duplicate_schema(self):
  x=context();x['schema'].append(x['schema'][0]);self.refused(lambda:prep(x),'SCHEMA_ENTRY')
 def test_14_unknown_resolved_column(self):self.refused(lambda:prep(resolved_columns=('unknown',)),'RESOLUTION_UNAVAILABLE')
 def test_15_duplicate_resolved_column(self):self.refused(lambda:prep(resolved_columns=('revenue','revenue')),'RESOLUTION_UNAVAILABLE')
 def test_16_invalid_step_limit(self):
  x=context();x['limits']['remaining_steps']=9;self.refused(lambda:prep(x),'STEP_LIMIT')
 def test_17_byte_cap(self):
  x=context();x['objective']='a'*6000;self.refused(lambda:prep(x),'REQUEST_BYTE_LIMIT')
 def test_18_char_cap(self):
  x=context();x['objective']='a'*9500;self.refused(lambda:prep(x),'LEGACY_CHARACTER_BOUND')
 def test_19_nested_cap(self):
  x=context();v=[]
  for _ in range(20):v=[v]
  x['verified_evidence']=v;self.refused(lambda:prep(x),'CONTEXT_BOUND')
 def test_20_nonfinite_context(self):
  x=context();x['verified_evidence']=[float('nan')];self.refused(lambda:prep(x,scope=scope(context())),'CONTEXT_BOUND')
 def test_21_render_exact_at_boundary(self):
  p=prep();self.assertEqual(admitted(p,receipt(p,1920)),p.request_bytes)
 def test_22_render_overflow(self):
  p=prep();self.refused(lambda:admitted(p,receipt(p,1921)),'RENDERED_TOKEN_LIMIT')
 def test_23_render_invalid_count(self):
  p=prep();self.refused(lambda:admitted(p,receipt(p,True)),'RENDERED_TOKEN_LIMIT')
 def test_24_render_receipt_missing(self):
  p=prep();self.refused(lambda:c.admit_rendered(p,None,current_scope=p.scope,admitted_profile=p.profile),'RENDER_RECEIPT_REQUIRED')
 def test_25_render_request_drift(self):
  p=prep();self.refused(lambda:admitted(p,replace(receipt(p),request_sha256='f'*64)),'RENDER_BINDING_DRIFT')
 def test_26_render_profile_drift(self):
  p=prep();self.refused(lambda:admitted(p,admitted_profile=replace(PROFILE,tokenizer_sha256='f'*64)),'RENDER_BINDING_DRIFT')
 def test_27_render_scope_drift(self):
  p=prep();self.refused(lambda:admitted(p,current_scope=replace(p.scope,permission_sha256='f'*64)),'RENDER_BINDING_DRIFT')
 def test_28_render_invalid_hash(self):
  p=prep();self.refused(lambda:admitted(p,replace(receipt(p),rendered_sha256='x')),'RENDER_BINDING_DRIFT')
 def test_29_typed_valid_compare(self):self.assertEqual(validated(prep()),('run_tool',{'x':'région','y':'revenue'}))
 def test_30_invalid_compare_aggregation(self):self.refused(lambda:validated(prep(aggregation='mean')),'AGGREGATION_UNRESOLVED')
 def test_31_foreign_column(self):
  p=prep();x=response(plan={'intent':'run_tool','tool':'missingness','columns':['irrelevant'],'reason':'Inspect nulls'});self.refused(lambda:validated(p,x),'INVALID_PROPOSAL')
 def test_32_wrong_column_type(self):
  x=response(plan={'intent':'run_tool','tool':'distribution','columns':['région'],'reason':'Inspect distribution'});self.refused(lambda:validated(prep(),x),'INVALID_PROPOSAL')
 def test_33_duplicate_json(self):
  x=response();x['choices'][0]['message']['content']='{"intent":"run_tool","intent":"clarify","tool":"none","columns":[],"reason":"ambiguity"}';self.refused(lambda:validated(prep(),x),'INVALID_PROPOSAL')
 def test_34_bad_finish(self):
  x=response();x['choices'][0]['finish_reason']='length';self.refused(lambda:validated(prep(),x),'INCOMPLETE_OR_EXECUTABLE')
 def test_35_tool_call_refused(self):
  x=response();x['choices'][0]['message']['tool_calls']=[{'id':'danger'}];self.refused(lambda:validated(prep(),x),'INCOMPLETE_OR_EXECUTABLE')
 def test_36_usage_mismatch(self):
  x=response(usage={'prompt_tokens':301,'completion_tokens':40});self.refused(lambda:validated(prep(),x),'TOKEN_PARITY')
 def test_37_output_overflow(self):
  x=response(usage={'prompt_tokens':300,'completion_tokens':129});self.refused(lambda:validated(prep(),x),'TOKEN_PARITY')
 def test_38_response_alias_mismatch(self):self.refused(lambda:validated(prep(),response(model='other')),'RESPONSE_IDENTITY')
 def test_39_repeat_step(self):
  x=context();x['already_completed_steps']=[{'tool':'compare','columns':['région','revenue'],'status':'completed'}];self.refused(lambda:validated(prep(x)),'REPEATED_STEP')
 def test_40_no_evidence_completion(self):
  x=response(plan={'intent':'suggest_finish','tool':'none','columns':[],'reason':'Done'});self.refused(lambda:validated(prep(),x),'NO_EVIDENCE')
 def test_41_clarify_nonexecution(self):
  x=response(plan={'intent':'clarify','tool':'none','columns':[],'reason':'Ask about ambiguous goal'});self.assertEqual(validated(prep(),x),('clarify',{}))
 def test_42_render_bad_receipt_profile(self):
  p=prep();self.refused(lambda:admitted(p,replace(receipt(p),profile=replace(PROFILE,template_sha256='f'*64))),'RENDER_BINDING_DRIFT')
 def test_43_render_snapshot_changed(self):
  p=prep();self.refused(lambda:admitted(p,current_scope=replace(p.scope,snapshot_sha256='f'*64)),'RENDER_BINDING_DRIFT')
 def test_44_render_output_bound(self):
  x=response();x['choices'][0]['message']['content']='é'*3000;self.refused(lambda:validated(prep(),x),'INVALID_PROPOSAL')
 def test_45_response_nonfinite_json(self):
  x=response();x['choices'][0]['message']['content']='{"intent":"clarify","tool":"none","columns":[],"reason":NaN}';self.refused(lambda:validated(prep(),x),'INVALID_PROPOSAL')
 def test_46_prepared_request_changed(self):
  p=prep();self.refused(lambda:admitted(replace(p,request_bytes=p.request_bytes+b' '),receipt(p)),'RENDER_BINDING_DRIFT')
if __name__=='__main__':
 unittest.main(verbosity=2)
