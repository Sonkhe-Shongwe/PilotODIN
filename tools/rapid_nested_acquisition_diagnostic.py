"""One bounded observation of the real nested frontend prefix. No install/build.
Original settlement predicates and acquisition adapter remain unchanged.
Only sanitized process roles, relative relationships and sample counts leave the observer.
"""
import hashlib,json,os,re,shutil,subprocess,sys,time
from pathlib import Path
control,candidate,runner,pwsh=map(lambda x:Path(x).resolve(strict=True),sys.argv[1:5])
sys.path.insert(0,str(control/'tools'))
from rapid_owned_engine import admitted_host
from rapid_owned_cargo import require
from rapid_frontend_acquisition import blob
require(admitted_host(os.environ)==runner and sys.version_info[:3]==(3,11,9),'DIAGNOSTIC_HOST')
require(shutil.disk_usage(runner).free>=1024**3,'DIAGNOSTIC_RESOURCE')
folder=candidate/'qa/p4_production_kit'
require(blob(folder/'assembly_frontend.py')=='02de2bf3241a7706355d3bba96153d2c72ba31b8' and
        blob(folder/'desktop_inputs.RECONCILED.json')=='809f6bf74eb23a374d4ff3a685dcbb1f117ceab0' and
        blob(candidate/'frontend/package-lock.json')=='5ee5736f9672e117c981b97446376cfb907d27c6','DIAGNOSTIC_INPUT')
def emit(label,value):
    print('RAPID_NESTED_DIAGNOSTIC_'+label+' '+json.dumps(value,sort_keys=True),flush=True)
