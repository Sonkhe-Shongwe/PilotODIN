"""NI-A paired synthetic server verification. No browser, install, CI or promotion."""
import ctypes
from ctypes import wintypes
import hashlib
import importlib.metadata as md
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
import urllib.error

ROOT=Path.cwd()
PRODUCT="65b1893a920e9e4dd4db4bfea82aaa073606f326"
TREE="1ac3cd5f164a21a28b66c580b53a86914c569c4f"
OP="NI-A-PAIRED-SYNTHETIC-20261206-C"
SCRIPT="tools/ni_a_paired_synthetic_c.py"
BRANCH="feature/live-dev-workspace-20261023"
CACHE_MANIFEST="e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a"
NODE_SHA="ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c"
PY_SHA="e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff"
JOB=None
FAILURE_LOG=None
BACKEND="import ipaddress, os, sys, threading\ndef guard(event,args):\n    host=None\n    if event in (\"socket.connect\",\"socket.sendto\"):\n        addr=args[1]\n        if not isinstance(addr,tuple) or not addr: raise RuntimeError(\"NI_SOCKET_ADDRESS_REFUSED\")\n        host=addr[0]\n    elif event in (\"socket.getaddrinfo\",\"socket.gethostbyname\",\"socket.gethostbyname_ex\",\"socket.gethostbyaddr\"):\n        host=args[0]\n    elif event in (\"subprocess.Popen\",\"os.system\",\"os.startfile\"):\n        raise RuntimeError(\"NI_CHILD_REFUSED\")\n    if host is not None:\n        try: ok=ipaddress.ip_address(host).is_loopback\n        except ValueError: ok=host==\"localhost\"\n        if not ok: raise RuntimeError(\"NI_NONLOOPBACK_REFUSED\")\nsys.addaudithook(guard)\nsys.path.insert(0,sys.argv[1])\nfrom backend import network_policy as policy, server_entry\nmode=os.environ[\"PILOTODIN_NETWORK_MODE\"]\nassert policy.SESSION_MODE==mode\n# Actual module capture, not monkeypatch of the mode variable.\nos.environ[\"PILOTODIN_NETWORK_MODE\"]=\"standard\" if mode==\"local-only\" else \"local-only\"\ntry: server_entry.owned_app()\nexcept server_entry.WorkspaceBoundaryError as e:\n    assert str(e)==\"Network mode changed before serving\"\nelse: raise RuntimeError(\"NI_CHANGED_MODE_ADMITTED\")\nfinally: os.environ[\"PILOTODIN_NETWORK_MODE\"]=mode\nassert policy.SESSION_MODE==mode\napp=server_entry.owned_app()\nfrom backend import ai_provider as ai, bundled_inference\ndef forbid(*a,**kw): raise AssertionError(\"NI_REAL_TRANSPORT_FORBIDDEN\")\nif mode==\"local-only\":\n    p=ai._CloudPermit({}, \"gemini\",(0,5,\"inert-fixture-key\"),forbid)\n    assert p() is False and p.current() is False\nai._call_provider=forbid\nai._call_ollama=forbid\nbundled_inference.generate=forbid\nimport uvicorn\nserver=uvicorn.Server(uvicorn.Config(app,host=\"127.0.0.1\",port=8000,proxy_headers=False,access_log=False,ws=\"none\",lifespan=\"on\"))\ndef stop():\n    sys.stdin.readline()\n    server.should_exit=True\nthreading.Thread(target=stop,daemon=True).start()\nprint(\"NI_MODE_CAPTURE_PASS \"+mode,flush=True)\nserver.run()\nassert server.started\nprint(\"NI_BACKEND_SETTLED \"+mode,flush=True)\n"
VITE="import {createServer} from './node_modules/vite/dist/node/index.js';\nimport process from 'node:process';\nconst invalid=process.argv.includes('--expect-invalid');\nlet server;\ntry {\n  server=await createServer({mode:process.argv.includes('--intercepted')?'intercepted-fixture':'development'});\n} catch(err) {\n  if(invalid && String(err).includes('Invalid paired Live Dev network mode')){\n    console.log('NI_INVALID_VITE_REFUSED');process.exit(0);\n  }\n  throw err;\n}\nif(invalid){await server.close();throw Error('NI_INVALID_VITE_ADMITTED')}\nawait server.listen();\nconsole.log('NI_VITE_READY');\nawait new Promise(resolve=>{process.stdin.once('data',resolve);process.stdin.once('end',resolve);process.stdin.resume()});\nawait server.close();\nprocess.stdin.pause();\nconsole.log('NI_VITE_SETTLED');\n"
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
    if cp.returncode!=0:
        if FAILURE_LOG is not None and not FAILURE_LOG.exists():
            write(FAILURE_LOG,("exit="+str(cp.returncode)+"\n").encode()+cp.stderr[-16000:]+b"\n"+cp.stdout[-16000:])
        raise RuntimeError("CHILD_EXIT_"+str(cp.returncode).replace("-","NEG_"))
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


