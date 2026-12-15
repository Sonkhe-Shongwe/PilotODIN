"""Repair the locked Cargo cache only; no product compilation or toolchain install."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import tomllib
import traceback

import rapid_local_engine_diagnostic as diag
from rapid_local_frontend_build import plain, digest
from rapid_build_doctor import TC, TARGET, LOCK, packages, classify

ROOT, LOCAL = diag.ROOT, diag.LOCAL
DOCTOR_HEAD = "8db62bebee5e7cb6410c9000b0828bd2831cbacb"
CHECKS = ("doctor_receipt", "locked_registry", "staged_inputs", "standard_cache_config",
          "pinned_toolchain", "locked_fetch", "offline_metadata", "lock_unchanged", "source_unchanged")
LABELS = ("prior_metadata", "locked_fetch", "offline_metadata")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--expected-head",required=True)
    parser.add_argument("--publish",action="store_true")
    args=parser.parse_args()
    need=diag.need
    need(os.name=="nt" and re.fullmatch(r"[0-9a-f]{40}",args.expected_head),"WINDOWS_HEAD")
    need(diag.git("rev-parse","HEAD")==args.expected_head and diag.git("branch","--show-current")==
         "feature/live-dev-workspace-20261023","HEAD_OR_BRANCH")
    need(not diag.git("status","--porcelain"),"WORKTREE_NOT_CLEAN")
    for p in (LOCAL,LOCAL/"diagnostics",LOCAL/"diagnostics/doctor-001"):
        plain(p,True)
    n=1
    while os.path.lexists(LOCAL/"diagnostics"/("cargo-cache-%03d"%n)):
        n+=1
    work=LOCAL/"diagnostics"/("cargo-cache-%03d"%n)
    need(subprocess.run(["git","check-ignore","-q","--",str(work.relative_to(ROOT))],cwd=ROOT).returncode==0,"WORKSPACE_NOT_IGNORED")
    work.mkdir()
    scratch=work/"scratch"
    scratch.mkdir()
    report={"schema":1,"scope":"LOCAL_LOCKED_CARGO_PROVISIONING","sourceHead":args.expected_head,
            "status":"FAIL","releaseQualified":False,"nativeDesktopVerified":False,
            "rustToolchain":TC,"checks":{},"doctorDiagnostics":{}}
    start=time.monotonic()
    stage="doctor_receipt"
    public=packages()
    def mark(k,v=True):
        report["checks"][k]=bool(v)
        print("RAPID_CARGO_CACHE",k,"PASS" if v else "FAIL",flush=True)
    def capture(label,p):
        plain(p,False)
        with p.open("rb") as inp:
            inp.seek(max(0,p.stat().st_size-131072))
            report["doctorDiagnostics"][label]=classify(inp.read(131072).decode("utf-8","replace"),public)
    try:
        prior=LOCAL/"diagnostics/doctor-001"
        receipt=prior/"summary.json"
        plain(receipt,False)
        need(receipt.stat().st_size<=65536,"RECEIPT_SIZE")
        old=json.loads(receipt.read_text(encoding="utf-8"))
        checks=old.get("checks",{})
        need(old.get("sourceHead")==DOCTOR_HEAD and old.get("status")=="FAIL" and
             checks.get("cargo_metadata") is False and
             all(checks.get(k) is True for k in ("minimal_default_link","minimal_explicit_link","registry_lock",
                 "cargo_executable","rustc_executable","source_unchanged")),"DOCTOR_RECEIPT_IDENTITY")
        capture("prior_metadata",prior/"cargo_metadata.log")
        mark("doctor_receipt")
        stage="locked_registry"
        need(not diag.git("diff","--name-only",DOCTOR_HEAD,args.expected_head,"--",
                          "frontend/src-tauri","third_party/tauri-plugin-shell-2.6.0"),"CRATE_SOURCE_CHANGED")
        plain(LOCK,False)
        original=digest(LOCK)
        need(diag.git("rev-parse","HEAD:frontend/src-tauri/Cargo.lock")==
             "f635ba1f8257266c242429e2b44ae94b039329b9","LOCK_BLOB_CHANGED")
        entries=tomllib.loads(LOCK.read_text(encoding="utf-8"))["package"]
        need(all("source" not in p or (p["source"]=="registry+https://github.com/rust-lang/crates.io-index"
                 and re.fullmatch(r"[0-9a-f]{64}",p.get("checksum",""))) for p in entries),"LOCK_REGISTRY")
        mark("locked_registry")
        stage="staged_inputs"
        staging=work/"source"
        for rel in diag.git("ls-files","--","frontend/src-tauri","third_party/tauri-plugin-shell-2.6.0").splitlines():
            path=Path(rel)
            need(not path.is_absolute() and ".." not in path.parts,"PATH_SCOPE")
            src=ROOT/path
            dst=staging/path
            plain(src,False)
            dst.parent.mkdir(parents=True,exist_ok=True)
            with src.open("rb") as inp,dst.open("xb") as out:
                shutil.copyfileobj(inp,out)
            need(digest(src)==digest(dst),"COPY_DIGEST")
        crate=staging/"frontend/src-tauri"
        lock=crate/"Cargo.lock"
        need(digest(lock)==original,"STAGED_LOCK")
        mark("staged_inputs")
        stage="standard_cache_config"
        # Reuse the same default Cargo cache as the successful Doctor toolchain.
        # Refuse custom config files rather than override the owner's settings
        # or allow an unexpected registry/source/mirror. Never read credentials.
        home=Path.home()/".cargo"
        plain(home,True)
        for parent in (home,*(p/".cargo" for p in (crate,*crate.parents))):
            for name in ("config","config.toml"):
                need(not os.path.lexists(parent/name),"CUSTOM_CARGO_CONFIG_PRESENT")
        mark("standard_cache_config")
        stage="pinned_toolchain"
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(
             ("PILOTODIN_","TAURI_","WEBVIEW2_","RUSTFLAGS","CARGO_","RUSTC_","PYTHON",
              "OPENAI_","ANTHROPIC_","HTTP_PROXY","HTTPS_PROXY","ALL_PROXY"))}
        env.update(TEMP=str(scratch),TMP=str(scratch),TMPDIR=str(scratch),
                   CARGO_HOME=str(home),CARGO_TARGET_DIR=str(work/"cargo-target"),
                   CARGO_REGISTRIES_CRATES_IO_PROTOCOL="sparse",CARGO_NET_RETRY="0",
                   CARGO_HTTP_TIMEOUT="90",CARGO_HTTP_CHECK_REVOKE="true",
                   CARGO_BUILD_JOBS="1",RUSTUP_AUTO_INSTALL="0",RUSTUP_TOOLCHAIN=TC,
                   CARGO_NET_OFFLINE="true")
        rustup=shutil.which("rustup")
        need(rustup,"RUSTUP_MISSING")
        def resolve(name):
            p=Path(subprocess.check_output([rustup,"which","--toolchain",TC,name],
                   cwd=crate,env=env,text=True,timeout=30).strip())
            need(p.is_absolute() and p.name.lower()==name+".exe" and p.parent.parent.name==TC,"TOOL_IDENTITY")
            plain(p.parent.parent,True)
            plain(p.parent,True)
            plain(p,False)
            version=subprocess.check_output([str(p),"--version"],cwd=crate,env=env,text=True,timeout=30)
            need(version.startswith(name+" 1.99.1 "),"TOOL_VERSION")
            return p
        cargo,rustc=resolve("cargo"),resolve("rustc")
        need(cargo.parent==rustc.parent,"TOOL_PAIR")
        env.update(RUSTC=str(rustc),PATH=str(cargo.parent)+os.pathsep+env["PATH"])
        mark("pinned_toolchain")
        stage="locked_fetch"
        print("Only locked crates.io dependencies will be fetched into the existing Cargo cache.",flush=True)
        print("Internet data and disk space may be used; no toolchain installation or source/lock changes.",flush=True)
        if input("Allow this locked dependency download? [y/N]: ").strip().lower()!="y":
            raise RuntimeError("DOWNLOAD_DECLINED")
        def run(label,argv,settings,seconds):
            log=work/(label+".log")
            print("RAPID_CARGO_CACHE_BEGIN",label,flush=True)
            with log.open("xb") as out:
                try:
                    result=subprocess.run([str(x) for x in argv],cwd=crate,env=settings,
                          stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,timeout=seconds)
                    ok=result.returncode==0
                except (OSError,subprocess.TimeoutExpired):
                    ok=False
            if not ok:
                capture(label,log)
            mark(label,ok)
            return ok
        online={**env,"CARGO_NET_OFFLINE":"false"}
        fetched=run("locked_fetch",[cargo,"fetch","--locked","--target",TARGET],online,900)
        need(digest(lock)==original and digest(LOCK)==original,"LOCK_CHANGED")
        stage="offline_metadata"
        # Even if fetching failed, test offline once to record actual readiness.
        resolved=run("offline_metadata",[cargo,"metadata","--format-version","1","--frozen",
                     "--filter-platform",TARGET,"--features","tauri/custom-protocol"],env,180)
        mark("lock_unchanged",digest(lock)==original and digest(LOCK)==original)
        mark("source_unchanged",diag.git("rev-parse","HEAD")==args.expected_head and not diag.git("status","--porcelain"))
        report["status"]="PASS" if fetched and resolved and report["checks"]["lock_unchanged"] and report["checks"]["source_unchanged"] else "FAIL"
        if report["status"]!="PASS":
            report["failureStage"]="locked_fetch" if not fetched else "offline_metadata"
            report["failure"]="CARGO_DEPENDENCIES_UNRESOLVED"
    except Exception as exc:
        report["failureStage"]=stage
        report["failure"]=str(exc) if isinstance(exc,RuntimeError) and re.fullmatch(r"[A-Z0-9_ -]+",str(exc)) else type(exc).__name__
        with (work/"traceback.log").open("x",encoding="utf-8") as out:
            traceback.print_exc(file=out)
    finally:
        report["durationMs"]=round((time.monotonic()-start)*1000)
        with (work/"summary.json").open("x",encoding="utf-8") as out:
            json.dump(report,out,indent=2)
        print(json.dumps(report,indent=2),flush=True)
    print("RAPID_CARGO_CACHE_"+report["status"],flush=True)
    if args.publish:
        subprocess.run([sys.executable,str(ROOT/"tools/rapid_local_evidence.py"),
                        "--expected-head",args.expected_head,"--run",work.relative_to(LOCAL).as_posix(),
                        "--publish"],cwd=ROOT,check=True,timeout=300)
    return 0 if report["status"]=="PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())
