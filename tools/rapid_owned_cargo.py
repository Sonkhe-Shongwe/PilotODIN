"""Exact Cargo build/test output and owned helper settlement for RAPID.

The existing candidate Binding is untouched; opt in via CargoBinding only.
Ordinary QA is never routed here. No native/release acceptance is implied.
"""
import hashlib
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import stat
import struct
import time

TARGET = 'x86_64-pc-windows-msvc'
BUILD = ('build','--frozen','--release','--target',TARGET,'--features','tauri/custom-protocol','--bin','pilotodin-desktop')
TEST = ('test','--frozen','--release','--target',TARGET,'--features','tauri/custom-protocol','--lib','--no-run','--message-format=json')
LINKER = {'bytes':3252616,'sha256':'49a5df25c3182a22684375b1d62a025016deffccea247894fe5ca2c85610c6a6'}
HELPER = {'bytes':335288,'sha256':'c344a9dba77c62d271abb0a982486cfc9ae26b1f96dda6f5ec02703ff55526e6'}
MAX_LOG = 64*1024**2


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def command_kind(args):
    args = tuple(args)
    require(args in (BUILD,TEST),'CARGO_COMMAND_SCOPE')
    return 'build' if args == BUILD else 'test'


def output_path(log, target, kind):
    """Cargo JSON, positive terminal result and exact selected executable."""
    require(kind in ('build','test') and len(log) <= MAX_LOG,'CARGO_OUTPUT_BOUND')
    rows = [json.loads(line) for line in log.splitlines() if line.startswith('{')]
    finished = [row for row in rows if row.get('reason')=='build-finished']
    require(len(finished)==1 and finished[0].get('success') is True and rows[-1]==finished[0], 'CARGO_BUILD_FINISHED')
    matches=[]
    release=target/TARGET/'release'
    for row in rows:
        if row.get('reason')!='compiler-artifact' or not row.get('executable'):
            continue
        name=row.get('target',{}).get('name'); test=row.get('profile',{}).get('test')
        if (kind=='build' and name=='pilotodin-desktop' and test is False) or (kind=='test' and name=='pilotodin_desktop' and test is True):
            path=Path(row['executable'])
            require(path.is_absolute() and path.resolve(strict=True)==path,'CARGO_OUTPUT_PATH')
            if kind=='build':
                require(path==release/'pilotodin-desktop.exe','CARGO_BUILD_OUTPUT')
            else:
                # Match the original candidate contract: Cargo owns layout;
                # select exactly its named library test, not an assumed deps path.
                valid=(path.is_relative_to(target) and path.is_file()
                       and re.fullmatch(r'pilotodin_desktop-[a-f0-9]+\.exe',path.name)
                       and path!=release/'pilotodin-desktop.exe')
                if not valid:
                    print('RAPID_CARGO_TEST_OUTPUT_REFUSED '+json.dumps({
                        'insideTarget':path.is_relative_to(target),
                        'relative':path.relative_to(target).as_posix() if path.is_relative_to(target) else None,
                        'file':path.is_file(),
                    },sort_keys=True),flush=True)
                require(valid,'CARGO_TEST_OUTPUT')
            matches.append(path)
    require(len(matches)==1,'CARGO_EXECUTABLE_COUNT')
    return matches[0]


def pe_proof(path, target, aliases, digest):
    info=path.lstat()
    require(path.is_relative_to(target) and path.resolve(strict=True)==path and stat.S_ISREG(info.st_mode) and not getattr(info,'st_file_attributes',0)&0x400 and info.st_nlink in (1,2),'CARGO_PE_SCOPE')
    names=aliases(path,target,2) if info.st_nlink==2 else [path]
    require(len(set(names))==info.st_nlink and path in names and all(p.is_relative_to(target) and p.resolve(strict=True)==p and os.path.samefile(p,path) for p in names),'CARGO_PE_ALIASES')
    first=digest(path)
    with path.open('rb') as f:
        head=f.read(64)
        require(len(head)==64 and head[:2]==b'MZ','CARGO_PE_MZ')
        off=struct.unpack_from('<I',head,60)[0]
        require(64<=off<=first['bytes']-24,'CARGO_PE_OFFSET')
        f.seek(off)
        require(f.read(6)==b'PE\0\0\x64\x86','CARGO_PE_X64')
    require(all(digest(p)==first for p in names),'CARGO_PE_DRIFT')
    require(path.lstat().st_nlink==info.st_nlink,'CARGO_PE_LINK_DRIFT')
    return {'identity':first,'selected':path.relative_to(target).as_posix(),'aliases':sorted(p.relative_to(target).as_posix() for p in names)}


