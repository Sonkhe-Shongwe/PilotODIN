"""Disarmed, isolated manual M1 Live Dev supervisor.

Reuse the reviewed R3 source transport, retained dependency admission,
cached browser trust and Windows job accounting primitives. No R3 operation
or browser automation is invoked. Activation requires a separately recorded
exact operation binding under the current owner M1 authority.
"""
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
import threading
import time
import urllib.request

EXECUTION_GRANTED = True
BOUND_RUN_ID = "6d8459288ba4fe343eee34dbfc01fa0f"
PRODUCT = "2ffb55d74973ba49357744a3fab4c84053622deb"
TREE = "f1c55d2b0213e0cf3811d3ff6a2f247748c112b1"
CACHE_MANIFEST = "e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a"
NODE_SHA = "ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c"
PY_SHA = "e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff"
EDGE_BINDING = {"root":"ProgramFiles(x86)","version":"158.0.4370.45","exe_sha256":"7b8f341751a1b3ccf73858cf5a5813616976b849748ea3ac6fc796cd93516c0f","core_sha256":"3044a78c1082a84842adc9ce5e6976653b78de79feae08293cf9a2b800b36934"}
ROOT = Path(__file__).resolve().parents[1]
OVERLAYS = {
    "backend/m1_demo_contract.py": "9b96d3fbb409e60a17e0f248b5e0db3ed497b9e9",
    "backend/m1_live_dev.py": "a0e5bbca76905c805598690b39cffddfd069c1ef",
    "frontend/scripts/m1-live-dev.mjs": "d219187537df3b6998f240b952f0c00e5c2566b1",
}
JOB = None
STAGE = "ADMISSION"

# Exact helper bodies from qa/ipd2/local_graphical_r3_execute.py at
# 420bc82b3812e2da243e73ad512492e9b8c93f51, except run's bounded error identity.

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
    cmd=[str(x) for x in args]
    if Path(cmd[0]).name.lower() in ("git.exe", "git"):
        cmd[1:1]=["--no-optional-locks","-c","core.fsmonitor=false"]
    cp=subprocess.run(cmd,cwd=cwd,env=env,input=input,
                      capture_output=True,timeout=timeout,check=False)
    need(cp.returncode==0,"CHILD_COMMAND_EXIT_"+str(cp.returncode))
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
    need(verify(None,ctypes.byref(action),ctypes.byref(t))==0,"EDGE_CACHED_TRUST_REFUSED")

