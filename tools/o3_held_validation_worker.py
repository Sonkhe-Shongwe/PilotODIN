"""Held O3 validation receipt worker. No standalone execution authority."""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import socket
import sys
from unittest.mock import patch

OP = "P4-O3-VALIDATION-20261203"
CANDIDATE = "cc7cd542cfbcf78a0754349ed97047cd3b76f84d"
TREE = "44118445b64508b34f96fba06ea65b7bc10f0bb7"
SELECTOR = ("docs/P4_O3_VALIDATION_SELECTORS_2026-12-03.json", "886397d664b4f90a30e737d357d73ea5bb5386f1")
GROUPS = {"grouped_missingness_parity": 9, "verified_analytics": 6, "persistent_analytics": 32}
SUBTESTS = {"grouped_missingness_parity": 16, "verified_analytics": 9, "persistent_analytics": 24}


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def private_read(path, limit):
    need(path.resolve() == path and path.is_file() and path.stat().st_size <= limit, "RECEIPT_PATH")
    raw = path.read_bytes()
    need(len(raw) <= limit, "RECEIPT_BOUND")
    return raw


def write_once(path, value):
    with path.open("x", encoding="ascii") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def refused(*args, **kwargs):
    raise RuntimeError("NETWORK_REFUSED")


def guarded(original):
    def call(sock, *args, **kwargs):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            refused()
        return original(sock, *args, **kwargs)
    return call


