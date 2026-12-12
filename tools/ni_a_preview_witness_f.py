"""One-use residual NI-A preview witness. No repeated CSP controls, automation, install, CI or promotion."""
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
OP="NI-A-PREVIEW-SYNTHETIC-20261206-F"
SCRIPT="tools/ni_a_preview_witness_f.py"
BRANCH="feature/live-dev-workspace-20261023"
CACHE_MANIFEST="e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a"
NODE_SHA="ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c"
PY_SHA="e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff"
JOB=None
FAILURE_LOG=None
BACKEND="import ipaddress, os, sys, threading\ndef guard(event,args):\n    host=None\n    if event in (\"socket.connect\",\"socket.sendto\"):\n        addr=args[1]\n        if not isinstance(addr,tuple) or not addr: raise RuntimeError(\"NI_SOCKET_ADDRESS_REFUSED\")\n        host=addr[0]\n    elif event in (\"socket.getaddrinfo\",\"socket.gethostbyname\",\"socket.gethostbyname_ex\",\"socket.gethostbyaddr\"):\n        host=args[0]\n    elif event in (\"subprocess.Popen\",\"os.system\",\"os.startfile\"):\n        raise RuntimeError(\"NI_CHILD_REFUSED\")\n    if host is not None:\n        try: ok=ipaddress.ip_address(host).is_loopback\n        except ValueError: ok=host==\"localhost\"\n        if not ok: raise RuntimeError(\"NI_NONLOOPBACK_REFUSED\")\nsys.addaudithook(guard)\nsys.path.insert(0,sys.argv[1])\nfrom backend import network_policy as policy, server_entry\nmode=os.environ[\"PILOTODIN_NETWORK_MODE\"]\nassert policy.SESSION_MODE==mode\n# Actual module capture, not monkeypatch of the mode variable.\nos.environ[\"PILOTODIN_NETWORK_MODE\"]=\"standard\" if mode==\"local-only\" else \"local-only\"\ntry: server_entry.owned_app()\nexcept server_entry.WorkspaceBoundaryError as e:\n    assert str(e)==\"Network mode changed before serving\"\nelse: raise RuntimeError(\"NI_CHANGED_MODE_ADMITTED\")\nfinally: os.environ[\"PILOTODIN_NETWORK_MODE\"]=mode\nassert policy.SESSION_MODE==mode\napp=server_entry.owned_app()\nfrom backend import ai_provider as ai, bundled_inference\ndef forbid(*a,**kw): raise AssertionError(\"NI_REAL_TRANSPORT_FORBIDDEN\")\nif mode==\"local-only\":\n    p=ai._CloudPermit({}, \"gemini\",(0,5,\"inert-fixture-key\"),forbid)\n    assert p() is False and p.current() is False\nai._call_provider=forbid\nai._call_ollama=forbid\nbundled_inference.generate=forbid\nimport uvicorn\nserver=uvicorn.Server(uvicorn.Config(app,host=\"127.0.0.1\",port=8000,proxy_headers=False,access_log=False,ws=\"none\",lifespan=\"on\"))\ndef stop():\n    sys.stdin.readline()\n    server.should_exit=True\nthreading.Thread(target=stop,daemon=True).start()\nprint(\"NI_MODE_CAPTURE_PASS \"+mode,flush=True)\nserver.run()\nassert server.started\nprint(\"NI_BACKEND_SETTLED \"+mode,flush=True)\n"
VITE="import {createServer} from './node_modules/vite/dist/node/index.js';\nimport process from 'node:process';\nif(process.env.PILOTODIN_NETWORK_MODE!=='local-only')throw Error('NI restricted mode required');\nconst server=await createServer({mode:'development'});\nawait server.listen();\nconsole.log('NI_VITE_READY');\nawait new Promise(resolve=>{process.stdin.once('data',resolve);process.stdin.once('end',resolve);process.stdin.resume()});\nawait server.close();process.stdin.pause();console.log('NI_VITE_SETTLED');\n"
HTML="<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"referrer\" content=\"no-referrer\"><title>NI-A final preview witness</title><style>body{font:16px system-ui;max-width:780px;margin:40px auto;padding:20px}button{font:inherit;padding:12px}p{line-height:1.6}</style></head><body><h1>NI-A final preview witness</h1><p id=\"status\">Checking the isolated local-only session...</p><p>Open DevTools (F12), select Network then WS. Keep DevTools open before selecting Open report. Do not expose the WebSocket query token in screenshots. Select the saved report and scroll inside its HTML preview to Saved chart visualization.</p><button id=\"open\" disabled>Open synthetic report</button><script type=\"module\" src=\"./probe.js\"></script></body></html>"
BROWSER_JS="import {report} from './config.js';\nconst status=document.getElementById('status'), open=document.getElementById('open');\nasync function main(){\n  if(Object.keys(localStorage).some(k=>k.startsWith('pilotodin-')))throw Error('Existing PilotODIN browser state. Stop in terminal; do not overwrite.');\n  if(!/^[a-f0-9]{32}$/.test(report.project))throw Error('Synthetic project identity');\n  const headers={'X-PilotODIN-Dev-Request':'1'};\n  async function get(path){\n    const r=await fetch(path,{headers,credentials:'omit',cache:'no-store'});\n    if(!r.ok)throw Error('Local API failed');\n    return r.json();\n  }\n  const health=await get('/api/health'), settings=await get('/api/ai/settings');\n  if(health.network_mode!=='local-only'||health.cloud_ai!==false||settings.network_mode!=='local-only'||settings.cloud_enabled!==false)throw Error('Restricted session mismatch');\n  status.textContent='Local-only session verified. Open DevTools Network WS, then click Open synthetic report.';\n  open.disabled=false;\n  open.onclick=()=>{\n    open.disabled=true;\n    localStorage.setItem('pilotodin-current',report.project);\n    localStorage.setItem('pilotodin-workspace-tabs-v1-'+report.project,JSON.stringify(['deliver']));\n    localStorage.setItem('pilotodin-workspace-active-v1-'+report.project,'deliver');\n    location.assign('/#/studio/deliver');\n  };\n}\nmain().catch(e=>{status.textContent='STOP: '+e.message;open.disabled=true});\n"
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


