"""One-use connected A07 owner witness. Standard library only; no install or kill."""
import collections
from contextlib import closing
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time

OP = "NI-A-A07-CONNECTED-20261207"
PRODUCT = "500c197559dd8caceb278ac6250e085ba55c2113"
BRANCH = "feature/live-dev-workspace-20261023"
SCRIPT = "tools/ni_a_a07_connected.py"
FIXTURE = "docs/fixtures/PilotODIN_M2_logistics.csv"
FIXTURE_HASH = "884585433399fbaf7f2ffb44d0a4bd28ebd38a8c0ba00ce142daf190f41cfcab"
TITLE = "Verified NI-A A07 Local Only"
OBJECTIVE = 'Deterministic: Investigate the percentage of "DeliveryStatus" = "Delivered" using both all and labelled rows.'
NARRATIVE = "Five of ten records are labelled Delivered (50%). Five of eight records with known delivery status are Delivered (62.5%). Two statuses are missing; their cause and actual delivery outcome cannot be determined from these records. These descriptive rates use different denominators."
MAX_BYTES = 512 * 1024**2
MAX_DB = 128 * 1024**2
MAX_ROWS = 100000
MAX_FILES = 4096
ID = re.compile(r"[0-9a-f]{32}")
NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def safe_info(path, directory=False):
    s = path.lstat()
    need(not stat.S_ISLNK(s.st_mode) and not getattr(s, "st_file_attributes", 0) & 0x400
         and (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink == 1),
         "UNSAFE_PATH")
    return s


def file_digest(path, deadline, remaining):
    s = safe_info(path)
    need(s.st_size <= remaining, "PRESERVATION_BYTE_BOUND")
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        need(os.path.samestat(s, os.fstat(f.fileno())), "FILE_IDENTITY_CHANGED")
        while True:
            need(time.monotonic() < deadline, "PRESERVATION_DEADLINE")
            b = f.read(1024**2)
            if not b:
                break
            size += len(b)
            need(size <= s.st_size, "FILE_GROWTH")
            h.update(b)
        after = os.fstat(f.fileno())
    end = safe_info(path)
    need(size == s.st_size and os.path.samestat(s, after) and os.path.samestat(s, end)
         and (s.st_size, s.st_mtime_ns) == (after.st_size, after.st_mtime_ns) == (end.st_size, end.st_mtime_ns),
         "FILE_CHANGED_DURING_READ")
    return size, h.hexdigest()


def no_sidecars(home):
    need(not any(os.path.lexists(home / ("pilotodin.sqlite3" + ext))
                 for ext in ("-wal", "-shm", "-journal")), "DATABASE_SIDECAR_PRESENT")
    # No secret bytes inspected. Existing credential file requires a different scope.
    need(not os.path.lexists(home / "ai_secrets.dpapi"), "CREDENTIAL_FILE_PRESENT")


def inventory(home, deadline):
    safe_info(home, True)
    no_sidecars(home)
    files, dirs, used, entries = {}, set(), 0, 0
    pending = [home]
    while pending:
        folder = pending.pop()
        safe_info(folder, True)
        for p in folder.iterdir():
            entries += 1
            need(entries <= MAX_FILES and time.monotonic() < deadline, "PRESERVATION_FILE_BOUND")
            rel = p.relative_to(home).as_posix()
            if p.is_dir():
                safe_info(p, True)
                dirs.add(rel)
                pending.append(p)
            else:
                safe_info(p)
                if rel in ("pilotodin.sqlite3", ".pilotodin-engine.lock"):
                    continue
                n, sha = file_digest(p, deadline, MAX_BYTES - used)
                used += n
                files[rel] = (n, sha)
    return files, dirs


def rows_digest(row):
    # SQLite's supported scalar values have type-distinct, deterministic reprs.
    return digest(repr(tuple(row)).encode("utf-8"))


