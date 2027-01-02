"""Read-only final wheel readiness. No build, install, download or licence grant."""
import fcntl, hashlib, json, os, platform, pwd, re, shutil, stat, subprocess, sys, time, types
from pathlib import Path
from email.parser import BytesParser

ROOT = Path(__file__).resolve().parents[1]
OP = "P4-WSL-V21-PILLOW-WHEEL-READINESS-20261202"
PINS = {
    "serial": ("tools/wsl_pillow_native_serial_v2.py", "ca6a576e137d046087079bf58ca374e91dc6e2cc"),
    "prep": ("tools/wsl_pillow_wheel_preparation.py", "eeedbadd5cc8dc8189d1da33d0dd849485421fb0"),
    "bootstrap": ("tools/wsl_bootstrap.py", "c7a2ff11e22b02742df42d279c178f6d2bef2178"),
    "builder": ("tools/wsl_pillow_builder_plan.py", "84561f145d1f361aa4df28fa82d0bf5002cea270"),
}
MARKERS = ("XCB_UTIL_COMMON", "XCB_UTIL_M4_WITH_INCLUDE_PATH", "AX_COMPARE_VERSION",
           "xcb_util_common.m4", "xcb_util_m4_with_include_path.m4", "ax_compare_version.m4",
           "xcb-proto that libxcb was compiled against", "for m4 that supports -I option")


def need(ok, code):
    if not ok:
        raise ValueError(code)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read(path, cap, owner=False):
    p = Path(path)
    need(p.resolve() == p, "FILE_PATH")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_size <= cap, "FILE_BOUNDS")
        if owner:
            need(st.st_uid == os.getuid() and not st.st_mode & 0o022, "FILE_CUSTODY")
        data = f.read(cap + 1)
        end, now = os.fstat(f.fileno()), p.lstat()
        need(len(data) == st.st_size and
             (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) ==
             (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns) and
             (now.st_dev, now.st_ino) == (st.st_dev, st.st_ino), "FILE_CHANGED")
        return data


def module(key):
    rel, pin = PINS[key]
    data = read(ROOT / rel, 2*1024**2).replace(b"\r\n", b"\n")
    need(blob(data) == pin, "REVIEWED_MODULE_PIN")
    m = types.ModuleType("held_" + key)
    m.__file__ = str(ROOT / rel)
    exec(compile(data, m.__file__, "exec"), m.__dict__)
    return m


def macro_evidence(native):
    report = {}
    for port in ("libxcb", "libxau", "libxdmcp", "xcb-proto"):
        item = {"source_candidates": 0, "files": []}
        report[port] = item
        root = native / "registry/buildtrees" / port / "src"
        if not root.is_dir() or root.resolve() != root:
            item["status"] = "SOURCE_UNAVAILABLE"
            continue
        sources = [p for p in sorted(root.iterdir()) if p.is_dir() and not p.is_symlink()
                   and (p / "configure.ac").is_file()]
        item["source_candidates"] = len(sources)
        if len(sources) != 1:
            item["status"] = "AMBIGUOUS_SOURCE"
            continue
        src = sources[0]
        files = [src / n for n in ("configure.ac", "aclocal.m4", "configure")]
        if (src / "m4").is_dir() and not (src / "m4").is_symlink():
            files += sorted((src / "m4").glob("*.m4"))
        need(len(files) <= 100, "MACRO_FILE_COUNT")
        for p in files:
            rel = str(p.relative_to(src))
            if not p.is_file() or p.is_symlink():
                item["files"].append({"file": rel, "status": "ABSENT"})
                continue
            data = read(p, 16*1024**2, True)
            text = data.decode("utf-8", "replace")
            item["files"].append({"file": rel, "sha256": hashlib.sha256(data).hexdigest(),
                                 "markers": {m: text.count(m) for m in MARKERS if m in text}})
        item["status"] = "OBSERVED_NOT_LICENCE_ADMISSION"
    return report


