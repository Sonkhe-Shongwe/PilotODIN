"""Owner-invoked, source engine-only diagnostic. Synthetic data, no installs or builds."""
import argparse
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".pilotodin-local"
CSV = b"Region,Revenue\nNorth,20\nSouth,40\nNorth,60\n"
REPORT = {"schema": 1, "scope": "SOURCE_ENGINE_LEGACY_SYNTHETIC", "checks": {},
          "status": "FAIL", "nativeDesktopVerified": False}
START = time.monotonic()
STAGE = "admission"


def need(value, reason):
    if not value:
        raise RuntimeError(reason)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, timeout=30).strip()


def plain_dir(path):
    info = path.lstat()
    need(stat.S_ISDIR(info.st_mode) and not path.is_symlink()
         and not getattr(info, "st_file_attributes", 0) & 0x400, "UNSAFE_DIRECTORY")


def mark(name, value=True):
    REPORT["checks"][name] = value
    print("RAPID_ENGINE", name, json.dumps(value), flush=True)


def request_http(port, method, path, headers=None, body=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        res = conn.getresponse()
        data = res.read(1024 * 1024 + 1)
        need(len(data) <= 1024 * 1024 and not 300 <= res.status < 400, "HTTP_RESPONSE_SCOPE")
        return res.status, dict((k.lower(), v) for k, v in res.getheaders()), data
    finally:
        conn.close()


def json_ok(port, path, headers, expected=200, method="GET", body=None):
    code, _, data = request_http(port, method, path, headers, body)
    need(code == expected, "HTTP_STATUS_" + str(code))
    return json.loads(data)


def profile_ok(profile):
    need(profile["rows"] == 3 and profile["columns_count"] == 2
         and profile["filename"] == "rapid_synthetic_revenue.csv"
         and profile["missing_cells"] == 0, "PROFILE_MISMATCH")


def session(folder, home, python, source, number, project_id=None, *, frozen=None):
    global STAGE
    STAGE = "engine_start_" + str(number)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = secrets.token_hex(32)
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PILOTODIN_", "VITE_PILOTODIN_", "PYTHON",
                                         "OPENAI_", "ANTHROPIC_", "AZURE_OPENAI_"))}
    scratch = folder / ("scratch-" + str(number))
    scratch.mkdir()
    env.update(PILOTODIN_HOME=str(home), PILOTODIN_DESKTOP_SESSION=token,
               PILOTODIN_DESKTOP_PORT=str(port), PILOTODIN_DESKTOP_ALLOW_DEV="0",
               PILOTODIN_CONTROL_MODE="legacy", PILOTODIN_DESKTOP_WATCH_STDIN="1",
               TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch))
    launch = "import sys,runpy;sys.path.insert(0,sys.argv[1]);runpy.run_module('backend.desktop_runner',run_name='__main__')"
    with (folder / ("engine-%d.stdout.log" % number)).open("xb") as out, \
         (folder / ("engine-%d.stderr.log" % number)).open("xb") as err:
        argv = [str(frozen)] if frozen is not None else [str(python), "-I", "-B", "-u", "-c", launch, str(ROOT)]
        proc = subprocess.Popen(argv,
                                cwd=home, env=env, stdin=subprocess.PIPE, stdout=out, stderr=err)
        ready_at = time.monotonic()
        try:
            STAGE = "health_" + str(number)
            headers = {"X-PilotODIN-Session": token, "Origin": "http://tauri.localhost"}
            deadline = ready_at + (120 if frozen is not None else 60)
            while True:
                need(proc.poll() is None, "ENGINE_EXIT_" + str(proc.returncode))
                try:
                    code, _, _ = request_http(port, "GET", "/api/health")
                    if code == 401:
                        break
                    need(False, "UNAUTHENTICATED_HEALTH_" + str(code))
                except (OSError, TimeoutError):
                    need(time.monotonic() < deadline, "ENGINE_READINESS_TIMEOUT")
                    time.sleep(.3)
            health = json_ok(port, "/api/health", headers)
            need(health.get("status") == "ok", "HEALTH_BODY")
            mark("authenticated_health_" + str(number), {"readyMs": round((time.monotonic()-ready_at)*1000)})
            need(request_http(port, "GET", "/api/health", {**headers, "X-PilotODIN-Session": "wrong"})[0] == 401,
                 "WRONG_SESSION_NOT_REJECTED")
            need(request_http(port, "GET", "/api/health", {**headers, "Origin": "https://untrusted.example"})[0] == 403,
                 "WRONG_ORIGIN_NOT_REJECTED")
            code, cors, _ = request_http(port, "OPTIONS", "/api/projects", {
                "Origin": "http://tauri.localhost", "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-pilotodin-session"})
            need(code == 204 and cors.get("access-control-allow-origin") == "http://tauri.localhost",
                 "CORS_PREFLIGHT")
            mark("desktop_auth_and_cors_" + str(number))
            STAGE = "catalogue_" + str(number)
            projects = json_ok(port, "/api/projects", headers)
            if number == 1:
                need(isinstance(projects, list) and not projects, "FRESH_CATALOGUE")
                mark("fresh_catalogue")
                STAGE = "import"
                boundary = "rapid-" + secrets.token_hex(12)
                body = (("--" + boundary + '\r\nContent-Disposition: form-data; name="file"; filename="rapid_synthetic_revenue.csv"\r\nContent-Type: text/csv\r\n\r\n').encode()
                        + source.read_bytes() + ("\r\n--" + boundary + "--\r\n").encode())
                created = json_ok(port, "/api/projects", {**headers, "Content-Type": "multipart/form-data; boundary=" + boundary},
                                  201, "POST", body)
                project_id = created["id"]
                need(isinstance(project_id, str) and re.fullmatch("[0-9a-f]{32}", project_id), "PROJECT_ID")
                profile_ok(created["profile"])
                mark("synthetic_import_profile", {"rows": 3, "columns": 2, "missing": 0})
            else:
                need(isinstance(projects, list) and len(projects) == 1
                     and projects[0]["id"] == project_id, "PERSISTED_CATALOGUE")
                mark("persisted_catalogue")
            STAGE = "profile_" + str(number)
            project = json_ok(port, "/api/projects/" + project_id, headers)
            profile_ok(project["profile"])
            mark("profile_" + str(number))
        finally:
            if proc.poll() is None:
                try:
                    proc.stdin.write(b"PILOTODIN_STOP\n")
                    proc.stdin.flush()
                except (BrokenPipeError, OSError):
                    pass
                finally:
                    proc.stdin.close()
                try:
                    proc.wait(timeout=40 if frozen is not None else 20)
                except subprocess.TimeoutExpired:
                    mark("engine_exit_" + str(number), {"settled": False, "pid": proc.pid})
                    raise RuntimeError("ENGINE_SHUTDOWN_UNSETTLED")
            else:
                proc.stdin.close()
            mark("engine_exit_" + str(number), {"settled": True, "exitCode": proc.returncode})
            need(proc.returncode == 0, "ENGINE_EXIT_" + str(proc.returncode))
    return project_id


