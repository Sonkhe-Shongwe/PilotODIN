"""Disarmed IPD-2 one-use Windows local graphical supervisor candidate."""
import ctypes
from ctypes import wintypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import stat
import struct
import subprocess
import sys
import time
import urllib.request

EXECUTION_GRANTED = False
PRODUCT = "2ffb55d74973ba49357744a3fab4c84053622deb"
TREE = "f1c55d2b0213e0cf3811d3ff6a2f247748c112b1"
OP = "P4-IPD-2-LOCAL-GRAPHICAL-CFT1-20261205"
CACHE_MANIFEST = "e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a"
NODE_SHA = "ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c"
PY_SHA = "e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff"
# Preparation only: must be replaced by an independently reviewed exact pin.
CFT_MANIFEST_SHA = None
CFT_VERSION = "159.0.8154.6"
CFT_REVISION = "1255"
CFT_CACHE_NAME = "PilotODIN-IPD-2-CFT-159.0.8154.6"
ROOT = Path(__file__).resolve().parents[2]
OVERLAYS = {
    "qa/ipd2/cft1_local_owned_fixture.py": ("c6f40411be036e6b1f33f5a3fd810c9443494026", "qa/ipd2/local_owned_fixture.py"),
    "qa/ipd2/ipd2-cft1-local.spec.mjs.txt": ("c9a4f0c060fc4021dab88791f454a29e22c3062b", "frontend/e2e/ipd2-local.spec.mjs"),
    "qa/ipd2/playwright.ipd2-r3-local.config.mjs.txt": ("92149e1a979f19685d59446ac62c4ef1e16396ca", "frontend/playwright.ipd2-local.config.mjs"),
}
JOB = None
STAGE = "ADMISSION"

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def plain(p, directory=False):
    p=Path(p)
    need(p.is_absolute(),"ABSOLUTE_PATH")
    for parent in reversed((p,*p.parents)):
        st=parent.lstat()
        need(not stat.S_ISLNK(st.st_mode) and not getattr(st,"st_file_attributes",0)&0x400,"REDIRECTED_PATH")
        if parent!=p or directory:
            need(stat.S_ISDIR(st.st_mode),"DIRECTORY_IDENTITY")
        else:
            need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"FILE_IDENTITY")
    need(os.path.normcase(str(p.resolve()))==os.path.normcase(str(p)),"PATH_IDENTITY")
    return p.lstat()

def read(p,limit,exact=None):
    st=plain(p)
    need(0<=st.st_size<=limit and (exact is None or st.st_size==exact),"FILE_BOUND")
    with p.open("rb") as f:
        opened=os.fstat(f.fileno())
        identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
        need(identity(opened)==identity(st),"FILE_DRIFT")
        data=f.read(st.st_size+1)
        need(len(data)==st.st_size and identity(os.fstat(f.fileno()))==identity(st),"FILE_DRIFT")
    need(identity(plain(p))==identity(st),"FILE_DRIFT")
    return data

def parts(s):
    v=s.split("/")
    need(all(x and x not in (".","..") and x==x.rstrip(" .") and
             not any(ord(c)<32 or c in '<>:"\\|?*' for c in x) and
             not re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\..*)?",x)
             for x in v),"UNSAFE_MEMBER")
    return v

def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    plain(p.parent,True)
    with p.open("xb") as f:
        f.write(data)

def safe_json(p,limit):
    return json.loads(read(p,limit))

def run(args,cwd,env,timeout,input=None):
    cp=subprocess.run([str(x) for x in args],cwd=cwd,env=env,input=input,
                      capture_output=True,timeout=timeout,check=False)
    need(cp.returncode==0,"CHILD_COMMAND_FAILED")
    return cp.stdout

def port_free(port):
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        try:
            s.bind(("127.0.0.1",port))
        except OSError:
            raise RuntimeError("LOOPBACK_PORT_OCCUPIED") from None