def build_scratch_stamp(target, exclusive_check=None):
    """Bounded complete metadata inventory, not an all-file byte witness.

    Exact produced executable, Cargo.lock and command log are byte-checked
    separately. Full product scratch/other roles still require independent
    settlement. Refuse aliases/reparse points in directory traversal.
    """
    require(target.is_absolute() and target.resolve(strict=True)==target and target.is_dir() and not getattr(target.lstat(),'st_file_attributes',0)&0x400,'CARGO_TARGET_SCOPE')
    rows=[]; total=0
    def onerror(exc):
        raise exc
    for root, dirs, files in os.walk(target,followlinks=False,onerror=onerror):
        for name in sorted(dirs+files):
            p=Path(root)/name; i=p.lstat()
            require(not stat.S_ISLNK(i.st_mode) and not getattr(i,'st_file_attributes',0)&0x400 and (stat.S_ISDIR(i.st_mode) or stat.S_ISREG(i.st_mode)),'CARGO_SCRATCH_ALIAS')
            if stat.S_ISREG(i.st_mode) and exclusive_check is not None:
                exclusive_check(p)
            total+=i.st_size if stat.S_ISREG(i.st_mode) else 0
            rows.append([p.relative_to(target).as_posix(),i.st_mode,i.st_size,i.st_mtime_ns,i.st_ctime_ns,i.st_nlink,i.st_ino,i.st_dev])
            require(len(rows)<=65536 and total<=32*1024**3,'CARGO_SCRATCH_BOUND')
    return {'entries':len(rows),'bytes':total,'metadataSha256':hashlib.sha256(json.dumps(sorted(rows),separators=(',',':')).encode()).hexdigest()}


def observe_child_identity(job, child, handle, identity, wait, known, stats, *, first):
    """Reuse the qualified engine retained-handle policy, never grant identity
    after a refusal, and require natural exit for unknown children.
    """
    from rapid_owned_engine import observe_engine_child
    return observe_engine_child(job,child,handle,identity,wait,known,stats,first=first)


