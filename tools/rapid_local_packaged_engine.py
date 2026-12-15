"""Local development onefile engine, retained synthetic proof; not release qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

import rapid_local_engine_diagnostic as diag

ROOT = diag.ROOT
LOCAL = diag.LOCAL
REQUIRED = ("fastapi", "uvicorn", "python-multipart", "pandas", "numpy", "scipy",
            "scikit-learn", "openpyxl", "joblib", "pydantic", "reportlab", "pillow",
            "pyinstaller", "pyinstaller-hooks-contrib")
CANDIDATES = ("build/p2-sidecar-env/venv", ".venv-live", ".venv")
PROBE = """import importlib.metadata as m,json,struct,sys
names = %r
versions = {}
for n in names:
    try: versions[n]=m.version(n)
    except m.PackageNotFoundError: versions[n]=None
print(json.dumps({"bits":struct.calcsize("P")*8,"python":list(sys.version_info[:3]),"versions":versions}))
""" % (REQUIRED,)


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as inp:
        for block in iter(lambda: inp.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    start = time.monotonic()
    need = diag.need
    need(os.name == "nt" and re.fullmatch("[0-9a-f]{40}", args.expected_head), "WINDOWS_HEAD")
    need(diag.git("rev-parse", "HEAD") == args.expected_head, "HEAD_MISMATCH")
    need(diag.git("branch", "--show-current") == "feature/live-dev-workspace-20261023", "BRANCH")
    need(not diag.git("status", "--porcelain"), "WORKTREE_NOT_CLEAN")
    state = json.loads(diag.git("show", args.expected_head+":CONTINUATION_STATE.json"))
    need(state.get("task", {}).get("local_first_migration", {}).get("hosted_activation")
         != "SUSPENDED_DURING_MIGRATION", "MIGRATION_LEGACY_ENGINE_HELD")
    for p in (LOCAL, LOCAL / "engine"):
        diag.plain_dir(p)
    need(subprocess.run(["git", "check-ignore", "-q", "--", ".pilotodin-local/engine/probe"], cwd=ROOT).returncode == 0, "WORKSPACE_NOT_IGNORED")
    n = 1
    while os.path.lexists(LOCAL / "engine" / ("packaged-%03d" % n)):
        n += 1
    work = LOCAL / "engine" / ("packaged-%03d" % n)
    work.mkdir()
    scratch = work / "scratch"
    scratch.mkdir()
    report = {"schema": 1, "scope": "LOCAL_DEVELOPMENT_FROZEN_LEGACY_SYNTHETIC",
              "sourceHead": args.expected_head, "evidence": work.relative_to(ROOT).as_posix(),
              "status": "FAIL", "nativeDesktopVerified": False, "releaseQualified": False,
              "checks": {}, "builderCandidates": {}}
    diag.REPORT = report
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ("PILOTODIN_", "VITE_", "PYTHON", "PIP_", "PYINSTALLER_", "OPENAI_", "ANTHROPIC_", "AZURE_OPENAI_"))}
    env.update(TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch),
               PYINSTALLER_CONFIG_DIR=str(work / "freezer-cache"), PIP_NO_INDEX="1",
               PIP_DISABLE_PIP_VERSION_CHECK="1")
    stage = "builder_discovery"

    def run(label, argv, timeout):
        print("RAPID_PACKAGED_BEGIN", label, flush=True)
        with (work / (label + ".log")).open("xb") as log:
            result = subprocess.run([str(x) for x in argv], cwd=work, env=env,
                                    stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
        need(result.returncode == 0, label.upper() + "_EXIT_" + str(result.returncode))
        diag.mark(label)

    try:
        builder = None
        for rel in CANDIDATES:
            directory = ROOT / rel
            py = directory / "Scripts" / "python.exe"
            if not py.is_file():
                report["builderCandidates"][rel] = {"present": False}
                continue
            for parent in (directory, directory / "Scripts"):
                diag.plain_dir(parent)
            info = py.lstat()
            need(not py.is_symlink() and not getattr(info, "st_file_attributes", 0) & 0x400, "UNSAFE_BUILDER")
            result = subprocess.run([str(py), "-I", "-B", "-c", PROBE], cwd=work, env=env,
                                    capture_output=True, text=True, timeout=30)
            if result.returncode != 0:
                report["builderCandidates"][rel] = {"present": True, "metadataFailed": True}
                continue
            meta = json.loads(result.stdout)
            report["builderCandidates"][rel] = meta
            if (meta["bits"] == 64 and all(meta["versions"].get(x) for x in REQUIRED)
                    and meta["versions"]["pyinstaller"].startswith("6.")):
                builder = py
                report["selectedBuilder"] = rel
                break
        need(builder is not None, "NO_EXISTING_COMPLETE_BUILDER")
        stage = "dependency_check"
        run("dependency_check", [builder, "-I", "-B", "-m", "pip", "--isolated",
                                  "--disable-pip-version-check", "--no-input", "check"], 60)
        stage = "freeze"
        # Same onefile/collection recipe as the hosted analytical engine.
        # Existing local libraries are development inputs, not the release wheel set.
        run("freeze", [builder, "-I", "-B", "-m", "PyInstaller", "--noconfirm",
                       "--onefile", "--console", "--noupx", "--name", "pilotodin-engine",
                       "--paths", ROOT, "--collect-all", "sklearn", "--collect-all", "scipy",
                       "--collect-submodules", "sklearn", "--hidden-import", "uvicorn.logging",
                       "--hidden-import", "uvicorn.loops.auto", "--hidden-import", "uvicorn.protocols.http.auto",
                       "--hidden-import", "uvicorn.protocols.websockets.auto", "--hidden-import", "uvicorn.lifespan.on",
                       "--distpath", work / "dist", "--workpath", work / "freeze-work",
                       "--specpath", work, ROOT / "backend/desktop_runner.py"], 2400)
        exe = work / "dist" / "pilotodin-engine.exe"
        stage = "binary_identity"
        diag.plain_dir(exe.parent)
        info = exe.lstat()
        need(exe.is_file() and not exe.is_symlink() and not getattr(info, "st_file_attributes", 0) & 0x400, "ENGINE_ARTIFACT")
        with exe.open("rb") as stream:
            need(stream.read(2) == b"MZ", "ENGINE_PE_PREFIX")
        identity = {"path": exe.relative_to(ROOT).as_posix(), "bytes": info.st_size, "sha256": sha(exe)}
        report["binary"] = identity
        diag.mark("retained_executable")
        need(diag.git("rev-parse", "HEAD") == args.expected_head and not diag.git("status", "--porcelain"), "SOURCE_CHANGED")
        stage = "frozen_engine_smoke"
        home = work / "workspace"
        home.mkdir()
        source = work / "rapid_synthetic_revenue.csv"
        with source.open("xb") as stream:
            stream.write(diag.CSV)
        original = sha(source)
        original_request = diag.request_http

        def capture(port, method, path, headers=None, body=None):
            code, response_headers, data = original_request(port, method, path, headers, body)
            if method == "POST" and path == "/api/projects" and code != 201:
                with (work / "synthetic-import-response.json").open("xb") as out:
                    out.write(data)
                report["importHttpStatus"] = code
                try:
                    detail = json.loads(data).get("detail")
                    known = ("Could not process dataset: Dataset publication identity changed",
                             "Could not process dataset: Dataset publication bytes changed",
                             "Could not process dataset: Dataset publication digest mismatch")
                    report["importDetail"] = json.dumps(detail if detail in known else "UNCLASSIFIED")
                except (ValueError, AttributeError):
                    report["importDetail"] = "UNCLASSIFIED"
            return code, response_headers, data

        diag.request_http = capture
        project = diag.session(work, home, builder, source, 1, frozen=exe)
        diag.session(work, home, builder, source, 2, project, frozen=exe)
        need(sha(source) == original and sha(exe) == identity["sha256"], "IDENTITY_CHANGED")
        diag.mark("source_and_binary_unchanged")
        report["status"] = "PASS"
    except Exception as exc:
        report["failureStage"] = diag.STAGE if stage == "frozen_engine_smoke" else stage
        report["failure"] = str(exc) if isinstance(exc, RuntimeError) and re.fullmatch("[A-Z0-9_ -]+", str(exc)) else type(exc).__name__
        report["failureFrames"] = [{"file": Path(f.filename).name, "line": f.lineno, "function": f.name}
                                   for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        with (work / "traceback.log").open("x", encoding="utf-8") as log:
            traceback.print_exception(type(exc), exc, exc.__traceback__, file=log)
    finally:
        report["durationMs"] = round((time.monotonic() - start) * 1000)
        with (work / "summary.json").open("x", encoding="utf-8") as log:
            json.dump(report, log, indent=2)
        print(json.dumps(report, indent=2), flush=True)
    print("RAPID_LOCAL_PACKAGED_ENGINE_" + report["status"], flush=True)
    if args.publish:
        subprocess.run([sys.executable, str(ROOT / "tools/rapid_local_evidence.py"),
                        "--expected-head", args.expected_head, "--run",
                        work.relative_to(LOCAL).as_posix(), "--publish"], cwd=ROOT, check=True)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
