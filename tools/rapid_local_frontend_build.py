"""Retain a real release frontend build using existing local dependencies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"
LOCAL = ROOT / ".pilotodin-local"


def need(ok, code):
    if not ok:
        raise RuntimeError(code)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, timeout=30).strip()


def plain(path, directory):
    info = path.lstat()
    need(not path.is_symlink() and not getattr(info, "st_file_attributes", 0) & 0x400
         and (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)),
         "UNSAFE_BUILD_PATH")


def digest(path):
    plain(path, False)
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    start = time.monotonic()
    need(os.name == "nt" and re.fullmatch("[0-9a-f]{40}", args.expected_head), "WINDOWS_HEAD")
    need(git("rev-parse", "HEAD") == args.expected_head, "HEAD_MISMATCH")
    need(git("branch", "--show-current") == "feature/live-dev-workspace-20261023", "BRANCH")
    need(not git("status", "--porcelain"), "WORKTREE_NOT_CLEAN")
    need(subprocess.run(["git", "check-ignore", "-q", "--", ".pilotodin-local/desktop/probe"], cwd=ROOT).returncode == 0, "WORKSPACE_NOT_IGNORED")
    for item in (LOCAL, LOCAL / "desktop", FRONT, FRONT / "node_modules"):
        plain(item, True)
    n = 1
    while os.path.lexists(LOCAL / "desktop" / ("frontend-%03d" % n)):
        n += 1
    work = LOCAL / "desktop" / ("frontend-%03d" % n)
    work.mkdir()
    logs = work / "logs"
    logs.mkdir()
    scratch = work / "scratch"
    scratch.mkdir()
    dist = work / "dist"
    report = {"schema": 1, "scope": "LOCAL_RELEASE_FRONTEND_BUILD_ONLY",
              "sourceHead": args.expected_head, "evidence": work.relative_to(ROOT).as_posix(),
              "status": "FAIL", "nativeDesktopVerified": False, "checks": {}}
    stage = "input_identity"

    def run(label, argv, timeout):
        nonlocal stage
        stage = label
        print("RAPID_FRONTEND_BEGIN", label, flush=True)
        with (logs / (label + ".log")).open("xb") as out:
            result = subprocess.run([str(x) for x in argv], cwd=FRONT, env=env,
                                    stdout=out, stderr=subprocess.STDOUT, timeout=timeout)
        need(result.returncode == 0, label.upper() + "_EXIT_" + str(result.returncode))
        report["checks"][label] = True
        print("RAPID_FRONTEND_PASS", label, flush=True)

    try:
        # No private Vite dotenv or inherited serving configuration.
        for parent in (ROOT, FRONT):
            for name in (".env", ".env.local", ".env.production", ".env.production.local"):
                need(not os.path.lexists(parent / name), "PRIVATE_ENV_FILE_PRESENT")
        node = shutil.which("node")
        need(node, "NODE_MISSING")
        env = {k: v for k, v in os.environ.items()
               if not k.upper().startswith(("PILOTODIN_", "VITE_", "NODE_", "NPM_CONFIG_"))}
        env.update(NPM_CONFIG_OFFLINE="true", NPM_CONFIG_AUDIT="false",
                   NPM_CONFIG_FUND="false", PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1",
                   TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch))
        locks = {p: digest(FRONT / p) for p in ("package.json", "package-lock.json")}
        report["inputSha256"] = locks
        run("dependency_metadata", [node, FRONT / "scripts/verify-npm-lock.mjs", "--installed"], 60)
        run("typescript", [node, FRONT / "node_modules/typescript/bin/tsc", "--noEmit"], 240)
        run("vite", [node, FRONT / "node_modules/vite/bin/vite.js", "build",
                     "--mode", "production", "--outDir", dist], 300)
        stage = "retained_output"
        plain(dist, True)
        files = []
        for folder, dirs, names in os.walk(dist, followlinks=False):
            for name in dirs:
                plain(Path(folder) / name, True)
            for name in names:
                file = Path(folder) / name
                files.append({"path": file.relative_to(dist).as_posix(),
                              "bytes": file.stat().st_size, "sha256": digest(file)})
        files.sort(key=lambda item: item["path"])
        need(any(x["path"] == "index.html" for x in files)
             and any(x["path"].endswith(".js") for x in files)
             and any(x["path"].endswith(".css") for x in files), "INCOMPLETE_FRONTEND")
        need(all(digest(FRONT / p) == sha for p, sha in locks.items()), "INPUT_CHANGED")
        need(git("rev-parse", "HEAD") == args.expected_head
             and not git("status", "--porcelain"), "SOURCE_CHANGED")
        manifest = {"sourceHead": args.expected_head, "inputs": locks, "files": files}
        with (work / "manifest.json").open("x", encoding="utf-8") as stream:
            json.dump(manifest, stream, indent=2)
        report["output"] = {"files": len(files), "bytes": sum(x["bytes"] for x in files),
                            "manifestSha256": digest(work / "manifest.json"),
                            "relativeDist": dist.relative_to(ROOT).as_posix()}
        report["checks"]["retained_output_identity"] = True
        report["status"] = "PASS"
    except Exception as exc:
        report["failureStage"] = stage
        report["failure"] = str(exc) if isinstance(exc, RuntimeError) and re.fullmatch("[A-Z0-9_ -]+", str(exc)) else type(exc).__name__
        report["failureFrames"] = [{"file": Path(f.filename).name, "line": f.lineno, "function": f.name}
                                   for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        with (logs / "traceback.log").open("x", encoding="utf-8") as stream:
            traceback.print_exception(type(exc), exc, exc.__traceback__, file=stream)
    finally:
        report["durationMs"] = round((time.monotonic() - start) * 1000)
        with (work / "summary.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
        print(json.dumps(report, indent=2), flush=True)
    print("RAPID_LOCAL_FRONTEND_" + report["status"], flush=True)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