def run_owned_cargo(binding, args, cwd, seconds, env, *, qualification=False):
    """Only two reviewed commands from the admitted candidate; no general kill."""
    import ctypes as C
    from ctypes import wintypes as W
    import msvcrt
    import subprocess
    import _winapi as win
    from rapid_owned_build_observer import OwnedBuildObservation
    from rapid_owned_engine import require_child_absent
    from rapid_owned_compiler_cleanup import Identity, file_identity, cleanup_allowed, WAIT, ACCESS
    from rapid_native_settlement import exclusive_digest, process_snapshot, reject_survivors
    from rapid_windows_binding import cargo_aliases, OP, LOCK, git_blob

    kind=command_kind(args[1:]); work=binding.work; runner=binding.runner
    require(os.name=='nt' and C.sizeof(C.c_void_p)==8 and all(env.get(k)==v for k,v in {'GITHUB_ACTIONS':'true','RUNNER_ENVIRONMENT':'github-hosted','RUNNER_OS':'Windows','RUNNER_ARCH':'X64','GITHUB_REPOSITORY':'Sonkhe-Shongwe/PilotODIN','GITHUB_REF':'refs/heads/qa/standing-hosted-engineering','GITHUB_RUN_ATTEMPT':'1'}.items()),'CARGO_HOST')
    require(type(qualification) is bool and runner==Path(env['RUNNER_TEMP']).resolve(strict=True) and work.resolve(strict=True)==work,'CARGO_WORK_SCOPE')
    if qualification:
        from rapid_cargo_qualification import FIXTURE_OPERATION, verify_fixture
        fixture=runner/FIXTURE_OPERATION
        require(work==fixture/'binding','CARGO_QUALIFICATION_WORK_SCOPE')
        crate=fixture/'crate'
        lock_pin=verify_fixture(crate)
    else:
        require(work==runner/(OP+'-binding'),'CARGO_WORK_SCOPE')
        crate=runner/(OP+'-engine')/'product'/'frontend'/'src-tauri'
        lock_pin=LOCK
    require(cwd==crate and crate.resolve(strict=True)==crate,'CARGO_CRATE_SCOPE')
    def verify_lock():
        return git_blob(crate/'Cargo.lock')==lock_pin and (not qualification or verify_fixture(crate)==lock_pin)
    cargo=Path(args[0]); rustc=Path(env['RUSTC']); linker=Path(env['CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER']); helper=linker.with_name('vctip.exe')
    require(cargo==binding.cargo and rustc==binding.rustc and cargo.parent==rustc.parent and cargo.name.lower()=='cargo.exe' and rustc.name.lower()=='rustc.exe' and linker.name.lower()=='link.exe','CARGO_TOOL_SCOPE')
    require(file_identity(linker)==LINKER and file_identity(helper)==HELPER and env.get('RAPID_VERIFIED_HELPER_SHA256')==HELPER['sha256'],'CARGO_COMPILER_PIN')
    require(set(binding.rust_identity)=={str(cargo),str(rustc)} and all(file_identity(Path(p))==d for p,d in binding.rust_identity.items()),'CARGO_RUST_PIN')
    target=Path(env['CARGO_TARGET_DIR']); lock=crate/'Cargo.lock'
    require(target==work/'cargo-target' and Path(env['CARGO_HOME'])==work/'cargo-home' and env.get('CARGO_NET_OFFLINE')=='true' and env.get('CARGO_BUILD_JOBS')=='2' and verify_lock(),'CARGO_INPUT_SCOPE')
    require(type(seconds) is int and 1<=seconds<=3600,'CARGO_TIME_BOUND')
    baseline=process_snapshot(binding.pwsh,env,work); reject_survivors(baseline,baseline)
    log=work/('owned-cargo-'+kind+'.log'); receipt=work/('owned-cargo-'+kind+'.json')
    require(not os.path.lexists(log) and not os.path.lexists(receipt),'CARGO_ALREADY_STARTED')
    cmd=list(args) + (['--message-format=json'] if kind=='build' else [])
    job=OwnedBuildObservation(); identity=Identity(); ph=th=term=None; witnesses={}; resumed=False; drain=False; cleanup=False; grace=None; pre=None; total=None; root_exit=None; image_refusals={}; last_counts=None
    def exclusive_check(path):
        # Positive read-only exclusive-open witness for every regular target
        # file, independent of process accounting. No deletion or writes.
        k=C.WinDLL('kernel32',use_last_error=True)
        create=k.CreateFileW;create.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,C.c_void_p,W.DWORD,W.DWORD,W.HANDLE];create.restype=W.HANDLE
        close=k.CloseHandle;close.argtypes=[W.HANDLE];close.restype=W.BOOL
        before=path.lstat()
        require(path.resolve(strict=True)==path and not getattr(before,'st_file_attributes',0)&0x400,'CARGO_SCRATCH_PATH_DRIFT')
        h=create(str(path),0x80000000,0,None,3,0x00200000,None)
        require(h not in (None,C.c_void_p(-1).value),'CARGO_SCRATCH_EXCLUSIVE_OPEN')
        require(close(h),'CARGO_SCRATCH_CLOSE')
        after=path.lstat()
        require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns,before.st_nlink)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns,after.st_nlink),'CARGO_SCRATCH_DRIFT')
    def proof():
        require(verify_lock() and file_identity(linker)==LINKER and file_identity(helper)==HELPER and all(file_identity(Path(p))==d for p,d in binding.rust_identity.items()),'CARGO_INPUT_DRIFT')
        size,sha=exclusive_digest(work,log)
        require(size<=MAX_LOG,'CARGO_LOG_BOUND')
        output=log.read_text(encoding='utf-8',errors='strict')
        path=output_path(output,target,kind)
        result=pe_proof(path,target,cargo_aliases,file_identity)
        require(exclusive_digest(work,log)==(size,sha),'CARGO_LOG_DRIFT')
        return {'output':result,'log':{'bytes':size,'sha256':sha},'lock':lock_pin,'scratch':build_scratch_stamp(target,exclusive_check)}
    try:
        with log.open('xb') as out, open(os.devnull,'rb') as inp:
            handles=[msvcrt.get_osfhandle(f.fileno()) for f in (inp,out)]
            startup=subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESTDHANDLES,hStdInput=handles[0],hStdOutput=handles[1],hStdError=handles[1],lpAttributeList={'handle_list':handles})
            try:
                for h in handles:os.set_handle_inheritable(h,True)
                ph,th,pid,_=win.CreateProcess(str(cargo),subprocess.list2cmdline(cmd),None,None,True,4|0x08000000,env,str(crate),startup)
            finally:
                for h in handles:os.set_handle_inheritable(h,False)
            job.admit_suspended_root(ph,pid); root_id=identity.read(ph)
            require(root_id[2]==os.path.normcase(str(cargo)),'CARGO_ROOT_IDENTITY')
            resume=C.WinDLL('kernel32',use_last_error=True).ResumeThread; resume.argtypes=[W.HANDLE]; resume.restype=W.DWORD
            require(resume(th)==1,'CARGO_RESUME'); resumed=True; win.CloseHandle(th);th=None
        # Parent's log handle is closed; child inherits only explicit stdio.
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            require(log.stat().st_size<=MAX_LOG,'CARGO_LOG_BOUND')
            try:total,active,ids=job.snapshot()
            except RuntimeError as exc:
                if str(exc)!='OWNED_JOB_INVENTORY_UNSTABLE':raise
                time.sleep(.05);continue
            last_counts=(total,active,ids)
            for child in ids:
                if child==pid:continue
                if child in witnesses:
                    h,ident=witnesses[child]
                    observed=observe_child_identity(job,child,h,identity,win.WaitForSingleObject,
                                                    ident,image_refusals,first=False)
                    witnesses[child]=(h,observed)
                    continue
                try:h=win.OpenProcess(ACCESS,False,child)
                except OSError:
                    # Unstable inventory is not proof of absence.
                    require_child_absent(job,child,end)
                    continue
                try:
                    ident=observe_child_identity(job,child,h,identity,win.WaitForSingleObject,
                                                 None,image_refusals,first=True)
                    require(ident is None or ident[1]>=root_id[1],'CARGO_CHILD_BIRTH')
                    witnesses[child]=(h,ident)
                except BaseException:win.CloseHandle(h);raise
            if win.WaitForSingleObject(ph,0)==0:
                root_exit=win.GetExitCodeProcess(ph);require(root_exit==0,'CARGO_ROOT_NONZERO')
                if active==0 and job.observed_drained([x[0] for x in witnesses.values()],1):drain=True;break
                if active==1 and ids[0] in witnesses:
                    child=ids[0]; h,ident=witnesses[child]
                    if ident is None or ident[2]!=os.path.normcase(str(helper)) or win.WaitForSingleObject(h,0)!=WAIT or any(win.WaitForSingleObject(x[0],0)!=0 for k,x in witnesses.items() if k!=child):grace=None;time.sleep(.05);continue
                    if grace is None or grace[0]!=(total,child):grace=((total,child),time.monotonic());time.sleep(.05);continue
                    if time.monotonic()-grace[1]<5:time.sleep(.05);continue
                    pre=proof()
                    term=win.OpenProcess(ACCESS|1,False,child)
                    stable,_,live=job.snapshot()
                    require(cleanup_allowed(root_exit=root_exit,active=live,helper_pid=child,total=total,stable_total=stable,member=job.contains(term) and job.contains(h),identity_match=identity.read(term)==identity.read(h)==ident and win.WaitForSingleObject(term,0)==WAIT,output_match=proof()==pre),'CARGO_CLEANUP_REFUSED')
                    require(not cleanup and job.snapshot()==(total,1,(child,)) and job.contains(term) and identity.read(term)==ident and win.WaitForSingleObject(term,0)==WAIT,'CARGO_CLEANUP_FINAL_GUARD')
                    win.TerminateProcess(term,0);require(win.WaitForSingleObject(term,5000)==0,'CARGO_HELPER_NOT_SETTLED');cleanup=True;win.CloseHandle(term);term=None
                else:grace=None
            time.sleep(.05)
        require(drain and root_exit==0,'CARGO_DRAIN_TIMEOUT')
        post=proof();require(pre is None or pre==post,'CARGO_POST_CLEANUP_DRIFT')
        reject_survivors(baseline,process_snapshot(binding.pwsh,env,work));time.sleep(.25)
        require(proof()==post and job.observed_drained([x[0] for x in witnesses.values()],1),'CARGO_FINAL_SETTLEMENT')
        reject_survivors(baseline,process_snapshot(binding.pwsh,env,work))
        value={'scope':'OWNED_CARGO_FIXTURE_ONLY' if qualification else 'OWNED_CARGO_COMMAND_ONLY','kind':kind,'rootExit':root_exit,'helperTerminated':cleanup,'total':total,'retainedHandles':1+len(witnesses),'repeatedZero':True,'proof':post,'imageRefusals':image_refusals,'fullSettlement':False,'formalCredit':0}
        with receipt.open('x',encoding='utf-8') as f:json.dump(value,f,sort_keys=True);f.flush();os.fsync(f.fileno())
        print('RAPID_OWNED_CARGO_RESULT '+json.dumps(value,sort_keys=True),flush=True)
        return log.read_text(encoding='utf-8',errors='strict').strip()
    finally:
        try:
            print('RAPID_CARGO_IMAGE_OBSERVATIONS '+json.dumps({
                'kind':kind,'refusals':image_refusals,'retainedHandles':len(witnesses),
                'ownedDrain':drain,'rootExit':root_exit,'helperTerminated':cleanup,
                'lastTotal':None if last_counts is None else last_counts[0],
                'lastActive':None if last_counts is None else last_counts[1],
                'lastActiveUnknown':None if last_counts is None else sum(
                    child!=pid and (child not in witnesses or witnesses[child][1] is None)
                    for child in last_counts[2]),
            },sort_keys=True),flush=True)
        except (OSError,ValueError):
            # Diagnostic output must not prevent owned handle cleanup.
            pass
        if ph is not None and not resumed and win.WaitForSingleObject(ph,0)==WAIT:
            win.TerminateProcess(ph,1);win.WaitForSingleObject(ph,5000)
        for h in (*[x[0] for x in witnesses.values()],term,th,ph):
            if h is not None:win.CloseHandle(h)
        job.close()


