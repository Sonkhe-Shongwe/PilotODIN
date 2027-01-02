"""Owner-local WSL v2 runtime-only installation; no downloads or packages."""
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import posixpath
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tarfile

OP = 'P4-WSL-BRIDGE-V2-RUNTIME-INSTALL-20261201'
NAME = 'cpython-3.11.18+20261124-x86_64-unknown-linux-gnu-install_only.tar.gz'
DIGEST = 'ef0764e884b5e123692281b91bf388f8ebfd0afb41d6a212bb4f2779e51abf0e'
SIZE = 49288374
MAX_MEMBERS = 100000
MAX_BYTES = 2 * 1024**3
NOTICE = re.compile(r'^(licen[cs]e|copying|notice|copyright)([._-].*)?$', re.I)


class Stop(RuntimeError):
    pass


def need(ok, code):
    if not ok:
        raise Stop(code)


def private_dir(p):
    st = p.lstat()
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and not st.st_mode & 0o077, 'PRIVATE_DIR')
    return p


def open_regular(p, size):
    f = os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb')
    try:
        st = os.fstat(f.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1 and not st.st_mode & 0o022 and st.st_size == size, 'FILE_IDENTITY')
        return f
    except BaseException:
        f.close()
        raise


def write_once(p, data):
    with p.open('x', encoding='utf-8') as f:
        f.write(json.dumps(data, sort_keys=True) + '\n')
        f.flush()
        os.fsync(f.fileno())


def valid_name(name):
    parts = name.split('/')
    return len(name) <= 4096 and parts[0] == 'python' and all(p not in ('', '.', '..') for p in parts) and '\\' not in name and not any(ord(c) < 32 for c in name)


def archive_plan(tar, dest):
    members = {}
    total = 0
    for m in tar:
        name = m.name
        need(valid_name(name) and name not in members and len(members) < MAX_MEMBERS, 'MEMBER_PATH_OR_COUNT')
        need(m.isdir() or m.isfile() or m.issym() or m.islnk(), 'MEMBER_TYPE')
        need(not m.issparse() and 0 <= m.size <= MAX_BYTES, 'MEMBER_SIZE')
        total += m.size
        need(total <= MAX_BYTES, 'EXPANDED_SIZE')
        tarfile.data_filter(m, str(dest))
        members[name] = m
    need(members, 'EMPTY_ARCHIVE')
    for name, m in members.items():
        for p in PurePosixPath(name).parents:
            if str(p) in members:
                need(members[str(p)].isdir(), 'NON_DIRECTORY_PARENT')
        if m.issym() or m.islnk():
            target = m.linkname
            need(target and not target.startswith('/') and '\\' not in target and not any(ord(c) < 32 for c in target), 'LINK_TARGET')
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), target) if m.issym() else target)
            need(valid_name(resolved) and resolved in members, 'LINK_ESCAPE_OR_MISSING')
            if m.islnk():
                need(members[resolved].isfile(), 'HARDLINK_TARGET')
    return list(members.values()), total


def notice_map(tar, members):
    out = {}
    for m in members:
        name = PurePosixPath(m.name).name
        if m.isfile() and NOTICE.match(name) and not name.endswith(('.py', '.pyc')):
            need(m.size <= 1048576 and len(out) < 200, 'NOTICE_BOUNDS')
            with tar.extractfile(m) as f:
                data = f.read(m.size + 1)
            need(len(data) == m.size, 'NOTICE_SIZE')
            out[m.name] = hashlib.sha256(data).hexdigest()
    return out


def verify_notices(dest, notices):
    for name, digest in notices.items():
        p = dest / name
        need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(dest), 'NOTICE_PATH')
        with p.open('rb') as f:
            need(hashlib.file_digest(f, 'sha256').hexdigest() == digest, 'NOTICE_CHANGED')


