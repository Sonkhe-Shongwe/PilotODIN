"""Disarmed NI-06 QA-only contract. CLI permits generated self-test ONLY.
Future reviewed admission controller must bind this exact source and all inputs.
No provider, model, browser, owner device or forced process cleanup.
"""
from __future__ import annotations
import collections
import contextlib
import csv
import hashlib
import http.client
import io
import json
import math
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import sqlite3
import stat
import subprocess
import sys
import threading
import time

PRODUCT="500c197559dd8caceb278ac6250e085ba55c2113"
TREE="09595c8ce9cea43724ff5f3042751fe13b820fe9"
ACTIVATION_READY=False
RAW=b"Region,Units\nNorth,10\nSouth,20\nNorth,30\nSouth,50\nNorth,90\n"
EXPECTED={"North":130,"South":70}
ORIGIN="http://127.0.0.1:5173"
CSP="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self' ws://127.0.0.1:5173; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
UNAVAILABLE="Could not connect to PilotODIN's local analytics service. Check that the PilotODIN Backend window is running, then try again."
DENIED="Isolated Live Dev API request refused"
MAX_RESPONSE=262144
MAX_LOG=262144
VITE_DRIVER=r"""
import { createServer } from 'vite';
import readline from 'node:readline';
async function bound(p,ms){let timer;try{return await Promise.race([p,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('DEADLINE')),ms)})]);}finally{clearTimeout(timer);}}
let server;
try {
  server=await bound(createServer({}),30000);
  await bound(server.listen(),15000);
  console.log('NI06_VITE_READY');
  const rl=readline.createInterface({input:process.stdin});
  try{
    const command=await new Promise((resolve,reject)=>{rl.once('line',resolve);rl.once('close',()=>reject(Error('EOF')));});
    if(command!=='STOP')throw Error('COMMAND');
  }finally{rl.close();}
  await bound(server.waitForRequestsIdle(),15000);
  await bound(server.close(),15000);
  console.log('NI06_VITE_SETTLED');
}catch{
  console.error('NI06_VITE_STOP');
  process.exitCode=1;
}
"""

class Stop(RuntimeError):pass
def need(ok,code):
    if not ok:raise Stop(code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def gitblob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(",",":")).encode("ascii")