def verify_managed_compiler(binding):
    """Repeat exact managed tool and Authenticode admission, not a fixture build."""
    import subprocess
    from rapid_owned_compiler_cleanup import file_identity
    env=binding.cargo_env
    linker=Path(env['CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER'])
    helper=linker.with_name('vctip.exe')
    require(file_identity(linker)==LINKER and file_identity(helper)==HELPER,'CARGO_COMPILER_PIN')
    require(set(binding.rust_identity)=={str(binding.cargo),str(binding.rustc)}
            and all(file_identity(Path(p))==d for p,d in binding.rust_identity.items()),'CARGO_RUST_PIN')
    search=env['PATH'].split(os.pathsep)
    require(len(search)>=2 and Path(search[0])==linker.parent
            and linker.parent.parent.parent.parent.name=='14.44.35207'
            and Path(search[1]).parent.name=='10.0.26100.0','CARGO_MANAGED_TOOLCHAIN_SCOPE')
    rust=subprocess.check_output([str(binding.rustc),'-vV'],env=env,cwd=binding.work,timeout=30,text=True)
    version=subprocess.check_output([str(binding.cargo),'--version'],env=env,cwd=binding.work,timeout=30,text=True)
    require('commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf' in rust
            and 'host: '+TARGET in rust and re.match(r'^cargo 1\.100\.1 ',version),'CARGO_MANAGED_TOOLCHAIN_VERSION')
    sig_env=dict(env);sig_env['RAPID_HELPER_PATH']=str(helper)
    script=("$ErrorActionPreference='Stop'; $s=Get-AuthenticodeSignature -LiteralPath $env:RAPID_HELPER_PATH; "
            "if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch '(?:^|, )O=Microsoft Corporation(?:,|$)'){throw 'HELPER_SIGNATURE'}; "
            "(Get-FileHash -LiteralPath $env:RAPID_HELPER_PATH -Algorithm SHA256).Hash.ToLowerInvariant()")
    observed=subprocess.check_output([str(binding.pwsh),'-NoProfile','-NonInteractive','-Command',script],
                                     env=sig_env,cwd=binding.work,timeout=30,text=True).strip()
    require(observed==HELPER['sha256'] and file_identity(helper)==HELPER
            and file_identity(linker)==LINKER,'CARGO_HELPER_SIGNATURE')
    env['RAPID_VERIFIED_HELPER_SHA256']=observed
    print('RAPID_PRODUCT_COMPILER_ADMISSION_PASS '+observed,flush=True)


