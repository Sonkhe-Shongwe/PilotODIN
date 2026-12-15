"""Read-only native recovery settlement witness; not recovery authority.

A successful owned job drain alone is insufficient. Before admitting a
post-close QA correction, reject new surviving process identities and
unstable or exclusively unreadable files in the fresh synthetic profile.
This is bounded sampled evidence, not OS-wide process/handle confinement.
"""
import ctypes
import hashlib
import json
import os
import re
import stat
import subprocess
import time
from pathlib import Path

from rapid_component_capture import canonical, require
from rapid_settlement_diagnostics import SettlementDiagnostics

MAX_BYTES = 512 * 1024**2
MAX_FILES = 8192
ROLE_NAMES = frozenset(('pilotodin-desktop.exe','pilotodin-engine.exe',
                        'pilotodin-inference.exe','vctip.exe'))

def checked_process_rows(rows, exclude):
    require(type(rows) is list and 0 < len(rows) <= 2048, 'SETTLEMENT_PROCESS_BOUND')
    result = {}
    for row in rows:
        require(type(row) is dict and set(row) == {'pid','birth','name'}
                and type(row['pid']) is int and row['pid'] >= 0
                and isinstance(row['name'], str) and 0 < len(row['name']) <= 260,
                'SETTLEMENT_PROCESS_SCHEMA')
        pid = row['pid']
        if pid == exclude or pid in (0,4):
            continue
        require(pid not in result and isinstance(row['birth'], str)
                and re.fullmatch(r'[0-9]{1,20}', row['birth']), 'SETTLEMENT_PROCESS_IDENTITY')
        result[pid] = (row['birth'], row['name'].casefold())
    return result

def reject_survivors(before, after):
    require(not any(name in ROLE_NAMES for _,name in after.values()),
            'SETTLEMENT_ACTIVE_PRODUCT_OR_BUILD_ROLE')
    require(all(before.get(pid) == identity for pid,identity in after.items()),
            'SETTLEMENT_NEW_SURVIVING_PROCESS')
    return True

def process_snapshot(pwsh, env, work):
    """Use qualified in-process sampling throughout; no WMI fallback or baseline mixing."""
    from rapid_native_process_probe import native_snapshot
    return native_snapshot()


def await_stage_settlement(before, sample, *, clock=time.monotonic, pause=time.sleep,
                           on_refusal=None):
    """Bounded natural exit opportunity; require two consecutive clean samples.
    Never alter baseline, ignore a survivor, or terminate a process.
    """
    reject_survivors(before,before)
    deadline=clock()+30
    consecutive=0
    observations=0
    observed_new=set()
    diagnostics=SettlementDiagnostics(before) if on_refusal is not None else None
    while clock()<deadline and observations<60:
        after=sample(); observations+=1
        if clock()>deadline:
            break
        new={(pid,identity) for pid,identity in after.items() if before.get(pid)!=identity}
        observed_new.update(new)
        if diagnostics is not None:
            diagnostics.observe(new)
        roles=sum(name in ROLE_NAMES for _,name in after.values())
        if not new and not roles:
            reject_survivors(before,after)
            consecutive+=1
            if consecutive==2:
                return {'samples':observations,'cleanSamples':2,'transientIdentities':len(observed_new),'survivors':0}
        else:
            consecutive=0
        if clock()+.5>=deadline:
            break
        pause(.5)
    failure={'samples':observations,'observedNewIdentities':len(observed_new),
             'cleanSamples':consecutive}
    print('RAPID_STAGE_SETTLEMENT_REFUSED '+json.dumps(failure,sort_keys=True),flush=True)
    if diagnostics is not None:
        try:
            on_refusal({**failure,**diagnostics.summary()})
        except Exception:
            # Diagnostics cannot replace the original settlement refusal.
            print('RAPID_STAGE_DIAGNOSTICS_UNAVAILABLE',flush=True)
    raise RuntimeError('SETTLEMENT_STAGE_NATURAL_DRAIN_TIMEOUT')


def container_rows(body):
    """Strict complete local daemon inventory; empty is a valid observation."""
    require(isinstance(body,bytes) and len(body)<=512*1024,'RUNTIME_CONTAINER_INVENTORY_BOUND')
    result={}
    for row in body.decode('utf-8',errors='strict').splitlines():
        ident,sep,name=row.partition('|')
        require(sep=='|' and re.fullmatch(r'[a-f0-9]{64}',ident)
                and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,254}',name)
                and ident not in result and name not in result.values(),'RUNTIME_CONTAINER_INVENTORY_SCHEMA')
        result[ident]=name
    require(len(result)<=2048,'RUNTIME_CONTAINER_INVENTORY_BOUND')
    return result


def container_settled(before, after, name):
    require(re.fullmatch(r'pilotodin-m01-build-[0-9]+',name),'RUNTIME_CONTAINER_NAME')
    require(name not in before.values() and name not in after.values(),'RUNTIME_OWNED_CONTAINER_REMAINS')
    require(before==after,'RUNTIME_CONTAINER_INVENTORY_DRIFT')
    return True


