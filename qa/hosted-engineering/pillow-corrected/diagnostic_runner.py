"""Bounded disposable-runner diagnostics, not authority or production code."""
import hashlib
import itertools
import os
from pathlib import Path
import re
import stat
import subprocess
import time
from diagnostic_capture import extract, MAX_INPUT

PORT_FILE_CAP = 256 * 1024
PORT_NAME = re.compile(r'[a-z0-9][a-z0-9-]{0,79}\Z')
LOG_NAME = re.compile(r'(?:config|configure|build|install|patch|extract|stdout|stderr|cmake|meson)[a-zA-Z0-9_.-]{0,150}\.log\Z', re.I)
SMOKE_MARKER = re.compile(r'^RAPID_SMOKE_STAGE (?:READINESS|WRONG_TOKEN|AUTH_HEALTH|WRONG_ORIGIN|PROJECT_LIST|STORAGE|CSV_IMPORT|OVERVIEW|PEARSON|SPEARMAN|OWNER_DISCONNECT|LISTENER_STOP|CLEANUP) (?:START|PASS|FAIL) \d{1,8} (?:NONE|TIMEOUT|HTTP_ERROR|OS_ERROR|CONTRACT|OTHER)$')
NATIVE_MARKER = re.compile(r'^PILLOW_NATIVE_STEP (vcpkg|wheel|repair) (START|PASS|TIMEOUT|EXIT -?\d{1,10})$')


def checked_path(root, path, directory=False):
    """Reject obvious escapes, links, reparse points and nonregular files."""
    root, path = Path(root), Path(path)
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise ValueError('DIAGNOSTIC_ROOT')
    parts = path.relative_to(root).parts
    if not parts or '..' in parts:
        raise ValueError('DIAGNOSTIC_PATH')
    current = root
    for i, part in enumerate(('', *parts)):
        if part:
            current = current / part
        st = current.lstat()
        want_dir = i < len(parts) or directory
        if (stat.S_ISLNK(st.st_mode) or getattr(st, 'st_file_attributes', 0) & 0x400
                or current.resolve(strict=True) != current
                or not (stat.S_ISDIR(st.st_mode) if want_dir else stat.S_ISREG(st.st_mode))
                or (not want_dir and st.st_nlink != 1)):
            raise ValueError('DIAGNOSTIC_PATH')
    return st


