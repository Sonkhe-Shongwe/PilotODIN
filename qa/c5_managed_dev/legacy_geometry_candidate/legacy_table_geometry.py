"""Inert C5 proposal: exact cell-region geometry, not an adopted PDF verdict."""
from math import isfinite


def _cells(page, text):
    result = []
    for region in page.regions:
        if region.text.strip() != text:
            continue
        x0, y0, x1, y1 = region.bounds
        if not (all(isfinite(v) for v in region.bounds) and
                0 <= x0 < x1 <= page.width and 0 <= y0 < y1 <= page.height):
            raise ValueError('Invalid matching cell geometry')
        result.append(region.bounds)
    return result


def _pairs(page, left, right):
    # Distinct cells, horizontal separation and overlapping vertical extents.
    return [(a, b) for a in _cells(page, left) for b in _cells(page, right)
            if a[2] < b[0] and min(a[3], b[3]) > max(a[1], b[1])]


def require_legacy_table_geometry(pages, values):
    """Refuse ambiguous/split regions; retain exact page, row and value order.

    This is a candidate diagnostic for the existing synthetic BE-030 fixture.
    It neither normalises entire page text nor replaces the legacy test.
    """
    if len(pages) != 3:
        raise ValueError('Expected three pages')
    chart = [i for i, p in enumerate(pages) if 'Saved chart visualization' in p.text]
    if chart != [2] or 'Methodology and limitations' not in pages[2].text:
        raise ValueError('Chart or methodology page mismatch')
    headers = [(i, pair) for i, p in enumerate(pages) for pair in _pairs(p, 'Label', 'Value')]
    if len(headers) != 1 or headers[0][0] != 2:
        raise ValueError('Observation header absent, ambiguous or wrong page')
    page = pages[2]
    left, right = headers[0][1]
    metric = _pairs(page, 'Measure', 'Verified value')
    if len(metric) != 1:
        raise ValueError('Repeated metric header absent or ambiguous')
    if max(metric[0][0][3], metric[0][1][3]) >= min(left[1], right[1]):
        raise ValueError('Metric header not before observation header')
    previous = max(left[3], right[3])
    for label, value in values:
        matches = [(a, b) for a, b in _pairs(page, label, str(value))
                   if abs(a[0] - left[0]) <= 2 and abs(b[0] - right[0]) <= 2
                   and min(a[1], b[1]) > max(left[3], right[3])]
        if len(matches) != 1 or min(matches[0][0][1], matches[0][1][1]) <= previous:
            raise ValueError('Observation row absent, ambiguous, misaligned or reordered')
        previous = max(matches[0][0][3], matches[0][1][3])
    return True
