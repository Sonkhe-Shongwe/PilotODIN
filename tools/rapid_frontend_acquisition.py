"""Exact npm acquisition retry, only inside the admitted hosted frontend adapter.
No TLS changes, no alternate URLs, no unknown-settlement retry or product reuse.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
import unittest

from rapid_owned_cargo import require

FRONTEND='02de2bf3241a7706355d3bba96153d2c72ba31b8'
PLAN='809f6bf74eb23a374d4ff3a685dcbb1f117ceab0'
OP='P4-D1-STATIC-ASSEMBLY-01'
CURL=Path(r'C:\Windows\System32\curl.exe')
CURL_SHA='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'

def blob(path):
    raw=path.read_bytes()
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def command(url,dest,size):
    return list(map(str,[CURL,'--disable','--silent','--show-error','--fail','--proto','=https','--max-redirs','0','--noproxy','*','--retry','0','--connect-timeout','10','--max-time','90','--max-filesize',str(size),'--header','Accept-Encoding: identity','--no-ssl-auto-client-cert','--output',dest,'--url',url]))

def retry_allowed(code, owned, external, attempt, remaining, budget):
    return (code==35 and owned is True and external is True and attempt==1
            and remaining>=15 and budget>0)

def owned_attempt(args, work, scratch, env, seconds):
    import ctypes as C
    from ctypes import wintypes as W
    import _winapi as win
    import msvcrt
    import subprocess
    from rapid_owned_job_observer import OwnedJobObservation
    from rapid_owned_compiler_cleanup import Identity,file_identity
    from rapid_native_settlement import exclusive_digest,plain
    require(1<=seconds<=100 and not os.path.lexists(scratch),'ACQUISITION_ATTEMPT_SCOPE')
    scratch.mkdir()
    log=scratch/'curl.log';body=scratch/'body'
    require(args[-4]=='--output' and Path(args[-3])==body and args[-2]=='--url','ACQUISITION_OUTPUT_SCOPE')
    file=file_identity(CURL)
    require(file['sha256']==CURL_SHA,'ACQUISITION_CURL_PIN')
    job=OwnedJobObservation();ph=th=None;resumed=False;drained=False
    try:
        with log.open('xb') as out,open(os.devnull,'rb') as inp:
            handles=[msvcrt.get_osfhandle(f.fileno()) for f in (inp,out)]
            startup=subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESTDHANDLES,
                hStdInput=handles[0],hStdOutput=handles[1],hStdError=handles[1],
                lpAttributeList={'handle_list':handles})
            try:
                for handle in handles:os.set_handle_inheritable(handle,True)
                ph,th,pid,_=win.CreateProcess(str(CURL),subprocess.list2cmdline(args),None,None,
                    True,4|0x08000000,env,str(work),startup)
            finally:
                for handle in handles:os.set_handle_inheritable(handle,False)
            job.admit_suspended_root(ph,pid)
            require(Identity().read(ph)[2]==os.path.normcase(str(CURL)),'ACQUISITION_ROOT_IMAGE')
            resume=C.WinDLL('kernel32',use_last_error=True).ResumeThread
            resume.argtypes=[W.HANDLE];resume.restype=W.DWORD
            require(resume(th)==1,'ACQUISITION_RESUME');resumed=True
            win.CloseHandle(th);th=None
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                require(log.stat().st_size<=65536,'ACQUISITION_LOG_BOUND')
                try:total,active,ids=job.snapshot()
                except RuntimeError as exc:
                    if str(exc)!='OWNED_JOB_INVENTORY_UNSTABLE':raise
                    time.sleep(.05);continue
                if not (total==1 and ids in ((),(pid,))):
                    # Diagnostic only: never accept or reuse this refused attempt.
                    # Inspect only actual job members; never terminate resumed work.
                    first={'total':total,'active':active,'listed':len(ids),'rootListed':pid in ids,
                           'rootSignalled':win.WaitForSingleObject(ph,0)==0}
                    print('RAPID_ACQUISITION_FIRST_REFUSAL '+json.dumps(first,sort_keys=True),flush=True)
                    witnesses={}; unknown=False; final=None
                    try:
                        until=min(end,time.monotonic()+25)
                        while True:
                            for child in ids:
                                if child==pid or child in witnesses:continue
                                try:
                                    h=win.OpenProcess(0x00101000,False,child)
                                except OSError as exc:
                                    unknown=True
                                    print('RAPID_ACQUISITION_CHILD_UNAVAILABLE '+json.dumps({'error':getattr(exc,'winerror',None)},sort_keys=True),flush=True)
                                    continue
                                try:
                                    ident=Identity().read(h)
                                    require(ident[0]==child and job.contains(h),'ACQUISITION_CHILD_IDENTITY')
                                    witnesses[child]=h
                                    print('RAPID_ACQUISITION_CHILD_IDENTITY '+json.dumps({
                                        'image':Path(ident[2]).name,'birth':str(ident[1]),
                                        'imagePathSha256':hashlib.sha256(ident[2].encode()).hexdigest(),
                                        'member':True,'signalled':win.WaitForSingleObject(h,0)==0},sort_keys=True),flush=True)
                                except Exception as exc:
                                    unknown=True;win.CloseHandle(h)
                                    print('RAPID_ACQUISITION_CHILD_REFUSED '+json.dumps({'type':type(exc).__name__,'error':getattr(exc,'winerror',None)},sort_keys=True),flush=True)
                            if time.monotonic()>=until:break
                            if active==0 and win.WaitForSingleObject(ph,0)==0:
                                known=(total==1+len(witnesses) and not unknown)
                                final={'total':total,'known':1+len(witnesses),'rootExit':win.GetExitCodeProcess(ph),
                                       'allIdentitiesObserved':known,'repeatedZero':job.observed_drained(list(witnesses.values()),total)}
                                break
                            time.sleep(.1)
                            try:total,active,ids=job.snapshot()
                            except RuntimeError as exc:
                                if str(exc)!='OWNED_JOB_INVENTORY_UNSTABLE':raise
                                unknown=True;break
                    except Exception as exc:
                        print('RAPID_ACQUISITION_REFUSAL_OBSERVER_ERROR '+json.dumps({'type':type(exc).__name__},sort_keys=True),flush=True)
                    finally:
                        for h in witnesses.values():win.CloseHandle(h)
                    print('RAPID_ACQUISITION_REFUSAL_OBSERVATION '+json.dumps({'final':final,'accepted':False},sort_keys=True),flush=True)
                    raise RuntimeError('ACQUISITION_UNEXPECTED_CHILD')
                if win.WaitForSingleObject(ph,0)==0 and active==0 and job.observed_drained([],1):
                    code=win.GetExitCodeProcess(ph);drained=True;break
                time.sleep(.05)
        require(drained and file_identity(CURL)==file,'ACQUISITION_SETTLEMENT_UNKNOWN')
        log_size,log_hash=exclusive_digest(scratch,log)
        require(log_size<=65536,'ACQUISITION_LOG_BOUND')
        partial=None
        if os.path.lexists(body):
            st=plain(scratch,body)
            require(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'ACQUISITION_PARTIAL_SCOPE')
            n,d=exclusive_digest(scratch,body);partial={'bytes':n,'sha256':d}
        return {'exit':code,'ownedDrain':True,'repeatedZero':True,'total':1,
                'log':{'bytes':log_size,'sha256':log_hash},'body':partial}
    finally:
        if ph is not None and not resumed and win.WaitForSingleObject(ph,0)==258:
            win.TerminateProcess(ph,1);win.WaitForSingleObject(ph,5000)
        for handle in (th,ph):
            if handle is not None:win.CloseHandle(handle)
        job.close()

def install(folder,pwsh):
    from rapid_owned_engine import admitted_host
    from rapid_native_settlement import process_snapshot,reject_survivors,await_stage_settlement,exclusive_digest,plain
    import assembly_frontend as module
    require(Path(module.__file__).resolve(strict=True)==folder/'assembly_frontend.py'
            and blob(folder/'assembly_frontend.py')==FRONTEND
            and blob(folder/'desktop_inputs.RECONCILED.json')==PLAN,'ACQUISITION_SOURCE_PIN')
    plan=json.loads((folder/'desktop_inputs.RECONCILED.json').read_text(encoding='utf-8'))
    rows={x['url']:x for x in plan['npm']['rows']}
    require(len(rows)==30,'ACQUISITION_PLAN_COUNT')
    original=module.run_command
    remaining_retries=2;seen=set()
    def bound(work,argv,cwd,env,seconds,command_id,emit,native=False):
        nonlocal remaining_retries
        args=list(map(str,argv))
        if Path(args[0])!=CURL or args[-1] not in rows:
            return original(work,argv,cwd,env,seconds,command_id,emit,native=native)
        runner=admitted_host(env);row=rows[args[-1]];dest=work/'archives'/row['filename']
        require(native is False and work==runner/(OP+'-frontend') and cwd==work
                and args==command(row['url'],dest,row['bytes']) and args[-1] not in seen
                and not os.path.lexists(dest) and re.fullmatch(r'[@a-zA-Z0-9_.-]+\.tgz',dest.name)
                and 1<=seconds<=100,'ACQUISITION_COMMAND_SCOPE')
        seen.add(args[-1])
        parent=work/'acquisition-attempts'
        if not parent.exists():parent.mkdir()
        require(stat.S_ISDIR(plain(work,parent).st_mode),'ACQUISITION_SCRATCH_SCOPE')
        sample=lambda:process_snapshot(pwsh,env,work)
        baseline=sample();reject_survivors(baseline,baseline)
        end=time.monotonic()+seconds
        expected=base64.b64decode(row['integrity'][7:],validate=True).hex()
        for attempt in (1,2):
            scratch=parent/('%03d-%d'%(command_id,attempt))
            left=int(end-time.monotonic())
            require(left>=1,'ACQUISITION_DEADLINE')
            # Curl itself never retries. Each attempt gets a new body and log.
            value=owned_attempt(command(row['url'],scratch/'body',row['bytes']),
                                work,scratch,env,left)
            emit('ACQUISITION_ATTEMPT',{'command_id':command_id,'attempt':attempt,**value})
            if value['exit']==0:
                body=scratch/'body';require(value['body'] is not None and value['body']['bytes']==row['bytes'],'ACQUISITION_BODY_SIZE')
                with body.open('rb') as f:actual=hashlib.file_digest(f,'sha512').hexdigest()
                require(actual==expected and exclusive_digest(scratch,body)==(value['body']['bytes'],value['body']['sha256'])
                        and not os.path.lexists(dest),'ACQUISITION_BODY_IDENTITY')
                body.rename(dest)
                emit('ACQUISITION_VERIFIED',{'command_id':command_id,'attempts':attempt,'bytes':row['bytes'],'sha512':expected})
                return ''
            if value['exit']!=35 or attempt!=1:raise RuntimeError('ACQUISITION_COMMAND_FAILED')
            external=await_stage_settlement(baseline,sample)
            require(retry_allowed(value['exit'],value['ownedDrain'],external['cleanSamples']==2 and external['survivors']==0,
                                  attempt,int(end-time.monotonic()),remaining_retries),'ACQUISITION_RETRY_REFUSED')
            remaining_retries-=1
            emit('ACQUISITION_RETRY_ADMITTED',{'command_id':command_id,'exit':35,'external':external,
                  'remainingBudget':remaining_retries,'freshDestination':True})
            time.sleep(.5)
        raise RuntimeError('ACQUISITION_RETRY_EXHAUSTED')
    module.run_command=bound

class RetryPolicy(unittest.TestCase):
    def test_only_settled_tls35_once(self):
        self.assertTrue(retry_allowed(35,True,True,1,30,2))
        for args in [(60,True,True,1,30,2),(28,True,True,1,30,2),
                     (35,False,True,1,30,2),(35,True,False,1,30,2),
                     (35,True,True,2,30,2),(35,True,True,1,14,2),(35,True,True,1,30,0)]:
            self.assertFalse(retry_allowed(*args))
    def test_original_tls_policy(self):
        args=command('https://registry.npmjs.org/x/-/x-1.0.0.tgz',Path('fresh'),100)
        self.assertIn('--no-ssl-auto-client-cert',args)
        self.assertNotIn('--insecure',args)
        self.assertEqual(args[args.index('--retry')+1],'0')
        self.assertEqual(args[args.index('--proto')+1],'=https')
        self.assertEqual(args[args.index('--max-redirs')+1],'0')
