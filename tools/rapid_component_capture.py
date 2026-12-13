"""Exact same-job component handoff evidence; no restore or execution authority."""
import hashlib
import json
import os
import re
import stat
from pathlib import Path

STAGES = ('frontend', 'engine', 'runtime', 'resources')
MAX_BYTES = 8 * 1024**3


def require(ok, code):
    if not ok:
        raise RuntimeError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def stamp(root, path):
    path = Path(path)
    require(path.is_absolute() and path.is_relative_to(root), 'COMPONENT_PATH_SCOPE')
    rel = path.relative_to(root)
    require(rel.parts and all(re.fullmatch(r'[A-Za-z0-9_.@+ -]+', p) and p not in ('.', '..') for p in rel.parts), 'COMPONENT_PATH_SCOPE')
    cursor = root
    for part in rel.parts:
        cursor = cursor / part
        info = cursor.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400, 'COMPONENT_ALIAS')
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= MAX_BYTES, 'COMPONENT_FILE_SCOPE')
    keys = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    before = tuple(getattr(info, k) for k in keys)
    with path.open('rb') as stream:
        require(tuple(getattr(os.fstat(stream.fileno()), k) for k in keys) == before, 'COMPONENT_OPEN_DRIFT')
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        require(tuple(getattr(os.fstat(stream.fileno()), k) for k in keys) == before, 'COMPONENT_READ_DRIFT')
    require(tuple(getattr(path.lstat(), k) for k in keys) == before and path.resolve(strict=True) == path, 'COMPONENT_PATH_DRIFT')
    return {'path': rel.as_posix(), 'bytes': info.st_size, 'sha256': digest}


class ComponentCapture:
    def __init__(self, runner, work, input_binding, record, *, require_observed=False):
        self.runner, self.work = map(Path, (runner, work))
        require(self.runner.is_absolute() and self.runner.resolve(strict=True) == self.runner and self.work.parent == self.runner and self.work.resolve(strict=True) == self.work, 'COMPONENT_ROOT_SCOPE')
        require(isinstance(input_binding, str) and re.fullmatch(r'[a-f0-9]{64}', input_binding), 'COMPONENT_INPUT_BINDING')
        self.input_binding = input_binding
        self.record = record
        self.receipts = {}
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
        require(len(self.receipts) < len(STAGES) and stage == STAGES[len(self.receipts)], 'COMPONENT_ORDER')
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
        path = self.work / ('component-' + stage + '.json')
        raw = canonical(receipt)
        require(len(raw) <= 1024**2, 'COMPONENT_RECEIPT_BOUND')
        with path.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.record(stage)
        self.receipts[stage] = receipt
        return receipt

    def verify_stage(self, stage):
        require(stage in STAGES and stage in self.receipts, 'COMPONENT_STAGE_UNVERIFIED')
        receipt = self.receipts[stage]
        path = self.work / ('component-' + stage + '.json')
        stamp(self.runner, path)
        require(path.read_bytes() == canonical(receipt), 'COMPONENT_RECEIPT_DRIFT')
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
        require(tuple(self.receipts) == STAGES, 'COMPONENTS_INCOMPLETE')
        for stage in STAGES:
            self.verify_stage(stage)
        return True
