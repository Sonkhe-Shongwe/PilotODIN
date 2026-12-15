"""Verify exact component files and their same-run handoff manifests."""
import hashlib
import json
import os
import re
import stat
from pathlib import Path

STAGES = ('frontend', 'engine', 'runtime', 'resources')
RETAINED_STAGES = ('engine', 'runtime', 'resources')
MAX_BYTES = 8 * 1024**3


def require(ok, code):
    if not ok:
        raise RuntimeError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def _metadata(info):
    keys = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    return tuple(getattr(info, k) for k in keys)


def _path_info(root, path):
    cursor = root
    for part in path.relative_to(root).parts:
        cursor = cursor / part
        info = cursor.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400, 'COMPONENT_ALIAS')
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= MAX_BYTES, 'COMPONENT_FILE_SCOPE')
    return info


def _windows_identity(handle):
    """Native identity and stable metadata, never the incompatible Python stat views."""
    import ctypes as c
    from ctypes import wintypes as w

    class FileId(c.Structure):
        _fields_ = [('volume', c.c_ulonglong), ('identifier', c.c_ubyte * 16)]

    class Basic(c.Structure):
        _fields_ = [('created', c.c_longlong), ('accessed', c.c_longlong),
                    ('written', c.c_longlong), ('changed', c.c_longlong),
                    ('attributes', w.DWORD)]

    class Standard(c.Structure):
        _fields_ = [('allocation', c.c_longlong), ('size', c.c_longlong),
                    ('links', w.DWORD), ('delete_pending', c.c_ubyte),
                    ('directory', c.c_ubyte)]

    kernel = c.WinDLL('kernel32', use_last_error=True)
    query = kernel.GetFileInformationByHandleEx
    query.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
    query.restype = w.BOOL
    identity, basic, standard = FileId(), Basic(), Standard()
    for kind, result in ((18, identity), (0, basic), (1, standard)):
        require(query(handle, kind, c.byref(result), c.sizeof(result)), 'COMPONENT_NATIVE_IDENTITY_UNAVAILABLE')
    require(any(identity.identifier) and standard.links == 1 and
            not standard.delete_pending and not standard.directory and
            not basic.attributes & (0x400 | 0x10) and
            0 < standard.size <= MAX_BYTES, 'COMPONENT_FILE_SCOPE')
    # Last access can change because of this read. Change and write times cannot.
    return (identity.volume, bytes(identity.identifier), standard.size,
            standard.links, basic.created, basic.written, basic.changed, basic.attributes)


def _windows_path_identity(path):
    import ctypes as c
    from ctypes import wintypes as w
    kernel = c.WinDLL('kernel32', use_last_error=True)
    open_file = kernel.CreateFileW
    open_file.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    open_file.restype = w.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [w.HANDLE]
    close.restype = w.BOOL
    # Read attributes only, independently resolve the path, do not follow a leaf reparse point.
    handle = open_file(str(path), 0x80, 7, None, 3, 0x00200000, None)
    require(handle not in (None, c.c_void_p(-1).value), 'COMPONENT_NATIVE_PATH_OPEN')
    try:
        return _windows_identity(handle)
    finally:
        require(close(handle), 'COMPONENT_NATIVE_HANDLE_CLOSE')


def stamp(root, path):
    path = Path(path)
    require(path.is_absolute() and path.is_relative_to(root), 'COMPONENT_PATH_SCOPE')
    rel = path.relative_to(root)
    require(rel.parts and all(re.fullmatch(r'[A-Za-z0-9_.@+ -]+', p) and p not in ('.', '..') for p in rel.parts), 'COMPONENT_PATH_SCOPE')
    info = _path_info(root, path)
    before = _metadata(info)
    windows = os.name == 'nt'
    if windows:
        import msvcrt
        native_before = _windows_path_identity(path)
        require(native_before[2] == info.st_size, 'COMPONENT_OPEN_DRIFT')
    with path.open('rb') as stream:
        descriptor = os.fstat(stream.fileno())
        descriptor_before = _metadata(descriptor)
        if windows:
            handle = msvcrt.get_osfhandle(stream.fileno())
            require(_windows_identity(handle) == native_before and
                    descriptor.st_size == info.st_size and stat.S_ISREG(descriptor.st_mode),
                    'COMPONENT_OPEN_DRIFT')
        else:
            require(descriptor_before == before, 'COMPONENT_OPEN_DRIFT')
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        require(_metadata(os.fstat(stream.fileno())) == descriptor_before, 'COMPONENT_READ_DRIFT')
        if windows:
            require(_windows_identity(handle) == native_before, 'COMPONENT_READ_DRIFT')
            require(_windows_path_identity(path) == native_before, 'COMPONENT_PATH_DRIFT')
            require(_metadata(_path_info(root, path)) == before, 'COMPONENT_PATH_DRIFT')
            require(_windows_identity(handle) == native_before, 'COMPONENT_READ_DRIFT')
    require(_metadata(_path_info(root, path)) == before, 'COMPONENT_PATH_DRIFT')
    return {'path': rel.as_posix(), 'bytes': info.st_size, 'sha256': digest}


