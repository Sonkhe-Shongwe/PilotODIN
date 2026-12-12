"""RAPID Build Doctor: offline, retained diagnostic evidence, no product build."""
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

ROOT, LOCAL = diag.ROOT, diag.LOCAL
TC = "1.99.1-x86_64-pc-windows-msvc"
TARGET = "x86_64-pc-windows-msvc"
PRIOR_HEAD = "30c320aa0778cfedb2f72125dfffab832cab4125"
LOCK = ROOT / "frontend/src-tauri/Cargo.lock"
CHECKS = ("prior_failure_receipt", "retained_manifest", "retained_engine",
          "staged_lock", "staged_config", "registry_lock", "cargo_executable",
          "rustc_executable", "rust_std", "msvc_tools", "windows_sdk",
          "webview2_observed", "cargo_metadata", "minimal_default_link",
          "minimal_explicit_link", "source_unchanged")
RULES = (
    ("not applicable to the", "RUSTUP_COMPONENT_UNAVAILABLE"),
    ("no matching package named", "OFFLINE_PACKAGE_UNAVAILABLE"),
    ("attempting to make an http request", "OFFLINE_DOWNLOAD_REQUIRED"),
    ("failed to download", "DEPENDENCY_DOWNLOAD_FAILED"),
    ("failed to get ", "DEPENDENCY_RESOLUTION_FAILED"),
    ("failed to select a version", "DEPENDENCY_VERSION_CONFLICT"),
    ("failed to load source for dependency", "DEPENDENCY_SOURCE_FAILED"),
    ("failed to parse manifest", "MANIFEST_PARSE_FAILED"),
    ("failed to parse lock file", "LOCKFILE_PARSE_FAILED"),
    ("lock file needs to be updated", "LOCKFILE_UPDATE_REQUIRED"),
    ("lockfile needs to be updated", "LOCKFILE_UPDATE_REQUIRED"),
    ("lock file", "LOCKFILE_ERROR"),
    ("no targets specified", "MANIFEST_TARGET_MISSING"),
    ("failed to read", "REQUIRED_FILE_UNREADABLE"),
    ("could not execute process", "PROCESS_EXEC_FAILED"),
    ("is not recognized as an internal", "TOOL_COMMAND_UNAVAILABLE"),
    ("linker ", "LINKER_ERROR"),
    ("lnk1104", "LINKER_FILE_MISSING"),
    ("could not find native static library", "NATIVE_LIBRARY_MISSING"),
    ("failed to run custom build command", "BUILD_SCRIPT_FAILED"),
    ("could not compile", "RUST_COMPILE_FAILED"),
    ("offline mode", "OFFLINE_MODE"),
    ("--frozen", "FROZEN_MODE"),
    ("access is denied", "ACCESS_DENIED"),
    ("os error 2", "FILE_NOT_FOUND"),
    ("os error 3", "PATH_NOT_FOUND"),
    ("os error 5", "ACCESS_DENIED"),
    ("filename or extension is too long", "PATH_TOO_LONG"),
    ("os error 206", "PATH_TOO_LONG"),
    ("not enough space", "DISK_SPACE"),
    ("requires rustc", "RUST_VERSION_REQUIREMENT"),
    ("is not supported", "UNSUPPORTED_SETTING"),
)
# Public diagnostic phrases only, not interpolated arbitrary text.
MESSAGES = {
    "RUSTUP_COMPONENT_UNAVAILABLE": "Rustup could not resolve a toolchain component.",
    "OFFLINE_PACKAGE_UNAVAILABLE": "Cargo could not find a required package in offline mode.",
    "OFFLINE_DOWNLOAD_REQUIRED": "Cargo attempted an HTTP request while offline.",
    "DEPENDENCY_DOWNLOAD_FAILED": "Cargo failed to download a dependency.",
    "DEPENDENCY_RESOLUTION_FAILED": "Cargo failed to obtain a dependency.",
    "DEPENDENCY_VERSION_CONFLICT": "Cargo failed to select a dependency version.",
    "DEPENDENCY_SOURCE_FAILED": "Cargo failed to load a dependency source.",
    "MANIFEST_PARSE_FAILED": "Cargo failed to parse a manifest.",
    "LOCKFILE_PARSE_FAILED": "Cargo failed to parse the lockfile.",
    "LOCKFILE_UPDATE_REQUIRED": "Cargo requires a lockfile update.",
    "LOCKFILE_ERROR": "Cargo reported a lockfile error.",
    "MANIFEST_TARGET_MISSING": "Cargo found no targets in a manifest.",
    "REQUIRED_FILE_UNREADABLE": "Cargo could not read a required file.",
    "PROCESS_EXEC_FAILED": "A required build process could not be executed.",
    "TOOL_COMMAND_UNAVAILABLE": "A required command was unavailable.",
    "LINKER_ERROR": "A linker error was reported.",
    "LINKER_FILE_MISSING": "MSVC reported LNK1104 (cannot open file).",
    "NATIVE_LIBRARY_MISSING": "A required native library was not found.",
    "BUILD_SCRIPT_FAILED": "A dependency build script failed.",
    "RUST_COMPILE_FAILED": "Rust compilation failed.",
    "OFFLINE_MODE": "Cargo mentioned offline mode.",
    "FROZEN_MODE": "Cargo mentioned frozen mode.",
    "ACCESS_DENIED": "A filesystem or process access was denied.",
    "FILE_NOT_FOUND": "A required file was not found.",
    "PATH_NOT_FOUND": "A required path was not found.",
    "PATH_TOO_LONG": "A path exceeded an operating-system limit.",
    "DISK_SPACE": "Insufficient disk space was reported.",
    "RUST_VERSION_REQUIREMENT": "A dependency requires a different Rust version.",
    "UNSUPPORTED_SETTING": "A setting or capability is unsupported.",
    "UNCLASSIFIED": "No recognized diagnostic phrase; original log retained locally.",
}
def packages():
    # Only exact public package names/versions already in the tracked lock.
    plain(LOCK, False)
    entries=tomllib.loads(LOCK.read_text(encoding="utf-8"))["package"]
    return {p["name"]+"@"+p["version"] for p in entries
            if p.get("source")=="registry+https://github.com/rust-lang/crates.io-index"
            and re.fullmatch(r"[A-Za-z0-9_-]{1,80}",p["name"])
            and re.fullmatch(r"[0-9A-Za-z.+-]{1,50}",p["version"])}