def main():
    global STAGE
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    need(os.name == "nt", "WINDOWS_REQUIRED")
    need(re.fullmatch("[0-9a-f]{40}", args.expected_head), "HEAD_FORMAT")
    need(git("rev-parse", "HEAD") == args.expected_head, "HEAD_MISMATCH")
    need(git("branch", "--show-current") == "feature/live-dev-workspace-20261023", "BRANCH")
    need(not git("status", "--porcelain"), "WORKTREE_NOT_CLEAN")
    plain_dir(LOCAL)
    diagnostics = LOCAL / "diagnostics"
    plain_dir(diagnostics)
    python = ROOT / ".venv-live" / "Scripts" / "python.exe"
    need(python.is_file(), "EXISTING_PYTHON_MISSING")
    n = 1
    while (diagnostics / ("engine-%03d" % n)).exists():
        n += 1
    folder = diagnostics / ("engine-%03d" % n)
    folder.mkdir()
    REPORT.update(sourceHead=args.expected_head, evidence=folder.relative_to(ROOT).as_posix())
    home = folder / "workspace"
    home.mkdir()
    source = folder / "rapid_synthetic_revenue.csv"
    with source.open("xb") as stream:
        stream.write(CSV)
    source_hash = hashlib.sha256(CSV).hexdigest()
    try:
        STAGE = "dependency_check"
        with (folder / "dependency-check.log").open("xb") as log:
            result = subprocess.run([str(python), "-I", "-B", "-m", "pip", "--isolated",
                                     "--disable-pip-version-check", "--no-input", "check"],
                                    cwd=folder, stdout=log, stderr=subprocess.STDOUT, timeout=60)
        need(result.returncode == 0, "DEPENDENCY_CHECK_FAILED")
        mark("existing_dependencies_consistent")
        project_id = session(folder, home, python, source, 1)
        session(folder, home, python, source, 2, project_id)
        need(hashlib.sha256(source.read_bytes()).hexdigest() == source_hash, "SOURCE_CHANGED")
        mark("original_source_unchanged")
        REPORT["status"] = "PASS"
    except Exception as exc:
        with (folder / "diagnostic-traceback.log").open("x", encoding="utf-8") as trace:
            traceback.print_exception(type(exc), exc, exc.__traceback__, file=trace)
        REPORT["failureFrames"] = [{"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name}
                                   for frame in traceback.extract_tb(exc.__traceback__)[-6:]]
        REPORT["failureStage"] = STAGE
        REPORT["failure"] = str(exc) if isinstance(exc, RuntimeError) and re.fullmatch("[A-Z0-9_ -]+", str(exc)) else type(exc).__name__
    finally:
        REPORT["durationMs"] = round((time.monotonic()-START)*1000)
        with (folder / "summary.json").open("x", encoding="utf-8") as out:
            json.dump(REPORT, out, indent=2)
        print(json.dumps(REPORT, indent=2), flush=True)
    print("RAPID_LOCAL_ENGINE_" + REPORT["status"], flush=True)
    return 0 if REPORT["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
