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
# Detached from the console only, NOT from a job. Preserve suspended start,
# explicit inherited stdio handles and assignment before resume. No breakaway.
ACQUISITION_CREATION_FLAGS=0x00000004 | 0x00000008

def blob(path):
    raw=path.read_bytes()
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def command(url,dest,size):
    return list(map(str,[CURL,'--disable','--silent','--show-error','--fail','--proto','=https','--max-redirs','0','--noproxy','*','--retry','0','--connect-timeout','10','--max-time','90','--max-filesize',str(size),'--header','Accept-Encoding: identity','--no-ssl-auto-client-cert','--output',dest,'--url',url]))

def retry_allowed(code, owned, external, attempt, remaining, budget):
    return (code==35 and owned is True and external is True and attempt==1
            and remaining>=15 and budget>0)

CONSOLE_PATH_HASH='25193318e83d0508392efa098b6d93e382601c47bc929caf9e99a02278d20e34'

def console_identity_matches(root, child, pid, member):
    return (member is True and child[0]==pid and pid!=root[0]
            and child[1]>=root[1] and hashlib.sha256(child[2].encode()).hexdigest()==CONSOLE_PATH_HASH)

def complete_accounting(total, active, ids, root_pid, witnesses):
    known={root_pid,*witnesses}
    return (len(known) in (1,2) and total==len(known) and active==len(ids)
            and len(set(ids))==len(ids) and set(ids)<=known)


CONSOLE=Path(r'C:\Windows\System32\conhost.exe')

def admit_console(pwsh, env, work, file_identity, deadline):
    import subprocess
    pwsh=Path(pwsh)
    require(pwsh==Path(r'C:\Program Files\PowerShell\7\pwsh.exe')
            and pwsh.resolve(strict=True)==pwsh,'ACQUISITION_SIGNATURE_TOOL')
    require(hashlib.sha256(os.path.normcase(str(CONSOLE)).encode()).hexdigest()==CONSOLE_PATH_HASH,
            'ACQUISITION_CONSOLE_PATH')
    before=file_identity(CONSOLE)
    script=("$ErrorActionPreference='Stop'; $p='C:\\Windows\\System32\\conhost.exe'; "
            "$s=Get-AuthenticodeSignature -LiteralPath $p; "
            "if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch '(?:^|, )O=Microsoft Corporation(?:,|$)'){throw 'CONSOLE_SIGNATURE'}; "
            "(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant()")
    remaining=deadline-time.monotonic()
    require(remaining>=1,'ACQUISITION_DEADLINE')
    actual=subprocess.check_output([str(pwsh),'-NoProfile','-NonInteractive','-Command',script],
                                   cwd=work,env=env,timeout=min(30,remaining),text=True).strip()
    require(actual==before['sha256'] and file_identity(CONSOLE)==before,'ACQUISITION_CONSOLE_SIGNATURE_PIN')
    return before