def materialise(git,stage,env):
    need(run((git,"rev-parse",PRODUCT+"^{tree}"),ROOT,env,30).decode().strip()==TREE,"PRODUCT_TREE")
    lines=run((git,"ls-tree","-r","-z","--full-tree",PRODUCT,"--","backend","frontend","tools/live_dev.py"),ROOT,env,30).split(b"\0")
    need(lines[-1]==b"","PRODUCT_BLOB_COUNT")
    entries=[]
    seen=set()
    for line in lines[:-1]:
        meta,name=line.split(b"\t",1)
        mode,typ,oid=meta.decode("ascii").split()
        name=name.decode("utf-8")
        if name.startswith("frontend/src-tauri/"): continue
        parts(name)
        need(mode in ("100644","100755") and typ=="blob" and re.fullmatch(r"[0-9a-f]{40}",oid) and name.casefold() not in seen,"PRODUCT_MEMBER")
        seen.add(name.casefold());entries.append((name,oid))
    need(len(entries)==343,"PRODUCT_BLOB_COUNT")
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
    need(pos==len(raw) and total==3188127,"RAW_TRANSPORT_SETTLEMENT")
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



def probe(url,headers=None,body=None,method=None):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    if body is not None:
        headers={**(headers or {}),"Content-Type":"application/json"}
        body=json.dumps(body).encode()
    try:
        with opener.open(urllib.request.Request(url,data=body,headers=headers or {},method=method),timeout=3) as res:
            data=res.read(2*1024*1024+1)
            need(len(data)<=2*1024*1024,"HTTP_BODY_BOUND")
            return res.status,res.headers,data
    except urllib.error.HTTPError as e:
        with e: return e.code,e.headers,e.read(4096)
    except OSError:
        return 0,{},b""

def await_probe(proc,url,headers):
    until=time.monotonic()+60
    while time.monotonic()<until:
        need(proc.poll() is None,"OWNED_SERVICE_EXIT")
        result=probe(url,headers)
        if result[0]==200: return result
        time.sleep(.25)
    raise RuntimeError("OWNED_SERVICE_TIMEOUT")

def settle(proc):
    if proc is None: return
    if proc.poll() is None:
        proc.stdin.write(b"STOP\n")
        proc.stdin.flush()
        proc.stdin.close()
        proc.wait(timeout=20)
    need(proc.returncode==0,"OWNED_SERVICE_STOP_FAILED")

def canon(name):
    return re.sub(r"[-_.]+","-",name).lower()

def tap_summary(output):
    fields={}
    for name in ('tests','pass','fail','cancelled','skipped','todo'):
        values=re.findall(rb'(?m)^# '+name.encode('ascii')+rb' ([0-9]+)\r?$',output)
        if len(values)!=1: raise RuntimeError('NODE_TAP_SUMMARY_FORMAT')
        fields[name]=int(values[0])
    if not (fields['tests']>0 and fields['pass']==fields['tests'] and all(fields[key]==0 for key in ('fail','cancelled','skipped','todo'))):
        raise RuntimeError('NODE_TAP_NOT_ALL_PASS')
    return fields

def run_node_suite(node,frontend,env,stage,filename,receipt):
    receipt['active_node_suite']=filename
    result={'suite':filename,'reporter':'tap'}
    receipt.setdefault('node_suites',[]).append(result)
    args=[str(node),'--test','--test-reporter=tap','tests/'+filename]
    try:
        cp=subprocess.run(args,cwd=frontend,env=env,capture_output=True,timeout=90,check=False)
    except subprocess.TimeoutExpired as exc:
        write(stage/(filename+'.stdout.log'),exc.stdout or b'')
        write(stage/(filename+'.stderr.log'),exc.stderr or b'')
        result['status']='TIMEOUT'
        raise
    write(stage/(filename+'.stdout.log'),cp.stdout)
    write(stage/(filename+'.stderr.log'),cp.stderr)
    result['exit']=cp.returncode
    result['stdout_bytes']=len(cp.stdout)
    result['stderr_bytes']=len(cp.stderr)
    result['stdout_sha256']=sha(cp.stdout)
    result['status']='UNVERIFIED'
    need(cp.returncode==0,'NODE_TEST_NATIVE_EXIT')
    result.update(tap_summary(cp.stdout))
    if filename=='ni-local-only-policy.test.mjs':
        need(result['tests']==9,'NI_POLICY_TEST_COUNT')
    result['status']='PASS'
    receipt.pop('active_node_suite',None)