def attach_job():
    # Assign the supervisor itself first. Children inherit the job, so there
    # is no launch-before-assignment race for browser/server descendants.
    global JOB
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    class Basic(ctypes.Structure):
        _fields_=[("PerProcessUserTimeLimit",ctypes.c_int64),("PerJobUserTimeLimit",ctypes.c_int64),
                  ("LimitFlags",wintypes.DWORD),("MinimumWorkingSetSize",ctypes.c_size_t),
                  ("MaximumWorkingSetSize",ctypes.c_size_t),("ActiveProcessLimit",wintypes.DWORD),
                  ("Affinity",ctypes.c_size_t),("PriorityClass",wintypes.DWORD),("SchedulingClass",wintypes.DWORD)]
    class IO(ctypes.Structure):
        _fields_=[(n,ctypes.c_uint64) for n in ("ReadOperationCount","WriteOperationCount","OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]
    class Extended(ctypes.Structure):
        _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO),("ProcessMemoryLimit",ctypes.c_size_t),
                  ("JobMemoryLimit",ctypes.c_size_t),("PeakProcessMemoryUsed",ctypes.c_size_t),("PeakJobMemoryUsed",ctypes.c_size_t)]
    k.CreateJobObjectW.argtypes=(ctypes.c_void_p,wintypes.LPCWSTR)
    k.CreateJobObjectW.restype=wintypes.HANDLE
    k.SetInformationJobObject.argtypes=(wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD)
    k.AssignProcessToJobObject.argtypes=(wintypes.HANDLE,wintypes.HANDLE)
    k.GetCurrentProcess.restype=wintypes.HANDLE
    job=k.CreateJobObjectW(None,None)
    need(bool(job),"JOB_CREATE")
    limits=Extended()
    limits.BasicLimitInformation.LimitFlags=0x2000
    need(k.SetInformationJobObject(job,9,ctypes.byref(limits),ctypes.sizeof(limits)),"JOB_LIMIT")
    need(k.AssignProcessToJobObject(job,k.GetCurrentProcess()),"JOB_ASSIGNMENT")
    JOB=job # non-inherited handle retained until this supervisor exits

def job_idle():
    class Accounting(ctypes.Structure):
        _fields_=[(n,ctypes.c_int64) for n in ("TotalUserTime","TotalKernelTime","ThisPeriodTotalUserTime","ThisPeriodTotalKernelTime")]+[(n,wintypes.DWORD) for n in ("TotalPageFaultCount","TotalProcesses","ActiveProcesses","TotalTerminatedProcesses")]
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.QueryInformationJobObject.argtypes=(wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.c_void_p)
    data=Accounting()
    need(k.QueryInformationJobObject(JOB,1,ctypes.byref(data),ctypes.sizeof(data),None),"JOB_ACCOUNTING")
    return data.ActiveProcesses==1

def cached_signature(path):
    # Cache-only Windows trust evaluation; no new revocation retrieval.
    # This is not a fresh revocation or publisher-chain certification.
    class GUID(ctypes.Structure):
        _fields_=[("a",wintypes.DWORD),("b",wintypes.WORD),("c",wintypes.WORD),("d",ctypes.c_ubyte*8)]
    class File(ctypes.Structure):
        _fields_=[("cbStruct",wintypes.DWORD),("pcwszFilePath",wintypes.LPCWSTR),("hFile",wintypes.HANDLE),("pgKnownSubject",ctypes.c_void_p)]
    class Trust(ctypes.Structure):
        _fields_=[("cbStruct",wintypes.DWORD),("pPolicyCallbackData",ctypes.c_void_p),("pSIPClientData",ctypes.c_void_p),
                  ("dwUIChoice",wintypes.DWORD),("fdwRevocationChecks",wintypes.DWORD),("dwUnionChoice",wintypes.DWORD),
                  ("pFile",ctypes.POINTER(File)),("dwStateAction",wintypes.DWORD),("hWVTStateData",wintypes.HANDLE),
                  ("pwszURLReference",wintypes.LPCWSTR),("dwProvFlags",wintypes.DWORD),("dwUIContext",wintypes.DWORD),
                  ("pSignatureSettings",ctypes.c_void_p)]
    f=File(ctypes.sizeof(File),str(path),None,None)
    t=Trust()
    t.cbStruct=ctypes.sizeof(Trust);t.dwUIChoice=2;t.dwUnionChoice=1;t.pFile=ctypes.pointer(f)
    t.dwProvFlags=0x1000|0x10
    action=GUID(0x00AAC56B,0xCD44,0x11D0,(ctypes.c_ubyte*8)(0x8C,0xC2,0,0xC0,0x4F,0xC2,0x95,0xEE))
    verify=ctypes.WinDLL("wintrust").WinVerifyTrust
    verify.argtypes=(wintypes.HWND,ctypes.POINTER(GUID),ctypes.POINTER(Trust))
    verify.restype=ctypes.c_long
    need(verify(None,ctypes.byref(action),ctypes.byref(t))==0,"CHROME_CACHED_TRUST_REFUSED")