def owned_attempt(args, work, scratch, env, seconds, pwsh):
    import ctypes as C
    from ctypes import wintypes as W
    import _winapi as win
    import msvcrt
    import subprocess
    from rapid_owned_job_observer import OwnedJobObservation
    from rapid_owned_compiler_cleanup import Identity,file_identity
    from rapid_native_settlement import exclusive_digest,plain
    require(1<=seconds<=100 and not os.path.lexists(scratch),'ACQUISITION_ATTEMPT_SCOPE')
    end=time.monotonic()+seconds
    scratch.mkdir()
    log=scratch/'curl.log';body=scratch/'body'
    require(args[-4]=='--output' and Path(args[-3])==body and args[-2]=='--url','ACQUISITION_OUTPUT_SCOPE')
    file=file_identity(CURL)
    require(file['sha256']==CURL_SHA,'ACQUISITION_CURL_PIN')
    console_file=admit_console(pwsh,env,work,file_identity,end)
    require(time.monotonic()<end,'ACQUISITION_DEADLINE')
    job=OwnedJobObservation();ph=th=None;resumed=False;drained=False
    identity=Identity();witnesses={};total=None
    try:
        with log.open('xb') as out,open(os.devnull,'rb') as inp:
            handles=[msvcrt.get_osfhandle(f.fileno()) for f in (inp,out)]
            startup=subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESTDHANDLES,
                hStdInput=handles[0],hStdOutput=handles[1],hStdError=handles[1],
                lpAttributeList={'handle_list':handles})
            try:
                for handle in handles:os.set_handle_inheritable(handle,True)
                ph,th,pid,_=win.CreateProcess(str(CURL),subprocess.list2cmdline(args),None,None,
                    True,ACQUISITION_CREATION_FLAGS,env,str(work),startup)
            finally:
                for handle in handles:os.set_handle_inheritable(handle,False)
            job.admit_suspended_root(ph,pid)
            root_id=identity.read(ph)
            require(root_id[0]==pid and root_id[2]==os.path.normcase(str(CURL)),'ACQUISITION_ROOT_IMAGE')
            resume=C.WinDLL('kernel32',use_last_error=True).ResumeThread
            resume.argtypes=[W.HANDLE];resume.restype=W.DWORD
            require(resume(th)==1,'ACQUISITION_RESUME');resumed=True
            win.CloseHandle(th);th=None
            while time.monotonic()<end:
                require(log.stat().st_size<=65536,'ACQUISITION_LOG_BOUND')
                try:total,active,ids=job.snapshot()
                except RuntimeError as exc:
                    if str(exc)!='OWNED_JOB_INVENTORY_UNSTABLE':raise
                    time.sleep(.05);continue
                require(total<=2,'ACQUISITION_UNEXPECTED_CHILD_COUNT')
                for child in ids:
                    if child==pid:continue
                    if child in witnesses:
                        h,ident=witnesses[child]
                        require(identity.read(h)==ident and job.contains(h),'ACQUISITION_CONSOLE_IDENTITY_DRIFT')
                        continue
                    require(not witnesses,'ACQUISITION_UNEXPECTED_CHILD_COUNT')
                    h=win.OpenProcess(0x00101000,False,child)
                    try:
                        ident=identity.read(h)
                        require(console_identity_matches(root_id,ident,child,job.contains(h))
                                and file_identity(CONSOLE)==console_file,'ACQUISITION_CONSOLE_ROLE')
                        witnesses[child]=(h,ident)
                    except BaseException:
                        win.CloseHandle(h);raise
                    print('RAPID_ACQUISITION_CONSOLE_ADMITTED '+json.dumps({
                        'imagePathSha256':CONSOLE_PATH_HASH,'imageSha256':console_file['sha256'],
                        'imageBytes':console_file['bytes'],'microsoftSignatureVerified':True,
                        'member':True,'birthNotBeforeRoot':True},sort_keys=True),flush=True)
                if not complete_accounting(total,active,ids,pid,witnesses):
                    # Bounded counts only. Never expose PID, process path, URL or data.
                    print('RAPID_ACQUISITION_ACCOUNTING_REFUSED '+json.dumps({
                        'total':total,'active':active,'listed':len(ids),
                        'retained':1+len(witnesses),'rootListed':pid in ids,
                        'rootSignaled':win.WaitForSingleObject(ph,0)==0,
                        'unknownActive':sum(x!=pid and x not in witnesses for x in ids),
                        'consoleDetached':True,'settlement':'UNKNOWN'},sort_keys=True),flush=True)
                    raise RuntimeError('ACQUISITION_UNOBSERVED_MEMBER')
                if win.WaitForSingleObject(ph,0)==0 and active==0:
                    retained=[h for h,_ in witnesses.values()]
                    if job.observed_drained(retained,total):
                        require(job.snapshot()==(total,0,()) and complete_accounting(total,0,(),pid,witnesses),
                                'ACQUISITION_DRAIN_COUNT_DRIFT')
                        code=win.GetExitCodeProcess(ph);drained=True;break
                time.sleep(.05)
        require(drained and file_identity(CURL)==file and file_identity(CONSOLE)==console_file,
                'ACQUISITION_SETTLEMENT_UNKNOWN')
        log_size,log_hash=exclusive_digest(scratch,log)
        require(log_size<=65536,'ACQUISITION_LOG_BOUND')
        partial=None
        if os.path.lexists(body):
            st=plain(scratch,body)
            require(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'ACQUISITION_PARTIAL_SCOPE')
            n,d=exclusive_digest(scratch,body);partial={'bytes':n,'sha256':d}
        return {'exit':code,'ownedDrain':True,'repeatedZero':True,'total':total,'retainedHandles':1+len(witnesses),
                'consoleMembers':len(witnesses),
                'log':{'bytes':log_size,'sha256':log_hash},'body':partial}
    finally:
        if ph is not None and not resumed and win.WaitForSingleObject(ph,0)==258:
            win.TerminateProcess(ph,1);win.WaitForSingleObject(ph,5000)
        for handle in (th,ph,*(h for h,_ in witnesses.values())):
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
                                work,scratch,env,left,pwsh)
            emit('ACQUISITION_ATTEMPT',{'command_id':command_id,'attempt':attempt,**value})
            external=await_stage_settlement(baseline,sample,
                on_refusal=lambda details:emit('ACQUISITION_EXTERNAL_REFUSED',{'command_id':command_id,'attempt':attempt,**details}))
            emit('ACQUISITION_EXTERNAL',{'command_id':command_id,'attempt':attempt,**external})
            if value['exit']==0:
                body=scratch/'body';require(value['body'] is not None and value['body']['bytes']==row['bytes'],'ACQUISITION_BODY_SIZE')
                with body.open('rb') as f:actual=hashlib.file_digest(f,'sha512').hexdigest()
                require(actual==expected and exclusive_digest(scratch,body)==(value['body']['bytes'],value['body']['sha256'])
                        and not os.path.lexists(dest),'ACQUISITION_BODY_IDENTITY')
                body.rename(dest)
                emit('ACQUISITION_VERIFIED',{'command_id':command_id,'attempts':attempt,'bytes':row['bytes'],'sha512':expected})
                return ''
            if value['exit']!=35 or attempt!=1:raise RuntimeError('ACQUISITION_COMMAND_FAILED')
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

