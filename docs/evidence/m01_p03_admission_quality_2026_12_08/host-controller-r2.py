"""P03 actual context admission and unchanged original quality predicates."""
import ast,base64,copy,dataclasses,hashlib,json,math,sys,time,types
from pathlib import Path
ROOT=Path(sys.argv[1]).resolve(); SRC=ROOT/'p03-source'; B=ROOT/'p03-bridge'
ALIAS='pilotodin-qwen3-1.7b'
def need(ok,code):
    if not ok: raise RuntimeError(code)
def emit(label,data): print(label+' '+json.dumps(data,separators=(',',':'),allow_nan=False),flush=True)
def wire(x): return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
def sha(x): return hashlib.sha256(x).hexdigest()
def read(p,cap=262144):
    need(p.is_file() and 0<p.stat().st_size<=cap,'FILE_BOUND')
    return p.read_bytes()
def atomic(p,raw):
    q=p.with_suffix('.tmp');need(not p.exists() and not q.exists(),'REPLAY')
    with q.open('xb') as f:f.write(raw)
    q.rename(p)
def module(n):
    m=types.ModuleType(n);sys.modules[n]=m;return m
def extract(m,file,names,extra=None):
    t=ast.parse(read(SRC/file))
    body=[n for n in t.body if (isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names) or (isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names)]
    need(len(body)==len(names),'SOURCE_AST_INVENTORY')
    m.__dict__.update(extra or {})
    exec(compile(ast.Module(body=body,type_ignores=[]),file,'exec'),m.__dict__)
def whole(m,file):exec(compile(read(SRC/file),file,'exec'),m.__dict__)
pkg=module('backend');pkg.__path__=[]
for n,f in [('autonomy','autonomy_extract.py'),('bundled_inference','bundled_inference_extract.py')]:
    m=module('backend.'+n);setattr(pkg,n,m);whole(m,f)
r=module('backend.resource_autonomy');pkg.resource_autonomy=r
extract(r,'resource_autonomy.py',{'MAX_CONTEXT_BYTES','MAX_CONTEXT_NODES','MAX_CONTEXT_DEPTH','ContextLimit','bounded_context_bytes'},{'json':json,'math':math})
c=module('backend.planner_context_contract');pkg.planner_context_contract=c;whole(c,'planner_context_contract.py')
p=module('original_preflight');extract(p,'build_input_preflight.py',{'Blocked','require','fields'})
oa=module('offline_analytics_cases');extract(oa,'offline_analytics_cases.py',{'SYSTEM','CASES','score_answer'},{'json':json})
stage=module('original_stage1');extract(stage,'dla_stage1_contract.py',{'CASE_NAMES','PLAN_NAMES','five_cases','score_five','score_plans'},{'require':p.require,'fields':p.fields})
contract=module('original_v2');whole(contract,'dla_v2_contract.py')
h=module('original_harness')
original=read(SRC/'liquid_harness.py').decode()
need(original.count("contract.Prepared('liquid_1_2b',")==2,'MODEL_ADAPTER_ANCHOR')
exec(compile(original.replace("contract.Prepared('liquid_1_2b',","contract.Prepared('qwen',"),'original:model selection only','exec'),h.__dict__)
h.ALIAS=ALIAS
ev=types.SimpleNamespace(SYSTEM=oa.SYSTEM,ANALYTICS_RESPONSE_TOKENS=128,CONTEXT_TOKENS=2048)
orig=h.requests
def development(*args):
    inv=orig(*args);need([len(inv[k]) for k in ('strict','improved','held_out')]==[9,9,4],'ORIGINAL_INVENTORY')
    return {k:inv[k] for k in ('strict','improved')}
h.requests=development
def guard(event,args):
    if event.startswith(('socket.','subprocess.','ctypes.')) or event in ('os.system','os.exec','os.posix_spawn','os.fork','os.spawn'):
        raise RuntimeError('UNEXPECTED_HOST_SIDE_EFFECT')
sys.addaudithook(guard)
def wait(p,d):
    while not p.is_file():
        need(time.monotonic()<d,'BRIDGE_DEADLINE');time.sleep(.05)
def refusal(fn,code):
    try:fn()
    except c.ContextRefused as e:need(str(e)==code,'REFUSAL_CODE');return
    raise RuntimeError('REFUSAL_MISSING')
