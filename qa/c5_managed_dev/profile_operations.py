"""Bind C-D09 coordinator to existing stage/witness code, not a live controller.
Acquisition and process settlement must be separately reviewed and supplied.
"""
import hashlib
import os
from pathlib import Path

from . import validation_coordinator as c, validation_witnesses as w, python_stage as p, functional_regression as final
from .hybrid_controls import independent_profile, pillow_first

LIVE_ENABLED = True
DISPOSITION_PIN = 'b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754'
SOURCE_PIN = '81eba471a933135037a4a90d0ee81a0e12f96926'


def disposition(raw, plan, profile, source, generation):
    w.need(DISPOSITION_PIN is not None and w.blob(raw) == DISPOSITION_PIN, 'DISPOSITION_UNRESOLVED')
    doc = w.strict_json(raw)
    w.need(doc['status'] == 'REVIEWED_INTERNAL_HOSTED_USE'
           and doc['manifest_blob'] == w.MANIFEST_PIN and doc['source'] == SOURCE_PIN
           and doc['generation'] == generation and doc['redistribution'] == 'NOT_AUTHORISED', 'DISPOSITION_SCOPE')
    d = doc['profiles'][profile['id']]
    rows = [profile['pip'], *profile['wheels'], *profile['fonts'], *profile['npm_archives']]
    w.need(set(d['archives']) == {r['filename'] for r in rows}, 'DISPOSITION_SET')
    for row in rows:
        a = d['archives'][row['filename']]
        key = 'sha512' if 'sha512' in row else 'sha256' if 'sha256' in row else 'git_blob_sha1'
        # Admission binds identity and independently reviewed decisions, not a
        # fictional completed staging result. No held decision authorises use.
        w.need(a[key] == row[key] and all(a[k]==row[k] for k in ('sha256','sha512') if k in row), 'DISPOSITION_ARCHIVE')
        w.need(all(a[k] in ('REVIEWED','HELD') for k in ('use','security','licence_use')),
               'DISPOSITION_DECISION')
        w.need(a['notice_disposition'] in ('RETAINED_REQUIRED_NOTICES',
               'REVIEWED_NO_APPLICABLE_NOTICE','HELD'), 'DISPOSITION_NOTICE')
        if key == 'git_blob_sha1':
            w.need(p.SHA256.fullmatch(a['measured_sha256']), 'FONT_HASH')
    w.need(d['runner_reviewed'] is True and d['network_scope'] == 'EXACT_APPROVED_ENDPOINTS_ONLY'
           and d['interpreter']['version'] == profile['python'] and d['interpreter']['licence_use'] == 'REVIEWED'
           and d['font_equivalence'] == 'REVIEWED_PINNED_SIX_FILES'
           and d['font_coverage_expected'] == w.COVERAGE, 'DISPOSITION_TOOLS')
    return d, hashlib.sha256(raw).hexdigest()


def require_stage_use(reviewed, rows):
    """One explicit, finite pre-use decision per input; do not infer rights."""
    held = []
    for row in rows:
        name = row['filename']
        a = reviewed['archives'][name]
        if not (a['use'] == a['security'] == a['licence_use'] == 'REVIEWED'
                and a['notice_disposition'] in ('RETAINED_REQUIRED_NOTICES',
                                               'REVIEWED_NO_APPLICABLE_NOTICE')):
            held.append(name)
    w.need(not held, 'PRE_USE_HELD: ' + ', '.join(held))