def strict_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d,"DUPLICATE_JSON_KEY");d[k]=v
        return d
    def constant(_):raise Stop("NONFINITE_JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)
def independent_oracle():
    values=collections.defaultdict(int)
    rows=list(csv.DictReader(io.StringIO(RAW.decode("ascii"))))
    for r in rows:values[r["Region"]]+=int(r["Units"])
    need(len(rows)==5 and dict(values)==EXPECTED,"FIXTURE_ORACLE")
    return sha(RAW)
def chart_ok(body):
    need(body.get("version")==0 and type(body.get("version")) is int and body.get("type")=="bar" and body.get("x")=="Region" and body.get("y")=="Units" and body.get("aggregation")=="sum" and body.get("sampled") is False and body.get("truncated") is False,"CHART_METADATA")
    data=body.get("data")
    need(isinstance(data,list) and len(data)==2,"CHART_GROUP_COUNT")
    result={}
    for r in data:
        need(isinstance(r,dict) and set(r)=={"label","value"} and r["label"] not in result and type(r["value"]) in (int,float) and math.isfinite(r["value"]),"CHART_GROUP")
        result[r["label"]]=r["value"]
    need(result==EXPECTED,"CHART_VALUES")
def profile_ok(p):
    need(p.get("rows")==5 and p.get("columns_count")==2 and p.get("missing_cells")==0 and p.get("duplicate_rows")==0 and [c.get("name") for c in p.get("columns",[])]==["Region","Units"],"PROFILE")
def project_ok(rows,pid):
    need(isinstance(rows,list) and len(rows)==1 and rows[0].get("id")==pid and rows[0].get("filename")=="ni06_generated.csv","PROJECT_CATALOGUE")
def policy_ok(headers,mode):
    need(headers.get("x-pilotodin-network-mode")==mode,"MODE_HEADER")
    need(headers.get("content-security-policy")== (CSP if mode=="local-only" else None),"CSP_HEADER")
def health_ok(body,mode):
    need(body.get("status")=="ok" and body.get("network_mode")==mode and body.get("cloud_ai") is False and body.get("mode")==("application_local_only" if mode=="local-only" else "local_with_opt_in_cloud"),"HEALTH_POLICY")
def settings_ok(body,mode):
    need(body.get("cloud_enabled") is False and body.get("share_aggregates") is False,"CLOUD_CONSENT")
    p=body.get("providers",[])
    need(len(p)==3 and {x.get("id") for x in p}=={"gemini","groq","openrouter"} and all(x.get("connected") is False and x.get("verified") is False and x.get("health",{}).get("status")==("policy_blocked" if mode=="local-only" else "not_configured") for x in p),"PROVIDER_STATUS")
    # Standard settings has no network_mode field in this exact source.
    need(body.get("network_mode")==("local-only" if mode=="local-only" else None),"SETTINGS_MODE")
    if mode=="local-only":need(body.get("intelligence_mode")=="local","LOCAL_INTELLIGENCE")
def failure_ok(status,headers,body,expected,detail):
    need(status==expected and headers.get("cache-control")=="no-store" and "location" not in headers and strict_json(body)=={"detail":detail},"FAILURE_RESPONSE")
def response_secret_free(headers,body,private):
    for value in private:
        need(value.encode("ascii") not in body and all(value not in k and value not in v for k,v in headers.items()),"CAPABILITY_DISCLOSURE")

class Wire:
    def __init__(self,private):
        self.private=private;self.requests=0
    def call(self,port,path,*,method="GET",headers=(),body=None):
        need(port in (8000,5173) and path.startswith("/") and not path.startswith("//") and not any(x in path for x in ("\r","\n","\\")),"WIRE_DESTINATION")
        need(method in ("GET","POST") and self.requests<100 and (body is None or len(body)<=4096),"REQUEST_BOUND")
        self.requests+=1
        c=http.client.HTTPConnection("127.0.0.1",port,timeout=4)
        try:
            c.putrequest(method,path,skip_accept_encoding=True)
            for k,v in headers:c.putheader(k,v)
            if body is not None:c.putheader("Content-Length",str(len(body)))
            c.endheaders(body)
            r=c.getresponse()
            hs={}
            for k,v in r.getheaders():
                k=k.lower()
                if k in ("content-security-policy","x-pilotodin-network-mode","cache-control","location"):need(k not in hs,"DUPLICATE_RESPONSE_HEADER")
                hs[k]=v
            raw=r.read(MAX_RESPONSE+1);need(len(raw)<=MAX_RESPONSE,"RESPONSE_BOUND")
            response_secret_free(hs,raw,self.private)
            need(not 300<=r.status<400 and "location" not in hs,"REDIRECT")
            return r.status,hs,raw
        finally:c.close()
    def front(self,path,mode,**kw):
        hdr=kw.pop("headers",(("X-PilotODIN-Dev-Request","1"),("Origin",ORIGIN)))
        status,h,b=self.call(5173,path,headers=hdr,**kw);policy_ok(h,mode)
        return status,h,b
    def data(self,path,mode,expected=200,**kw):
        status,h,b=self.front(path,mode,**kw)
        need(status==expected,"EXPECTED_HTTP_STATUS")
        return strict_json(b)
    def direct(self,token,path="/api/health"):
        return self.call(8000,path,headers=(("X-PilotODIN-Dev-Capability",token),("Origin",ORIGIN)))

def regular(p):
    a=p.lstat();need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and not p.is_symlink() and a.st_size<=16*1024**2,"UNSAFE_FIXTURE_FILE")
    return a
def stable_bytes(p):
    a=regular(p);raw=p.read_bytes();b=regular(p)
    need(os.path.samestat(a,b) and a.st_size==b.st_size==len(raw) and a.st_mtime_ns==b.st_mtime_ns,"FILE_CHANGED")
    return raw
def value(v):
    if isinstance(v,bytes):return {"blob_hex":v.hex()}
    need(v is None or type(v) in (str,int,float),"SQLITE_VALUE")
    if isinstance(v,float):need(math.isfinite(v),"SQLITE_NONFINITE")
    return v