class ConsoleAccountingPolicy(unittest.TestCase):
    def test_console_detachment_preserves_suspended_job_assignment(self):
        self.assertEqual(ACQUISITION_CREATION_FLAGS,0x0000000c)
        self.assertFalse(ACQUISITION_CREATION_FLAGS & (0x01000000|0x08000000|0x00000010))
    def test_exact_role_and_birth(self):
        root=(10,100,r'c:\windows\system32\curl.exe')
        child=(20,101,r'c:\windows\system32\conhost.exe')
        self.assertTrue(console_identity_matches(root,child,20,True))
        for candidate,pid,member in [(child,21,True),(child,20,False),
                ((20,99,child[2]),20,True),((10,101,child[2]),10,True),
                ((20,101,r'c:\temp\conhost.exe'),20,True),
                ((20,101,r'c:\windows\system32\cmd.exe'),20,True)]:
            self.assertFalse(console_identity_matches(root,candidate,pid,member))
    def test_root_only_and_exact_child(self):
        for args in [(1,1,(10,),10,()),(1,0,(),10,()),
                     (2,2,(10,20),10,(20,)),(2,1,(20,),10,(20,)),
                     (2,0,(),10,(20,))]:
            self.assertTrue(complete_accounting(*args))
    def test_unobserved_extra_or_duplicate_refused(self):
        for args in [(2,0,(),10,()),(3,0,(),10,(20,)),
                     (3,0,(),10,(20,30)),(2,1,(99,),10,(20,)),
                     (2,2,(20,20),10,(20,)),(2,1,(10,20),10,(20,)),
                     (1,0,(),10,(20,))]:
            self.assertFalse(complete_accounting(*args))
