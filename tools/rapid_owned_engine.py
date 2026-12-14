"""Scoped owned Pillow compiler command and tiny Windows qualification.

No ordinary QA termination, no foreign process termination, no job-wide kill.
The existing assembly adapter still independently validates wheel and engine.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import time

from rapid_owned_cargo import HELPER, LINKER, build_scratch_stamp, require

BUILD_BLOB = '74132571493b2b3d424e32f170921718c7d9b533'
DIAGNOSTIC_BLOB = 'a017882b26348c5546aa45d03b84ddfc3feebb97'
ASSEMBLY_BLOB = '81433c1572f8982a7af49c1321137543e1451aee'
WHEEL = 'pillow-13.1.0.dev0-cp311-cp311-win_amd64.whl'
FIXTURE = 'P4-RAPID-ENGINE-OWNED-COMPILE-02'
PRODUCT = 'P4-D1-STATIC-ASSEMBLY-01-engine'
MAX_LOG = 8 * 1024**2

def blob(path):
    body = path.read_bytes()
    return hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()

def exact_helpers(ids, witnesses, helper, root_birth, member, read, wait):
    """All active members must be independently retained exact helper identities."""
    if not ids or len(set(ids)) != len(ids):
        return False
    for pid in ids:
        if pid not in witnesses:
            return False
        handle, identity = witnesses[pid]
        if (identity is None or identity[0] != pid or identity[1] < root_birth
                or identity[2] != os.path.normcase(str(helper)) or wait(handle,0) != 258
                or not member(handle) or read(handle) != identity):
            return False
    return all(wait(handle,0)==0 for pid,(handle,_) in witnesses.items() if pid not in ids)

def observe_engine_child(job, child, handle, identity, wait, known, stats, *, first):
    """A retained owned handle can be observed without being termination-eligible.
    An image refusal permanently removes eligibility for this handle; only
    positive natural exit and stable zero accounting settle it. No PID fallback.
    """
    status=wait(handle,0)
    require(status in (0,258) and identity.pid(handle)==child,'ENGINE_CHILD_HANDLE')
    if first or status==258:
        require(job.contains(handle),'ENGINE_CHILD_MEMBERSHIP')
    if status==0:
        return None if first else known
    if not first and known is None:
        return None
    try:
        observed=identity.read(handle)
    except RuntimeError as exc:
        if str(exc)!='COMPILER_PROCESS_IMAGE':raise
        after=wait(handle,0)
        require(after in (0,258),'ENGINE_CHILD_WAIT')
        if after==258:require(job.contains(handle),'ENGINE_CHILD_MEMBERSHIP')
        key=f'{getattr(exc,"winerror",-1)}:{status}:{after}'
        stats[key]=stats.get(key,0)+1
        return None
    require(observed[0]==child and (first or observed==known),'ENGINE_CHILD_DRIFT')
    return observed


def require_child_absent(job, child, deadline, *, clock=time.monotonic, pause=time.sleep):
    """Recheck an OpenProcess failure; only a stable absent PID is admissible.

    A changing inventory is not absence. Retry observation only, within the
    original command deadline and a one-second/20-sample local bound.
    """
    end = min(deadline, clock() + 1.0)
    for _ in range(20):
        if clock() >= end:
            break
        try:
            _, _, ids = job.snapshot()
        except RuntimeError as exc:
            if str(exc) != 'OWNED_JOB_INVENTORY_UNSTABLE':
                raise
            if clock() + .05 >= end:
                break
            pause(.05)
            continue
        require(clock() < end, 'ENGINE_CHILD_OPEN_RECHECK_TIMEOUT')
        require(child not in ids, 'ENGINE_CHILD_OPEN')
        return
    raise RuntimeError('ENGINE_CHILD_OPEN_RECHECK_TIMEOUT')


def root_completion(wait, exit_code, handle):
    status=wait(handle,0)
    require(status in (0,258),'ENGINE_ROOT_WAIT')
    if status==258:return None
    code=exit_code(handle)
    require(code==0,'ENGINE_COMPILER_NONZERO')
    return code


def admitted_host(env):
    require(os.name=='nt' and all(env.get(k)==v for k,v in {
        'GITHUB_ACTIONS':'true','RUNNER_ENVIRONMENT':'github-hosted','RUNNER_OS':'Windows',
        'RUNNER_ARCH':'X64','GITHUB_REPOSITORY':'Sonkhe-Shongwe/PilotODIN',
        'GITHUB_REF':'refs/heads/qa/standing-hosted-engineering','GITHUB_RUN_ATTEMPT':'1'
    }.items()),'ENGINE_COMPILER_HOST')
    return Path(env['RUNNER_TEMP']).resolve(strict=True)

def _owned(args, cwd, env, log, seconds, helper, linker, pwsh, proof, *, scope):
    import ctypes as C
    from ctypes import wintypes as W
    import msvcrt
    import subprocess
    import _winapi as win
    from rapid_owned_build_observer import OwnedBuildObservation
    from rapid_owned_compiler_cleanup import Identity, file_identity, ACCESS, WAIT
    from rapid_native_settlement import process_snapshot, reject_survivors, exclusive_digest
    runner=admitted_host(env)
    require(scope in ('TINY_MANAGED_C_FIXTURE','PINNED_PILLOW_NATIVE_BUILD','MULTI_CHILD_OBSERVATION','CONSOLIDATED_COMPILER_LIFECYCLE')
            and cwd.is_relative_to(runner) and log.is_relative_to(runner)
            and not os.path.lexists(log) and 1<=seconds<=3300,'ENGINE_COMPILER_SCOPE')
    require(helper==linker.with_name('vctip.exe') and file_identity(helper)==HELPER
            and file_identity(linker)==LINKER,'ENGINE_COMPILER_PIN')
    sig_env=dict(env);sig_env['RAPID_HELPER_PATH']=str(helper)
    script=("$ErrorActionPreference='Stop'; $s=Get-AuthenticodeSignature -LiteralPath $env:RAPID_HELPER_PATH; "
            "if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch '(?:^|, )O=Microsoft Corporation(?:,|$)'){throw 'HELPER_SIGNATURE'}; "
            "(Get-FileHash -LiteralPath $env:RAPID_HELPER_PATH -Algorithm SHA256).Hash.ToLowerInvariant()")
    require(subprocess.check_output([str(pwsh),'-NoProfile','-NonInteractive','-Command',script],
            cwd=cwd,env=sig_env,timeout=30,text=True).strip()==HELPER['sha256'],'ENGINE_HELPER_SIGNATURE')
    root=Path(args[0]);root_file=file_identity(root)
    baseline=process_snapshot(pwsh,env,cwd);reject_survivors(baseline,baseline)
    job=OwnedBuildObservation();identity=Identity()
    ph=th=term=None;witnesses={};resumed=False;grace=None;pre=None;terminated=0;drained=False;image_refusals={};root_exit=None;last_counts=None;output_recorded=False
    try:
        with log.open('xb') as out,open(os.devnull,'rb') as inp:
            handles=[msvcrt.get_osfhandle(f.fileno()) for f in (inp,out)]
            startup=subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESTDHANDLES,
                hStdInput=handles[0],hStdOutput=handles[1],hStdError=handles[1],
                lpAttributeList={'handle_list':handles})
            try:
                for h in handles:os.set_handle_inheritable(h,True)
                ph,th,pid,_=win.CreateProcess(str(root),subprocess.list2cmdline(args),None,None,
                    True,4|0x08000000,env,str(cwd),startup)
            finally:
                for h in handles:os.set_handle_inheritable(h,False)
            job.admit_suspended_root(ph,pid);root_id=identity.read(ph)
            require(root_id[2]==os.path.normcase(str(root)),'ENGINE_COMPILER_ROOT')
            resume=C.WinDLL('kernel32',use_last_error=True).ResumeThread
            resume.argtypes=[W.HANDLE];resume.restype=W.DWORD
            require(resume(th)==1,'ENGINE_COMPILER_RESUME');resumed=True
            win.CloseHandle(th);th=None
        def verified_output():
            require(file_identity(root)==root_file and file_identity(helper)==HELPER
                    and file_identity(linker)==LINKER,'ENGINE_COMPILER_DRIFT')
            size,digest=exclusive_digest(log.parent,log)
            require(size<=MAX_LOG,'ENGINE_COMPILER_LOG_BOUND')
            value=proof()
            require(exclusive_digest(log.parent,log)==(size,digest),'ENGINE_COMPILER_LOG_DRIFT')
            return {'output':value,'log':{'bytes':size,'sha256':digest}}
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            require(log.stat().st_size<=MAX_LOG,'ENGINE_COMPILER_LOG_BOUND')
            try:total,active,ids=job.snapshot()
            except RuntimeError as exc:
                if str(exc)!='OWNED_JOB_INVENTORY_UNSTABLE':raise
                time.sleep(.05);continue
            last_counts=(total,active,ids)
            for child in ids:
                if child==pid:continue
                if child in witnesses:
                    handle,ident=witnesses[child]
                    observed=observe_engine_child(job,child,handle,identity,win.WaitForSingleObject,
                                                  ident,image_refusals,first=False)
                    witnesses[child]=(handle,observed)
                    continue
                try:handle=win.OpenProcess(ACCESS,False,child)
                except OSError:
                    require_child_absent(job,child,end)
                    continue
                try:
                    ident=observe_engine_child(job,child,handle,identity,win.WaitForSingleObject,
                                               None,image_refusals,first=True)
                    require(ident is None or ident[1]>=root_id[1],'ENGINE_CHILD_BIRTH')
                    witnesses[child]=(handle,ident)
                except BaseException:win.CloseHandle(handle);raise
            if root_completion(win.WaitForSingleObject,win.GetExitCodeProcess,ph)==0:
                if root_exit is None:
                    root_exit=0
                    print('RAPID_ENGINE_ROOT_COMPLETION '+json.dumps({'scope':scope,'rootExit':0,'settlement':'NOT_YET_VERIFIED'},sort_keys=True),flush=True)
                if active==0 and job.observed_drained([x[0] for x in witnesses.values()],1):
                    drained=True;break
                if scope!='MULTI_CHILD_OBSERVATION' and exact_helpers(ids,witnesses,helper,root_id[1],job.contains,identity.read,win.WaitForSingleObject):
                    key=(total,ids)
                    if grace is None or grace[0]!=key:
                        grace=(key,time.monotonic());time.sleep(.05);continue
                    if time.monotonic()-grace[1]<5:time.sleep(.05);continue
                    candidate=verified_output()
                    if pre is None:
                        pre=candidate
                        print('RAPID_ENGINE_OUTPUT_VERIFIED '+json.dumps({'scope':scope,'proof':pre,'settlement':'NOT_YET_VERIFIED'},sort_keys=True),flush=True)
                        output_recorded=True
                    require(candidate==pre and job.snapshot()==(total,active,ids)
                            and win.GetExitCodeProcess(ph)==0,'ENGINE_CLEANUP_OUTPUT_OR_JOB_DRIFT')
                    child=ids[0];handle,ident=witnesses[child]
                    term=win.OpenProcess(ACCESS|1,False,child)
                    require(job.contains(term) and identity.read(term)==ident
                            and win.WaitForSingleObject(term,0)==WAIT
                            and exact_helpers(ids,witnesses,helper,root_id[1],job.contains,identity.read,win.WaitForSingleObject)
                            and job.snapshot()==(total,active,ids),'ENGINE_CLEANUP_FINAL_GUARD')
                    win.TerminateProcess(term,0)
                    require(win.WaitForSingleObject(term,5000)==0,'ENGINE_HELPER_NOT_SETTLED')
                    terminated+=1;win.CloseHandle(term);term=None;grace=None
                else:grace=None
            time.sleep(.05)
        if not drained:
            # Preserve diagnostic evidence, never admit a reusable component.
            if root_exit==0 and not output_recorded:
                try:
                    candidate=verified_output()
                except (RuntimeError,OSError,ValueError,KeyError) as exc:
                    print('RAPID_ENGINE_OUTPUT_NOT_ADMITTED '+json.dumps({'scope':scope,'errorType':type(exc).__name__},sort_keys=True),flush=True)
                else:
                    print('RAPID_ENGINE_OUTPUT_VERIFIED '+json.dumps({'scope':scope,'proof':candidate,'settlement':'UNKNOWN'},sort_keys=True),flush=True)
            require(False,'ENGINE_COMPILER_DRAIN_TIMEOUT')
        post=verified_output()
        require(pre is None or pre==post,'ENGINE_COMPILER_POST_CLEANUP_DRIFT')
        if not output_recorded:
            print('RAPID_ENGINE_OUTPUT_VERIFIED '+json.dumps({'scope':scope,'proof':post,'settlement':'NOT_YET_VERIFIED'},sort_keys=True),flush=True)
        # Retain independent owned/output proof even when an external observation refuses.
        print('RAPID_ENGINE_OWNED_DRAIN '+json.dumps({'scope':scope,'rootExit':0,
            'helpersTerminated':terminated,'total':total,'retainedHandles':1+len(witnesses),
            'repeatedZero':True,'proof':post,'imageRefusals':image_refusals,'externalSettlement':'NOT_YET_VERIFIED'},
            sort_keys=True),flush=True)
        from rapid_native_settlement import await_stage_settlement
        external=await_stage_settlement(baseline,lambda:process_snapshot(pwsh,env,cwd))
        require(verified_output()==post and job.observed_drained([x[0] for x in witnesses.values()],1),
                'ENGINE_COMPILER_FINAL_SETTLEMENT')
        reject_survivors(baseline,process_snapshot(pwsh,env,cwd))
        return {'scope':scope,'rootExit':0,'helpersTerminated':terminated,'total':total,
            'retainedHandles':1+len(witnesses),'repeatedZero':True,'proof':post,'imageRefusals':image_refusals,'externalSettlement':external,
            'fullProductSettlement':False,'formalCredit':0}
    finally:
        active_ids=() if last_counts is None else last_counts[2]
        active_unknown=sum(child not in witnesses or witnesses[child][1] is None for child in active_ids if child!=pid) if last_counts is not None else None
        active_helpers=sum(child in witnesses and witnesses[child][1] is not None and witnesses[child][1][2]==os.path.normcase(str(helper)) for child in active_ids)
        print('RAPID_ENGINE_IMAGE_OBSERVATIONS '+json.dumps({'scope':scope,'refusals':image_refusals,
              'retainedHandles':len(witnesses),'ownedDrain':drained,'rootExit':root_exit,
              'lastTotal':None if last_counts is None else last_counts[0],
              'lastActive':None if last_counts is None else last_counts[1],
              'lastActiveUnknown':active_unknown,'lastActiveKnownHelpers':active_helpers,
              'helpersTerminated':terminated},sort_keys=True),flush=True)
        if ph is not None and not resumed and win.WaitForSingleObject(ph,0)==WAIT:
            win.TerminateProcess(ph,1);win.WaitForSingleObject(ph,5000)
        for h in (*[x[0] for x in witnesses.values()],term,th,ph):
            if h is not None:win.CloseHandle(h)
        job.close()

def fixture(cl,linker,helper,pwsh,work,env):
    from rapid_native_settlement import exclusive_digest,inventory
    from rapid_owned_compiler_cleanup import file_identity
    runner=admitted_host(env)
    require(work==runner/FIXTURE and work.is_dir() and not any(work.iterdir())
            and cl==linker.with_name('cl.exe'),'ENGINE_FIXTURE_SCOPE')
    src=work/'fixture.c';obj=work/'fixture.obj';exe=work/'fixture.exe'
    source=b'int main(void) { return 0; }\n';src.write_bytes(source)
    def proof():
        require(exclusive_digest(work,src)==(len(source),hashlib.sha256(source).hexdigest()),
                'ENGINE_FIXTURE_SOURCE')
        size,digest=exclusive_digest(work,exe)
        require(512<=size<=32*1024**2 and obj.is_file(),'ENGINE_FIXTURE_OUTPUT')
        with exe.open('rb') as f:
            head=f.read(64);require(len(head)==64 and head[:2]==b'MZ','ENGINE_FIXTURE_MZ')
            off=struct.unpack_from('<I',head,60)[0]
            require(64<=off<=size-24,'ENGINE_FIXTURE_OFFSET');f.seek(off)
            require(f.read(6)==b'PE\0\0\x64\x86','ENGINE_FIXTURE_PE')
        return {'bytes':size,'sha256':digest,'scratch':inventory(work)}
    return _owned([str(cl),'/nologo','/O2','/MD','/Fo'+str(obj),'/Fe'+str(exe),str(src)],
                  work,env,work/'compile.log',90,helper,linker,pwsh,proof,scope='TINY_MANAGED_C_FIXTURE')

def observation_fixture(python,cl,linker,helper,pwsh,work,env):
    """Consolidated actual nested workload; exact authorised helper cleanup only."""
    from rapid_native_settlement import exclusive_digest,inventory
    from rapid_owned_compiler_cleanup import file_identity
    runner=admitted_host(env)
    require(work==runner/'P4-RAPID-ENGINE-CONSOLIDATED-LIFECYCLE-01' and work.is_dir()
            and not any(work.iterdir()) and cl==linker.with_name('cl.exe'),'ENGINE_OBSERVATION_SCOPE')
    src=work/'probe.c';src.write_bytes(b'int probe(void) { return 7; }\n')
    script=work/'probe.py'
    script.write_text("""import subprocess,sys,time