def read_receipt(runner, path, maximum=1024**2):
    """Reopen a bounded receipt and match the exact bytes independently hashed."""
    require(0 < _path_info(runner, path).st_size <= maximum, 'COMPONENT_RECEIPT_BOUND')
    observed = stamp(runner, path)
    require(observed['bytes'] <= maximum, 'COMPONENT_RECEIPT_BOUND')
    with path.open('rb') as stream:
        body = stream.read(maximum + 1)
    require(len(body) == observed['bytes'] and hashlib.sha256(body).hexdigest() == observed['sha256'],
            'COMPONENT_RECEIPT_DRIFT')
    return json.loads(body), observed


class ComponentCapture:
    def __init__(self, runner, work, input_binding, record, *, require_observed=False,
                 local_projection=None):
        self.runner, self.work = map(Path, (runner, work))
        require(self.runner.is_absolute() and self.runner.resolve(strict=True) == self.runner and self.work.parent == self.runner and self.work.resolve(strict=True) == self.work, 'COMPONENT_ROOT_SCOPE')
        require(isinstance(input_binding, str) and re.fullmatch(r'[a-f0-9]{64}', input_binding), 'COMPONENT_INPUT_BINDING')
        self.input_binding = input_binding
        self.record = record
        self.receipts = {}
        require(local_projection in (None, 'producer', 'consumer') and
                (local_projection is None or require_observed), 'COMPONENT_LOCAL_PROJECTION_SCOPE')
        self.local_projection = local_projection
        self.stages = {'producer': RETAINED_STAGES,
                       'consumer': (*RETAINED_STAGES, 'frontend')}.get(local_projection, STAGES)
        require(type(require_observed) is bool, 'COMPONENT_INPUT_SCOPE')
        self.require_observed = require_observed
        self.observed = None

    def bind_observed(self, evidence):
        require(self.require_observed and self.observed is None and not self.receipts, 'COMPONENT_INPUT_ORDER')
        require(evidence.get('scope') == 'OBSERVED_INPUT_EVIDENCE_ONLY' and
                evidence.get('runtimeToolchainQualified') is False and
                evidence.get('componentReuseAdmitted') is False, 'COMPONENT_OBSERVATION_SCOPE')
        fingerprints = evidence.get('componentFingerprints', {})
        require(set(fingerprints) == set(STAGES) | {'kit', 'qa'} and
                all(isinstance(v, str) and re.fullmatch(r'[a-f0-9]{64}', v) for v in fingerprints.values()), 'COMPONENT_OBSERVATION_FINGERPRINT')
        body = canonical(evidence)
        require(len(body) <= 16384, 'COMPONENT_INPUT_RECEIPT_BOUND')
        with (self.work / 'component-inputs.json').open('xb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        self.record('inputs')
        self.observed = json.loads(body)

    def verify_observed(self, evidence):
        require(self.require_observed and self.observed is not None, 'COMPONENT_INPUTS_UNVERIFIED')
        path = self.work / 'component-inputs.json'
        stamp(self.runner, path)
        require(canonical(evidence) == canonical(self.observed) == path.read_bytes(), 'COMPONENT_INPUT_DRIFT')
        return True

    def stage_binding(self, stage):
        if not self.require_observed:
            return self.input_binding
        require(self.observed is not None, 'COMPONENT_INPUTS_UNVERIFIED')
        return self.observed['componentFingerprints'][stage]

    def capture(self, stage, entries):
        self.check_order(stage)
        require(self.local_projection != 'consumer' or stage == 'frontend', 'COMPONENT_FRESH_BUILD_REFUSED')
        input_binding = self.stage_binding(stage)
        require(isinstance(entries, dict) and 0 < len(entries) <= 8192, 'COMPONENT_ENTRY_BOUND')
        rows = []
        seen = set()
        for path, expected in entries.items():
            actual = stamp(self.runner, path)
            require(actual['path'].casefold() not in seen, 'COMPONENT_DUPLICATE')
            seen.add(actual['path'].casefold())
            if expected is not None:
                require(expected == {k: actual[k] for k in ('bytes', 'sha256')}, 'COMPONENT_EXPECTED_DRIFT')
            rows.append(actual)
        rows.sort(key=lambda x: x['path'])
        total = sum(x['bytes'] for x in rows)
        require(0 < total <= MAX_BYTES, 'COMPONENT_BYTES_BOUND')
        receipt = {'schema': 1, 'stage': stage, 'inputBinding': input_binding,
                   'files': rows, 'bytes': total, 'manifestSha256': hashlib.sha256(canonical(rows)).hexdigest(),
                   'reuseAdmitted': False}
        self.save(stage, receipt, stage)
        return receipt

    def check_order(self, stage):
        require(len(self.receipts) < len(self.stages) and stage == self.stages[len(self.receipts)], 'COMPONENT_ORDER')

    def save(self, stage, receipt, event):
        path = self.work / ('component-' + stage + '.json')
        raw = canonical(receipt)
        require(len(raw) <= 1024**2, 'COMPONENT_RECEIPT_BOUND')
        with path.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.record(event)
        self.receipts[stage] = receipt

    def restore(self, stage, producer_work, producer_stamp):
        """Reobserve producer files before the adapter records a journal restore."""
        self.check_order(stage)
        require(self.local_projection == 'consumer' and stage in RETAINED_STAGES and
                producer_work.parent == self.runner and producer_work != self.work,
                'COMPONENT_RESTORE_SCOPE')
        path = producer_work / ('component-' + stage + '.json')
        receipt, observed = read_receipt(self.runner, path)
        require(observed == producer_stamp, 'COMPONENT_PRODUCER_RECEIPT_DRIFT')
        require(set(receipt) == {'schema', 'stage', 'inputBinding', 'files', 'bytes',
                                 'manifestSha256', 'reuseAdmitted'} and
                receipt['schema'] == 1 and receipt['stage'] == stage and
                receipt['inputBinding'] == self.stage_binding(stage) and
                receipt['reuseAdmitted'] is False, 'COMPONENT_RESTORE_BINDING')
        rows = receipt['files']
        require(isinstance(rows, list) and 0 < len(rows) <= 8192 and
                len({row['path'].casefold() for row in rows}) == len(rows) and
                rows == sorted(rows, key=lambda row: row['path']) and
                receipt['manifestSha256'] == hashlib.sha256(canonical(rows)).hexdigest() and
                0 < sum(row['bytes'] for row in rows) == receipt['bytes'] <= MAX_BYTES,
                'COMPONENT_RESTORE_MANIFEST')
        for row in rows:
            # Resolve each component below the same owned runner without following aliases.
            require(stamp(self.runner, self.runner / row['path']) == row, 'COMPONENT_OUTPUT_DRIFT')
        self.save(stage, receipt, 'restore-' + stage)
        return receipt

    def verify_stage(self, stage):
        require(stage in STAGES and stage in self.receipts, 'COMPONENT_STAGE_UNVERIFIED')
        receipt = self.receipts[stage]
        path = self.work / ('component-' + stage + '.json')
        reopened, observed = read_receipt(self.runner, path)
        require(reopened == receipt and observed['sha256'] == hashlib.sha256(canonical(receipt)).hexdigest(),
                'COMPONENT_RECEIPT_DRIFT')
        for row in receipt['files']:
            require(stamp(self.runner, self.runner / row['path']) == row, 'COMPONENT_OUTPUT_DRIFT')
        return receipt

    def verify_output(self, stage, path, expected):
        receipt = self.verify_stage(stage)
        path = Path(path)
        require(path.is_absolute() and path.is_relative_to(self.runner), 'COMPONENT_PATH_SCOPE')
        name = path.relative_to(self.runner).as_posix()
        rows = [row for row in receipt['files'] if row['path'] == name]
        require(len(rows) == 1 and expected == {k: rows[0][k] for k in ('bytes', 'sha256')},
                'COMPONENT_DEPENDENCY_OUTPUT')
        return True

    def verify(self):
        require(tuple(self.receipts) == self.stages, 'COMPONENTS_INCOMPLETE')
        retained = {}
        for stage in self.stages:
            receipt = self.verify_stage(stage)
            if self.local_projection is not None:
                for row in receipt['files']:
                    require(retained.setdefault(row['path'].casefold(), row) == row, 'LOCAL_RETAINED_OUTPUT_CONFLICT')
        require(sum(row['bytes'] for row in retained.values()) <= MAX_BYTES, 'LOCAL_RETAINED_BYTES_BOUND')
        return True
