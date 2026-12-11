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


def stage_candidate_frontend(target, work, live_front):
    """Exact Git source plus copies of installed locked dev packages; no npm install."""
    import io
    import zipfile
    from rapid_local_reuse import blob, git as raw_git, safe
    from rapid_hybrid_plan import verify

    verify(ROOT, target)
    state = json.loads(raw_git(ROOT, "show", git("rev-parse", "HEAD")+":CONTINUATION_STATE.json"))
    rapid = state["authority"]["rapid_development"]
    need(rapid["candidate_sha"] == target
         and git("rev-parse", target+"^{tree}") == rapid["candidate_tree"]
         and state["task"]["hybrid"]["frontend_build"]["candidate"] == target
         and not state["pending_runs"], "CANDIDATE_SCOPE")
    entries = {}
    for raw in raw_git(ROOT, "ls-tree", "-r", "-z", target, "--", "frontend").split(b"\0"):
        if not raw:
            continue
        metadata, name = raw.split(b"\t", 1)
        mode, kind, sha = metadata.decode("ascii").split()
        path = name.decode("utf-8")
        if path.startswith("frontend/src-tauri/"):
            continue
        parts = path.split("/")
        need(mode == "100644" and kind == "blob" and len(parts) > 1
             and parts[0] == "frontend" and all(
                 x not in ("", ".", "..") and ":" not in x and "\\" not in x for x in parts)
             and not any(x in ("node_modules", "dist") or x.startswith(".env") for x in parts),
             "CANDIDATE_FRONTEND_PATH")
        entries[path] = sha
    need(0 < len(entries) <= 2000, "CANDIDATE_FRONTEND_COUNT")
    roots = sorted({"/".join(p.split("/")[:2]) for p in entries})
    source = work / "source"
    source.mkdir()
    archive = raw_git(ROOT, "archive", "--format=zip", target, *roots)
    need(len(archive) <= 32 * 1024 * 1024, "CANDIDATE_ARCHIVE_SIZE")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        seen = set()
        total = 0
        for info in z.infolist():
            if info.is_dir():
                continue
            name = info.filename
            need(name in entries and name not in seen, "CANDIDATE_ARCHIVE_PATH")
            total += info.file_size
            need(total <= 64 * 1024 * 1024, "CANDIDATE_SOURCE_SIZE")
            data = z.read(info)
            need(blob(data) == entries[name], "CANDIDATE_SOURCE_PIN")
            dst = source / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            with dst.open("xb") as out:
                out.write(data)
            seen.add(name)
        need(seen == set(entries), "CANDIDATE_ARCHIVE_INCOMPLETE")

    front = source / "frontend"
    # Same lock and installed verifier already passed on the owner checkout.
    # A fresh copy avoids junctions, writes to existing dependencies and source edits.
    for rel in ("package.json", "package-lock.json", "scripts/verify-npm-lock.mjs"):
        need(git("rev-parse", "HEAD:frontend/"+rel) == entries["frontend/"+rel],
             "CANDIDATE_DEPENDENCY_PIN")
    modules = front / "node_modules"
    modules.mkdir()
    package_rows = json.loads((front/"package-lock.json").read_bytes())["packages"]
    copied_bytes = 0
    deadline = time.monotonic() + 120

    def copy_one(src, dst):
        nonlocal copied_bytes
        plain(src, False)
        copied_bytes += src.stat().st_size
        need(copied_bytes <= 1024**3 and time.monotonic() < deadline,
             "DEPENDENCY_COPY_BUDGET")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

    for key in sorted(package_rows):
        if not key:
            continue
        need(re.fullmatch(r"node_modules/(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*", key),
             "PACKAGE_PATH")
        src = live_front / key
        if not os.path.lexists(src):
            need(package_rows[key].get("optional") is True, "MISSING_LOCKED_PACKAGE")
            continue
        safe(live_front, key, True)
        dst = front / key
        for folder, dirs, files in os.walk(src, followlinks=False):
            base = Path(folder)
            plain(base, True)
            for name in dirs:
                plain(base/name, True)
            out = dst / base.relative_to(src)
            out.mkdir(parents=True, exist_ok=True)
            for name in files:
                copy_one(base/name, out/name)
    copy_one(safe(live_front, "node_modules/.bin/vite.cmd"), modules/".bin/vite.cmd")
    return front, entries, copied_bytes


def main():
    global FRONT
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--candidate", help="Exact separately scoped development candidate")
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
    candidate_entries = {}
    if args.candidate:
        report.update(scope="LOCAL_CANDIDATE_FRONTEND_BUILD_ONLY", candidate=args.candidate, releaseQualified=False)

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
        if args.candidate:
            stage = "candidate_staging"
            print("RAPID_FRONTEND_BEGIN candidate_staging", flush=True)
            FRONT, candidate_entries, copied = stage_candidate_frontend(args.candidate, work, FRONT)
            report["checks"]["candidate_source_identity"] = True
            report["copiedDependencyBytes"] = copied
            print("RAPID_FRONTEND_PASS candidate_staging", flush=True)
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
        run("typescript", [node, FRONT / "node_modules/typescript/bin/tsc", "--noEmit"], 120 if args.candidate else 240)
        run("vite", [node, FRONT / "node_modules/vite/bin/vite.js", "build",
                     "--mode", "production", "--outDir", dist], 180 if args.candidate else 300)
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
        if args.candidate:
            from rapid_local_reuse import blob
            need(all(blob((work/"source"/p).read_bytes()) == sha
                     for p, sha in candidate_entries.items()), "CANDIDATE_SOURCE_CHANGED")
            manifest["candidate"] = args.candidate
            manifest["candidateFiles"] = len(candidate_entries)
            report["checks"]["candidate_source_unchanged"] = True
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
