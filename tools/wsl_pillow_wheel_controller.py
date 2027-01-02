"""Held WSL wheel controller helpers. No entry point or execution grant."""
import copy
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import time


def need(ok, code):
    if not ok:
        raise ValueError(code)


def private(path):
    p = Path(path)
    s = p.lstat()
    need(p.is_absolute() and p.resolve() == p and stat.S_ISDIR(s.st_mode)
         and s.st_uid == os.getuid() and not s.st_mode & 0o077, "PRIVATE_SCOPE")
    return p


def write_once(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def materialize(prefix, scratch, prep):
    """Copy exact planned include/lib files into fresh private scratch."""
    prefix, scratch = Path(prefix), private(scratch)
    need(not scratch.is_relative_to(prefix) and not prefix.is_relative_to(scratch),
         "PROJECTION_OVERLAP")
    target = scratch / "native"
    need(not os.path.lexists(target), "PROJECTION_EXISTS")
    rows = prep.native_projection_plan(prefix)
    target.mkdir(mode=0o700)
    for name in ("include", "lib"):
        (target / name).mkdir(mode=0o700)
    for rel, kind, value in rows:
        src, dst = prefix / rel, target / rel
        dst.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        need(src.parent.resolve().is_relative_to(prefix) and
             dst.parent.resolve().is_relative_to(target), "PROJECTION_ESCAPE")
        if kind == "link":
            need(src.is_symlink() and os.readlink(src) == value, "LINK_DRIFT")
            dst.symlink_to(value)
            continue
        need(kind == "file", "PROJECTION_KIND")
        fd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as inp, dst.open("xb") as out:
            st = os.fstat(inp.fileno())
            need(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid()
                 and not st.st_mode & 0o022, "FILE_CUSTODY")
            h = hashlib.sha256()
            size = 0
            while True:
                chunk = inp.read(65536)
                if not chunk:
                    break
                size += len(chunk)
                need(size <= st.st_size <= 1024**3, "FILE_SIZE")
                h.update(chunk)
                out.write(chunk)
            end = os.fstat(inp.fileno())
            now = src.lstat()
            need(size == st.st_size and h.hexdigest() == value and
                 (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) ==
                 (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns) and
                 (now.st_dev, now.st_ino) == (st.st_dev, st.st_ino), "FILE_DRIFT")
            out.flush()
            os.fsync(out.fileno())
        dst.chmod(0o700 if st.st_mode & 0o111 else 0o600)
    need(prep.native_projection_plan(target) == rows, "PROJECTED_IDENTITY")
    need(prep.native_projection_plan(prefix) == rows, "ORIGINAL_IDENTITY")
    write_once(scratch / "projection.json", json.dumps(rows).encode())
    return target


class JournalRunner:
    """One-use command labels, durable intent/exit, capped file output.

    Caller supplies exact reviewed command tuples; no CLI or arbitrary-input
    adapter is exposed. This is process control, not a network sandbox.
    """
    def __init__(self, scratch, commands, seconds=3240, log_cap=64*1024**2):
        self.scratch = private(scratch)
        self.commands = dict(commands)
        need(0 < seconds <= 3240 and 0 < log_cap <= 64*1024**2, "RUN_BOUNDS")
        self.deadline = time.monotonic() + seconds
        self.log_cap = log_cap
        self.logs = self.scratch / "command-journal"
        self.logs.mkdir(mode=0o700)

    def run(self, label, argv, cwd, env, seconds):
        need(label in self.commands and tuple(map(str, argv)) == self.commands[label]
             and label.isascii() and label.isidentifier(), "COMMAND_BINDING")
        cwd = private(cwd)
        need(cwd.is_relative_to(self.scratch), "COMMAND_CWD")
        budget = min(seconds, self.deadline - time.monotonic())
        need(budget > 0, "COMMAND_DEADLINE")
        issued = self.logs / (label + ".issued.json")
        write_once(issued, json.dumps({"label": label, "seconds": budget}).encode())
        def cap():
            resource.setrlimit(resource.RLIMIT_FSIZE, (self.log_cap, self.log_cap))
        start = time.monotonic()
        timed_out = False
        with (self.logs / (label + ".log")).open("xb") as log:
            process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True, preexec_fn=cap)
            try:
                code = process.wait(timeout=budget)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait()
            finally:
                log.flush()
                os.fsync(log.fileno())
        write_once(self.logs / (label + ".exit.json"), json.dumps({
            "exit": code, "timeout": timed_out,
            "elapsed_seconds": round(time.monotonic() - start, 3)}).encode())
        need(not timed_out and code == 0 and
             (self.logs / (label + ".log")).stat().st_size < self.log_cap,
             "COMMAND_FAILED_OR_CAPPED")
        return code


def bind_wheel(wheel, receipt, original_lock, profile, reviewed, prep, operations, python_stage):
    """Invoke original archive/lock predicates for a single Pillow substitution."""
    profile, reviewed = copy.deepcopy(profile), copy.deepcopy(reviewed)
    python_stage.check_lock(original_lock, profile)
    old, = [row for row in profile["wheels"] if row["name"] == "pillow"]
    need(old["sha256"] == prep.OLD_WHEEL_SHA and old["version"] == "13.1.0.dev0",
         "ORIGINAL_PILLOW")
    decision = reviewed["archives"].pop(old["filename"])
    need(Path(wheel).name == receipt["filename"], "WHEEL_RECEIPT")
    old.update(filename=receipt["filename"], bytes=receipt["bytes"],
               sha256=receipt["sha256"], metadata_sha256=receipt["metadata_sha256"],
               url=Path(wheel).resolve().as_uri(), transport="PILLOW_SAME_JOB_SOURCE_BUILD")
    decision.update(sha256=old["sha256"], expected_primary_notice_sha256=receipt["notice_sha256"],
                    scope="Private isolated source-built Pillow development only; no redistribution.",
                    evidence=[prep.PILLOW_COMMIT, prep.REGISTRY_COMMIT])
    reviewed["archives"][old["filename"]] = decision
    operations.verify_staged_archive(wheel, old, decision)
    lock = prep.substitute_lock(original_lock, old["sha256"])
    profile["wheel_lock_blob"] = prep.blob(lock)
    python_stage.check_lock(lock, profile)
    return lock, profile, reviewed


if __name__ == "__main__":
    raise SystemExit("HELD_SOURCE_ONLY: no execution authority or activation")