def sample_component_settlement(stage, action, sample):
    """Retain redacted first-refusal evidence without changing settlement."""
    from rapid_native_settlement import reject_survivors, await_stage_settlement
    require(stage in ('frontend','engine','runtime','native-test-manifest'),'COMPONENT_STAGE_SCOPE')
    before=sample();reject_survivors(before,before)
    value=action()
    def refusal(details):
        print('RAPID_BUILD_STAGE_SETTLEMENT_REFUSED '+json.dumps(
            {'stage':stage,**details},sort_keys=True),flush=True)
    evidence=await_stage_settlement(before,sample,on_refusal=refusal)
    print('RAPID_BUILD_STAGE_SETTLED '+json.dumps({'stage':stage,**evidence,
          'scope':'SAMPLED_HOST_ROLE_SETTLEMENT_ONLY'},sort_keys=True),flush=True)
    return value


def recovery_build_binding():
    """Return exact candidate Binding subclass; preserve all unrelated paths."""
    import importlib.util
    spec=importlib.util.find_spec('rapid_windows_binding')
    require(spec is not None and spec.origin is not None,'CARGO_BINDING_IMPORT')
    data=Path(spec.origin).read_bytes()
    require(hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()=='31b7da8515c55a2dae3a52d200fdc327d2db9f1e','CARGO_BINDING_SOURCE_PIN')
    from rapid_windows_binding import Binding
    return _recovery_build_binding_class(Binding)


