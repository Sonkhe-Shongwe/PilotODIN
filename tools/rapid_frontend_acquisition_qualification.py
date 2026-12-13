"""Owner-approved one-use acquisition qualification. No installation/build or output transfer."""
import base64, hashlib, json, os, re, shutil, sys, time
from pathlib import Path
control,candidate,runner=map(lambda x:Path(x).resolve(strict=True),sys.argv[1:4])
sys.path.insert(0,str(candidate/'qa/p4_production_kit'))
sys.path.insert(0,str(control/'tools'))
import assembly_frontend as front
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
pwsh=Path(sys.argv[4]).resolve(strict=True)
folder=candidate/'qa/p4_production_kit'
require(blob(folder/'assembly_frontend.py')==FRONTEND and blob(folder/'desktop_inputs.RECONCILED.json')==PLAN,'ACQUISITION_PLAN_PIN')
lock=candidate/'frontend/package-lock.json'
require(blob(lock)=='5ee5736f9672e117c981b97446376cfb907d27c6','LOCK_PIN')
plan=json.loads((folder/'desktop_inputs.RECONCILED.json').read_text(encoding='utf-8'))
front.validate(json.loads(lock.read_bytes()),plan)
rows=plan['npm']['rows']
require(all('private disposable' in x['prior_review']['scope'].lower() for x in rows),'APPLICABLE_RIGHTS')
work=runner/'P4-RAPID-FRONTEND-ACQUISITION-QUALIFICATION-01'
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
            value=owned_attempt(command(row['url'],scratch/'body',row['bytes']),work,scratch,env,remaining)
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
    require(first==inventory(work) and verified==30 and blob(lock)=='5ee5736f9672e117c981b97446376cfb907d27c6','ACQUISITION_FINAL_SCOPE')
    emit('TERMINAL_PASS',{'verified':verified,'expected':30,'bytes':30978940,'external':final,'scratchInventory':first,'formalCredit':0,'builds':0,'crossRunReuse':False})
except Exception as exc:
    emit('TERMINAL_REFUSAL',{'reason':str(exc) if re.fullmatch(r'[A-Z0-9_]+',str(exc)) else type(exc).__name__,'verified':verified,'settlement':'UNKNOWN','formalCredit':0,'builds':0})
    raise
