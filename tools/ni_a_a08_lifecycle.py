"""A08 QA-only ordinary launcher observation. No forced cleanup."""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request

OP="NI-A-A08-CONNECTED-20261207"
PRODUCT="500c197559dd8caceb278ac6250e085ba55c2113"
BRANCH="feature/live-dev-workspace-20261023"
SCRIPT="tools/ni_a_a08_lifecycle.py"
OLD="tools/ni_a_a07_connected.py"
OLD_PIN="b6d39c893fc0c8edd3b20dcf862f8a591fa22708"
PHASES=("conflict","local-only","standard")
PORTS={8000,5173}
CSP="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self' ws://127.0.0.1:5173; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
U=C.c_uint32

def need(ok,reason):
    if not ok: raise ValueError(reason)

def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def put(path,value):
    with path.open("x",encoding="utf-8") as f: json.dump(value,f,indent=2)

def reason(exc):
    return str(exc) if isinstance(exc,ValueError) and re.fullmatch(r"[A-Z0-9_]+",str(exc)) else type(exc).__name__

def parse_table(raw,family,ports):
    need(family in (2,23) and len(raw)>=4,"TCP_TABLE_FORMAT")
    n=struct.unpack_from("<I",raw)[0]; width=24 if family==2 else 56
    need(n<=100000 and 4+n*width<=len(raw),"TCP_TABLE_BOUND")
    result=[]
    for i in range(n):
        o=4+i*width
        state,port,pid=(struct.unpack_from("<I",raw,o+j)[0] for j in ((0,8,20) if family==2 else (48,20,52)))
        port=socket.ntohs(port&65535)
        if port in ports:
            need(state==2 and pid>0,"TCP_LISTENER_FORMAT")
            address=raw[o+4:o+8] if family==2 else raw[o:o+16]
            result.append((family,port,address,pid))
    return sorted(result)

def listener_shape(rows,ports):
    need(len(rows)==len(ports) and {r[1] for r in rows}==ports and
         all(r[0]==2 and r[2]==b"\x7f\0\0\1" and r[3]>0 for r in rows),"LISTENER_ADDRESS_OR_COUNT")

def negative_ok(exitcode,output):
    return exitcode==1 and "Inherited network mode conflicts with explicit launcher selection" in output and not any(x in output for x in ("READY:","[1/5]","[4/5]","Owned console PID"))

def ready_ok(mode,exitcode,output):
    label="Application local-only mode (OS isolation not verified)" if mode=="local-only" else "Standard"
    return exitcode==0 and "READY: http://127.0.0.1:5173/" in output and "Network mode: "+label in output and "Python analytics: ready after" in output and "Vite UI: ready after" in output

def mode_ok(mode,header,csp,health):
    return header==mode and health.get("status")=="ok" and health.get("network_mode")==mode and (csp==CSP and health.get("cloud_ai") is False if mode=="local-only" else csp is None)

def manifest(s):
    # Only digest/count exported, never original row contents, names or raw per-file hashes.
    value=[s["schema"],sorted((k,sorted(v.items())) for k,v in s["counts"].items()),sorted(s["files"].items()),sorted(s["dirs"])]
    raw=json.dumps(value,ensure_ascii=True,separators=(",",":")).encode("ascii")
    return {"sha256":hashlib.sha256(raw).hexdigest(),"rows":s["rows"],"files":len(s["files"]),"directories":len(s["dirs"])}

def same(before,after):
    need(before==after,"WORKSPACE_PRESERVATION_MISMATCH")

class Accounting(C.Structure):
    _fields_=[(n,C.c_int64) for n in ("user","kernel","period_user","period_kernel")]+[(n,U) for n in ("faults","total","active","limit_terminated")]

class Basic(C.Structure):
    _fields_=[("process_time",C.c_int64),("job_time",C.c_int64),("flags",U),("min_ws",C.c_size_t),("max_ws",C.c_size_t),("active_limit",U),("affinity",C.c_size_t),("priority",U),("scheduling",U)]