def memory_mib():
    class Memory(ctypes.Structure):
        _fields_=[("dwLength",wintypes.DWORD),("dwMemoryLoad",wintypes.DWORD)]+[(n,ctypes.c_uint64) for n in ("ullTotalPhys","ullAvailPhys","ullTotalPageFile","ullAvailPageFile","ullTotalVirtual","ullAvailVirtual","ullAvailExtendedVirtual")]
    m=Memory();m.dwLength=ctypes.sizeof(m)
    need(ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(m)),"MEMORY_QUERY")
    return m.ullAvailPhys//1048576

def chart_html_ok(html):
    return all(marker in html for marker in (
        b"Saved chart visualization",
        b'<figure class="verified-chart"><svg',
        b"Median of Revenue by Region",
        b"<title>East: 240</title>",
        b"<title>West: 150</title>",
    ))

def owner_done(children, seconds=600):
    # Direct console keyboard, independent of redirected Python source stdin.
    # No browser endpoint, timer-triggered finish or ambiguous stop button.
    import msvcrt
    line=""
    deadline=time.monotonic()+seconds
    print("\nAfter capturing BOTH screenshots and closing the private test window, return to this terminal, type DONE and press Enter. If a check failed, type STOP and press Enter. Do not type DONE unless you actually saw the chart and WS 101.",flush=True)
    while time.monotonic()<deadline:
        need(all(p.poll() is None for p in children),"OWNED_SERVICE_EXIT")
        if not msvcrt.kbhit():
            time.sleep(.1);continue
        key=msvcrt.getwch()
        if key in ("\x00","\xe0"):
            msvcrt.getwch();continue
        if key=="\x03":raise KeyboardInterrupt
        if key=="\b":
            if line:
                line=line[:-1];print("\b \b",end="",flush=True)
            continue
        if key in ("\r","\n"):
            print("",flush=True)
            if line.upper()=="DONE":return
            if line.upper()=="STOP":raise RuntimeError("OWNER_TERMINAL_STOP")
            line="";print("Type DONE or STOP, then Enter.",flush=True);continue
        if key.isascii() and key.isalpha() and len(line)<8:
            line+=key;print(key,end="",flush=True)
    raise RuntimeError("OWNER_CONFIRMATION_TIMEOUT")

