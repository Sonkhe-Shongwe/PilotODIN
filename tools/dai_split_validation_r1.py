"""One-use DAI synthetic backend worker. Run only via the bound Windows coordinator."""
import fcntl, hashlib, importlib.metadata as metadata, json, os, pathlib, platform
import pwd, re, selectors, signal, stat, subprocess, sys, sysconfig, tarfile, time
import xml.etree.ElementTree as ET
P=pathlib.Path
OP="P4-DAI-SPLIT-VALIDATION-R1-20261203"
ROOT_NAME="dai-split-validation-r1-20261203"
MANIFEST="qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"
GROUPS=["test_p4_dai_expansion.py","test_p4_autonomous_analysis.py",
        "test_p4_persistent_analysis.py","test_p4_persistent_owned_http.py",
        "test_p4_r03_verified_answers.py","test_c1_resource_admission.py",
        "test_c1_resource_autonomy.py","test_dai_r1_owned_http_generated.py"]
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
def unpack(win,src):
    raw=regular(win/"manifest.json",CAP)
    rows=json.loads(raw)
    need(len(rows)==2018 and sum(x["size"] for x in rows)==29210425,"TREE_TOTAL")
    table={}
    folded=set()
    for row in rows:
        name=row["path"]
        need(safe_name(name) and name.casefold() not in folded and row["mode"] in ("100644","100755") and
             re.fullmatch("[0-9a-f]{40}",row["sha"]) and 0<=row["size"]<=CAP,"TREE_MEMBER")
        folded.add(name.casefold());table[name]=row
    archive=win/"candidate.tar"
    need(archive.resolve()==archive and stat.S_ISREG(archive.lstat().st_mode) and archive.stat().st_size<=64*1024**2,"ARCHIVE_BOUND")
    seen=set()
    directories={str(p) for n in table for p in P(n).parents if p!=P(".")}
    # Validate each member before any extraction. Nothing is extracted through tarfile.extract.
    with tarfile.open(archive,"r:") as tar:
        for member in tar:
            name=member.name.rstrip("/")
            need(safe_name(name),"ARCHIVE_PATH")
            if member.isdir():
                need(name in directories,"ARCHIVE_DIRECTORY");continue
            need(member.isfile() and name in table and name not in seen,"ARCHIVE_MEMBER")
            row=table[name]
            need(member.size==row["size"],"ARCHIVE_SIZE")
            data=tar.extractfile(member).read(CAP+1)
            need(len(data)==row["size"] and blob(data)==row["sha"],"ARCHIVE_BLOB")
            seen.add(name)
        need(seen==set(table),"ARCHIVE_COVERAGE")
    src.mkdir(mode=0o700)
    with tarfile.open(archive,"r:") as tar:
        for member in tar:
            if member.isdir():continue
            name=member.name
            data=tar.extractfile(member).read(CAP+1)
            need(blob(data)==table[name]["sha"],"ARCHIVE_DRIFT")
            dest=src/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as out:out.write(data)
            if name.startswith("frontend/"):
                other=win/name
                other.parent.mkdir(parents=True,exist_ok=True)
                if other.exists():need(regular(other,CAP)==data,"WINDOWS_STAGED_SOURCE_DRIFT")
                else:
                    with other.open("xb") as out:out.write(data)
    need(blob(regular(src/MANIFEST,CAP))=="ea4de3f3123bba0f952b76327a3ab8f3d6d8e206","PROFILE_MANIFEST")
    emit("SOURCE_BLOBS",len(seen))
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
                    emit("FIRST_FAILED_TEST",name if re.fullmatch(r"[A-Za-z0-9_]+",name) else "RETAINED_IN_PRIVATE_JUNIT")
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
WITNESS = '''"""Generated-only v2 HTTP evidence through existing owned composition."""
from pathlib import Path
import pytest
from tests import test_p4_persistent_owned_http as owned
from tests.test_p4_persistent_owned_http import (
    product, product_composition, report_ready_product, forbid_inference)
from backend import storage, quality

@pytest.mark.parametrize("objective,operation,expected",[
    ('Deterministic: Investigate the numeric distribution of "x"',"numeric_distribution",
     dict(matching_rows=4,usable_rows=4,excluded_rows=0,min=1.,q1=1.75,median=2.5,q3=3.25,max=4.,mean=2.5,outliers_by_iqr=0)),
    ('Deterministic: Investigate pearson correlation between "x" and "y"',"pairwise_correlation",
     dict(matching_rows=4,usable_pairs=3,excluded_rows=1,r=1.)),
])
def test_generated_owned_v2_http(report_ready_product,monkeypatch,objective,operation,expected):
    client,c,owner,_=report_ready_product
    monkeypatch.setattr(owned,"RAW",b"x,y\\n1,2\\n2,4\\n3,6\\n4,\\n")
    pid,inv=owned.create(client,objective)
    original=Path(storage.get_project(pid)["dataset_path"])
    before=original.read_bytes()
    ident=owned.start(client,inv)
    owned.join(owner)
    run=owned.state(client,inv)
    assert run["id"]==ident and run["status"]=="ready_for_review",run
    artifacts=owned.artifacts(client,inv)
    byid={a["id"]:a for a in artifacts}
    assert len(artifacts)==len(run["steps"])==2
    assert set(byid)=={s["evidence_id"] for s in run["steps"]}
    assert all(s["status"]=="completed" for s in run["steps"])
    assert all(a["operation"]=="verified_analysis" and a["tool_version"]=="verified-analysis.v2" for a in artifacts)
    last=byid[run["steps"][-1]["evidence_id"]]
    assert last["result"]["analysis"]["operation"]==operation
    assert last["result"]["scope"]["version"]==0
    assert last["result"]["facts"]==expected
    assert original.read_bytes()==before and quality.current_version(pid)==0 and not c.status()["active"]
    options=client.get(f"/api/projects/{pid}/report-evidence")
    assert options.status_code==200
    assert not set(byid).intersection(a["id"] for a in options.json())
    assert client.get(f"/api/projects/{pid}/report-evidence/{last['id']}/preview").status_code==403
    assert client.post(f"/api/projects/{pid}/reports",json={"title":"Generated","narrative":"","evidence_ids":[last["id"]]}).status_code==403
'''
def main():
    need(len(sys.argv)==2 and os.getuid()!=0 and platform.system()=="Linux","WORKER_ARGUMENTS")
    win=P(sys.argv[1]).resolve(strict=True)
    need(win.name=="PilotODIN-DAI-SPLIT-R1-20261203","WINDOWS_SCRATCH")
    base=private(P(pwd.getpwuid(os.getuid()).pw_dir)/"PilotODIN-DevBridge-v2")
    app=private(base/"pillow-wheel-retained-app-20261203")
    venv=(app/"app/venv").resolve(strict=True)
    runtime=(base/"runtime-cp31118-20261124/python").resolve(strict=True)
    need(venv==app/"app/venv" and runtime==base/"runtime-cp31118-20261124/python","RETAINED_PATHS")
    lock=base/"stage.lock"
    need(regular(lock,2)==b"1\n","STAGE_LOCK")
    with lock.open("rb") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        # The previous wrapper's exact scratch name was not recoverable. Refuse
        # any DAI-labelled attempt, in addition to explicit owner attestation.
        need(not any("dai" in p.name.lower() for p in base.iterdir()),"PRIOR_DAI_SCRATCH_EXISTS_NO_REPLAY")
        scratch=base/ROOT_NAME;scratch.mkdir(mode=0o700)
        emit("WSL_ATTEMPT_RESERVED","YES")
        deadline=time.monotonic()+960
        src=scratch/"candidate"
        unpack(win,src)
        before=inventory(venv,runtime,src)
        emit("WSL_METADATA_ADMISSION","PASS_50_PACKAGES")
        with (src/"tests"/GROUPS[-1]).open("x",encoding="utf-8") as f:f.write(WITNESS)
        total=0
        try:
            for idx,name in enumerate(GROUPS,1):
                total+=run_group(src,scratch,name,idx,deadline,venv)
        finally:
            need(inventory(venv,runtime,src)==before,"WSL_RETAINED_METADATA_DRIFT")
            emit("WSL_RETAINED_METADATA","UNCHANGED")
        emit("BACKEND_TOTAL_PASSED",total)
        emit("WSL_STATUS","PASS")
if __name__=="__main__":
    try:main()
    except Exception as e:
        label=str(e)
        emit("WSL_STATUS","STOP")
        emit("WSL_STOP",label if re.fullmatch("[A-Z0-9_]+",label) else type(e).__name__)
        sys.exit(1)