def table_snapshot(con, previous=None, deadline=None):
    deadline = deadline or time.monotonic() + 30
    con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8 * 1024**2)
    con.set_progress_handler(lambda: int(time.monotonic() >= deadline), 10000)
    schema = tuple(con.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"))
    need(len(schema) <= 512, "SCHEMA_BOUND")
    tables = [r[1] for r in schema if r[0] == "table"]
    need(all(NAME.fullmatch(t) for t in tables), "UNREVIEWED_TABLE_NAME")
    need(not any(r[3] and "VIRTUAL TABLE" in r[3].upper() for r in schema), "VIRTUAL_TABLE_REFUSED")
    if previous is not None:
        need(schema == previous["schema"], "DATABASE_SCHEMA_CHANGED")
    counts, added, total, bytes_seen = {}, {}, 0, 0
    for t in tables:
        cur = con.execute('SELECT * FROM "' + t + '"')
        columns = tuple(x[0] for x in cur.description)
        need(all(NAME.fullmatch(c) for c in columns), "UNREVIEWED_COLUMN")
        old = previous["counts"][t].copy() if previous is not None else None
        count, delta = collections.Counter(), []
        for row in cur:
            total += 1
            n = len(repr(tuple(row)).encode("utf-8"))
            bytes_seen += n
            need(total <= MAX_ROWS and bytes_seen <= MAX_DB and time.monotonic() < deadline,
                 "DATABASE_SCAN_BOUND")
            h = rows_digest(row)
            count[h] += 1
            if old is not None:
                if old[h] > 0:
                    old[h] -= 1
                else:
                    need(len(delta) < 128, "UNEXPECTED_DATABASE_ADDITIONS")
                    delta.append(dict(zip(columns, row)))
        if old is not None:
            need(not any(old.values()), "PREEXISTING_DATABASE_ROW_CHANGED")
        counts[t] = count
        if delta:
            added[t] = delta
    con.set_progress_handler(None, 0)
    return {"schema": schema, "counts": counts, "rows": total, "added": added}


def only_new_project(delta, expected_filename):
    # All old records, including archived/global records, were compared above.
    # Only reviewed A07 record families may be appended. No unclassified addition.
    allowed = {"projects", "project_lifecycle", "quality_state", "quality_versions",
               "artifact_publications_v1", "investigations_v1", "evidence_v1",
               "odin_runs", "odin_run_steps", "reports_v1", "report_revisions_v1"}
    need(set(delta) <= allowed, "UNEXPECTED_TABLE_ADDITION")
    def exactly(table, count):
        result = delta.get(table, [])
        need(len(result) == count, "UNEXPECTED_A07_RECORD_COUNT_" + table.upper())
        return result
    project = exactly("projects", 1)[0]
    pid = project["id"]
    need(isinstance(pid, str) and ID.fullmatch(pid) and project["filename"] == expected_filename
         and project["file_ext"] == ".csv", "NEW_PROJECT_IDENTITY")
    for row in delta.get("project_lifecycle", []):
        need(row["project_id"] == pid and row["archived_at"] is None and row["revision"] == 0, "LIFECYCLE")
    q = exactly("quality_state", 1)[0]
    v = exactly("quality_versions", 1)[0]
    need(q["project_id"] == v["project_id"] == pid and q["original_sha256"] == FIXTURE_HASH
         and q["current_version"] == v["version"] == 0 and v["event"] == "original", "ORIGINAL_VERSION")
    publication = exactly("artifact_publications_v1", 1)[0]
    need(publication["subject_id"] == pid and publication["state"] == "committed"
         and publication["sha256"] == FIXTURE_HASH, "IMPORT_PUBLICATION")
    inv = exactly("investigations_v1", 1)[0]
    run = exactly("odin_runs", 1)[0]
    need(inv["project_id"] == run["project_id"] == pid and inv["objective"] == OBJECTIVE
         and inv["dataset_version"] == run["dataset_version"] == 0
         and run["investigation_id"] == inv["id"] and run["status"] == "ready_for_review"
         and run["stop_reason"] == "OBJECTIVE_COVERAGE_VERIFIED", "INVESTIGATION_COMPLETION")
    evidence = exactly("evidence_v1", 4)
    steps = sorted(exactly("odin_run_steps", 4), key=lambda x: x["ordinal"])
    need(all(e["investigation_id"] == inv["id"] and e["dataset_version"] == 0 and
             e["status"] == "completed" and e["operation"] == "verified_analysis" for e in evidence),
         "EVIDENCE_OWNERSHIP")
    ids = [s["evidence_id"] for s in steps]
    need(len(set(ids)) == 4 and set(ids) == {e["id"] for e in evidence}
         and all(s["run_id"] == run["id"] and s["status"] == "completed" for s in steps)
         and [s["ordinal"] for s in steps] in ([0,1,2,3], [1,2,3,4]), "STEP_COMPLETION")
    report = exactly("reports_v1", 1)[0]
    rev = exactly("report_revisions_v1", 1)[0]
    need(report["project_id"] == pid and rev["report_id"] == report["id"] and rev["number"] == 1
         and rev["title"] == TITLE and rev["narrative"] == NARRATIVE
         and digest(rev["snapshot_json"].encode("utf-8")) == rev["content_sha256"], "REPORT_REVISION")
    snapshot = json.loads(rev["snapshot_json"])
    need(snapshot["project_id"] == pid and snapshot["title"] == TITLE
         and snapshot["narrative"] == NARRATIVE and snapshot["dataset_versions"] == [0]
         and [e["id"] for e in snapshot["evidence"]] == ids, "REPORT_EVIDENCE_ORDER")
    return project, {"project_id": pid, "report_id": report["id"], "revision": 1,
                     "content_sha256": rev["content_sha256"], "evidence_ids": ids,
                     "investigation_id": inv["id"], "run_id": run["id"]}


def snapshot(home, previous=None):
    # Import only the source-pinned maintenance lease guard, not backend.storage.
    from backend.workspace_boundary import existing_maintenance_workspace, existing_fixture_file
    deadline = time.monotonic() + 90
    with existing_maintenance_workspace(str(home)) as (owned, verify):
        need(owned == home, "WORKSPACE_IDENTITY")
        verify()
        no_sidecars(home)
        db = home / "pilotodin.sqlite3"
        need(existing_fixture_file(db).st_size <= MAX_DB, "DATABASE_SIZE_BOUND")
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True, timeout=3)) as con:
            con.execute("PRAGMA query_only=ON")
            con.execute("PRAGMA trusted_schema=OFF")
            result = table_snapshot(con, previous, deadline)
        files, dirs = inventory(home, deadline)
        verify()
        no_sidecars(home)
    result["files"], result["dirs"] = files, dirs
    return result


