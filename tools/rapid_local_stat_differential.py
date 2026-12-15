"""Compare actual Windows stat behaviour in existing source and freezer interpreters."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import rapid_local_engine_diagnostic as diag

PROBE = r'''
import os, sys, json, hashlib
from pathlib import Path
root = Path(sys.argv[1])
fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
checks = {}
def compare(label, a, b):
    for field in fields:
        key = label + "_" + field
        checks[key] = checks.get(key, True) and getattr(a, field) == getattr(b, field)
    key = label + "_samestat"
    checks[key] = checks.get(key, True) and os.path.samestat(a, b)
for n in range(5):
    p = root / ("fixture-%d.csv" % n)
    raw = b"Region,Revenue\nNorth,20\nSouth,40\nNorth,60\n"
    with p.open("xb") as out:
        owned = os.fstat(out.fileno())
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    before = p.lstat()
    compare("created", owned, before)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(p, flags), "rb") as inp:
        opened = os.fstat(inp.fileno())
        compare("opened", before, opened)
        checks["digest"] = checks.get("digest", True) and hashlib.sha256(inp.read()).digest() == hashlib.sha256(raw).digest()
        compare("handle", opened, os.fstat(inp.fileno()))
    compare("after", before, p.lstat())
print(json.dumps({"checks": checks, "python": list(sys.version_info[:3])}))
'''

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    need = diag.need
    need(os.name == "nt" and re.fullmatch(r"[0-9a-f]{40}", args.expected_head), "WINDOWS_HEAD")
    need(diag.git("rev-parse", "HEAD") == args.expected_head, "HEAD_MISMATCH")
    need(diag.git("branch", "--show-current") == "feature/live-dev-workspace-20261023", "BRANCH")
    need(not diag.git("status", "--porcelain"), "WORKTREE_NOT_CLEAN")
    for p in (diag.LOCAL, diag.LOCAL / "engine", diag.LOCAL / "engine/packaged-002", diag.LOCAL / "diagnostics"):
        diag.plain_dir(p)
    old = diag.LOCAL / "engine/packaged-002/summary.json"
    info = old.lstat()
    need(old.is_file() and not old.is_symlink() and not getattr(info, "st_file_attributes", 0) & 0x400 and info.st_size <= 65536, "PRIOR_SUMMARY_SCOPE")
    prior = json.loads(old.read_text(encoding="utf-8"))
    need(prior.get("binary", {}).get("sha256") == "47b7a73d56fe2eb8cabd6b66dc10988387d6e2df72965190efd7771c9c1560b0", "PRIOR_IDENTITY")
    builder = prior.get("selectedBuilder")
    need(builder in ("build/p2-sidecar-env/venv", ".venv-live", ".venv"), "BUILDER_SCOPE")
    n = 1
    while os.path.lexists(diag.LOCAL / "diagnostics" / ("stat-%03d" % n)):
        n += 1
    work = diag.LOCAL / "diagnostics" / ("stat-%03d" % n)
    work.mkdir()
    run = work.relative_to(diag.LOCAL).as_posix()
    report = {"scope": "SYNTHETIC_WINDOWS_STAT_COMPARISON", "sourceHead": args.expected_head,
              "status": "FAIL", "checks": {}, "nativeDesktopVerified": False}
    start = time.monotonic()
    try:
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("PILOTODIN_", "PYTHON", "OPENAI_", "ANTHROPIC_"))}
        for label, relative in (("builder", builder), ("live", ".venv-live")):
            folder = work / label
            folder.mkdir()
            py = diag.ROOT / relative / "Scripts/python.exe"
            for parent in (diag.ROOT / relative, py.parent):
                diag.plain_dir(parent)
            info = py.lstat()
            need(py.is_file() and not py.is_symlink() and not getattr(info, "st_file_attributes", 0) & 0x400, "UNSAFE_INTERPRETER")
            proc = subprocess.run([str(py), "-I", "-B", "-c", PROBE, str(folder)],
                                  cwd=folder, env=env, capture_output=True, timeout=30)
            (folder / "stdout.log").write_bytes(proc.stdout)
            (folder / "stderr.log").write_bytes(proc.stderr)
            need(proc.returncode == 0, "PROBE_PROCESS_FAILED")
            result = json.loads(proc.stdout)
            for key, value in result["checks"].items():
                report["checks"][label + "_" + key] = value
            for part, value in zip(("major","minor","patch"), result["python"]):
                report["checks"][label + "_python_" + part] = {"value": value}
        report["status"] = "PASS"
    except Exception:
        report["failure"] = "PROBE_PROCESS_FAILED"
    finally:
        report["durationMs"] = round((time.monotonic() - start)*1000)
        with (work / "summary.json").open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=2)
        print(json.dumps(report, indent=2), flush=True)
    # Publish even if the diagnostic itself reports failure, with explicit review.
    if args.publish:
        subprocess.run([sys.executable, str(diag.ROOT / "tools/rapid_local_evidence.py"),
                        "--expected-head", args.expected_head, "--run", run, "--publish"],
                       cwd=diag.ROOT, check=True)
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