def validate_edge_binding(binding):
    need(isinstance(binding, dict) and set(binding)=={"root", "version", "exe_sha256", "core_sha256"}, "EDGE_BINDING_MISSING")
    need(binding["root"] in ("ProgramFiles", "ProgramFiles(x86)"), "EDGE_ROOT_REFUSED")
    need(isinstance(binding["version"], str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+", binding["version"]), "EDGE_VERSION_REFUSED")
    for key in ("exe_sha256", "core_sha256"):
        need(isinstance(binding[key], str) and re.fullmatch(r"[a-f0-9]{64}", binding[key]), "EDGE_HASH_REFUSED")


def require_x64_pe(data):
    need(len(data)>=64 and data[:2]==b"MZ", "EDGE_PE_FORMAT")
    pe=struct.unpack_from("<I",data,60)[0]
    need(64<=pe<=len(data)-6 and data[pe:pe+4]==b"PE\0\0"
         and struct.unpack_from("<H",data,pe+4)[0]==0x8664,"EDGE_ARCHITECTURE")


def browser_identity(edge, binding):
    validate_edge_binding(binding)
    data=read(edge,32*1024**2)
    require_x64_pe(data)
    need(sha(data)==binding["exe_sha256"],"EDGE_EXECUTABLE_DRIFT")
    cached_signature(edge)
    version=edge.parent/binding["version"]
    plain(version,True)
    dll=version/"msedge.dll"
    core=read(dll,512*1024**2)
    require_x64_pe(core)
    need(sha(core)==binding["core_sha256"],"EDGE_CORE_DRIFT")
    cached_signature(dll)
    # Other version directories can exist during updates. Admit only the
    # exact pinned pair; the owner must confirm the running version too.
    return dict(binding)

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


def stage_marker(name):
    global STAGE
    STAGE = name
    print("M1_STAGE="+name, flush=True)


def require_offline(system, stage, env):
    # Snapshot and owner commitment, not a network-isolation certificate.
    # Do not disable adapters, modify firewall rules or change browser policies.
    shell=system/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    plain(shell)
    command=("$ErrorActionPreference='Stop'; "
             "if (@(Get-NetAdapter -Physical | Where-Object Status -eq 'Up').Count -or "
             "@(Get-NetRoute | Where-Object DestinationPrefix -in @('0.0.0.0/0','::/0')).Count) { exit 2 }; "
             "Write-Output M1_OFFLINE_SNAPSHOT")
    need(run((shell,"-NoProfile","-NonInteractive","-Command",command),stage,env,20).strip()
         ==b"M1_OFFLINE_SNAPSHOT","OFFLINE_SNAPSHOT")


def require_unmanaged_browser(registry):
    # Conservative local policy snapshot: do not read or expose policy values.
    # No claim about cloud policies; separate owner unmanaged attestation required.
    paths = (r"SOFTWARE\Policies\Microsoft\Edge",)
    for hive in (registry.HKEY_LOCAL_MACHINE, registry.HKEY_CURRENT_USER):
        for view in (registry.KEY_WOW64_32KEY, registry.KEY_WOW64_64KEY):
            for path in paths:
                try:
                    key = registry.OpenKey(hive, path, 0, registry.KEY_READ | view)
                except FileNotFoundError:
                    continue
                except OSError:
                    raise RuntimeError("EDGE_POLICY_UNVERIFIED") from None
                try:
                    with key:
                        subkeys, values, _ = registry.QueryInfoKey(key)
                        need(not subkeys and not values, "EDGE_POLICY_PRESENT")
                except OSError:
                    raise RuntimeError("EDGE_POLICY_UNVERIFIED") from None


def require_no_browser_process(system, stage, env):
    shell = system / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    plain(shell)
    command = ("$ErrorActionPreference='Stop'; "
               "if (Get-Process -ErrorAction Stop | Where-Object ProcessName -in @('msedge','chrome')) { exit 3 }; "
               "Write-Output M1_NO_BROWSER_PROCESS")
    need(run((shell, "-NoProfile", "-NonInteractive", "-Command", command), stage, env, 20).strip()
         == b"M1_NO_BROWSER_PROCESS", "BROWSER_PROCESS_STATE")


def wait_owner(prompt, expected, seconds, services, browser=None):
    import msvcrt
    # Read the Windows console directly, not PowerShell's pipeline stdin.
    # Discard stale keystrokes before printing a new prompt.
    for _ in range(1024):
        if not msvcrt.kbhit():
            break
        msvcrt.getwch()
    else:
        raise RuntimeError("CONSOLE_INPUT_BUSY")
    print(prompt,flush=True)
    print("Return to this terminal; type the requested token or STOP, then Enter.",flush=True)
    deadline=time.monotonic()+seconds
    answer=""
    while time.monotonic()<deadline:
        need(all(p.poll() is None for p in services),"OWNED_SERVICE_EXITED")
        if browser is not None:
            need(browser.poll() is None,"BROWSER_EXIT_BEFORE_PROFILE_CONFIRMATION")
        if not msvcrt.kbhit():
            time.sleep(.1)
            continue
        ch=msvcrt.getwch()
        if ch in ("\x00","\xe0"):
            msvcrt.getwch()
            continue
        if ch in ("\r","\n"):
            token=answer.strip().upper()
            print("",flush=True)
            if token==expected:
                return
            need(token!="STOP","OWNER_WITNESS_NOT_CONFIRMED")
            print("Type "+expected+" or STOP, then Enter.",flush=True)
            answer=""
        elif ch=="\b":
            if answer:
                answer=answer[:-1]
                print("\b \b",end="",flush=True)
        elif ch.isascii() and ch.isprintable() and len(answer)<64:
            answer+=ch
            print(ch,end="",flush=True)
    raise RuntimeError("OWNER_WITNESS_TIMEOUT")


def stop_service(process):
    if process is None:
        return True
    if process.poll() is not None:
        return False
    try:
        process.stdin.write(b"M1_STOP\n")
        process.stdin.flush()
        process.stdin.close()
        return process.wait(timeout=20)==0
    except (OSError,subprocess.TimeoutExpired):
        # Only this owned process. Job handle remains the last-resort
        # descendant lifetime boundary; never report forced exit as graceful.
        return False


def wait_job_idle(seconds=10):
    deadline=time.monotonic()+seconds
    while not job_idle() and time.monotonic()<deadline:
        time.sleep(.2)
    return job_idle()


def network_deadline():
    # The outer local transaction verifies and arms the recovery task.
    # Keep an independent hard process lifetime limit even if its parent exits.
    deadline = os.environ.get("PILOTODIN_M1_NETWORK_DEADLINE", "")
    need(re.fullmatch(r"[0-9]{10}", deadline), "NETWORK_HANDOFF_REQUIRED")
    cutoff = int(deadline) - 90
    remaining = cutoff - time.time()
    need(120 <= remaining <= 1500, "NETWORK_DEADLINE_INVALID")
    directory = Path(os.environ["LOCALAPPDATA"]) / ("PilotODIN-M1-Network-" + BOUND_RUN_ID)
    plain(directory, True)
    need((directory / "recovery-plan.json").is_file(), "NETWORK_PLAN_REQUIRED")
    cancel = directory / "cancel.flag"
    need(not os.path.lexists(cancel), "NETWORK_HANDOFF_CANCELLED")
    end = time.monotonic() + remaining
    def watchdog():
        while time.time() < cutoff and time.monotonic() < end:
            if os.path.lexists(cancel):
                os._exit(125)
            time.sleep(.25)
        # A deadline is failure, not graceful settlement. OS closes the
        # supervisor-owned kill-on-close Job handle on process exit.
        os._exit(124)
    threading.Thread(target=watchdog, daemon=True).start()


def emit_result(result):
    encoded = json.dumps(result, separators=(",", ":")).encode("ascii")
    need(len(encoded) <= 4096, "TERMINAL_RECEIPT_BOUND")
    directory = Path(os.environ["LOCALAPPDATA"]) / ("PilotODIN-M1-Network-" + BOUND_RUN_ID)
    plain(directory, True)
    write(directory / "supervisor-result.json", encoded)
    print(encoded.decode("ascii"), flush=True)


def main():
    need(EXECUTION_GRANTED,"M1_EXECUTION_NOT_BOUND")
    need(os.name=="nt" and sys.version_info[:3]==(3,11,9)
         and not os.environ.get("CI") and not os.environ.get("GITHUB_ACTIONS"),"WINDOWS_SCOPE")
    need(len(sys.argv)==4 and sys.argv[1]=="--one-local-demo"
         and re.fullmatch(r"[0-9a-f]{40}",sys.argv[2])
         and re.fullmatch(r"[0-9a-f]{32}",sys.argv[3])
         and sys.argv[3]==BOUND_RUN_ID,"EXACT_INVOCATION")
    validate_edge_binding(EDGE_BINDING)
    network_deadline()
    head,run_id=sys.argv[2:4]
    stage_marker("REPOSITORY_AND_RUNTIME_IDENTITIES")
    temp=Path(os.environ["TEMP"]);plain(temp,True);plain(ROOT,True)
    stage=temp/("PilotODIN-M1-"+run_id)
    need(not stage.is_relative_to(ROOT) and not ROOT.is_relative_to(stage),"STAGE_OVERLAP")
    c5=Path(os.environ["LOCALAPPDATA"])/"PilotODIN-C5"
    system=Path(os.environ["SystemRoot"]);plain(system,True)
    python=c5/"venv"/"Scripts"/"python.exe"
    need(Path(sys.executable)==python and sha(read(python,257024,257024))==PY_SHA,"PYTHON_IDENTITY")
    node=Path(shutil.which("node.exe") or "")
    need(sha(read(node,93882184,93882184))==NODE_SHA,"NODE_IDENTITY")
    git=shutil.which("git.exe");need(bool(git),"GIT_REQUIRED")
    validate_edge_binding(EDGE_BINDING)
    edge=Path(os.environ[EDGE_BINDING["root"]])/"Microsoft/Edge/Application/msedge.exe"
    env_git=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")
    need(run((git,"rev-parse","HEAD"),ROOT,env_git,30).decode().strip()==head,"EXPECTED_HEAD")
    need(run((git,"branch","--show-current"),ROOT,env_git,30).decode().strip()
         =="feature/live-dev-workspace-20261023","BRANCH")
    origin=run((git,"remote","get-url","origin"),ROOT,env_git,30).decode().strip()
    need(re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)Sonkhe-Shongwe/PilotODIN(?:\.git)?",origin),"ORIGIN")
    need(not run((git,"status","--porcelain=v1","--untracked-files=all"),ROOT,env_git,30).strip(),"LOCAL_WORK_PRESERVED")
    need(not os.path.lexists(stage),"PRIOR_M1_ATTEMPT_RECONCILE_ONLY")
    stage.mkdir()
    write(stage/"attempt.txt",run_id.encode("ascii"))
    attach_job()
    for port in (9,8000,5173): port_free(port)
    stage_marker("ISOLATED_SOURCE_AND_RETAINED_GRAPH")
    source=materialise(git,stage,env_git)
    stage_graph(temp/"PilotODIN-IPD-2-Cache-Preparation-20261205",source)
    for name,pin in OVERLAYS.items():
        need(run((git,"rev-parse","HEAD:"+name),ROOT,env_git,30).decode().strip()==pin,"M1_OVERLAY_GIT_PIN")
        raw=read(ROOT/name,128*1024).replace(b"\r\n",b"\n")
        need(blob(raw)==pin,"M1_OVERLAY_WORKING_PIN")
        if name=="backend/m1_live_dev.py":
            need(raw.count(b"EXECUTION_GRANTED = False")==1,"M1_FIXTURE_GATE")
            raw=raw.replace(b"EXECUTION_GRANTED = False",b"EXECUTION_GRANTED = True")
        write(source/name,raw)
    b=load_helper(source)
    from backend.m1_demo_contract import layout,RAW
    paths=layout(temp,run_id)
    need(paths["stage"]==stage,"M1_LAYOUT")
    for key in ("home","profile","exports","scratch","cache","env"):
        paths[key].mkdir()
        plain(paths[key],True)
    write(paths["fixture"],RAW)
    env=b.clean_environment(stage,python,system)
    env.update(PATH=os.pathsep.join((str(node.parent),env["PATH"])),
               PILOTODIN_M1_BASE=str(temp),PILOTODIN_M1_STAGE=str(stage),
               PILOTODIN_M1_RUN_ID=run_id,PILOTODIN_M1_SCOPE="SYNTHETIC_M1_ONLY",
               PILOTODIN_HOME=str(paths["home"]),PILOTODIN_SERVER_MODE="dev",
               PILOTODIN_DEV_PORT="8000",PILOTODIN_DEV_ORIGIN="http://127.0.0.1:5173",
               PILOTODIN_DEV_CAPABILITY=secrets.token_hex(32),PILOTODIN_DESKTOP_ALLOW_DEV="0",
               VITE_PILOTODIN_AUTH_DEV="1",npm_config_offline="true",npm_config_audit="false")
    stage_marker("OFFLINE_AND_RUNTIME_ADMISSION")
    require_offline(system,stage,env)
    python_admission(python,source,stage,env,c5,b)
    browser_identity_before=browser_identity(edge, EDGE_BINDING)
    write(stage/"browser-identity.json",json.dumps(browser_identity_before,sort_keys=True).encode())
    frontend=source/"frontend"
    run((python,"-I","-B","-S","-c","import ast,pathlib,sys; [ast.parse(pathlib.Path(p).read_text(encoding='utf8')) for p in sys.argv[1:]]",
         source/"backend/m1_demo_contract.py",source/"backend/m1_live_dev.py"),source,env,30)
    run((node,"--check",frontend/"scripts/m1-live-dev.mjs"),frontend,env,30)
    stage_marker("BROWSER_AND_PROCESS_ADMISSION")
    import winreg
    require_unmanaged_browser(winreg)
    require_no_browser_process(system,stage,env)
    require_offline(system,stage,env)
    need(job_idle(), "OWNED_PRESTART_DESCENDANTS_REMAIN")
    for port in (9,8000,5173): port_free(port)
    stage_marker("OWNED_LIVE_DEV_SERVICES")
    backend=vite=browser=None
    completed=False
    graceful=False
    browser_exit=False
    first_failure=None
    with (stage/"backend.log").open("xb") as be,(stage/"vite.log").open("xb") as ve,(stage/"browser.log").open("xb") as br:
        try:
            backend=subprocess.Popen([str(python),"-I","-B","-u","-c",
                "import runpy,sys;sys.path.insert(0,sys.argv[1]);runpy.run_module('backend.m1_live_dev',run_name='__main__')",str(source)],
                cwd=source,env=env,stdin=subprocess.PIPE,stdout=be,stderr=subprocess.STDOUT)
            url="http://127.0.0.1:8000/api/health";cap=env["PILOTODIN_DEV_CAPABILITY"]
            need(json.loads(await_health(backend,url,{"X-PilotODIN-Dev-Capability":cap}))["status"]=="ok","BACKEND_HEALTH")
            need(health(url,{})[0]==401 and health(url,{"X-PilotODIN-Dev-Capability":("a" if cap[0]!="a" else "b")*64})[0]==401,"BACKEND_AUTH_NEGATIVE")
            vite=subprocess.Popen([str(node),str(frontend/"scripts/m1-live-dev.mjs")],cwd=frontend,env=env,
                                  stdin=subprocess.PIPE,stdout=ve,stderr=subprocess.STDOUT)
            proxy="http://127.0.0.1:5173/api/health"
            need(json.loads(await_health(vite,proxy,{"X-PilotODIN-Dev-Request":"1","Origin":"http://127.0.0.1:5173"}))["status"]=="ok"
                 and health(proxy,{})[0]==403,"PROXY_AUTH")
            stage_marker("MANUAL_ISOLATED_BROWSER")
            require_unmanaged_browser(winreg)
            require_no_browser_process(system,stage,env)
            # No automation, remote debugging, sandbox bypass, policy changes or
            # default-profile launch. Fresh profile and a private download root.
            prefs={"download":{"default_directory":str(paths["exports"]),"prompt_for_download":True},
                   "profile":{"default_content_setting_values":{"automatic_downloads":2}}}
            write(paths["profile"]/"Default"/"Preferences",json.dumps(prefs).encode("utf-8"))
            disk_cache=stage/"browser-cache";disk_cache.mkdir();plain(disk_cache,True)
            browser_env={k:v for k,v in env.items() if not k.startswith("PILOTODIN_") and not k.startswith("VITE_PILOTODIN_")}
            browser=subprocess.Popen([str(edge),"--user-data-dir="+str(paths["profile"]),"--profile-directory=Default",
                "--disk-cache-dir="+str(disk_cache),"--no-first-run","--no-default-browser-check",
                "--proxy-server=http://127.0.0.1:9","--proxy-bypass-list=<-loopback>;127.0.0.1:5173","about:blank"],
                cwd=stage,env=browser_env,stdin=subprocess.DEVNULL,stdout=br,stderr=subprocess.STDOUT)
            print("PRIVATE_PROFILE_EXPECTED="+str(paths["profile"]/"Default"),flush=True)
            print("EDGE_VERSION_EXPECTED="+EDGE_BINDING["version"],flush=True)
            wait_owner("In this newly opened Edge only, inspect edge://version and edge://management. Confirm the pinned version, exact PRIVATE_PROFILE_EXPECTED and unmanaged status. Do not import or sign in. If Edge shows existing personal data or asks to import, stop; do not proceed. Stay offline. Type PROFILE_VERIFIED or stop.",
                       "PROFILE_VERIFIED",90,(backend,vite),browser)
            require_offline(system,stage,env)
            stage_marker("M1_VISIBLE_JOURNEY")
            print("Open http://127.0.0.1:5173 in that browser. Import only: "+str(paths["fixture"]),flush=True)
            print('Use objective: Deterministic: Investigate the median of "Sales" across "Region" groups.',flush=True)
            print("Expected: 6 rows, 4 columns, 2 missing, 0 duplicates, version 0; 3 verified steps; medians overall 300, Gauteng 150, Limpopo 10000 (1 usable), Mpumalanga 350.",flush=True)
            print("Save one evidence-linked revision 1; export HTML and PDF into "+str(paths["exports"]),flush=True)
            wait_owner("Reopen saved report and verify expected results and both export destinations. Close ONLY this browser, then type JOURNEY_OBSERVED. On any mismatch stop.",
                       "JOURNEY_OBSERVED",900,(backend,vite))
            browser_exit=browser.wait(timeout=15)==0
            need(browser_exit,"BROWSER_EXIT_NOT_CONFIRMED")
            require_offline(system,stage,env)
            completed=True
        except BaseException as exc:
            first_failure=exc
        finally:
            # On failure never close another browser, process or existing data.
            # If an owned process refuses to settle, exit releases the job handle.
            if browser is not None and browser.poll() is None:
                try: browser.terminate();browser.wait(timeout=10)
                except (OSError,subprocess.TimeoutExpired): pass
            vite_ok=stop_service(vite)
            backend_ok=stop_service(backend)
            graceful=vite_ok and backend_ok and browser_exit
    if first_failure is not None:
        print("M1_GRACEFUL_SETTLEMENT="+("YES" if graceful else "NOT_ESTABLISHED"),flush=True)
        try:
            idle = wait_job_idle()
        except Exception:
            idle = False
        print("M1_FAILURE_JOB_IDLE="+("YES" if idle else "NOT_ESTABLISHED"),flush=True)
        raise first_failure
    stage_marker("SETTLEMENT")
    need(completed and graceful,"OWNED_GRACEFUL_SETTLEMENT")
    receipt = safe_json(paths["settlement"], 4096)
    need(receipt.get("source_version") == 0 and receipt.get("source_unchanged") is True
         and receipt.get("successful_writes") == 4 and receipt.get("inference_attempts") == 0
         and receipt.get("revision") == 1 and re.fullmatch(r"[a-f0-9]{32}", receipt.get("report_id", ""))
         and re.fullmatch(r"[a-f0-9]{64}", receipt.get("content_sha256", ""))
         and set(receipt.get("exports", {})) == {"html", "pdf"}, "FIXTURE_SETTLEMENT")
    need(wait_job_idle(),"OWNED_DESCENDANTS_REMAIN")
    for port in (9,8000,5173): port_free(port)
    require_offline(system,stage,env)
    downloads={}
    items=list(paths["exports"].iterdir())
    need(len(items)==2,"DOWNLOAD_COUNT")
    for fmt in ("html","pdf"):
        matches=[p for p in items if p.suffix.lower()=="."+fmt]
        need(len(matches)==1,"DOWNLOAD_IDENTITY")
        expected = receipt["exports"][fmt]
        filename = f"pilotodin_report_{receipt['report_id'][:12]}_rev1.{fmt}"
        need(matches[0].name == expected.get("filename") == filename, "DOWNLOAD_REPORT_IDENTITY")
        data=read(matches[0],2*1024**2)
        need(bool(data) and (data.startswith(b"%PDF-") if fmt=="pdf" else b"<html" in data[:4096].lower()),"DOWNLOAD_FORMAT")
        downloads[fmt]={"bytes":len(data),"sha256":sha(data)}
        need(downloads[fmt] == {"bytes":expected.get("bytes"), "sha256":expected.get("sha256")}, "DOWNLOAD_HTTP_PARITY")
    need(read(paths["fixture"],len(RAW),len(RAW))==RAW,"FIXTURE_CHANGED")
    need(browser_identity(edge, EDGE_BINDING)==browser_identity_before,"BROWSER_IDENTITY_CHANGED")
    need(run((git,"rev-parse","HEAD"),ROOT,env_git,30).decode().strip()==head
         and not run((git,"status","--porcelain=v1","--untracked-files=all"),ROOT,env_git,30).strip(),"LOCAL_WORK_CHANGED")
    emit_result({"operation":run_id,"status":"SCOPED_OWNER_VISIBLE_WITNESS",
        "downloads":downloads,"source":PRODUCT,"source_version":0,"job_idle":True,
        "owner_profile_attestation":True,"report_revision":1,"report_content_sha256":receipt["content_sha256"],
        "successful_writes":4,"download_http_parity":True,"acceptance_credit":0})


if __name__=="__main__":
    try:
        main()
    except BaseException as exc:
        reason=str(exc)
        if not re.fullmatch(r"[A-Z0-9_-]{1,100}",reason):
            reason="SYSTEM_EXCEPTION_"+type(exc).__name__
        failure={"operation":BOUND_RUN_ID,"status":"STOP_NO_RETRY","stage":STAGE,"reason":reason,
            "errno":getattr(exc,"errno",None),"winerror":getattr(exc,"winerror",None),"acceptance_credit":0}
        try:
            emit_result(failure)
        except Exception:
            print(json.dumps(failure,separators=(",",":")),flush=True)
        raise SystemExit(1)
