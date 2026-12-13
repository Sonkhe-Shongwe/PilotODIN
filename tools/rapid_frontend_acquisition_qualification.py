"""Owner-approved one-use acquisition qualification. No installation/build or output transfer."""
import ast, base64, hashlib, json, os, re, shutil, sys, tarfile, time
from types import SimpleNamespace
from pathlib import Path, PurePosixPath
control,runner=map(lambda x:Path(x).resolve(strict=True),sys.argv[1:3])
sys.path.insert(0,str(control/'tools'))
from rapid_frontend_acquisition import blob, command, owned_attempt, retry_allowed, FRONTEND, PLAN
from rapid_owned_engine import admitted_host
from rapid_native_settlement import process_snapshot, reject_survivors, await_stage_settlement, exclusive_digest, inventory
from rapid_owned_cargo import require
def emit(label,value):
    print('RAPID_ACQUISITION_'+label+' '+json.dumps(value,sort_keys=True),flush=True)
env=dict(os.environ)
for k in list(env):
    if k.upper().startswith(('GIT_','NPM_CONFIG_','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NODE_OPTIONS','NODE_PATH')) or k.upper() in ('GH_TOKEN','GITHUB_TOKEN','HF_TOKEN','HUGGING_FACE_HUB_TOKEN','SSH_AUTH_SOCK'):
        env.pop(k)
require(admitted_host(env)==runner and sys.version_info[:3]==(3,11,9),'HOST_SCOPE')
require(shutil.disk_usage(runner).free>=256*1024**2,'ACQUISITION_SPACE')
pwsh=Path(sys.argv[3]).resolve(strict=True)
folder=control/'qa/recovery-review/acquisition-inputs'
require(blob(folder/'assembly_frontend.py')==FRONTEND and blob(folder/'desktop_inputs.RECONCILED.json')==PLAN,'ACQUISITION_PLAN_PIN')
lock=folder/'package-lock.json'
require(blob(lock)=='5ee5736f9672e117c981b97446376cfb907d27c6','LOCK_PIN')
plan=json.loads((folder/'desktop_inputs.RECONCILED.json').read_text(encoding='utf-8'))
# Select only the three exact pinned acquisition validation functions.
# Do not import or execute assembly_frontend's controller, top-level path
# changes, downloader, install, extraction or build entry points.
recipe=folder/'assembly_frontend.py'
parsed=ast.parse(recipe.read_text(encoding='utf-8'),filename=str(recipe))
names=('need','validate','inventory_tar')
nodes=[n for n in parsed.body if isinstance(n,ast.FunctionDef) and n.name in names]
require(tuple(n.name for n in nodes)==names and all(not n.decorator_list and not n.args.defaults and not n.args.kw_defaults and n.returns is None for n in nodes),'RECIPE_FUNCTION_SCOPE')
namespace={'json':json,'re':re,'tarfile':tarfile,'hashlib':hashlib,'PurePosixPath':PurePosixPath}
exec(compile(ast.Module(body=nodes,type_ignores=[]),str(recipe),'exec'),namespace)
front=SimpleNamespace(validate=namespace['validate'],inventory_tar=namespace['inventory_tar'])
locked=json.loads(lock.read_bytes())
selected=front.validate(locked,plan)
require(len(selected)==30,'RECIPE_VALIDATION_COUNT')
# Negative control: exact validator must reject altered lock integrity.
bad=json.loads(lock.read_bytes())
bad['packages'][plan['npm']['rows'][0]['id']]['integrity']='sha512-'+'A'*86+'=='
try:
    front.validate(bad,plan)
except ValueError as exc:
    require(str(exc)=='NPM_LOCK_DRIFT','RECIPE_NEGATIVE_CONTROL')
else:
    raise RuntimeError('RECIPE_NEGATIVE_CONTROL_ACCEPTED')
emit('INPUT_ADMISSION',{'recipeFunctions':list(names),'lockRows':len(selected),'negativeLockDriftRefused':True,'bytes':30978940})
rows=plan['npm']['rows']
require(all('private disposable' in x['prior_review']['scope'].lower() for x in rows),'APPLICABLE_RIGHTS')
work=runner/'P4-RAPID-FRONTEND-ACQUISITION-QUALIFICATION-02'
work.mkdir()
sample=lambda:process_snapshot(pwsh,env,work)
before=sample();reject_survivors(before,before)
end=time.monotonic()+420
verified=0;retries=2
try:
    for index,row in enumerate(rows,1):
        baseline=sample();reject_survivors(baseline,baseline)
        deadline=min(end,time.monotonic()+100)
        for attempt in (1,2):
            scratch=work/('%02d-%d'%(index,attempt))
            emit('START',{'index':index,'package':row['id'],'attempt':attempt})
            remaining=int(deadline-time.monotonic())
            require(remaining>=1,'ACQUISITION_DEADLINE')
            value=owned_attempt(command(row['url'],scratch/'body',row['bytes']),work,scratch,env,remaining,pwsh)
            emit('ATTEMPT',{'index':index,'attempt':attempt,**value})
            external=await_stage_settlement(baseline,sample)
            emit('EXTERNAL',{'index':index,'attempt':attempt,**external})
            if value['exit']==0:
                body=scratch/'body'
                expected=base64.b64decode(row['integrity'][7:],validate=True).hex()
                require(value['body'] is not None and value['body']['bytes']==row['bytes'],'ACQUISITION_SIZE')
                with body.open('rb') as f:actual=hashlib.file_digest(f,'sha512').hexdigest()
                require(actual==expected and exclusive_digest(scratch,body)==(value['body']['bytes'],value['body']['sha256']),'ACQUISITION_DIGEST')
                notices=front.inventory_tar(body,row)
                require(exclusive_digest(scratch,body)==(value['body']['bytes'],value['body']['sha256']),'ACQUISITION_ARCHIVE_DRIFT')
                verified+=1
                emit('VERIFIED',{'index':index,'bytes':row['bytes'],'sha512':expected,'notices':len(notices)})
                break
            require(retry_allowed(value['exit'],value['ownedDrain'],external['cleanSamples']==2 and external['survivors']==0,attempt,int(deadline-time.monotonic()),retries),'ACQUISITION_RETRY_REFUSED')
            retries-=1
            emit('RETRY_ADMITTED',{'index':index,'remainingBudget':retries})
            time.sleep(.5)
        require(verified==index,'ACQUISITION_COUNT')
    final=await_stage_settlement(before,sample)
    first=inventory(work);time.sleep(.25)
    require(first==inventory(work) and verified==30 and blob(lock)=='5ee5736f9672e117c981b97446376cfb907d27c6' and blob(recipe)==FRONTEND and blob(folder/'desktop_inputs.RECONCILED.json')==PLAN,'ACQUISITION_FINAL_SCOPE')
    emit('TERMINAL_PASS',{'verified':verified,'expected':30,'bytes':30978940,'external':final,'scratchInventory':first,'formalCredit':0,'builds':0,'crossRunReuse':False})
except Exception as exc:
    emit('TERMINAL_REFUSAL',{'reason':str(exc) if re.fullmatch(r'[A-Z0-9_]+',str(exc)) else type(exc).__name__,'verified':verified,'settlement':'UNKNOWN','formalCredit':0,'builds':0})
    raise
