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
    def __init__(self):
        super().__init__()
        self.svg = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == 'svg':
            self.current = []
        if self.current is not None:
            self.current.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if self.current is not None:
            self.current.append('</' + tag + '>')
            if tag == 'svg':
                self.svg.append(''.join(self.current))
                self.current = None

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)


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
    parser = ChartParser()
    parser.feed(html.decode('utf-8'))
    assert len(parser.svg) == 1
    svg = ET.fromstring(parser.svg[0])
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
