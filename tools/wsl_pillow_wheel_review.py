"""Held WSL pipeline review helpers. No CLI or authority to run a build."""
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import selectors
import signal
import stat
import subprocess
import time

GITLINK = ('wheels/multibuild', 'c893f305c6066b6d940e10d3333be8cb27fa3947')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def tree_entries(tree, count):
    """Allow the one pinned, unused wheel-CI gitlink; copy regular blobs only."""
    lines = tree.split(b'\0')
    need(lines[-1] == b'' and len(lines) - 1 == count, 'SOURCE_COUNT')
    seen, files, links = set(), [], []
    for line in lines[:-1]:
        meta, name = line.split(b'\t', 1)
        mode, kind, digest = meta.decode('ascii').split()
        name = name.decode('utf-8')
        p = PurePosixPath(name)
        need(name == p.as_posix() and not p.is_absolute() and name not in seen
             and not any(x in ('..', '.git') for x in p.parts)
             and re.fullmatch(r'[a-f0-9]{40}', digest), 'SOURCE_MEMBER')
        seen.add(name)
        if mode == '160000' and kind == 'commit':
            need((name, digest) == GITLINK, 'UNREVIEWED_GITLINK')
            links.append((name, digest))
            continue
        need(kind == 'blob' and mode in ('100644', '100755')
             and not p.is_relative_to(PurePosixPath(GITLINK[0])), 'SOURCE_MEMBER')
        files.append((name, mode, digest))
    need(links == [GITLINK], 'EXPECTED_GITLINK')
    return files


def runtime_root(base, private):
    """Archive payload may be 0755 inside its owner-private 0700 container."""
    parent = private(Path(base) / 'runtime-cp31118-20261124')
    root = parent / 'python'
    st = root.lstat()
    need(root.resolve() == root and stat.S_ISDIR(st.st_mode)
         and st.st_uid == os.getuid() and not st.st_mode & 0o022, 'RUNTIME_CUSTODY')
    exe = root / 'bin/python3.11'
    actual = exe.resolve(strict=True)
    st = actual.stat()
    need(actual.is_relative_to(root) and stat.S_ISREG(st.st_mode)
         and st.st_uid == os.getuid() and not st.st_mode & 0o022
         and st.st_mode & 0o100, 'RUNTIME_EXECUTABLE')
    return root


def bounded_command(argv, cwd, env, out, err, cap, end, budget):
    """Drain pipes under a strict combined log cap; do not cap build artifacts."""
    need(0 < cap <= 64 * 1024**2, 'LOG_CAP')
    proc = None
    total = 0
    try:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                start_new_session=True)
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout, selectors.EVENT_READ, out)
            sel.register(proc.stderr, selectors.EVENT_READ, err)
            while sel.get_map() or proc.poll() is None:
                budget()
                need(time.monotonic() < end, 'COMMAND_LIMIT')
                for key, _ in sel.select(.05):
                    chunk = os.read(key.fileobj.fileno(), min(65536, cap - total + 1))
                    if not chunk:
                        sel.unregister(key.fileobj)
                        continue
                    keep = min(len(chunk), cap - total)
                    key.data.write(chunk[:keep])
                    total += keep
                    need(total < cap, 'COMMAND_OUTPUT_LIMIT')
            code = proc.wait(timeout=max(.01, end - time.monotonic()))
            try:
                os.killpg(proc.pid, 0)
            except ProcessLookupError:
                pass
            else:
                raise ValueError('PROCESS_GROUP_REMAINS')
            need(code == 0, 'COMMAND_FAILED')
            return code
    except BaseException:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait(timeout=10)
        raise
    finally:
        if proc is not None:
            proc.stdout.close()
            proc.stderr.close()


if __name__ == '__main__':
    raise SystemExit('HELD_SOURCE_ONLY')