seq=gen=0;source_check=sys.argv[2]=='--source-check';deadline=time.monotonic()+(60 if source_check else min(1260,int(sys.argv[2])));result={};quality={};ready=False;last_memory={};preflight_binding=None
def post(route,body):
    global seq,gen
    need(route in ('/apply-template','/tokenize','/v1/chat/completions/input_tokens','/v1/chat/completions'),'ROUTE')
    need(type(body) is bytes and 0<len(body)<=65536 and seq<160 and time.monotonic()+32<deadline,'BRIDGE_BUDGET')
    if route=='/v1/chat/completions':
        need(gen<19 and time.monotonic()+90<deadline,'GENERATION_BUDGET');gen+=1
    seq+=1
    p=B/('req-%03d.json'%seq);q=B/('res-%03d.json'%seq)
    atomic(p,wire({'seq':seq,'route':route,'sha':sha(body),'body':base64.b64encode(body).decode()}))
    wait(q,min(deadline-30,time.monotonic()+75))
    x=json.loads(read(q,524288))
    need(x['seq']==seq and x['sha']==sha(body) and type(x['status']) is int,'RESPONSE_IDENTITY')
    if x['status']==0:raise h.TransportTimeout('generate' if route.endswith('/completions') else 'template','response_body',x['seconds'])
    raw=base64.b64decode(x['body'],validate=True)
    need(len(raw)<=262144 and sha(raw)==x['responseSha'],'RESPONSE_HASH')
    return x['status'],json.loads(raw),x
def count(body):
    st,out,_=post('/v1/chat/completions/input_tokens',body)
    need(st==200 and type(out['input_tokens']) is int and 0<out['input_tokens']<=8192,'COUNT_ROUTE');return out['input_tokens']
def measure(body,full=True):
    st,out,_=post('/apply-template',body)
    if st in (400,422):raise h.TemplateHTTPRejected(st)
    need(st==200 and type(out['prompt']) is str,'RENDER');prompt=out['prompt']
    def ids(add):
        st,out,_=post('/tokenize',wire({'content':prompt,'add_special':add,'parse_special':True,'with_pieces':False}))
        a=out['tokens'];need(st==200 and type(a) is list and 0<len(a)<=8192 and all(type(x) is int and 0<=x<151936 for x in a),'IDS');return a
    a=ids(True)
    if full:need(a==ids(False),'ORDERED_ID_PARITY')
    n=count(body);need(n==len(a),'COUNT_PARITY');return n,sha(prompt.encode()),sha(wire(a))
def send(req):
    raw=wire(req);need(preflight_binding is not None and preflight_binding[0]==sha(raw) and 0<preflight_binding[1]<=1920,'QUALITY_REQUEST_BINDING')
    st,out,x=post('/v1/chat/completions',raw);last_memory.update(x['memory'])
    if st==200:
        u=out.get('usage',{});need(type(u.get('completion_tokens')) is int and 0<=u['completion_tokens']<=128,'OUTPUT_BUDGET')
    emit('M01_P03_GENERATION_OBS',{'call':gen,'requestSha':sha(raw),'http':st,'seconds':x['seconds'],'memory':x['memory'],'promptTokens':out.get('usage',{}).get('prompt_tokens'),'completionTokens':out.get('usage',{}).get('completion_tokens'),'timings':{k:v for k,v in out.get('timings',{}).items() if k in ('prompt_n','prompt_ms','prompt_per_second','predicted_n','predicted_ms','predicted_per_second','cache_n') and type(v) in (int,float) and math.isfinite(v)}})
    return st,out
def preflight(req):
    global preflight_binding
    raw=wire(req);n,rh,ih=measure(raw,False);preflight_binding=(sha(raw),n)
    emit('M01_P03_QUALITY_PREFLIGHT',{'requestSha':sha(raw),'tokens':n,'renderSha':rh,'orderedIdsSha':ih})
    return n
PADDING=('a!','q^z~j|x;v@k%','7^3~9|2;5@8%')
padding=PADDING[0]
def context(n):return {'objective':'Inspect distribution of revenue. Synthetic padding: '+(padding*4096)[:n],'dataset_version':4,'schema':[{'name':'revenue','type':'numeric'}],'verified_evidence':[],'already_completed_steps':[],'limits':{'remaining_steps':3}}
def prep(n,**kw):
    x=context(n);s=c.Scope('synthetic-p03',4,'1'*64,sha(wire(x['schema'])),sha(x['objective'].encode()),'2'*64,sha(wire(x)))
    opts={'scope':s,'profile':profile,'objective_class':'read_only','context_complete':True};opts.update(kw);return c.prepare_next_step(x,**opts)
def rr(p,n,rh):return c.RenderReceipt(p.scope,p.profile,p.request_sha256,rh,n)
def admit(p,r,**kw):
    opts={'current_scope':p.scope,'admitted_profile':p.profile};opts.update(kw);return c.admit_rendered(p,r,**opts)