def verify_staged_archive(path, row, decision):
    """Use standard ZIP/tar readers for exact metadata and required notice bytes.
    Only independently reviewed conditions may be confirmed by staging.
    No extraction or code execution. Existing transfer and pip/npm pins stay.
    """
    import zipfile
    import tarfile
    path = Path(path)
    require_stage_use({'archives': {row['filename']: decision}}, [row])
    if 'git_blob_sha1' in row:
        w.checked_bytes(path, row['bytes'], decision['measured_sha256'], row['git_blob_sha1'])
        return
    from .notice_policy import primary_notice_candidates
    def verify_notice_policy(files,read):
        # A source-based use decision is not a claim of previously staged bytes.
        # Validate required primary notice presence and independently pinned notice bytes.
        candidates=primary_notice_candidates(row, decision, files)
        if decision.get('require_primary_notice'):
            w.need(bool(candidates),'STAGED_PRIMARY_NOTICE_MISSING')
            w.need(any(bool(read(n,8*1024**2)) for n in candidates),'STAGED_PRIMARY_NOTICE_EMPTY')
        expected=decision.get('expected_primary_notice_sha256')
        if expected:
            w.need(p.SHA256.fullmatch(expected) is not None and any(hashlib.sha256(read(n,8*1024**2)).hexdigest()==expected for n in candidates),'STAGED_PRIMARY_NOTICE_HASH')
    if 'sha512' not in row:
        p.file_digest(path, row)
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            w.need(0 < len(infos) <= 50000 and
                   sum(i.file_size for i in infos) <= 512*1024**2, 'STAGED_ZIP_BOUNDS')
            files = {i.filename: i for i in infos if not i.is_dir()}
            w.need(len(files) == sum(not i.is_dir() for i in infos), 'STAGED_ZIP_DUPLICATE')
            def read(name, cap):
                info = files[name]
                w.need(0 < info.file_size <= cap and not info.flag_bits & 1, 'STAGED_MEMBER_CAP')
                return archive.read(info)
            verify_notice_policy(files,read)
            names = [n for n in files if n.endswith('.dist-info/METADATA')]
            expected = row.get('metadata_sha256') or decision.get('wheel_expectation', {}).get('metadata_sha256')
            w.need(len(names) == 1 and p.SHA256.fullmatch(expected or '') is not None
                   and hashlib.sha256(read(names[0],2*1024**2)).hexdigest() == expected,
                   'STAGED_WHEEL_METADATA')
            from email.parser import BytesParser
            metadata = BytesParser().parsebytes(read(names[0],2*1024**2))
            for name in metadata.get_all('License-File', []):
                prefix = names[0].rsplit('/',1)[0]
                matches = [n for n in (prefix+'/licenses/'+name,prefix+'/'+name) if n in files]
                w.need(len(matches)==1 and bool(read(matches[0],8*1024**2)), 'STAGED_DECLARED_NOTICE')
            for name, digest in decision.get('required_notice_sha256', {}).items():
                w.need(name in files and p.SHA256.fullmatch(digest) is not None
                       and hashlib.sha256(read(name,8*1024**2)).hexdigest()==digest,
                       'STAGED_NOTICE_HASH')
    else:
        raw = w.checked_bytes(path, row['bytes'])
        w.need(hashlib.sha512(raw).hexdigest()==row['sha512'] and ('sha256' not in row or hashlib.sha256(raw).hexdigest()==row['sha256']), 'STAGED_NPM_HASH')
        with tarfile.open(path, 'r:gz') as archive:
            infos = archive.getmembers()
            w.need(0<len(infos)<=50000 and sum(i.size for i in infos)<=512*1024**2, 'STAGED_TAR_BOUNDS')
            files = {i.name:i for i in infos if i.isfile()}
            w.need(len(files)==sum(i.isfile() for i in infos) and all(i.isfile() or i.isdir() for i in infos),
                   'STAGED_TAR_MEMBERS')
            def read(name, cap):
                info=files[name]
                w.need(0<info.size<=cap,'STAGED_MEMBER_CAP')
                with archive.extractfile(info) as stream:
                    return stream.read(cap+1)
            verify_notice_policy(files,read)
            types_roots = {'node_modules/@types/estree': 'estree',
                           'node_modules/@types/react': 'react',
                           'node_modules/@types/react-dom': 'react-dom'}
            prefix = 'package'
            if row['id'] in types_roots:
                roots = set()
                for info in infos:
                    parts = info.name.split('/')
                    w.need(all(x not in ('', '.', '..') and ':' not in x and chr(92) not in x
                               for x in parts), 'STAGED_TAR_PATH')
                    roots.add(parts[0])
                w.need(len(roots) == 1 and roots <= {'package', types_roots[row['id']]},
                       'STAGED_TYPES_ROOT')
                prefix = next(iter(roots))
            meta=w.strict_json(read(prefix+'/package.json',2*1024**2))
            w.need(meta['version']==row['version'] and meta['name']==row['id'].removeprefix('node_modules/')
                   and meta.get('license')==row['declared_license'],
                   'STAGED_NPM_METADATA')
            for name,digest in decision.get('required_notice_sha256',{}).items():
                w.need(name in files and p.SHA256.fullmatch(digest) is not None
                       and hashlib.sha256(read(name,8*1024**2)).hexdigest()==digest,
                       'STAGED_NOTICE_HASH')