def compare(before, after, home, filename):
    need(all(after["files"].get(k) == v for k,v in before["files"].items())
         and before["dirs"] <= after["dirs"], "PREEXISTING_WORKSPACE_FILE_CHANGED")
    project, report = only_new_project(after["added"], filename)
    p = Path(project["dataset_path"])
    need(p.is_absolute() and p.parent == home / "datasets" and p.suffix == ".csv", "IMPORTED_DATASET_PATH")
    rel = p.relative_to(home).as_posix()
    need(set(after["files"]) - set(before["files"]) == {rel}
         and after["files"][rel][1] == FIXTURE_HASH, "IMPORTED_DATASET_OR_EXTRA_FILE")
    need(after["dirs"] - before["dirs"] <= {"backend-temp", "inference-temp", "export_tmp"}, "UNEXPECTED_DIRECTORY")
    return {"old_rows_preserved": before["rows"], "old_files_preserved": len(before["files"]),
            "old_directories_preserved": len(before["dirs"]), "new_rows": after["rows"]-before["rows"],
            "new_original_verified": True, "report": report}


def selftest():
    checks = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "datasets").mkdir()
        (root / "datasets" / "old.csv").write_bytes(b"old")
        (root / "pilotodin.sqlite3").touch()
        files, dirs = inventory(root, time.monotonic()+5)
        need(files == {"datasets/old.csv": (3,digest(b"old"))} and dirs == {"datasets"}, "SELFTEST_INVENTORY")
        checks += 1
        (root / "pilotodin.sqlite3-wal").touch()
        try:
            inventory(root, time.monotonic()+5)
        except ValueError as e:
            need(str(e) == "DATABASE_SIDECAR_PRESENT", "SELFTEST_WRONG_ERROR")
            checks += 1
        else:
            raise AssertionError("SIDECAR_ACCEPTED")
        (root / "pilotodin.sqlite3-wal").unlink()
        (root / "ai_secrets.dpapi").touch()
        try:
            inventory(root,time.monotonic()+5)
        except ValueError as e:
            need(str(e) == "CREDENTIAL_FILE_PRESENT","SELFTEST_WRONG_ERROR")
            checks += 1
        else:
            raise AssertionError("CREDENTIAL_ACCEPTED")
        (root / "ai_secrets.dpapi").unlink()
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE projects (id TEXT, name TEXT)")
        con.execute("INSERT INTO projects VALUES ('old','unchanged')")
        before = table_snapshot(con)
        con.execute("INSERT INTO projects VALUES ('new','synthetic')")
        after = table_snapshot(con,before)
        need(after["added"] == {"projects":[{"id":"new","name":"synthetic"}]}, "SELFTEST_APPEND")
        checks += 1
        con.execute("UPDATE projects SET name='altered' WHERE id='old'")
        try:
            table_snapshot(con,before)
        except ValueError as e:
            need(str(e) == "PREEXISTING_DATABASE_ROW_CHANGED","SELFTEST_WRONG_ERROR")
            checks += 1
        else:
            raise AssertionError("ALTERATION_ACCEPTED")
        con.rollback()
        con.close()
        try:
            only_new_project({"unknown":[{}]}, "test.csv")
        except ValueError as e:
            need(str(e) == "UNEXPECTED_TABLE_ADDITION","SELFTEST_WRONG_ERROR")
            checks += 1
        else:
            raise AssertionError("UNCLASSIFIED_ADDITION_ACCEPTED")
        con=sqlite3.connect(":memory:")
        con.execute("CREATE TABLE x (v TEXT)")
        b=table_snapshot(con)
        con.execute("CREATE TABLE y (v TEXT)")
        try:
            table_snapshot(con,b)
        except ValueError as e:
            need(str(e) == "DATABASE_SCHEMA_CHANGED","SELFTEST_WRONG_ERROR")
            checks += 1
        else:
            raise AssertionError("SCHEMA_CHANGE_ACCEPTED")
        con.close()
    from copy import deepcopy
    import csv
    raw = (Path(__file__).resolve().parents[1] / FIXTURE).read_bytes()
    need(digest(raw)==FIXTURE_HASH,"SELFTEST_FIXTURE_DIGEST")
    data = list(csv.reader(raw.decode("utf-8").splitlines()))
    records = data[1:]
    need(len(records)==10 and len(data[0])==4 and sum(not v for row in records for v in row)==2
         and len(set(map(tuple,records)))==10 and sum(row[3]=="Delivered" for row in records)==5
         and sum(bool(row[3]) for row in records)==8,"SELFTEST_FIXTURE_ORACLE")
    checks += 2
    pid,iid,rid,reportid = "a"*32,"b"*32,"c"*32,"d"*32
    ids = [str(i)*32 for i in range(1,5)]
    fname = "PilotODIN_A07_logistics_test.csv"
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        dest=home/"datasets"/(pid+".csv")
        payload=json.dumps({"project_id":pid,"title":TITLE,"narrative":NARRATIVE,
                            "dataset_versions":[0],"evidence":[{"id":i} for i in ids]})
        delta={
            "projects":[{"id":pid,"filename":fname,"file_ext":".csv","dataset_path":str(dest)}],
            "quality_state":[{"project_id":pid,"original_sha256":FIXTURE_HASH,"current_version":0}],
            "quality_versions":[{"project_id":pid,"version":0,"event":"original"}],
            "artifact_publications_v1":[{"subject_id":pid,"state":"committed","sha256":FIXTURE_HASH}],
            "investigations_v1":[{"id":iid,"project_id":pid,"objective":OBJECTIVE,"dataset_version":0}],
            "odin_runs":[{"id":rid,"project_id":pid,"investigation_id":iid,"dataset_version":0,
                         "status":"ready_for_review","stop_reason":"OBJECTIVE_COVERAGE_VERIFIED"}],
            "evidence_v1":[{"id":i,"investigation_id":iid,"dataset_version":0,"status":"completed",
                            "operation":"verified_analysis"} for i in ids],
            "odin_run_steps":[{"run_id":rid,"ordinal":k,"evidence_id":i,"status":"completed"}
                              for k,i in enumerate(ids)],
            "reports_v1":[{"id":reportid,"project_id":pid}],
            "report_revisions_v1":[{"report_id":reportid,"number":1,"title":TITLE,"narrative":NARRATIVE,
                                    "snapshot_json":payload,"content_sha256":digest(payload.encode())}]
        }
        old={"files":{"datasets/old.csv":(3,digest(b"old"))},"dirs":{"datasets"},"rows":1}
        new={"files":{**old["files"],dest.relative_to(home).as_posix():(len(raw),FIXTURE_HASH)},
             "dirs":{"datasets"},"rows":22,"added":delta}
        result=compare(old,new,home,fname)
        need(result["new_original_verified"] and result["old_files_preserved"]==1 and
             result["report"]["evidence_ids"]==ids,"SELFTEST_FULL_PRESERVATION")
        checks += 1
        for kind, reason in (("old-file","PREEXISTING_WORKSPACE_FILE_CHANGED"),("foreign-project","ORIGINAL_VERSION"),
                             ("report-revision","REPORT_REVISION"),("order","REPORT_EVIDENCE_ORDER"),
                             ("new-file","IMPORTED_DATASET_OR_EXTRA_FILE")):
            bad=deepcopy(new)
            if kind=="old-file": bad["files"]["datasets/old.csv"]=(3,digest(b"bad"))
            elif kind=="foreign-project": bad["added"]["quality_state"][0]["project_id"]="f"*32
            elif kind=="report-revision": bad["added"]["report_revisions_v1"][0]["number"]=2
            elif kind=="order":
                rev=bad["added"]["report_revisions_v1"][0]
                x=json.loads(rev["snapshot_json"]);x["evidence"].reverse()
                rev["snapshot_json"]=json.dumps(x);rev["content_sha256"]=digest(rev["snapshot_json"].encode())
            else: bad["files"]["unexpected.txt"]=(1,digest(b"x"))
            try: compare(old,bad,home,fname)
            except ValueError as e:
                need(str(e)==reason,"SELFTEST_WRONG_ERROR");checks+=1
            else: raise AssertionError("UNSAFE_DELTA_ACCEPTED")
    print("A07_PURE_CONTROLS_PASS",checks,flush=True)


