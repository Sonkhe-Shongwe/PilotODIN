"""One explicitly owner-requested continuation of the paused M1 witness."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import runpy
import socket
import subprocess
import sys

ROOT = Path.cwd().resolve()
HEAD = sys.argv[1]
TOKEN = "b64e26738b214c1bbd83a129fc5f7a62-r1"
PRODUCT = "67b1be95c0587851d4eceda8ee13146eac41eae0"
OP = "PILOTODIN-M1-MANUAL-CONNECTED-INTEGRATED-20261206"
BRANCH = "feature/live-dev-workspace-20261023"
TEMP = Path(os.environ["TEMP"]).resolve(strict=True)
OLD = TEMP / ("PilotODIN-M1-Manual-" + TOKEN.removesuffix("-r1"))
STAGE = TEMP / ("PilotODIN-M1-Manual-" + TOKEN)

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def git(*args):
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, timeout=90)
    need(p.returncode == 0, "GIT_" + args[0].upper().replace("-", "_"))
    return p.stdout

def line(*args):
    return git(*args).decode("utf-8").strip()

def remote():
    need(line("ls-remote", "--exit-code", "origin", "refs/heads/" + BRANCH).split()
         == [HEAD, "refs/heads/" + BRANCH], "REMOTE_HEAD_CHANGED")

def ports():
    for port in (8000, 5173):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                raise ValueError("PORT_" + str(port) + "_UNAVAILABLE")

def verify_file(path, expected):
    f = ROOT / path
    for p in (f, *f.parents):
        if p == ROOT.parent:
            break
        need(not p.is_symlink() and not getattr(p.lstat(), "st_file_attributes", 0) & 0x400,
             "REDIRECTED_SOURCE_PATH")
    need(f.is_file(), "SOURCE_FILE_MISSING")
    data = f.read_bytes()
    def blob(raw):
        return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if blob(data) != expected:
        raw = data.replace(b"\r\n", b"\n")
        raw.decode("utf-8")
        need(b"\0" not in raw and blob(raw) == expected, "WORKTREE_SOURCE_MISMATCH")

def read_receipt(p):
    need(p.is_file() and not p.is_symlink() and p.stat().st_size < 65536,
         "RECEIPT_MISSING_OR_INVALID")
    return json.loads(p.read_text(encoding="utf-8"))

try:
    STAGE.mkdir()
except FileExistsError:
    print("RESTART_ALREADY_EXISTS_NO_REPLAY")
    raise SystemExit(2)

r = {"operation": OP, "head": HEAD, "product": PRODUCT, "restart_id": TOKEN,
     "status": "STOP", "stage": "IDENTITY", "launch_attempted": False,
     "acceptance_credit": 0}
exit_code = 1
try:
    need(os.name == "nt" and sys.version_info[:2] == (3, 11)
         and ctypes.sizeof(ctypes.c_void_p) == 8, "WINDOWS_X64_CP311_REQUIRED")
    need(Path(sys.prefix).resolve() ==
         (Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5" / "venv").resolve(),
         "RETAINED_INTERPRETER_MISMATCH")
    need(Path(line("rev-parse", "--show-toplevel")).resolve() == ROOT
         and line("branch", "--show-current") == BRANCH, "WRONG_REPOSITORY")
    need(line("remote", "get-url", "origin").lower().removesuffix(".git") in
         ("https://github.com/sonkhe-shongwe/pilotodin",
          "git@github.com:sonkhe-shongwe/pilotodin",
          "ssh://git@github.com/sonkhe-shongwe/pilotodin"), "WRONG_ORIGIN")
    need(not git("status", "--porcelain", "--untracked-files=normal"), "LOCAL_WORK_PRESENT_PRESERVE")
    r["stage"] = "BINDING"
    remote()
    git("fetch", "--no-tags", "--no-write-fetch-head", "origin", HEAD)
    state = json.loads(git("show", HEAD + ":CONTINUATION_STATE.json"))
    op = state["operation"]
    bound = op["restart"]
    need(op["id"] == OP and op["state"] == "UNKNOWN" and op["source_sha"] == PRODUCT
         and bound["id"] == TOKEN and bound["status"] == "CONDITIONAL_RESTART_ISSUED"
         and state["product"]["sha"] == PRODUCT
         and any(a["id"] == OP and a["state"] == "UNKNOWN"
                 and a.get("restart_id") == TOKEN for a in state["authority"]["restricted_active"]),
         "BINDING_MISMATCH")
    r["stage"] = "RETAINED_EVIDENCE"
    need(read_receipt(OLD / "receipt.json") == op["startup_observation"]["observed"],
         "PRIOR_STARTUP_RECEIPT_MISMATCH")
    fixture = OLD / "PilotODIN_M1_Integrated_20261206.csv"
    need(fixture.is_file() and not fixture.is_symlink()
         and fixture.stat().st_size < 4096
         and hashlib.sha256(fixture.read_bytes()).hexdigest() ==
         op["startup_observation"]["observed"]["fixture_sha256"], "FIXTURE_MISMATCH")
    e = TEMP / "PilotODIN-M1-SOURCE-REGRESSION-20261205-E" / "receipt.json"
    need(read_receipt(e) == op["predecessor_e_receipt_must_match"], "E_RECEIPT_MISMATCH")
    r["stage"] = "SOURCE_SYNC"
    git("merge-base", "--is-ancestor", "HEAD", HEAD)
    git("merge-base", "--is-ancestor", PRODUCT, HEAD)
    git("diff", "--quiet", PRODUCT, HEAD, "--", "backend", "tests", "frontend",
        *[a["path"] for a in op["source_assets"]])
    git("merge", "--ff-only", HEAD)
    need(line("rev-parse", "HEAD") == HEAD and
         not git("status", "--porcelain", "--untracked-files=normal"), "SYNC_MISMATCH")
    count = 0
    for item in git("ls-tree", "-r", "-z", HEAD, "--", "backend", "tests", "frontend").split(b"\0"):
        if item:
            meta, name = item.split(b"\t", 1)
            mode, kind, sha = meta.decode("ascii").split()
            need(kind == "blob" and mode in ("100644", "100755"), "SOURCE_TYPE")
            verify_file(name.decode("utf-8"), sha)
            count += 1
    need(count == 595, "SOURCE_COUNT")
    for a in op["source_assets"]:
        need(line("rev-parse", HEAD + ":" + a["path"]) == a["blob_sha"], "ASSET_PIN")
        verify_file(a["path"], a["blob_sha"])
    r["source_files_verified"] = count
    r["stage"] = "ENVIRONMENT"
    need(not any(v and (k.upper().startswith(("PILOTODIN_", "VITE_PILOTODIN_"))
         or k.upper() in ("PYTHONPATH", "PYTHONHOME", "NODE_OPTIONS", "NODE_PATH"))
         for k,v in os.environ.items()), "CONFLICTING_OVERRIDE")
    need(not any(os.path.lexists(ROOT / "frontend" / n) for n in
         (".env", ".env.local", ".env.development", ".env.development.local")), "VITE_ENV_OVERRIDE")
    r["stage"] = "DEPENDENCIES"
    cache = ROOT / ".pilotodin-dev-cache"
    repair = read_receipt(cache / ("repair-" + op["repair_token"]) / "receipt.json")
    need(all(repair.get(k) == v for k,v in op["repair_observed"].items()), "REPAIR_RECEIPT_MISMATCH")
    launcher = runpy.run_path(str(ROOT / "tools" / "live_dev.py"))
    venv, front = ROOT / ".venv-live", ROOT / "frontend"
    req = ROOT / "backend" / "requirements.txt"
    py = launcher["require_prepared_files"](ROOT, venv, cache, front)
    launcher["verify_python_environment"](py, venv, req)
    probe = "import importlib.metadata as m;from pip._vendor.packaging.requirements import Requirement;from pathlib import Path;import sys;rs=[Requirement(l) for l in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines() if l.strip() and not l.lstrip().startswith('#')];sys.exit(0 if all(q.specifier.contains(m.version(q.name),prereleases=True) for q in rs) else 1)"
    need(subprocess.run([str(py), "-I", "-B", "-c", probe, str(req)],
         timeout=45, capture_output=True).returncode == 0, "DIRECT_DEPENDENCY_MISMATCH")
    need(subprocess.run(["node", str(front / "scripts" / "verify-npm-lock.mjs"), "--installed"],
         cwd=front, timeout=45).returncode == 0, "FRONTEND_LOCK_MISMATCH")
    r["dependencies"] = "PASS"
    r["stage"] = "PRIOR_SESSION_SETTLEMENT"
    ports()
    sys.path.insert(0, str(ROOT))
    from backend.workspace_boundary import existing_maintenance_workspace, existing_fixture_file, LOCK_NAME
    home = ROOT / ".pilotodin-dev-data"
    need(existing_fixture_file(home / LOCK_NAME).st_size == 0, "WORKSPACE_LOCK_INVALID")
    with existing_maintenance_workspace(str(home)) as (owned, verify):
        need(owned == home, "WORKSPACE_IDENTITY")
        verify()
    r["prior_session_preflight"] = "PORTS_FREE_AND_WRITER_LEASE_AVAILABLE"
    r["stage"] = "MEMORY"
    class Memory(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "available", "page_total",
            "page_available", "virtual_total", "virtual_available", "extended")]
    mem = Memory()
    mem.length = ctypes.sizeof(mem)
    need(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)), "MEMORY_UNKNOWN")
    r["available_memory_mib"] = mem.available // (1024 ** 2)
    need(mem.available >= 768 * 1024 ** 2, "INSUFFICIENT_DATA_HEADROOM")
    r["stage"] = "FINAL_ADMISSION"
    remote()
    need(line("rev-parse", "HEAD") == HEAD and
         not git("status", "--porcelain", "--untracked-files=normal"), "LOCAL_STATE_CHANGED")
    ports()
    r["stage"] = "ORDINARY_LIVE_DEV_LAUNCH"
    r["launch_attempted"] = True
    print("CSV TO IMPORT: " + str(fixture), flush=True)
    p = subprocess.Popen([sys.executable, "-I", "-B", str(ROOT / "tools" / "live_dev.py")], cwd=ROOT)
    r["launcher_pid"] = p.pid
    r["launcher_exit"] = p.wait(timeout=240)
    need(r["launcher_exit"] == 0, "LAUNCH_FAILED")
    r["status"] = "STARTUP_READY_MANUAL_PENDING"
    r["stage"] = "OWNER_GRAPHICAL_HANDOFF"
    exit_code = 0
except BaseException as exc:
    r["status"] = "UNKNOWN" if r["launch_attempted"] else "STOP"
    r["reason"] = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
finally:
    with (STAGE / "receipt.json").open("x", encoding="utf-8") as out:
        json.dump(r, out, indent=2)
    print(json.dumps(r, indent=2), flush=True)
raise SystemExit(exit_code)