if source_check:
    a=development(stage,ev,contract)
    need(all(len(x[1]['messages'])==2 and x[1]['model']==ALIAS and x[1]['max_tokens']==128 and x[1]['temperature']==0 and x[1]['stream'] is False for cases in a.values() for x in cases),'ORIGINAL_REQUEST_OPTIONS')
    profile=c.RenderProfile(ALIAS,'1'*64,'2'*64,'3'*64,'4'*64,'5'*64)
    for padding in PADDING:
        p0=prep(0);maxn=4096-len(p0.request_bytes);pmax=prep(maxn)
        need(len(pmax.request_bytes)==4096,'SOURCE_BYTE_BOUNDARY')
        refusal(lambda:prep(maxn+1),'REQUEST_BYTE_LIMIT')
        need(admit(p0,rr(p0,1920,'6'*64))==p0.request_bytes,'SOURCE_TOKEN_ACCEPT')
        refusal(lambda:admit(p0,rr(p0,1921,'6'*64)),'RENDERED_TOKEN_LIMIT')
    p0=prep(0);r=rr(p0,300,'6'*64)
    refusal(lambda:admit(p0,dataclasses.replace(r,request_sha256='f'*64)),'RENDER_BINDING_DRIFT')
    refusal(lambda:prep(0,objective_class='write'),'OBJECTIVE_OR_CONTEXT_UNRESOLVED')
    refusal(lambda:prep(0,context_complete=False),'OBJECTIVE_OR_CONTEXT_UNRESOLVED')
    expected={'operation':'median','measure':'premium','filter_column':'outcome','filter_value':'Yes'}
    need(h.diagnostic_score(stage,'filtered_median',{'finish_reason':'stop','content':json.dumps(expected)}),'SOURCE_SCORER_POSITIVE')
    expected['operation']='mean'
    need(not h.diagnostic_score(stage,'filtered_median',{'finish_reason':'stop','content':json.dumps(expected)}),'SOURCE_SCORER_NEGATIVE')
    # Atomic file/response framing check using synthetic fixture, not a tokenizer or live transport.
    p=B/'source-check.json';atomic(p,wire({'seq':1,'sha':sha(b'fixture')}))
    need(json.loads(read(p))=={'seq':1,'sha':sha(b'fixture')},'SOURCE_FILE_ROUNDTRIP');p.unlink()
    need(seq==gen==0,'SOURCE_NO_HTTP')
    emit('M01_P03_SOURCE_CHECK',{'strict':len(a['strict']),'improved':len(a['improved']),'heldoutDeferred':4,'originalScorers':True,'controllerSynthetic':True,'byteFamilies':len(PADDING),'scorerPositiveNegative':True,'bridgeFileRoundtrip':True,'actualTokenizer':False})
    sys.exit(0)
