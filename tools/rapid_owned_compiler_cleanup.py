"""Exact owned MSVC telemetry cleanup: tiny hosted compiler qualification only.

No general process-kill API, no owner device, no OS/telemetry policy change.
Ordinary native QA still uses its unchanged observer.
"""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import time
import _winapi as win

from rapid_owned_job_observer import OwnedJobObservation, require
from rapid_native_settlement import exclusive_digest, inventory, process_snapshot, reject_survivors
from rapid_native_job_session import run_owned_qa

OP = 'P4-RAPID-OWNED-COMPILER-CLEANUP-01'
SOURCE = b'fn main() { println!("RAPID_COMPILER_OUTPUT_OK"); }\n'
WAIT = 258
ACCESS = 0x00100000 | 0x1000

def host(work, env):
    require(os.name=='nt' and C.sizeof(C.c_void_p)==8 and
            env.get('GITHUB_ACTIONS')=='true' and env.get('RUNNER_ENVIRONMENT')=='github-hosted' and
            env.get('RUNNER_OS')=='Windows' and env.get('RUNNER_ARCH')=='X64' and
            env.get('GITHUB_REPOSITORY')=='Sonkhe-Shongwe/PilotODIN' and
            env.get('GITHUB_REF')=='refs/heads/qa/standing-hosted-engineering' and
            env.get('GITHUB_RUN_ATTEMPT')=='1','COMPILER_CLEANUP_HOST')
    runner=Path(env['RUNNER_TEMP']).resolve(strict=True)
    require(work.parent==runner and work.name==OP and work.resolve(strict=True)==work
            and work.is_dir(),'COMPILER_CLEANUP_SCRATCH')

def file_identity(path):
    path=Path(path)
    require(path.is_absolute() and path.resolve(strict=True)==path,'COMPILER_IMAGE_PATH')
    a=path.lstat()
    require(stat.S_ISREG(a.st_mode) and not getattr(a,'st_file_attributes',0)&0x400
            and 0<a.st_size<=256*1024**2,'COMPILER_IMAGE_SCOPE')
    with path.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    b=path.lstat()
    require((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
            (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),'COMPILER_IMAGE_DRIFT')
    return {'bytes':a.st_size,'sha256':digest}

class Identity:
    def __init__(self):
        k=C.WinDLL('kernel32',use_last_error=True)
        self.image=k.QueryFullProcessImageNameW
        self.image.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
        self.image.restype=W.BOOL
        self.times=k.GetProcessTimes
        self.times.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)]
        self.times.restype=W.BOOL
        self.pid=k.GetProcessId
        self.pid.argtypes=[W.HANDLE];self.pid.restype=W.DWORD
    def read(self,h):
        v=C.create_unicode_buffer(32768);n=W.DWORD(len(v))
        C.set_last_error(0)
        ok=self.image(h,0,v,C.byref(n))
        error=C.get_last_error()
        if not ok or not 0<n.value<len(v):
            exc=RuntimeError('COMPILER_PROCESS_IMAGE')
            exc.winerror=error if not ok else 0
            raise exc
        times=[W.FILETIME() for _ in range(4)]
        require(self.times(h,*(C.byref(x) for x in times)),'COMPILER_PROCESS_BIRTH')
        birth=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime
        pid=self.pid(h)
        require(pid>0 and birth>0,'COMPILER_PROCESS_IDENTITY')
        return pid,birth,os.path.normcase(str(Path(v.value)))

def output_proof(work):
    src=work/'probe.rs';out=work/'probe.exe'
    require(exclusive_digest(work,src)==(len(SOURCE),hashlib.sha256(SOURCE).hexdigest()),'COMPILER_SOURCE_DRIFT')
    size,digest=exclusive_digest(work,out)
    require(512<=size<=32*1024**2,'COMPILER_OUTPUT_SIZE')
    with out.open('rb') as f:
        head=f.read(64)
        require(head[:2]==b'MZ','COMPILER_OUTPUT_MZ')
        offset=struct.unpack_from('<I',head,60)[0]
        require(64<=offset<=size-24,'COMPILER_OUTPUT_PE_OFFSET')
        f.seek(offset)
        require(f.read(6)==b'PE\0\0\x64\x86','COMPILER_OUTPUT_PE_X64')
    require(exclusive_digest(work,out)==(size,digest),'COMPILER_OUTPUT_DRIFT')
    return {'bytes':size,'sha256':digest}