def seed_report(api,auth):
    # Exactly one synthetic project, overview/compare artifact and immutable report.
    def call(path,body=None,expected=200):
        status,h,data=probe(api+path,auth,body)
        need(status==expected,"SEED_API_"+str(status))
        return json.loads(data)
    boundary="ni-fixture-boundary"
    csv=b"RecordID,Region,Revenue\n0001,West,120\n0002,East,240\n0003,West,180\n"
    payload=(("--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; filename=\"NI_Browser_Synthetic.csv\"\r\nContent-Type: text/csv\r\n\r\n").encode()+csv+("\r\n--"+boundary+"--\r\n").encode())
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(urllib.request.Request(api+"/projects",data=payload,headers={**auth,"Content-Type":"multipart/form-data; boundary="+boundary}),timeout=15) as res:
        need(res.status==201,"SEED_UPLOAD")
        pid=json.loads(res.read(65536))["id"]
    need(re.fullmatch(r"[a-f0-9]{32}",pid) is not None,"SEED_PROJECT_ID")
    inv=call("/projects/"+pid+"/investigations",{"objective":"Synthetic comparison for NI browser preview"},201)
    iid=inv["id"];need(re.fullmatch(r"[a-f0-9]{32}",iid) is not None,"SEED_INVESTIGATION_ID")
    completed=call("/investigations/"+iid+"/runs",{"operation":"compare","params":{"x":"Region","y":"Revenue"},"expected_version":inv["version"]})
    eid=completed["artifacts"][0]["id"]
    need(re.fullmatch(r"[a-f0-9]{32}",eid) is not None,"SEED_EVIDENCE_ID")
    title="NI Browser Synthetic Report"
    report=call("/projects/"+pid+"/reports",{"title":title,"narrative":"Synthetic preview marker: West and East; <safe> & evidence.","evidence_ids":[eid]},201)
    rid=report["id"];need(re.fullmatch(r"[a-f0-9]{32}",rid) is not None and report["revision"]==1,"SEED_REPORT")
    digest=report["content_sha256"];need(re.fullmatch(r"[a-f0-9]{64}",digest) is not None,"SEED_REPORT_DIGEST")
    status,h,html=probe(api+"/reports/"+rid+"/export/html?revision=1",auth)
    need(status==200 and title.encode() in html and digest.encode() in html and b"&lt;safe&gt;" in html,"SEED_HTML")
    need(chart_html_ok(html),"SEED_CHART_EXPECTED_VALUES")
    return {"project":pid,"id":rid,"title":title,"revision":1,"content_sha256":digest,"html_sha256":sha(html),"evidence":eid}

