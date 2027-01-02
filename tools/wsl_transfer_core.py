"""Bounded per-package recovery, no dynamic commands or package installation."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import subprocess
import time

TRANSIENT = {6, 7, 18, 28, 52, 55, 56}


class Refusal(RuntimeError):
    pass


def require(ok, reason):
    if not ok:
        raise Refusal(reason)


def plain(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1
            and not st.st_mode & 0o022, "FILE_IDENTITY")
    return st


def matches(path, row):
    if not os.path.lexists(path):
        return False
    if plain(path).st_size != row["bytes"]:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == row["sha256"]


def write_once(path, record):
    with path.open("x", encoding="utf-8") as f:
        json.dump(record, f, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    sync_dir(path.parent)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def curl_transfer(url, part, size, seconds):
    def limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
    with part.open("xb") as out:
        p = subprocess.run(["/usr/bin/curl", "--disable", "--silent", "--show-error", "--fail",
                            "--proto", "=https", "--noproxy", "*", "--max-redirs", "0", "--retry", "0",
                            "--connect-timeout", "15", "--max-time", str(seconds), "--max-filesize", str(size),
                            "--header", "Accept-Encoding: identity", "--output", "-", "--url", url],
                           stdout=out, stderr=subprocess.DEVNULL,
                           env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, timeout=seconds+5, preexec_fn=limit)
        out.flush()
        os.fsync(out.fileno())
    return p.returncode


def recover(row, dest, journal, deadline, transfer=curl_transfer):
    name = row["package"]
    require(re.fullmatch(r"[a-z0-9][a-z0-9+.-]*", name), "PACKAGE_NAME")
    require(re.fullmatch(r"pool/(main|universe)/[A-Za-z0-9+._~%/-]+\.deb", row["filename"])
            and all(x not in ("", ".", "..") for x in row["filename"].split("/")), "PACKAGE_PATH")
    require(dest.name == row["filename"].rsplit("/", 1)[1], "DESTINATION_NAME")
    require(type(row["bytes"]) is int and 0 < row["bytes"] <= 32*1024**2
            and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]), "PACKAGE_IDENTITY")
    if os.path.lexists(dest):
        require(matches(dest, row), "EXISTING_BODY_MISMATCH")
        return "REUSED"
    for attempt in (1, 2):
        stem = journal / (name + "." + str(attempt))
        start = stem.with_suffix(stem.suffix + ".start.json")
        result = stem.with_suffix(stem.suffix + ".result.json")
        part = stem.with_suffix(stem.suffix + ".partial")
        if os.path.lexists(start):
            plain(start)
            require(json.loads(start.read_text()) == {"package": name, "attempt": attempt, "sha256": row["sha256"]}, "START_CONFLICT")
            if os.path.lexists(part) and matches(part, row):
                if os.path.lexists(result):
                    plain(result)
                    require(json.loads(result.read_text()) == {"code": 0, "bytes": row["bytes"]}, "RESULT_CONFLICT")
                else:
                    raise Refusal("UNKNOWN_TRANSFER_NO_REPLAY")
                os.link(part, dest)
                sync_dir(dest.parent)
                part.unlink()
                sync_dir(part.parent)
                return "RECOVERED"
            require(os.path.lexists(result) and os.path.lexists(part), "UNKNOWN_TRANSFER_NO_REPLAY")
            plain(result)
            record = json.loads(result.read_text())
            require(record == {"code": record.get("code"), "bytes": plain(part).st_size}
                    and type(record["code"]) is int and record["code"] in TRANSIENT
                    and record["bytes"] < row["bytes"], "PRIOR_TRANSFER_NOT_RETRYABLE")
            continue
        require(not os.path.lexists(result) and not os.path.lexists(part), "JOURNAL_CONFLICT")
        seconds = min(180, int(deadline-time.monotonic())-5)
        require(seconds > 0, "DEADLINE")
        write_once(start, {"package": name, "attempt": attempt, "sha256": row["sha256"]})
        code = transfer("https://archive.ubuntu.com/ubuntu/" + row["filename"], part, row["bytes"], seconds)
        size = plain(part).st_size
        write_once(result, {"code": code, "bytes": size})
        if code == 0:
            require(matches(part, row), "BODY_INTEGRITY")
            os.link(part, dest)
            sync_dir(dest.parent)
            part.unlink()
            sync_dir(part.parent)
            return "DOWNLOADED"
        require(code in TRANSIENT and size < row["bytes"], "TRANSFER_NOT_RETRYABLE")
    raise Refusal("RETRY_EXHAUSTED")
