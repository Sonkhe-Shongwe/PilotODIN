"""QA-only diagnostic for the two exact P4 07.1 refused wheel bodies.
No acquisition, extraction, installation, path-policy changes or CLI.
Call serially in an isolated QA process; the original inspector is restored.
"""
import hashlib
import sys
from unittest.mock import patch

PINS = {
    'scipy-1.17.1-cp311-cp311-win_amd64.whl': (36607512, 'd30e57c72013c2a4fe441c2fcb8e77b14e152ad48b5464858e07e2ad9fbfceff'),
    'setuptools-84.2.1-py3-none-any.whl': (876263, 'ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2'),
}


def describe(value, origin):
    if isinstance(value, bytes):
        raw, encoding = value, 'raw-bytes'
    elif isinstance(value, str):
        raw, encoding = value.encode('utf-8', 'surrogatepass'), 'utf8-surrogatepass'
    else:
        return {'origin': origin, 'type': type(value).__name__}
    return {'origin': origin, 'encoding': encoding, 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest(), 'prefix_hex': raw[:4096].hex(),
            'truncated': len(raw) > 4096}


def observe(inspector, raw, row):
    """Return original verdict plus first exact path refusal, never a substitute pass."""
    pin = PINS.get(row.get('filename'))
    if (type(raw) is not bytes or pin is None or
            (row.get('bytes'), row.get('sha256')) != pin or
            (len(raw), hashlib.sha256(raw).hexdigest()) != pin):
        raise ValueError('DIAGNOSTIC_INPUT_IDENTITY')
    first = []
    original_name, original_classify = inspector.name, inspector.classify_entry

    def capture(value, origin, error):
        if str(error) == 'UNSAFE_PATH' and not first:
            first.append(describe(value, origin))

    def traced_name(value):
        origin = sys._getframe(1).f_code.co_name
        try:
            return original_name(value)
        except inspector.Blocked as exc:
            capture(value, origin, exc)
            raise

    def traced_classify(value, attrs):
        try:
            return original_classify(value, attrs)
        except inspector.Blocked as exc:
            capture(value, 'classify_entry', exc)
            raise

    with patch.object(inspector, 'name', traced_name), patch.object(inspector, 'classify_entry', traced_classify):
        try:
            receipt = inspector.InspectionBudget().inspect(raw, row)
        except inspector.Blocked as exc:
            return {'status': 'REFUSED', 'filename': row['filename'], 'reason': str(exc),
                    'path': first[0] if first else None}
    return {'status': 'PASS', 'filename': row['filename'], 'receipt': receipt}