def browser_identity(chrome):
    # CfT has chrome.dll beside chrome.exe, not in the installed Chrome
    # version directory. Never consult the installed browser or user profile.
    need(isinstance(CFT_MANIFEST_SHA,str) and re.fullmatch(r"[0-9a-f]{64}",CFT_MANIFEST_SHA),"CFT_MANIFEST_NOT_PINNED")
    root=chrome.parent
    need(root.name=="chrome-win64" and root.parent.name==CFT_CACHE_NAME and chrome.name=="chrome.exe","CFT_ROOT")
    plain(root,True)
    raw=read(root.parent/"browser-manifest.json",2*1024**2)
    need(sha(raw)==CFT_MANIFEST_SHA,"CFT_MANIFEST_DRIFT")
    m=json.loads(raw)
    need(set(m)=={"version","revision","platform","archive_sha256","files"} and
         m["version"]==CFT_VERSION and m["revision"]==CFT_REVISION and m["platform"]=="win64" and
         isinstance(m["archive_sha256"],str) and re.fullmatch(r"[0-9a-f]{64}",m["archive_sha256"]),"CFT_MANIFEST_IDENTITY")
    records=m["files"]
    need(isinstance(records,list) and 2<=len(records)<=2500,"CFT_FILE_COUNT")
    expected={}
    folded=set()
    total=0
    for item in records:
        need(isinstance(item,dict) and set(item)=={"path","bytes","sha256"},"CFT_MEMBER_RECORD")
        p=item["path"];n=item["bytes"];digest=item["sha256"]
        need(isinstance(p,str) and isinstance(n,int) and not isinstance(n,bool) and
             0<=n<=512*1024**2 and isinstance(digest,str) and re.fullmatch(r"[0-9a-f]{64}",digest),"CFT_MEMBER_BOUND")
        parts(p)
        need(p.casefold() not in folded,"CFT_CASE_COLLISION")
        folded.add(p.casefold());expected[p]=(n,digest);total+=n
    need(total<=1024**3 and {"chrome.exe","chrome.dll"}<=set(expected),"CFT_REQUIRED_FILES")
    actual=set()
    dirs=0
    for directory,subdirs,names in os.walk(root,followlinks=False):
        base=Path(directory)
        plain(base,True)
        dirs+=len(subdirs)
        need(dirs<=2500,"CFT_DIRECTORY_BOUND")
        for sub in subdirs:
            plain(base/sub,True)
        for name in names:
            file=base/name
            rel=file.relative_to(root).as_posix()
            need(rel in expected and rel not in actual,"CFT_UNEXPECTED_FILE")
            actual.add(rel)
            n,digest=expected[rel]
            need(sha(read(file,512*1024**2,n))==digest,"CFT_MEMBER_DRIFT")
    need(actual==set(expected),"CFT_MISSING_FILE")
    for file in (chrome,root/"chrome.dll"):
        data=read(file,512*1024**2)
        need(len(data)>=64 and data[:2]==b"MZ","CFT_PE_HEADER")
        pe=struct.unpack_from("<I",data,60)[0]
        need(pe+6<=len(data) and data[pe:pe+4]==b"PE\0\0" and
             struct.unpack_from("<H",data,pe+4)[0]==0x8664,"CFT_ARCHITECTURE")
        cached_signature(file)
    return {"manifest_sha256":CFT_MANIFEST_SHA,"archive_sha256":m["archive_sha256"],
            "version":CFT_VERSION,"revision":CFT_REVISION,
            "chrome_sha256":expected["chrome.exe"][1],"core_sha256":expected["chrome.dll"][1]}