if len(sys.argv)==5:
    env=dict(os.environ)
    for k in list(env):
        if k.upper().startswith(('GIT_','CARGO_','RUSTFLAGS','RUSTC_','PIP_','PYTHONPATH','PYTHONHOME','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','HF_TOKEN','HUGGING_FACE_HUB_TOKEN','GH_TOKEN','GITHUB_TOKEN')):
            env.pop(k)
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',GIT_LFS_SKIP_SMUDGE='1',
               PILLOW_OPERATION='P4-D1-STATIC-ASSEMBLY-01',PYTHONDONTWRITEBYTECODE='1',RAPID_CANDIDATE='28d3cc625dd66bef13c15a6b354d44206c48d40a',
               PATH=str(Path(r'C:\Program Files\Git\bin'))+os.pathsep+env['PATH'])
    log=runner/'rapid-nested-diagnostic.log'
    with log.open('xb') as out:
        proc=subprocess.Popen([sys.executable,'-I','-B',__file__,str(control),str(candidate),str(runner),str(pwsh),'child'],
                              cwd=candidate,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
        rc=proc.wait()
    require(log.stat().st_size<=8*1024**2,'DIAGNOSTIC_LOG_BOUND')
    text=log.read_text(encoding='utf-8',errors='replace')
    for line in text.splitlines():
        if line.startswith(('RAPID_NESTED_DIAGNOSTIC_','FRONTEND_ACQUISITION_ATTEMPT ','FRONTEND_ACQUISITION_EXTERNAL ','FRONTEND_ACQUISITION_VERIFIED ','RAPID_STAGE_SETTLEMENT_REFUSED ')):
            print(line[:12000],flush=True)
    emit('OUTER_EXIT',{'exit':rc,'logBytes':log.stat().st_size,'logSha256':hashlib.sha256(log.read_bytes()).hexdigest(),'builds':0,'formalCredit':0})
    require(rc==0,'DIAGNOSTIC_CHILD_FAILED')
    raise SystemExit(0)
require(len(sys.argv)==6 and sys.argv[5]=='child','DIAGNOSTIC_SCOPE')
import rapid_native_settlement as settlement
from rapid_frontend_acquisition import install
original_await=settlement.await_stage_settlement
meta={};current=0;verified=[];last_observer=0
KNOWN=frozenset(('conhost.exe','curl.exe','pwsh.exe','powershell.exe','python.exe','node.exe','git.exe',
                'cmd.exe','wmiprvse.exe','msmpeng.exe','mssense.exe','svchost.exe','taskhostw.exe',
                'runtimebroker.exe','werfault.exe','runner.worker.exe','runner.listener.exe','wmiapsrv.exe',
                'searchindexer.exe','sihost.exe','dismhost.exe','dllhost.exe','vctip.exe',
                'pilotodin-desktop.exe','pilotodin-engine.exe','pilotodin-inference.exe'))
def role(name):
    n=name.casefold()
    return n if n in KNOWN else 'other:'+hashlib.sha256(n.encode()).hexdigest()[:16]
def process_snapshot(ps,env,work):
    global meta,last_observer
    script=("$ErrorActionPreference='Stop'; $self=$PID; "
            "$rows=@(Get-CimInstance Win32_Process | ForEach-Object {"
            "[ordered]@{pid=[int]$_.ProcessId;birth=if($_.CreationDate){"
            "[string]$_.CreationDate.ToUniversalTime().Ticks}else{''};name=[string]$_.Name;parent=[int]$_.ParentProcessId}}); "
            "ConvertTo-Json -InputObject ([ordered]@{self=$self;rows=$rows}) -Compress -Depth 4")
    raw=subprocess.check_output([str(ps),'-NoProfile','-NonInteractive','-Command',script],cwd=work,env=env,timeout=30)
    require(0<len(raw)<=512*1024,'SETTLEMENT_PROCESS_RESPONSE')
    val=json.loads(raw)
    require(set(val)=={'self','rows'} and type(val['self']) is int and val['self']>0,'SETTLEMENT_PROCESS_RESPONSE')
    rows=val['rows']
    require(all(set(x)=={'pid','birth','name','parent'} and type(x['parent']) is int and x['parent']>=0 for x in rows),'DIAGNOSTIC_PARENT_SCHEMA')
    meta={x['pid']:x for x in rows};last_observer=val['self']
    return settlement.checked_process_rows([{k:x[k] for k in ('pid','birth','name')} for x in rows],last_observer)
def relation(pid):
    seen=set();start=meta.get(pid);p=start;chain=[]
    while p and p['pid'] not in seen and len(chain)<12:
        seen.add(p['pid']);parent=meta.get(p['parent'])
        if not parent or not parent['birth'] or not p['birth'] or int(parent['birth'])>int(p['birth']):
            break
        chain.append(role(parent['name']))
        if parent['pid']==last_observer:return 'observer_descendant',chain
        if parent['pid']==os.getpid():return 'nested_python_descendant',chain
        p=parent
    return 'not_established',chain
def observed_await(before,sample,*args,**kw):
    history={};index=0;last=set();result=None
    def observed():
        nonlocal index,last
        after=sample();index+=1;last=set()
        for pid,identity in after.items():
            if before.get(pid)==identity:continue
            key=(pid,identity);last.add(key)
            relation_value,chain=relation(pid)
            if key not in history:
                history[key]={'id':len(history)+1,'role':role(identity[1]),'first':index,'last':index,'samples':0,
                              'relationships':set(),'parentChains':set()}
            row=history[key];row['last']=index;row['samples']+=1;row['relationships'].add(relation_value)
            row['parentChains'].add(tuple(chain))
        return after
    try:
        result=original_await(before,observed,*args,**kw)
        return result
    finally:
        if history or result is None or current==62:
            rows=[]
            for key,row in history.items():
                rows.append({**row,'relationships':sorted(row['relationships']),'parentChains':sorted(row['parentChains']),
                             'presentLastSample':key in last})
            emit('OBSERVATION',{'command':current,'samples':index,'originalGuardPassed':result is not None,
                                 'receipt':result,'newIdentities':rows,'classificationOnly':True})
settlement.process_snapshot=process_snapshot
settlement.await_stage_settlement=observed_await
sys.path.insert(0,str(folder))
import assembly_frontend as front
install(folder,pwsh)
bound=front.run_command
class PrefixComplete(Exception):pass
def gate(work,argv,cwd,env,seconds,command_id,emitter,native=False):
    global current
    require(type(command_id) is int and command_id==current+1,'DIAGNOSTIC_COMMAND_ORDER')
    if command_id==63:
        require(current==62 and len(verified)==9,'DIAGNOSTIC_PREFIX_INCOMPLETE')
        raise PrefixComplete()
    require(command_id<=62,'DIAGNOSTIC_COMMAND_SCOPE')
    current=command_id
    def capture(key,value):
        if key=='ACQUISITION_VERIFIED':verified.append(command_id)
        return emitter(key,value)
    return bound(work,argv,cwd,env,seconds,command_id,capture,native=native)
front.run_command=gate
try:
    front.build_for_assembly()
except PrefixComplete:
    emit('TERMINAL',{'outcome':'PREFIX_PASS_NO_FAILURE_REPRODUCED','command':current,'verifiedNpmRows':len(verified),
                     'builds':0,'modelAcquisitions':0,'formalCredit':0,'historicalSettlement':'UNKNOWN'})
except Exception as exc:
    reason=str(exc)
    emit('TERMINAL',{'outcome':'PREFIX_REFUSED','command':current,'verifiedNpmRows':len(verified),
                     'reason':reason if re.fullmatch('[A-Z0-9_]+',reason) else type(exc).__name__,
                     'settlement':'UNKNOWN','builds':0,'modelAcquisitions':0,'formalCredit':0})
else:
    raise RuntimeError('DIAGNOSTIC_SCOPE_ESCAPE')