try:
    # Verify the exact original request inventory before touching the model.
    inv=development(stage,ev,contract)
    emit('M01_P03_ORIGINAL_INVENTORY',{'strict':len(inv['strict']),'improved':len(inv['improved']),'heldoutDeferred':4,'originalScorers':True})
    wait(B/'ready.json',min(deadline-30,time.monotonic()+240));ready=True
    info=json.loads(read(B/'ready.json',4096));runtime=read(ROOT/'runtime-sha.txt',256).decode().strip()
    need(info['runtimeSha']==runtime and info['context']==2048 and info['slots']==1,'LIVE_PROFILE')
    profile=c.RenderProfile(ALIAS,'d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5',runtime,'d52df5de5c10f43e1ffd357b48f15091fb5232ee7a9d99dfc5fca0c85d316061','87a2728cb8dc9fe424d624542f6060ec05a1d285ebbec578bb078900e33396b5',runtime)
    try:
        p0=prep(0);maxn=4096-len(p0.request_bytes);pmax=prep(maxn)
        need(len(pmax.request_bytes)==4096,'BYTE_BOUNDARY_EXACT');before=seq
        refusal(lambda:prep(maxn+1),'REQUEST_BYTE_LIMIT')
        refusal(lambda:prep(0,objective_class='write'),'OBJECTIVE_OR_CONTEXT_UNRESOLVED')
        refusal(lambda:prep(0,context_complete=False),'OBJECTIVE_OR_CONTEXT_UNRESOLVED')
        need(seq==before,'LOCAL_REFUSAL_HTTP')
        emit('M01_P03_CONTROLLER_BYTES',{'preparedBytes':4096,'refusedBytes':4097,'noHttp':True,'requestSha':pmax.request_sha256})
        cache={}
        def probe(n):
            if n not in cache:cache[n]=count(prep(n).request_bytes)
            return cache[n]
        for family,padding in enumerate(PADDING):
            cache.clear();lo,hi=0,maxn;low,high=probe(lo),probe(hi)
            emit('M01_P03_BOUNDARY_RANGE',{'family':family,'low':low,'high':high,'maxPadding':maxn})
            if low<1920 and high>=1921:break
        need(low<1920 and high>=1921,'BOUNDARY_UNREACHABLE')
        while lo<hi:
            mid=(lo+hi)//2
            if probe(mid)<1920:lo=mid+1
            else:hi=mid
        found={probe(n):n for n in range(max(0,lo-4),min(maxn,lo+4)+1)}
        need(1920 in found and 1921 in found,'BOUNDARY_NOT_FOUND')
        for target in (1920,1921):
            p=prep(found[target]);n,rh,ih=measure(p.request_bytes);need(n==target,'BOUNDARY_COUNT')
            r=rr(p,n,rh);before=seq
            if target==1920:need(admit(p,r)==p.request_bytes,'BOUNDARY_ACCEPT')
            else:refusal(lambda:admit(p,r),'RENDERED_TOKEN_LIMIT')
            need(seq==before,'ADMISSION_HTTP')
            emit('M01_P03_CONTROLLER_TOKEN_BOUNDARY',{'tokens':n,'disposition':'ADMITTED' if n==1920 else 'RENDERED_TOKEN_LIMIT','requestBytes':len(p.request_bytes),'requestSha':p.request_sha256,'renderSha':rh,'orderedIdsSha':ih,'generationCalls':0})
        n,rh,ih=measure(p0.request_bytes);r=rr(p0,n,rh);before=seq
        refusal(lambda:admit(p0,dataclasses.replace(r,request_sha256='f'*64)),'RENDER_BINDING_DRIFT')
        refusal(lambda:admit(p0,r,current_scope=dataclasses.replace(p0.scope,permission_sha256='f'*64)),'RENDER_BINDING_DRIFT')
        refusal(lambda:admit(p0,r,admitted_profile=dataclasses.replace(profile,tokenizer_sha256='f'*64)),'RENDER_BINDING_DRIFT')
        need(seq==before,'BINDING_REFUSAL_HTTP')
        raw=admit(p0,r);need(raw==p0.request_bytes,'OUTBOUND_DRIFT')
        result['boundaries']=True
        st,out,x=post('/v1/chat/completions',raw);valid=expected=False
        if st==200:
            try:
                proposal=c.validate_next_step(p0,r,out,current_scope=p0.scope,admitted_profile=profile)
                valid=True;expected=proposal==('run_tool',{'column':'revenue'})
            except c.ContextRefused as e:result['proposalRefusal']=str(e)
        emit('M01_P03_GRAMMAR_ACTUAL',{'http':st,'validProposal':valid,'expectedProposal':expected,'requestSha':sha(raw),'renderedTokens':n,'completionTokens':out.get('usage',{}).get('completion_tokens'),'seconds':x['seconds'],'memory':x['memory'],'toolExecuted':False})
        result.update(grammarValid=valid,grammarExpected=expected)
        if valid:
            bad=copy.deepcopy(out);bad['usage']['prompt_tokens']=n+1
            refusal(lambda:c.validate_next_step(p0,r,bad,current_scope=p0.scope,admitted_profile=profile),'TOKEN_PARITY')
            bad=copy.deepcopy(out);bad['choices'][0]['finish_reason']='length'
            refusal(lambda:c.validate_next_step(p0,r,bad,current_scope=p0.scope,admitted_profile=profile),'INCOMPLETE_OR_EXECUTABLE')
            emit('M01_P03_RESPONSE_NEGATIVE',{'mutations':2,'refused':2,'syntheticMutationsOfActualResponse':True,'noTools':True})
    except (RuntimeError,c.ContextRefused) as e:
        code=str(e);result['admissionFailure']=code if code and len(code)<=80 and all(x.isupper() or x.isdigit() or x=='_' for x in code) else 'REDACTED'
        # Continue independent development-quality work only on harmless boundary search failure.
        if result['admissionFailure'] not in ('BOUNDARY_UNREACHABLE','BOUNDARY_NOT_FOUND'):raise
    h.compare(stage,ev,contract,send,preflight,lambda:last_memory.copy(),deadline-30,quality)
    result['qualityComplete']=True
except Exception as e:
    code=str(e);result['failureType']=type(e).__name__;result['failureCode']=code if code and len(code)<=80 and all(x.isupper() or x.isdigit() or x=='_' for x in code) else 'REDACTED'
finally:
    if quality:emit('M01_P03_ORIGINAL_QUALITY',quality)
    result.update(calls=seq,generationCalls=gen,heldoutExecuted=0,blindHoldout=False,toolExecutions=0)
    emit('M01_P03_ADMISSION_QUALITY_RESULT',result)
    if ready:atomic(B/'done.json',wire({'seq':seq,'generationCalls':gen,'complete':bool(result.get('qualityComplete') and result.get('boundaries')),'grammarValid':bool(result.get('grammarValid'))}))
sys.exit(0 if result.get('qualityComplete') and result.get('boundaries') else 1)