def classify(text, public):
    lower=text.lower()
    codes=list(dict.fromkeys(code for phrase,code in RULES if phrase in lower))[:12]
    # Select only an exact name AND version mentioned in error context.
    matches=[]
    for item in sorted(public):
        name,version=item.split("@",1)
        if re.search(r"(?<![\w-])"+re.escape(name)+r"(?:[@ ]v?|[/\\])"+re.escape(version)+r"(?![\w.+-])",text,re.I):
            matches.append(item)
    return {"codes":codes or ["UNCLASSIFIED"],"packages":matches[:20],
            "rustCodes":sorted(set(re.findall(r"\b(?:error\[)?(E[0-9]{4}|LNK[0-9]{4})\b",text,re.I)))[:12]}

def safe_diagnostic(value, public):
    # Reconstruct on publication; never send an unrecognized raw message.
    if not isinstance(value,dict):
        return {}
    codes=value.get("codes",[])
    if not isinstance(codes,list):
        codes=[]
    codes=list(dict.fromkeys(x for x in codes[:12] if isinstance(x,str) and x in MESSAGES))
    pkgs=value.get("packages",[])
    if not isinstance(pkgs,list):
        pkgs=[]
    rust=value.get("rustCodes",[])
    if not isinstance(rust,list):
        rust=[]
    return {"codes":codes,"messages":[MESSAGES[x] for x in codes],
            "packages":[x for x in pkgs[:20] if isinstance(x,str) and x in public],
            "rustCodes":[x.upper() for x in rust[:12] if isinstance(x,str) and re.fullmatch(r"(?:E|LNK)[0-9]{4}",x,re.I)]}

