"""Build an isolated native desktop from retained frontend/engine; guided synthetic witness."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import traceback

import rapid_local_engine_diagnostic as diag
from rapid_local_frontend_build import plain, digest

FRONT_HEAD = "fab89779bbbb3db1c525534a3d49b244b59932d4"
FRONT_HASH = "4e265689b280ce3d071e7c0efa12a3d51c8594dcbdf98868a27769fbf8dbbd94"
ENGINE_HEAD = "b2c4e57e65d5fe4dbe2b54240a9ff400acd0a5fa"
ENGINE_HASH = "ef04cc4eeedb8d9dc2216d2eff13c76bc5aa95f72237fd8b15e513c0b7b089c5"
TARGET = "x86_64-pc-windows-msvc"
CSV = diag.CSV
ROOT = diag.ROOT
LOCAL = diag.LOCAL

def copy_file(src, dst):
    plain(src, False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as inp, dst.open("xb") as out:
        shutil.copyfileobj(inp, out)
    diag.need(digest(src) == digest(dst), "COPY_DIGEST")

def file_set(root):
    plain(root, True)
    result = {}
    for folder, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            plain(Path(folder)/name, True)
        for name in files:
            f = Path(folder)/name
            result[f.relative_to(root).as_posix()] = (f.stat().st_size, digest(f))
    return result

def window_visible(pid):
    user = ctypes.WinDLL("user32", use_last_error=True)
    cbtype = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user.IsWindowVisible.argtypes = (wintypes.HWND,)
    user.EnumWindows.argtypes = (cbtype, wintypes.LPARAM)
    seen = []
    @cbtype
    def callback(hwnd, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(hwnd):
            seen.append(True)
        return True
    user.EnumWindows(callback, 0)
    return bool(seen)

def engine_count(exe, env):
    # Query only the retained sidecar image name and return exact-path count.
    code = "$ErrorActionPreference='Stop'; $p=@(Get-CimInstance Win32_Process -Filter \"Name='pilotodin-engine.exe'\" | Where-Object { $_.ExecutablePath -eq $env:RAPID_WITNESS_ENGINE }); $p.Count"
    raw = subprocess.check_output(["powershell.exe","-NoProfile","-NonInteractive","-Command",code],
                                  cwd=exe.parent, env={**env,"RAPID_WITNESS_ENGINE":str(exe)}, timeout=30)
    return int(raw.strip())

def wait_for(fn, seconds):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if fn():
            return True
        time.sleep(1)
    return False

def persisted(profile, original):
    db = profile / "data/pilotodin.sqlite3"
    plain(db.parent, True)
    plain(db, False)
    # Read after owned application/engine settlement only.
    with sqlite3.connect(db.as_uri()+"?mode=ro", uri=True, timeout=5) as con:
        rows = con.execute("SELECT id,filename,dataset_path,profile FROM projects").fetchall()
        diag.need(len(rows)==1, "PROJECT_COUNT")
        pid, filename, dataset, raw = rows[0]
        path = Path(dataset)
        diag.need(path.parent == profile / "data/datasets" and filename == original.name,
                  "SYNTHETIC_DATASET_SCOPE")
        plain(path.parent, True)
        diag.need(digest(path) == digest(original), "ORIGINAL_DATA_DIGEST")
        diag.profile_ok(json.loads(raw))
        state = con.execute("SELECT original_sha256,current_version FROM quality_state WHERE project_id=?", (pid,)).fetchone()
        diag.need(state == (digest(original),0), "QUALITY_ORIGINAL_STATE")
        return pid

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    need = diag.need
    need(os.name=="nt" and re.fullmatch(r"[0-9a-f]{40}",args.expected_head), "WINDOWS_HEAD")
    need(diag.git("rev-parse","HEAD")==args.expected_head, "HEAD_MISMATCH")
    need(diag.git("branch","--show-current")=="feature/live-dev-workspace-20261023", "BRANCH")
    need(not diag.git("status","--porcelain"), "WORKTREE_NOT_CLEAN")
    state = json.loads(diag.git("show", args.expected_head+":CONTINUATION_STATE.json"))
    need(state.get("task", {}).get("local_first_migration", {}).get("hosted_activation")
         != "SUSPENDED_DURING_MIGRATION", "MIGRATION_LEGACY_NATIVE_HELD")
    need(state.get("task", {}).get("local_native", {}).get("fourth", {}).get("local_relaunch_held") is False,
         "NATIVE004_STATE_HOLD")
    # Owner reported a forced PC restart after native-004 became unresponsive.
    # Do not relaunch or rebuild on this device until that incident is reconciled.
    need(not os.path.lexists(LOCAL/"desktop/native-004"),"NATIVE004_POST_RESET_HOLD")
    for p in (LOCAL, LOCAL/"desktop", LOCAL/"engine"):
        plain(p, True)
    n=1
    while os.path.lexists(LOCAL/"desktop"/("native-%03d"%n)):
        n+=1
    work=LOCAL/"desktop"/("native-%03d"%n)
    need(subprocess.run(["git","check-ignore","-q","--",str(work.relative_to(ROOT))],cwd=ROOT).returncode==0,"WORKSPACE_NOT_IGNORED")
    work.mkdir()
    report={"schema":1,"scope":"LOCAL_ISOLATED_NATIVE_SYNTHETIC_DESKTOP","sourceHead":args.expected_head,
            "status":"FAIL","nativeDesktopVerified":False,"releaseQualified":False,"checks":{}}
    stage="retained_inputs"
    start=time.monotonic()
    def mark(k,v=True):
        report["checks"][k]=v
        print("RAPID_NATIVE",k,json.dumps(v),flush=True)
    try:
        cache=LOCAL/"diagnostics/cargo-cache-001"
        plain(LOCAL/"diagnostics",True)
        plain(cache,True)
        cache_receipt=cache/"summary.json"
        plain(cache_receipt,False)
        need(cache_receipt.stat().st_size<=65536,"CACHE_RECEIPT_SIZE")
        provision=json.loads(cache_receipt.read_text(encoding="utf-8"))
        need(provision.get("scope")=="LOCAL_LOCKED_CARGO_PROVISIONING"
             and provision.get("sourceHead")=="97d3f503550f5811ebf343db42799f62d25290d0"
             and provision.get("status")=="PASS"
             and all(provision.get("checks",{}).get(k) is True for k in
                 ("doctor_receipt","locked_registry","staged_inputs","standard_cache_config",
                  "pinned_toolchain","locked_fetch","offline_metadata","lock_unchanged","source_unchanged"))
             and not diag.git("diff","--name-only",provision["sourceHead"],args.expected_head,"--",
                              "frontend/src-tauri","third_party/tauri-plugin-shell-2.6.0"),
             "CACHE_RECEIPT_IDENTITY")
        mark("locked_cache_verified")
        front=LOCAL/"desktop/frontend-001"
        engine=LOCAL/"engine/packaged-003"
        for p in (front,front/"dist",engine,engine/"dist"):
            plain(p,True)
        manifest=front/"manifest.json"
        # Full digest recovered from the native-002 published evidence.
        # Also verify the original retained PASS receipt.
        receipt_file=front/"summary.json"
        plain(receipt_file,False)
        need(receipt_file.stat().st_size<=65536,"FRONTEND_RECEIPT_SCOPE")
        receipt=json.loads(receipt_file.read_text(encoding="utf-8"))
        actual=digest(manifest)
        report["frontendManifestSha256"]=actual
        recorded=receipt.get("output",{}).get("manifestSha256")
        need(receipt.get("scope")=="LOCAL_RELEASE_FRONTEND_BUILD_ONLY"
             and receipt.get("sourceHead")==FRONT_HEAD
             and receipt.get("status")=="PASS"
             and receipt.get("nativeDesktopVerified") is False
             and all(receipt.get("checks",{}).get(k) is True for k in
                     ("dependency_metadata","typescript","vite","retained_output_identity"))
             and receipt.get("output",{}).get("files")==21
             and receipt.get("output",{}).get("bytes")==1290630
             and receipt.get("output",{}).get("relativeDist")==".pilotodin-local/desktop/frontend-001/dist",
             "FRONTEND_RECEIPT_IDENTITY")
        need(isinstance(recorded,str) and re.fullmatch(r"[0-9a-f]{64}",recorded)
             and actual==recorded==FRONT_HASH,
             "FRONTEND_MANIFEST_IDENTITY")
        m=json.loads(manifest.read_text(encoding="utf-8"))
        need(m.get("inputs")==receipt.get("inputSha256")
             and isinstance(m.get("inputs"),dict)
             and set(m["inputs"])=={"package.json","package-lock.json"}
             and all(digest(ROOT/"frontend"/k)==v for k,v in m["inputs"].items()),
             "FRONTEND_LOCK_IDENTITY")
        need(m["sourceHead"]==FRONT_HEAD,"FRONTEND_HEAD")
        expected={f["path"]:(f["bytes"],f["sha256"]) for f in m["files"]}
        need(len(expected)==21 and sum(x[0] for x in expected.values())==1290630 and file_set(front/"dist")==expected,"FRONTEND_OUTPUT_IDENTITY")
        # The frontend source/lock is unchanged since the retained Vite build.
        changed=diag.git("diff","--name-only",FRONT_HEAD,args.expected_head,"--","frontend",":(exclude)frontend/src-tauri")
        need(not changed,"FRONTEND_SOURCE_CHANGED")
        prior=engine/"summary.json"
        plain(prior,False)
        p=json.loads(prior.read_text(encoding="utf-8"))
        engine_exe=engine/"dist/pilotodin-engine.exe"
        need(p.get("sourceHead")==ENGINE_HEAD and p.get("status")=="PASS" and
             p.get("binary",{}).get("sha256")==ENGINE_HASH and digest(engine_exe)==ENGINE_HASH
             and engine_exe.stat().st_size==109040595,"ENGINE_OUTPUT_IDENTITY")
        need(not diag.git("diff","--name-only",ENGINE_HEAD,args.expected_head,"--","backend"),"ENGINE_SOURCE_CHANGED")
        mark("retained_inputs")
        stage="desktop_staging"
        # Copy only tracked crate/vendor inputs, not existing ignored binaries or targets.
        files=diag.git("ls-files","--","frontend/src-tauri","third_party/tauri-plugin-shell-2.6.0").splitlines()
        staging=work/"source"
        for rel in files:
            path=Path(rel)
            need(not path.is_absolute() and ".." not in path.parts,"TRACKED_PATH_SCOPE")
            copy_file(ROOT/path,staging/path)
        crate=staging/"frontend/src-tauri"
        dist=staging/"frontend/dist"
        for rel in expected:
            copy_file(front/"dist"/rel,dist/rel)
        need(file_set(dist)==expected,"STAGED_FRONTEND_IDENTITY")
        copy_file(engine_exe,crate/"binaries"/("pilotodin-engine-"+TARGET+".exe"))
        profile=work/"app-profile"
        profile.mkdir()
        config=json.loads((crate/"tauri.conf.json").read_text(encoding="utf-8"))
        config["productName"]="PilotODIN Isolated Development"
        config["identifier"]="com.pilotodin.p4isolatednativedev"
        config["app"]["appDirectoriesOverride"]=str(profile)
        config["app"]["windows"][0]["title"]="PilotODIN | ISOLATED DEV - SYNTHETIC ONLY"
        config["app"]["windows"][0]["dataDirectory"]=str(profile/"webview")
        config["build"].pop("devUrl",None)
        config["build"].pop("beforeDevCommand",None)
        config["build"].pop("beforeBuildCommand",None)
        config["bundle"]["active"]=False
        config["bundle"]["externalBin"]=["binaries/pilotodin-engine"]
        config["bundle"]["resources"]=[]
        (crate/"tauri.conf.json").write_text(json.dumps(config,indent=2),encoding="utf-8")
        mark("isolated_staging")
        stage="cargo_build"
        scratch=work/"scratch"
        scratch.mkdir()
        target=work/"cargo-target"
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(
             ("PILOTODIN_","TAURI_","WEBVIEW2_","RUSTFLAGS","CARGO_","RUSTC_","PYTHON","OPENAI_","ANTHROPIC_"))}
        env.update(TEMP=str(scratch),TMP=str(scratch),TMPDIR=str(scratch),
                   CARGO_TARGET_DIR=str(target),CARGO_NET_OFFLINE="true",CARGO_BUILD_JOBS="1",
                   CARGO_HOME=str(Path.home()/".cargo"),CARGO_REGISTRIES_CRATES_IO_PROTOCOL="sparse")
        stage="toolchain_admission"
        # The installed stable default fails to resolve cargo/rustc. Use the
        # independently owner-demonstrated version without modifying rustup.
        tc="1.99.1-x86_64-pc-windows-msvc"
        rustup=shutil.which("rustup")
        need(rustup,"RUSTUP_MISSING")
        env.update(RUSTUP_AUTO_INSTALL="0",RUSTUP_TOOLCHAIN=tc)
        def resolve_tool(name):
            result=subprocess.run([rustup,"which","--toolchain",tc,name],
                                  cwd=crate,env=env,capture_output=True,text=True,timeout=30)
            need(result.returncode==0,"PINNED_TOOLCHAIN_UNAVAILABLE")
            path=Path(result.stdout.strip())
            need(path.is_absolute() and path.name.lower()==name+".exe"
                 and path.parent.parent.name==tc,"PINNED_TOOLCHAIN_IDENTITY")
            plain(path.parent.parent,True)
            plain(path.parent,True)
            plain(path,False)
            return path
        cargo=resolve_tool("cargo")
        rustc=resolve_tool("rustc")
        need(cargo.parent==rustc.parent,"PINNED_TOOLCHAIN_IDENTITY")
        env.update(RUSTC=str(rustc),PATH=str(cargo.parent)+os.pathsep+env["PATH"])
        cargo_v=subprocess.check_output([str(cargo),"--version"],cwd=crate,env=env,text=True,timeout=30).strip()
        rustc_v=subprocess.check_output([str(rustc),"--version"],cwd=crate,env=env,text=True,timeout=30).strip()
        need(cargo_v.startswith("cargo 1.99.1 ") and rustc_v.startswith("rustc 1.99.1 "),
             "PINNED_TOOLCHAIN_VERSION")
        report["rustToolchain"]="1.99.1-x86_64-pc-windows-msvc"
        mark("pinned_toolchain")
        stage="cargo_build"
        print("RAPID_NATIVE_BEGIN cargo_build (output in cargo-build.log)",flush=True)
        with (work/"cargo-build.log").open("xb") as out:
            result=subprocess.run([cargo,"build","--frozen","--release","--target",TARGET,
                                   "--features","tauri/custom-protocol","--bin","pilotodin-desktop"],
                                  cwd=crate,env=env,stdout=out,stderr=subprocess.STDOUT,timeout=3600)
        report["cargoExitCode"]=result.returncode
        if result.returncode!=0:
            # Only publish fixed categories/standard rustc error identifiers.
            # Raw compiler lines can contain paths and remain local.
            with (work/"cargo-build.log").open("rb") as log:
                log.seek(max(0,(work/"cargo-build.log").stat().st_size-131072))
                raw_tail=log.read(131072).decode("utf-8",errors="replace")
                tail=raw_tail.lower()
            from rapid_build_doctor import classify, packages
            report["doctorDiagnostics"]={"native_cargo":classify(raw_tail,packages())}
            rules=(
                ("not applicable to the", "RUSTUP_COMPONENT_UNAVAILABLE"),
                ("no matching package named", "OFFLINE_PACKAGE_UNAVAILABLE"),
                ("attempting to make an http request", "OFFLINE_DOWNLOAD_REQUIRED"),
                ("failed to download", "DEPENDENCY_DOWNLOAD_FAILED"),
                ("lock file", "LOCKFILE_ERROR"),
                ("linker ", "LINKER_ERROR"),
                ("could not find native static library", "NATIVE_LIBRARY_MISSING"),
                ("failed to run custom build command", "BUILD_SCRIPT_FAILED"),
                ("could not compile", "RUST_COMPILE_FAILED"))
            report["cargoDetailCode"]=next((code for phrase,code in rules if phrase in tail),"UNCLASSIFIED")
            codes=sorted(set(re.findall(r"\berror\[e([0-9]{4})\]",tail)))[:10]
            report["rustErrorCodes"]=["E"+code for code in codes]
        need(result.returncode==0,"CARGO_BUILD_FAILED")
        need(digest(crate/"Cargo.lock")==digest(ROOT/"frontend/src-tauri/Cargo.lock"),"CARGO_LOCK_CHANGED")
        mark("cargo_build")
        stage="desktop_binary"
        launch=work/"launch"
        launch.mkdir()
        exe=launch/"pilotodin-desktop.exe"
        sidecar=launch/"pilotodin-engine.exe"
        copy_file(target/TARGET/"release/pilotodin-desktop.exe",exe)
        copy_file(engine_exe,sidecar)
        report["binary"]={"sha256":digest(exe),"bytes":exe.stat().st_size}
        mark("desktop_binary")
        original=work/"rapid_synthetic_revenue.csv"
        with original.open("xb") as out:
            out.write(CSV)
        source_sha=digest(original)
        prior_id=None
        for i in (1,2):
            stage="native_session_"+str(i)
            need(engine_count(sidecar,env)==0,"ENGINE_ALREADY_RUNNING")
            print("\nSESSION",i,flush=True)
            if i==1:
                print("In the new window, choose New Project / import CSV. Use only this file:",original,flush=True)
                print("Confirm that the 3 rows and 2 columns appear, then close the app normally.",flush=True)
            else:
                print("Reopen the same saved project. Confirm its profile, then close normally.",flush=True)
            with (work/("desktop-%d.log"%i)).open("xb") as log:
                proc=subprocess.Popen([str(exe)],cwd=launch,env=env,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
                ready=time.monotonic()
                need(wait_for(lambda:proc.poll() is None and window_visible(proc.pid),90),"NATIVE_WINDOW_NOT_OBSERVED")
                mark("native_window_"+str(i),{"readyMs":round((time.monotonic()-ready)*1000)})
                need(wait_for(lambda:proc.poll() is None and engine_count(sidecar,env)>0,120),"NATIVE_ENGINE_NOT_OBSERVED")
                mark("native_engine_"+str(i))
                try:
                    proc.wait(timeout=600)
                except subprocess.TimeoutExpired:
                    raise RuntimeError("NATIVE_CLOSE_NOT_SETTLED")
                mark("native_exit_"+str(i),{"settled":True,"exitCode":proc.returncode})
                need(proc.returncode==0,"NATIVE_EXIT_NONZERO")
                need(wait_for(lambda:engine_count(sidecar,env)==0,45),"NATIVE_ENGINE_NOT_SETTLED")
                mark("native_engine_settled_"+str(i))
            stage="native_persistence_"+str(i)
            pid=persisted(profile,original)
            need(prior_id is None or prior_id==pid,"REOPEN_IDENTITY")
            prior_id=pid
            mark("native_persistence_"+str(i))
            # Distinguish owner observation from independent DB/process evidence.
            answer=input("Did the requested project profile appear in the actual app? [y/N]: ").strip().lower()
            mark("owner_ui_"+str(i),answer=="y")
            need(answer=="y","OWNER_UI_NOT_CONFIRMED")
        need(digest(original)==source_sha and digest(sidecar)==ENGINE_HASH and
             digest(engine_exe)==ENGINE_HASH and digest(exe)==report["binary"]["sha256"] and
             file_set(front/"dist")==expected,"RETAINED_INPUT_CHANGED")
        need(diag.git("rev-parse","HEAD")==args.expected_head and not diag.git("status","--porcelain"),"SOURCE_CHANGED")
        mark("source_and_binary_unchanged")
        report["status"]="PASS"
        report["nativeDesktopVerified"]=True
    except Exception as exc:
        report["failureStage"]=stage
        report["failure"]=str(exc) if isinstance(exc,RuntimeError) and re.fullmatch(r"[A-Z0-9_ -]+",str(exc)) else type(exc).__name__
        with (work/"traceback.log").open("x",encoding="utf-8") as out:
            traceback.print_exception(type(exc),exc,exc.__traceback__,file=out)
        print("If a native window remains open, close it normally; do not start a second build.",flush=True)
    finally:
        report["durationMs"]=round((time.monotonic()-start)*1000)
        with (work/"summary.json").open("x",encoding="utf-8") as out:
            json.dump(report,out,indent=2)
        print(json.dumps(report,indent=2),flush=True)
    print("RAPID_LOCAL_NATIVE_"+report["status"],flush=True)
    if args.publish:
        subprocess.run([sys.executable,str(ROOT/"tools/rapid_local_evidence.py"),"--expected-head",args.expected_head,
                        "--run",work.relative_to(LOCAL).as_posix(),"--publish"],cwd=ROOT,check=True)
    return 0 if report["status"]=="PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())