def materialise(git,stage,env):
    need(run((git,"rev-parse",PRODUCT+"^{tree}"),ROOT,env,30).decode().strip()==TREE,"PRODUCT_TREE")
    lines=run((git,"ls-tree","-r","-z","--full-tree",PRODUCT),ROOT,env,30).split(b"\0")
    need(lines[-1]==b"" and len(lines)==2120,"PRODUCT_BLOB_COUNT")
    entries=[]
    seen=set()
    for line in lines[:-1]:
        meta,name=line.split(b"\t",1)
        mode,typ,oid=meta.decode("ascii").split()
        name=name.decode("utf-8")
        parts(name)
        need(mode in ("100644","100755") and typ=="blob" and re.fullmatch(r"[0-9a-f]{40}",oid) and name.casefold() not in seen,"PRODUCT_MEMBER")
        seen.add(name.casefold());entries.append((name,oid))
    raw=run((git,"cat-file","--batch"),ROOT,env,60,input=b"".join((oid+"\n").encode("ascii") for _,oid in entries))
    need(len(raw)<32*1024**2,"RAW_TRANSPORT_CAP")
    pos=0;total=0;source=stage/"source";source.mkdir()
    for name,oid in entries:
        end=raw.index(b"\n",pos)
        got,typ,size=raw[pos:end].decode("ascii").split()
        n=int(size);pos=end+1;data=raw[pos:pos+n];pos+=n
        need(got==oid and typ=="blob" and len(data)==n and blob(data)==oid and raw[pos:pos+1]==b"\n","RAW_BLOB_IDENTITY")
        pos+=1;total+=n
        write(source.joinpath(*parts(name)),data)
    need(pos==len(raw) and total==30264190,"RAW_TRANSPORT_SETTLEMENT")
    return source

def stage_graph(cache,source):
    manifest=read(cache/"package-manifest.json",64*1024**2)
    need(sha(manifest)==CACHE_MANIFEST,"CACHE_MANIFEST_DRIFT")
    d=json.loads(manifest)
    need(d["operation"]=="P4-IPD-2-CACHE-PREPARATION-20261205","CACHE_OPERATION")
    lock=safe_json(source/"frontend/package-lock.json",1024**2)
    expected={k for k,v in lock["packages"].items() if k and ("os" not in v or "win32" in v["os"]) and ("cpu" not in v or "x64" in v["cpu"])}
    need(len(d["packages"])==len(expected)==30 and {p["package"] for p in d["packages"]}==expected,"CACHE_PACKAGE_SET")
    import base64
    total=count=0
    for row in d["packages"]:
        k=row["package"];entry=lock["packages"][k]
        need(row["version"]==entry["version"] and row["archive_sha512"]==base64.b64decode(entry["integrity"][7:],validate=True).hex(),"CACHE_PACKAGE_IDENTITY")
        root=cache/"frontend"/Path(*parts(k))
        actual=set()
        for directory,dirs,files in os.walk(root,followlinks=False):
            base=Path(directory)
            for name in dirs: plain(base/name,True)
            for name in files:
                plain(base/name);actual.add((base/name).relative_to(root).as_posix())
        need(len(row["files"])==len(actual) and {m["name"] for m in row["files"]}==actual,"CACHE_FILE_SET")
        for m in row["files"]:
            n=m["bytes"];need(type(n) is int and 0<=n<=512*1024**2,"CACHE_MEMBER_BOUND")
            total+=n;count+=1
            need(total<=122453052 and count<=4334,"CACHE_GRAPH_BOUND")
            data=read(root.joinpath(*parts(m["name"])),n,n)
            need(sha(data)==m["sha256"],"CACHE_FILE_HASH")
            write((source/"frontend").joinpath(*parts(k),*parts(m["name"])),data)
    need((count,total)==(4334,122453052),"CACHE_GRAPH_SETTLEMENT")
    need(sha(read(cache/"package-manifest.json",64*1024**2))==CACHE_MANIFEST,"CACHE_MANIFEST_CHANGED")