def read_prefix(root, path, cap):
    before = checked_path(root, path)
    with path.open('rb') as f:
        st = os.fstat(f.fileno())
        if (st.st_dev, st.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError('DIAGNOSTIC_FILE_CHANGED')
        raw = f.read(cap + 1)
    after = checked_path(root, path)
    if (after.st_dev, after.st_ino) != (before.st_dev, before.st_ino):
        raise ValueError('DIAGNOSTIC_FILE_CHANGED')
    complete = len(raw) <= cap and len(raw) == before.st_size == after.st_size and before.st_mtime_ns == after.st_mtime_ns
    return raw[:cap], complete, after.st_size


def describe(raw, complete, size):
    summary = extract(raw)
    summary['omitted_lines_in_sample'] = summary['line_count'] - len(summary['lines'])
    summary['bytes_observed'] = size
    summary['bytes_sampled'] = len(raw)
    summary['complete_file'] = complete
    summary['sample_sha256'] = hashlib.sha256(raw).hexdigest()
    summary['native_steps'] = [line for line in raw.decode('utf-8', 'replace').splitlines() if NATIVE_MARKER.fullmatch(line)][:9]
    return summary


def port_logs(work, labels, emit, command_id):
    """Only explicit failed port labels; four top-level allowlisted logs total."""
    remaining = 4
    observed = []
    for label in labels[:2]:
        port = label.split(':', 1)[0].split('[', 1)[0]
        if not PORT_NAME.fullmatch(port):
            continue
        directory = work / 'vcpkg' / 'buildtrees' / port
        try:
            checked_path(work, directory, directory=True)
            with os.scandir(directory) as entries:
                candidates = list(itertools.islice(entries, 129))
            if len(candidates) > 128:
                raise ValueError('DIRECTORY_CAP')
            names = sorted((e.name for e in candidates if LOG_NAME.fullmatch(e.name)), key=lambda n: ('err' not in n.lower(), n))
            for name in names[:remaining]:
                remaining -= 1
                try:
                    raw, complete, size = read_prefix(work, directory / name, PORT_FILE_CAP)
                    emit('PORT_DIAGNOSTIC', {'command_id':command_id,'port':port,'file':name,**describe(raw,complete,size)})
                    observed.append(port)
                except (OSError, ValueError):
                    emit('PORT_LOG_UNAVAILABLE', {'command_id':command_id,'port':port,'file':name,'reason':'PATH_OR_READ_REFUSED'})
            if not names:
                emit('PORT_LOG_UNAVAILABLE', {'command_id':command_id,'port':port,'reason':'NO_ALLOWLISTED_LOG'})
        except (OSError, ValueError):
            emit('PORT_LOG_UNAVAILABLE', {'command_id':command_id,'port':port,'reason':'DIRECTORY_UNAVAILABLE_OR_REFUSED'})
        if remaining <= 0:
            break
    emit('PORT_CAPTURE_SUMMARY', {'command_id':command_id,'observed_ports':sorted(set(observed)),'files_attempted':4-remaining,'root_cause':'UNDETERMINED'})


def run_command(work, argv, cwd, env, seconds, command_id, emit, native=False):
    """Preserve original process limits; return original stdout only on success."""
    args = list(map(str, argv))
    log = work / ('command-%03d.log' % command_id)
    started = time.monotonic()
    reason = None
    emit('COMMAND_START', {'command_id':command_id,'exe':Path(args[0]).name,'seconds':seconds,'native':native})
    with log.open('xb') as output:
        child = subprocess.Popen(args,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,shell=False)
        end = started + seconds
        while child.poll() is None:
            if time.monotonic() >= end or log.stat().st_size > MAX_INPUT:
                reason = 'COMMAND_TIMEOUT' if time.monotonic() >= end else 'COMMAND_OUTPUT_CAP'
                try:
                    child.kill()
                    child.wait(timeout=10)
                except (OSError, subprocess.TimeoutExpired):
                    emit('DIRECT_CHILD_SETTLEMENT', {'command_id':command_id,'status':'UNKNOWN'})
                break
            time.sleep(.1)
    try:
        raw, complete, size = read_prefix(work, log, MAX_INPUT)
        if not complete and reason is None:
            reason = 'COMMAND_OUTPUT_CAP' if size > MAX_INPUT else 'COMMAND_LOG_INCOMPLETE'
        if child.returncode != 0 and reason is None:
            reason = 'COMMAND_FAILED'
        emit('COMMAND', {'command_id':command_id,'exe':Path(args[0]).name,'exit':child.returncode,'elapsed_ms':int((time.monotonic()-started)*1000),'log_sha256':hashlib.sha256(raw).hexdigest() if complete else None,'bytes':size,'reason':reason,'descendants':'NOT_INDEPENDENTLY_VERIFIED'})
        stage_lines = [line for line in raw.decode('utf-8', 'replace').splitlines()
                       if SMOKE_MARKER.fullmatch(line)]
        if len(stage_lines) > 26:
            raise ValueError('SMOKE_STAGE_BOUND')
        for line in stage_lines:
            print(line, flush=True)
        if reason is not None:
            summary = describe(raw,complete,size)
            emit('DIAGNOSTIC', {'command_id':command_id,**summary})
            if native:
                port_logs(work,summary['failed_ports'],emit,command_id)
        elif native:
            emit('NATIVE_STEPS', {'command_id':command_id,'steps':describe(raw,complete,size)['native_steps']})
    except (OSError, ValueError) as exc:
        emit('DIAGNOSTIC_UNAVAILABLE', {'command_id':command_id,'type':type(exc).__name__,'original_reason':reason})
        raise RuntimeError(reason or 'COMMAND_LOG_REFUSED') from exc
    if reason is not None:
        raise RuntimeError(reason)
    log.unlink()
    return raw.decode('utf-8','replace')