def container_inventory(docker, env, work):
    # Same provider-managed Docker as the existing admitted runtime; never
    # contact a remote daemon, create, stop or remove anything here.
    docker=Path(docker);work=Path(work)
    require(os.name=='nt' and docker.is_absolute() and docker.resolve(strict=True)==docker
            and docker.name.lower()=='docker.exe' and stat.S_ISREG(docker.lstat().st_mode)
            and not getattr(docker.lstat(),'st_file_attributes',0)&0x400,'RUNTIME_CONTAINER_TOOL_SCOPE')
    require(env.get('GITHUB_ACTIONS')=='true' and env.get('RUNNER_ENVIRONMENT')=='github-hosted'
            and env.get('GITHUB_REPOSITORY')=='Sonkhe-Shongwe/PilotODIN'
            and env.get('GITHUB_REF')=='refs/heads/qa/standing-hosted-engineering'
            and env.get('GITHUB_RUN_ATTEMPT')=='1','RUNTIME_CONTAINER_HOST_SCOPE')
    clean={k:v for k,v in env.items() if k.upper() not in
           ('DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH',
            'GH_TOKEN','GITHUB_TOKEN','HF_TOKEN','HUGGING_FACE_HUB_TOKEN',
            'HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','SSH_AUTH_SOCK')}
    def read(*args):
        return subprocess.check_output([str(docker),'--context','default',*args],
                                       cwd=work,env=clean,timeout=30)
    require(read('context','inspect','default','--format','{{.Endpoints.docker.Host}}').strip()
            ==b'npipe:////./pipe/docker_engine','RUNTIME_CONTAINER_DAEMON')
    require(read('info','--format','{{.OSType}}|{{.Architecture}}').strip()
            in (b'windows|amd64',b'windows|x86_64'),'RUNTIME_CONTAINER_PLATFORM')
    return container_rows(read('container','ls','-a','--no-trunc','--format','{{.ID}}|{{.Names}}'))


def plain(root, path):
    require(path.is_absolute() and path.is_relative_to(root), 'SETTLEMENT_PATH_SCOPE')
    cursor = root
    for part in ('', *path.relative_to(root).parts):
        if part:
            cursor = cursor / part
        info = cursor.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&0x400,
                'SETTLEMENT_PATH_ALIAS')
    require(path.resolve(strict=True)==path, 'SETTLEMENT_PATH_ALIAS')
    return info

def exclusive_digest(root, path):
    """No writes or deletion. Share mode zero refuses conflicting open handles."""
    import msvcrt
    from ctypes import wintypes as w
    from rapid_component_capture import _metadata
    before = plain(root,path)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
            0 <= before.st_size <= MAX_BYTES, 'SETTLEMENT_FILE_SCOPE')
    k = ctypes.WinDLL('kernel32',use_last_error=True)
    open_file = k.CreateFileW
    open_file.argtypes = [w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE]
    open_file.restype = w.HANDLE
    close = k.CloseHandle
    close.argtypes,close.restype = [w.HANDLE],w.BOOL
    handle = open_file(str(path),0x80000000,0,None,3,0x00200000,None)
    require(handle not in (None,ctypes.c_void_p(-1).value), 'SETTLEMENT_EXCLUSIVE_OPEN')
    fd = None
    try:
        fd = msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
        handle = None
        with os.fdopen(fd,'rb') as stream:
            fd = None
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_size==before.st_size,
                    'SETTLEMENT_FILE_OPEN_DRIFT')
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
            require(_metadata(info)==_metadata(os.fstat(stream.fileno())),
                    'SETTLEMENT_FILE_READ_DRIFT')
    finally:
        if fd is not None:
            os.close(fd)
        if handle is not None:
            require(close(handle), 'SETTLEMENT_HANDLE_CLOSE')
    require(_metadata(before)==_metadata(plain(root,path)), 'SETTLEMENT_FILE_PATH_DRIFT')
    return before.st_size,digest

def inventory(root):
    root=Path(root)
    if not os.path.lexists(root):
        return None
    require(stat.S_ISDIR(plain(root,root).st_mode),'SETTLEMENT_ROOT_SCOPE')
    rows=[]; total=0
    def visit(directory,depth):
        nonlocal total
        require(depth<=24 and stat.S_ISDIR(plain(root,directory).st_mode),
                'SETTLEMENT_DIRECTORY_SCOPE')
        names=sorted(p.name for p in directory.iterdir())
        require(len(rows)+len(names)<=MAX_FILES and len({x.casefold() for x in names})==len(names),
                'SETTLEMENT_INVENTORY_BOUND')
        for name in names:
            p=directory/name; info=plain(root,p); rel=p.relative_to(root).as_posix()
            require(len(rel)<=512,'SETTLEMENT_PATH_BOUND')
            if stat.S_ISDIR(info.st_mode):
                rows.append([rel,'dir']); visit(p,depth+1)
            else:
                require(total+info.st_size<=MAX_BYTES,'SETTLEMENT_BYTES_BOUND')
                size,digest=exclusive_digest(root,p); total+=size
                rows.append([rel,size,digest])
        require(names==sorted(p.name for p in directory.iterdir()),'SETTLEMENT_INVENTORY_DRIFT')
    visit(root,0)
    return {'entries':len(rows),'bytes':total,'sha256':hashlib.sha256(canonical(rows)).hexdigest()}