def load_helper(source):
    sys.path.insert(0,str(source))
    spec=importlib.util.spec_from_file_location("ipd2_c5_stage_b",source/"tools/c5_local_stage_b.py")
    b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
    return b

def python_admission(python,source,stage,env,c5,b):
    from qa.c5_managed_dev import validation_witnesses as w, profile_operations as ops, python_stage as p, validation_coordinator as co
    a=b.a
    raw=read(source/"qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json",2*1024**2)
    dr=read(source/"qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json",2*1024**2)
    need(blob(raw)=="ea4de3f3123bba0f952b76327a3ab8f3d6d8e206" and blob(dr)=="b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754","PYTHON_REVIEW_PIN")
    plan=w.read_plan(raw);decision=json.loads(dr)
    profile,=[v for v in plan["profiles"] if v["id"]==a.PROFILE]
    reviewed=decision["profiles"][a.PROFILE];full=profile["wheels"];pip=profile["pip"]
    prior=c5/"stage-a-r3";old=c5/"stage-b-python"
    for folder in (prior,old,prior/"wheelhouse",old/"wheelhouse",prior/"collection",prior/"execution"): plain(folder,True)
    need(b.read_json(prior/"summary.json",w)==b.EXPECTED_A,"PRIOR_PYTHON_RECEIPT")
    selector=plan["stage_a"]["test_file"];expected=[selector+"::"+n for n in plan["stage_a"]["expected_node_ids"]]
    co.receipt_pair(b.read_json(prior/"collection"/"receipt.json",w),b.read_json(prior/"execution"/"receipt.json",w),selector,expected)
    house=old/"wheelhouse";ops.require_stage_use(reviewed,[pip,*full])
    need(len(full)==49 and {q.name for q in house.iterdir()}=={x["filename"] for x in full},"PYTHON_WHEEL_SET")
    b.verify_wheel(prior/"wheelhouse"/pip["filename"],pip,reviewed["archives"][pip["filename"]],ops,p)
    for row in full:
        b.verify_wheel(house/row["filename"],row,reviewed["archives"][row["filename"]],ops,p)
    lock=read(source/"backend/locks/windows-x64-cp311-source-test.txt",1024**2)
    need(blob(lock)=="92303177614bf0fa659c51814298e293c4a9edf9" and p.check_lock(lock,profile)==p.check_lock(read(old/"full-lock.txt",1024**2),profile),"PYTHON_LOCK")
    p.validate_resolution(b.read_json(old/"pip-report.json",w),full,house)
    b.inventory(python,full,stage,env,reviewed["archives"][pip["filename"]]["wheel_expectation"]["metadata_sha256"],p)
    run((python,"-I","-B","-m","pip","check"),stage,env,60)
    need(b.native_check(python,profile,source,stage,env)==b.EXPECTED_A["native_sha256"],"PDFIUM_IDENTITY")
    # Existing ReportLab probe assumes both home and interpreter share the
    # old C5 root. Here bind the retained interpreter and fresh private home
    # independently; do not broaden its search to the user's AppData root.
    old_context="prefix.is_relative_to(scratch) and home.is_relative_to(scratch)"
    need(b.REPORTLAB_PROBE.count(old_context)==1,"REPORTLAB_PROBE_CONTRACT")
    probe=b.REPORTLAB_PROBE.replace(old_context,
        "prefix==pathlib.Path(sys.argv[4]).resolve(strict=True) and home==pathlib.Path(sys.argv[5]).resolve(strict=True) and home.is_relative_to(scratch)")
    need(run((python,"-I","-B","-c",probe,source,stage,"d60e6262cb1e3d19cbea70e250ade9c5ee1bc0ab",c5/"venv",env["USERPROFILE"]),stage,env,30).decode().strip()=="REPORTLAB_512_STATIC_CONTEXT_OK","REPORTLAB_CONTEXT")

def health(url,headers):
    # No proxies, external redirects or ambient credentials.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with opener.open(urllib.request.Request(url,headers=headers),timeout=1) as res:
            return res.status,res.read(4096)
    except urllib.error.HTTPError as e:
        return e.code,b""
    except OSError:
        return 0,b""