class Win:
    def __init__(self):
        self.k=C.WinDLL("kernel32",use_last_error=True)
        self.ip=C.WinDLL("iphlpapi",use_last_error=True)
        H=C.c_void_p
        for name,args,res in [
            ("CreateJobObjectW",[H,C.c_wchar_p],H),("AssignProcessToJobObject",[H,H],C.c_int),
            ("GetCurrentProcess",[],H),("GetHandleInformation",[H,C.POINTER(U)],C.c_int),
            ("QueryInformationJobObject",[H,C.c_int,H,U,C.POINTER(U)],C.c_int),
            ("IsProcessInJob",[H,H,C.POINTER(C.c_int)],C.c_int),("OpenProcess",[U,C.c_int,U],H),
            ("WaitForSingleObject",[H,U],U),("CloseHandle",[H],C.c_int),
            ("GlobalMemoryStatusEx",[H],C.c_int)]:
            fn=getattr(self.k,name);fn.argtypes=args;fn.restype=res
        self.ip.GetExtendedTcpTable.argtypes=[H,C.POINTER(U),C.c_int,U,C.c_int,U]
        self.ip.GetExtendedTcpTable.restype=U
    def listeners(self,ports=PORTS):
        rows=[]
        for family in (2,23):
            n=U()
            r=self.ip.GetExtendedTcpTable(None,C.byref(n),0,family,3,0)
            need(r==122,"TCP_TABLE_SIZE")
            for _ in range(3):
                need(4<=n.value<=8*1024**2,"TCP_TABLE_SIZE_BOUND")
                buf=C.create_string_buffer(n.value)
                r=self.ip.GetExtendedTcpTable(buf,C.byref(n),0,family,3,0)
                if r==0:
                    rows.extend(parse_table(buf.raw,family,ports));break
                need(r==122,"TCP_TABLE_QUERY")
            else: raise ValueError("TCP_TABLE_UNSTABLE")
        return sorted(rows)
    def free(self):
        need(not self.listeners(),"PORT_LISTENER_PRESENT")
        for port in PORTS:
            with socket.socket() as s:
                s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
                try: s.bind(("127.0.0.1",port))
                except OSError: raise ValueError("PORT_BIND_UNAVAILABLE")
    def memory(self):
        class Mem(C.Structure):
            _fields_=[("length",U),("load",U)]+[(n,C.c_uint64) for n in ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
        m=Mem();m.length=C.sizeof(m)
        need(self.k.GlobalMemoryStatusEx(C.byref(m)),"MEMORY_QUERY")
        need(m.available>=768*1024**2,"MEMORY_FLOOR")
        return m.available//1024**2

class Job:
    def __init__(self,win):
        self.w=win;self.k=win.k
        self.h=self.k.CreateJobObjectW(None,None)
        need(self.h,"JOB_CREATE")
        try:
            flags=U();need(self.k.GetHandleInformation(self.h,C.byref(flags)) and not flags.value&1,"JOB_HANDLE_INHERIT")
            limits=Basic();need(self.k.QueryInformationJobObject(self.h,2,C.byref(limits),C.sizeof(limits),None) and limits.flags==0,"JOB_LIMITS_NOT_EMPTY")
            need(self.k.AssignProcessToJobObject(self.h,self.k.GetCurrentProcess()),"JOB_ASSIGN_SELF")
            need(self.member(self.k.GetCurrentProcess()) and self.account()["active"]==1,"JOB_INITIAL_ACCOUNTING")
        except BaseException:
            self.close();raise
    def member(self,h):
        result=C.c_int()
        need(self.k.IsProcessInJob(h,self.h,C.byref(result)),"JOB_MEMBERSHIP_QUERY")
        return bool(result.value)
    def account(self):
        a=Accounting()
        need(self.k.QueryInformationJobObject(self.h,1,C.byref(a),C.sizeof(a),None),"JOB_ACCOUNTING")
        need(a.active>=1 and a.total>=a.active and a.limit_terminated==0,"JOB_ACCOUNTING_INVALID")
        return {"active":a.active,"total":a.total,"limit_terminated":a.limit_terminated}
    def own_listeners(self,ports):
        rows=self.w.listeners(ports);listener_shape(rows,ports)
        handles=[]
        try:
            for pid in {r[3] for r in rows}:
                h=self.k.OpenProcess(0x101000,0,pid)
                need(h,"LISTENER_HANDLE");handles.append(h)
                need(self.k.WaitForSingleObject(h,0)==258 and self.member(h),"LISTENER_NOT_OWNED")
            need(self.w.listeners(ports)==rows and all(self.k.WaitForSingleObject(h,0)==258 and self.member(h) for h in handles),"LISTENER_IDENTITY_CHANGED")
        finally:
            for h in handles: self.k.CloseHandle(h)
        return len(rows)
    def idle(self,seconds=60):
        deadline=time.monotonic()+seconds
        while True:
            a=self.account()
            if a["active"]==1:return a
            need(time.monotonic()<deadline,"OWNED_DESCENDANTS_REMAIN")
            time.sleep(.25)
    def close(self):
        if self.h:
            # No kill-on-close, no termination API, no forced process exit.
            self.k.CloseHandle(self.h);self.h=None

class Capture:
    def __init__(self,argv,root,env,log):
        self.file=log.open("xb");self.data=bytearray();self.overflow=False;self.error=False;self.lock=threading.Lock()
        try:self.p=subprocess.Popen(argv,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        except BaseException:self.file.close();raise
        self.thread=threading.Thread(target=self.drain,daemon=True);self.thread.start()
    def drain(self):
        try:
            while True:
                b=self.p.stdout.read1(4096)
                if not b:break
                with self.lock:
                    take=b[:max(0,65536-len(self.data))]
                    self.data.extend(take);self.file.write(take);self.file.flush()
                    if len(take)!=len(b):self.overflow=True
        except BaseException:self.error=True
        finally:self.file.close()
    def text(self):
        with self.lock:
            need(not self.overflow and not self.error,"LAUNCH_LOG_BOUND_OR_ERROR")
            return self.data.decode("utf-8",errors="replace")
    def finish(self):
        self.thread.join(5);need(not self.thread.is_alive(),"LAUNCH_LOG_UNSETTLED")
        return self.text()

def answer(prompt,expected,seconds):
    import msvcrt
    print(prompt,flush=True);end=time.monotonic()+seconds;chars=[]
    while time.monotonic()<end:
        if not msvcrt.kbhit():time.sleep(.1);continue
        ch=msvcrt.getwch()
        if ch in ("\r","\n"):
            print();need("".join(chars).strip()==expected,"OWNER_STOP");return
        if ch=="\x03":raise KeyboardInterrupt
        if ch=="\b":
            if chars:chars.pop();print("\b \b",end="",flush=True)
        elif ch in ("\x00","\xe0"):
            msvcrt.getwch()
        elif ch.isascii() and ch.isprintable() and len(chars)<16:
            chars.append(ch);print(ch,end="",flush=True)
    raise ValueError("OWNER_RESPONSE_TIMEOUT")

def health(mode):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    base="http://127.0.0.1:5173"
    with op.open(base+"/",timeout=5) as r:
        need(r.status==200,"FRONTDOOR_HTTP");header=r.headers.get("X-PilotODIN-Network-Mode");csp=r.headers.get("Content-Security-Policy")
    with op.open(urllib.request.Request(base+"/api/health",headers={"X-PilotODIN-Dev-Request":"1","Origin":base}),timeout=5) as r:
        need(r.status==200,"HEALTH_HTTP");raw=r.read(4097);need(len(raw)<=4096,"HEALTH_BOUND")
    need(mode_ok(mode,header,csp,json.loads(raw)),"NETWORK_POLICY_MISMATCH")

def control(job,root,env,folder):
    # Harmless finite child and grandchild, loopback ephemeral listener; no product import.
    source="import socket,subprocess,sys,time; s=socket.socket(); s.bind(('127.0.0.1',0)); s.listen(); p=subprocess.Popen([sys.executable,'-I','-B','-c','import time;time.sleep(8)']); print(s.getsockname()[1],flush=True); p.wait(timeout=15); s.close()"
    c=Capture([sys.executable,"-I","-B","-c",source],root,env,folder/"control.log")
    deadline=time.monotonic()+6
    while time.monotonic()<deadline:
        txt=c.text().strip()
        if re.fullmatch(r"[0-9]{1,5}",txt):break
        time.sleep(.1)
    else:raise ValueError("CONTROL_NOT_READY")
    port=int(txt);need(1<=port<=65535 and port not in PORTS,"CONTROL_PORT")
    need(job.own_listeners({port})==1 and job.account()["active"]>=3,"CONTROL_DESCENDANT_MEMBERSHIP")
    need(c.p.wait(timeout=20)==0,"CONTROL_EXIT")
    c.finish();del c
    job.idle(20);need(not job.w.listeners({port}),"CONTROL_LISTENER_REMAINS")
    return True

def git(*args):
    p=subprocess.run(["git",*args],capture_output=True,timeout=90)
    need(p.returncode==0,"GIT_"+args[0].upper().replace("-","_"))
    return p.stdout
def line(*args):return git(*args).decode().strip()
def clean():need(not git("status","--porcelain","--untracked-files=normal"),"LOCAL_WORK_PRESENT_PRESERVE")

def binding(head):
    root=Path.cwd().resolve()
    need(os.name=="nt" and sys.version_info[:2]==(3,11) and C.sizeof(C.c_void_p)==8,"WINDOWS_X64_CP311_REQUIRED")
    need(Path(sys.prefix).resolve()==(Path(os.environ["LOCALAPPDATA"])/"PilotODIN-C5"/"venv").resolve(),"INTERPRETER_MISMATCH")
    need(Path(line("rev-parse","--show-toplevel")).resolve()==root and line("branch","--show-current")==BRANCH,"WRONG_REPO_BRANCH")
    need(line("remote","get-url","origin").lower().removesuffix(".git") in ("https://github.com/sonkhe-shongwe/pilotodin","git@github.com:sonkhe-shongwe/pilotodin","ssh://git@github.com/sonkhe-shongwe/pilotodin"),"WRONG_ORIGIN")
    clean();need(line("ls-remote","--exit-code","origin","refs/heads/"+BRANCH).split()==[head,"refs/heads/"+BRANCH],"REMOTE_HEAD_CHANGED")
    state=json.loads(git("show",head+":CONTINUATION_STATE.json"));op=state["operation"];token=op["run_id"]
    need(re.fullmatch(r"[0-9a-f]{32}",token) and op["id"]==OP and op["state"]=="ISSUED" and op["source_sha"]==state["product"]["sha"]==PRODUCT and sum(a["id"]==OP and a["state"]=="ISSUED" and a["run_id"]==token and a["source_sha"]==PRODUCT for a in state["authority"]["restricted_active"])==1,"A08_AUTHORITY")
    need(line("rev-parse",head+":"+SCRIPT)==op["helper"]["blob_sha"],"HELPER_PIN")
    return root,op,token

def verify_file(root,path,pin,safe):
    p=root/path
    for parent in p.parents:
        if parent==root.parent:break
        safe(parent,True)
    safe(p)
    raw=p.read_bytes()
    if blob(raw)!=pin:
        normal=raw.replace(b"\r\n",b"\n");normal.decode("utf-8")
        need(b"\0" not in normal and blob(normal)==pin,"SOURCE_MISMATCH")

def preflight(root,head,op,old,win):
    need(line("rev-parse","HEAD")==head,"LOCAL_HEAD_CHANGED");clean()
    paths=["backend","frontend","desktop","tests",*[x["path"] for x in op["source_assets"]]]
    git("diff","--quiet",PRODUCT,head,"--",*paths)
    count=0
    for e in git("ls-tree","-r","-z",head,"--","backend","frontend","desktop","tests").split(b"\0"):
        if not e:continue
        meta,name=e.split(b"\t",1);mode,kind,pin=meta.decode().split()
        need(kind=="blob" and mode in ("100644","100755"),"SOURCE_TYPE")
        verify_file(root,name.decode(),pin,old["safe_info"]);count+=1
    for x in [*op["source_assets"],op["helper"],{"path":OLD,"blob_sha":OLD_PIN}]:
        verify_file(root,x["path"],x["blob_sha"],old["safe_info"])
    need(count==op["source_count"],"SOURCE_COUNT")
    need(not any(v and (k.upper().startswith(("PILOTODIN_","VITE_PILOTODIN_")) or k.upper() in ("PYTHONPATH","PYTHONHOME","NODE_OPTIONS","NODE_PATH")) for k,v in os.environ.items()),"CONFLICTING_OVERRIDE")
    front=root/"frontend"
    need(not any(os.path.lexists(front/n) for n in (".env",".env.local",".env.development",".env.development.local")),"VITE_ENV_OVERRIDE")
    launch=runpy.run_path(str(root/"tools/live_dev.py"));venv=root/".venv-live";req=root/"backend/requirements.txt"
    py=launch["require_prepared_files"](root,venv,root/".pilotodin-dev-cache",front)
    launch["verify_python_environment"](py,venv,req)
    probe="import importlib.metadata as m;from pip._vendor.packaging.requirements import Requirement;from pathlib import Path;import sys;rs=[Requirement(l) for l in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines() if l.strip() and not l.lstrip().startswith('#')];sys.exit(0 if all(q.specifier.contains(m.version(q.name),prereleases=True) for q in rs) else 1)"
    need(subprocess.run([str(py),"-I","-B","-c",probe,str(req)],capture_output=True,timeout=45).returncode==0,"DIRECT_DEPENDENCY_MISMATCH")
    need(shutil.which("node") and shutil.which("npm.cmd"),"NODE_NPM_MISSING")
    need(int(subprocess.check_output(["node","--version"],text=True,timeout=15).strip().lstrip("v").split(".")[0])>=20,"NODE_VERSION")
    need(subprocess.run(["node",str(front/"scripts/verify-npm-lock.mjs"),"--installed"],cwd=front,timeout=45).returncode==0,"FRONTEND_LOCK_MISMATCH")
    win.free();return count,win.memory()

def phase_worker(head,mode):
    root,op,token=binding(head)
    need(line("rev-parse","HEAD")==head and mode in PHASES,"PHASE_IDENTITY")
    sys.path.insert(0,str(root))
    from backend.workspace_boundary import pinned_existing_directory
    stage=root/"build"/"owner-witness"/(OP+"-"+token);folder=stage/mode
    with pinned_existing_directory(str(stage)) as vs,pinned_existing_directory(str(folder)) as vf:
        vs();vf()
        need((stage/"activation.marker").read_text().strip()==token,"MARKER_IDENTITY")
        for earlier in PHASES[:PHASES.index(mode)]:
            prev=json.loads((stage/earlier/"phase.json").read_text())
            need(prev["status"]=="PASS" and prev["run_id"]==token,"PREVIOUS_PHASE_NOT_SETTLED")
            same(json.loads((stage/"baseline.json").read_text()),json.loads((stage/earlier/"preservation.json").read_text()))
        with (folder/"started.marker").open("x") as f:f.write(token)
        out={"mode":mode,"run_id":token,"status":"STOP","launcher_attempted":False}
        job=None;c=None
        try:
            win=Win();win.free();out["memory_mib"]=win.memory()
            env=dict(os.environ)
            tmp=folder/"scratch";tmp.mkdir()
            for k in ("TEMP","TMP","TMPDIR"):env[k]=str(tmp)
            env["npm_config_cache"]=str(tmp/"npm-cache")
            env.update(npm_config_offline="true",npm_config_audit="false")
            job=Job(win)
            if mode=="conflict":out["generated_owned_control"]=control(job,root,env,folder)
            win.free()
            argv=[sys.executable,"-I","-B",str(root/"tools/live_dev.py")]
            if mode!="standard":argv.append("--local-only")
            if mode=="conflict":env["PILOTODIN_NETWORK_MODE"]="standard"
            need(job.account()["active"]==1,"JOB_NOT_IDLE_BEFORE_LAUNCH")
            out["launcher_attempted"]=True
            c=Capture(argv,root,env,folder/"launcher.log")
            out["launcher_exit"]=c.p.wait(timeout=240)
            if mode=="conflict":
                text=c.finish();need(negative_ok(out["launcher_exit"],text),"NEGATIVE_REFUSAL_MISMATCH")
                out["no_misleading_ready"]=True
            else:
                deadline=time.monotonic()+5
                while time.monotonic()<deadline and not ready_ok(mode,out["launcher_exit"],c.text()):time.sleep(.1)
                need(ready_ok(mode,out["launcher_exit"],c.text()),"LAUNCH_NOT_READY")
                health(mode);out["actual_policy_matches"]=True
                out["owned_listener_count"]=job.own_listeners(PORTS)
                out["active_at_ready"]=job.account()["active"]
                need(out["active_at_ready"]>1,"JOB_EMPTY_AT_READY")
                print("A08 "+mode+" READY. Inspect only the new tab.",flush=True)
                if mode=="local-only":print("Settings must show Application local-only mode (OS isolation not verified).",flush=True)
                else:print("Settings must be standard, without the local-only notice. Do not change settings or call a provider.",flush=True)
                answer("After verifying the mode, close only the witness tab and BOTH new service consoles normally (Ctrl+C then close the consoles). Type DONE, or STOP.", "DONE",300)
                out["owner_mode_and_normal_close_confirmed"]=True
            # Release the retained launcher process reference before accounting.
            if c:
                c.finish();del c;c=None
            out["final_job_accounting"]=job.idle()
            win.free();out["ports_free"]=True
            out["normal_settlement_observed"]=True
            out["status"]="PASS"
        except BaseException as e:
            out["reason"]=reason(e)
            if job:
                try:out["last_job_accounting"]=job.account()
                except BaseException:pass
            print("A08 STOP: close only known owned consoles normally if still open; no retry.",flush=True)
        finally:
            if job:job.close()
            vf();vs();put(folder/"phase.json",out);print(json.dumps(out),flush=True)
        return 0 if out["status"]=="PASS" else 1

def main(head):
    root,op,token=binding(head)
    git("merge-base","--is-ancestor","HEAD",head);git("merge-base","--is-ancestor",PRODUCT,head)
    git("merge","--ff-only",head)
    raw=git("show",head+":"+OLD);need(blob(raw)==OLD_PIN,"PRESERVATION_HELPER_PIN")
    old={"__name__":"_a08_preservation","__file__":str(root/OLD)};exec(compile(raw,OLD,"exec"),old)
    verify_file(root,"backend/workspace_boundary.py","8a2eacbf262fb2346e96c66b68e80dd035221870",old["safe_info"])
    sys.path.insert(0,str(root))
    from backend.workspace_boundary import pinned_existing_directory,existing_fixture_file,LOCK_NAME
    build=root/"build";base=build/"owner-witness";stage=base/(OP+"-"+token)
    with pinned_existing_directory(str(root)) as vr:
        vr();build.mkdir(exist_ok=True)
        with pinned_existing_directory(str(build)) as vb:
            vb();base.mkdir(exist_ok=True)
            with pinned_existing_directory(str(base)) as vp:
                need(git("check-ignore","--",str(stage/"receipt.json")).strip(),"STAGE_NOT_IGNORED")
                vp();stage.mkdir();vp()
    out={"operation":OP,"head":head,"product":PRODUCT,"run_id":token,"status":"STOP","acceptance_credit":0,"phases":[]}
    with pinned_existing_directory(str(stage)) as vs:
        try:
            win=Win();home=root/".pilotodin-dev-data"
            need(existing_fixture_file(home/LOCK_NAME).st_size==0,"EXISTING_LOCK_REQUIRED")
            # Route all helper-owned subprocess temporary writes within the operation.
            tmp=stage/"preflight-scratch";tmp.mkdir()
            for k in ("TEMP","TMP","TMPDIR"):os.environ[k]=str(tmp)
            os.environ["npm_config_cache"]=str(tmp/"npm-cache")
            count,memory=preflight(root,head,op,old,win)
            out["source_files_verified"]=count;out["initial_memory_mib"]=memory
            answer("Confirm disposable development workspace, no credentials/confidential or valuable unfinished data, saved work and internet/ChatGPT connected. Type CONFIRM or STOP.","CONFIRM",180)
            before=manifest(old["snapshot"](home));put(stage/"baseline.json",before)
            out["baseline"]=before
            answer("Type START to run one conflict refusal, one local-only session and one standard session sequentially. STOP cancels.","START",180)
            with (stage/"activation.marker").open("x") as f:f.write(token)
            for mode in PHASES:
                binding(head);count,memory=preflight(root,head,op,old,win)
                same(before,manifest(old["snapshot"](home)))
                folder=stage/mode;vs();folder.mkdir()
                p=subprocess.Popen([sys.executable,"-I","-B",str(root/SCRIPT),head,mode],cwd=root)
                native=p.wait(timeout=660)
                result=json.loads((folder/"phase.json").read_text())
                result["monitor_exit"]=native
                out["phases"].append(result);need(native==0 and result["status"]=="PASS" and result["run_id"]==token and result["mode"]==mode,"PHASE_STOP_OR_UNKNOWN")
                win.free();after=manifest(old["snapshot"](home));put(folder/"preservation.json",after)
                same(before,after);result["workspace_preserved_and_lease_reacquired"]=True
                print("A08 "+mode+" settlement and preservation PASS",flush=True)
            binding(head);out["status"]="OWNER_WITNESS_PENDING_REVIEW"
        except BaseException as e:
            out["reason"]=reason(e)
        finally:
            vs();put(stage/"receipt.json",out);print(json.dumps(out,indent=2));print("Receipt:",stage/"receipt.json",flush=True)
    return 0 if out["status"]=="OWNER_WITNESS_PENDING_REVIEW" else 1

def selftest():
    # Pure tests do not instantiate Win32 or launch any product.
    a=struct.pack("<I",1)+struct.pack("<IIIIII",2,0x0100007f,socket.htons(8000),0,0,42)
    rows=parse_table(a,2,{8000});listener_shape(rows,{8000});need(rows==[(2,8000,b"\x7f\0\0\1",42)],"V4_TEST")
    v6=struct.pack("<I",1)+bytes(15)+b"\1"+struct.pack("<II",0,socket.htons(5173))+bytes(16)+struct.pack("<IIII",0,0,2,43)
    need(parse_table(v6,23,{5173})==[(23,5173,bytes(15)+b"\1",43)],"V6_TEST")
    need(parse_table(a,2,{5173})==[],"FILTER_TEST")
    for f in (lambda:parse_table(a[:-1],2,{8000}),lambda:listener_shape(rows+rows,{8000}),lambda:listener_shape(parse_table(v6,23,{5173}),{5173}),lambda:same({"x":1},{"x":2})):
        try:f()
        except ValueError:pass
        else:raise AssertionError("NEGATIVE_CONTROL_ACCEPTED")
    need(negative_ok(1,"ERROR: Inherited network mode conflicts with explicit launcher selection") and not negative_ok(1,"Inherited network mode conflicts with explicit launcher selection\nREADY: fake"),"NEGATIVE_TEST")
    msg="Python analytics: ready after 1 seconds.\nVite UI: ready after 1 seconds.\nNetwork mode: Standard\nREADY: http://127.0.0.1:5173/"
    need(ready_ok("standard",0,msg) and not ready_ok("local-only",0,msg) and not ready_ok("standard",1,msg),"READY_TEST")
    need(mode_ok("local-only","local-only",CSP,{"status":"ok","network_mode":"local-only","cloud_ai":False}) and not mode_ok("local-only","local-only",CSP,{"status":"ok","network_mode":"local-only","cloud_ai":True}),"RESTRICTED_TEST")
    need(mode_ok("standard","standard",None,{"status":"ok","network_mode":"standard"}) and not mode_ok("standard","standard",CSP,{"status":"ok","network_mode":"standard"}),"STANDARD_TEST")
    need(C.sizeof(Accounting)==48 and C.sizeof(Basic)==64,"ABI_LAYOUT")
    print("A08_PURE_CONTROLS_PASS 12")

if __name__=="__main__":
    try:
        if sys.argv[1:]==["--self-test"]:selftest();code=0
        elif len(sys.argv)==3:code=phase_worker(sys.argv[1],sys.argv[2])
        else:code=main(sys.argv[1])
    except BaseException as e:
        print(json.dumps({"operation":OP,"status":"STOP_OR_RECEIPT_UNAVAILABLE","reason":reason(e),"acceptance_credit":0}),flush=True);code=1
    raise SystemExit(code)