def cleanup_allowed(*,root_exit,active,helper_pid,total,stable_total,member,identity_match,output_match):
    return (root_exit==0 and tuple(active)==(helper_pid,) and total==stable_total
            and member is True and identity_match is True and output_match is True)

def compile_probe(work,env,pwsh,rustc,linker,helper):
    host(work,env)
    require(work.is_dir() and not any(work.iterdir()),'COMPILER_SCRATCH_NOT_FRESH')
    rustc,linker,helper,pwsh=map(Path,(rustc,linker,helper,pwsh))
    require(rustc.name.lower()=='rustc.exe' and linker.name.lower()=='link.exe'
            and helper.name.lower()=='vctip.exe' and helper.parent==linker.parent,'COMPILER_TOOL_SCOPE')
    require(file_identity(linker)=={'bytes':3252616,'sha256':'49a5df25c3182a22684375b1d62a025016deffccea247894fe5ca2c85610c6a6'},'COMPILER_LINKER_PIN')
    rust_id=file_identity(rustc);helper_id=file_identity(helper)
    # Exact provider-managed file, not a process-name match. Authenticode
    # verification is performed by the caller before this narrow probe.
    require(env.get('RAPID_VERIFIED_HELPER_SHA256')==helper_id['sha256'],'COMPILER_HELPER_SIGNATURE_PIN')
    before=process_snapshot(pwsh,env,work);reject_survivors(before,before)
    (work/'probe.rs').write_bytes(SOURCE)
    args=[str(rustc),'--target','x86_64-pc-windows-msvc','-C','linker='+str(linker),
          str(work/'probe.rs'),'-o',str(work/'probe.exe')]
    job=OwnedJobObservation();identity=Identity()
    ph=th=term=None;witnesses={};resumed=False;root_exit=None
    cleanup=False;drain=False;pre=None;total=None;grace=None;natural_exit=False
    try:
        # No inherited stdout pipe or file handle; compiler writes only its
        # fixed output in fresh scratch. No arbitrary command supplied.
        startup=subprocess.STARTUPINFO()
        ph,th,pid,_=win.CreateProcess(str(rustc),subprocess.list2cmdline(args),None,None,
                                      False,4|0x08000000,env,str(work),startup)
        job.admit_suspended_root(ph,pid)
        root_id=identity.read(ph)
        require(root_id[2]==os.path.normcase(str(rustc)),'COMPILER_ROOT_IMAGE')
        resume=C.WinDLL('kernel32',use_last_error=True).ResumeThread
        resume.argtypes=[W.HANDLE];resume.restype=W.DWORD
        require(resume(th)==1,'COMPILER_ROOT_RESUME');resumed=True
        win.CloseHandle(th);th=None
        end=time.monotonic()+90
        while time.monotonic()<end:
            try:
                total,active,ids=job.snapshot()
            except RuntimeError as e:
                if str(e)!='OWNED_JOB_INVENTORY_UNSTABLE':raise
                time.sleep(.05);continue
            for child in ids:
                if child==pid:continue
                if child not in witnesses:
                    h=win.OpenProcess(ACCESS,False,child)
                    try:
                        require(job.contains(h),'COMPILER_CHILD_MEMBERSHIP')
                        ident=identity.read(h)
                        require(ident[0]==child and ident[1]>=root_id[1],'COMPILER_CHILD_BIRTH')
                        witnesses[child]=(h,ident)
                    except BaseException:
                        win.CloseHandle(h);raise
                else:
                    h,ident=witnesses[child]
                    require(win.WaitForSingleObject(h,0)==WAIT and identity.read(h)==ident,'COMPILER_CHILD_DRIFT')
            if win.WaitForSingleObject(ph,0)==0:
                root_exit=win.GetExitCodeProcess(ph)
                require(root_exit==0,'COMPILER_ROOT_NONZERO')
                if active==0:
                    if job.observed_drained([x[0] for x in witnesses.values()],1):
                        drain=True;natural_exit=not cleanup;break
                elif active==1 and ids[0]!=pid and ids[0] in witnesses:
                    child=ids[0];h,ident=witnesses[child]
                    if ident[2]!=os.path.normcase(str(helper)):
                        grace=None;time.sleep(.05);continue
                    require(job.contains(h) and identity.read(h)==ident,'COMPILER_HELPER_OWNERSHIP')
                    # Stable accounting means no other active descendants;
                    # every retained non-helper handle must also be signaled.
                    if any(win.WaitForSingleObject(x[0],0)!=0 for k,x in witnesses.items() if k!=child):
                        grace=None;time.sleep(.05);continue
                    if grace is None or grace[0]!=(total,child):
                        grace=((total,child),time.monotonic());time.sleep(.05);continue
                    if time.monotonic()-grace[1]<5:time.sleep(.05);continue
                    pre=output_proof(work)
                    pre_scratch=inventory(work)
                    require(file_identity(helper)==helper_id and file_identity(rustc)==rust_id,'COMPILER_TOOL_DRIFT')
                    # Request termination right only for the already witnessed
                    # exact helper. Compare retained identity again, not PID alone.
                    term=win.OpenProcess(ACCESS|1,False,child)
                    require(identity.read(term)==ident and identity.read(h)==ident,'COMPILER_HELPER_HANDLE_DRIFT')
                    stable,_,live=job.snapshot()
                    require(cleanup_allowed(root_exit=root_exit,active=live,helper_pid=child,total=total,
                            stable_total=stable,member=job.contains(term) and job.contains(h),
                            identity_match=identity.read(term)==ident and win.WaitForSingleObject(term,0)==WAIT,
                            output_match=output_proof(work)==pre),'COMPILER_CLEANUP_REFUSED')
                    require(not cleanup and job.snapshot()==(total,1,(child,)) and job.contains(term)
                            and identity.read(term)==ident and win.WaitForSingleObject(term,0)==WAIT,
                            'COMPILER_CLEANUP_FINAL_GUARD')
                    win.TerminateProcess(term,0)
                    require(win.WaitForSingleObject(term,5000)==0,'COMPILER_HELPER_NOT_SETTLED')
                    cleanup=True
                    win.CloseHandle(term);term=None
                else:grace=None
            time.sleep(.05)
        require(drain and root_exit==0,'COMPILER_JOB_DRAIN_TIMEOUT')
        post=output_proof(work)
        require(pre is None or pre==post,'COMPILER_POST_CLEANUP_OUTPUT_DRIFT')
        first=inventory(work)
        require(not cleanup or first==pre_scratch,'COMPILER_PRE_POST_SCRATCH_DRIFT')
        time.sleep(.25)
        require(first==inventory(work),'COMPILER_SCRATCH_DRIFT')
        reject_survivors(before,process_snapshot(pwsh,env,work))
        time.sleep(.25)
        reject_survivors(before,process_snapshot(pwsh,env,work))
        require(job.observed_drained([x[0] for x in witnesses.values()],1),'COMPILER_FINAL_DRAIN')
        # Independently verify actual executable result in a fresh owned job.
        execwork=work.parent/(OP+'-execute');execwork.mkdir()
        ident=dict(operation=OP,run=env['GITHUB_RUN_ID'],attempt=1,candidate='1'*40,
                   tree='2'*40,startSequence=1,kitManifest=[])
        code,output=run_owned_qa([work/'probe.exe'],work=execwork,env=env,seconds=15,session=1,journal_identity=ident)
        require(code==0 and output.strip()=='RAPID_COMPILER_OUTPUT_OK','COMPILER_OUTPUT_EXECUTION')
        require(output_proof(work)==post and inventory(work)==first,'COMPILER_FINAL_OUTPUT_DRIFT')
        reject_survivors(before,process_snapshot(pwsh,env,work))
        return {'scope':'ACTUAL_TINY_OWNED_COMPILER_ONLY','rootExit':root_exit,'helperTerminated':cleanup,
                'naturalExit':natural_exit,'helperIdentity':helper_id,'jobTotal':total,
                'retainedHandles':1+len(witnesses),'repeatedZero':True,'output':post,
                'scratch':first,'executableVerified':True,'productBuild':False,'formalCredit':0}
    finally:
        # Only a never-resumed root may be terminated by ordinary creation cleanup.
        # Never kill a resumed root, a foreign process or a whole job on failure.
        if ph is not None and not resumed and win.WaitForSingleObject(ph,0)==WAIT:
            win.TerminateProcess(ph,1);win.WaitForSingleObject(ph,5000)
        for h in (*[x[0] for x in witnesses.values()],term,th,ph):
            if h is not None:win.CloseHandle(h)
        job.close()
