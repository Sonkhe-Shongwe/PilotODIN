"""Fresh synthetic import diagnosis of the exact retained packaged-002 executable; no build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

import rapid_local_engine_diagnostic as diag
from rapid_local_packaged_engine import sha

OLD_HEAD = "7a256cf8dc9d7f086fb24e5772232c3b79c50cea"
OLD_HASH = "47b7a73d56fe2eb8cabd6b66dc10988387d6e2df72965190efd7771c9c1560b0"


def plain_file(path):
    info = path.lstat()
    diag.need(path.is_file() and not path.is_symlink()
              and not getattr(info, "st_file_attributes", 0) & 0x400, "UNSAFE_FILE")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    need = diag.need
    need(os.name == "nt" and re.fullmatch(r"[0-9a-f]{40}", args.expected_head), "WINDOWS_HEAD")
    need(diag.git("rev-parse", "HEAD") == args.expected_head, "HEAD_MISMATCH")
    need(diag.git("branch", "--show-current") == "feature/live-dev-workspace-20261023", "BRANCH")
    need(not diag.git("status", "--porcelain"), "WORKTREE_NOT_CLEAN")
    need(diag.git("diff", "--name-only", OLD_HEAD, args.expected_head, "--", "backend") == "", "BACKEND_CHANGED")
    local = diag.LOCAL
    old = local / "engine" / "packaged-002"
    for folder in (local, local / "engine", old, old / "dist", local / "diagnostics"):
        diag.plain_dir(folder)
    prior_path = old / "summary.json"
    exe = old / "dist" / "pilotodin-engine.exe"
    plain_file(prior_path)
    plain_file(exe)
    prior = json.loads(prior_path.read_text(encoding="utf-8"))
    need(prior.get("sourceHead") == OLD_HEAD and prior.get("status") == "FAIL"
         and prior.get("failureStage") == "import" and prior.get("failure") == "HTTP_STATUS_422",
         "PRIOR_RESULT_MISMATCH")
    need(prior.get("checks", {}).get("engine_exit_1") == {"settled": True, "exitCode": 0},
         "PRIOR_ENGINE_SETTLEMENT_UNVERIFIED")
    need(prior.get("binary", {}).get("sha256") == OLD_HASH and sha(exe) == OLD_HASH
         and exe.stat().st_size == 109039053, "RETAINED_BINARY_MISMATCH")
    n = 1
    while os.path.lexists(local / "diagnostics" / ("frozen-import-%03d" % n)):
        n += 1
    work = local / "diagnostics" / ("frozen-import-%03d" % n)
    work.mkdir()
    home = work / "workspace"
    home.mkdir()
    source = work / "rapid_synthetic_revenue.csv"
    with source.open("xb") as out:
        out.write(diag.CSV)
    report = {"scope": "EXACT_RETAINED_BINARY_FRESH_SYNTHETIC_IMPORT_DIAGNOSTIC",
              "sourceHead": args.expected_head, "binarySha256": OLD_HASH,
              "evidence": work.relative_to(diag.ROOT).as_posix(), "checks": {},
              "status": "FAIL", "nativeDesktopVerified": False}
    diag.REPORT = report
    original_request = diag.request_http

    def capture(port, method, path, headers=None, body=None):
        status, response_headers, data = original_request(port, method, path, headers, body)
        if method == "POST" and path == "/api/projects" and status != 201:
            with (work / "synthetic-import-response.json").open("xb") as out:
                out.write(data)
            report["importHttpStatus"] = status
            try:
                detail = json.loads(data).get("detail")
                safe = json.dumps(detail, ensure_ascii=True)[:1200]
                for prefix in (str(work), str(old), str(diag.ROOT), os.environ.get("USERPROFILE", "")):
                    if prefix:
                        safe = re.sub(re.escape(prefix.replace("\\", "\\\\")), "<local-path>", safe, flags=re.I)
                report["importDetail"] = safe
            except (ValueError, AttributeError):
                report["importDetail"] = "Non-JSON response; retained locally."
        return status, response_headers, data

    diag.request_http = capture
    start = time.monotonic()
    try:
        project = diag.session(work, home, Path(sys.executable), source, 1, frozen=exe)
        diag.session(work, home, Path(sys.executable), source, 2, project, frozen=exe)
        report["status"] = "PASS"
    except Exception as exc:
        report["failureStage"] = diag.STAGE
        report["failure"] = str(exc) if isinstance(exc, RuntimeError) and re.fullmatch(r"[A-Z0-9_ -]+", str(exc)) else type(exc).__name__
    finally:
        diag.request_http = original_request
        report["sourceAndBinaryUnchanged"] = sha(source) == hashlib.sha256(diag.CSV).hexdigest() and sha(exe) == OLD_HASH
        if not report["sourceAndBinaryUnchanged"]:
            report["status"] = "FAIL"
        report["durationMs"] = round((time.monotonic() - start) * 1000)
        with (work / "summary.json").open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=2)
        print(json.dumps(report, indent=2), flush=True)
    print("RAPID_FROZEN_IMPORT_DIAGNOSTIC_" + report["status"], flush=True)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