def qident(s):
    need(isinstance(s,str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",s),"SQLITE_IDENTIFIER")
    return '"'+s+'"'
def snapshot(home,pid):
    # Caller must hold the actual product maintenance lease. No database creation.
    db=home/"pilotodin.sqlite3";before=sha(stable_bytes(db))
    need(not any((home/("pilotodin.sqlite3"+s)).exists() for s in ("-wal","-shm","-journal")),"SQLITE_SIDECARS")
    need(not any((home/n).exists() for n in ("ai_secrets.dpapi","ai_settings.tmp",".pilotodin-restore-stage",".pilotodin-backup-stage")),"UNEXPECTED_WORKSPACE_ENTRY")
    with contextlib.closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=2)) as con:
        con.execute("PRAGMA query_only=ON")
        need(con.execute("PRAGMA quick_check").fetchall()==[("ok",)],"SQLITE_INTEGRITY")
        schema=con.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
        need(len(schema)<=200,"SCHEMA_BOUND")
        records={};total=0
        for kind,name,_,_ in schema:
            if kind!="table":continue
            rows=con.execute("SELECT * FROM "+qident(name)+" LIMIT 1001").fetchall()
            total+=len(rows);need(total<=1000,"SQLITE_ROW_BOUND")
            records[name]=sorted([list(map(value,row)) for row in rows],key=canonical)
        ledger=con.execute("SELECT operation_id,subject_id,sha256,expected_bytes,state FROM artifact_publications_v1").fetchall()
        need(len(ledger)==1 and re.fullmatch(r"[a-f0-9]{32}",ledger[0][0]) and tuple(ledger[0][1:])==(pid,sha(RAW),len(RAW),"committed"),"PUBLICATION_LEDGER")
        original=ledger[0][0]+".csv"
        need(con.execute("SELECT id,filename,dataset_path FROM projects").fetchall()==[(pid,"ni06_generated.csv",str(home/"datasets"/original))],"ORIGINAL_PROJECT")
        need(con.execute("SELECT project_id,original_sha256,current_version FROM quality_state").fetchall()==[(pid,sha(RAW),0)],"QUALITY_STATE")
        need(con.execute("SELECT project_id,version FROM quality_versions").fetchall()==[(pid,0)],"QUALITY_VERSION")
    need(sha(stable_bytes(db))==before and not any((home/("pilotodin.sqlite3"+s)).exists() for s in ("-wal","-shm","-journal")),"SNAPSHOT_MUTATED_DB")
    files={};dirs=[]
    for base,sub,fs in os.walk(home,followlinks=False):
        for n in sorted(sub):
            p=Path(base)/n;need(stat.S_ISDIR(p.lstat().st_mode) and not p.is_symlink(),"UNSAFE_FIXTURE_DIRECTORY")
            dirs.append(p.relative_to(home).as_posix())
        for n in sorted(fs):
            p=Path(base)/n;rel=p.relative_to(home).as_posix()
            if rel=="pilotodin.sqlite3":continue
            if rel==".pilotodin-engine.lock":need(stable_bytes(p)==b"","WRITER_LOCK_CONTENT");continue
            raw=stable_bytes(p);files[rel]=[len(raw),sha(raw)]
    need(len(files)<=32 and len(dirs)<=32,"MANIFEST_BOUND")
    # Only the immutable CSV is expected; no data/temporary/credential file exclusions.
    need(files=={"datasets/"+original:[len(RAW),sha(RAW)]},"UNEXPECTED_DATA_FILES")
    return {"logical_sha256":sha(canonical([schema,records,files,sorted(dirs)])),"rows":total,"tables":len(records),"files":files,"directories":sorted(dirs)}
def same_snapshot(a,b):need(a==b,"PRESERVATION_CHANGED")
def marker(case,**values):print("NI06 "+case+" "+canonical(values).decode("ascii"),flush=True)

