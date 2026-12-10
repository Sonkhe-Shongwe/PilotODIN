"""Bounded diagnosis and candidate-only policy for one exact setuptools wheel.
Names are supplied by the strict central directory parser, not extracted.
"""
import hashlib
import re
import exact_windows_wheel_paths as exact

KEYS = ('filename', 'bytes', 'sha256', 'metadata_sha256')
MAX_CONFLICTS = 256
MAX_REPORT_BYTES = 65536
VENDOR = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.+-]*-[A-Za-z0-9][A-Za-z0-9_.+-]*\.dist-info', re.ASCII)

def bound(expected):
    return tuple(expected.get(k) for k in KEYS) == exact.SETUPTOOLS

def inventory(all_paths, distinfo):
    paths = set(all_paths)
    controls = {distinfo + '/' + x for x in ('METADATA', 'WHEEL', 'RECORD')}
    missing = sorted(controls - paths)
    foreign = sorted(p for p in paths if p.split('/')[0].lower().endswith('.dist-info')
                     and not p.startswith(distinfo + '/'))
    nested = sorted(p for p in paths if any(x.lower().endswith('.dist-info') for x in p.split('/')[1:]))
    encoded = '\n'.join(nested + foreign + missing).encode('ascii')
    complete = len(nested) + len(foreign) + len(missing) <= MAX_CONFLICTS and len(encoded) <= MAX_REPORT_BYTES
    return {'missing': missing if complete else [], 'foreign': foreign if complete else [],
            'nested': nested if complete else [], 'nested_count': len(nested),
            'foreign_count': len(foreign), 'missing_count': len(missing), 'complete': complete,
            'inventory_sha256': hashlib.sha256(encoded).hexdigest()}

def vendored(path):
    parts = path.split('/')
    return (len(parts) >= 4 and parts[:2] == ['setuptools', '_vendor']
            and VENDOR.fullmatch(parts[2]) is not None
            and not any(x.lower().endswith('.dist-info') for x in parts[3:]))

def allowed(report, expected):
    return (report['complete'] and not report['missing_count'] and not report['foreign_count']
            and (not report['nested_count'] or
                 (bound(expected) and all(vendored(p) for p in report['nested']))))
