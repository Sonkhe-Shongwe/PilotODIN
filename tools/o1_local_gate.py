"""One-use O1 local gate: read-only source/syntax checks, canonical launch view,
and bounded sanitised receipt projection. No dependency/network operations.
The Windows launcher alone may perform the explicitly approved exact Git fetch.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import pwd
import re
import stat
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OP = "P4-O1-BASELINE-20261203"
CANDIDATE = "d2b788ff07ae8c5e13c5abba5e734aebb00cf6fb"
PRODUCT = "cfdeb69fb1b29cad2e543deb03a7e4a086b808ad"
CANDIDATE_TREE = "766e26e308c4fa0d8968e33a75b263bdebea0f72"
PRODUCT_TREE = "5576a022f69ba3ffe3993a80fcc197401270587d"
ACTIVATION = ("docs/P4_O1_EXECUTION_ACTIVATION_2026-12-03.json", "e6ca5c8257a44654f1689a66fe589ac9263ad43d")
ACTIVE = ("tools/o1_active_controller.py", "95798ec2b32a3de9f875a018c869b49b0a4a788d")
HELD = ("qa/o1_measurement/held_o1_controller.py", "dda697938c506bedcba8781eb869110f6370837d")
WORKER = ("qa/o1_measurement/held_o1_baseline.py", "d7977976f1fa31b49afcd8ab0c6b32fc8d6bf8ad")
BINDING = ("docs/P4_O1_MEASUREMENT_BINDING_2026-12-03.json", "391d77b43c4e83e103160fc09287bc83adfb321b")
POLICY = ("docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md", "1bbceb07e9b7cabe79eb01c690ff9c5e2751c4af")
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
OBJECTIVES = ("missingness_association", "group_comparison", "denominator_comparison")
ROWS = (1000, 10000, 100000)
PROFILES = ((8, 2), (50, 24))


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
    need(not os.path.lexists(base / "o1-baseline-20261203") and
         not os.path.lexists(base / "o1-launch-20261203"), "ALREADY_RESERVED_NO_REPLAY")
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
    live = {rel: git_blob(head, (rel, pin)) for rel, pin in (ACTIVATION, ACTIVE, BINDING, POLICY, *HELPERS)}
    binding = json.loads(live[ACTIVATION[0]])
    held_binding = json.loads(live[BINDING[0]])
    need(binding["status"] == "APPROVED_SINGLE_OWNER_LOCAL_O1_EXECUTION" and binding["operation"] == OP
         and binding.get("replacement_operation") == "P4-O1-BASELINE-20261203-R1"
         and binding["replaces"]["issued_commit"] == "6fc3fe4f84c532bf040ad44b64a4f23baffc7be0"
         and binding["replaces"]["reconciliation"]["blob_sha"] == "170ae4514d239c39bc08ccacdf20fa9dcda27705"
         and binding["authority_ref"]["blob_sha"] == POLICY[1] and binding["owner_instruction"].encode() in live[POLICY[0]]
         and binding["held_binding"]["blob_sha"] == BINDING[1]
         and binding["candidate"] == CANDIDATE and binding["candidate_tree"] == CANDIDATE_TREE
         and binding["product"] == PRODUCT and binding["product_tree"] == PRODUCT_TREE
         and binding["worker_blob"] == WORKER[1] and binding["controller_blob"] == HELD[1]
         and binding["candidate_files"] == 2019 and binding["product_files"] == 2017
         and binding["attempt"] == 1 and binding["max_runs"] == 108 and binding["max_seconds"] == 2700
         and held_binding["candidate"] == CANDIDATE and held_binding["status"] == "HELD_EXACT_CANDIDATE_PREPARED_NOT_EXECUTION_AUTHORITY", "ACTIVATION_CONTRACT")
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
        candidate = tree(CANDIDATE, CANDIDATE_TREE, 2019)
        worker = git_blob(CANDIDATE, WORKER)
        held = git_blob(CANDIDATE, HELD)
        old = b"HELD = True\nACTIVATION = None"
        new = ('HELD = False\nACTIVATION = ("%s", "%s")' % ACTIVATION).encode()
        need(held.count(old) == 1 and held.replace(old, new) == live[ACTIVE[0]], "ACTIVATION_ONLY_DIFF")
        need(all(candidate.get(rel, (None, None))[1] == pin for rel, pin in HELPERS), "HELPER_PROJECTION")
        compile_only(executable, [(ACTIVE[0], live[ACTIVE[0]]), (WORKER[0], worker), (HELD[0], held)])
    else:
        compile_only(executable, [(ACTIVE[0], live[ACTIVE[0]])])
    if PRODUCT not in missing:
        product = tree(PRODUCT, PRODUCT_TREE, 2017)
    if missing:
        return missing, base, gitdir, live
    need(set(candidate) - set(product) == {HELD[0], WORKER[0]}
         and all(candidate.get(path) == item for path, item in product.items()), "EXACT_SOURCE_PROJECTION")
    return [], base, gitdir, live


def code(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_]{1,80}", value) else "WITHHELD"


def summarise(base, summary):
    scratch = private(base / "o1-baseline-20261203")
    complete = read_private(scratch / "complete.json", 2*1024**2)
    digest = hashlib.sha256(complete).hexdigest()
    need(summary.get("receipt_sha256") == digest and summary.get("measured") == 90 and summary.get("warmups") == 18, "TERMINAL_DIGEST")
    result = json.loads(complete)
    need(result["operation"] == OP and result["status"] == "PASS"
         and result["candidate"] == CANDIDATE and result["product"] == PRODUCT
         and result["measured"] == 90 and result["warmups"] == 18
         and result["official_credit"] == 0 and result["source_credit"] == 0
         and len(result["profiles"]) == 18, "RECEIPT_SCOPE")
    indexed = {(p["rows"], p["width"], p["groups"], p["kind"]): p for p in result["profiles"]}
    need(len(indexed) == 18, "PROFILE_UNIQUENESS")
    metrics = []
    timing_names = ("materialise", "source_read", "parse", "replay", "compile", "registry")
    journal_names = ("journal_run_read", "journal_steps_read", "journal_validate")
    for n in ROWS:
        for width, groups in PROFILES:
            file = scratch / f"r{n}_w{width}" / "result.json"
            raw = read_private(file, 2*1024**2)
            profile = json.loads(raw)
            ph = hashlib.sha256(raw).hexdigest()
            need((profile["rows"], profile["width"], profile["groups"]) == (n, width, groups)
                 and profile["status"] == "PASS" and len(profile["runs"]) == 18, "PROFILE_RECEIPT")
            for kind in OBJECTIVES:
                p = indexed[(n, width, groups, kind)]
                runs = [x for x in profile["runs"] if x["kind"] == kind]
                need(p["profile_receipt_sha256"] == ph and p["measured"] == 5
                     and [x["repeat"] for x in runs] == list(range(6))
                     and [x["warmup"] for x in runs] == [True, False, False, False, False, False]
                     and len({x["facts_sha256"] for x in runs}) == 1
                     and all(x["status"] == "ready_for_review" and x["stop_reason"] == "OBJECTIVE_COVERAGE_VERIFIED" for x in runs),
                     "PROFILE_PARITY")
                measured = runs[1:]
                def ns_median(names):
                    return round(statistics.median(sum(r["timings_inclusive"].get(k, {}).get("ns", 0) for k in names)
                                                   for r in measured)/1e6, 3)
                def calls_median(name):
                    return statistics.median(r["timings_inclusive"].get(name, {}).get("calls", 0) for r in measured)
                need(p["median_ns"] == statistics.median(r["elapsed_ns"] for r in measured)
                     and p["max_ns"] == max(r["elapsed_ns"] for r in measured)
                     and p["sampled_peak_rss_bytes"] == max(r["sampled_peak_rss_bytes"] for r in measured), "AGGREGATE_PARITY")
                metrics.append([n, width, groups, kind, round(p["median_ns"]/1e6, 3),
                                round(p["max_ns"]/1e6, 3), round(p["sampled_peak_rss_bytes"]/2**20, 2),
                                round(p["profile_cumulative_peak_rss_bytes"]/2**20, 2),
                                *[ns_median((k,)) for k in timing_names], ns_median(journal_names),
                                round(statistics.median(r["advance_other_including_publication_ns"] for r in measured)/1e6, 3),
                                calls_median("materialise"), calls_median("source_read"), calls_median("replay_action_copy_site")])
    return {"candidate": CANDIDATE, "receipt_sha256": digest, "measured": 90, "warmups": 18,
            "columns": ["rows", "width", "groups", "objective", "median_ms", "max_ms", "sampled_peak_rss_mib",
                        "profile_cumulative_rss_mib", *[k+"_median_ms" for k in timing_names], "journal_median_ms",
                        "advance_other_including_publication_median_ms", "materialise_calls_median",
                        "source_read_calls_median", "replay_copy_site_calls_median"],
            "metrics": metrics, "official_credit": 0, "source_credit": 0}


def launch(head):
    missing, base, gitdir, live = preflight(head)
    need(not missing, "MISSING_SOURCE_NO_EXECUTION")
    os.umask(0o077)
    launch_dir = base / "o1-launch-20261203"
    launch_dir.mkdir(mode=0o700)
    write_once(launch_dir / "reserved.json", json.dumps({"operation": OP, "head": head, "candidate": CANDIDATE}).encode())
    view = launch_dir / "source-view"
    view.mkdir(mode=0o700)
    for rel, pin in (ACTIVATION, ACTIVE, *HELPERS):
        raw = live[rel]
        need(blob(raw) == pin, "VIEW_PIN")
        write_once(view / rel, raw)
    need("\n" not in str(gitdir) and "\r" not in str(gitdir), "GITDIR_PATH")
    write_once(view / ".git", ("gitdir: " + str(gitdir) + "\n").encode())
    need(Path(git("rev-parse", "--show-toplevel", root=view).decode().strip()) == view
         and Path(git("rev-parse", "--absolute-git-dir", root=view).decode().strip()) == gitdir
         and git("rev-parse", "HEAD", root=view).decode().strip() == head, "VIEW_GIT_CONTEXT")
    need(git("rev-parse", "--verify", CANDIDATE + "^{tree}", root=view).decode().strip() == CANDIDATE_TREE
         and git("rev-parse", "--verify", PRODUCT + "^{tree}", root=view).decode().strip() == PRODUCT_TREE,
         "VIEW_TREE_PINS")
    # Check every canonical file again from the materialised private view.
    need(all(blob(read_private(view / rel, 2*1024**2)) == pin
             for rel, pin in (ACTIVATION, ACTIVE, *HELPERS)), "VIEW_FILE_PINS")
    home = launch_dir / "home"
    home.mkdir(mode=0o700)
    env = dict(ENV, HOME=str(home), WSL_DISTRO_NAME="Ubuntu-24.04")
    emit("INVOCATION_RESERVED", candidate=CANDIDATE, head=head)
    summaries = []
    invalid = False
    lines = 0
    with subprocess.Popen(["/usr/bin/python3", "-I", "-B", str(view / ACTIVE[0]), str(view)],
                          cwd=view, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        for line in proc.stdout:
            lines += 1
            if len(line) > 8192 or lines > 160:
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
                if SHA.fullmatch(str(item["receipt_sha256"])):
                    summaries.append(item)
                else:
                    invalid = True
            else:
                fields = {k: code(item[k]) for k in ("stage", "reason", "disposition") if k in item}
                if type(item.get("stderr_bytes")) is int:
                    fields["stderr_bytes"] = item["stderr_bytes"]
                emit(status, **fields)
        rc = proc.wait()
    emit("CONTROLLER_EXIT", exit_code=rc)
    if rc != 0 or invalid or len(summaries) != 1:
        # Only the worker's bounded structured STOP code, never private raw logs.
        for n in ROWS:
            for width, _ in PROFILES:
                log = base / "o1-baseline-20261203" / "logs" / f"r{n}_w{width}.out"
                if log.is_file():
                    try:
                        obj = json.loads(read_private(log, 8192))
                        if obj.get("status") == "STOP":
                            emit("PROFILE_STOP", rows=n, width=width, reason=code(obj.get("reason")), code=code(obj.get("code")))
                    except (ValueError, OSError, AttributeError):
                        pass
        write_once(launch_dir / "terminal.json", json.dumps({"status": "STOP", "exit_code": rc}).encode())
        raise ValueError("CONTROLLER_STOP_NO_REPLAY")
    projection = summarise(base, summaries[0])
    encoded = json.dumps(projection, sort_keys=True, separators=(",", ":")).encode()
    need(len(encoded) < 7600, "SUMMARY_BOUND")
    write_once(launch_dir / "terminal.json", encoded + b"\n")
    emit("BASELINE_PASS", **projection)


def main():
    need(len(sys.argv) == 3 and sys.argv[1] in ("preflight", "run"), "CLI_SCOPE")
    head = sys.argv[2]
    if sys.argv[1] == "preflight":
        missing, _, _, _ = preflight(head)
        emit("MISSING_SOURCE" if missing else "PREFLIGHT_PASS", missing=missing,
             syntax="ACTIVE_ONLY" if CANDIDATE in missing else "PASS",
             candidate=CANDIDATE, head=head)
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