def await_health(proc,url,headers,status=200):
    end=time.monotonic()+40
    while time.monotonic()<end:
        need(proc.poll() is None,"OWNED_SERVICE_EXITED")
        code,body=health(url,headers)
        if code==status:
            return body
        time.sleep(.2)
    raise RuntimeError("OWNED_SERVICE_HEALTH_TIMEOUT")

def main():
    global STAGE
    need(EXECUTION_GRANTED,"IPD2_EXECUTION_NOT_AUTHORISED")
    need(isinstance(CFT_MANIFEST_SHA,str) and re.fullmatch(r"[0-9a-f]{64}",CFT_MANIFEST_SHA),"CFT_MANIFEST_NOT_PINNED")
    need(os.name=="nt" and sys.version_info[:3]==(3,11,9) and not os.environ.get("CI") and not os.environ.get("GITHUB_ACTIONS"),"WINDOWS_SCOPE")
    # Owner-approved direct execution: administrator status is not an admission criterion.
    need(len(sys.argv)==3 and sys.argv[1]=="--one-local-journey" and re.fullmatch(r"[0-9a-f]{40}",sys.argv[2]),"EXACT_INVOCATION")
    head=sys.argv[2];temp=Path(os.environ["TEMP"]);plain(temp,True)
    c5=Path(os.environ["LOCALAPPDATA"])/"PilotODIN-C5"
    python=c5/"venv"/"Scripts"/"python.exe"
    need(Path(sys.executable)==python and sha(read(python,257024,257024))==PY_SHA,"PYTHON_IDENTITY")
    node=Path(shutil.which("node.exe") or "")
    need(sha(read(node,93882184,93882184))==NODE_SHA,"NODE_IDENTITY")
    git=shutil.which("git.exe");need(bool(git),"GIT_REQUIRED")
    chrome=temp/CFT_CACHE_NAME/"chrome-win64"/"chrome.exe"
    env_git=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")
    need(run((git,"rev-parse","HEAD"),ROOT,env_git,30).decode().strip()==head,"EXPECTED_HEAD")
    need(run((git,"branch","--show-current"),ROOT,env_git,30).decode().strip()=="feature/live-dev-workspace-20261023","BRANCH")
    need(not run((git,"status","--porcelain=v1","--untracked-files=normal"),ROOT,env_git,30).strip(),"LOCAL_WORK_PRESERVED")
    need(not os.path.lexists(temp/"PilotODIN-IPD-2-Graphical-20261205"),"PRIOR_GRAPHICAL_ATTEMPT_RECONCILE_ONLY")
    stage=temp/"PilotODIN-IPD-2-Graphical-CFT1-20261205"
    stage.mkdir()
    write(stage/"attempt.txt",OP.encode())
    attach_job()
    print("IPD2_STAGE=SOURCE_AND_DEPENDENCIES",flush=True)
    STAGE="SOURCE_AND_DEPENDENCIES"
    source=materialise(git,stage,env_git)
    stage_graph(temp/"PilotODIN-IPD-2-Cache-Preparation-20261205",source)
    for old,(pin,new) in OVERLAYS.items():
        raw=read(ROOT/old,128*1024).replace(b"\r\n",b"\n")
        need(blob(raw)==pin,"OVERLAY_PIN")
        if old.endswith("local_owned_fixture.py"):
            need(raw.count(b"EXECUTION_GRANTED = False")==1,"FIXTURE_GATE")
            raw=raw.replace(b"EXECUTION_GRANTED = False",b"EXECUTION_GRANTED = True")
        elif old.endswith("config.mjs.txt"):
            need(raw.count(b"EXECUTION_GRANTED=false")==1,"CONFIG_GATE")
            raw=raw.replace(b"EXECUTION_GRANTED=false",b"EXECUTION_GRANTED=true")
        write(source/new,raw)
    b=load_helper(source)
    env=b.clean_environment(stage,python,Path(os.environ["SystemRoot"]))
    profile=stage/"profile"
    profile.mkdir()
    plain(profile,True)
    need(not any(profile.iterdir()),"PROFILE_NOT_EMPTY")
    env["IPD2_PROFILE"]=str(profile)
    env.update(PATH=os.pathsep.join((str(node.parent),env["PATH"])),IPD2_STAGE=str(stage),
               IPD2_ORIGINAL_TEMP=str(temp),IPD2_GRAPHICAL="LOCAL_WINDOWS",IPD2_CHROME=str(chrome),
               PILOTODIN_HOME=str(source/".pilotodin-dev-data"),PILOTODIN_SERVER_MODE="dev",
               PILOTODIN_DEV_PORT="8000",PILOTODIN_DEV_ORIGIN="http://127.0.0.1:5173",
               PILOTODIN_DEV_CAPABILITY=secrets.token_hex(32),PILOTODIN_DESKTOP_ALLOW_DEV="0",
               VITE_PILOTODIN_AUTH_DEV="1",PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1",
               PLAYWRIGHT_BROWSERS_PATH=str(stage/"unused-browsers"),CI="")
    STAGE="RUNTIME_ADMISSION"
    print("IPD2_STAGE="+STAGE,flush=True)
    python_admission(python,source,stage,env,c5,b)
    browser=browser_identity(chrome)
    write(stage/"browser-identity.json",json.dumps(browser,sort_keys=True).encode())
    frontend=source/"frontend"
    STAGE="STATIC_VALIDATION"
    print("IPD2_STAGE="+STAGE,flush=True)
    run((python,"-I","-B","-S","-c","import ast, pathlib,sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding='utf8'))",source/"qa/ipd2/local_owned_fixture.py"),source,env,30)
    run((node,frontend/"node_modules/typescript/bin/tsc","--noEmit"),frontend,env,120)
    for f in (frontend/"e2e/ipd2-local.spec.mjs",frontend/"playwright.ipd2-local.config.mjs"):
        run((node,"--check",f),frontend,env,30)
    print("IPD2_ADMISSION=PASS scoped_python_metadata_wheels_native node_and_cache_bytes app_typescript js_syntax cft_manifest_and_cached_trust",flush=True)
    for port in (9,8000,5173): port_free(port)
    STAGE="GRAPHICAL_JOURNEY"
    print("IPD2_STAGE="+STAGE,flush=True)
    backend=vite=None
    completed=False
    with (stage/"backend.log").open("xb") as be,(stage/"vite.log").open("xb") as ve,(stage/"journey.log").open("xb") as je:
        try:
            backend=subprocess.Popen([str(python),"-I","-B","-u","-c","import runpy,sys;sys.path.insert(0,sys.argv[1]);runpy.run_module('qa.ipd2.local_owned_fixture',run_name='__main__')",str(source)],cwd=source,env=env,stdin=subprocess.PIPE,stdout=be,stderr=subprocess.STDOUT)
            url="http://127.0.0.1:8000/api/health";cap=env["PILOTODIN_DEV_CAPABILITY"]
            need(json.loads(await_health(backend,url,{"X-PilotODIN-Dev-Capability":cap}))["status"]=="ok","BACKEND_HEALTH")
            need(health(url,{})[0]==401 and health(url,{"X-PilotODIN-Dev-Capability":("a" if cap[0]!="a" else "b")*64})[0]==401,"BACKEND_AUTH_NEGATIVE")
            vite=subprocess.Popen([str(node),str(frontend/"node_modules/vite/bin/vite.js"),"--host","127.0.0.1","--port","5173","--strictPort"],cwd=frontend,env=env,stdin=subprocess.DEVNULL,stdout=ve,stderr=subprocess.STDOUT)
            proxy="http://127.0.0.1:5173/api/health"
            need(json.loads(await_health(vite,proxy,{"X-PilotODIN-Dev-Request":"1","Origin":"http://127.0.0.1:5173"}))["status"]=="ok" and health(proxy,{})[0]==403,"PROXY_AUTH")
            browser_env={k:value for k,value in env.items() if not k.startswith("PILOTODIN_") and not k.startswith("VITE_PILOTODIN_")}
            cp=subprocess.run([str(node),str(frontend/"node_modules/@playwright/test/cli.js"),"test","--config=playwright.ipd2-local.config.mjs"],cwd=frontend,env=browser_env,stdin=subprocess.DEVNULL,stdout=je,stderr=subprocess.STDOUT,timeout=160)
            # Only fixed markers and classified error identities leave the private log.
            log=read(stage/"journey.log",2*1024**2).decode("utf-8",errors="replace")
            markers=("IPD2_BROWSER=LAUNCH_REQUESTED","IPD2_BROWSER=CONNECTED","IPD2_PROFILE=VERIFIED",
                     "IPD2_STEP=01_UI_IMPORT_QUALITY","IPD2_STEP=02_UI_DETERMINISTIC_PLAN",
                     "IPD2_STEP=03_UI_REPORT_SAVE","IPD2_STEP=04_UI_DOWNLOADS_AND_REOPEN","IPD2_CONTEXT=CLOSED")
            for marker in markers:
                if marker in log.splitlines(): print(marker,flush=True)
            if cp.returncode!=0:
                failure="GRAPHICAL_TEST_FAILED"
                if "DevTools remote debugging requires a non-default data directory" in log:
                    failure="CHROME_PROFILE_DEBUGGING_REFUSED"
                elif "IPD2_EFFECTIVE_PROFILE_MISMATCH" in log: failure="EFFECTIVE_PROFILE_MISMATCH"
                elif "IPD2_PROFILE_IDENTITY" in log: failure="PROFILE_IDENTITY"
                elif "browserType.launchPersistentContext" in log: failure="PERSISTENT_CONTEXT_LAUNCH_FAILED"
                raise RuntimeError(failure)
            need(all(marker in log.splitlines() for marker in markers),"GRAPHICAL_MARKERS_MISSING")
            stats=safe_json(stage/"journey-result.json",2*1024**2)["stats"]
            need(stats["expected"]==1 and stats["unexpected"]==stats["flaky"]==stats["skipped"]==0,"JOURNEY_RESULT_COUNT")
            completed=True
        finally:
            STAGE="SETTLEMENT" if completed else STAGE
            if backend is not None and backend.poll() is None:
                try:
                    backend.stdin.write(b"IPD2_STOP\n");backend.stdin.flush();backend.stdin.close()
                    backend.wait(timeout=15)
                except (OSError,subprocess.TimeoutExpired):
                    backend.kill();backend.wait(timeout=5)
            if vite is not None and vite.poll() is None:
                vite.terminate();vite.wait(timeout=10)
    need(completed and backend.returncode==0 and read(stage/"backend-settlement.txt",1024).strip()==b"IPD2_FIXTURE_SETTLED source=UNCHANGED version=0 writes=4 inference=0","FIXTURE_SETTLEMENT")
    deadline=time.monotonic()+10
    while not job_idle() and time.monotonic()<deadline: time.sleep(.2)
    need(job_idle(),"OWNED_DESCENDANTS_REMAIN")
    for port in (8000,5173): port_free(port)
    downloads={}
    for fmt in ("html","pdf"):
        paths=list((stage/"test-results").glob("*/ipd2-report."+fmt))
        need(len(paths)==1,"DOWNLOAD_SETTLEMENT")
        data=read(paths[0],2*1024**2)
        need(bool(data),"DOWNLOAD_EMPTY")
        downloads[fmt]={"bytes":len(data),"sha256":sha(data)}
    need(browser_identity(chrome)==browser,"BROWSER_IDENTITY_CHANGED")
    need(run((git,"rev-parse","HEAD"),ROOT,env_git,30).decode().strip()==head and not run((git,"status","--porcelain=v1","--untracked-files=normal"),ROOT,env_git,30).strip(),"LOCAL_WORK_CHANGED")
    print(json.dumps({"operation":OP,"status":"PASS_SCOPED_LOCAL_GRAPHICAL","tests":1,"passed":1,"downloads":downloads,"manifest_sha256":CACHE_MANIFEST,"source":PRODUCT,"source_preserved":True,"descendants_settled":True,"acceptance_credit":0},separators=(",",":")),flush=True)

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        reason=str(exc)
        if not re.fullmatch(r"[A-Z0-9_]{1,80}",reason): reason=type(exc).__name__
        print(json.dumps({"operation":OP,"status":"STOP_NO_REPLAY","stage":STAGE,"reason":reason,"acceptance_credit":0},separators=(",",":")),flush=True)
        sys.exit(1)
