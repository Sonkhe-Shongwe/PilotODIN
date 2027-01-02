"""PilotODIN WSL v2: stage exact public archives, never install or run them."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shutil
import stat
import sys
import time
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

ROOT = Path(__file__).resolve().parents[1]
PROFILE = 'linux-x64-cp311-source-test'
MANIFEST = 'qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json'
DECISION = 'qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json'
LOCK = 'backend/locks/linux-x64-cp311-source-test.txt'
PINS = {
    MANIFEST: 'ea4de3f3123bba0f952b76327a3ab8f3d6d8e206',
    DECISION: 'b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754',
    LOCK: '736a27560eccd492d817ccf26c56d3f0836c6ee4',
    'qa/c5_managed_dev/profile_operations.py': '2b5fcf1684527f40af2efeee686276e9063b0b2e',
    'qa/c5_managed_dev/python_stage.py': '98449dd6526613e0470be8f6651f106f0e958381',
    'qa/c5_managed_dev/validation_witnesses.py': '1b50dc2665f99e3f93c86b2b8581de36dfc8465f',
    'qa/c5_managed_dev/validation_coordinator.py': '88d49fc371ed28a09f274befd6bce64bab4e814a',
    'qa/c5_managed_dev/notice_policy.py': 'ad012e1b2fe5c1e10ede0385d9b1cf0e56bf01be',
    'qa/c5_managed_dev/functional_regression.py': '941d7043def9fa702a828fc9ac203139a7175f87',
    'qa/c5_managed_dev/final_witnesses.py': '5882a7779701c346ece9c5bea5f523567d7d64eb',
    'qa/c5_managed_dev/hybrid_controls.py': 'c067cf8c8d674e43ee298b98862e64b6b1cecc1a',
}
RUNTIME = {
    'filename': 'cpython-3.11.18+20261124-x86_64-unknown-linux-gnu-install_only.tar.gz',
    'bytes': 49288374,
    'sha256': 'ef0764e884b5e123692281b91bf388f8ebfd0afb41d6a212bb4f2779e51abf0e',
    'url': 'https://github.com/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.11.18%2B20261124-x86_64-unknown-linux-gnu-install_only.tar.gz',
}
OP = 'P4-WSL-BRIDGE-V2-STAGING-20261201'
TOTAL = 96633637
MAX_SECONDS = 1800


class Stop(RuntimeError):
    pass


def need(ok, code):
    if not ok:
        raise Stop(code)


def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def regular(path, size=None):
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and not path.is_symlink(), 'FILE_TYPE')
    need(st.st_uid == os.getuid() and not st.st_mode & 0o022, 'FILE_OWNERSHIP')
    if size is not None:
        need(st.st_size == size, 'FILE_SIZE')
    return st


def private_dir(path):
    if not os.path.lexists(path):
        path.mkdir(mode=0o700)
    st = path.lstat()
    need(stat.S_ISDIR(st.st_mode) and not path.is_symlink() and st.st_uid == os.getuid()
         and not st.st_mode & 0o077, 'PRIVATE_DIRECTORY')
    return path


def write_new(path, raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def checked_source(root, path, pin):
    p = root/path
    need(p.is_file() and not p.is_symlink() and p.stat().st_size <= 2*1024**2, 'SOURCE_FILE')
    raw = p.read_bytes().replace(b'\r\n', b'\n')
    need(blob(raw) == pin, 'SOURCE_PIN')
    return raw


def rows_for(plan, decision):
    profile, = [p for p in plan['profiles'] if p['id'] == PROFILE]
    need(profile['python'] == '3.11.18' and profile['architecture'] == 'x64' and profile['wheel_lock_blob'] == PINS[LOCK], 'PROFILE_PIN')
    reviewed = decision['profiles'][PROFILE]
    need(decision['manifest_blob'] == PINS[MANIFEST] and decision['redistribution'] == 'NOT_AUTHORISED', 'DECISION_PIN')
    pillow, = [w for w in profile['wheels'] if w['name'] == 'pillow']
    rows = [profile['pip'], *[w for w in profile['wheels'] if w is not pillow]]
    need(len(rows) == 49 and len({r['filename'] for r in rows}) == 49 and sum(r['bytes'] for r in rows) == TOTAL, 'ARCHIVE_BOUNDS')
    for row in rows:
        name = row['filename']
        need(re.fullmatch(r'[A-Za-z0-9_.+-]+\.whl', name) and 0 < row['bytes'] <= 36607512 and re.fullmatch(r'[a-f0-9]{64}',row['sha256']), 'ARCHIVE_PIN')
        need(urlsplit(row['url']).hostname == 'files.pythonhosted.org' and row['url'].startswith('https://files.pythonhosted.org/') and urlsplit(row['url']).path.endswith('/'+name), 'ARCHIVE_URL')
        d = reviewed['archives'][name]
        need(d['sha256'] == row['sha256'] and all(d[k] == 'REVIEWED' for k in ('use','security','licence_use')), 'ARCHIVE_HELD')
    return profile, reviewed, rows


class Redirect(HTTPRedirectHandler):
    def __init__(self, runtime):
        self.runtime = runtime
        self.count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        need(self.runtime and self.count == 0 and u.scheme == 'https' and u.hostname == 'release-assets.githubusercontent.com'
             and u.port in (None,443) and not u.username and not u.password and not u.fragment, 'REDIRECT_REFUSED')
        self.count += 1
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def verify_body(path, row):
    regular(path, row['bytes'])
    with path.open('rb') as f:
        need(hashlib.file_digest(f,'sha256').hexdigest() == row['sha256'], 'BODY_HASH')


def acquire(cache, attempts, row, deadline, runtime=False, opener_factory=build_opener):
    name = row['filename']
    need(Path(name).name == name and name not in ('.','..'), 'ARCHIVE_NAME')
    dest = cache/name
    if os.path.lexists(dest):
        verify_body(dest,row)
        return dest, False
    marker = attempts/(name+'.started')
    partial = cache/(name+'.partial')
    need(not os.path.lexists(marker) and not os.path.lexists(partial), 'TRANSFER_UNCERTAIN_NO_REPLAY')
    need(time.monotonic() < deadline, 'DEADLINE')
    write_new(marker,b'1\n')
    opener = opener_factory(ProxyHandler({}),Redirect(runtime))
    request = Request(row['url'],headers={'Accept-Encoding':'identity','User-Agent':'PilotODIN-WSL-staging/2'})
    limit = min(deadline,time.monotonic()+180)
    with opener.open(request,timeout=30) as response, partial.open('xb') as out:
        need(response.status == 200 and response.headers.get('Content-Encoding','identity') == 'identity', 'HTTP_RESPONSE')
        length = response.headers.get('Content-Length')
        need(length is None or length == str(row['bytes']), 'HTTP_LENGTH')
        remaining = row['bytes']
        while remaining:
            need(time.monotonic() < limit, 'TRANSFER_DEADLINE')
            data = response.read1(min(65536,remaining))
            need(data, 'BODY_SHORT')
            out.write(data)
            remaining -= len(data)
        need(time.monotonic() < limit and not response.read(1), 'BODY_EXCESS_OR_DEADLINE')
        out.flush()
        os.fsync(out.fileno())
    verify_body(partial,row)
    need(not os.path.lexists(dest), 'DESTINATION_EXISTS')
    os.rename(partial,dest)
    verify_body(dest,row)
    return dest, True


def main():
    need(len(sys.argv)==1 and sys.platform=='linux' and os.getuid()!=0 and platform.machine()=='x86_64', 'OWNER_WSL_X64_ONLY')
    need(os.environ.get('WSL_DISTRO_NAME')=='Ubuntu-24.04' and 'microsoft-standard-wsl2' in platform.release().lower(), 'WSL_DISTRO')
    release=Path('/etc/os-release').read_text()
    need(re.search(r'^ID=ubuntu$',release,re.M) and re.search(r'^VERSION_ID="24\.04"$',release,re.M), 'UBUNTU_NOBLE')
    os.umask(0o077)
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.is_absolute() and home.resolve()==home and home.is_dir() and not str(home).startswith('/mnt/'), 'LINUX_HOME')
    base=private_dir(home/'PilotODIN-DevBridge-v2')
    need(shutil.disk_usage(base).free >= 8*1024**3, 'DISK_FLOOR')
    lock=base/'stage.lock'
    if not os.path.lexists(lock):
        try: write_new(lock,b'1\n')
        except FileExistsError: pass
    regular(lock,2)
    with lock.open('rb') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        cache=private_dir(base/'archives')
        attempts=private_dir(base/'attempts')
        pinned=private_dir(base/'reviewed-inputs')
        for path,pin in PINS.items():
            raw=checked_source(ROOT,path,pin)
            dest=pinned/path
            for parent in reversed(dest.parent.relative_to(pinned).parents):
                if parent != Path('.'): private_dir(pinned/parent)
            if dest.parent!=pinned: private_dir(dest.parent)
            if os.path.lexists(dest):
                regular(dest,len(raw)); need(dest.read_bytes()==raw,'STAGED_SOURCE_DRIFT')
            else: write_new(dest,raw)
        for package in ('qa','qa/c5_managed_dev'):
            init=pinned/package/'__init__.py'
            if os.path.lexists(init):
                regular(init,0)
            else: write_new(init,b'')
        expected_files=set(PINS)|{'qa/__init__.py','qa/c5_managed_dev/__init__.py'}
        expected_dirs={str(parent) for name in expected_files for parent in Path(name).parents if parent!=Path('.')}
        for item in pinned.rglob('*'):
            rel=str(item.relative_to(pinned))
            need(rel in expected_files or rel in expected_dirs,'UNREVIEWED_VERIFIER_FILE')
            if rel in expected_dirs: private_dir(item)
            else: regular(item)
        # Import only exact copied standard-library verifier modules, never the hosted controller.
        sys.path.insert(0,str(pinned))
        from qa.c5_managed_dev import profile_operations as ops, python_stage as p
        need(Path(ops.__file__).resolve()==pinned/'qa/c5_managed_dev/profile_operations.py'
             and Path(p.__file__).resolve()==pinned/'qa/c5_managed_dev/python_stage.py','VERIFIER_ORIGIN')
        plan=json.loads((pinned/MANIFEST).read_bytes())
        decision=json.loads((pinned/DECISION).read_bytes())
        profile,reviewed,rows=rows_for(plan,decision)
        p.check_lock((pinned/LOCK).read_bytes(),profile)
        ops.require_stage_use(reviewed,rows)
        deadline=time.monotonic()+MAX_SECONDS
        for index,row in enumerate(rows,1):
            path,new=acquire(cache,attempts,row,deadline)
            ops.verify_staged_archive(path,row,reviewed['archives'][row['filename']])
            print('WSL WHEEL',index,'/49', 'VERIFIED' if new else 'REUSED_VERIFIED',flush=True)
        acquire(cache,attempts,RUNTIME,deadline,runtime=True)
        result={'operation':OP,'profile':PROFILE,'manifest':PINS[MANIFEST],'decision':PINS[DECISION],
                'wheels':[49,49],'wheel_bytes':TOTAL,'runtime_body':'SHA256_VERIFIED',
                'runtime_sha256':RUNTIME['sha256'],'runtime_provenance':'PENDING','pillow':'HELD_SOURCE_BUILD',
                'installation':'NOT_PERFORMED','acceptance_credit':0}
        raw=(json.dumps(result,sort_keys=True)+'\n').encode('ascii')
        summary=base/'staging-summary.json'
        if os.path.lexists(summary):
            regular(summary,len(raw)); need(summary.read_bytes()==raw,'SUMMARY_DRIFT')
        else: write_new(summary,raw)
        print('WSL STAGING COMPLETE',json.dumps(result,sort_keys=True),flush=True)


if __name__=='__main__':
    try:
        main()
    except (Stop,OSError,ValueError,KeyError,TypeError,KeyboardInterrupt) as exc:
        print('WSL STAGING STOPPED:',str(exc) if type(exc) is Stop else type(exc).__name__,file=sys.stderr,flush=True)
        raise SystemExit(1)
