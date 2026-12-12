"""Prepared M2 manual functional handoff; no execution without an issued binding."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import socket
import subprocess
import sys

OP = 'PILOTODIN-M2-MANUAL-OFFLINE-20261206'
PRODUCT = '67b1be95c0587851d4eceda8ee13146eac41eae0'
BRANCH = 'feature/live-dev-workspace-20261023'
SCRIPT = 'tools/m2_offline_handoff.py'
FIXTURE = 'docs/fixtures/PilotODIN_M2_logistics.csv'
GUIDE = 'docs/PILOTODIN_M2_OFFLINE_MANUAL_GUIDE_2026-12-06.md'
FIXTURE_HASH = '884585433399fbaf7f2ffb44d0a4bd28ebd38a8c0ba00ce142daf190f41cfcab'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def offline_ok(counts, before_browser):
    need(set(counts) == {'physical_up', 'default_routes', 'chrome', 'msedge'}
         and all(type(v) is int and v >= 0 for v in counts.values()), 'INVALID_OFFLINE_COUNTS')
    failures = [k for k in ('physical_up', 'default_routes') if counts[k]]
    if before_browser:
        failures += [k for k in ('chrome', 'msedge') if counts[k]]
    need(not failures, 'OFFLINE_GATE_' + '_'.join(failures).upper())


def snapshot():
    command = "$ErrorActionPreference='Stop'; $p=@(Get-Process); @{physical_up=@(Get-NetAdapter -Physical | Where-Object Status -eq 'Up').Count;default_routes=@(Get-NetRoute | Where-Object DestinationPrefix -in @('0.0.0.0/0','::/0')).Count;chrome=@($p | Where-Object ProcessName -eq 'chrome').Count;msedge=@($p | Where-Object ProcessName -eq 'msedge').Count} | ConvertTo-Json -Compress"
    p = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command], capture_output=True, timeout=30)
    need(p.returncode == 0, 'OFFLINE_OBSERVATION_FAILED')
    return json.loads(p.stdout.decode('utf-8-sig'))


def main():
    action, head = sys.argv[1:]
    need(action in ('prepare', 'activate'), 'BAD_ACTION')
    root = Path.cwd().resolve()
    python = Path(sys.executable)
    need(os.name == 'nt' and sys.version_info[:2] == (3, 11) and ctypes.sizeof(ctypes.c_void_p) == 8, 'WINDOWS_X64_CP311_REQUIRED')
    need(Path(sys.prefix).resolve() == (Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5' / 'venv').resolve(), 'RETAINED_INTERPRETER_MISMATCH')
    def git(*args):
        p = subprocess.run(['git', *args], cwd=root, capture_output=True, timeout=90)
        need(p.returncode == 0, 'GIT_' + args[0].upper().replace('-', '_'))
        return p.stdout
    def line(*args):
        return git(*args).decode('utf-8').strip()
    def clean():
        need(not git('status', '--porcelain', '--untracked-files=normal'), 'LOCAL_WORK_PRESENT_PRESERVE')
    def safe_file(p):
        for item in (p, *p.parents):
            if item == root.parent:
                break
            need(not item.is_symlink() and not getattr(item.lstat(), 'st_file_attributes', 0) & 0x400, 'REDIRECTED_PATH')
        need(p.is_file(), 'FILE_MISSING')
        return p.read_bytes()
    def verify(path, expected):
        data = safe_file(root / path)
        if blob(data) != expected:
            normalized = data.replace(b'\r\n', b'\n')
            normalized.decode('utf-8')
            need(b'\0' not in normalized and blob(normalized) == expected, 'SOURCE_MISMATCH')
    def remote():
        need(line('ls-remote', '--exit-code', 'origin', 'refs/heads/' + BRANCH).split() == [head, 'refs/heads/' + BRANCH], 'REMOTE_HEAD_CHANGED')
    def ports():
        for port in (8000, 5173):
            with socket.socket() as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                try:
                    sock.bind(('127.0.0.1', port))
                except OSError:
                    raise ValueError('PORT_' + str(port) + '_UNAVAILABLE')
    def workspace():
        sys.path.insert(0, str(root))
        from backend.workspace_boundary import existing_maintenance_workspace, existing_fixture_file, LOCK_NAME
        home = root / '.pilotodin-dev-data'
        need(existing_fixture_file(home / LOCK_NAME).st_size == 0, 'WORKSPACE_LOCK_INVALID')
        existing_fixture_file(home / 'pilotodin.sqlite3')
        with existing_maintenance_workspace(str(home)) as (owned, verify_home):
            need(owned == home, 'WORKSPACE_IDENTITY')
            verify_home()
    need(Path(line('rev-parse', '--show-toplevel')).resolve() == root and line('branch', '--show-current') == BRANCH, 'WRONG_REPOSITORY')
    need(line('remote', 'get-url', 'origin').lower().removesuffix('.git') in ('https://github.com/sonkhe-shongwe/pilotodin', 'git@github.com:sonkhe-shongwe/pilotodin', 'ssh://git@github.com/sonkhe-shongwe/pilotodin'), 'WRONG_ORIGIN')
    clean()
    if action == 'prepare':
        remote()
        git('fetch', '--no-tags', '--no-write-fetch-head', 'origin', head)
        git('merge-base', '--is-ancestor', 'HEAD', head)
    state = json.loads(git('show', head + ':CONTINUATION_STATE.json'))
    op = state['operation']
    need(op['id'] == OP and op['state'] == 'ISSUED' and op['source_sha'] == PRODUCT and state['product']['sha'] == PRODUCT, 'M2_NOT_ISSUED')
    token = op['run_id']
    need(token.isascii() and token.isalnum() and len(token) == 32, 'INVALID_TOKEN')
    need(sum(a['id'] == OP and a['state'] == 'ISSUED' and a.get('run_id') == token and a['source_sha'] == PRODUCT for a in state['authority']['restricted_active']) == 1, 'AUTHORITY_MISMATCH')
    handoff = op['offline_handoff']
    for key, path in (('script', SCRIPT), ('fixture', FIXTURE), ('guide', GUIDE)):
        ref = handoff[key]
        need(ref['path'] == path and line('rev-parse', head + ':' + path) == ref['blob_sha'], 'HANDOFF_PIN_MISMATCH')
    git('merge-base', '--is-ancestor', PRODUCT, head)
    git('diff', '--quiet', PRODUCT, head, '--', 'backend', 'tests', 'frontend', *[a['path'] for a in op['source_assets']])
    if action == 'prepare':
        git('merge', '--ff-only', head)
    need(line('rev-parse', 'HEAD') == head, 'LOCAL_HEAD_CHANGED')
    clean()
    stage = Path(os.environ['TEMP']).resolve(strict=True) / ('PilotODIN-M2-' + token)
    fixture = stage / 'PilotODIN_M2_logistics.csv'
    receipt = stage / 'prepared.json'
    if action == 'prepare':
        stage.mkdir() if not stage.exists() else None
    need(stage.is_dir() and not stage.is_symlink() and not getattr(stage.lstat(), 'st_file_attributes', 0) & 0x400, 'UNSAFE_STAGE')
    ident = {'operation': OP, 'head': head, 'product': PRODUCT, 'run_id': token, 'fixture_sha256': FIXTURE_HASH}
    result = {**ident, 'status': 'STOP', 'stage': 'SOURCE', 'launch_attempted': False, 'acceptance_credit': 0}
    if action == 'activate':
        (stage / 'activation.marker').open('x').close()
    exit_code = 1
    try:
        count = 0
        for entry in git('ls-tree', '-r', '-z', head, '--', 'backend', 'tests', 'frontend').split(b'\0'):
            if entry:
                meta, name = entry.split(b'\t', 1)
                mode, kind, sha = meta.decode('ascii').split()
                need(kind == 'blob' and mode in ('100644', '100755'), 'SOURCE_TYPE')
                verify(name.decode('utf-8'), sha)
                count += 1
        need(count == 595, 'SOURCE_COUNT')
        for ref in [*op['source_assets'], handoff['script'], handoff['guide'], handoff['fixture']]:
            verify(ref['path'], ref['blob_sha'])
        result['source_files_verified'] = count
        result['stage'] = 'RETAINED_EVIDENCE'
        temp = stage.parent
        for folder, expected in ((
            'PilotODIN-M1-SOURCE-REGRESSION-20261205-E', op['predecessor_e_receipt_must_match']), (
            'PilotODIN-M1-Manual-b64e26738b214c1bbd83a129fc5f7a62-r1', op['predecessor_restart_receipt_must_match'])):
            previous = temp / folder / 'receipt.json'
            need(previous.stat().st_size < 65536 and json.loads(safe_file(previous)) == expected, 'PREDECESSOR_RECEIPT_MISMATCH')
        repair = root / '.pilotodin-dev-cache' / ('repair-' + op['repair_token']) / 'receipt.json'
        need(repair.stat().st_size < 65536, 'REPAIR_RECEIPT_SIZE')
        observed = json.loads(safe_file(repair))
        need(all(observed.get(k) == v for k,v in op['repair_observed'].items()), 'REPAIR_RECEIPT_MISMATCH')
        result['stage'] = 'DEPENDENCIES_AND_WORKSPACE'
        need(not any(v and (k.upper().startswith(('PILOTODIN_', 'VITE_PILOTODIN_')) or k.upper() in ('PYTHONPATH', 'PYTHONHOME', 'NODE_OPTIONS', 'NODE_PATH')) for k,v in os.environ.items()), 'CONFLICTING_OVERRIDE')
        front = root / 'frontend'
        need(not any(os.path.lexists(front / n) for n in ('.env', '.env.local', '.env.development', '.env.development.local')), 'VITE_ENV_OVERRIDE')
        launcher = runpy.run_path(str(root / 'tools/live_dev.py'))
        venv, cache, req = root / '.venv-live', root / '.pilotodin-dev-cache', root / 'backend/requirements.txt'
        py = launcher['require_prepared_files'](root, venv, cache, front)
        launcher['verify_python_environment'](py, venv, req)
        probe = "import importlib.metadata as m;from pip._vendor.packaging.requirements import Requirement;from pathlib import Path;import sys;rs=[Requirement(l) for l in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines() if l.strip() and not l.lstrip().startswith('#')];sys.exit(0 if all(q.specifier.contains(m.version(q.name),prereleases=True) for q in rs) else 1)"
        need(subprocess.run([str(py), '-I', '-B', '-c', probe, str(req)], capture_output=True, timeout=45).returncode == 0, 'DIRECT_DEPENDENCY_MISMATCH')
        need(shutil.which('node') and shutil.which('npm.cmd'), 'NODE_NPM_MISSING')
        need(int(subprocess.check_output(['node', '--version'], text=True, timeout=15).strip().lstrip('v').split('.')[0]) >= 20, 'NODE_VERSION')
        need(subprocess.run(['node', str(front / 'scripts/verify-npm-lock.mjs'), '--installed'], cwd=front, timeout=45).returncode == 0, 'FRONTEND_LOCK_MISMATCH')
        ports()
        workspace()
        result['dependencies_and_workspace'] = 'PASS'
        if action == 'prepare':
            result['stage'] = 'STAGING'
            data = git('show', head + ':' + FIXTURE)
            need(digest(data) == FIXTURE_HASH, 'FIXTURE_MISMATCH')
            instruction = git('show', head + ':' + GUIDE) + ('\n\nACTIVATION (from the same repository terminal):\n& "' + str(python) + '" -I -B tools/m2_offline_handoff.py activate ' + head + '\n\nCSV: ' + str(fixture) + '\n').encode('utf-8')
            expected = {**ident, 'status': 'PREPARED_NO_LAUNCH'}
            for p, data_to_save in ((fixture, data), (stage / 'READ_ME_OFFLINE.txt', instruction), (receipt, (json.dumps(expected, indent=2) + '\n').encode())):
                if p.exists():
                    need(safe_file(p) == data_to_save, 'STAGED_CONTENT_MISMATCH')
                else:
                    with p.open('xb') as out:
                        out.write(data_to_save)
            result['status'] = 'PREPARED_NO_LAUNCH'
            print('READ BEFORE DISCONNECTING: ' + str(stage / 'READ_ME_OFFLINE.txt'))
            exit_code = 0
        else:
            result['stage'] = 'OFFLINE_ADMISSION'
            need(json.loads(safe_file(receipt)) == {**ident, 'status': 'PREPARED_NO_LAUNCH'}, 'PREPARATION_RECEIPT_MISMATCH')
            need(digest(safe_file(fixture)) == FIXTURE_HASH, 'FIXTURE_MISMATCH')
            result['offline_before'] = snapshot()
            offline_ok(result['offline_before'], True)
            class Memory(ctypes.Structure):
                _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]
            mem = Memory(); mem.length = ctypes.sizeof(mem)
            need(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)), 'MEMORY_UNKNOWN')
            result['available_memory_mib'] = mem.available // (1024 ** 2)
            need(mem.available >= 768 * 1024 ** 2, 'INSUFFICIENT_DATA_HEADROOM')
            clean(); ports(); workspace()
            result['stage'] = 'ORDINARY_LIVE_DEV_LAUNCH'
            result['launch_attempted'] = True
            p = subprocess.Popen([str(python), '-I', '-B', str(root / 'tools/live_dev.py')], cwd=root)
            result['launcher_exit'] = p.wait(timeout=240)
            need(result['launcher_exit'] == 0, 'LAUNCH_FAILED')
            result['offline_ready'] = snapshot()
            offline_ok(result['offline_ready'], False)
            result['stage'] = 'MANUAL_WITNESS'
            print('CSV TO IMPORT: ' + str(fixture))
            answer = input('Follow READ_ME_OFFLINE.txt. After testing, close owned browser and service consoles. While still offline type DONE if completed without reconnecting, or STOP: ').strip().upper()
            result['owner_observation'] = answer if answer in ('DONE', 'STOP') else 'UNRECOGNISED'
            result['offline_final'] = snapshot()
            offline_ok(result['offline_final'], False)
            ports(); workspace()
            result['settlement'] = 'PORTS_FREE_WRITER_LEASE_AVAILABLE'
            need(digest(safe_file(fixture)) == FIXTURE_HASH, 'FIXTURE_CHANGED')
            result['fixture_preserved'] = True
            result['status'] = 'OWNER_WITNESS_PENDING_REVIEW' if answer == 'DONE' else 'STOP'
            exit_code = 0 if answer == 'DONE' else 1
    except BaseException as exc:
        result['status'] = 'UNKNOWN' if result['launch_attempted'] and 'settlement' not in result else 'STOP'
        result['reason'] = str(exc) if isinstance(exc, ValueError) and str(exc).isascii() and str(exc).replace('_','').isalnum() else type(exc).__name__
    finally:
        if action == 'activate':
            with (stage / 'receipt.json').open('x', encoding='utf-8') as out:
                json.dump(result, out, indent=2)
        print(json.dumps(result, indent=2), flush=True)
    return exit_code


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:
        print(json.dumps({'operation': OP, 'status': 'STOP_BEFORE_LAUNCH_OR_RECEIPT_UNAVAILABLE', 'reason': str(exc) if isinstance(exc, ValueError) and str(exc).replace('_','').isalnum() else type(exc).__name__, 'acceptance_credit': 0}))
        code = 1
    raise SystemExit(code)