def main():
    head, = sys.argv[1:]
    root = Path.cwd().resolve()
    need(os.name == "nt" and sys.version_info[:2] == (3,11) and ctypes.sizeof(ctypes.c_void_p) == 8,
         "WINDOWS_X64_CP311_REQUIRED")
    python=Path(sys.executable)
    need(Path(sys.prefix).resolve() == (Path(os.environ["LOCALAPPDATA"])/"PilotODIN-C5"/"venv").resolve(),
         "RETAINED_INTERPRETER_MISMATCH")
    need(re.fullmatch(r"[0-9a-f]{40}",head), "HEAD_FORMAT")
    def git(*args):
        p=subprocess.run(["git",*args],cwd=root,capture_output=True,timeout=90)
        need(p.returncode==0,"GIT_"+args[0].upper().replace("-","_"))
        return p.stdout
    def line(*args): return git(*args).decode("utf-8").strip()
    def clean(): need(not git("status","--porcelain","--untracked-files=normal"),"LOCAL_WORK_PRESENT_PRESERVE")
    def remote():
        need(line("ls-remote","--exit-code","origin","refs/heads/"+BRANCH).split()==[head,"refs/heads/"+BRANCH],
             "REMOTE_HEAD_CHANGED")
    def verify(path,sha):
        p=root/path
        for parent in p.parents:
            if parent==root.parent: break
            safe_info(parent,True)
        safe_info(p)
        data=p.read_bytes()
        if blob(data)!=sha:
            normal=data.replace(b"\r\n",b"\n")
            normal.decode("utf-8")
            need(b"\0" not in normal and blob(normal)==sha,"SOURCE_MISMATCH")
    def ports():
        for port in (8000,5173):
            with socket.socket() as sock:
                sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
                try: sock.bind(("127.0.0.1",port))
                except OSError: raise ValueError("PORT_"+str(port)+"_UNAVAILABLE")
    need(Path(line("rev-parse","--show-toplevel")).resolve()==root and line("branch","--show-current")==BRANCH,
         "WRONG_REPOSITORY")
    need(line("remote","get-url","origin").lower().removesuffix(".git") in
         ("https://github.com/sonkhe-shongwe/pilotodin","git@github.com:sonkhe-shongwe/pilotodin",
          "ssh://git@github.com/sonkhe-shongwe/pilotodin"),"WRONG_ORIGIN")
    clean(); remote()
    git("merge-base","--is-ancestor","HEAD",head)
    git("merge-base","--is-ancestor",PRODUCT,head)
    state=json.loads(git("show",head+":CONTINUATION_STATE.json"))
    op=state["operation"]
    need(op["id"]==OP and op["state"]=="ISSUED" and op["source_sha"]==state["product"]["sha"]==PRODUCT,
         "A07_NOT_ISSUED")
    token=op["run_id"]
    need(ID.fullmatch(token) and sum(a["id"]==OP and a["state"]=="ISSUED" and a.get("run_id")==token
         and a["source_sha"]==PRODUCT for a in state["authority"]["restricted_active"])==1,"AUTHORITY_MISMATCH")
    paths=["backend","frontend","desktop","tests",*[x["path"] for x in op["source_assets"]]]
    git("diff","--quiet",PRODUCT,head,"--",*paths)
    need(line("rev-parse",head+":"+SCRIPT)==op["helper"]["blob_sha"],"HELPER_PIN")
    git("merge","--ff-only",head)
    need(line("rev-parse","HEAD")==head,"LOCAL_HEAD_CHANGED")
    clean()
    count=0
    for e in git("ls-tree","-r","-z",head,"--","backend","frontend","desktop","tests").split(b"\0"):
        if not e: continue
        meta,name=e.split(b"\t",1)
        mode,kind,sha=meta.decode("ascii").split()
        need(kind=="blob" and mode in ("100644","100755"),"SOURCE_TYPE")
        verify(name.decode("utf-8"),sha); count+=1
    for ref in [*op["source_assets"],op["helper"],op["guide"]]:
        verify(ref["path"],ref["blob_sha"])
    need(count==op["source_count"],"SOURCE_COUNT")
    need(not any(v and (k.upper().startswith(("PILOTODIN_","VITE_PILOTODIN_")) or k.upper() in
             ("PYTHONPATH","PYTHONHOME","NODE_OPTIONS","NODE_PATH")) for k,v in os.environ.items()),"CONFLICTING_OVERRIDE")
    front=root/"frontend"
    need(not any(os.path.lexists(front/n) for n in (".env",".env.local",".env.development",".env.development.local")),"VITE_ENV_OVERRIDE")
    launcher=runpy.run_path(str(root/"tools/live_dev.py"))
    venv,cache,req=root/".venv-live",root/".pilotodin-dev-cache",root/"backend/requirements.txt"
    py=launcher["require_prepared_files"](root,venv,cache,front)
    launcher["verify_python_environment"](py,venv,req)
    probe="import importlib.metadata as m;from pip._vendor.packaging.requirements import Requirement;from pathlib import Path;import sys;rs=[Requirement(l) for l in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines() if l.strip() and not l.lstrip().startswith('#')];sys.exit(0 if all(q.specifier.contains(m.version(q.name),prereleases=True) for q in rs) else 1)"
    need(subprocess.run([str(py),"-I","-B","-c",probe,str(req)],capture_output=True,timeout=45).returncode==0,"DIRECT_DEPENDENCY_MISMATCH")
    need(shutil.which("node") and shutil.which("npm.cmd"),"NODE_NPM_MISSING")
    need(int(subprocess.check_output(["node","--version"],text=True,timeout=15).strip().lstrip("v").split(".")[0])>=20,"NODE_VERSION")
    need(subprocess.run(["node",str(front/"scripts/verify-npm-lock.mjs"),"--installed"],cwd=front,timeout=45).returncode==0,"FRONTEND_LOCK_MISMATCH")
    class Memory(ctypes.Structure):
        _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in
                   ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
    mem=Memory();mem.length=ctypes.sizeof(mem)
    def memory():
        need(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)),"MEMORY_UNKNOWN")
        return mem.available//1024**2
    available=memory()
    need(available>=768,"INSUFFICIENT_DATA_HEADROOM")
    ports()
    home=root/".pilotodin-dev-data"
    sys.path.insert(0,str(root))
    from backend.workspace_boundary import existing_fixture_file,LOCK_NAME
    need(existing_fixture_file(home/LOCK_NAME).st_size==0,"WORKSPACE_LOCK_INVALID")
    print("A07 PRECHECK: source",count,"RAM MiB",available,"margin above 768 MiB",available-768,flush=True)
    print("Keep internet/ChatGPT connected. Save other work. Close only owner-selected applications and old PilotODIN consoles normally.",flush=True)
    answer=input("Confirm this is a disposable development-only workspace, without credentials, confidential data or valuable unfinished work. Type CONFIRM or STOP: ").strip()
    need(answer=="CONFIRM","OWNER_PREFLIGHT_STOP")
    before=snapshot(home)
    need(not any(row for row in before["added"]),"UNEXPECTED_BASELINE_DELTA")
    data=git("show",head+":"+FIXTURE)
    need(digest(data)==FIXTURE_HASH,"FIXTURE_MISMATCH")
    base=Path(os.environ["TEMP"]).resolve(strict=True)
    stage=base/("PilotODIN-A07-"+token)
    need(not os.path.lexists(stage),"A07_STAGE_ALREADY_EXISTS_NO_REPLAY")
    stage.mkdir()
    safe_info(stage,True)
    fixture=stage/("PilotODIN_A07_logistics_"+token[:8]+".csv")
    with fixture.open("xb") as f: f.write(data)
    guide=stage/"READ_ME_A07.txt"
    with guide.open("xb") as f: f.write(git("show",head+":"+op["guide"]["path"]))
    print("Guide:",guide,"\nCSV TO IMPORT:",fixture,flush=True)
    print("After reviewing the guide, type START to launch exactly once. Any other response stops without launch.",flush=True)
    need(input().strip()=="START","OWNER_ACTIVATION_STOP")
    clean(); remote(); ports()
    available=memory()
    need(available>=768,"INSUFFICIENT_DATA_HEADROOM")
    # Recheck entire preservation baseline immediately before consuming marker.
    current=snapshot(home,before)
    need(not current["added"] and before["files"]==current["files"] and before["dirs"]==current["dirs"],
         "WORKSPACE_CHANGED_BEFORE_LAUNCH")
    result={"operation":OP,"head":head,"product":PRODUCT,"run_id":token,"status":"UNKNOWN",
            "stage":"LAUNCH","launch_attempted":False,"source_files_verified":count,
            "available_memory_mib":available,"acceptance_credit":0}
    with (stage/"activation.marker").open("x") as marker: marker.write(token+"\n")
    exit_code=1
    try:
        result["launch_attempted"]=True
        with (stage/"launcher.log").open("xb") as out:
            p=subprocess.Popen([str(python),"-I","-B",str(root/"tools/live_dev.py"),"--local-only"],cwd=root,stdout=out,stderr=subprocess.STDOUT)
            result["launcher_exit"]=p.wait(timeout=240)
        log=stage/"launcher.log"
        need(log.stat().st_size<=65536,"LAUNCHER_LOG_BOUND")
        output=log.read_text(encoding="utf-8",errors="replace")
        need(result["launcher_exit"]==0 and "READY: http://127.0.0.1:5173/" in output
             and "Network mode: Application local-only mode (OS isolation not verified)" in output,"LAUNCH_NOT_READY")
        result["stage"]="OWNER_GRAPHICAL_WITNESS"
        print("LOCAL-ONLY READY. Read the guide and use the exact CSV. Keep internet connected.",flush=True)
        print("After completing the journey, close only the new witness tab and owned service consoles normally.",flush=True)
        print("Return here; type DONE only when completed, otherwise STOP. Never restart this operation.",flush=True)
        answer=input().strip()
        result["owner_observation"]=answer if answer in ("DONE","STOP") else "UNRECOGNISED"
        result["stage"]="PRESERVATION_AND_SETTLEMENT"
        ports()
        after=snapshot(home,before)
        result["settlement"]="PORTS_FREE_AND_WRITER_LEASE_AVAILABLE"
        result["fixture_preserved"]=file_digest(fixture,time.monotonic()+5,1024**2)[1]==FIXTURE_HASH
        need(result["fixture_preserved"],"STAGED_FIXTURE_CHANGED")
        need(answer=="DONE","OWNER_STOP")
        result["preservation"]=compare(before,after,home,fixture.name)
        result["status"]="OWNER_WITNESS_PENDING_REVIEW"
        exit_code=0
    except BaseException as exc:
        result["status"]="STOP" if "settlement" in result else "UNKNOWN"
        result["reason"]=str(exc) if isinstance(exc,ValueError) and re.fullmatch(r"[A-Z0-9_]+",str(exc)) else type(exc).__name__
    finally:
        with (stage/"receipt.json").open("x",encoding="utf-8") as f: json.dump(result,f,indent=2)
        print(json.dumps(result,indent=2),flush=True)
        print("Receipt:",stage/"receipt.json",flush=True)
    return exit_code


if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        selftest()
    else:
        try: code=main()
        except BaseException as exc:
            print(json.dumps({"operation":OP,"status":"STOP_BEFORE_ACTIVATION_OR_RECEIPT_UNAVAILABLE",
                  "reason":str(exc) if isinstance(exc,ValueError) and re.fullmatch(r"[A-Z0-9_]+",str(exc)) else type(exc).__name__,
                  "acceptance_credit":0}),flush=True)
            code=1
        raise SystemExit(code)
