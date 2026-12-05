"""One-use DAI synthetic backend worker. Run only via the bound Windows coordinator."""
import fcntl, hashlib, importlib.metadata as metadata, json, os, pathlib, platform
import pwd, re, selectors, signal, stat, subprocess, sys, sysconfig, tarfile, time
import xml.etree.ElementTree as ET
P=pathlib.Path
OP="P4-IPD-1-DEMONSTRATION-R3-20261205"
ROOT_NAME="ipd-1-demonstration-r3-20261205"
MANIFEST="qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"
GROUPS=["test_ipd1_retail_journey.py"]
CAP=2*1024**2
def need(condition, label):
    if not condition: raise RuntimeError(label)
def sha(data): return hashlib.sha256(data).hexdigest()
def blob(data): return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def emit(key,value): print(str(key)+"="+str(value),flush=True)
def private(p):
    s=p.lstat()
    need(p.resolve()==p and stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and not s.st_mode&0o077,"PRIVATE_CUSTODY")
    return p
def regular(p,cap):
    s=p.lstat()
    need(stat.S_ISREG(s.st_mode) and p.resolve()==p and s.st_size<=cap,"FILE_CUSTODY")
    return p.read_bytes()
def safe_name(s):
    return (s and len(s)<=500 and all(x not in ("",".","..") for x in s.split("/"))
        and not any(ord(c)<32 or c in '\\:<>|"*?' for c in s) and not s.startswith("/")
        and all(not x.endswith((" ",".")) and not re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?",x) for x in s.split("/")))
def unpack_raw(win,src,expected_count,expected_bytes,profile_pin=None):
    raw=regular(win/"manifest.json",CAP)
    rows=json.loads(raw)
    need(isinstance(rows,list) and len(rows)==expected_count,"TREE_COUNT")
    folded=set()
    for row in rows:
        name=row["path"]
        need(isinstance(name,str) and safe_name(name) and name.casefold() not in folded and row["mode"] in ("100644","100755") and
             re.fullmatch("[0-9a-f]{40}",row["sha"]) and type(row["size"]) is int and 0<=row["size"]<=CAP,"TREE_MEMBER")
        folded.add(name.casefold())
    need(sum(x["size"] for x in rows)==expected_bytes and expected_bytes<=64*1024**2,"TREE_TOTAL")
    payload=win/"candidate.raw"
    data=regular(payload,64*1024**2)
    need(len(data)==expected_bytes,"RAW_SIZE")
    offset=0
    for row in rows:
        block=data[offset:offset+row["size"]]
        need(len(block)==row["size"] and blob(block)==row["sha"],"RAW_BLOB")
        offset+=row["size"]
    need(offset==len(data),"RAW_COVERAGE")
    # Only create destinations after every byte has passed independent verification.
    src.mkdir(mode=0o700)
    offset=0
    for row in rows:
        name=row["path"]
        block=data[offset:offset+row["size"]];offset+=row["size"]
        dest=src/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("xb") as out:out.write(block)
    if profile_pin is not None:
        need(blob(regular(src/MANIFEST,CAP))==profile_pin,"PROFILE_MANIFEST")
    emit("SOURCE_BLOBS",len(rows))
def norm(s):return re.sub(r"[-_.]+","-",s).lower()
def inventory(venv,runtime,src):
    need(platform.python_implementation()=="CPython" and sys.version_info[:3]==(3,11,18) and platform.machine()=="x86_64","PYTHON_PROFILE")
    site=P(sysconfig.get_path("purelib")).resolve()
    need(P(sys.prefix).resolve()==venv and P(sys.base_prefix).resolve()==runtime and site.is_relative_to(venv),"PYTHON_PREFIX")
    exe=P(sys.executable).resolve()
    baseexe=(runtime/"bin/python3.11").resolve()
    need(exe.is_relative_to(venv) and baseexe.is_relative_to(runtime) and exe.is_file() and baseexe.is_file(),"PYTHON_EXECUTABLE")
    exehash=sha(exe.read_bytes())
    need(exehash==sha(baseexe.read_bytes()),"PYTHON_RUNTIME_IDENTITY")
    profiles=json.loads(regular(src/MANIFEST,CAP))["profiles"]
    profile=next(p for p in profiles if p["id"]=="linux-x64-cp311-source-test")
    expected={norm(w["name"]):(w["version"],w["metadata_sha256"]) for w in profile["wheels"]}
    need(len(expected)==49 and "pillow" in expected and "pip" not in expected,"PROFILE_COUNT")
    expected["pillow"]=(expected["pillow"][0],"9e7bde5a1d3ec5057fe54bda5d0526e9e138c9c3278c85505ce1bf4c1b43067b")
    expected["pip"]=("26.3","ad63a8564cd158c8de9e6a912e92776b4abc56cfa2d8286ef4c35bfb9cb9e439")
    actual={}
    for d in metadata.distributions(path=[str(site)]):
        files=[f for f in d.files or [] if re.fullmatch(r"[^/]+\.dist-info/METADATA",str(f))]
        need(len(files)==1,"PACKAGE_METADATA")
        p=P(d.locate_file(files[0]))
        need(p.resolve().is_relative_to(site),"PACKAGE_ORIGIN")
        key=norm(d.metadata["Name"])
        need(key not in actual,"DUPLICATE_PACKAGE")
        actual[key]=(d.version,sha(regular(p,CAP)))
    need(actual==expected,"PYTHON_METADATA_MISMATCH")
    return exehash,actual
def run_group(src,scratch,filename,index,deadline,venv):
    base=scratch/("group-"+str(index));base.mkdir(mode=0o700)
    for p in ("home","data","tmp","config","cache"): (base/p).mkdir(mode=0o700)
    env={"PATH":str(venv/"bin")+":/usr/bin:/bin","HOME":str(base/"home"),
        "PILOTODIN_HOME":str(base/"data"),"TMPDIR":str(base/"tmp"),
        "XDG_CONFIG_HOME":str(base/"config"),"XDG_CACHE_HOME":str(base/"cache"),
        "LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1",
        "PYTHONNOUSERSITE":"1","PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1",
        "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
    xml=base/"junit.xml"
    end=min(deadline,time.monotonic()+120)
    proc=subprocess.Popen([str(venv/"bin/python"),"-B","-m","pytest","-x","-q","-p","no:cacheprovider",
        "--junitxml="+str(xml),"tests/"+filename],cwd=src,env=env,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
    total=0;settled=False
    try:
        with (base/"test.log").open("xb") as log, selectors.DefaultSelector() as sel:
            sel.register(proc.stdout,selectors.EVENT_READ)
            while sel.get_map() or proc.poll() is None:
                need(time.monotonic()<end,"BACKEND_TIMEOUT")
                for key,_ in sel.select(.1):
                    data=os.read(key.fd,min(65536,CAP-total+1))
                    if not data:sel.unregister(key.fd);continue
                    total+=len(data);need(total<=CAP,"BACKEND_LOG_CAP");log.write(data)
        rc=proc.wait(timeout=2)
        try:os.killpg(proc.pid,0)
        except ProcessLookupError:settled=True
        need(settled,"BACKEND_SETTLEMENT_UNKNOWN")
        if xml.is_file():
            root=ET.fromstring(regular(xml,CAP));suites=[root] if root.tag=="testsuite" else list(root.findall("testsuite"))
            totals={k:sum(int(s.get(k,"0")) for s in suites) for k in ("tests","failures","errors","skipped")}
            passed=totals["tests"]-totals["failures"]-totals["errors"]-totals["skipped"]
            emit("BACKEND_GROUP",filename+" tests="+str(totals["tests"])+" passed="+str(passed)+" failed="+str(totals["failures"])+" errors="+str(totals["errors"])+" skipped="+str(totals["skipped"]))
            for case in root.iter("testcase"):
                if case.find("failure") is not None or case.find("error") is not None:
                    name=case.get("name","unknown")
                    emit("FIRST_FAILED_TEST",name if re.fullmatch(r"[A-Za-z0-9_\[\]-]{1,160}",name) else "RETAINED_IN_PRIVATE_JUNIT")
                    break
            need(rc==0 and totals["tests"]>0 and passed==totals["tests"],"BACKEND_TEST_FAILURE")
        else:raise RuntimeError("BACKEND_NO_JUNIT")
        return passed
    finally:
        if proc.poll() is None:
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            try:proc.wait(timeout=4)
            except subprocess.TimeoutExpired:emit("BACKEND_SETTLEMENT","UNKNOWN")
        proc.stdout.close()


def prior_snapshot(base):
    names=sorted(p.name for p in base.iterdir() if "dai" in p.name.lower())
    need(names==["dai-3-validation-20261204","dai-split-validation-r3-20261203","dai-split-validation-r4-20261203"],"PRIOR_DAI_WSL_MARKERS")
    out=[]
    for name in names:
        p=private(base/name)
        st=p.stat()
        out.append((name,st.st_ino,st.st_mtime_ns,sorted(x.name for x in p.iterdir())))
    need("candidate" in out[0][-1] and all("group-"+str(i) in out[0][-1] for i in range(1,5)),"DAI3_WSL_LAYOUT")
    for i in range(1,5):
        q=base/names[0]/("group-"+str(i))/"junit.xml"
        out.append((str(i),sha(regular(q,CAP))))
    # Preserve the first IPD attempt, including the existing failing JUnit record.
    previous=private(base/"ipd-1-demonstration-20261204")
    group=private(previous/"group-1")
    raw=regular(group/"junit.xml",CAP)
    root=ET.fromstring(raw)
    cases=list(root.iter("testcase"))
    need(len(cases)==1 and cases[0].get("name")=="test_integrated_retail_journey","PRIOR_IPD_TEST")
    failure=cases[0].find("failure")
    need(failure is not None and failure.get("message")=="KeyError: ('outliers', 'Sales')","PRIOR_IPD_FAILURE")
    need(blob(regular(previous/"candidate"/"tests"/"test_ipd1_retail_journey.py",CAP))=="720d2f3ebc96cef43a333155f4d43a6be90bd8ab","PRIOR_IPD_WITNESS")
    st=previous.stat()
    out.append(("IPD1",st.st_ino,st.st_mtime_ns,sorted(x.name for x in previous.iterdir()),sha(raw)))
    previous=private(base/"ipd-1-demonstration-r2-20261205")
    group=private(previous/"group-1")
    raw=regular(group/"junit.xml",CAP)
    cases=list(ET.fromstring(raw).iter("testcase"))
    need(len(cases)==1 and cases[0].get("name")=="test_integrated_retail_journey","PRIOR_R2_TEST")
    failure=cases[0].find("failure")
    need(failure is not None and '9db7c836be4ebcbf8376b91dfc244277677e5a106ca3425ed97e388fd815d267' in (failure.get("message","")+(failure.text or "")) and 'assert art["source_receipt_sha256"] in html.text and art["source_receipt_sha256"] in txt' in (failure.text or ""),"PRIOR_R2_FAILURE")
    need(blob(regular(previous/"candidate"/"tests"/"test_ipd1_retail_journey.py",CAP))=="459c23e465bff6369f36bd8cb63bc4c4811a4cfa","PRIOR_R2_WITNESS")
    st=previous.stat()
    out.append(("IPD1_R2",st.st_ino,st.st_mtime_ns,sorted(x.name for x in previous.iterdir()),sha(raw)))
    return out

def report_checks(scratch, required=False):
    path=scratch/"group-1"/"unverified-exports"/"checks.json"
    if not path.exists():
        emit("CHECK_SUMMARY","NOT_REACHED")
        need(not required,"CHECK_RECORD_MISSING")
        return
    private(path.parent)
    doc=json.loads(regular(path,CAP))
    need(doc.get("classification")=="SYNTHETIC_PRIVATE_DIAGNOSTIC","CHECK_RECORD_SCOPE")
    items=doc.get("checks")
    need(isinstance(items,list) and len(items)<=800,"CHECK_RECORD_BOUND")
    seen=set();counts={"PASS":0,"FAIL":0,"NOT_REACHED":0};bad=[]
    for x in items:
        need(isinstance(x,dict),"CHECK_RECORD_ITEM")
        label=x.get("label","");status=x.get("status")
        need(re.fullmatch(r"[A-Za-z0-9_]{1,96}",label) and label not in seen and status in counts,"CHECK_RECORD_ITEM")
        seen.add(label);counts[status]+=1
        if status!="PASS":bad.append((label,status))
        if re.fullmatch(r"rev[12]_pdf_e[1-6]_digest",label):
            observed=x.get("observed")
            if observed in ("CONTIGUOUS","WRAPPED","ABSENT","MISMATCH","INVALID_EXPECTATION"):
                emit("PDF_DIGEST",label+" "+observed)
    emit("CHECK_SUMMARY","checks="+str(len(items))+" passed="+str(counts["PASS"])+" failed="+str(counts["FAIL"])+" not_reached="+str(counts["NOT_REACHED"]))
    for label,status in bad[:48]:emit("CHECK_FAILURE",label+" "+status)
    if len(bad)>48:emit("CHECK_REMAINING",str(len(bad)-48))
    emit("PRIVATE_CHECK_RECORD_SHA256",sha(regular(path,CAP)))
    need(not required or (len(items)>0 and not bad),"CHECK_RECORD_NOT_ALL_PASS")

def main():
    # One exact approved IPD-1 owner invocation; exclusive marker prevents replay.
    need(len(sys.argv)==3 and sys.argv[2]=="1ef5e70f50b2e59ad5963cd3ae5e492118f52f6b","IPD1_EXECUTION_BINDING")
    need(len(sys.argv)==3 and os.getuid()!=0 and platform.system()=="Linux","WORKER_ARGUMENTS")
    win=P(sys.argv[1]).resolve(strict=True)
    need(win.name=="PilotODIN-IPD-1-R3-20261205","WINDOWS_SCRATCH")
    need(re.fullmatch("[a-f0-9]{40}",sys.argv[2]) is not None,"WITNESS_PIN")
    base=private(P(pwd.getpwuid(os.getuid()).pw_dir)/"PilotODIN-DevBridge-v2")
    app=private(base/"pillow-wheel-retained-app-20261203")
    venv=(app/"app/venv").resolve(strict=True)
    runtime=(base/"runtime-cp31118-20261124/python").resolve(strict=True)
    need(venv==app/"app/venv" and runtime==base/"runtime-cp31118-20261124/python","RETAINED_PATHS")
    lock=base/"stage.lock"
    need(regular(lock,2)==b"1\n","STAGE_LOCK")
    with lock.open("rb") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        prior=prior_snapshot(base)
        scratch=base/ROOT_NAME
        scratch.mkdir(mode=0o700)
        emit("WSL_ATTEMPT_RESERVED","YES")
        src=scratch/"candidate"
        unpack_raw(win,src,2119,30264190,"ea4de3f3123bba0f952b76327a3ab8f3d6d8e206")
        before=inventory(venv,runtime,src)
        emit("WSL_METADATA_ADMISSION","PASS_50_PACKAGES")
        need(blob(regular(src/"tools/pdf_test_inspection.py",CAP))=="d8a516c40ae2bb2c2b624d5b2881dfc6e58aefc3","PDF_INSPECTOR_BLOB")
        raw=regular(win/"ipd1_retail_journey.py",CAP)
        need(blob(raw)==sys.argv[2],"WITNESS_DRIFT")
        with (src/"tests"/"test_ipd1_retail_journey.py").open("xb") as out:out.write(raw)
        total=0
        try:
            total=run_group(src,scratch,GROUPS[0],1,time.monotonic()+120,venv)
            need(total==1,"JOURNEY_COUNT")
        finally:
            try:
                report_checks(scratch,required=(total==1))
            finally:
                need(inventory(venv,runtime,src)==before,"WSL_RETAINED_METADATA_DRIFT")
                emit("WSL_RETAINED_METADATA","UNCHANGED")
                need(prior_snapshot(base)==prior,"PRIOR_WSL_PRESERVATION_DRIFT")
                emit("PRIOR_WSL_PRESERVATION","UNCHANGED")
        rows=json.loads(regular(win/"manifest.json",CAP))
        for row in rows:
            need(blob(regular(src/row["path"],CAP))==row["sha"],"SOURCE_BLOB_DRIFT")
        need(regular(src/"tests"/"test_ipd1_retail_journey.py",CAP)==raw,"WITNESS_DRIFT")
        folder=private(scratch/"group-1"/"deliverables")
        names=["synthetic-retail.csv","retail-report-rev1.html","retail-report-rev1.pdf","retail-report-rev2.html","retail-report-rev2.pdf","manifest.json"]
        need(sorted(x.name for x in folder.iterdir())==sorted(names),"DELIVERABLES_LAYOUT")
        data={name:regular(folder/name,CAP) for name in names}
        manifest=json.loads(data["manifest.json"])
        need(manifest["classification"]=="SYNTHETIC_GUARDED_API_DEMONSTRATION" and manifest["source_sha"]=="2ffb55d74973ba49357744a3fab4c84053622deb" and manifest["investigations"]==5 and manifest["verified_steps"]==14 and manifest["selected_exhibits"]==6,"DELIVERABLES_SCOPE")
        need(manifest["files"]=={name:{"bytes":len(data[name]),"sha256":sha(data[name])} for name in names[:-1]},"DELIVERABLES_HASH")
        rev=manifest.get("revision_digests")
        pages=manifest.get("page_counts")
        need(isinstance(rev,list) and len(rev)==2 and all(isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) for v in rev) and rev[0]!=rev[1],"DELIVERABLE_REVISION_DIGESTS")
        need(isinstance(pages,list) and len(pages)==2 and all(type(v) is int and 1<=v<=24 for v in pages),"DELIVERABLE_PAGE_COUNTS")
        need(isinstance(manifest.get("report_id"),str) and re.fullmatch(r"[A-Za-z0-9-]{1,128}",manifest["report_id"]),"DELIVERABLE_REPORT_ID")
        diagnostic=private(scratch/"group-1"/"unverified-exports")
        for number in (1,2):
            for suffix in ("html","pdf"):
                need(data["retail-report-rev"+str(number)+"."+suffix]==regular(diagnostic/("rev"+str(number)+"."+suffix),CAP),"DELIVERABLE_PRIVATE_BYTES_DRIFT")
        target=win/"deliverables"
        target.mkdir()
        for name in names:
            with (target/name).open("xb") as out:out.write(data[name])
        emit("JOURNEY","PASS investigations=5 verified_steps=14 selected_exhibits=6 revisions=2")
        for name in names:
            emit("DELIVERABLE",name+" bytes="+str(len(data[name]))+" sha256="+sha(data[name]))
        emit("WSL_STATUS","PASS")
if __name__=="__main__":
    try:main()
    except Exception as e:
        label=str(e)
        emit("WSL_STATUS","STOP")
        emit("WSL_STOP",label if re.fullmatch("[A-Z0-9_]+",label) else type(e).__name__)
        sys.exit(1)
