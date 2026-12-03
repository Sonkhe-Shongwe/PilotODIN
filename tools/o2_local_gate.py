"""Exact one-use O2 validation gate; no dependency operations or benchmark."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import pwd
import re
import stat
import signal
import time
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OP = "P4-O2-VALIDATION-20261203"
CANDIDATE = "2d97de5a09d8926f18d6df090403a219e39d679c"
PRODUCT = "cfdeb69fb1b29cad2e543deb03a7e4a086b808ad"
CANDIDATE_TREE = "e806a8d39d23df8506db4fcf2724e2e0f70b7ee1"
PRODUCT_TREE = "5576a022f69ba3ffe3993a80fcc197401270587d"
ACTIVATION = ("docs/P4_O2_VALIDATION_ACTIVATION_2026-12-03.json", "a08d7321feedc6903602e22389858b73e6476d5e")
ACTIVE = ("tools/o2_active_validation_controller.py", "2a0e8ec38d2cef8856062599d2825c6a3b143f63")
HELD = ("tools/o2_held_validation_controller.py", "11535c6b2f73ba09d626949fcf87f1d900244865")
WORKER = ("tools/o2_held_validation_worker.py", "5ec81c52eff77ed8c6e87e747bc0505d90f2ccaf")
BINDING = ("docs/P4_O2_VALIDATION_BINDING_2026-12-03.json", "f6a54f7e9234cbf6397ce59876b93022199a26e3")
SELECTOR = ("docs/P4_O2_VALIDATION_SELECTORS_2026-12-03.json", "a51213e98498e4913a33920133bba63360974455")
POLICY = ("docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md", "f231222110d3d6fc4be10e17ec5c0290916eb44d")
HELPERS = (
    ("tools/wsl_persistent_linux_validation_r1.py", "e17a3586c4dea609eaa04d3745035cd4de4f749a"),
    ("tools/wsl_pillow_wheel_readiness.py", "4cc32bf577bf2eae668b73a5b4713c2c6b78d095"),
    ("tools/wsl_pillow_wheel_controller.py", "98f9ef0b6a2b0bf86380fabe72d85454ead242d1"),
    ("tools/wsl_pillow_wheel_review.py", "c8c03112c44b3565c048e55ab58dbb8e72cf705b"),
    ("tools/wsl_pillow_native_serial_v2.py", "ca6a576e137d046087079bf58ca374e91dc6e2cc"),
    ("tools/wsl_pillow_wheel_preparation.py", "eeedbadd5cc8dc8189d1da33d0dd849485421fb0"),
    ("tools/wsl_bootstrap.py", "c7a2ff11e22b02742df42d279c178f6d2bef2178"),
    ("tools/wsl_pillow_builder_plan.py", "84561f145d1f361aa4df28fa82d0bf5002cea270"),
)
BRANCH = "feature/live-dev-workspace-20261023"
ENV = {
    "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1",
    "GIT_ALLOW_PROTOCOL": "file", "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1",
    "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
    "PIP_CONFIG_FILE": "/dev/null", "PIP_NO_INDEX": "1",
}
HEX = re.compile(r"[0-9a-f]{40}")
SHA = re.compile(r"[0-9a-f]{64}")
GROUPS = {"import_parity": 75, "quality_transactions": 29, "persistent_analytics": 32}
SUBTESTS = {"import_parity": 0, "quality_transactions": 0, "persistent_analytics": 24}
VIEW = (ACTIVATION, ACTIVE, WORKER, BINDING, SELECTOR, POLICY, *HELPERS)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def emit(status, **fields):
    print(json.dumps({"operation": OP, "status": status, **fields}, sort_keys=True, separators=(",", ":")), flush=True)


def git(*args, root=ROOT, data=None):
    p = subprocess.run(
        ["/usr/bin/git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-C", str(root), *args],
        input=data, env=ENV, capture_output=True, timeout=90,
    )
    need(len(p.stdout) <= 8*1024**2 and len(p.stderr) <= 65536, "GIT_OUTPUT_BOUND")
    need(p.returncode == 0, "GIT_QUERY_REFUSED")
    return p.stdout


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def git_blob(commit, pair):
    rel, expected = pair
    need(git("rev-parse", "--verify", commit + ":" + rel).decode("ascii").strip() == expected, "SOURCE_PIN")
    raw = git("cat-file", "blob", expected)
    need(len(raw) <= 2*1024**2 and blob(raw) == expected, "SOURCE_BLOB")
    return raw


def private(path):
    s = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISDIR(s.st_mode)
         and s.st_uid == os.getuid() and not s.st_mode & 0o077, "PRIVATE_SCOPE")
    return path


def read_private(path, limit):
    need(path.resolve() == path, "PRIVATE_FILE_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        a = os.fstat(stream.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_uid == os.getuid()
             and not a.st_mode & 0o022 and a.st_size <= limit, "PRIVATE_FILE_CUSTODY")
        raw = stream.read(limit + 1)
        b = os.fstat(stream.fileno())
    need(len(raw) == a.st_size and (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) ==
         (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns), "PRIVATE_FILE_DRIFT")
    return raw


def write_once(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def scope(head):
    need(HEX.fullmatch(head) and os.getuid() == 1000 and
         os.environ.get("WSL_DISTRO_NAME") == "Ubuntu-24.04" and
         platform.machine() == "x86_64" and "microsoft-standard-wsl2" in platform.release().lower()
         and not os.environ.get("GITHUB_ACTIONS"), "WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$', Path("/etc/os-release").read_text(), re.M), "NOBLE")
    need(git("rev-parse", "HEAD").decode().strip() == head
         and git("branch", "--show-current").decode().strip() == BRANCH
         and Path(git("rev-parse", "--show-toplevel").decode().strip()) == ROOT, "HEAD_OR_BRANCH")
    # Normalize the Windows checkout only for cleanliness. All object/tree reads
    # remain canonical and filemode checking is not disabled.
    need(git("-c", "core.autocrlf=true", "status", "--porcelain", "--untracked-files=all") == b"", "DIRTY_CHECKOUT")
    gitdir = Path(git("rev-parse", "--absolute-git-dir").decode().strip())
    need(gitdir == ROOT / ".git" and gitdir.is_dir() and gitdir.resolve() == gitdir, "ORDINARY_CHECKOUT")
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    base = private(home / "PilotODIN-DevBridge-v2")
    need(not os.path.lexists(base / "o2-validation-20261203") and
         not os.path.lexists(base / "o2-validation-launch-20261203"), "ALREADY_RESERVED_NO_REPLAY")
    need(read_private(base / "stage.lock", 2) == b"1\n", "STAGE_LOCK")
    runtime = private(base / "runtime-cp31118-20261124") / "python"
    executable = runtime / "bin/python3.11"
    actual = executable.resolve(strict=True)
    s = actual.stat()
    need(runtime.resolve() == runtime and actual.is_relative_to(runtime) and
         stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and not s.st_mode & 0o022
         and s.st_mode & 0o100, "RUNTIME_EXECUTABLE")
    return base, gitdir, executable


def tree(commit, expected, count):
    listing = git("ls-tree", "-r", "-z", commit)
    need(git("rev-parse", "--verify", commit + "^{tree}").decode().strip() == expected, "SOURCE_TREE")
    result = {}
    for line in listing.split(b"\0"):
        if not line:
            continue
        meta, raw_name = line.split(b"\t", 1)
        mode, kind, pin = meta.decode("ascii").split()
        name = raw_name.decode("utf-8")
        p = PurePosixPath(name)
        need(mode in ("100644", "100755") and kind == "blob" and HEX.fullmatch(pin)
             and name == p.as_posix() and not p.is_absolute() and not any(x in (".git", "..") for x in p.parts)
             and name not in result, "SOURCE_MEMBER")
        result[name] = (mode, pin)
    need(len(result) == count, "SOURCE_COUNT")
    ids = sorted({x[1] for x in result.values()})
    rows = git("cat-file", "--batch-check", data=("\n".join(ids) + "\n").encode("ascii")).decode("ascii").splitlines()
    need(len(rows) == len(ids), "SOURCE_OBJECT_COUNT")
    for pin, row in zip(ids, rows):
        fields = row.split()
        need(len(fields) == 3 and fields[:2] == [pin, "blob"] and fields[2].isdigit()
             and int(fields[2]) <= 8*1024**2, "SOURCE_OBJECT_MISSING_OR_INVALID")
    return result


def compile_only(executable, sources):
    script = ("import json,sys\n"
              "if sys.version_info[:3] != (3,11,18): raise RuntimeError('VERSION')\n"
              "for name,source in json.load(sys.stdin): compile(source,name,'exec',dont_inherit=True)\n"
              "print('SYNTAX_PASS')\n")
    data = json.dumps([(name, raw.decode("utf-8")) for name, raw in sources]).encode("utf-8")
    need(len(data) < 2*1024**2, "SYNTAX_INPUT_BOUND")
    result = subprocess.run([str(executable), "-I", "-B", "-S", "-c", script], input=data,
                            env=ENV, capture_output=True, timeout=45)
    need(result.returncode == 0 and result.stdout.strip() == b"SYNTAX_PASS", "RETAINED_PYTHON_SYNTAX")


def preflight(head):
    base, gitdir, executable = scope(head)
    live = {rel: git_blob(head, (rel, pin)) for rel, pin in (*VIEW, HELD)}
    own = git("show", head + ":tools/o2_local_gate.py")
    need(Path(__file__).read_bytes().replace(b"\r\n", b"\n") == own, "GATE_WORKTREE_BYTES")
    act = json.loads(live[ACTIVATION[0]])
    bound = json.loads(live[BINDING[0]])
    manifest = json.loads(live[SELECTOR[0]])
    need(act["status"] == "APPROVED_SINGLE_OWNER_LOCAL_O2_VALIDATION" and act["operation"] == OP
         and act["authority_ref"]["blob_sha"] == POLICY[1] and act["owner_instruction"].encode() in live[POLICY[0]]
         and act["binding"] == {"path": BINDING[0], "blob_sha": BINDING[1]}
         and act["held_controller"] == {"path": HELD[0], "blob_sha": HELD[1]}
         and act["worker"] == {"path": WORKER[0], "blob_sha": WORKER[1]}
         and act["selector"] == {"path": SELECTOR[0], "blob_sha": SELECTOR[1]}
         and act["candidate"] == CANDIDATE and act["candidate_tree"] == CANDIDATE_TREE
         and act["product"] == PRODUCT and act["product_tree"] == PRODUCT_TREE
         and act["attempt"] == 1 and act["max_seconds"] == 2700 and act["benchmark_runs"] == 0
         and act["counts"] == bound["counts"] == manifest["counts"] == GROUPS
         and act["expected_subtests"] == bound["expected_subtests"] == SUBTESTS
         and bound["candidate"] == manifest["candidate"] == CANDIDATE
         and bound["status"] == "HELD_O2_VALIDATION_PREPARED_NOT_EXECUTION_AUTHORITY", "ACTIVATION_CONTRACT")
    held = live[HELD[0]]
    old = b"HELD = True\nACTIVATION = None"
    new = ('HELD = False\nACTIVATION = ("%s", "%s")' % ACTIVATION).encode()
    need(held.count(old) == 1 and held.replace(old, new) == live[ACTIVE[0]], "ACTIVATION_ONLY_DIFF")
    sources = [(rel, live[rel]) for rel, _ in (ACTIVE, HELD, WORKER, *HELPERS)]
    sources.append(("tools/o2_local_gate.py", own))
    requested = (CANDIDATE, PRODUCT)
    seen = git("cat-file", "--batch-check", data=("\n".join(requested) + "\n").encode()).decode().splitlines()
    need(len(seen) == 2, "COMMIT_OBSERVATION")
    missing = []
    for pin, row in zip(requested, seen):
        if row == pin + " missing":
            missing.append(pin)
        else:
            fields = row.split()
            need(len(fields) == 3 and fields[:2] == [pin, "commit"] and fields[2].isdigit(), "COMMIT_OBJECT")
    if CANDIDATE not in missing:
        candidate = tree(CANDIDATE, CANDIDATE_TREE, 2018)
        need(all(candidate.get(rel, (None, None))[1] == pin for rel, pin in HELPERS), "HELPER_PROJECTION")
        for rel, row in manifest["modules"].items():
            need(candidate.get(rel, (None, None))[1] == row["blob"], "TEST_SOURCE_PIN")
            sources.append((rel, git_blob(CANDIDATE, (rel, row["blob"]))))
        sources.append(("backend/import_preflight.py", git_blob(CANDIDATE,
                        ("backend/import_preflight.py", "a24a738913b7208c07346f75c55ae1cbab633ce1"))))
    if PRODUCT not in missing:
        product = tree(PRODUCT, PRODUCT_TREE, 2017)
    compile_only(executable, sources)
    if missing:
        return missing, base, gitdir, live
    modified = "backend/import_preflight.py"
    added = "tests/test_p4_o2_csv_preflight_parity.py"
    need(set(candidate) - set(product) == {added} and set(product) <= set(candidate)
         and all(candidate[p] == v for p, v in product.items() if p != modified)
         and product[modified] == ("100644", "58b89d6ee59319a5b4127e667f78f43c1ca6c893")
         and candidate[modified] == ("100644", "a24a738913b7208c07346f75c55ae1cbab633ce1")
         and candidate[added] == ("100644", "c930a493d0f300d0820767233ee73720085ed980"), "EXACT_SOURCE_PROJECTION")
    return [], base, gitdir, live


def code(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_]{1,80}", value) else "WITHHELD"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def summarise(base, summary):
    scratch = private(base / "o2-validation-20261203")
    complete = read_private(scratch / "complete.json", 2*1024**2)
    digest = sha(complete)
    result = json.loads(complete)
    need(summary.get("receipt_sha256") == digest
         and result["operation"] == OP and result["status"] == "PASS"
         and result["candidate"] == CANDIDATE and result["tree"] == CANDIDATE_TREE
         and result["passed"] == 136 and result["subtests"] == 24
         and result["benchmark_runs"] == result["official_credit"] == result["source_credit"] == result["optimisation_credit"] == 0
         and result["groups"] == summary["groups"] and set(result["groups"]) == set(GROUPS), "RECEIPT_SCOPE")
    preservation = json.loads(read_private(scratch / "preservation.json", 65536))
    need(preservation == result["preservation"] and preservation["wheel_sha256"] ==
         "5f0484984582b1f52388b4fde2326aa7c9a79a129b0da7ef260a68471c471567", "PRESERVATION")
    for group, count in GROUPS.items():
        p = result["groups"][group]
        raw = read_private(scratch / (group + "_execution") / "result.json", 65536)
        execution = json.loads(raw)
        collection = json.loads(read_private(scratch / (group + "_collection") / "result.json", 65536))
        for mode, obj in (("collection", collection), ("execution", execution)):
            need(obj["operation"] == OP and obj["candidate"] == CANDIDATE and obj["group"] == group
                 and obj["mode"] == mode and obj["status"] == "PASS" and obj["pytest_exit"] == 0
                 and obj["collected"] == count and obj["phase_coverage"] is True
                 and obj["errors"] == [] and SHA.fullmatch(obj["collection_sha256"]), "GROUP_RECEIPT")
        need(p["receipt_sha256"] == sha(raw) and p["passed"] == execution["passed"] == count
             and p["subtests"] == execution["subtests"] == SUBTESTS[group]
             and p["collection_sha256"] == execution["collection_sha256"] == collection["collection_sha256"]
             and collection["passed"] == collection["subtests"] == 0, "GROUP_PARITY")
    return {"candidate": CANDIDATE, "tree": CANDIDATE_TREE, "passed": 136, "subtests": 24,
            "groups": result["groups"], "receipt_sha256": digest, "preserved": True,
            "benchmark_runs": 0, "official_credit": 0, "source_credit": 0, "optimisation_credit": 0}


def failure_receipts(base, live):
    allowed = json.loads(live[SELECTOR[0]])["modules"]
    for group in GROUPS:
        for mode in ("collection", "execution"):
            stage = group + "_" + mode
            path = base / "o2-validation-20261203" / stage / "result.json"
            if not path.is_file():
                continue
            try:
                result = json.loads(read_private(path, 65536))
                if result.get("status") != "STOP":
                    continue
                errors = []
                for e in result.get("errors", [])[:8]:
                    node = e.get("node")
                    if not isinstance(node, str) or not any(node in v["nodes"] for v in allowed.values()):
                        node = None
                    errors.append({"code": code(e.get("code")), "node": node})
                emit("TEST_STOP", stage=stage, errors=errors, collected=result.get("collected"),
                     passed=result.get("passed"), pytest_exit=result.get("pytest_exit"))
            except (ValueError, OSError, TypeError, AttributeError):
                continue


WATCHDOG = ("import runpy,signal,sys\n"
            "def timeout(signum,frame): raise RuntimeError('OUTER_DEADLINE')\n"
            "signal.signal(signal.SIGALRM,timeout)\n"
            "signal.setitimer(signal.ITIMER_REAL,2640)\n"
            "sys.argv=sys.argv[1:]\n"
            "runpy.run_path(sys.argv[0],run_name='__main__')\n")


def launch(head):
    missing, base, gitdir, live = preflight(head)
    need(not missing, "MISSING_SOURCE_NO_EXECUTION")
    os.umask(0o077)
    launch_dir = base / "o2-validation-launch-20261203"
    launch_dir.mkdir(mode=0o700)
    write_once(launch_dir / "reserved.json", json.dumps({"operation": OP, "head": head, "candidate": CANDIDATE}).encode())
    view = launch_dir / "source-view"
    view.mkdir(mode=0o700)
    for rel, pin in VIEW:
        need(blob(live[rel]) == pin, "VIEW_PIN")
        write_once(view / rel, live[rel])
    need("\n" not in str(gitdir) and "\r" not in str(gitdir), "GITDIR_PATH")
    write_once(view / ".git", ("gitdir: " + str(gitdir) + "\n").encode())
    need(Path(git("rev-parse", "--show-toplevel", root=view).decode().strip()) == view
         and Path(git("rev-parse", "--absolute-git-dir", root=view).decode().strip()) == gitdir
         and git("rev-parse", "HEAD", root=view).decode().strip() == head, "VIEW_GIT_CONTEXT")
    need(git("rev-parse", "--verify", CANDIDATE + "^{tree}", root=view).decode().strip() == CANDIDATE_TREE
         and git("rev-parse", "--verify", PRODUCT + "^{tree}", root=view).decode().strip() == PRODUCT_TREE
         and all(blob(read_private(view / rel, 2*1024**2)) == pin for rel, pin in VIEW), "VIEW_PINS")
    home = launch_dir / "home"
    home.mkdir(mode=0o700)
    env = dict(ENV, HOME=str(home), WSL_DISTRO_NAME="Ubuntu-24.04")
    emit("INVOCATION_RESERVED", candidate=CANDIDATE, head=head)
    # Controller commands already have per-child bounds and cleanup. The alarm
    # also interrupts non-subprocess custody. At the hard limit preserve the
    # journal and treat any remaining child/preservation state as uncertain.
    end = time.monotonic() + 2700
    out = launch_dir / "controller.out"
    err = launch_dir / "controller.err"
    stopped = None
    with out.open("xb") as stdout, err.open("xb") as stderr:
        with subprocess.Popen(["/usr/bin/python3", "-I", "-B", "-c", WATCHDOG, str(view / ACTIVE[0]), str(view)],
                              cwd=view, env=env, stdout=stdout, stderr=stderr,
                              stdin=subprocess.DEVNULL, start_new_session=True) as proc:
            while proc.poll() is None:
                if time.monotonic() >= end or out.stat().st_size + err.stat().st_size > 1024**2:
                    stopped = "OUTER_DEADLINE_UNCERTAIN" if time.monotonic() >= end else "CONTROLLER_OUTPUT_BOUND"
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    break
                time.sleep(.2)
            rc = proc.wait()
    emit("CONTROLLER_EXIT", exit_code=rc)
    if stopped:
        write_once(launch_dir / "terminal.json", json.dumps({"status": "STOP", "reason": stopped,
                   "exit_code": rc, "custody": "UNKNOWN_NO_REPLAY"}).encode())
        raise ValueError(stopped)
    raw = read_private(out, 1024**2)
    summaries = []
    invalid = False
    lines = raw.splitlines()
    need(len(lines) <= 160, "OUTPUT_BOUND")
    for line in lines:
        if len(line) > 8192:
            invalid = True
            continue
        try:
            item = json.loads(line)
        except (ValueError, UnicodeError):
            invalid = True
            continue
        if not isinstance(item, dict) or item.get("operation") != OP:
            invalid = True
            continue
        status = code(item.get("status"))
        if status == "PASS" and "receipt_sha256" in item:
            summaries.append(item)
        else:
            fields = {k: code(item[k]) for k in ("stage", "reason", "disposition") if k in item}
            if type(item.get("stderr_bytes")) is int:
                fields["stderr_bytes"] = item["stderr_bytes"]
            emit(status, **fields)
    if rc != 0 or invalid or len(summaries) != 1:
        failure_receipts(base, live)
        write_once(launch_dir / "terminal.json", json.dumps({"status": "STOP", "exit_code": rc,
                   "reason": "CONTROLLER_STOP_NO_REPLAY"}).encode())
        raise ValueError("CONTROLLER_STOP_NO_REPLAY")
    projection = summarise(base, summaries[0])
    encoded = json.dumps(projection, sort_keys=True, separators=(",", ":")).encode()
    need(len(encoded) < 7600, "SUMMARY_BOUND")
    write_once(launch_dir / "terminal.json", encoded + b"\n")
    emit("VALIDATION_PASS", **projection)


def main():
    need(len(sys.argv) == 3 and sys.argv[1] in ("preflight", "run"), "CLI_SCOPE")
    head = sys.argv[2]
    if sys.argv[1] == "preflight":
        missing, _, _, _ = preflight(head)
        emit("MISSING_SOURCE" if missing else "PREFLIGHT_PASS", missing=missing,
             syntax="ACTIVE_ONLY" if CANDIDATE in missing else "PASS", candidate=CANDIDATE, head=head)
        return 2 if missing else 0
    launch(head)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        emit("STOP", reason=code(str(exc)) if isinstance(exc, ValueError) else code(type(exc).__name__),
             disposition="PRESERVE_NO_REPLAY")
        sys.exit(1)
