"""Repeatable synthetic PilotODIN QA. No installation, service launch or product data."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import time

BASELINE = '65b1893a920e9e4dd4db4bfea82aaa073606f326'
CONTROL = Path(__file__).resolve().parents[1]
ORIGINS = {'https://github.com/sonkhe-shongwe/pilotodin',
           'git@github.com:sonkhe-shongwe/pilotodin',
           'ssh://git@github.com/sonkhe-shongwe/pilotodin'}
SUITES = {
    'quick': ('tests/test_p2_report_count_semantics.py',),
    'reports': ('@saved-chart', 'tests/test_p2_report_count_semantics.py'),
    'network': ('tests/test_ni_local_only.py',),
}


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def plain(path, directory=True):
    require(path.is_absolute(), 'Absolute sandbox path required')
    for p in reversed((path, *path.parents)):
        s = p.lstat()
        require(not stat.S_ISLNK(s.st_mode) and not getattr(s, 'st_file_attributes', 0) & 0x400,
                'Redirected path refused')
        require(stat.S_ISDIR(s.st_mode) if p != path or directory else
                stat.S_ISREG(s.st_mode) and s.st_nlink == 1, 'Unsafe file identity')
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True,
                            timeout=60, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0',
                                             'GIT_OPTIONAL_LOCKS': '0'})
    require(result.returncode == 0, 'Git ' + args[0] + ' failed; preserve existing work')
    return result.stdout


def line(root, *args):
    return git(root, *args).decode('utf-8').strip()


def common(root):
    return Path(line(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')).resolve()


def sandbox_root():
    require(os.name == 'nt', 'Initial sandbox uses retained Windows Python; no WSL setup yet')
    base = plain(Path(os.environ['LOCALAPPDATA']))
    return base / 'PilotODIN-Engineering-QA'


def controller_check():
    require(Path(line(CONTROL, 'rev-parse', '--show-toplevel')).resolve() == CONTROL,
            'Run from the PilotODIN controller checkout')
    require(line(CONTROL, 'remote', 'get-url', 'origin').lower().removesuffix('.git') in ORIGINS,
            'Unexpected repository origin')


def read_json(path):
    return json.loads(plain(path, False).read_text(encoding='utf-8'))


def write_json(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')


def source_check(root):
    plain(root)
    info = read_json(root / 'environment.json')
    require(info == {'schema': 1, 'baseline': BASELINE, 'git_common': str(common(CONTROL))},
            'Sandbox registration mismatch')
    source = plain(root / 'source')
    require(Path(line(source, 'rev-parse', '--show-toplevel')).resolve() == source.resolve()
            and common(source) == common(CONTROL), 'Wrong sandbox checkout')
    git(source, 'merge-base', '--is-ancestor', BASELINE, 'HEAD')
    return source


def initialise(root):
    if root.exists():
        source_check(root)
        print('Existing sandbox ready; no reconstruction performed.')
        return
    git(CONTROL, 'cat-file', '-e', BASELINE + '^{commit}')
    root.mkdir()  # Refuse to overwrite an incomplete or existing allocation.
    (root / 'runs').mkdir()
    git(CONTROL, 'worktree', 'add', '--detach', str(root / 'source'), BASELINE)
    write_json(root / 'environment.json', {'schema': 1, 'baseline': BASELINE,
                                          'git_common': str(common(CONTROL))})
    source_check(root)
    print('Sandbox ready:', root / 'source')


@contextmanager
def run_lock(root):
    import msvcrt
    path = root / 'test.lock'
    if path.exists():
        plain(path, False)
    with path.open('a+b') as stream:
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError('Another sandbox test is active') from exc
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def available_memory_mib():
    import ctypes
    from ctypes import wintypes
    class Memory(ctypes.Structure):
        _fields_ = [('dwLength', wintypes.DWORD), ('dwMemoryLoad', wintypes.DWORD)] + [
            (name, ctypes.c_uint64) for name in ('ullTotalPhys', 'ullAvailPhys',
              'ullTotalPageFile', 'ullAvailPageFile', 'ullTotalVirtual',
              'ullAvailVirtual', 'ullAvailExtendedVirtual')]
    m = Memory()
    m.dwLength = ctypes.sizeof(m)
    require(ctypes.WinDLL('kernel32').GlobalMemoryStatusEx(ctypes.byref(m)), 'Memory query failed')
    return m.ullAvailPhys // 1048576


def interpreter_check(source):
    expected = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5' / 'venv' / 'Scripts' / 'python.exe'
    require(Path(sys.executable).resolve() == expected.resolve() and sys.version_info[:2] == (3, 11),
            'Retained Python 3.11 environment required')
    lock = plain(source / 'backend/locks/windows-x64-cp311-source-test.txt', False)
    canonical = lambda s: re.sub(r'[-_.]+', '-', s).lower()
    locked = {}
    for row in lock.read_text(encoding='utf-8').splitlines():
        if not row.strip() or row.startswith(('#', '--')):
            continue
        match = re.match(r'^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==(\S+)\s+--hash=sha256:', row)
        require(match is not None, 'Unrecognised retained lock entry')
        locked[canonical(match[1])] = match[2]
    actual = {}
    for dist in metadata.distributions():
        name = canonical(dist.metadata['Name'])
        require(name not in actual, 'Duplicate installed distribution')
        actual[name] = dist.version
    require(len(locked) == 49 and all(actual.get(k) == v for k, v in locked.items())
            and not (set(actual) - set(locked) - {'pip', 'setuptools', 'wheel'}),
            'Retained dependency versions drifted; no installation attempted')
    # Initial baseline lock is fixed; changing dependencies is a separate scope.
    raw = lock.read_bytes().replace(b'\r\n', b'\n')
    require(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() ==
            '92303177614bf0fa659c51814298e293c4a9edf9', 'Dependency lock changed')
    return digest(raw)


def source_stamp(source):
    status = git(source, 'status', '--porcelain=v1', '-z', '--untracked-files=all')
    # Track exact changed bytes for tracked files. Untracked content remains
    # explicitly unqualified; the runner does not claim clean-source acceptance.
    return {'head': line(source, 'rev-parse', 'HEAD'), 'dirty': bool(status),
            'status_sha256': digest(status), 'tracked_diff_sha256': digest(git(source, 'diff', 'HEAD', '--binary')),
            'untracked_present': any(row.startswith(b'?? ') for row in status.split(b'\0'))}


CHILD = r'''import ipaddress, os, sys
# Synthetic in-process tests only. Refuse network traffic and child processes;
# loopback socket operations required by the asyncio runtime remain possible.
def guard(event, args):
    if event in ('subprocess.Popen', 'os.system', 'os.exec', 'os.spawn', 'os.startfile'):
        raise RuntimeError('QA child execution refused')
    if event in ('socket.connect', 'socket.bind', 'socket.sendto'):
        addr = args[1] if len(args) > 1 else None
        if not isinstance(addr, tuple) or not ipaddress.ip_address(addr[0]).is_loopback:
            raise RuntimeError('QA non-loopback socket refused')
    if event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr') and args[0] not in ('localhost', '127.0.0.1', '::1', None):
        raise RuntimeError('QA external DNS refused')
sys.addaudithook(guard)
# JUnit needs only a label, not Windows machine discovery (which may spawn cmd.exe).
# Use a synthetic hostname without permitting any child execution.
import platform
platform.node = lambda: 'pilotodin-synthetic-qa'
sys.path.insert(0, os.getcwd())
import pytest
raise SystemExit(pytest.main(sys.argv[1:]))
'''


def run_test(root, suite):
    source = source_check(root)
    with run_lock(root):
        lock_sha = interpreter_check(source)
        memory = available_memory_mib()
        require(memory >= 768, 'Low RAM; close unused applications before testing')
        before = source_stamp(source)
        run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ-') + secrets.token_hex(3)
        run = plain(root / 'runs') / run_id
        run.mkdir()
        for leaf in ('home', 'tmp', 'profile', 'local', 'roaming', 'artifacts'):
            (run / leaf).mkdir()
        paths = []
        scenario_sha = None
        for path in SUITES[suite]:
            if path == '@saved-chart':
                raw = plain(CONTROL / 'tools/qa/test_saved_chart.py', False).read_bytes()
                scenario_sha = digest(raw)
                (run / 'test_saved_chart.py').write_bytes(raw)
                paths.append(str(run / 'test_saved_chart.py'))
            else:
                paths.append(str(plain(source / path, False)))
        env = {k: v for k, v in os.environ.items() if k.upper() in {
            'SYSTEMROOT', 'WINDIR', 'SYSTEMDRIVE', 'PATH', 'COMSPEC', 'PATHEXT',
            'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE', 'PROCESSOR_IDENTIFIER', 'OS'}}
        env.update(PILOTODIN_HOME=str(run / 'home'), PILOTODIN_QA_ARTIFACTS=str(run / 'artifacts'),
                   TEMP=str(run / 'tmp'), TMP=str(run / 'tmp'), HOME=str(run / 'profile'),
                   USERPROFILE=str(run / 'profile'), LOCALAPPDATA=str(run / 'local'), APPDATA=str(run / 'roaming'),
                   PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', PYTHONDONTWRITEBYTECODE='1',
                   PIP_NO_INDEX='1', PYTHONNOUSERSITE='1')
        command = [sys.executable, '-I', '-B', '-c', CHILD, '-q', '-p', 'no:cacheprovider',
                   '--import-mode=importlib', '--rootdir', str(source), '--confcutdir', str(source),
                   '--basetemp', str(run / 'pytest-temp'), '--junitxml', str(run / 'junit.xml'), *paths]
        receipt = {'run_id': run_id, 'suite': suite, 'source': before, 'lock_sha256': lock_sha,
                   'scenario_sha256': scenario_sha, 'controller_sha256': digest(Path(__file__).read_bytes()),
                   'scope': 'synthetic_in_process_only', 'available_memory_mib': memory, 'status': 'RUNNING'}
        write_json(run / 'started.json', receipt)
        print('Running', suite, '|', run_id, flush=True)
        start = time.monotonic()
        code = 1
        try:
            with (run / 'test.log').open('xb') as log:
                code = subprocess.run(command, cwd=source, env=env, stdout=log,
                                      stderr=subprocess.STDOUT, timeout=300).returncode
            receipt.update(status='PASS' if code == 0 else 'FAIL', exit_code=code)
        except subprocess.TimeoutExpired:
            receipt.update(status='TIMEOUT', exit_code=124)
            code = 124
        except KeyboardInterrupt:
            receipt.update(status='INTERRUPTED', exit_code=130)
            code = 130
        except Exception as exc:
            receipt.update(status='ERROR', exit_code=1, reason=type(exc).__name__)
        finally:
            receipt['elapsed_seconds'] = round(time.monotonic() - start, 2)
            try:
                receipt['source_unchanged_during_run'] = source_stamp(source) == before
                if not receipt['source_unchanged_during_run'] and code == 0:
                    receipt.update(status='SOURCE_CHANGED', exit_code=1)
                    code = 1
            except Exception:
                receipt.update(status='SOURCE_CHECK_FAILED', exit_code=1)
                code = 1
            write_json(run / 'receipt.json', receipt)
        print(json.dumps(receipt, indent=2))
        print('Evidence:', run)
        return code


def latest(root, failure=False):
    runs = plain(root / 'runs')
    for folder in sorted(runs.iterdir(), reverse=True):
        if not re.fullmatch(r'\d{8}T\d{12}Z-[a-f0-9]{6}', folder.name):
            continue
        plain(folder)
        path = folder / 'receipt.json'
        if not path.exists():
            if not failure:
                result = read_json(folder / 'started.json')
                result['status'] = 'RUNNING_OR_INTERRUPTED'
                return folder, result
            continue
        result = read_json(path)
        if not failure or result['status'] != 'PASS':
            return folder, result
    return None, None


def sync_source(root, revision):
    require(re.fullmatch(r'[a-f0-9]{40}', revision) is not None, 'Use an exact source commit SHA')
    source = source_check(root)
    with run_lock(root):
        require(not source_stamp(source)['dirty'], 'Sandbox contains work; preserve it before sync')
        git(CONTROL, 'fetch', '--no-tags', '--no-write-fetch-head', 'origin', revision)
        git(source, 'cat-file', '-e', revision + '^{commit}')
        git(source, 'merge-base', '--is-ancestor', 'HEAD', revision)
        git(source, 'merge', '--ff-only', revision)
        require(line(source, 'rev-parse', 'HEAD') == revision, 'Sync identity mismatch')
    print('Sandbox advanced:', revision)


def find_run(root, identifier):
    if identifier in (None, 'latest'):
        return latest(root)
    if identifier == 'failed':
        return latest(root, failure=True)
    require(re.fullmatch(r'\d{8}T\d{12}Z-[a-f0-9]{6}', identifier) is not None,
            'Invalid run identifier')
    folder = plain(plain(root / 'runs') / identifier)
    path = folder / 'receipt.json'
    return folder, read_json(path if path.exists() else folder / 'started.json')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('init', 'status', 'test', 'logs', 'runs', 'sync'))
    parser.add_argument('argument', nargs='?')
    args = parser.parse_args()
    require(args.argument is not None if args.command in ('test', 'sync') else
            args.argument is None or args.command == 'logs', 'Invalid command arguments')
    controller_check()
    # The old C5 sandbox is not the current migration candidate. Preserve
    # inspection of historical receipts, but refuse new mutations on this route.
    if args.command in ('init', 'sync', 'test') and line(CONTROL, 'branch', '--show-current') == 'feature/live-dev-workspace-20261023':
        state = json.loads(git(CONTROL, 'show', 'HEAD:CONTINUATION_STATE.json'))
        require(state.get('task', {}).get('local_first_migration', {}).get('hosted_activation')
                != 'SUSPENDED_DURING_MIGRATION', 'MIGRATION_LEGACY_QA_HELD')
    root = sandbox_root()
    if args.command == 'init':
        initialise(root)
        return 0
    source = source_check(root)
    if args.command == 'sync':
        sync_source(root, args.argument)
        return 0
    if args.command == 'test':
        suite = args.argument
        if suite == 'failed':
            _, result = latest(root, failure=True)
            require(result is not None, 'No failed suite recorded')
            suite = result['suite']
        require(suite in SUITES, 'Unknown test suite')
        return run_test(root, suite)
    if args.command == 'runs':
        for folder in sorted(plain(root / 'runs').iterdir(), reverse=True):
            if re.fullmatch(r'\d{8}T\d{12}Z-[a-f0-9]{6}', folder.name):
                _, result = find_run(root, folder.name)
                print(folder.name, result['suite'], result['status'])
        return 0
    folder, result = find_run(root, args.argument)
    if args.command == 'status':
        print(json.dumps({'source_directory': str(source), 'source': source_stamp(source),
                          'latest': result, 'suites': list(SUITES)}, indent=2))
    elif folder is None:
        print('No test results yet.')
    else:
        print(json.dumps(result, indent=2))
        log = folder / 'test.log'
        if log.exists():
            with plain(log, False).open('rb') as stream:
                stream.seek(max(0, log.stat().st_size - 16000))
                print(stream.read(16000).decode('utf-8', errors='replace'))
        print('Evidence:', folder)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print('QA STOP:', str(exc), file=sys.stderr)
        raise SystemExit(1)