class Child:
    def __init__(self,argv,root,env,log,stdin=False):
        self.log=log;self.data=bytearray();self.error=False;self.lock=threading.Lock()
        self.file=log.open("xb")
        try:self.p=subprocess.Popen(argv,cwd=root,env=env,stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
        except BaseException:self.file.close();raise
        self.reader=threading.Thread(target=self.drain,daemon=True);self.reader.start()
    def drain(self):
        try:
            while True:
                b=self.p.stdout.read1(4096)
                if not b:break
                with self.lock:
                    take=b[:max(0,MAX_LOG-len(self.data))]
                    self.data.extend(take);self.file.write(take);self.file.flush()
                    if len(take)!=len(b):self.error=True
        except BaseException:self.error=True
        finally:self.file.close()
    def contains(self,value):
        with self.lock:need(not self.error,"CHILD_LOG_BOUND");return value.encode() in self.data
    def running(self):need(self.p.poll() is None,"CHILD_EXITED_EARLY")
    def gone(self):
        try:os.killpg(self.p.pid,0)
        except ProcessLookupError:return True
        return False
    def stop(self,kind):
        self.running();self.stop_requested=True
        if kind=="vite":
            self.p.stdin.write(b"STOP\n");self.p.stdin.flush();self.p.stdin.close()
        else:self.p.send_signal(signal.SIGINT)
        try:rc=self.p.wait(timeout=40)
        except subprocess.TimeoutExpired:raise Stop("OWNED_SETTLEMENT_TIMEOUT")
        self.reader.join(5)
        need(not self.reader.is_alive() and not self.error and self.gone(),"OWNED_GROUP_UNSETTLED")
        if kind=="vite":need(rc==0 and self.contains("NI06_VITE_SETTLED"),"VITE_SHUTDOWN")
        else:need(rc in (0,-signal.SIGINT) and self.contains("Application shutdown complete."),"BACKEND_SHUTDOWN")
        return rc

def no_listener(port):
    # Linux actual listening table, both address families; no permission inference.
    for f in ("/proc/net/tcp","/proc/net/tcp6"):
        for row in Path(f).read_text().splitlines()[1:]:
            cols=row.split();need(len(cols)>=4,"TCP_TABLE")
            if cols[3]=="0A":need(int(cols[1].rsplit(":",1)[1],16)!=port,"LISTENER_REMAINS")
def owned_listener(child,port):
    child.running()
    inode=set()
    for f in ("/proc/net/tcp","/proc/net/tcp6"):
        for row in Path(f).read_text().splitlines()[1:]:
            cols=row.split()
            if cols[3]=="0A" and int(cols[1].rsplit(":",1)[1],16)==port:
                need(f.endswith("/tcp") and cols[1].split(":")[0]=="0100007F","LISTENER_ADDRESS")
                inode.add(cols[9])
    need(len(inode)==1,"LISTENER_COUNT")
    observed=set()
    for f in (Path("/proc")/str(child.p.pid)/"fd").iterdir():
        try:link=os.readlink(f)
        except FileNotFoundError:continue
        if link.startswith("socket:["):observed.add(link[8:-1])
    need(inode<=observed,"LISTENER_OWNER")
    child.running()

def _sequence(root,python,node,scratch):
    # Non-executable in this revision. A future exact admitted controller must
    # review and replace this guard, bind verified inputs and prove trigger scope.
    need(ACTIVATION_READY,"DISARMED_NO_FULL_STACK_ACTIVATION")
    root=Path(root);scratch=Path(scratch);python=Path(python);node=Path(node)
    need(os.name=="posix" and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted","HOSTED_ONLY")
    runner=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    need(root.resolve()==root and scratch.resolve()==scratch and root.is_relative_to(runner) and scratch.is_relative_to(runner) and root!=scratch and not scratch.is_relative_to(root) and not root.is_relative_to(scratch),"OWNED_ROOTS")
    home=root/".pilotodin-dev-data";need(not home.exists() and not home.is_symlink(),"FRESH_HOME")
    need(python.is_absolute() and node.is_absolute(),"RUNTIME_PATHS")
    # New scratch subdir, never attach to existing home or existing listeners.
    run=scratch/"ni06-evidence";run.mkdir()
    temp=run/"tmp";temp.mkdir();private_home=run/"home";private_home.mkdir()
    env={"PATH":str(python.parent)+":"+str(node.parent)+":/usr/bin:/bin","HOME":str(private_home),"LANG":"C.UTF-8","TMPDIR":str(temp),"TMP":str(temp),"TEMP":str(temp),"PYTHONDONTWRITEBYTECODE":"1","PYTHONNOUSERSITE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","npm_config_offline":"true","npm_config_audit":"false"}
    cap1,cap2=secrets.token_hex(32),secrets.token_hex(32);need(cap1!=cap2,"CAPABILITY_REUSE")
    wire=Wire((cap1,cap2));children=[];pid=None
    # Maintenance uses the product's exact existing lease in the controller,
    # before importing product storage. The controller must be the reviewed CP311.
    sys.path.insert(0,str(root))
    from backend.workspace_boundary import existing_maintenance_workspace
    def snap():
        with existing_maintenance_workspace(str(home)) as (owned,verify):
            verify();r=snapshot(owned,pid);verify();return r
    def start_backend(e,label):
        no_listener(8000)
        c=Child([str(python),"-B","-m","uvicorn","backend.server_entry:owned_app","--factory","--host","127.0.0.1","--port","8000","--no-proxy-headers","--no-access-log","--timeout-graceful-shutdown","10"],root,e,run/(label+".log"))
        children.append((c,"backend"));return c
    def start_vite(e,label):
        no_listener(5173)
        c=Child([str(node),"--input-type=module","-e",VITE_DRIVER],root/"frontend",e,run/(label+".log"),stdin=True)
        children.append((c,"vite"));return c
    def ready(child,port,witness):
        end=time.monotonic()+45
        while time.monotonic()<end:
            child.running()
            if child.contains(witness):owned_listener(child,port);return
            time.sleep(.1)
        raise Stop("READINESS_TIMEOUT")
    def pairing(mode,cap):
        return {**env,"PILOTODIN_HOME":str(home),"PILOTODIN_SERVER_MODE":"dev","PILOTODIN_NETWORK_MODE":mode,"PILOTODIN_DEV_PORT":"8000","PILOTODIN_DEV_ORIGIN":ORIGIN,"PILOTODIN_DEV_CAPABILITY":cap,"VITE_PILOTODIN_AUTH_DEV":"1","PILOTODIN_DESKTOP_ALLOW_DEV":"0"}
    def read_chart(mode,query="x=Region&y=Units&kind=bar&aggregation=sum"):
        return wire.data("/api/projects/"+pid+"/explore/chart?"+query,mode)
    def assert_reads(mode):
        health_ok(wire.data("/api/health",mode),mode);settings_ok(wire.data("/api/ai/settings",mode),mode)
        project_ok(wire.data("/api/projects",mode),pid);chart_ok(read_chart(mode))
    def stop(c,kind):
        rc=c.stop(kind);children.remove((c,kind));no_listener(5173 if kind=="vite" else 8000);return rc
    try:
        no_listener(8000);no_listener(5173)
        e=pairing("standard",cap1);b=start_backend(e,"standard-backend");ready(b,8000,"Application startup complete.")
        v=start_vite(e,"standard-vite");ready(v,5173,"NI06_VITE_READY")
        need(wire.front("/","standard")[0]==200,"STANDARD_HTML")
        health_ok(wire.data("/api/health","standard"),"standard");settings_ok(wire.data("/api/ai/settings","standard"),"standard")
        need(wire.data("/api/projects","standard")==[],"FRESH_CATALOGUE")
        boundary="NI06GeneratedBoundary"
        payload=(("--"+boundary+'\r\nContent-Disposition: form-data; name="file"; filename="ni06_generated.csv"\r\nContent-Type: text/csv\r\n\r\n').encode()+RAW+("\r\n--"+boundary+"--\r\n").encode())
        imported=wire.data("/api/projects","standard",201,method="POST",headers=(("X-PilotODIN-Dev-Request","1"),("Origin",ORIGIN),("Content-Type","multipart/form-data; boundary="+boundary)),body=payload)
        pid=imported.get("id");need(isinstance(pid,str) and re.fullmatch(r"[0-9a-f]{32}",pid),"PROJECT_ID")
        profile_ok(imported["profile"]);assert_reads("standard")
        marker("R1",status="PASS",groups=EXPECTED,version=0,rows=5)
        vx=stop(v,"vite");bx=stop(b,"backend");baseline=snap()
        marker("R2",status="PASS",manifest=baseline["logical_sha256"],rows=baseline["rows"],backend_exit=bx,vite_exit=vx)
        e=pairing("local-only",cap2);b=start_backend(e,"restricted-backend");ready(b,8000,"Application startup complete.")
        v=start_vite(e,"restricted-vite");ready(v,5173,"NI06_VITE_READY")
        need(wire.front("/","local-only")[0]==200,"RESTRICTED_HTML");assert_reads("local-only")
        marker("R3",status="PASS",groups=EXPECTED,version=0)
        marker("R4",status="PASS",policy="local-only",cloud=False,provider_status="policy_blocked")
        def stale():
            code,h,raw=wire.direct(cap1);failure_ok(code,h,raw,401,"Local API request refused")
            code,h,raw=wire.direct(cap2);need(code==200,"CURRENT_CAPABILITY");health_ok(strict_json(raw),"local-only")
        stale()
        code,h,raw=wire.front("/api/health","local-only",headers=(("X-PilotODIN-Dev-Request","1"),("X-PilotODIN-Dev-Request","1"),("Origin",ORIGIN)))
        failure_ok(code,h,raw,400,DENIED)
        marker("F1",status="PASS",stale=401,current=200,duplicate=400)
        bx=stop(b,"backend");same_snapshot(baseline,snap());owned_listener(v,5173)
        for p in ("/api/health","/api/projects/"+pid+"/explore/chart?x=Region&y=Units&kind=bar&aggregation=sum"):
            code,h,raw=wire.front(p,"local-only");failure_ok(code,h,raw,502,UNAVAILABLE)
        need(wire.front("/","local-only")[0]==200,"OUTAGE_HTML");owned_listener(v,5173)
        marker("F2",status="PASS",unavailable=502,frontend=200,backend_exit=bx,lease=True)
        for hdr in ((("Origin",ORIGIN),),(("Origin","http://127.0.0.1:5174"),("X-PilotODIN-Dev-Request","1"))):
            code,h,raw=wire.front("/api/health","local-only",headers=hdr);failure_ok(code,h,raw,403,DENIED)
        marker("F3",status="PASS",missing=403,foreign=403)
        b=start_backend(e,"recovered-backend");ready(b,8000,"Application startup complete.");owned_listener(v,5173)
        assert_reads("local-only");stale()
        marker("F4",status="PASS",recovered=200,stale=401,groups=EXPECTED,version=0)
        code,h,raw=wire.front("/api/projects/"+pid+"/explore/chart?x=Region&y=Units&kind=bar&aggregation=ni06_invalid","local-only")
        need(code==422 and strict_json(raw)=={"detail":"Unsupported aggregation"},"INVALID_ANALYSIS")
        chart_ok(read_chart("local-only"));project_ok(wire.data("/api/projects","local-only"),pid)
        vx=stop(v,"vite");bx=stop(b,"backend");after=snap();same_snapshot(baseline,after)
        need(not children,"UNSETTLED_CHILDREN");no_listener(8000);no_listener(5173)
        marker("F5",status="PASS",invalid=422,valid=200,manifest=after["logical_sha256"])
        marker("R5",status="PASS",manifest=after["logical_sha256"],lease=True,backend_exit=bx,vite_exit=vx)
        marker("COMPLETE",regression=5,failure=5,requests=wire.requests,fixture_sha256=independent_oracle(),acceptance_credit=0)
    finally:
        # On failure request ordinary shutdown only for already-owned live
        # direct children. No retry of timed-out shutdown, no kill escalation.
        for c,kind in reversed(children):
            if c.p.poll() is None and not getattr(c,"stop_requested",False):
                try:
                    if kind=="vite" and c.p.stdin and not c.p.stdin.closed:
                        c.p.stdin.write(b"STOP\n");c.p.stdin.flush();c.p.stdin.close()
                    elif kind=="backend" and not getattr(c,"stop_requested",False):c.p.send_signal(signal.SIGINT)
                    c.p.wait(timeout=40)
                except BaseException:marker("SETTLEMENT_UNKNOWN",kind=kind)
            if c.p.poll() is None or not c.gone():marker("SETTLEMENT_UNKNOWN",kind=kind)
        # The future controller owns scratch disposal only after verified settlement.
        # Raw child logs remain private and never go to provider output.

def selftest(folder):
    folder=Path(folder);need(folder.is_dir() and not any(folder.iterdir()),"SELFTEST_SCRATCH")
    count=0
    def check(fn):
        nonlocal count;fn();count+=1
    def reject(fn):
        nonlocal count
        try:fn()
        except Stop:count+=1;return
        raise AssertionError("NEGATIVE_CONTROL_ACCEPTED")
    chart={"version":0,"type":"bar","x":"Region","y":"Units","aggregation":"sum","sampled":False,"truncated":False,"data":[{"label":"South","value":70.0},{"label":"North","value":130.0}]}
    check(independent_oracle);check(lambda:chart_ok(chart))
    reject(lambda:chart_ok({**chart,"version":1}))
    reject(lambda:chart_ok({**chart,"data":[chart["data"][0]]*2}))
    reject(lambda:chart_ok({**chart,"data":[{"label":"North","value":131},chart["data"][0]]}))
    reject(lambda:chart_ok({**chart,"sampled":True}))
    check(lambda:policy_ok({"x-pilotodin-network-mode":"standard"},"standard"))
    check(lambda:policy_ok({"x-pilotodin-network-mode":"local-only","content-security-policy":CSP},"local-only"))
    reject(lambda:policy_ok({"x-pilotodin-network-mode":"local-only"},"local-only"))
    reject(lambda:policy_ok({"x-pilotodin-network-mode":"standard","content-security-policy":CSP},"standard"))
    check(lambda:failure_ok(502,{"cache-control":"no-store"},canonical({"detail":UNAVAILABLE}),502,UNAVAILABLE))
    reject(lambda:failure_ok(200,{"cache-control":"no-store"},canonical({"detail":UNAVAILABLE}),502,UNAVAILABLE))
    reject(lambda:failure_ok(502,{"cache-control":"no-store","location":"/"},canonical({"detail":UNAVAILABLE}),502,UNAVAILABLE))
    reject(lambda:response_secret_free({},b"hidden synthetic token",("synthetic token",)))
    reject(lambda:strict_json(b'{"x":1,"x":2}'))
    reject(lambda:strict_json(b'{"x":NaN}'))
    check(lambda:health_ok({"status":"ok","network_mode":"local-only","cloud_ai":False,"mode":"application_local_only"},"local-only"))
    reject(lambda:health_ok({"status":"ok","network_mode":"local-only","cloud_ai":True,"mode":"application_local_only"},"local-only"))
    reject(lambda:_sequence(None,None,None,None))
    # New generated workspace, no product execution or owner data. Exercise
    # the actual snapshot predicate with independently constructed schema.
    home=folder/"fixture";home.mkdir();(home/"datasets").mkdir()
    pid="1"*32;operation="2"*32;path=home/"datasets"/(operation+".csv");path.write_bytes(RAW)
    with contextlib.closing(sqlite3.connect(home/"pilotodin.sqlite3")) as con:
        con.executescript("CREATE TABLE projects(id,filename,dataset_path);CREATE TABLE quality_state(project_id,original_sha256,current_version);CREATE TABLE quality_versions(project_id,version);CREATE TABLE artifact_publications_v1(operation_id,subject_id,sha256,expected_bytes,state);")
        con.execute("INSERT INTO projects VALUES(?,?,?)",(pid,"ni06_generated.csv",str(path)))
        con.execute("INSERT INTO quality_state VALUES(?,?,?)",(pid,sha(RAW),0));con.execute("INSERT INTO quality_versions VALUES(?,0)",(pid,))
        con.execute("INSERT INTO artifact_publications_v1 VALUES(?,?,?,?,?)",(operation,pid,sha(RAW),len(RAW),"committed"));con.commit()
    baseline=snapshot(home,pid);check(lambda:same_snapshot(baseline,snapshot(home,pid)))
    path.write_bytes(RAW+b"X");reject(lambda:snapshot(home,pid));path.write_bytes(RAW)
    with contextlib.closing(sqlite3.connect(home/"pilotodin.sqlite3")) as con:
        con.execute("UPDATE quality_state SET current_version=1");con.commit()
    reject(lambda:snapshot(home,pid))
    with contextlib.closing(sqlite3.connect(home/"pilotodin.sqlite3")) as con:
        con.execute("UPDATE quality_state SET current_version=0");con.execute("UPDATE artifact_publications_v1 SET operation_id=?",("3"*32,));con.commit()
    reject(lambda:snapshot(home,pid))
    # Generated process capture/settlement, not the real application.
    child=Child([sys.executable,"-I","-B","-c","print('GENERATED_CONTROL')"],folder,dict(os.environ),folder/"child.log")
    need(child.p.wait(timeout=10)==0,"CONTROL_EXIT");child.reader.join(5)
    check(lambda:need(child.contains("GENERATED_CONTROL") and not child.reader.is_alive() and child.gone(),"CONTROL_CAPTURE"))
    print("NI06_GENERATED_CONTROLS_PASS",count,flush=True)
if __name__=="__main__":
    try:
        need(len(sys.argv)==3 and sys.argv[1]=="--self-test","DISARMED_NO_FULL_STACK_ACTIVATION")
        selftest(sys.argv[2])
    except BaseException as e:
        print("NI06_STOP "+(str(e) if isinstance(e,Stop) and re.fullmatch(r"[A-Z0-9_]+",str(e)) else type(e).__name__),flush=True)
        raise SystemExit(1)
