"""Held bounded fallback-preflight comparison worker, generated data only."""
from __future__ import annotations
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import pwd
import socket
import sys
import time

OP = "P4-O3-AB-20261203"
ARMS = {"A": ["cfdeb69fb1b29cad2e543deb03a7e4a086b808ad", "5576a022f69ba3ffe3993a80fcc197401270587d"],
        "B": ["cc7cd542cfbcf78a0754349ed97047cd3b76f84d", "44118445b64508b34f96fba06ea65b7bc10f0bb7"]}
VARIANTS = ("quoted", "crlf", "cp1252")


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def execute(source, work):
    base = Path(pwd.getpwuid(os.getuid()).pw_dir) / "PilotODIN-DevBridge-v2"
    root = base / "o3-ab-20261203"
    view = base / "o3-ab-launch-20261203" / "source-view"
    arm = source.name
    need(os.getuid() == 1000 and sys.platform == "linux" and sys.version_info[:3] == (3, 11, 18)
         and arm in ARMS and source == root / arm and work == root / (arm + "_fallback")
         and source.resolve() == source and work.resolve() == work
         and Path(__file__).resolve() == view / "tools/o3_ab_held_fallback.py", "FALLBACK_SCOPE")
    need(json.loads((root / "reserved.json").read_bytes()) == {"operation": OP, "arms": ARMS}, "RESERVATION")
    need(os.environ["HOME"] == os.environ["PILOTODIN_HOME"] == str(work / "home")
         and os.environ["TMPDIR"] == str(work / "tmp") and not (work / "result.json").exists(), "FALLBACK_HOME")
    # Dedicated child only: refuse IP traffic and DNS before product imports.
    def refused(*args, **kwargs):
        raise RuntimeError("NETWORK_REFUSED")
    def guarded(original):
        def call(sock, *args, **kwargs):
            if sock.family in (socket.AF_INET, socket.AF_INET6):
                refused()
            return original(sock, *args, **kwargs)
        return call
    for name in ("connect", "connect_ex", "bind", "send", "sendall", "sendto", "sendmsg"):
        if hasattr(socket.socket, name):
            setattr(socket.socket, name, guarded(getattr(socket.socket, name)))
    for name in ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr", "getnameinfo"):
        setattr(socket, name, refused)
    sys.path.insert(0, str(source))
    from backend import import_preflight as pf
    from backend.resource_admission import FLOORS, Operation
    need(Path(pf.__file__).resolve() == source / "backend/import_preflight.py", "IMPORT_ORIGIN")
    def memory():
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
        raise RuntimeError("MEMORY_OBSERVATION")
    rows = []
    for variant in VARIANTS:
        buf = io.StringIO(newline="")
        writer = csv.writer(buf, lineterminator="\r\n" if variant == "crlf" else "\n")
        writer.writerow(["RecordCode", "Notes"] + [f"Measure{i:02d}" for i in range(48)])
        for i in range(10000):
            note = "with,comma" if variant == "quoted" else ("caf\u00e9" if variant == "cp1252" else "plain")
            writer.writerow([f"R{i:06d}", note] + [str((i+j)%9+1) for j in range(48)])
        raw = buf.getvalue().encode("cp1252" if variant == "cp1252" else "ascii")
        need(len(raw) <= 40*1024**2 and len(raw) > 0, "FALLBACK_BYTES")
        need((variant == "quoted" and b'"' in raw) or (variant == "crlf" and b"\r" in raw)
             or (variant == "cp1252" and not raw.isascii()), "FALLBACK_VARIANT")
        # Qualification only: same public guarded preflight in each arm.
        # No extra probe calls or private parser patching; correctness already
        # separately checked by existing preflight evidence; unchanged control only. All 36 calls must pass.
        before = hashlib.sha256(raw).hexdigest()
        samples = []
        limit = csv.field_size_limit()
        for i in range(6):
            need(memory() >= FLOORS[Operation.DATA], "RESOURCE_FLOOR")
            start = time.perf_counter_ns()
            pf.preflight_dataset(raw, ".csv")
            elapsed = time.perf_counter_ns() - start
            need(csv.field_size_limit() == limit and elapsed > 0, "FALLBACK_STATE")
            samples.append(elapsed)
        need(hashlib.sha256(raw).hexdigest() == before, "FALLBACK_IMMUTABLE")
        rows.append({"variant": variant, "fixture_sha256": before, "fixture_bytes": len(raw),
                     "rows": 10000, "width": 50, "elapsed_ns": samples})
    result = {"operation": OP, "arm": arm, "commit": ARMS[arm][0], "status": "PASS", "variants": rows}
    path = work / "result.json"
    with path.open("x", encoding="ascii") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"status": "PASS", "receipt_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}), flush=True)


if __name__ == "__main__":
    try:
        need(len(sys.argv) == 3, "FALLBACK_ARGUMENTS")
        execute(Path(sys.argv[1]), Path(sys.argv[2]))
    except BaseException as exc:
        print(json.dumps({"status": "STOP", "reason": type(exc).__name__}), flush=True)
        raise SystemExit(1)