class ProfileOperations:
    """Concrete callback binding; future host adapter supplies verified transport/run.

    Scratch is an exclusive TemporaryDirectory. On any exception the owner must
    confirm all command descendants settled before cleanup. This class does not
    certify process isolation, origin or the authority of injected callbacks.
    """
    def __init__(self, profile, reviewed, scratch, env, interpreter, node, npm_cli,
                 acquire, run, frontend_copy, cleanup, runtime_lock=None):
        w.need(LIVE_ENABLED is True, 'PROFILE_ADAPTER_DISARMED')
        w.require_live()
        p.require_live()
        self.profile, self.reviewed = profile, reviewed
        self.scratch, self.env = w.host_scratch(scratch), env
        self.interpreter, self.node, self.npm_cli = interpreter,node,npm_cli
        self.acquire, self.run, self.frontend_copy, self.cleanup = acquire,run,frontend_copy,cleanup
        self.pip_meta = reviewed['archives'][profile['pip']['filename']]['wheel_expectation']['metadata_sha256']
        self.house = self.scratch/'wheels'; self.house.mkdir()
        self.pip_dir = self.scratch/'pip'; self.pip_dir.mkdir()
        self.extra = self.scratch/'extra'; self.extra.mkdir()
        self.counter = 0
        self.cleanup_attempted = False
        self.rows = []
        self.python = None
        self.runtime_lock = runtime_lock

    def prepare_a(self, profile, rows, lock_text):
        w.need(profile == self.profile and self.python is None, 'STAGE_A_STATE')
        pip = self.pip_dir/profile['pip']['filename']
        require_stage_use(self.reviewed, [profile['pip'], *rows])
        first, remaining = pillow_first(rows)
        self._wheels(first)
        self.acquire(profile['pip'],pip)
        verify_staged_archive(pip,profile['pip'],self.reviewed['archives'][profile['pip']['filename']])
        self._wheels(remaining)
        self.python = p.bootstrap_python(self.interpreter,pip,profile,self.pip_meta,self.scratch,self.env,self.run)
        lock = self.scratch/'smoke-lock.txt'
        with lock.open('x',encoding='ascii') as f:
            f.write(lock_text)
        p.resolve_install(self.python,self.rows,lock,self.house,self.scratch,self.env,self.pip_meta,self.run)
        if self.runtime_lock is not None:
            from .pillow_source_binding import check_installed
            check_installed(self.python,self.scratch,self.env,self.run)

    def _wheels(self, rows):
        for row in rows:
            path = self.house/row['filename']
            w.need(not path.exists(), 'WHEEL_ALREADY_STAGED')
            self.acquire(row,path)
            verify_staged_archive(path,row,self.reviewed['archives'][row['filename']])
            self.rows.append(row)

    def prepare_b(self, profile, rows):
        w.need(profile == self.profile and self.python is not None, 'STAGE_B_STATE')
        require_stage_use(self.reviewed, rows)
        p.exact_inventory(self.python,self.rows,self.scratch,self.env,self.pip_meta,self.run)
        self._wheels(rows)
        source = w.ROOT/'backend/locks'/(profile['id']+'.txt')
        raw = p.check_lock(self.runtime_lock if self.runtime_lock is not None else source.read_bytes(),profile)
        lock = self.scratch/'full-lock.txt'
        with lock.open('xb') as f:
            f.write(raw)
        p.resolve_install(self.python,self.rows,lock,self.house,self.scratch,self.env,self.pip_meta,self.run)
        p.reportlab_preuse(self.python,self.scratch,self.env,self.run)

    def verify_native(self, profile):
        w.need(profile == self.profile, 'PROFILE_IDENTITY')
        return p.verify_loaded_native(self.python,profile,self.scratch,self.env,self.run)

    def pytest(self, selector, expected):
        self.counter += 1
        return c.pytest_witness(self.python,selector,self.scratch/('pytest-'+str(self.counter)),self.env,self.run,expected,consolidated=True)

    def mixed(self):
        return w.mixed_witness(self.python,self.scratch/'mixed-worker',self.env,self.run)

    def font(self):
        require_stage_use(self.reviewed, self.profile['fonts'])
        for row in self.profile['fonts']:
            self.acquire(row,self.extra/row['filename'])
            verify_staged_archive(self.extra/row['filename'],row,self.reviewed['archives'][row['filename']])
        return w.font_witness(self.profile['id'],self.python,self.scratch,self.env,
                              self.reviewed,self.profile['fonts'],self.extra,self.run)

    def frontend(self):
        require_stage_use(self.reviewed, self.profile['npm_archives'])
        for row in self.profile['npm_archives']:
            self.acquire(row,self.extra/row['filename'])
            verify_staged_archive(self.extra/row['filename'],row,self.reviewed['archives'][row['filename']])
        work = self.frontend_copy(self.scratch/'source'/'frontend')
        self.work = work
        return w.frontend_witness(self.profile['id'],self.node,self.npm_cli,work,self.scratch,
                                  self.env,self.profile['npm_archives'],self.extra,self.reviewed,self.run)

    def final_regression(self):
        return final.execute(self.profile['id'],self.python,self.node,self.work,self.scratch,
                             self.env,self.reviewed,self.run)

    def finish_owned_scratch(self):
        w.need(not self.cleanup_attempted, 'CLEANUP_ALREADY_ATTEMPTED')
        self.cleanup_attempted = True
        result = self.cleanup()
        w.need(not self.scratch.exists() and result['cleanup'] == 'OWNED_SCRATCH_REMOVED', 'SCRATCH_CLEANUP')
        return result