def main():
    need(len(sys.argv) == 1 and os.getuid() != 0 and
         os.environ.get("WSL_DISTRO_NAME") == "Ubuntu-24.04" and
         platform.machine() == "x86_64" and
         "microsoft-standard-wsl2" in platform.release().lower(), "WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$', Path("/etc/os-release").read_text(), re.M), "NOBLE_SCOPE")
    sys.dont_write_bytecode = True
    serial, prep, boot, builder = (module(k) for k in ("serial", "prep", "bootstrap", "builder"))
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve() == home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+", str(home)), "HOME_SCOPE")
    base = serial.private(home/"PilotODIN-DevBridge-v2")
    native = serial.private(base/"pillow-native-build-20261202")
    installed = serial.private(native/"installed")
    inputs = serial.private(base/"pillow-inputs-20261201")
    previous = serial.private(base/"pillow-builder-plan-20261202")
    results = {}
    deadline = time.monotonic()+600

    def check(name, fn):
        try:
            need(time.monotonic()<deadline, "READINESS_DEADLINE")
            result = fn()
            need(time.monotonic()<deadline, "READINESS_DEADLINE")
            results[name] = {"status":"PASS", "result":result}
        except Exception as exc:
            reason = str(exc)
            results[name] = {"status":"FAIL",
                "reason":reason if re.fullmatch(r"[A-Z0-9_]+", reason) else type(exc).__name__}

    def source():
        p = inputs/"pillow"
        need(p.resolve()==p and p.is_dir() and p.stat().st_uid==os.getuid(), "SOURCE_CUSTODY")
        env = {"PATH":"/usr/bin:/bin","HOME":str(serial.private(inputs/"git-home")),
               "LC_ALL":"C","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
               "GIT_OPTIONAL_LOCKS":"0","GIT_TERMINAL_PROMPT":"0","GIT_ALLOW_PROTOCOL":"file"}
        def git(*args):
            data = subprocess.check_output(["/usr/bin/git","-c","core.hooksPath=/dev/null",
                "-c","core.fsmonitor=false","-C",str(p),*args],env=env,
                stderr=subprocess.DEVNULL,timeout=30)
            need(len(data)<=4*1024**2,"GIT_OUTPUT")
            return data
        need(git("rev-parse","HEAD").strip().decode()==prep.PILLOW_COMMIT,"SOURCE_HEAD")
        need(not git("status","--porcelain","--untracked-files=all"),"SOURCE_DIRTY")
        for name,pin in {"setup.py":"c65b2caf12a367a7bd49c2d3f12427b9fc2fbca6",
                         "pyproject.toml":"d978f394324f634099f3eaf68947d250308b45a2",
                         "LICENSE":"c011511a4ab6bd2bc901608e6b4c0fad95fc410f"}.items():
            need(blob(read(p/name,2*1024**2,True))==pin,"PILLOW_SOURCE_PIN")
        tree=git("ls-tree","-r","-z","HEAD")
        entries=tree.split(b"\0")
        need(entries[-1]==b"" and 1<len(entries)<=20001,"SOURCE_TREE")
        return {"commit":prep.PILLOW_COMMIT,"tracked_entries":len(entries)-1,
                "tree_listing_sha256":hashlib.sha256(tree).hexdigest()}

    def graph():
        data=serial.raw(installed/"vcpkg/status",8*1024**2)
        return {"packages":len(prep.verify_native_status(data,serial.parse_status)),
                "status_sha256":hashlib.sha256(data).hexdigest()}

    def projection():
        prefix=installed/"pilotodin-x64-linux"
        rows=prep.native_projection_plan(prefix)
        pc=[rel for rel,kind,_ in rows if kind=="file" and rel.endswith(".pc")]
        references=[rel for rel in pc if str(prefix).encode() in read(prefix/rel,1024**2,True)]
        return {"entries":len(rows),"plan_sha256":hashlib.sha256(json.dumps(rows).encode()).hexdigest(),
                "pkgconfig_files":len(pc),"absolute_original_prefix_references":references,
                "macro_files_selected":0}

    def builder_inputs():
        expected={}
        for row in builder.ROWS:
            q=inputs/"archives"/row["filename"]
            size,meta,_=builder.EXPECTED[row["name"]]
            need(builder.verify(q,row)==size,"BUILDER_WHEEL_SIZE")
            builder.root_metadata(q,row["name"],row["version"],meta)
            expected[row["name"]]=(row["version"],meta)
        for row,name,version,meta in zip(builder.REUSE,("pip","packaging"),
                  ("26.3","26.4"),(builder.PIP_META,builder.PACKAGING_META)):
            q=base/"archives"/row["filename"]
            builder.verify(q,row)
            builder.root_metadata(q,name,version,meta)
            expected[name]=(version,meta)
        site=previous/"venv/lib/python3.11/site-packages"
        need(site.resolve()==site and site.is_dir(),"BUILDER_SITE")
        actual={}
        for q in sorted(site.glob("*.dist-info/METADATA")):
            data=read(q,2*1024**2,True)
            md=BytesParser().parsebytes(data)
            name=re.sub(r"[-_.]+","-",md["Name"].lower())
            need(name not in actual,"BUILDER_DUPLICATE")
            actual[name]=(md["Version"],hashlib.sha256(data).hexdigest())
        need(actual==expected,"BUILDER_METADATA_GRAPH")
        return {"archive_bodies":7,"installed_metadata":7,"builder_code_executed":False,
                "installed_file_integrity":"NOT_FULLY_VERIFIED"}

    def application():
        pinned=serial.private(base/"reviewed-inputs")
        files=set(boot.PINS)|{"qa/__init__.py","qa/c5_managed_dev/__init__.py"}
        dirs={str(p) for n in files for p in Path(n).parents if p!=Path(".")}
        for p in pinned.rglob("*"):
            rel=str(p.relative_to(pinned))
            need(rel in files or rel in dirs,"UNREVIEWED_VERIFIER_FILE")
            if rel in dirs:
                serial.private(p)
            else:
                data=serial.raw(p,2*1024**2)
                need(blob(data)==boot.PINS[rel] if rel in boot.PINS else not data,"VERIFIER_PIN")
        need(all((pinned/n).is_file() for n in files),"VERIFIER_MISSING")
        need(not any(n=="qa" or n.startswith("qa.") for n in sys.modules),"VERIFIER_PRELOADED")
        sys.path.insert(0,str(pinned))
        try:
            from qa.c5_managed_dev import profile_operations as ops, python_stage as p
            need(Path(ops.__file__).resolve()==pinned/"qa/c5_managed_dev/profile_operations.py"
                 and Path(p.__file__).resolve()==pinned/"qa/c5_managed_dev/python_stage.py","VERIFIER_ORIGIN")
            plan=json.loads(serial.raw(pinned/boot.MANIFEST,2*1024**2))
            decision=json.loads(serial.raw(pinned/boot.DECISION,2*1024**2))
            profile,reviewed,rows=boot.rows_for(plan,decision)
            lock=p.check_lock(serial.raw(pinned/boot.LOCK,2*1024**2),profile)
            ops.require_stage_use(reviewed,rows)
            for row in rows:
                need(time.monotonic()<deadline,"READINESS_DEADLINE")
                q=base/"archives"/row["filename"]
                boot.verify_body(q,row)
                ops.verify_staged_archive(q,row,reviewed["archives"][row["filename"]])
            return {"verified_archives":len(rows),"original_lock_blob":blob(lock),
                    "application_rows":len(profile["wheels"]),"pillow":"HELD_SOURCE_BUILD"}
        finally:
            sys.path.pop(0)

    def disk():
        free=shutil.disk_usage(base).free
        need(free>=8*1024**3,"DISK_FLOOR")
        return {"free_gib":round(free/1024**3,2)}

    lock=base/"stage.lock"
    need(serial.raw(lock,2)==b"1\n","LOCK_BINDING")
    with lock.open("rb") as guard:
        fcntl.flock(guard,fcntl.LOCK_SH|fcntl.LOCK_NB)
        check("disk_floor",disk)
        check("source_checkout",source)
        check("native_graph",graph)
        check("native_projection",projection)
        check("builder_inputs",builder_inputs)
        check("original_application_admission",application)
        check("historical_macro_scope",lambda:macro_evidence(native))
    print(json.dumps({"operation":OP,"results":results,
        "disposition":"READINESS_EVIDENCE_ONLY_WHEEL_EXECUTION_HELD",
        "licence_admission":"NOT_GRANTED","acceptance_credit":0},indent=2))
    return 0 if all(v["status"]=="PASS" for v in results.values()) else 1


if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        reason=str(exc)
        print(json.dumps({"operation":OP,"status":"STOP",
            "reason":reason if re.fullmatch(r"[A-Z0-9_]+",reason) else type(exc).__name__,
            "wheel_execution":"NOT_PERFORMED","acceptance_credit":0}))
        sys.exit(1)