from pathlib import Path
root=Path(sys.argv[1]);cl=sys.argv[2]
for batch in range(6):
    children=[subprocess.Popen([sys.executable,'-I','-B','-c','pass']) for _ in range(8)]
    children.append(subprocess.Popen([cl,'/nologo','/c','/Fo'+str(root/f'probe-{batch}.obj'),str(root/'probe.c')]))
    assert all(code==0 for code in [p.wait(timeout=30) for p in children])
(root/'complete.txt').write_bytes(b'48 python children, 6 compiler children, complete')
""",encoding='utf-8')
    source=file_identity(cl)
    def proof():
        require(file_identity(cl)==source,'ENGINE_OBSERVATION_CL_DRIFT')
        expected=b'48 python children, 6 compiler children, complete'
        require(exclusive_digest(work,work/'complete.txt')==(len(expected),hashlib.sha256(expected).hexdigest()),
                'ENGINE_OBSERVATION_COMPLETION')
        objects=[exclusive_digest(work,work/f'probe-{k}.obj') for k in range(6)]
        require(all(n>0 for n,_ in objects),'ENGINE_OBSERVATION_OBJECT')
        return {'objects':[{'bytes':n,'sha256':d} for n,d in objects],'scratch':inventory(work)}
    result=_owned([str(python),'-I','-B',str(script),str(work),str(cl)],
                  work,env,work/'compile.log',120,helper,linker,pwsh,proof,scope='CONSOLIDATED_COMPILER_LIFECYCLE')
    require(result['total']>=55 and result['rootExit']==0 and result['repeatedZero'] is True,'ENGINE_OBSERVATION_ACCOUNTING')
    return result


def install_engine_runner(folder,helper,linker,pwsh):
    """Bind only the exact original inner build.py call; all other calls unchanged."""
    import diagnostic_runner
    from rapid_native_settlement import exclusive_digest
    from rapid_owned_compiler_cleanup import file_identity
    from ctypes import wintypes as W
    import ctypes as C
    require(Path(diagnostic_runner.__file__).resolve(strict=True)==folder/'diagnostic_runner.py'
            and blob(folder/'diagnostic_runner.py')==DIAGNOSTIC_BLOB
            and blob(folder/'assembly_engine.py')==ASSEMBLY_BLOB
            and blob(folder/'build.py')==BUILD_BLOB,'ENGINE_ADAPTER_SOURCE_PIN')
    original=diagnostic_runner.run_command
    used=False
    def bound(work,argv,cwd,env,seconds,command_id,emit,native=False):
        nonlocal used
        args=list(map(str,argv))
        if len(args)<4 or Path(args[3])!=folder/'build.py':
            return original(work,argv,cwd,env,seconds,command_id,emit,native=native)
        runner=admitted_host(env);output=work/'native-build'
        expected=[str(work/'venv/Scripts/python.exe'),'-I','-B',str(folder/'build.py'),
            '--pillow-source',str(work/'pillow'),'--vcpkg-source',str(work/'vcpkg'),'--workspace',str(output)]
        require(not used and work==runner/PRODUCT and cwd==work and args==expected
                and native is True and not output.exists() and blob(folder/'build.py')==BUILD_BLOB,
                'ENGINE_NATIVE_COMMAND_SCOPE')
        used=True;log=work/('owned-native-command-%03d.log'%command_id)
        def exclusive_check(path):
            # Metadata inventory supports larger scratch than the tiny byte inventory.
            # Exact output/receipt/log bytes remain independently hashed.
            kernel=C.WinDLL('kernel32',use_last_error=True);create=kernel.CreateFileW
            create.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,C.c_void_p,W.DWORD,W.DWORD,W.HANDLE];create.restype=W.HANDLE
            close=kernel.CloseHandle;close.argtypes=[W.HANDLE];close.restype=W.BOOL
            handle=create(str(path),0x80000000,0,None,3,0x00200000,None)
            require(handle not in (None,C.c_void_p(-1).value),'ENGINE_SCRATCH_EXCLUSIVE_OPEN')
            require(close(handle),'ENGINE_SCRATCH_HANDLE_CLOSE')
        def proof():
            p=output/'build-receipt.json';size,digest=exclusive_digest(output,p)
            require(0<size<=1024*1024,'ENGINE_WHEEL_RECEIPT_BOUND')
            receipt=json.loads(p.read_text(encoding='utf-8'))
            wheel=output/'wheelhouse'/WHEEL
            n,sha=exclusive_digest(output,wheel)
            require(receipt['state']=='BUILT_NOT_FUNCTIONALLY_VALIDATED'
                    and receipt['filename']==WHEEL and receipt['bytes']==n
                    and receipt['sha256']==sha and 0<n<=64*1024**2
                    and exclusive_digest(output,p)==(size,digest),'ENGINE_WHEEL_RECEIPT')
            return {'wheel':{'bytes':n,'sha256':sha},'receipt':{'bytes':size,'sha256':digest},
                    'nativeBuildScratch':build_scratch_stamp(output,exclusive_check)}
        emit('COMMAND_START',{'command_id':command_id,'exe':Path(args[0]).name,'seconds':seconds,'native':True})
        value=_owned(args,cwd,env,log,seconds,helper,linker,pwsh,proof,scope='PINNED_PILLOW_NATIVE_BUILD')
        emit('SETTLEMENT',value)
        return log.read_text(encoding='utf-8',errors='replace')
    diagnostic_runner.run_command=bound
