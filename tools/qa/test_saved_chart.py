"""Real guarded API -> saved Explore -> report HTML regression, synthetic only."""
import hashlib
import json
import os
from pathlib import Path
from xml.etree import ElementTree as ET
from html.parser import HTMLParser

from backend import main
from tests.fixture_http import fixture_client

EXPECTED = {'East': 240.0, 'West': 150.0}
TITLE = 'NI Browser Synthetic Report'
CSV = b'RecordID,Region,Revenue\n0001,West,120\n0002,East,240\n0003,West,180\n'


class ChartParser(HTMLParser):
    """Locate SVG in HTML but preserve original XML bytes-as-text."""
    def __init__(self, document):
        super().__init__(convert_charrefs=False)
        self.document = document
        self.line_starts = [0] + [i + 1 for i, ch in enumerate(document) if ch == '\n']
        self.svg = []
        self.current = None

    def source_offset(self):
        line, column = self.getpos()
        return self.line_starts[line - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag == 'svg':
            assert self.current is None, 'Unexpected nested SVG'
            self.current = self.source_offset()

    def handle_endtag(self, tag):
        if tag == 'svg' and self.current is not None:
            end = self.document.index('>', self.source_offset()) + 1
            self.svg.append(self.document[self.current:end])
            self.current = None


def extract_svgs(document):
    parser = ChartParser(document)
    parser.feed(document)
    parser.close()
    assert parser.current is None, 'Unclosed SVG'
    return parser.svg


def test_svg_extractor_preserves_production_markup():
    from backend.report_charts import html_chart
    import pytest

    spec = {'type': 'bar', 'x': 'Region', 'y': 'Revenue',
            'aggregation': 'median', 'note': '',
            'data': [{'label': 'East', 'value': 240.0},
                     {'label': 'West & <B>', 'value': 150.0}]}
    document = html_chart(spec)
    original = document[document.index('<svg '):document.index('</svg>') + 6]
    assert extract_svgs('<html>\n' + document + '\n</html>') == [original]
    svg = ET.fromstring(original)
    assert svg.find('title').text == 'Median of Revenue by Region'
    assert {node.find('title').text for node in svg.findall('rect')
            if node.find('title') is not None} == {'East: 240', 'West & <B>: 150'}
    assert extract_svgs(document + '\n' + document) == [original, original]
    malformed = original.replace('/>', '/></rect>', 1)
    assert malformed != original and extract_svgs(malformed) == [malformed]
    with pytest.raises(ET.ParseError):
        ET.fromstring(extract_svgs(malformed)[0])
    with pytest.raises(AssertionError, match='Unclosed SVG'):
        extract_svgs(original[:-6])
    with pytest.raises(AssertionError, match='nested SVG'):
        extract_svgs('<svg>' + original + '</svg>')


def test_saved_explore_chart_report_integrity():
    artifacts = Path(os.environ['PILOTODIN_QA_ARTIFACTS'])
    assert artifacts.is_dir() and artifacts.name == 'artifacts'

    def record(name, value):
        (artifacts / name).write_text(json.dumps(value, indent=2), encoding='utf-8')

    def call(client, method, path, expected=200, **kwargs):
        response = client.request(method, path, **kwargs)
        record('last-api.json', {'method': method, 'path': path, 'status': response.status_code,
                                 'expected_status': expected})
        assert response.status_code == expected, response.text[:1500]
        return response

    record('expected.json', EXPECTED)
    client = fixture_client(main.app)
    pid = call(client, 'POST', '/api/projects', 201,
               files={'file': ('NI_Browser_Synthetic.csv', CSV, 'text/csv')}).json()['id']
    saved = call(client, 'POST', f'/api/projects/{pid}/explore/saved', 201, json={
        'title': 'Synthetic median revenue by region', 'expected_version': 0,
        'x': 'Region', 'y': 'Revenue', 'kind': 'bar', 'aggregation': 'median',
        'bins': 12, 'correlation_method': 'pearson', 'filters': []}).json()
    record('saved-explore.json', saved)
    report = call(client, 'POST', f'/api/projects/{pid}/reports', 201, json={
        'title': TITLE, 'narrative': 'Synthetic preview marker: West and East; <safe> & evidence.',
        'evidence_ids': [saved['id']]}).json()
    record('report-before.json', report)
    rid = report['id']
    url = f'/api/reports/{rid}'
    html = call(client, 'GET', url + '/export/html?revision=1').content
    (artifacts / 'report-before.html').write_bytes(html)
    assert report['revision'] == 1 and report['project_id'] == pid
    assert len(report['evidence']) == 1
    art = report['evidence'][0]
    assert art['operation'] == 'explore_snapshot'
    assert art['params']['source_snapshot_sha256'] == saved['sha256']
    visual = art['result']['visual']
    record('chart.json', visual)
    assert visual['type'] == 'bar' and visual['aggregation'] == 'median'
    assert visual['x'] == 'Region' and visual['y'] == 'Revenue'
    assert len(visual['data']) == 2
    assert {p['label']: p['value'] for p in visual['data']} == EXPECTED
    svgs = extract_svgs(html.decode('utf-8'))
    assert len(svgs) == 1
    svg = ET.fromstring(svgs[0])
    assert svg.find('title').text == 'Median of Revenue by Region'
    assert {node.find('title').text for node in svg.findall('rect') if node.find('title') is not None} == {
        'East: 240', 'West: 150'}
    assert b'Saved chart visualization' in html and b'&lt;safe&gt;' in html
    current = call(client, 'GET', url + '?revision=1').json()
    record('report-after.json', current)
    after = call(client, 'GET', url + '/export/html?revision=1').content
    (artifacts / 'report-after.html').write_bytes(after)
    record('integrity.json', {'snapshot_before': report['content_sha256'],
                              'snapshot_after': current['content_sha256'],
                              'html_before': hashlib.sha256(html).hexdigest(),
                              'html_after': hashlib.sha256(after).hexdigest()})
    assert current['revisions'] == [1] and current['content_sha256'] == report['content_sha256']
    assert html == after