@lru_cache(maxsize=1)
def _recovery_build_binding_class(Binding):
    class CargoBinding(Binding):
        def admit_toolchain(self):
            super().admit_toolchain()
            verify_managed_compiler(self)

        def admit_local_consumer_toolchain(self):
            from rapid_windows_binding import OP
            require(self.work==self.runner/(OP+'-binding') and
                    (self.runner/'p4-local-producer-exit.json').is_file() and
                    not getattr(self,'_local_toolchain_admission',False),'LOCAL_TOOLCHAIN_SCOPE')
            self._local_toolchain_admission=True
            try:
                self.admit_toolchain()
            finally:
                self._local_toolchain_admission=False

        def _sample_component(self, stage, action):
            from rapid_native_settlement import process_snapshot
            return sample_component_settlement(stage,action,
                lambda:process_snapshot(self.pwsh,self.env,self.work))

        def frontend(self):
            return self._sample_component('frontend',super().frontend)

        def engine(self):
            return self._sample_component('engine',super().engine)

        def runtime(self):
            import shutil
            from rapid_native_settlement import container_inventory,container_settled,exclusive_digest
            from rapid_windows_binding import OP
            docker=Path(shutil.which('docker.exe',path=self.env['PATH']) or '').resolve(strict=True)
            name='pilotodin-m01-build-'+self.env['GITHUB_RUN_ID']
            require(re.fullmatch(r'pilotodin-m01-build-[0-9]+',name),'RUNTIME_CONTAINER_NAME')
            before=container_inventory(docker,self.env,self.work)
            container_settled(before,before,name)
            value=self._sample_component('runtime',super().runtime)
            container_settled(before,container_inventory(docker,self.env,self.work),name)
            time.sleep(.25)
            container_settled(before,container_inventory(docker,self.env,self.work),name)
            root=self.runner/(OP+'-runtime')
            exe=root/'build/bin/llama-server.exe'
            size,sha=exclusive_digest(root,exe)
            require(value['bytes']==size and value['sha256']==sha,'RUNTIME_CONTAINER_OUTPUT_DRIFT')
            evidence={'scope':'INDEPENDENT_LOCAL_CONTAINER_SETTLEMENT','samples':2,
                      'beforeCount':len(before),'afterCount':len(before),'ownedAbsent':True,
                      'inventorySha256':hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest(),
                      'output':{'bytes':size,'sha256':sha}}
            path=self.work/'runtime-container-settlement.json'
            with path.open('x',encoding='utf-8') as f:
                json.dump(evidence,f,sort_keys=True);f.flush();os.fsync(f.fileno())
            self._container_baseline=(docker,before,name,evidence,path)
            print('RAPID_RUNTIME_CONTAINER_SETTLEMENT '+json.dumps(evidence,sort_keys=True),flush=True)
            return value

        def admit_retained_runtime(self, producer, output):
            import shutil
            from rapid_component_capture import read_receipt
            from rapid_native_settlement import container_inventory, container_settled
            from rapid_windows_binding import OP
            require(self.work==self.runner/(OP+'-binding') and
                    producer==self.runner/(OP+'-binding-producer') and
                    not hasattr(self,'_container_baseline'),'LOCAL_RUNTIME_SCOPE')
            path=producer/'runtime-container-settlement.json'
            evidence,_=read_receipt(self.runner,path,8192)
            require(evidence.get('scope')=='INDEPENDENT_LOCAL_CONTAINER_SETTLEMENT' and
                    evidence.get('samples')==2 and evidence.get('ownedAbsent') is True and
                    evidence.get('output')==output,'LOCAL_RUNTIME_SETTLEMENT_RECEIPT')
            docker=Path(shutil.which('docker.exe',path=self.env['PATH']) or '').resolve(strict=True)
            name='pilotodin-m01-build-'+self.env['GITHUB_RUN_ID']
            require(re.fullmatch(r'pilotodin-m01-build-[0-9]+',name),'RUNTIME_CONTAINER_NAME')
            before=container_inventory(docker,self.env,self.work)
            require(len(before)==evidence.get('beforeCount')==evidence.get('afterCount') and
                    hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest()==
                    evidence.get('inventorySha256'),'LOCAL_RUNTIME_CONTAINER_DRIFT')
            container_settled(before,before,name)
            time.sleep(.25)
            self._container_baseline=(docker,before,name,evidence,path)
            self.verify_container_settlement()

        def verify_container_settlement(self):
            from rapid_native_settlement import container_inventory,container_settled,exclusive_digest
            from rapid_windows_binding import OP
            require(hasattr(self,'_container_baseline'),'RUNTIME_CONTAINER_SETTLEMENT_MISSING')
            docker,before,name,evidence,path=self._container_baseline
            container_settled(before,container_inventory(docker,self.env,self.work),name)
            require(json.loads(path.read_text(encoding='utf-8'))==evidence,'RUNTIME_CONTAINER_RECEIPT_DRIFT')
            root=self.runner/(OP+'-runtime')
            size,sha=exclusive_digest(root,root/'build/bin/llama-server.exe')
            require(evidence['output']=={'bytes':size,'sha256':sha},'RUNTIME_CONTAINER_OUTPUT_DRIFT')
            return path

        def verify_cargo_settlement(self):
            from rapid_native_settlement import exclusive_digest
            from rapid_owned_compiler_cleanup import file_identity
            from rapid_windows_binding import cargo_aliases,LOCK,OP,git_blob
            require(set(getattr(self,'_cargo_receipts',{}))=={'build','test'},'PRODUCT_CARGO_RECEIPTS')
            target=Path(self.cargo_env['CARGO_TARGET_DIR'])
            for kind,(saved,value) in self._cargo_receipts.items():
                receipt=self.work/('owned-cargo-'+kind+'.json')
                require(exclusive_digest(self.work,receipt)==saved,'PRODUCT_CARGO_RECEIPT_DRIFT')
                require(value['scope']=='OWNED_CARGO_COMMAND_ONLY' and value['kind']==kind
                        and value['rootExit']==0 and value['repeatedZero'] is True
                        and value['proof']['lock']==LOCK,'PRODUCT_CARGO_SETTLEMENT')
                proof=value['proof'];exe=target/proof['output']['selected']
                require(pe_proof(exe,target,cargo_aliases,file_identity)==proof['output'],'PRODUCT_CARGO_OUTPUT_DRIFT')
                log=proof['log']
                require(exclusive_digest(self.work,self.work/('owned-cargo-'+kind+'.log'))
                        ==(log['bytes'],log['sha256']),'PRODUCT_CARGO_LOG_DRIFT')
            lock=self.runner/(OP+'-engine')/'product/frontend/src-tauri/Cargo.lock'
            require(git_blob(lock)==LOCK,'PRODUCT_CARGO_LOCK_DRIFT')
            return True

        def run(self, argv, cwd=None, seconds=120, native=False, env=None):
            args=list(map(str,argv))
            if getattr(self,'_local_toolchain_admission',False):
                from rapid_windows_binding import BASELINE, GIT, OP
                expected=[str(GIT),'-c','credential.helper=','-c','http.sslVerify=true','fetch',
                          '--quiet','--depth=1','--no-tags','https://github.com/Sonkhe-Shongwe/PilotODIN.git',BASELINE]
                if args==expected:
                    baseline=self.runner/(OP+'-binding-producer')/'projection-baseline'
                    require(cwd==self.work/'projection-baseline' and baseline.resolve(strict=True)==baseline and
                            not native and env is None,'LOCAL_BASELINE_SCOPE')
                    require(super().run([GIT,'-C',baseline,'rev-parse','HEAD'],cwd=self.work)==BASELINE and
                            not super().run([GIT,'-C',baseline,'status','--porcelain'],cwd=self.work),'LOCAL_BASELINE_DRIFT')
                    return super().run([*args[:-2],baseline,BASELINE],cwd=cwd,seconds=seconds)
            if hasattr(self,'cargo') and Path(args[0])==self.cargo and len(args)>1 and args[1] in ('build','test'):
                require(native is True and env is self.cargo_env and self.uninstrumented_kit,'CARGO_BINDING_SCOPE')
                command_kind(args[1:]); verify_managed_compiler(self)
                seconds=min(seconds,int(self.deadline-time.monotonic()))
                output=run_owned_cargo(self,args,cwd,seconds,env)
                from rapid_native_settlement import exclusive_digest
                kind=command_kind(args[1:]);receipt=self.work/('owned-cargo-'+kind+'.json')
                saved=exclusive_digest(self.work,receipt)
                value=json.loads(receipt.read_text(encoding='utf-8'))
                require(exclusive_digest(self.work,receipt)==saved,'PRODUCT_CARGO_RECEIPT_DRIFT')
                if not hasattr(self,'_cargo_receipts'):self._cargo_receipts={}
                require(kind not in self._cargo_receipts,'PRODUCT_CARGO_REPLAY')
                self._cargo_receipts[kind]=(saved,value)
                return output
            # Only the exact private engine adapter receives the scoped inner compiler runner.
            from assembly_controller import component_adapter, OP
            if self.uninstrumented_kit and len(args)==8 and args[6]=='assembly_frontend':
                require(native is True and Path(args[0])==Path(self.components.python)
                    and cwd==self.candidate and env is None and args[1:4]==['-I','-B','-c']
                    and args[4]==component_adapter('frontend',True)
                    and Path(args[5])==self.candidate/'qa/p4_production_kit'
                    and Path(args[7])==self.runner/(OP+'-frontend'),'FRONTEND_OUTER_COMMAND_SCOPE')
                marker='module=__import__(sys.argv[2])'
                require(args[4].count(marker)==1,'FRONTEND_ADAPTER_MARKER')
                prefix=('sys.path.insert(0,'+repr(str(Path(__file__).resolve().parent))+')\n'
                        +'from rapid_frontend_acquisition import install\n'
                        +'install(Path('+repr(str(Path(args[5])))+'),Path('+repr(str(self.pwsh))+'))\n')
                args[4]=args[4].replace(marker,prefix+marker,1)
                return super().run(args,cwd=cwd,seconds=seconds,native=native,env=env)
            if self.uninstrumented_kit and len(args)==8 and args[6]=='assembly_engine':
                require(native is True and Path(args[0])==Path(self.components.python)
                    and cwd==self.candidate and env is None and args[1:4]==['-I','-B','-c']
                    and args[4]==component_adapter('engine',True)
                    and Path(args[5])==self.candidate/'qa/hosted-engineering/pillow-corrected'
                    and Path(args[7])==self.runner/(OP+'-engine'),'ENGINE_OUTER_COMMAND_SCOPE')
                verify_managed_compiler(self)
                linker=Path(self.cargo_env['CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER'])
                folder=Path(args[5])
                marker='module=__import__(sys.argv[2])'
                require(args[4].count(marker)==1,'ENGINE_ADAPTER_MARKER')
                prefix=('sys.path.insert(0,'+repr(str(Path(__file__).resolve().parent))+')\n'
                        +'from rapid_owned_engine import install_engine_runner\n'
                        +'install_engine_runner(Path('+repr(str(folder))+'),Path('+repr(str(linker.with_name('vctip.exe')))+'),Path('+repr(str(linker))+'),Path('+repr(str(self.pwsh))+'))\n')
                args[4]=args[4].replace(marker,prefix+marker,1)
                output=super().run(args,cwd=cwd,seconds=seconds,native=native,env=env)
                rows=[json.loads(line.removeprefix('PILLOW_SETTLEMENT ')) for line in output.splitlines()
                      if line.startswith('PILLOW_SETTLEMENT ')]
                require(len(rows)==1,'ENGINE_COMPILER_RECEIPT_COUNT')
                value=rows[0]
                require(value['scope']=='PINNED_PILLOW_NATIVE_BUILD' and value['rootExit']==0
                        and value['repeatedZero'] is True and value['externalSettlement']['cleanSamples']==2
                        and value['externalSettlement']['survivors']==0 and value['fullProductSettlement'] is False
                        and value['formalCredit']==0,'ENGINE_COMPILER_RECEIPT_SCOPE')
                from rapid_owned_engine import WHEEL
                from rapid_native_settlement import exclusive_digest
                root=self.runner/(OP+'-engine');native_build=root/'native-build'
                for path,key in ((native_build/'wheelhouse'/WHEEL,'wheel'),
                                 (native_build/'build-receipt.json','receipt')):
                    size,digest=exclusive_digest(native_build,path)
                    require(value['proof']['output'][key]=={'bytes':size,'sha256':digest},
                            'ENGINE_COMPILER_HANDOFF_DRIFT')
                logs=list(root.glob('owned-native-command-*.log'))
                require(len(logs)==1,'ENGINE_COMPILER_LOG_COUNT')
                size,digest=exclusive_digest(root,logs[0])
                require(value['proof']['log']=={'bytes':size,'sha256':digest},'ENGINE_COMPILER_LOG_DRIFT')
                require(not hasattr(self,'_engine_compiler_receipt'),'ENGINE_COMPILER_REPLAY')
                self._engine_compiler_receipt=value
                print('RAPID_PRODUCT_ENGINE_COMPILER_HANDOFF_PASS '+json.dumps(value,sort_keys=True),flush=True)
                return output
            base=super().run
            if (native is True and len(args)==9 and Path(args[0])==self.pwsh
                    and args[1:4]==['-NoProfile','-NonInteractive','-File']
                    and Path(args[4])==self.candidate/'qa/p4_production_kit/rapid_native_test_manifest.ps1'):
                return self._sample_component('native-test-manifest',
                    lambda:base(argv,cwd=cwd,seconds=seconds,native=native,env=env))
            return base(argv,cwd=cwd,seconds=seconds,native=native,env=env)
    return CargoBinding