def main():
    global FAILURE_LOG
    head=sys.argv[1]
    need(os.name=="nt" and sys.version_info[:2]==(3,11) and struct.calcsize("P")==8,"WINDOWS_SCOPE")
    need(re.fullmatch(r"[a-f0-9]{40}",head),"HEAD_FORMAT")
    if memory_mib()<1536:
        print(json.dumps({"operation":OP,"status":"BOOTSTRAP_STOP","reason":"PRE_ADMISSION_MEMORY_LOW_ATTEMPT_NOT_STARTED"}))
        return 1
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
        receipt["stage"]="PREFLIGHT"
        attach_job()
        run((py,"-I","-B","-m","pip","check"),source,env,45)
        headroom=memory_mib();receipt["available_memory_mib"]=headroom
        need(headroom>=768,"MEMORY_HEADROOM")
        for port in (8000,5173,5189):port_free(port)
        witness=frontend/"ni-preview-witness";witness.mkdir()
        write(witness/"index.html",HTML.encode("ascii"))
        write(witness/"probe.js",BROWSER_JS.encode("ascii"))
        write(frontend/"ni-preview-server.mjs",VITE.encode("ascii"))
        cap=secrets.token_hex(32)
        origin="http://127.0.0.1:5173"
        api="http://127.0.0.1:8000/api"
        mode="local-only"
        child=dict(env,PILOTODIN_HOME=str(source/".pilotodin-dev-data"),PILOTODIN_SERVER_MODE="dev",PILOTODIN_DEV_PORT="8000",PILOTODIN_DEV_ORIGIN=origin,PILOTODIN_DEV_CAPABILITY=cap,PILOTODIN_DESKTOP_ALLOW_DEV="0",VITE_PILOTODIN_AUTH_DEV="1",PILOTODIN_NETWORK_MODE=mode)
        auth={"X-PilotODIN-Dev-Capability":cap}
        expected_csp="; ".join(("default-src 'none'","script-src 'self'","style-src 'self' 'unsafe-inline'","img-src 'self' data: blob:","font-src 'self'","connect-src 'self' ws://127.0.0.1:5173","frame-src 'self'","object-src 'none'","base-uri 'none'","form-action 'none'","frame-ancestors 'none'"))
        receipt["stage"]="PREVIEW_SETUP"
        need(memory_mib()>=768,"PHASE_MEMORY_HEADROOM")
        with (stage/"local-only-backend.log").open("xb") as bl,(stage/"local-only-vite.log").open("xb") as vl:
            try:
                backend=subprocess.Popen([str(py),"-I","-B","-u","-c",BACKEND,str(source)],cwd=source,env=child,stdin=subprocess.PIPE,stdout=bl,stderr=subprocess.STDOUT)
                status,h,data=await_probe(backend,api+"/health",auth)
                health=json.loads(data)
                need(health.get("network_mode")==mode and health.get("cloud_ai") is False,"BACKEND_MODE")
                report=seed_report(api,auth)
                receipt["synthetic_report"]=report
                receipt["checks"].append("EXPECTED_CHART_HTML")
                write(witness/"config.js",("export const report="+json.dumps({"project":report["project"]},ensure_ascii=True)+";\n").encode("ascii"))
                vite=subprocess.Popen([str(node),str(frontend/"ni-preview-server.mjs")],cwd=frontend,env=child,stdin=subprocess.PIPE,stdout=vl,stderr=subprocess.STDOUT)
                url=origin+"/ni-preview-witness/index.html"
                status,h,content=await_probe(vite,url,{})
                need(h.get("X-PilotODIN-Network-Mode")==mode and h.get("Content-Security-Policy")==expected_csp,"WITNESS_CSP_HEADER")
                need(cap.encode() not in content,"WITNESS_CAPABILITY_LEAK")
                receipt["checks"].append("LOCAL_ONLY_PAIR")
                receipt["stage"]="OWNER_PREVIEW"
                print("\nOpen a NEW ordinary private browser window only now. Keep ChatGPT open in your normal window. Open "+url,flush=True)
                print("Open F12 DevTools, Network, WS; then click Open synthetic report. In Deliver select NI Browser Synthetic Report, revision 1, Preview saved HTML. Scroll INSIDE the preview to Saved chart visualization. Expected bars: East 240 and West 150. Screenshot the actual chart and WS status 101 (crop out token/URL query). No edits or downloads. Close the private test window when done.",flush=True)
                owner_done((backend,vite))
                receipt["owner_confirmed_preview_and_ws"]=True
                receipt["stage"]="LIVE_INTEGRITY"
                status,h,data=probe(api+"/reports/"+report["id"]+"?revision=1",auth)
                need(status==200,"REPORT_REFETCH")
                current=json.loads(data)
                need(current["content_sha256"]==report["content_sha256"] and current["revision"]==1 and current["revisions"]==[1] and current["project_id"]==report["project"],"REPORT_REVISION_CHANGED")
                status,h,body=probe(api+"/reports/"+report["id"]+"/export/html?revision=1",auth)
                need(status==200 and sha(body)==report["html_sha256"] and chart_html_ok(body),"REPORT_HTML_CHANGED")
                receipt["report_bytes_preserved"]=True
                receipt["post_preview_html_sha256"]=sha(body)
                receipt["post_preview_snapshot_sha256"]=current["content_sha256"]
                receipt["checks"].append("LIVE_REPORT_INTEGRITY")
            finally:
                try: settle(vite)
                finally: settle(backend)
                vite=backend=None
        need(b"NI_MODE_CAPTURE_PASS local-only" in read(stage/"local-only-backend.log",2*1024**2),"MODE_CAPTURE_MARKER")
        need(b"NI_BACKEND_SETTLED local-only" in read(stage/"local-only-backend.log",2*1024**2),"BACKEND_SETTLEMENT_MARKER")
        need(b"NI_VITE_SETTLED" in read(stage/"local-only-vite.log",2*1024**2),"VITE_SETTLEMENT_MARKER")
        receipt["checks"].append("SERVICE_SHUTDOWN_MARKERS")
        receipt["stage"]="SETTLEMENT"
        deadline=time.monotonic()+10
        while not job_idle() and time.monotonic()<deadline: time.sleep(.2)
        need(job_idle(),"OWNED_DESCENDANTS_REMAIN")
        for port in (8000,5173,5189): port_free(port)
        need(g("rev-parse","HEAD")==head and not g("status","--porcelain","--untracked-files=normal"),"LOCAL_WORK_CHANGED")
        receipt["checks"].append("OWNED_DESCENDANTS_SETTLED")
        receipt.update(status="NI_PREVIEW_RESIDUAL_PASS_OWNER_SCREENSHOTS_PENDING",descendants_settled=True,browser_automation=False)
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