def self_test():
    x=classify("error: failed to download foo v1.2.3\nprivate C:\\Secret\\PRIVATE-MARKER",{"foo@1.2.3"})
    y=safe_diagnostic({**x,"messages":["PRIVATE-MARKER"],"packages":["foo@1.2.3","PRIVATE-MARKER"]},{"foo@1.2.3"})
    diag.need(y["packages"]==["foo@1.2.3"] and "DEPENDENCY_DOWNLOAD_FAILED" in y["codes"]
              and "PRIVATE-MARKER" not in json.dumps(y),"DOCTOR_CLASSIFIER_SELF_TEST")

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
    self_test()
    for p in (LOCAL,LOCAL/"desktop",LOCAL/"desktop/native-003",LOCAL/"diagnostics"):
        plain(p,True)
    n=1
    while os.path.lexists(LOCAL/"diagnostics"/("doctor-%03d"%n)):
        n+=1
    work=LOCAL/"diagnostics"/("doctor-%03d"%n)
    need(subprocess.run(["git","check-ignore","-q","--",str(work.relative_to(ROOT))],cwd=ROOT).returncode==0,"WORKSPACE_NOT_IGNORED")
    work.mkdir()
    scratch=work/"scratch"
    scratch.mkdir()
    start=time.monotonic()
    report={"schema":1,"scope":"LOCAL_BUILD_DOCTOR_OFFLINE","sourceHead":args.expected_head,
            "status":"FAIL","releaseQualified":False,"nativeDesktopVerified":False,
            "rustToolchain":TC,"checks":{},"doctorDiagnostics":{}}
    public=packages()
    prior=LOCAL/"desktop/native-003"
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(
         ("PILOTODIN_","TAURI_","WEBVIEW2_","RUSTFLAGS","CARGO_","RUSTC_","PYTHON","OPENAI_","ANTHROPIC_"))}
    env.update(TEMP=str(scratch),TMP=str(scratch),TMPDIR=str(scratch),
               CARGO_TARGET_DIR=str(work/"cargo-target"),CARGO_NET_OFFLINE="true",
               CARGO_BUILD_JOBS="1",RUSTUP_AUTO_INSTALL="0",RUSTUP_TOOLCHAIN=TC)
    def mark(key,ok):
        report["checks"][key]=bool(ok)
        print("BUILD_DOCTOR",key,"PASS" if ok else "FAIL",flush=True)
    def run(label,argv,*,cwd=work,use_env=None,timeout=45):
        path=work/(label+".log")
        print("BUILD_DOCTOR_BEGIN",label,flush=True)
        try:
            with path.open("xb") as out:
                result=subprocess.run([str(x) for x in argv],cwd=cwd,env=use_env or env,
                                      stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,timeout=timeout)
            ok=result.returncode==0
        except (OSError,subprocess.TimeoutExpired):
            ok=False
        if not ok and path.exists():
            with path.open("rb") as inp:
                inp.seek(max(0,path.stat().st_size-131072))
                report["doctorDiagnostics"][label]=classify(inp.read(131072).decode("utf-8","replace"),public)
        return ok,path
    def check(key,fn):
        try:
            ok=bool(fn())
        except Exception:
            ok=False
            with (work/(key+"-exception.log")).open("x",encoding="utf-8") as out:
                traceback.print_exc(file=out)
        mark(key,ok)
        return ok
    def resolve(name):
        rustup=shutil.which("rustup")
        need(rustup,"RUSTUP_MISSING")
        result=subprocess.check_output([rustup,"which","--toolchain",TC,name],cwd=work,env=env,text=True,timeout=30)
        p=Path(result.strip())
        need(p.is_absolute() and p.name.lower()==name+".exe" and p.parent.parent.name==TC,"TOOL_IDENTITY")
        for item in (p.parent.parent,p.parent):
            plain(item,True)
        plain(p,False)
        ok,log=run(name+"-version",[p,"--version"])
        need(ok and log.read_text(encoding="utf-8",errors="replace").startswith(name+" 1.99.1 "),"TOOL_VERSION")
        return p
    def prior_receipt():
        p=prior/"summary.json"
        plain(p,False)
        need(p.stat().st_size<=65536,"PRIOR_RECEIPT_SIZE")
        data=json.loads(p.read_text(encoding="utf-8"))
        need(data.get("sourceHead")==PRIOR_HEAD and data.get("status")=="FAIL" and
             data.get("cargoExitCode")==101 and data.get("checks",{}).get("pinned_toolchain") is True,"PRIOR_RECEIPT")
        log=prior/"cargo-build.log"
        plain(log,False)
        with log.open("rb") as inp:
            inp.seek(max(0,log.stat().st_size-131072))
            report["doctorDiagnostics"]["prior_cargo"]=classify(inp.read(131072).decode("utf-8","replace"),public)
        return True
    def staged_config():
        p=prior/"source/frontend/src-tauri/tauri.conf.json"
        for parent in (prior/"source",prior/"source/frontend",p.parent):
            plain(parent,True)
        plain(p,False)
        c=json.loads(p.read_text(encoding="utf-8"))
        return (c["identifier"]=="com.pilotodin.p4isolatednativedev" and
                Path(c["app"]["appDirectoriesOverride"])==prior/"app-profile" and
                Path(c["app"]["windows"][0]["dataDirectory"])==prior/"app-profile/webview" and
                c["bundle"]["active"] is False and c["bundle"]["resources"]==[] and
                c["bundle"]["externalBin"]==["binaries/pilotodin-engine"] and
                c["build"]["frontendDist"]=="../dist" and "devUrl" not in c["build"])
    try:
        check("prior_failure_receipt",prior_receipt)
        check("retained_manifest",lambda:digest(LOCAL/"desktop/frontend-001/manifest.json")==
              "4e265689b280ce3d071e7c0efa12a3d51c8594dcbdf98868a27769fbf8dbbd94")
        check("retained_engine",lambda:digest(LOCAL/"engine/packaged-003/dist/pilotodin-engine.exe")==
              "ef04cc4eeedb8d9dc2216d2eff13c76bc5aa95f72237fd8b15e513c0b7b089c5")
        check("staged_lock",lambda:digest(prior/"source/frontend/src-tauri/Cargo.lock")==digest(LOCK))
        check("staged_config",staged_config)
        def lock_ok():
            entries=tomllib.loads(LOCK.read_text(encoding="utf-8"))["package"]
            return all("source" not in p or (p["source"]=="registry+https://github.com/rust-lang/crates.io-index" and
                       re.fullmatch(r"[0-9a-f]{64}",p.get("checksum",""))) for p in entries)
        check("registry_lock",lock_ok)
        cargo=rustc=None
        try:
            cargo=resolve("cargo")
        except Exception:
            pass
        mark("cargo_executable",cargo is not None)
        try:
            rustc=resolve("rustc")
        except Exception:
            pass
        mark("rustc_executable",rustc is not None)
        if cargo and rustc and cargo.parent==rustc.parent:
            env.update(RUSTC=str(rustc),PATH=str(cargo.parent)+os.pathsep+env["PATH"])
        if rustc:
            def std():
                p=Path(subprocess.check_output([str(rustc),"--print","target-libdir","--target",TARGET],
                                                cwd=work,env=env,text=True,timeout=30).strip())
                plain(p,True)
                return any(p.glob("libstd-*.rlib"))
            check("rust_std",std)
        else:
            mark("rust_std",False)
        # Find existing VS/MSVC and Windows SDK; no installation or registry edits.
        vc=vcbin=sdk=sdkver=None
        pf=os.environ.get("ProgramFiles(x86)") or os.environ.get("PROGRAMFILES(X86)")
        if pf:
            try:
                vswhere=Path(pf)/"Microsoft Visual Studio/Installer/vswhere.exe"
                plain(vswhere,False)
                vs=Path(subprocess.check_output([str(vswhere),"-latest","-products","*","-requires",
                    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64","-property","installationPath"],
                    cwd=work,env=env,text=True,timeout=30).strip())
                v=(vs/"VC/Auxiliary/Build/Microsoft.VCToolsVersion.default.txt").read_text().strip()
                need(vs.is_absolute() and re.fullmatch(r"[0-9.]+",v),"MSVC_VERSION")
                vc=vs/"VC/Tools/MSVC"/v
                vcbin=vc/"bin/Hostx64/x64"
                need(all((vcbin/x).is_file() for x in ("cl.exe","link.exe")) and (vc/"lib/x64").is_dir(),"MSVC_FILES")
            except Exception:
                vc=vcbin=None
            try:
                sdk=Path(pf)/"Windows Kits/10"
                candidates=[p.name for p in (sdk/"Lib").iterdir() if re.fullmatch(r"\d+\.\d+\.\d+\.\d+",p.name)
                            and (p/"um/x64/kernel32.lib").is_file() and (p/"ucrt/x64/ucrt.lib").is_file()
                            and (sdk/"bin"/p.name/"x64/rc.exe").is_file()]
                sdkver=max(candidates,key=lambda v:tuple(map(int,v.split("."))))
            except Exception:
                sdk=sdkver=None
        mark("msvc_tools",vcbin is not None)
        mark("windows_sdk",sdkver is not None)
        # Presence-only signal; this is not a WebView runtime launch test.
        roots=[Path(x)/"Microsoft/EdgeWebView/Application" for x in
               (pf,os.environ.get("ProgramFiles"),os.environ.get("LOCALAPPDATA")) if x]
        check("webview2_observed",lambda:any(any(p.is_file() for p in r.glob("*/msedgewebview2.exe")) for r in roots))
        explicit=None
        if vcbin and sdkver:
            explicit={**env,
                "PATH":os.pathsep.join(map(str,(vcbin,sdk/"bin"/sdkver/"x64",env["PATH"]))),
                "LIB":os.pathsep.join(map(str,(vc/"lib/x64",sdk/"Lib"/sdkver/"ucrt/x64",sdk/"Lib"/sdkver/"um/x64"))),
                "INCLUDE":os.pathsep.join(map(str,(vc/"include",sdk/"Include"/sdkver/"ucrt",sdk/"Include"/sdkver/"shared",
                                                 sdk/"Include"/sdkver/"um",sdk/"Include"/sdkver/"winrt"))),
                "CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER":str(vcbin/"link.exe")}
        # Tiny independent Rust compile + execution; do not build PilotODIN.
        fixture=work/"hello.rs"
        fixture.write_text('fn main() { println!("PILOTODIN_BUILD_DOCTOR_OK"); }\n',encoding="utf-8")
        def minimal(label,use_env,linker=None):
            exe=work/(label+".exe")
            cmd=[rustc,"--edition=2021","--target",TARGET,fixture,"-o",exe]
            if linker:
                cmd.extend(["-C","linker="+str(linker)])
            ok,_=run(label,cmd,use_env=use_env,timeout=90)
            if not ok:
                return False
            plain(exe,False)
            ok,log=run(label+"-execute",[exe],use_env=use_env,timeout=15)
            return ok and log.read_text(encoding="utf-8",errors="replace").strip()=="PILOTODIN_BUILD_DOCTOR_OK"
        check("minimal_default_link",lambda:rustc and minimal("minimal_default",env))
        check("minimal_explicit_link",lambda:rustc and explicit and minimal("minimal_explicit",explicit,vcbin/"link.exe"))
        # Fresh tracked crate + vendor copy. Cargo metadata resolves the exact
        # dependency graph but executes no build scripts or product binary.
        def metadata():
            need(cargo and rustc and cargo.parent==rustc.parent,"TOOL_PAIR")
            need(report["checks"].get("registry_lock"),"REGISTRY_LOCK")
            staging=work/"source"
            for rel in diag.git("ls-files","--","frontend/src-tauri","third_party/tauri-plugin-shell-2.6.0").splitlines():
                p=Path(rel)
                need(not p.is_absolute() and ".." not in p.parts,"PATH_SCOPE")
                src=ROOT/p
                dst=staging/p
                plain(src,False)
                dst.parent.mkdir(parents=True,exist_ok=True)
                with src.open("rb") as inp,dst.open("xb") as out:
                    shutil.copyfileobj(inp,out)
            crate=staging/"frontend/src-tauri"
            ok,log=run("cargo_metadata",[cargo,"metadata","--format-version","1","--frozen",
                                        "--filter-platform",TARGET,"--features","tauri/custom-protocol"],
                       cwd=crate,timeout=180)
            need(digest(crate/"Cargo.lock")==digest(LOCK),"LOCK_DRIFT")
            return ok
        check("cargo_metadata",metadata)
        check("source_unchanged",lambda:diag.git("rev-parse","HEAD")==args.expected_head and
              not diag.git("status","--porcelain"))
        required=("prior_failure_receipt","retained_manifest","retained_engine","staged_lock","staged_config",
                  "registry_lock","cargo_executable","rustc_executable","rust_std","cargo_metadata","source_unchanged")
        report["status"]="PASS" if all(report["checks"].get(k) for k in required) and (
            report["checks"].get("minimal_default_link") or report["checks"].get("minimal_explicit_link")) else "FAIL"
    except Exception:
        with (work/"doctor-exception.log").open("x",encoding="utf-8") as out:
            traceback.print_exc(file=out)
    finally:
        report["durationMs"]=round((time.monotonic()-start)*1000)
        with (work/"summary.json").open("x",encoding="utf-8") as out:
            json.dump(report,out,indent=2)
        print(json.dumps(report,indent=2),flush=True)
    print("RAPID_BUILD_DOCTOR_"+report["status"],flush=True)
    if args.publish:
        subprocess.run([sys.executable,str(ROOT/"tools/rapid_local_evidence.py"),
                        "--expected-head",args.expected_head,"--run",work.relative_to(LOCAL).as_posix(),
                        "--publish"],cwd=ROOT,check=True,timeout=300)
    return 0 if report["status"]=="PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())
