"""Generated-only BE-030 geometry proposal; no independent native enablement."""
from math import isfinite
import re


HEADINGS = ('Label', 'Value', 'Measure', 'Verified value', 'Verified observations',
            'Saved chart visualization', 'Methodology and limitations')


def _spans(text, tokens):
    if len(text) > 20000:
        raise ValueError('Character inventory cap')
    found = []
    for token in tokens:
        pattern = r'(?<![\w.])' + r'\s+'.join(map(re.escape, token.split())) + r'(?![\w.])'
        for match in re.finditer(pattern, text):
            found.append((token, match.start(), match.end()))
            if len(found) > 128:
                raise ValueError('Match cap')
    return found


def _union(boxes):
    if not boxes or any(len(b) != 4 or not all(isfinite(x) for x in b)
                        or b[0] >= b[2] or b[1] >= b[3] for b in boxes):
        raise ValueError('Invalid glyph geometry')
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def _cells(page, token):
    return [m['bounds'] for m in page['matches'] if m['token'] == token]


def _only(boxes):
    if len(boxes) != 1:
        raise ValueError('Missing or ambiguous cell')
    return boxes[0]


def _same_row(a, b):
    return (a[2] < b[0] and min(a[3], b[3]) > max(a[1], b[1])
            and abs((a[1] + a[3]) - (b[1] + b[3])) <= 4)


def require_legacy_table_geometry(pages, values):
    """Use exact token geometry, not PDF text extraction separators."""
    if [p['page'] for p in pages] != [1, 2, 3]:
        raise ValueError('Expected exactly three ordered pages')
    for p in pages:
        w, h = p['width'], p['height']
        if not (isfinite(w) and isfinite(h) and w > 0 and h > 0):
            raise ValueError('Invalid page geometry')
        for m in p['matches']:
            a = m['bounds']
            if not (len(a) == 4 and all(isfinite(x) for x in a)
                    and 0 <= a[0] < a[2] <= w and 0 <= a[1] < a[3] <= h):
                raise ValueError('Invalid token geometry')
    if any(_cells(p, 'Label') or _cells(p, 'Value') for p in pages[:2]):
        raise ValueError('Observation header on wrong page')
    p = pages[2]
    left, right = (_only(_cells(p, t)) for t in ('Label', 'Value'))
    ml, mr = (_only(_cells(p, t)) for t in ('Measure', 'Verified value'))
    chart, heading, methodology = (
        _only(_cells(p, 'Saved chart visualization')),
        _only(_cells(p, 'Verified observations')),
        _only(_cells(p, 'Methodology and limitations')))
    if not (_same_row(left, right) and _same_row(ml, mr)
            and max(ml[3], mr[3]) < chart[1] < chart[3] < heading[1]
            and heading[3] < min(left[1], right[1])):
        raise ValueError('Missing, misaligned or reordered header')
    previous = max(left[3], right[3])
    for label, value in values:
        # Chart labels are present too; only exact cells in the two table
        # columns between its header and the methodology can qualify.
        a = _only([b for b in _cells(p, label) if abs(b[0]-left[0]) <= 2
                   and max(left[3], right[3]) < b[1] < b[3] < methodology[1]])
        b = _only([b for b in _cells(p, str(value)) if abs(b[0]-right[0]) <= 2
                   and max(left[3], right[3]) < b[1] < b[3] < methodology[1]])
        if not (_same_row(a, b) and min(a[1], b[1]) > previous):
            raise ValueError('Misaligned or reordered observation row')
        previous = max(a[3], b[3])
    return True


def inspect_legacy_table_geometry(payload, values):
    """Reuse the guarded PDFium character-index path observed in run 46236260867."""
    from tools import pdf_test_inspection as inspector
    inspector._check_generated_pdf(payload)
    inspector.require_pdfium()
    import pypdfium2
    from pypdfium2 import raw as native
    tokens = tuple(dict.fromkeys((*HEADINGS, *(str(v) for row in values for v in row))))
    pages = []
    with inspector._LOCK:
        doc = pypdfium2.PdfDocument(payload)
        try:
            if len(doc) != 3:
                raise ValueError('Expected exactly three pages')
            for i in range(len(doc)):
                page = doc[i]
                try:
                    width, height, page_box = inspector._page_geometry(page)
                    tp = page.get_textpage()
                    try:
                        n = tp.count_chars()
                        if not 0 < n <= 20000:
                            raise ValueError('Character inventory cap')
                        codes = [native.FPDFText_GetUnicode(tp, k) for k in range(n)]
                        if any(not 0 < x <= 0x10ffff for x in codes):
                            raise ValueError('Invalid character inventory')
                        chars = ''.join(map(chr, codes))
                        matches = []
                        for token, start, end in _spans(chars, tokens):
                            boxes = [inspector._top_left(inspector._checked_box(tp.get_charbox(k)), page_box)
                                     for k in range(start, end) if not chars[k].isspace()]
                            matches.append({'token': token, 'bounds': _union(boxes)})
                        pages.append({'page': i+1, 'width': width, 'height': height, 'matches': matches})
                    finally:
                        tp.close()
                finally:
                    page.close()
        finally:
            doc.close()
    return require_legacy_table_geometry(pages, values)
