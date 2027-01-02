"""Exact PDFium primary notice recognition for reviewed C5 wheels."""
import re


def primary_notice_candidates(row, decision, files):
    candidates = [n for n in files if re.fullmatch(
        r'(?:license|licence|copying|ofl|notice)(?:[._-].*)?',
        n.rsplit('/', 1)[-1], re.I)]
    if row.get('name') != 'pypdfium2' or row.get('version') != '5.15.2':
        return candidates
    prefix = 'pypdfium2-5.15.2.dist-info/licenses/LICENSES/'
    primary = {prefix + name for name in ('Apache-2.0.txt', 'BSD-3-Clause.txt', 'CC-BY-4.0.txt')}
    pins = decision.get('required_notice_sha256', {})
    if (row.get('sha256') != decision.get('sha256') or
            len(pins) != 37 or not primary <= pins.keys() or
            not all(re.fullmatch(r'[0-9a-f]{64}', pins[n]) for n in primary) or
            not primary <= files.keys()):
        raise ValueError('STAGED_PDFIUM_PRIMARY_NOTICE_BINDING')
    return sorted(primary)