def run_profile(raw_plan, raw_disposition, profile_id, source, generation, windows_receipt, **adapters):
    w.need(LIVE_ENABLED is True and SOURCE_PIN is not None
           and os.environ.get('C5_BASE_SOURCE_SHA') == SOURCE_PIN
           and os.environ.get('C5_EXECUTION_SOURCE_SHA') == source, 'PROFILE_ADAPTER_DISARMED')
    # SOURCE_PIN names the immutable pre-activation parent; the reviewed live
    # workflow pins the actual execution checkout SHA separately. The driver
    # verifies both actual Git identities before invoking this adapter.
    w.require_live()
    plan = w.read_plan(raw_plan)
    profile, = [x for x in plan['profiles'] if x['id'] == profile_id]
    reviewed, sha = disposition(raw_disposition,plan,profile,source,generation)
    independent_profile(plan['profiles'], profile, windows_receipt)
    operations = ProfileOperations(profile,reviewed,**adapters)
    try:
        return c.run_profile(plan,profile,generation,source,sha,windows_receipt,operations)
    finally:
        if operations.scratch.exists() and not operations.cleanup_attempted:
            # The supplied cleanup adapter must refuse removal until child settlement.
            operations.finish_owned_scratch()


if __name__ == '__main__':
    raise SystemExit('PROFILE_ADAPTER_DISARMED')