def main():
    global FAILURE_LOG
    head=sys.argv[1]
    need(os.name=="nt" and sys.version_info[:2]==(3,11) and struct.calcsize("P")==8,"WINDOWS_SCOPE")
    need(re.fullmatch(r"[a-f0-9]{40}",head),"HEAD_FORMAT")
    stage=Path(os.environ["TEMP"])/("PilotODIN-"+OP)
    plain(stage.parent,True)
    stage.mkdir() # exclusive attempt marker; never replay
    FAILURE_LOG=stage/"command-failure.log"
    receipt={"operation":OP,"head":head,"candidate":PRODUCT,"status":"STOP","stage":"IDENTITY","acceptance_credit":0,"checks":[]}
    backend=vite=None
    code=1
    try:
        git=shutil.which("git.exe");need(bool(git),"GIT_REQUIRED")
        env_git=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")
        def g(*args):
            return run((git,*args),ROOT,env_git,90).decode().strip()
        need(Path(g("rev-parse","--show-toplevel")).resolve()==ROOT.resolve(),"REPO_ROOT")
        need(g("remote","get-url","origin").lower().removesuffix(".git") in ("https://github.com/sonkhe-shongwe/pilotodin","git@github.com:sonkhe-shongwe/pilotodin","ssh://git@github.com/sonkhe-shongwe/pilotodin"),"ORIGIN")
        need(g("branch","--show-current")==BRANCH and g("rev-parse","HEAD")==head and not g("status","--porcelain","--untracked-files=normal"),"LOCAL_IDENTITY")
        need(g("ls-remote","--exit-code","origin","refs/heads/"+BRANCH).split()==[head,"refs/heads/"+BRANCH],"REMOTE_HEAD")
        op=json.loads(g("show",head+":CONTINUATION_STATE.json"))["operation"]
        bound=op["owner_local_verification"]
        need(op["id"]==OP and op["state"]=="ISSUED" and bound["candidate"]==PRODUCT and bound["tree"]==TREE and bound["script"]["path"]==SCRIPT and g("rev-parse",head+":"+SCRIPT)==bound["script"]["blob_sha"],"BINDING")
        py=Path(os.environ["LOCALAPPDATA"])/"PilotODIN-C5"/"venv"/"Scripts"/"python.exe"
        need(Path(sys.executable).resolve()==py.resolve() and Path(sys.prefix).resolve()==py.parent.parent.resolve(),"PYTHON_IDENTITY")
        need(sha(read(py,257024,257024))==PY_SHA,"PYTHON_DRIFT")
        node_path=shutil.which("node.exe");need(bool(node_path),"NODE_MISSING")
        node=Path(node_path)
        need(sha(read(node,93882184,93882184))==NODE_SHA,"NODE_DRIFT")
        receipt["stage"]="SOURCE"
        g("fetch","--no-tags","--no-write-fetch-head","origin",PRODUCT)
        source=materialise(git,stage,env_git)
        receipt.update(source_files_verified=343,source_expected_bytes=3188127)
        receipt["stage"]="CACHE"
        stage_graph(Path(os.environ["TEMP"])/"PilotODIN-IPD-2-Cache-Preparation-20261205",source)
        receipt.update(cache_manifest_sha256=CACHE_MANIFEST,cache_files_verified=4334,cache_bytes_verified=122453052)
        lock=read(source/"backend/locks/windows-x64-cp311-source-test.txt",1024**2)
        need(blob(lock)=="92303177614bf0fa659c51814298e293c4a9edf9","LOCK_IDENTITY")
        locked={}
        for row in lock.decode().splitlines():
            if not row.strip() or row.startswith(("#","--")): continue
            m=re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==(\S+)\s+--hash=sha256:",row)
            need(m is not None,"LOCK_FORMAT");locked[canon(m[1])]=m[2]
        actual={}
        for dist in md.distributions():
            name=canon(dist.metadata["Name"]);need(name not in actual,"DUPLICATE_DIST");actual[name]=dist.version
        need(len(locked)==49 and all(actual.get(k)==v for k,v in locked.items()) and not(set(actual)-set(locked)-{"pip","setuptools","wheel"}),"PYTHON_LOCK")
        receipt["lock_matches"]=49
        env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","PATH","COMSPEC","PATHEXT","NUMBER_OF_PROCESSORS","PROCESSOR_ARCHITECTURE","PROCESSOR_IDENTIFIER","OS"}}
        for key,leaf in (("TEMP","tmp"),("TMP","tmp"),("LOCALAPPDATA","local"),("APPDATA","roaming"),("USERPROFILE","profile"),("HOME","profile")):
            folder=stage/leaf;folder.mkdir(exist_ok=True);env[key]=str(folder)
        env.update(PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",NPM_CONFIG_OFFLINE="true",NPM_CONFIG_AUDIT="false",PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1",NO_PROXY="127.0.0.1,localhost")
        frontend=source/"frontend"
        receipt["stage"]="STATIC"
        attach_job()
        run((py,"-I","-B","-m","pip","check"),source,env,45)
        run((node,frontend/"node_modules/typescript/bin/tsc","--noEmit"),frontend,env,120)
        receipt["checks"].append("TYPESCRIPT")
        receipt["stage"]="STATIC_NODE"
        version=run((node,"--version"),frontend,env,15).decode("ascii").strip()
        need(re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+",version) is not None,"NODE_VERSION_FORMAT")
        receipt["node_version"]=version
        for filename in ("ni-local-only-policy.test.mjs","desktop-ai-boundaries.test.cjs","p2-saved-report-html-preview.test.cjs"):
            run_node_suite(node,frontend,env,stage,filename,receipt)
        receipt["checks"].append("FRONTEND_STATIC_REGRESSIONS")
        write(frontend/"ni-synthetic-server.mjs",VITE.encode("ascii"))
        api="http://127.0.0.1:8000/api/health"
        origin="http://127.0.0.1:5173"
        cap=secrets.token_hex(32)
        pair=dict(env,PILOTODIN_HOME=str(source/".pilotodin-dev-data"),PILOTODIN_SERVER_MODE="dev",PILOTODIN_DEV_PORT="8000",PILOTODIN_DEV_ORIGIN=origin,PILOTODIN_DEV_CAPABILITY=cap,PILOTODIN_DESKTOP_ALLOW_DEV="0",VITE_PILOTODIN_AUTH_DEV="1")
        auth={"X-PilotODIN-Dev-Capability":cap}
        proxy={"X-PilotODIN-Dev-Request":"1","Origin":origin}
        expected_csp="; ".join(("default-src 'none'","script-src 'self'","style-src 'self' 'unsafe-inline'","img-src 'self' data: blob:","font-src 'self'","connect-src 'self' ws://127.0.0.1:5173","frame-src 'self'","object-src 'none'","base-uri 'none'","form-action 'none'","frame-ancestors 'none'"))
        receipt["stage"]="INVALID_MODE"
        for port in (8000,5173,5187): port_free(port)
        invalid=run((node,frontend/"ni-synthetic-server.mjs","--expect-invalid"),frontend,dict(pair,PILOTODIN_NETWORK_MODE="invalid"),30)
        need(b"NI_INVALID_VITE_REFUSED" in invalid,"INVALID_VITE_NOT_REFUSED")
        receipt["checks"].append("INVALID_VITE_REFUSED")
        receipt["stage"]="PAIRED_HTTP"
        for mode in ("standard","local-only"):
            for port in (8000,5173): port_free(port)
            child=dict(pair,PILOTODIN_NETWORK_MODE=mode)
            with (stage/(mode+"-backend.log")).open("xb") as bl,(stage/(mode+"-vite.log")).open("xb") as vl:
                try:
                    backend=subprocess.Popen([str(py),"-I","-B","-u","-c",BACKEND,str(source)],cwd=source,env=child,stdin=subprocess.PIPE,stdout=bl,stderr=subprocess.STDOUT)
                    status,h,body=await_probe(backend,api,auth)
                    data=json.loads(body)
                    need(data.get("network_mode")==mode,"BACKEND_MODE")
                    need(probe(api)[0]==401,"BACKEND_UNAUTHENTICATED")
                    vite=subprocess.Popen([str(node),str(frontend/"ni-synthetic-server.mjs")],cwd=frontend,env=child,stdin=subprocess.PIPE,stdout=vl,stderr=subprocess.STDOUT)
                    status,h,html=await_probe(vite,origin+"/",{})
                    need(h.get("X-PilotODIN-Network-Mode")==mode,"FRONTEND_MODE")
                    need((h.get("Content-Security-Policy")==expected_csp) if mode=="local-only" else not h.get("Content-Security-Policy"),"CSP_HEADER")
                    need(b"/src/main.tsx" in html and cap.encode() not in html,"HTML_BOUNDARY")
                    status,h,body=probe(origin+"/api/health",proxy)
                    need(status==200 and json.loads(body).get("network_mode")==mode,"PROXY_MODE")
                    need(probe(origin+"/api/health")[0]==403,"PROXY_UNAUTHENTICATED")
                    need(probe(origin+"/api/health",{**proxy,"Origin":"https://invalid.example"})[0]==403,"PROXY_BAD_ORIGIN")
                    need(probe(origin+"/api/health",{**proxy,"X-PilotODIN-Dev-Capability":"a"*64})[0]==403,"PROXY_INJECTED_CAPABILITY")
                    for asset in ("/@vite/client","/src/main.tsx"):
                        status,h,body=probe(origin+asset)
                        need(status==200 and len(body)>0 and cap.encode() not in body,"LOCAL_ASSET")
                    # Execute the exact candidate launcher readiness functions against real endpoints, including mismatched mode.
                    import runpy
                    launch=runpy.run_path(str(source/"tools/live_dev.py"))
                    healthy=launch["is_healthy"]
                    other="standard" if mode=="local-only" else "local-only"
                    need(healthy(api,cap,mode) and healthy(origin+"/",network_mode=mode) and not healthy(api,cap,other) and not healthy(origin+"/",network_mode=other),"REAL_READINESS_MISMATCH")
                    if mode=="local-only":
                        need(data.get("cloud_ai") is False,"CLOUD_STATUS")
                        status,h,body=probe(origin+"/api/ai/settings",proxy)
                        need(status==200 and json.loads(body)["network_mode"]=="local-only" and json.loads(body)["cloud_enabled"] is False,"SETTINGS_STATUS")
                        for provider in ("gemini","groq","openrouter"):
                            status,h,body=probe(origin+"/api/ai/test/"+provider,proxy,{"cloud_intent":True})
                            need(status==200 and json.loads(body)["status"]=="policy_blocked","PROVIDER_POLICY")
                    receipt["checks"].append("REAL_"+mode.upper().replace("-","_")+"_PAIR")
                finally:
                    try: settle(vite)
                    finally: settle(backend)
                    vite=backend=None
            need(("NI_MODE_CAPTURE_PASS "+mode).encode() in read(stage/(mode+"-backend.log"),2*1024**2),"MODE_CAPTURE_MARKER")
            need(("NI_BACKEND_SETTLED "+mode).encode() in read(stage/(mode+"-backend.log"),2*1024**2),"BACKEND_SETTLEMENT_MARKER")
            need(b"NI_VITE_SETTLED" in read(stage/(mode+"-vite.log"),2*1024**2),"VITE_SETTLEMENT_MARKER")
        receipt["stage"]="INTERCEPTED_FIXTURE"
        with (stage/"intercepted-vite.log").open("xb") as vl:
            try:
                vite=subprocess.Popen([str(node),str(frontend/"ni-synthetic-server.mjs"),"--intercepted"],cwd=frontend,env=env,stdin=subprocess.PIPE,stdout=vl,stderr=subprocess.STDOUT)
                status,h,body=await_probe(vite,"http://127.0.0.1:5187/",{})
                need(not h.get("X-PilotODIN-Network-Mode") and not h.get("Content-Security-Policy") and probe("http://127.0.0.1:5187/api/health")[0]==403,"INTERCEPTED_POLICY")
                receipt["checks"].append("INTERCEPTED_FIXTURE")
            finally: settle(vite);vite=None
        receipt["stage"]="SETTLEMENT"
        deadline=time.monotonic()+10
        while not job_idle() and time.monotonic()<deadline: time.sleep(.2)
        need(job_idle(),"OWNED_DESCENDANTS_REMAIN")
        for port in (8000,5173,5187): port_free(port)
        need(g("rev-parse","HEAD")==head and not g("status","--porcelain","--untracked-files=normal"),"LOCAL_WORK_CHANGED")
        receipt.update(status="NI_PAIRED_SYNTHETIC_PASS",descendants_settled=True,browser_launched=False)
        code=0
    except (subprocess.TimeoutExpired,KeyboardInterrupt):
        receipt.update(status="UNKNOWN",reason="TIMEOUT_OR_INTERRUPTION_NO_REPLAY")
    except BaseException as exc:
        reason=str(exc)
        receipt["reason"]=reason if re.fullmatch(r"[A-Z0-9_]{1,100}",reason) else type(exc).__name__
    finally:
        # Job kill-on-close protects only owned descendants on abnormal termination;
        # absence of normal settlement is not recorded as a pass.
        (stage/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
        print(json.dumps(receipt,separators=(",",":")),flush=True)
    return code

if __name__=="__main__":
    raise SystemExit(main())
