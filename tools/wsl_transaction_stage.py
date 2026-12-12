"""Inactive transaction preparation helpers; no package installation or sudo."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat


def require(ok, code):
    if not ok:
        raise ValueError(code)


def verify_rows(rows):
    require(len(rows) == 60 and len({r['package'] for r in rows}) == 60
            and sum(r['bytes'] for r in rows) == 91443642, 'PLAN_TOTAL')
    require({r['package']: (r['previous'], r['version']) for r in rows if r['previous']} ==
            {n: ('2.39-0ubuntu8.8', '2.39-0ubuntu8.12') for n in ('libc6','libc-bin','locales')}, 'PLAN_UPGRADES')
    names = []
    for r in rows:
        n = r['filename'].rsplit('/', 1)[-1]
        require(re.fullmatch(r'[A-Za-z0-9+._~%-]+\.deb', n) and re.fullmatch(r'[0-9a-f]{64}', r['sha256'])
                and type(r['bytes']) is int and 0 < r['bytes'] <= 32*1024**2, 'PLAN_BODY')
        names.append(n)
    require(len(set(names)) == 60, 'PLAN_DUPLICATE')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def copy_verified(source, target, row, source_uid):
    """Copy from already reviewed cache to protected, exclusively created destination."""
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as inp:
        st = os.fstat(inp.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid == source_uid and st.st_nlink == 1
                and not st.st_mode & 0o022 and st.st_size == row['bytes'], 'SOURCE_IDENTITY')
        with target.open('xb') as out:
            os.fchmod(out.fileno(), 0o644)
            h = hashlib.sha256()
            remaining = row['bytes']
            while remaining:
                chunk = inp.read(min(65536, remaining))
                require(bool(chunk), 'SOURCE_SHORT')
                out.write(chunk)
                h.update(chunk)
                remaining -= len(chunk)
            require(not inp.read(1) and h.hexdigest() == row['sha256'], 'SOURCE_HASH')
            out.flush()
            os.fsync(out.fileno())
    require(digest(target) == row['sha256'], 'COPY_HASH')


def verified_paths(folder, rows, owner):
    root = folder.lstat()
    require(stat.S_ISDIR(root.st_mode) and root.st_uid == owner and not root.st_mode & 0o022, 'STAGE_DIR')
    wanted = {r['filename'].rsplit('/',1)[-1]:r for r in rows}
    require(set(p.name for p in folder.iterdir()) == set(wanted), 'STAGE_SET')
    result = []
    for name, row in sorted(wanted.items()):
        p = folder / name
        st = p.lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_uid == owner and st.st_nlink == 1
                and not st.st_mode & 0o022 and st.st_size == row['bytes'], 'STAGE_FILE')
        require(digest(p) == row['sha256'], 'STAGE_HASH')
        result.append(str(p))
    return result


def check_preinstall(raw, paths):
    """APT Pre-Install-Pkgs protocol v1: exactly the approved archive paths."""
    lines = raw.splitlines()
    require(len(lines) == len(paths) and len(set(lines)) == len(lines)
            and set(lines) == set(paths), 'PREINSTALL_SET')
    return len(lines)


def check_notice_binding(raw, approved_digest, rows):
    """Require future reviewed receipt's exact bytes and all package identities."""
    require(re.fullmatch(r'[0-9a-f]{64}', approved_digest) and len(raw) <= 2*1024**2
            and hashlib.sha256(raw).hexdigest() == approved_digest, 'NOTICE_BINDING')
    v = json.loads(raw)
    require(v['status'] == 'PASS_PRIVATE_INTERNAL_DEVELOPMENT_ONLY', 'NOTICE_DISPOSITION')
    expected = {r['package']:r['sha256'] for r in rows}
    require(v['package_hashes'] == expected, 'NOTICE_PACKAGE_SET')
    return True