def job_witness(value, identity):
    require(value.get('schema')==1 and value.get('scope')=='OWNED_JOB_OBSERVATION_ONLY'
            and value.get('identity')==identity and value.get('session')==1
            and value.get('status')=='OBSERVED_DRAIN' and value.get('exitCode')==0
            and value.get('repeatedZero') is True and
            type(value.get('total')) is int and 1<=value['total']<=64
            and type(value.get('retainedHandles')) is int and
            1<=value['retainedHandles']<=value['total'],
            'SETTLEMENT_JOB_DRAIN')

class NativeSettlementWitness:
    def __init__(self, work, env, pwsh, identity):
        self.work=Path(work); self.env=dict(env); self.pwsh=Path(pwsh); self.identity=json.loads(canonical(identity))
        require(os.name=='nt' and self.env.get('GITHUB_ACTIONS')=='true'
                and self.env.get('RUNNER_ENVIRONMENT')=='github-hosted'
                and self.env.get('GITHUB_REPOSITORY')=='Sonkhe-Shongwe/PilotODIN'
                and self.env.get('GITHUB_REF')=='refs/heads/qa/standing-hosted-engineering'
                and self.env.get('GITHUB_RUN_ATTEMPT')=='1','SETTLEMENT_HOST_SCOPE')
        runner=Path(self.env['RUNNER_TEMP']).resolve(strict=True)
        require(self.work.parent==runner and self.work.name=='P4-D1-STATIC-ASSEMBLY-01-binding'
                and self.work.resolve(strict=True)==self.work
                and self.pwsh.is_absolute() and self.pwsh.resolve(strict=True)==self.pwsh,
                'SETTLEMENT_WORK_SCOPE')
        self.profiles=[]
        for key in ('LOCALAPPDATA','APPDATA'):
            base=Path(self.env[key])
            require(base.is_absolute() and base.resolve(strict=True)==base,'SETTLEMENT_PROFILE_SCOPE')
            p=base/'com.pilotodin.studio'
            require(not os.path.lexists(p),'SETTLEMENT_PROFILE_PREEXISTING')
            if p not in self.profiles:
                self.profiles.append(p)
        self.before=process_snapshot(self.pwsh,self.env,self.work)
        reject_survivors(self.before,self.before)
        self.result=None

    def observe(self):
        path=self.work/'native-job-observation.json'
        require(0<path.stat().st_size<=8192,'SETTLEMENT_JOB_RECEIPT_BOUND')
        value=json.loads(path.read_text(encoding='utf-8'))
        job_witness(value,self.identity)
        # Keep the original pre-launch baseline; allow only bounded natural exit.
        # A successful drain does not replace the independent scratch and final checks.
        await_stage_settlement(self.before,
                               lambda:process_snapshot(self.pwsh,self.env,self.work),
                               on_refusal=lambda details:print(
                                   'RAPID_NATIVE_POST_CLOSE_DRAIN_REFUSED '+json.dumps(details,sort_keys=True),flush=True))
        profiles=[inventory(p) for p in self.profiles]
        require(profiles[0] is not None and profiles[0]['entries']>0,'SETTLEMENT_PROFILE_MISSING')
        source=self.work/'rapid_synthetic_revenue.csv'
        size,digest=exclusive_digest(self.work,source)
        require(size>0,'SETTLEMENT_SOURCE_EMPTY')
        time.sleep(.25)
        require(profiles==[inventory(p) for p in self.profiles]
                and (size,digest)==exclusive_digest(self.work,source),
                'SETTLEMENT_SCRATCH_DRIFT')
        final=process_snapshot(self.pwsh,self.env,self.work)
        try:
            reject_survivors(self.before,final)
        except RuntimeError:
            # Do not wait/rebase after inspecting scratch: preserve the final strict refusal.
            try:
                diagnostics=SettlementDiagnostics(self.before)
                diagnostics.observe({(pid,identity) for pid,identity in final.items()
                                     if self.before.get(pid)!=identity})
                print('RAPID_NATIVE_POST_CLOSE_FINAL_REFUSED '+json.dumps(diagnostics.summary(),sort_keys=True),flush=True)
            except Exception:
                pass  # Diagnostic failure cannot replace the original refusal.
            raise
        return {'schema':1,'scope':'NATIVE_POST_CLOSE_SAMPLED_SETTLEMENT_ONLY',
                'identity':self.identity,'ownedJobDrain':True,'newSurvivors':0,
                'profileInventories':profiles,'source':{'bytes':size,'sha256':digest},
                'fullSettlement':False,'recoveryAdmitted':False}

    def capture(self):
        require(self.result is None,'SETTLEMENT_CAPTURE_ORDER')
        result=self.observe()
        with (self.work/'native-post-close-settlement.json').open('xb') as f:
            f.write(canonical(result));f.flush();os.fsync(f.fileno())
        self.result=result
        return result