def smoke(exe, base, expected_prefix, expected_base, isolated_venv=False):
    code = '''import sys, platform, ssl, sqlite3, bz2, lzma, zlib, ctypes, sysconfig, json
print(json.dumps(dict(version=list(sys.version_info[:3]), machine=platform.machine(), prefix=sys.prefix, base_prefix=sys.base_prefix, executable=sys.executable, soabi=sysconfig.get_config_var('SOABI'))))'''
    flags = ['-I', '-B'] if isolated_venv else ['-I', '-S', '-B']
    result = subprocess.run([str(exe), *flags, '-c', code], cwd=base, env={'HOME': str(base), 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'}, capture_output=True, text=True, timeout=90, check=True)
    data = json.loads(result.stdout)
    need(data['version'] == [3, 11, 18] and data['machine'] == 'x86_64' and data['soabi'] == 'cpython-311-x86_64-linux-gnu', 'RUNTIME_PROFILE')
    need(Path(data['prefix']).resolve() == expected_prefix.resolve() and Path(data['base_prefix']).resolve() == expected_base.resolve() and Path(data['executable']).resolve().is_relative_to(expected_base.resolve()), 'RUNTIME_ORIGIN')
    return {'version': data['version'], 'machine': data['machine'], 'soabi': data['soabi']}


def main():
    need(len(sys.argv) == 1 and sys.platform == 'linux' and os.getuid() != 0 and platform.machine() == 'x86_64', 'OWNER_WSL_X64_ONLY')
    need(os.environ.get('WSL_DISTRO_NAME') == 'Ubuntu-24.04' and 'microsoft-standard-wsl2' in platform.release().lower(), 'WSL_DISTRO')
    release = Path('/etc/os-release').read_text()
    need(re.search(r'^ID=ubuntu$', release, re.M) and re.search(r'^VERSION_ID="24\.04"$', release, re.M), 'UBUNTU_NOBLE')
    need(sys.version_info[:2] == (3, 12), 'SYSTEM_STAGING_PYTHON')
    os.umask(0o077)
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.is_absolute() and home.resolve() == home and not str(home).startswith('/mnt/'), 'LINUX_HOME')
    base = private_dir(home / 'PilotODIN-DevBridge-v2')
    cache = private_dir(base / 'archives')
    attempts = private_dir(base / 'attempts')
    need(shutil.disk_usage(base).free >= 8 * 1024**3, 'DISK_FLOOR')
    dest = base / 'runtime-cp31118-20261124'
    marker = attempts / (OP + '.started.json')
    receipt = attempts / (OP + '.result.json')
    with open_regular(base / 'stage.lock', 2) as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(not any(os.path.lexists(p) for p in (dest, marker, receipt)), 'EXISTING_OR_UNCERTAIN_INSTALL_NO_REPLAY')
        with open_regular(cache / NAME, SIZE) as source:
            need(hashlib.file_digest(source, 'sha256').hexdigest() == DIGEST, 'ARCHIVE_HASH')
            source.seek(0)
            with tarfile.open(fileobj=source, mode='r:gz') as tar:
                members, total = archive_plan(tar, dest)
                notices = notice_map(tar, members)
                need(len(notices) == 59 and len(set(notices.values())) == 29, 'NOTICE_INVENTORY')
                write_once(marker, {'operation': OP, 'archive_sha256': DIGEST})
                dest.mkdir(mode=0o700)
                tar.extractall(dest, members=members, filter='data')
        verify_notices(dest, notices)
        runtime = dest / 'python'
        exe = runtime / 'bin/python3.11'
        need(exe.is_file() and exe.resolve().is_relative_to(runtime.resolve()), 'EXECUTABLE_PATH')
        result = smoke(exe, base, runtime, runtime)
        venv = dest / 'venv'
        need(not os.path.lexists(venv), 'VENV_EXISTS')
        subprocess.run([str(exe), '-I', '-S', '-B', '-m', 'venv', '--without-pip', str(venv)], cwd=base, env={'HOME': str(base), 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'}, capture_output=True, timeout=120, check=True)
        smoke(venv / 'bin/python', base, venv, runtime, isolated_venv=True)
        verify_notices(dest, notices)
        record = {'operation': OP, 'status': 'PASS', 'archive_sha256': DIGEST, 'members': len(members), 'expanded_bytes': total, 'notice_paths': len(notices), 'unique_notices': len(set(notices.values())), 'runtime': result, 'empty_venv': 'PASS', 'application_packages': 'NOT_INSTALLED', 'pillow': 'HELD', 'acceptance_credit': 0}
        write_once(receipt, record)
        print(json.dumps(record, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        # No paths, stdout/stderr, environment or credentials in public receipt.
        print(json.dumps({'operation': OP, 'status': 'STOP', 'reason': str(exc) if isinstance(exc, Stop) else type(exc).__name__, 'acceptance_credit': 0}))
        sys.exit(1)