def execute(view, source, work, group, mode):
    need(os.getuid() == 1000 and sys.version_info[:3] == (3, 11, 18)
         and sys.platform == "linux" and group in GROUPS and mode in ("collection", "execution"), "WORKER_SCOPE")
    base = Path(pwd.getpwuid(os.getuid()).pw_dir) / "PilotODIN-DevBridge-v2"
    root = base / "o3-validation-20261203"
    need(source == root / "candidate" and work == root / (group + "_" + mode)
         and Path(__file__).resolve() == view / "tools/o3_held_validation_worker.py"
         and source.resolve() == source and work.resolve() == work and view.resolve() == view, "WORKER_PATH")
    reservation = json.loads(private_read(root / "reserved.json", 4096))
    need(reservation == {"operation": OP, "candidate": CANDIDATE, "tree": TREE}, "RESERVATION")
    home = work / "home"
    tmp = work / "tmp"
    need(home.is_dir() and tmp.is_dir()
         and os.environ.get("HOME") == os.environ.get("PILOTODIN_HOME") == str(home)
         and os.environ.get("TMPDIR") == str(tmp)
         and os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") == "1"
         and "PYTEST_ADDOPTS" not in os.environ and "PYTEST_PLUGINS" not in os.environ, "ISOLATION")
    need(not (work / "result.json").exists(), "NO_REPLAY")
    raw = private_read(view / SELECTOR[0], 65536)
    need(blob(raw) == SELECTOR[1], "SELECTOR_PIN")
    manifest = json.loads(raw)
    need(manifest["operation"] == OP and manifest["candidate"] == CANDIDATE
         and manifest["tree"] == TREE and manifest["counts"] == GROUPS, "SELECTOR_SCOPE")
    files = manifest["groups"][group]
    expected = {}
    for rel in files:
        row = manifest["modules"][rel]
        need(blob(private_read(source / rel, 2*1024**2)) == row["blob"], "TEST_SOURCE_PIN")
        expected.update(row["nodes"])
    need(sum(expected.values()) == GROUPS[group] and all(v == 1 for v in expected.values()), "EXPECTED_COUNT")

    import pytest
    from _pytest.subtests import SubtestReport
    need(pytest.__version__ == "9.2.0", "PYTEST_VERSION")

    class Receipt:
        def __init__(self):
            self.collected = []
            self.collection_ok = False
            self.errors = []
            self.phases = defaultdict(list)
            self.subtests = Counter()

        def fail(self, code, node=None):
            base = node.split("[", 1)[0] if isinstance(node, str) else None
            if len(self.errors) < 8:
                self.errors.append({"code": code, "node": base if base in expected else None})

        def pytest_collectreport(self, report):
            if report.outcome != "passed":
                self.fail("COLLECTION_REPORT")

        def pytest_deselected(self, items):
            if items:
                self.fail("DESELECTION")

        def pytest_internalerror(self, excrepr, excinfo):
            self.fail("PYTEST_INTERNAL")

        def pytest_collection_finish(self, session):
            self.collected = [item.nodeid for item in session.items]
            actual = Counter(n.split("[", 1)[0] for n in self.collected)
            if (actual != Counter(expected) or len(set(self.collected)) != GROUPS[group]
                    or len(self.collected) != GROUPS[group] or self.errors
                    or any(item.path.resolve() != source / item.nodeid.split("::", 1)[0]
                           for item in session.items)):
                self.fail("COLLECTION_SCOPE")
                pytest.exit("O3_COLLECTION_SCOPE", returncode=1)
            self.collection_ok = True

        def pytest_runtest_logreport(self, report):
            if (report.nodeid not in self.collected or report.outcome != "passed"
                    or hasattr(report, "wasxfail")):
                self.fail("TEST_REFUSED", report.nodeid)
            if isinstance(report, SubtestReport):
                if report.when != "call":
                    self.fail("SUBTEST_PHASE", report.nodeid)
                self.subtests[report.nodeid] += 1
            else:
                self.phases[report.nodeid].append((report.when, report.outcome))

    receipt = Receipt()
    sys.path.insert(0, str(source))
    os.chdir(source)
    args = ["-c", "/dev/null", "--rootdir", str(source), "--confcutdir", str(source),
            "--basetemp", str(tmp / "pytest"), "-p", "no:cacheprovider", "--strict-markers",
            "--strict-config", "-q", "-x"]
    if mode == "collection":
        args.append("--collect-only")
    with ExitStack() as stack:
        for name in ("connect", "connect_ex", "bind", "send", "sendall", "sendto", "sendmsg"):
            if hasattr(socket.socket, name):
                stack.enter_context(patch.object(socket.socket, name, guarded(getattr(socket.socket, name))))
        for name in ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr", "getnameinfo"):
            stack.enter_context(patch.object(socket, name, refused))
        rc = int(pytest.main(args + sorted(expected), plugins=[receipt]))
    expected_phases = [("setup", "passed"), ("call", "passed"), ("teardown", "passed")]
    phases_ok = (not receipt.phases and not receipt.subtests) if mode == "collection" else (
        set(receipt.phases) == set(receipt.collected)
        and all(p == expected_phases for p in receipt.phases.values())
        and set(receipt.subtests) <= set(receipt.collected)
        and sum(receipt.subtests.values()) == SUBTESTS[group])
    passed = rc == 0 and receipt.collection_ok and not receipt.errors and phases_ok
    result = {"operation": OP, "candidate": CANDIDATE, "group": group, "mode": mode,
              "status": "PASS" if passed else "STOP", "pytest_exit": rc,
              "collected": len(receipt.collected), "collection_sha256": digest(sorted(receipt.collected)),
              "passed": sum(p == expected_phases for p in receipt.phases.values()),
              "subtests": sum(receipt.subtests.values()), "errors": receipt.errors,
              "phase_coverage": phases_ok}
    write_once(work / "result.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
    need(passed, "VALIDATION_STOP")


if __name__ == "__main__":
    try:
        need(len(sys.argv) == 6, "WORKER_ARGUMENTS")
        execute(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5])
    except BaseException as exc:
        reason = str(exc)
        print(json.dumps({"operation": OP, "status": "STOP",
                          "reason": reason if re.fullmatch(r"[A-Z0-9_]{1,80}", reason)
                          else type(exc).__name__}, sort_keys=True), flush=True)
        raise SystemExit(1)
