"""M3 R2 QA-only synthetic witness; disarmed, requires a distinct exact binding.
No real prediction use, owner data, external provider, native/browser launch or forced service cleanup.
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
SCOPE="M3-R2-DISARMED-20261207"
ACTIVATION_READY=False  # New exact owner-approved binding required.
RAW=b"Region,Units\nNorth,10\nSouth,20\nNorth,30\nSouth,50\nNorth,90\n"
EXPECTED={"North":130,"South":70}
ORIGIN="http://127.0.0.1:5173"
CSP="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self' ws://127.0.0.1:5173; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
UNAVAILABLE="Could not connect to PilotODIN's local analytics service. Check that the PilotODIN Backend window is running, then try again."
DENIED="Isolated Live Dev API request refused"
MAX_RESPONSE=2097152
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
    def __init__(self,private,deadline):
        self.private=private;self.requests=0;self.deadline=deadline
    def call(self,port,path,*,method="GET",headers=(),body=None):
        need(port in (8000,5173) and path.startswith("/") and not path.startswith("//") and not any(x in path for x in ("\r","\n","\\")),"WIRE_DESTINATION")
        need(method in ("GET","POST") and self.requests<180 and (body is None or len(body)<=16384),"REQUEST_BOUND")
        self.requests+=1
        need(time.monotonic()<self.deadline,"WITNESS_DEADLINE")
        c=http.client.HTTPConnection("127.0.0.1",port,timeout=min(4,self.deadline-time.monotonic()))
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
            need(time.monotonic()<self.deadline,"WITNESS_DEADLINE")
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
def marker(case,**values):print("M3 "+case+" "+canonical(values).decode("ascii"),flush=True)

def await_settlement(observe,deadline,clock=time.monotonic,sleep=time.sleep):
    # No signal, no ignored zombie, no guessed ownership. Success requires
    # both positive process-group absence and complete, fault-free capture.
    while True:
        state=observe()
        need(not state["overflow"],"SETTLEMENT_CAPTURE_OVERFLOW")
        need(not state["capture_error"],"SETTLEMENT_CAPTURE_ERROR")
        need(state["group_gone"] is not None,"SETTLEMENT_GROUP_UNKNOWN")
        if state["group_gone"] and not state["reader_alive"]:return state
        remaining=deadline-clock()
        if remaining<=0:
            if state["reader_alive"] and not state["group_gone"]:raise Stop("SETTLEMENT_READER_AND_GROUP_TIMEOUT")
            if state["reader_alive"]:raise Stop("SETTLEMENT_READER_TIMEOUT")
            raise Stop("SETTLEMENT_GROUP_TIMEOUT")
        sleep(min(.05,remaining))

class Child:
    def __init__(self,argv,root,env,log,stdin=False):
        self.log=log;self.data=bytearray();self.error=False;self.overflow=False;self.lock=threading.Lock()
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
                    if len(take)!=len(b):self.overflow=True
        except BaseException:
            with self.lock:self.error=True
        finally:
            try:self.file.close();self.p.stdout.close()
            except BaseException:
                with self.lock:self.error=True
    def contains(self,value):
        with self.lock:
            need(not self.overflow,"CHILD_LOG_OVERFLOW");need(not self.error,"CHILD_CAPTURE_ERROR")
            return value.encode() in self.data
    def running(self):need(self.p.poll() is None,"CHILD_EXITED_EARLY")
    def gone(self):
        try:os.killpg(self.p.pid,0)
        except ProcessLookupError:return True
        return False
    def settlement_state(self):
        # The diagnostic cannot itself substitute for group absence.
        try:gone=self.gone()
        except OSError:gone=None
        with self.lock:
            return {"reader_alive":self.reader.is_alive(),"capture_error":self.error,
                    "overflow":self.overflow,"group_gone":gone,"captured_bytes":len(self.data)}
    def stop(self,kind,deadline):
        label=self.log.stem
        need(kind in ("vite","backend"),"SHUTDOWN_KIND")
        try:
            self.running();need(time.monotonic()<deadline,"SHUTDOWN_DEADLINE");self.stop_requested=True
            if kind=="vite":
                self.p.stdin.write(b"STOP\n");self.p.stdin.flush();self.p.stdin.close()
            else:self.p.send_signal(signal.SIGINT)
            remaining=min(40,deadline-time.monotonic())
            need(remaining>0,"SHUTDOWN_DEADLINE")
            try:rc=self.p.wait(timeout=remaining)
            except subprocess.TimeoutExpired:raise Stop("SETTLEMENT_DIRECT_EXIT_TIMEOUT")
            # A descendant or capture reader may close just after the direct
            # process. Allow at most 10 seconds, never past the witness deadline.
            state=await_settlement(self.settlement_state,min(deadline,time.monotonic()+10))
            if kind=="vite":need(rc==0 and self.contains("NI06_VITE_SETTLED"),"VITE_SHUTDOWN")
            else:need(rc in (0,-signal.SIGINT) and self.contains("Application shutdown complete."),"BACKEND_SHUTDOWN")
            marker("SHUTDOWN",label=label,kind=kind,status="PASS",direct_exit=rc,**state)
            return rc
        except BaseException as e:
            code=str(e) if isinstance(e,Stop) and re.fullmatch(r"[A-Z0-9_]+",str(e)) else type(e).__name__
            marker("SHUTDOWN",label=label,kind=kind,status="FAIL",code=code,direct_exit=self.p.poll(),**self.settlement_state())
            raise

def no_listener(port):
    # Linux actual listening table, both address families; no permission inference.
    for f in ("/proc/net/tcp","/proc/net/tcp6"):
        for row in Path(f).read_text().splitlines()[1:]:
            cols=row.split();need(len(cols)>=4,"TCP_TABLE")
            if cols[3]=="0A":need(int(cols[1].rsplit(":",1)[1],16)!=port,"LISTENER_REMAINS")
def listener_admission(inodes,observed,allow_absent=False):
    if not inodes and allow_absent:return False
    need(len(inodes)==1,"LISTENER_COUNT")
    need(inodes<=observed,"LISTENER_OWNER")
    return True

def owned_listener(child,port,allow_absent=False):
    child.running()
    inode=set()
    for f in ("/proc/net/tcp","/proc/net/tcp6"):
        for row in Path(f).read_text().splitlines()[1:]:
            cols=row.split()
            if cols[3]=="0A" and int(cols[1].rsplit(":",1)[1],16)==port:
                need(f.endswith("/tcp") and cols[1].split(":")[0]=="0100007F","LISTENER_ADDRESS")
                inode.add(cols[9])
    if not inode and allow_absent:return False
    need(len(inode)==1,"LISTENER_COUNT")
    observed=set()
    for f in (Path("/proc")/str(child.p.pid)/"fd").iterdir():
        try:link=os.readlink(f)
        except FileNotFoundError:continue
        if link.startswith("socket:["):observed.add(link[8:-1])
    admitted=listener_admission(inode,observed,allow_absent)
    child.running();return admitted

def wait_ready(child,port,witness,deadline,probe=owned_listener,clock=time.monotonic,sleep=time.sleep):
    end=min(deadline,clock()+45)
    while clock()<end:
        child.running()
        # Probe even before the log witness so a wrong owner fails immediately.
        present=probe(child,port,allow_absent=True)
        if present and child.contains(witness):return
        sleep(.1)
    raise Stop("READINESS_TIMEOUT")

def diagnostics():
    import importlib.util
    p=Path(__file__).resolve().with_name("m3_r2_diagnostics.py")
    need(gitblob(stable_bytes(p))=="c28fc880948ab88dfb2d510c8079deee0c0b3218","M3_DIAGNOSTICS_PIN")
    spec=importlib.util.spec_from_file_location("m3_r2_diagnostics",p)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def private_diagnostic(directory,label,data):
    need(label in ("classification-terminal","regression-terminal","chronology_boundary_negative-terminal","engine-diagnostic"),"M3_DIAGNOSTIC_LABEL")
    raw=canonical(data)
    need(len(raw)<=32768,"M3_DIAGNOSTIC_SIZE")
    p=directory/(label+".json")
    need(directory.resolve()==directory and not directory.is_symlink(),"M3_DIAGNOSTIC_DIRECTORY")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())

def engine_diagnostic(root,scratch):
    # Independent exact-source preflight, before starting the application.
    # Only synthetic engine fitting; no storage, no published model, no prediction.
    need(ACTIVATION_READY and os.environ.get("SHEA_SCOPE")==SCOPE and os.environ.get("NI06_RUNTIME_ADMISSION")=="PASS" and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted","M3_DIAGNOSTIC_DISARMED")
    root=Path(root);scratch=Path(scratch);runner=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    need(root.resolve()==root and scratch.resolve()==scratch and root.is_relative_to(runner) and scratch.is_relative_to(runner) and not root.is_relative_to(scratch) and not scratch.is_relative_to(root),"M3_DIAGNOSTIC_SCOPE")
    need(not (root/".pilotodin-dev-data").exists() and not (root/".pilotodin-dev-data").is_symlink(),"M3_DIAGNOSTIC_FRESH")
    sys.path.insert(0,str(root))
    d=diagnostics()
    try:
        from importlib.metadata import version
        from functools import wraps
        import inspect
        from datetime import date
        from backend import engine
        import pandas as pd
        import sklearn
        from sklearn import model_selection
        from sklearn.pipeline import Pipeline
        from sklearn.impute import SimpleImputer
        from threadpoolctl import threadpool_info
        wanted={"scikit-learn":"1.9.1","numpy":"2.4.6","scipy":"1.17.1","pandas":"2.3.3","joblib":"1.6.0","threadpoolctl":"3.8.0"}
        actual={k:version(k) for k in wanted}
        need(actual==wanted and sys.version_info[:2]==(3,11),"M3_NUMERICAL_RUNTIME_PIN")
        marker("NUMERICAL_RUNTIME",versions=actual,metadata_routing=sklearn.get_config().get("enable_metadata_routing"),groups_parameter="groups" in inspect.signature(model_selection.cross_val_score).parameters,threadpool_count=len(threadpool_info()))
        f=fixtures()
    except Exception as exc:
        message=type(exc).__name__+": "+str(exc)[:2000]
        marker("ENGINE_EXCEPTION",where="runtime_setup",**d.error_projection(message))
        private_diagnostic(scratch,"engine-diagnostic",{"stage":"runtime_setup","failures":[{"where":"runtime_setup","message":message}]})
        marker("ENGINE_DIAGNOSTIC",status="FAIL",cv_calls=0,pipeline_fits=0,imputer_fits=0,holdout_evaluated=False,publication=False)
        raise Stop("M3_ENGINE_SETUP_FAILED") from None
    cv_original=model_selection.cross_val_score;fit_original=Pipeline.fit;imp_original=SimpleImputer.fit
    failures=[];cv_count=0;fit_count=0;imp_count=0;stage="setup"
    def record(where,exc):
        if len(failures)<24:
            message=type(exc).__name__+": "+str(exc)[:2000]
            failures.append({"where":where,"message":message})
            marker("ENGINE_EXCEPTION",where=where,**d.error_projection(message))
    @wraps(cv_original)
    def cv(estimator,X,y,**kw):
        nonlocal cv_count
        cv_count+=1
        try:return cv_original(estimator,X,y,**kw)
        except Exception as exc:
            record("baseline_cv" if cv_count==1 else "candidate_cv",exc);raise
    @wraps(fit_original)
    def fit(self,*args,**kw):
        nonlocal fit_count
        if {"preprocessor","model"}==set(self.named_steps):fit_count+=1
        try:return fit_original(self,*args,**kw)
        except Exception as exc:
            record("pipeline_fit",exc);raise
    @wraps(imp_original)
    def impute(self,*args,**kw):
        nonlocal imp_count
        imp_count+=1
        try:return imp_original(self,*args,**kw)
        except Exception as exc:
            record("imputer_fit",exc);raise
    try:
        model_selection.cross_val_score=cv;Pipeline.fit=fit;SimpleImputer.fit=impute
        item=f["classification"];e=item["expected"];stage="group_engine"
        frame=engine.read_data(fixture_csv(item),".csv")
        result,pipes,X_test,y_test=engine.run_training(frame,e["target"],e["excluded_features"],["logistic_regression"],"classification",split_strategy="group",split_column=e["split_column"],numeric_imputation="mean",categorical_imputation="constant")
        need(result["train_rows"]==64 and result["test_rows"]==16 and result["folds"]==5 and result["features"]==e["features"] and set(pipes)=={"logistic_regression"} and not failures,"M3_ENGINE_GROUP_DIAGNOSTIC")
        need(cv_count==2 and fit_count==11 and imp_count==22,"M3_ENGINE_DIAGNOSTIC_COUNTS")
        marker("GROUP_ENGINE_DIAGNOSTIC",status="PASS",cv_calls=cv_count,pipeline_fits=fit_count,imputer_fits=imp_count,holdout_evaluated=False,publication=False)
        # Do not obscure the first grouped-training failure with a later date check.
        stage="iso_time_parse"
        dates=pd.to_datetime(pd.Series([r[0] for r in f["regression"]["rows"]]),errors="coerce",dayfirst=True,format="mixed")
        agrees=not dates.isna().any() and [v.date() for v in dates]==[date.fromisoformat(r[0]) for r in f["regression"]["rows"]]
        marker("TIME_PARSE_DIAGNOSTIC",status="PASS" if agrees else "FAIL",rows=len(dates),iso_agrees=agrees)
        need(agrees,"M3_ISO_TIME_PARSE")
        marker("ENGINE_DIAGNOSTIC",status="PASS",cv_calls=cv_count,pipeline_fits=fit_count,imputer_fits=imp_count,holdout_evaluated=False,publication=False)
    except Exception as exc:
        record("engine_terminal",exc)
        private_diagnostic(scratch,"engine-diagnostic",{"stage":stage,"failures":failures})
        marker("ENGINE_DIAGNOSTIC",status="FAIL",cv_calls=cv_count,pipeline_fits=fit_count,imputer_fits=imp_count,holdout_evaluated=False,publication=False)
        raise Stop("M3_ENGINE_DIAGNOSTIC_FAILED") from None
    finally:
        model_selection.cross_val_score=cv_original;Pipeline.fit=fit_original;SimpleImputer.fit=imp_original

def fixtures():
    raw=stable_bytes(Path(__file__).with_name("m3_synthetic_fixtures.json"))
    need(gitblob(raw)=="7a7512e8eb1429dc55ca63f5e9ca9c356a4ad256","M3_FIXTURE_PIN")
    f=strict_json(raw)
    need(f["disarmed"] is True and f["schema"]==1,"M3_FIXTURE_SCHEMA")
    return {k:f[k] for k in ("classification","regression","chronology_boundary_negative","abstention")}
def fixture_csv(f):
    out=io.StringIO(newline="")
    writer=csv.writer(out,lineterminator="\n")
    writer.writerow(f["columns"]);writer.writerows(f["rows"])
    raw=out.getvalue().encode("utf-8")
    need(len(raw)<15000,"M3_FIXTURE_BYTES")
    return raw
def close_number(a,b,tol=0.000011):
    return type(a) in (int,float) and type(b) in (int,float) and math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tol
def inspect_models(root,group_id,time_id):
    # Normal product factory owns the exact existing synthetic home. No
    # serving listener, no arbitrary artifact deserialization, no DB injection.
    need(os.environ.get("SHEA_SCOPE")==SCOPE and os.environ.get("NI06_RUNTIME_ADMISSION")=="PASS" and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted","M3_INSPECTOR_SCOPE")
    root=Path(root);runner=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    need(root.resolve()==root and root.is_relative_to(runner) and Path(os.environ["PILOTODIN_HOME"])==root/".pilotodin-dev-data" and all(re.fullmatch(r"[a-f0-9]{32}",i) for i in (group_id,time_id)),"M3_INSPECTOR_ROOT")
    need((root/".pilotodin-dev-data"/"pilotodin.sqlite3").is_file(),"M3_INSPECTOR_EXISTING")
    sys.path.insert(0,str(root))
    from backend.server_entry import owned_app
    owned_app()
    from backend import storage,engine,model_artifacts
    import pandas as pd
    import numpy as np
    from sklearn import model_selection
    from sklearn.impute import SimpleImputer
    import statistics
    from functools import wraps
    f=fixtures()
    for kind,eid in (("classification",group_id),("regression",time_id)):
        item=f[kind];want=item["expected"]
        e=storage.get_experiment(eid)
        key="logistic_regression" if kind=="classification" else "linear_regression"
        strategy="group" if kind=="classification" else "time"
        need(e["status"]=="completed" and e["selected_model"]==key and e["config"]["quality_version"]==0 and e["config"]["split_strategy"]==strategy,"M3_INSPECTOR_EXPERIMENT")
        saved,(hold,yhold)=model_artifacts.load_verified(e,key,holdout=True)
        frame=engine.read_data(fixture_csv(item),".csv")
        target=want["target"];split=want["split_column"]
        original_cv=model_selection.cross_val_score;original_fit=SimpleImputer.fit
        fold_sets=[];fits=[];cv_calls=[]
        @wraps(original_cv)
        def observe_cv(estimator,X,y,*,cv,**kw):
            groups=kw.get("groups")
            pairs=list(cv.split(X,y,groups)) if hasattr(cv,"split") else list(cv)
            need(len(pairs)==want["folds"],"M3_AUDIT_FOLD_COUNT")
            for train,val in pairs:
                tr=list(map(int,X.iloc[train].index));va=list(map(int,X.iloc[val].index))
                need(tr and va and len(tr)==len(set(tr)) and len(va)==len(set(va)) and not set(tr)&set(va) and not set(tr+va)&set(hold.index),"M3_FOLD_HOLDOUT_OVERLAP")
                earlier=set(frame.loc[tr,split]);later=set(frame.loc[va,split])
                need(not earlier&later,"M3_FOLD_GROUP_OR_TIME_OVERLAP")
                if strategy=="time":need(max(earlier)<min(later),"M3_FOLD_TIME_ORDER")
                fold_sets.append((tuple(tr),tuple(va)))
            cv_calls.append(len(pairs))
            # Call the unmodified implementation with the original split object.
            return original_cv(estimator,X,y,cv=cv,**kw)
        @wraps(original_fit)
        def observe_fit(self,X,*args,**kw):
            result=original_fit(self,X,*args,**kw)
            need(isinstance(X,pd.DataFrame),"M3_IMPUTER_INDEX_UNAVAILABLE")
            idx=tuple(map(int,X.index));need(idx and not set(idx)&set(hold.index),"M3_IMPUTER_HOLDOUT")
            for j,name in enumerate(X.columns):
                vals=X[name].dropna().tolist()
                if self.strategy=="mean":
                    need(vals and close_number(float(self.statistics_[j]),statistics.fmean(vals),1e-8),"M3_FOLD_MEAN")
                elif self.strategy=="constant":
                    need(self.statistics_[j]==engine.CATEGORICAL_MISSING_MARKER,"M3_FOLD_CATEGORY")
                else:raise Stop("M3_IMPUTER_STRATEGY")
            fits.append((self.strategy,idx))
            return result
        try:
            model_selection.cross_val_score=observe_cv;SimpleImputer.fit=observe_fit
            report,pipes,test_X,test_y=engine.run_training(frame,target,e["config"]["excluded"],[key],kind,split_strategy=strategy,split_column=split,numeric_imputation="mean",categorical_imputation="constant")
        finally:
            model_selection.cross_val_score=original_cv;SimpleImputer.fit=original_fit
        need(report==e["results"],"M3_AUDIT_SERVED_RESULT_MISMATCH")
        pd.testing.assert_frame_equal(hold,test_X);pd.testing.assert_series_equal(yhold,test_y)
        need(len(hold)==want["holdout_rows"] and len(set(hold.index))==len(hold),"M3_VERIFIED_HOLDOUT")
        dev=frame.drop(index=hold.index);dev_idx=set(map(int,dev.index))
        dev_split=set(dev[split]);test_split=set(frame.loc[hold.index,split])
        need(not dev_split&test_split and len(dev)==want["train_rows"],"M3_ACTUAL_MEMBERSHIP")
        need(cv_calls==[want["folds"]]*2 and len(fold_sets)==want["folds"]*2 and fold_sets[:want["folds"]]==fold_sets[want["folds"]:] and all(set(a+b)<=dev_idx for a,b in fold_sets),"M3_ACTUAL_CV_CALLS")
        if strategy=="group":
            need(len(dev_split)==8 and len(test_split)==2,"M3_ACTUAL_GROUPS")
        else:
            need(max(dev_split)<min(test_split) and len(dev_split)==28 and len(test_split)==7,"M3_ACTUAL_TIME")
            need([len(x[0]) for x in fold_sets[:3]]==[14,28,42] and all(len(x[1])==14 for x in fold_sets),"M3_TIME_FOLD_COUNTS")
        # Every actual numeric/categorical imputer fit must correspond exactly
        # to one CV training partition or the final development set.
        expected=collections.Counter(frozenset(t) for t,_ in fold_sets)
        expected[frozenset(dev_idx)]+=1
        need(collections.Counter(frozenset(i) for s,i in fits if s=="mean")==expected,"M3_ACTUAL_NUMERIC_FITS")
        if kind=="classification":
            need(collections.Counter(frozenset(i) for s,i in fits if s=="constant")==expected,"M3_ACTUAL_CATEGORICAL_FITS")
        else:need(not any(s=="constant" for s,_ in fits),"M3_UNEXPECTED_CATEGORICAL_FIT")
        pp=saved.named_steps["preprocessor"].named_transformers_
        num=pp["numeric"].named_steps["imputer"]
        names=list(num.feature_names_in_)
        for name,v in zip(names,num.statistics_):
            need(close_number(float(v),statistics.fmean(dev[name].dropna()),1e-8),"M3_SAVED_IMPUTER_STATS")
        if kind=="regression":
            need(names==["Balance"] and close_number(float(num.statistics_[0]),28,1e-8) and e["results"]["input_schema"][0]["max"]==55 and e["results"]["baseline_reference"]==182.5,"M3_SAVED_HOLDOUT_CANARY")
            need(list(hold.index)==list(range(56,70)),"M3_ISO_HOLDOUT_MEMBERSHIP")
        else:
            cat=pp["categorical"].named_steps
            need(cat["imputer"].strategy=="constant" and cat["imputer"].statistics_[0]==engine.CATEGORICAL_MISSING_MARKER and set(cat["encoder"].categories_[0])==set(dev["Region"].dropna()),"M3_SAVED_CATEGORY_VOCABULARY")
            need(set(names)=={"incident_hour_of_the_day","number_of_vehicles_involved","premium"} and e["results"]["baseline_reference"] in ("N","Y") and int((yhold=="N").sum())==8 and int((yhold=="Y").sum())==8,"M3_SAVED_CLASS_BASELINE")
        pred=saved.predict(hold);audit_pred=pipes[key].predict(test_X)
        if kind=="classification":need(np.array_equal(pred,audit_pred),"M3_REPRODUCED_CLASSES")
        else:need(np.allclose(pred,audit_pred,rtol=0,atol=1e-8),"M3_REPRODUCED_REGRESSION")
        stored=e["final_results"]["evaluation_rows"]
        need(len(stored)==len(pred) and all((r["actual"]==engine.native(a) and r["predicted"]==engine.native(b)) for r,a,b in zip(stored,yhold,pred)),"M3_VERIFIED_EVALUATION_ROWS")
        if kind=="classification":
            scores=saved.predict_proba(hold)[:,1]
            positives=[float(p) for p,a in zip(scores,yhold) if a=="Y"];negatives=[float(p) for p,a in zip(scores,yhold) if a=="N"]
            need(len(positives)==len(negatives)==8 and all(math.isfinite(x) and 0<=x<=1 for x in positives+negatives),"M3_AUC_INPUT")
            auc=sum(1 if p>n else .5 if p==n else 0 for p in positives for n in negatives)/64
            need(close_number(e["final_results"]["roc_auc"],auc),"M3_INDEPENDENT_AUC")
        marker("AUDIT",status="PASS",task=kind,train_rows=len(dev),test_rows=len(hold),cv_calls=len(cv_calls),folds=want["folds"],numeric_fits=sum(s=="mean" for s,_ in fits),categorical_fits=sum(s=="constant" for s,_ in fits),verified_artifact=True,actual_membership=True)

def _sequence(root,python,node,scratch,*,admitted=False,deadline=0):
    need(admitted and os.environ.get("SHEA_SCOPE")==SCOPE,"DISARMED_NO_FULL_STACK_ACTIVATION")
    need(time.monotonic()<deadline,"WITNESS_DEADLINE")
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
    wire=Wire((cap1,cap2),deadline);children=[];started=[];pid=None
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
        children.append((c,"backend"));started.append((c,"backend"));return c
    def start_vite(e,label):
        no_listener(5173)
        c=Child([str(node),"--input-type=module","-e",VITE_DRIVER],root/"frontend",e,run/(label+".log"),stdin=True)
        children.append((c,"vite"));started.append((c,"vite"));return c
    def ready(child,port,witness):
        wait_ready(child,port,witness,deadline)
    def pairing(mode,cap):
        return {**env,"PILOTODIN_HOME":str(home),"PILOTODIN_SERVER_MODE":"dev","PILOTODIN_NETWORK_MODE":mode,"PILOTODIN_DEV_PORT":"8000","PILOTODIN_DEV_ORIGIN":ORIGIN,"PILOTODIN_DEV_CAPABILITY":cap,"VITE_PILOTODIN_AUTH_DEV":"1","PILOTODIN_DESKTOP_ALLOW_DEV":"0"}
    def read_chart(mode,query="x=Region&y=Units&kind=bar&aggregation=sum"):
        return wire.data("/api/projects/"+pid+"/explore/chart?"+query,mode)
    def assert_reads(mode):
        health_ok(wire.data("/api/health",mode),mode);settings_ok(wire.data("/api/ai/settings",mode),mode)
        project_ok(wire.data("/api/projects",mode),pid);chart_ok(read_chart(mode))
    def stop(c,kind):
        rc=c.stop(kind,deadline);no_listener(5173 if kind=="vite" else 8000);children.remove((c,kind));return rc
    mode="local-only"
    import statistics
    from urllib.parse import urlencode
    from html.parser import HTMLParser
    f=fixtures();raw={k:fixture_csv(v) for k,v in f.items()}
    projects={};experiments={};reports={};original_files={};diagnostic=diagnostics();normal_complete=False
    def request(path,expected=200,body=None,binary=False):
        kw={} if body is None else {"method":"POST","headers":(("X-PilotODIN-Dev-Request","1"),("Origin",ORIGIN),("Content-Type","application/json")),"body":canonical(body)}
        code,h,data=wire.front(path,mode,**kw)
        if code!=expected:
            marker("HTTP_MISMATCH",expected=expected,actual=code,path_kind=path.split("/")[-1].split("?")[0][:40]);raise Stop("M3_HTTP_STATUS")
        return data if binary else strict_json(data)
    def get_project(p):return request("/api/projects/"+p)
    def upload(k):
        item=f[k];name=item["filename"]
        boundary="M3SyntheticBoundary"
        payload=(("--"+boundary+'\r\nContent-Disposition: form-data; name="file"; filename="'+name+'"\r\nContent-Type: text/csv\r\n\r\n').encode()+raw[k]+("\r\n--"+boundary+"--\r\n").encode())
        p=wire.data("/api/projects",mode,201,method="POST",headers=(("X-PilotODIN-Dev-Request","1"),("Origin",ORIGIN),("Content-Type","multipart/form-data; boundary="+boundary)),body=payload)
        need(re.fullmatch(r"[0-9a-f]{32}",p["id"]) and p["profile"]["rows"]==len(item["rows"]),"M3_IMPORT")
        projects[k]=p["id"]
    def path(p,s):return "/api/projects/"+p+s
    def epath(e,s=""):return "/api/experiments/"+e+s
    def body_for(k):
        a=f[k]["expected"] if k!="chronology_boundary_negative" else f["regression"]["expected"]
        classifier=k=="classification"
        return {"target":a["target"],"task":"classification" if classifier else "regression","models":["logistic_regression" if classifier else "linear_regression"],"excluded_features":a.get("excluded_features",[]),"split_strategy":"group" if classifier else "time","split_column":a["split_column"],"expected_quality_version":0,"numeric_imputation":"mean","categorical_imputation":"constant","max_duration_seconds":120}
    def train(k,failed=False):
        p=projects[k];body=body_for(k)
        queued=request(path(p,"/experiments"),202,body);eid=queued["id"]
        need(re.fullmatch(r"[0-9a-f]{32}",eid) and queued["status"]=="queued","M3_QUEUE")
        experiments[k]=eid  # Record custody before checking any terminal predicate.
        limit=min(deadline-100,time.monotonic()+100)
        while True:
            row=request(epath(eid));status=row["status"]
            if status not in ("queued","running"):break
            if time.monotonic()>=limit:
                marker("TRAINING_DIAGNOSTIC",**diagnostic.training_projection(k,row))
                raise Stop("M3_TRAIN_DEADLINE")
            time.sleep(1)
        projection=diagnostic.training_projection(k,row)
        marker("TRAINING_DIAGNOSTIC",**projection)
        # A complete original terminal message is private runner-only evidence.
        # Never print raw error/detail/path/capability strings in public logs.
        private_diagnostic(run,k+"-terminal",{"error":row.get("error"),"progress":row.get("progress"),"status":status,"control":row.get("control")})
        need(row["project_id"]==p and row["dataset_version"]==0 and row["selected_model"] is None,"M3_TRAIN_BINDING")
        need(projection["terminal"] and projection["history_valid"] and projection["cooperative"] and projection["error_bounded"],"M3_TRAINING_RECEIPT")
        if failed:
            need(status=="failed" and projection["error_category"]=="EQUAL_TIME_BOUNDARY" and projection["error_class"]=="ValueError","M3_BOUNDARY_REFUSAL")
        else:
            need(status=="completed" and row["error"] is None,"M3_TRAIN_FAILED")
            a=f[k]["expected"];r=row["results"]
            need(r["train_rows"]==a["train_rows"] and r["test_rows"]==a["holdout_rows"] and r["folds"]==a["folds"] and r["features"]==a["features"] and [x["name"] for x in r["input_schema"]]==a["features"] and len(r["models"])==1 and r["models"][0]["status"]=="ready","M3_TRAIN_SHAPE")
            need(row["config"]["numeric_imputation"]=="mean" and row["config"]["categorical_imputation"]=="constant","M3_TRAIN_CONFIG")
        return row
    def metric_check(k,final):
        expected=f[k]["expected"]; rows=final["evaluation_rows"]
        need(len(rows)==final["sample_count"]==expected["holdout_rows"],"M3_EVALUATION_ROWS")
        if k=="classification":
            classes=["N","Y"];matrix=[[sum(r["actual"]==a and r["predicted"]==b for r in rows) for b in classes] for a in classes]
            need(sum(map(sum,matrix))==16 and [sum(r) for r in matrix]==[8,8] and final["class_labels"]==classes and final["confusion_matrix"]==matrix,"M3_CONFUSION")
            f1=[];prec=[];rec=[]
            for i in range(2):
                tp=matrix[i][i];fp=matrix[1-i][i];fn=matrix[i][1-i]
                f1.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
                prec.append(tp/(tp+fp) if tp+fp else 0);rec.append(tp/(tp+fn) if tp+fn else 0)
                need(final["class_report"][i]["label"]==classes[i] and final["class_report"][i]["support"]==8 and close_number(final["class_report"][i]["f1"],f1[i]) and close_number(final["class_report"][i]["precision"],prec[i]) and close_number(final["class_report"][i]["recall"],rec[i]),"M3_CLASS_REPORT")
            for key,v in (("accuracy",sum(matrix[i][i] for i in range(2))/16),("f1_macro",statistics.mean(f1)),("precision_macro",statistics.mean(prec)),("recall_macro",statistics.mean(rec))):
                need(close_number(final[key],v),"M3_CLASS_METRIC")
            baseline=1/3;primary=final["f1_macro"];beats=primary>round(baseline,5)
            need(final["baseline_test_label"]=="Macro F1","M3_CLASS_BASELINE_LABEL")
        else:
            a=[r["actual"] for r in rows];b=[r["predicted"] for r in rows]
            need(a==[100+3*i for i in range(56,70)] and all(type(x) in (int,float) and math.isfinite(x) for x in b),"M3_REGRESSION_ACTUALS")
            errors=[x-y for x,y in zip(a,b)];ss=sum((x-statistics.mean(a))**2 for x in a)
            for key,v in (("mae",statistics.mean(map(abs,errors))),("rmse",math.sqrt(statistics.mean(x*x for x in errors))),("r2",1-sum(x*x for x in errors)/ss)):
                need(close_number(final[key],v),"M3_REGRESSION_METRIC")
            baseline=105;primary=final["mae"];beats=primary<baseline
            need(final["baseline_test_label"]=="MAE","M3_REGRESSION_BASELINE_LABEL")
        need(close_number(final["baseline_test_metric"],baseline) and final["beats_heldout_baseline"] is beats and isinstance(final["reliability"]["message"],str),"M3_BASELINE")
        need(final["reliability"]["level"]=="warning" and any("held-out observations" in x for x in final["reliability"]["issues"]),"M3_SMALL_SAMPLE_RELIABILITY")
        if not beats:need(any("held-out test set" in x for x in final["reliability"]["issues"]),"M3_BASELINE_RELIABILITY")
    def select(k):
        p=projects[k];eid=experiments[k];key=body_for(k)["models"][0]
        request(epath(eid,"/predict"),409,{"values":{}})
        need(not any(x["id"]==eid for x in request(path(p,"/report-evidence"))),"M3_UNSELECTED_EVIDENCE")
        result=request(epath(eid,"/select"),200,{"model_key":key})
        need(result["selected_model"]==key and result==request(epath(eid,"/select"),200,{"model_key":key}),"M3_SELECTION_IDEMPOTENT")
        request(epath(eid,"/select"),409,{"model_key":"decision_tree"})
        metric_check(k,result["final_results"])
        return result
    valid={"incident_hour_of_the_day":12,"number_of_vehicles_involved":1,"premium":465,"Region":"Gauteng"}
    def predict(k,values,status=200):
        return request(epath(experiments[k],"/predict"),status,{"values":values})
    def prediction_checks():
        p=predict("classification",valid)
        need(p["experimental_only"] is True and p["prediction"] in ("N","Y") and p["dataset_version"]==0 and p["probability_estimates_calibrated"] is False,"M3_PREDICTION")
        probs=p["probabilities"];need(len(probs)==2 and {x["class"] for x in probs}=={"N","Y"} and all(type(x["probability"]) in (float,int) and math.isfinite(x["probability"]) and 0<=x["probability"]<=1 for x in probs) and close_number(sum(x["probability"] for x in probs),1) and "Do not use this prediction for real decisions" in p["warning"],"M3_PROBABILITIES")
        for field,bad in (("incident_hour_of_the_day",25),("number_of_vehicles_involved",-1),("number_of_vehicles_involved",1.5),("UNKNOWN_FEATURE",1)):
            predict("classification",{**valid,field:bad},422)
        warned=predict("classification",{**valid,"premium":None,"Region":"UnseenFixture"})
        need(any("training-fitted imputation" in x for x in warned["input_warnings"]) and any("not observed during training" in x for x in warned["input_warnings"]),"M3_COMPATIBILITY_WARNINGS")
        r=predict("regression",{"Balance":28})
        need(r["experimental_only"] is True and r["dataset_version"]==0 and type(r["prediction"]) in (int,float) and math.isfinite(r["prediction"]) and "Do not use this prediction for real decisions" in r["warning"],"M3_REGRESSION_PREDICT")
        return p,r
    def chart_save(version):
        p=projects["classification"]
        saved=request(path(p,"/explore/saved"),201,{"title":"M3 synthetic region premium","expected_version":version,"x":"Region","y":"premium","kind":"bar","aggregation":"sum"})
        chart=saved["snapshot"]["chart"]
        wanted=collections.defaultdict(int)
        for row in f["classification"]["rows"]:
            if row[4] is not None:wanted[row[5].strip() if version else row[5]]+=row[4]
        need(saved["dataset_version"]==version and chart["version"]==version and not chart["sampled"] and not chart["truncated"] and {x["label"]:x["value"] for x in chart["data"]}==dict(wanted),"M3_CHART")
        return saved
    def report_save(p,ids,report_id=None):
        payload={"title":"M3 synthetic model assessment","narrative":"Experimental synthetic fixture only. Gate C remains unverified. Not for real decisions.","evidence_ids":ids}
        route=path(p,"/reports") if report_id is None else "/api/reports/"+report_id+"/revisions"
        saved=request(route,201,payload)
        need(saved["project_id"]==p and [a["id"] for a in saved["evidence"]]==ids,"M3_REPORT_EVIDENCE_ORDER")
        return saved
    class TextParser(HTMLParser):
        def __init__(self):super().__init__();self.parts=[];self.hidden=0
        def handle_starttag(self,tag,attrs):
            if tag in ("style","script"):self.hidden+=1
        def handle_endtag(self,tag):
            if tag in ("style","script"):self.hidden-=1
        def handle_data(self,data):
            if not self.hidden:self.parts.append(data)
    def report_check(r,k,final,versions,chart=None):
        from tools.pdf_test_inspection import inspect_pdf
        need(r["dataset_versions"]==versions and "evaluation_rows" not in json.dumps(r) and "confusion_matrix" not in json.dumps(r),"M3_REPORT_SCOPE")
        e=next(x for x in r["evidence"] if x["operation"]=="model_evaluation")
        need(e["id"]==experiments[k] and e["dataset_version"]==0,"M3_REPORT_MODEL_BINDING")
        if chart is not None:
            need([a["id"] for a in r["evidence"]]==[experiments[k],chart["id"]],"M3_REPORT_CHART_BINDING")
            exhibit=r["evidence"][1];plot=chart["snapshot"]["chart"]
            need(exhibit["operation"]=="explore_snapshot" and exhibit["dataset_version"]==chart["dataset_version"] and exhibit["params"]["source_snapshot_sha256"]==chart["sha256"] and exhibit["result"]["summary"]["Source snapshot SHA-256"]==chart["sha256"] and exhibit["result"]["data"]==plot["data"] and isinstance(exhibit["result"].get("visual"),dict),"M3_REPORT_CHART_PROVENANCE")
        else:need(len(r["evidence"])==1,"M3_REPORT_MODEL_ONLY")
        summary=e["result"]["summary"]
        measures={"Held-out accuracy (fraction)":"accuracy","Held-out macro F1":"f1_macro","Held-out simple baseline":"baseline_test_metric"} if k=="classification" else {"Held-out MAE (target units)":"mae","Held-out RMSE (target units)":"rmse","Held-out simple baseline":"baseline_test_metric"}
        measures.update({"Held-out macro precision":"precision_macro","Held-out macro recall":"recall_macro","Held-out ROC AUC":"roc_auc"} if k=="classification" else {"Held-out R²":"r2"})
        measures.update({"Development CV score":"cv_score","Development CV baseline":"baseline_cv","Held-out observations":"sample_count"})
        for label,key in measures.items():need(summary[label]==final[key],"M3_REPORT_METRIC")
        need(summary["Reliability assessment"]==final["reliability"]["message"] and summary["Outperforms held-out baseline"] is final["beats_heldout_baseline"] and e["params"]["evaluation_projection_sha256"]==sha(json.dumps(e["result"],sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode("utf-8")),"M3_REPORT_PROJECTION")
        endpoint="/api/reports/"+r["id"]+"/export/"
        h=request(endpoint+"html?revision="+str(r["revision"]),binary=True)
        pdf=request(endpoint+"pdf?revision="+str(r["revision"]),binary=True)
        parser=TextParser();parser.feed(h.decode("utf-8"));ht=" ".join(" ".join(parser.parts).split())
        pt=" ".join(" ".join(p.text for p in inspect_pdf(pdf)).split())
        for txt in (ht,pt):
            need("M3 synthetic model assessment" in txt and "Gate C remains unverified" in txt and "evaluation_rows" not in txt,"M3_REPORT_CAUTION")
            for label,key in measures.items():
                # Check adjacent metric name/value in independently extracted text.
                need(re.search(re.escape(label)+r"\s+"+re.escape(str(final[key]))+r"(?:\s|$)",txt) is not None,"M3_REPORT_NUMERIC_PARITY")
            if len(versions)>1:need("Cross-version report" in txt and "v0" in txt and "v1" in txt,"M3_REPORT_VERSION_LABELS")
        return sha(h)
    def db_check(final=False):
        with existing_maintenance_workspace(str(home)) as (owned,verify):
            verify()
            db=owned/"pilotodin.sqlite3";digest=sha(stable_bytes(db))
            need(not any((owned/("pilotodin.sqlite3"+s)).exists() for s in ("-wal","-shm","-journal")),"M3_DB_SIDECARS")
            with contextlib.closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=2)) as con:
                con.execute("PRAGMA query_only=ON")
                need(con.execute("PRAGMA quick_check").fetchall()==[("ok",)],"M3_DB_INTEGRITY")
                rows=con.execute("SELECT id,filename,dataset_path FROM projects").fetchall()
                need(len(rows)==4,"M3_PROJECT_COUNT")
                byid={p:k for k,p in projects.items()};paths=set()
                for p,name,dataset in rows:
                    k=byid[p];file=Path(dataset)
                    need(name==f[k]["filename"] and file.parent==owned/"datasets" and file.resolve()==file and stable_bytes(file)==raw[k],"M3_ORIGINAL_BYTES")
                    paths.add(file)
                need(set((owned/"datasets").iterdir())==paths,"M3_ORIGINAL_INVENTORY")
                need(set(con.execute("SELECT project_id,original_sha256,current_version FROM quality_state").fetchall())=={(p,sha(raw[k]),int(final and k=="classification")) for k,p in projects.items()},"M3_QUALITY_STATE")
                actual=con.execute("SELECT id,project_id,status,config,selected_model,results,final_results FROM experiments").fetchall()
                need(len(actual)==3,"M3_EXPERIMENT_COUNT")
                good={experiments[k] for k in ("classification","regression")}
                need({r[0] for r in actual if r[2]=="completed"}==good and {r[0] for r in actual if r[2]=="failed"}=={experiments["chronology_boundary_negative"]},"M3_TERMINAL_WORKERS")
                ledger=con.execute("SELECT experiment_id,project_id,quality_version,source_sha256,config_sha256,runtime_json,manifest_json,state FROM model_publications_v1").fetchall()
                need(len(ledger)==2 and {r[0] for r in ledger}==good,"M3_MODEL_LEDGER")
                byexp={r[0]:r for r in actual}
                manifests={}
                for eid,p,version,source,digest_cfg,runtime,manifest,state in ledger:
                    exp=byexp[eid];k=byid[p];key=body_for(k)["models"][0]
                    need(state=="committed" and version==0 and source==sha(raw[k]) and digest_cfg==sha(canonical(json.loads(exp[3]))) and exp[1]==p and exp[4]==key,"M3_MODEL_BINDING")
                    versions=json.loads(runtime);need(versions=={"python":"3.11","joblib":"1.6.0","scikit-learn":"1.9.1","numpy":"2.4.6","scipy":"1.17.1","pandas":"2.3.3"},"M3_MODEL_RUNTIME")
                    files=json.loads(manifest);directory=owned/"models"/eid
                    need(directory.resolve()==directory and not directory.is_symlink() and set(files)=={key+".joblib","test_set.joblib"} and {x.name for x in directory.iterdir()}==set(files),"M3_MODEL_INVENTORY")
                    for name,metadata in files.items():
                        data=stable_bytes(directory/name);need(metadata=={"sha256":sha(data),"size":len(data)},"M3_MODEL_FILE_HASH")
                    manifests[eid]=files
                need({x.name for x in (owned/"models").iterdir()}==good,"M3_MODEL_DIRS")
                # Original source publication and quality action custody, not just raw bytes.
                imports=con.execute("SELECT subject_id,sha256,expected_bytes,state FROM artifact_publications_v1").fetchall()
                need(len(imports)==4 and set(imports)=={(p,sha(raw[k]),len(raw[k]),"committed") for k,p in projects.items()},"M3_IMPORT_PUBLICATIONS")
                actions=con.execute("SELECT project_id,kind,column_name,affected_rows FROM quality_actions").fetchall()
                need(actions==([(projects["classification"],"trim_whitespace","Region",5)] if final else []),"M3_QUALITY_ACTION")
                rr=con.execute("SELECT report_id,number,snapshot_json,content_sha256 FROM report_revisions_v1").fetchall()
                need(len(rr)==(3 if final else 2) and all(sha(x[2].encode("utf-8"))==x[3] for x in rr),"M3_REPORT_LEDGER")
                need(all(r[2] not in ("queued","running") for r in actual),"M3_WORKER_SETTLEMENT")
            need(sha(stable_bytes(db))==digest and not any((owned/("pilotodin.sqlite3"+s)).exists() for s in ("-wal","-shm","-journal")),"M3_READ_ONLY_DB")
            for name in ("export_tmp","backend-temp"):
                d=owned/name
                need(not d.exists() or (d.resolve()==d and d.is_dir() and not any(d.iterdir())),"M3_SCRATCH_REMAINS")
            verify()
        return manifests
    try:
        no_listener(8000);no_listener(5173)
        e=pairing(mode,cap1);b=start_backend(e,"m3-backend");ready(b,8000,"Uvicorn running on http://127.0.0.1:8000")
        v=start_vite(e,"m3-vite");ready(v,5173,"NI06_VITE_READY")
        health_ok(request("/api/health"),mode);settings_ok(request("/api/ai/settings"),mode)
        need(request("/api/projects")==[],"M3_FRESH")
        for k in f:upload(k)
        need(len(set(projects.values()))==4,"M3_PROJECT_ISOLATION")
        for k in ("classification","regression","abstention"):
            p=projects[k];q=request(path(p,"/target-opportunities?expected_version=0"))
            need(q["version"]==0 and q["business_context_state"]=="unverified","M3_TARGET_CONTEXT")
            if k=="abstention":need(q["abstained"] is True and q["suggestions"]==[],"M3_ABSTAIN")
            else:
                target=f[k]["expected"]["target"]
                need(q["abstained"] is False and any(x["column"]==target and x["safe_to_train_automatically"] is False for x in q["suggestions"]+q["other_reviewable"]),"M3_TARGET_REVIEW")
                prep=request(path(p,"/preparation?"+urlencode({"target":target,"expected_version":0})))
                need(prep["target"]==target and prep["quality_version"]==0 and prep["task"]==k,"M3_PREPARE")
                if k=="classification":need({"claim_id","Final_Result_After"}<=set(prep["high_risk_features"]),"M3_FEATURE_RISKS")
                request(path(p,"/target-opportunities/inspect?"+urlencode({"column":target,"expected_version":0})))
            request(path(p,"/target-opportunities?expected_version=1"),409)
            need(get_project(p)["experiments"]==[],"M3_NO_AUTO_TRAIN")
        g=projects["classification"];t=projects["regression"];body=body_for("classification")
        for variant in ({**body,"split_column":body["target"]},{**body,"excluded_features":[]},{**body,"task":"regression"}):
            request(path(g,"/experiments"),422,variant)
        need(get_project(g)["experiments"]==[],"M3_NEGATIVE_NO_WRITE")
        marker("M3_1",status="PASS",projects=4,abstained=True,pre_admission_denials=3)
        train("classification");train("regression");train("chronology_boundary_negative",True)
        selected={k:select(k) for k in ("classification","regression")}
        first_predictions=prediction_checks()
        chart0=chart_save(0);report0=report_save(g,[experiments["classification"],chart0["id"]])
        reportt=report_save(t,[experiments["regression"]])
        hashes={k:report_check(r,k,selected[k]["final_results"],[0],chart0 if k=="classification" else None) for k,r in (("classification",report0),("regression",reportt))}
        request(path(t,"/reports"),403,{"title":"M3 foreign evidence","narrative":"Synthetic only.","evidence_ids":[experiments["classification"]]})
        before={k:request(epath(experiments[k])) for k in ("classification","regression")}
        stop(v,"vite");stop(b,"backend")
        manifests=db_check()
        # Dedicated isolated verification process, not a modified served app.
        # Receives only generated IDs and normal private serving env.
        ie={**pairing(mode,cap2),"SHEA_SCOPE":SCOPE,"NI06_RUNTIME_ADMISSION":"PASS","GITHUB_ACTIONS":"true","RUNNER_ENVIRONMENT":"github-hosted","RUNNER_TEMP":str(runner)}
        audit=Child([str(python),"-I","-B",str(Path(__file__).resolve()),"--inspect",str(root),experiments["classification"],experiments["regression"]],root,ie,run/"m3-inspector.log")
        children.append((audit,"inspector"));started.append((audit,"inspector"))
        until=min(deadline-80,time.monotonic()+120)
        while audit.p.poll() is None and time.monotonic()<until:time.sleep(.05)
        need(audit.p.poll() is not None,"M3_INSPECTOR_SETTLEMENT_UNKNOWN")
        ast=await_settlement(audit.settlement_state,min(deadline,time.monotonic()+10))
        records=[]
        for line in audit.data.decode("utf-8",errors="replace").splitlines():
            if line.startswith("M3 AUDIT "):
                records.append(strict_json(line.split(" ",2)[2]))
                print(line,flush=True)
        need(audit.p.returncode==0 and len(records)==2 and [x["task"] for x in records]==["classification","regression"] and all(x["status"]=="PASS" and x["verified_artifact"] is True for x in records),"M3_INSPECTOR_FAILED")
        marker("INSPECTOR_SETTLED",status="PASS",direct_exit=0,**ast)
        children.remove((audit,"inspector"))
        need(db_check()==manifests,"M3_AUDIT_MUTATED_MODEL")
        marker("M3_2",status="PASS",train=64,test=16,groups=10,folds=5)
        marker("M3_3",status="PASS",train=56,test=14,folds=3,boundary_refused=True)
        marker("M3_4",status="PASS",macro_f1=selected["classification"]["final_results"]["f1_macro"],classification_baseline=0.33333,mae=selected["regression"]["final_results"]["mae"],regression_baseline=105)
        marker("M3_5",status="PASS",experimental_only=True,invalid_refusals=4,warnings=True)
        e=pairing(mode,cap2);b=start_backend(e,"m3-reopen-backend");ready(b,8000,"Uvicorn running on http://127.0.0.1:8000")
        v=start_vite(e,"m3-reopen-vite");ready(v,5173,"NI06_VITE_READY")
        health_ok(request("/api/health"),mode)
        for k in before:
            row=request(epath(experiments[k]))
            need(all(row[x]==before[k][x] for x in ("config","results","selected_model","final_results","dataset_version","current_version","is_stale")),"M3_REOPEN_MODEL")
        need((predict("classification",valid),predict("regression",{"Balance":28}))==first_predictions,"M3_REOPEN_PREDICTIONS")
        quality=request(path(g,"/quality"));issue=next(x for x in quality["issues"] if x["kind"]=="whitespace" and x["column"]=="Region")
        receipt=request(path(g,"/quality/proposals"),200,{"operation":"approve","expected_version":0,"issue_id":issue["id"]})
        need(receipt["changed_cells"]==5,"M3_TRIM_PREVIEW")
        result=request(path(g,"/quality/commit"),200,{k:receipt[k] for k in ("proposal_id","proposal_hash")})
        need(result["version"]==1,"M3_TRIM_COMMIT")
        historical=request(epath(experiments["classification"]))
        need(historical["is_stale"] is True and historical["current_version"]==1 and historical["dataset_version"]==0 and historical["final_results"]==selected["classification"]["final_results"],"M3_HISTORICAL")
        predict("classification",valid,409);request(epath(experiments["classification"],"/select"),409,{"model_key":"logistic_regression"});request(path(g,"/experiments"),409,body)
        need(len(get_project(g)["experiments"])==1 and get_project(projects["abstention"])["experiments"]==[],"M3_NO_RETRAIN")
        marker("M3_6",status="PASS",version=1,stale_refusals=3,reopened=True)
        chart1=chart_save(1)
        r2=report_save(g,[experiments["classification"],chart1["id"]],report0["id"])
        need(r2["revision"]==2 and r2["has_historical_evidence"] is True and r2["dataset_versions"]==[0,1],"M3_CROSS_VERSION_REPORT")
        previous=request("/api/reports/"+report0["id"]+"?revision=1")
        need(previous["content_sha256"]==report0["content_sha256"] and previous["evidence"]==report0["evidence"] and report_check(previous,"classification",selected["classification"]["final_results"],[0],chart0)==hashes["classification"],"M3_FROZEN_REPORT")
        report_check(r2,"classification",selected["classification"]["final_results"],[0,1],chart1)
        tr=request("/api/reports/"+reportt["id"]+"?revision=1")
        need(tr["content_sha256"]==reportt["content_sha256"] and report_check(tr,"regression",selected["regression"]["final_results"],[0])==hashes["regression"],"M3_REGRESSION_REPORT_PERSIST")
        marker("M3_7",status="PASS",report_revisions=3,cross_version=True,html_pdf_numeric_parity=True)
        stop(v,"vite");stop(b,"backend")
        need(db_check(True)==manifests and not children,"M3_FINAL_MODEL_PRESERVATION")
        no_listener(8000);no_listener(5173)
        marker("M3_8",status="PASS",originals=4,models=2,report_revisions=3,terminal_experiments=3)
        marker("COMPLETE",status="PASS",cases=8,requests=wire.requests,acceptance_credit=0)
        normal_complete=True
    finally:
        # Retain first failure; no forced signals or second stop requests.
        for c,kind in reversed(children):
            try:
                if kind!="inspector" and c.p.poll() is None and not getattr(c,"stop_requested",False):
                    c.stop(kind,deadline+120)
                state=c.settlement_state()
                if c.p.poll() is None or state["group_gone"] is not True or state["reader_alive"] or state["capture_error"] or state["overflow"]:
                    marker("SETTLEMENT_UNKNOWN",kind=kind,label=c.log.stem,direct_exit=c.p.poll(),**state)
            except BaseException:
                marker("SETTLEMENT_UNKNOWN",kind=kind,label=c.log.stem)
        if not normal_complete:
            # Failure-path evidence is independent of the full success oracle.
            # Do not acquire a lease or read DB bytes while any child is unresolved.
            try:
                settled=all(c.p.poll() is not None and c.settlement_state()["group_gone"] is True and not c.settlement_state()["reader_alive"] and not c.settlement_state()["capture_error"] and not c.settlement_state()["overflow"] for c,_ in started)
                no_listener(8000);no_listener(5173)
                need(settled,"M3_FAILURE_CHILD_UNKNOWN")
                if not home.exists():
                    need(not home.is_symlink(),"M3_FAILURE_HOME_REDIRECT")
                    marker("FAILURE_CUSTODY",status="OBSERVED",started=len(started),groups_gone=True,ports_free=True,workspace="NOT_CREATED",scratch_removed=False)
                else:
                    with existing_maintenance_workspace(str(home)) as (owned,verify):
                        verify()
                        db=owned/"pilotodin.sqlite3";before=sha(stable_bytes(db))
                        need(not any((owned/("pilotodin.sqlite3"+s)).exists() for s in ("-wal","-shm","-journal")),"M3_FAILURE_DB_SIDECARS")
                        with contextlib.closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=2)) as con:
                            con.execute("PRAGMA query_only=ON")
                            need(con.execute("PRAGMA quick_check").fetchall()==[("ok",)],"M3_FAILURE_DB_INTEGRITY")
                            p=con.execute("SELECT id,filename,dataset_path FROM projects LIMIT 5").fetchall()
                            known={v:k for k,v in projects.items()};originals=0
                            for ident,name,value in p:
                                k=known.get(ident);file=Path(value)
                                if k is not None and name==f[k]["filename"] and file.parent==owned/"datasets" and file.resolve()==file and stable_bytes(file)==raw[k]:originals+=1
                            r=con.execute("SELECT status,COUNT(*) FROM experiments GROUP BY status").fetchall()
                            s=con.execute("SELECT state,COUNT(*) FROM model_publications_v1 GROUP BY state").fetchall()
                            states={"queued","running","completed","failed","cancelled","timed_out"}
                            publications={"intent","staged","publishing","committed","interrupted","blocked"}
                            need(all(k in states and type(v) is int and 0<v<=4 for k,v in r) and all(k in publications and type(v) is int and 0<v<=4 for k,v in s),"M3_FAILURE_STATE_UNKNOWN")
                            worker_counts=dict(r);publication_counts=dict(s)
                        need(sha(stable_bytes(db))==before and not any((owned/("pilotodin.sqlite3"+s)).exists() for s in ("-wal","-shm","-journal")),"M3_FAILURE_DB_MUTATED")
                        verify()
                        modeldir=owned/"models"
                        need(modeldir.resolve()==modeldir and modeldir.is_dir() and not modeldir.is_symlink(),"M3_FAILURE_MODEL_DIRECTORY")
                        names=list(modeldir.iterdir());need(len(names)<=8,"M3_FAILURE_MODEL_INVENTORY")
                        # Count only; no file names/bytes or raw error are exported.
                        safe_names=all(re.fullmatch(r"[a-f0-9]{32}(?:\.publishing)?",x.name) and not x.is_symlink() and x.is_dir() for x in names)
                        unknown_worker=any(worker_counts.get(x,0) for x in ("queued","running"))
                        unknown_publication=any(publication_counts.get(x,0) for x in ("intent","staged","publishing","blocked"))
                        marker("FAILURE_CUSTODY",status="OBSERVED" if originals==len(p)==len(projects) and not unknown_worker and not unknown_publication and safe_names else "UNKNOWN",started=len(started),groups_gone=True,ports_free=True,workspace="LEASE_READ_ONLY",originals_verified=originals,project_count=len(p),worker_counts=worker_counts,publication_counts=publication_counts,model_directories=len(names),safe_directory_names=safe_names,scratch_removed=False)
            except BaseException as exc:
                code=str(exc) if isinstance(exc,Stop) and re.fullmatch(r"[A-Z0-9_]+",str(exc)) else type(exc).__name__
                marker("FAILURE_CUSTODY",status="UNKNOWN",code=code,scratch_removed=False)
        # No scratch deletion on failure. Private logs remain only in the disposable runner.

if __name__=="__main__":
    try:
        need(ACTIVATION_READY and os.environ.get("SHEA_SCOPE")==SCOPE and os.environ.get("NI06_RUNTIME_ADMISSION")=="PASS","M3_DISARMED")
        if len(sys.argv)==4 and sys.argv[1]=="--diagnose":
            engine_diagnostic(*sys.argv[2:])
        elif len(sys.argv)==5 and sys.argv[1]=="--inspect":
            inspect_models(*sys.argv[2:])
        else:
            need(len(sys.argv)==6 and sys.argv[1]=="--admitted","M3_ARGUMENTS")
            _sequence(*sys.argv[2:],admitted=True,deadline=float(os.environ["NI06_WITNESS_DEADLINE"]))
    except BaseException as e:
        print("M3_STOP "+(str(e) if isinstance(e,Stop) and re.fullmatch(r"[A-Z0-9_]+",str(e)) else type(e).__name__),flush=True)
        raise SystemExit(1)
