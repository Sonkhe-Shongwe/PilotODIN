"""Explicit pytest status hook for the detached staged executor.

No native dependency import or package acquisition. Loaded only by a future
authorised executor. Record node IDs and statuses, never captured output.
"""
import json
import os
from pathlib import Path

_collected = []
_reports = {}
_errors = False
_subtests = set()


# Only fixed labels from the generated legacy fixture are public.
_LEGACY_PATH = 'tests/test_p2_legacy_pdf_pagination.py'
_LEGACY_NODES = {
    _LEGACY_PATH+'::P2BE030LegacyPDFPagination::test_exact_synthetic_example_reduced_and_chart_values_kept_together': 'PAGINATION',
    _LEGACY_PATH+'::P2BE030LegacyPDFPagination::test_chart_default_size_and_opt_in_size_are_distinct': 'CHART_SIZE',
}
_LEGACY_LINES = {
    'PAGINATION': {110:'RELEASE_STATUS',111:'RELEASE_PINS',112:'RELEASE_REFERENCE',
                   113:'FIXTURE',114:'RENDER',115:'PDF_SIGNATURE',116:'INSPECTION',
                   117:'PAGE_COUNT',119:'NONBLANK',128:'REQUIRED_TEXT',131:'CHART_PAGE',
                   134:'TABLE_GEOMETRY',135:'METHODOLOGY',136:'PAGE_LABELS',137:'PAGE_LABELS'},
    'CHART_SIZE': {140:'VISUAL_SPEC',141:'SPEC_PRESENT',142:'DEFAULT_HEIGHT',
                   143:'COMPACT_HEIGHT',145:'POINT_ORDER_VALUES'},
}
_legacy_failures = []


def legacy_failure_marker(report):
    if report.outcome != 'failed' or report.when not in ('setup','call','teardown'):
        return None
    node = _LEGACY_NODES.get(report.nodeid)
    if node is None:
        return None
    code = 'UNKNOWN'
    trace = getattr(report, 'longrepr', None)
    locations = [getattr(trace, 'reprcrash', None)]
    entries = getattr(getattr(trace, 'reprtraceback', None), 'reprentries', ())
    locations.extend(getattr(entry, 'reprfileloc', None) for entry in reversed(entries))
    for loc in locations:
        path = getattr(loc, 'path', None)
        lineno = getattr(loc, 'lineno', None)
        if isinstance(path, str) and type(lineno) is int:
            path = path.replace('\\', '/')
            if path == _LEGACY_PATH or path.endswith('/'+_LEGACY_PATH):
                code = _LEGACY_LINES[node].get(lineno, 'UNKNOWN')
                if code != 'UNKNOWN':
                    break
    return 'C5_LEGACY_FAILURE '+node+' '+report.when.upper()+' '+code


def is_legacy_failure_marker(line):
    if not isinstance(line, str) or len(line)>96:
        return False
    parts = line.split(' ')
    return (len(parts)==4 and parts[0]=='C5_LEGACY_FAILURE'
            and parts[1] in _LEGACY_LINES and parts[2] in ('SETUP','CALL','TEARDOWN')
            and parts[3] in {'UNKNOWN', *_LEGACY_LINES[parts[1]].values()})


def pytest_collection_finish(session):
    _collected[:] = [item.nodeid for item in session.items]


def pytest_collectreport(report):
    global _errors
    if report.failed or report.skipped:
        _errors = True


def pytest_internalerror(excrepr, excinfo):
    global _errors
    _errors = True


def pytest_runtest_logreport(report):
    from _pytest.subtests import SubtestReport
    if isinstance(report, SubtestReport) and report.when == 'call' and report.outcome == 'passed' and not hasattr(report, 'wasxfail'):
        _subtests.add(report.nodeid)
        return
    marker = legacy_failure_marker(report)
    if marker is not None and marker not in _legacy_failures and len(_legacy_failures)<6:
        _legacy_failures.append(marker)
    _reports.setdefault(report.nodeid, []).append(
        (report.when, report.outcome, hasattr(report, "wasxfail")))


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("C5_PDFIUM_TEST_STATUS")
    if not path:
        return
    passed, failed, skipped, xfailed = [], [], [], []
    collection_only = bool(getattr(getattr(getattr(session, "config", None), "option", None),
                                   "collectonly", False))
    for node in (() if collection_only else _collected):
        reports = _reports.get(node, [])
        if any(x[2] for x in reports):
            xfailed.append(node)
        elif any(x[1] == "skipped" for x in reports):
            skipped.append(node)
        elif reports == [("setup", "passed", False), ("call", "passed", False),
                         ("teardown", "passed", False)]:
            passed.append(node)
        else:
            failed.append(node)
    if _errors or (set(_reports) | _subtests) - set(_collected) or (collection_only and (_reports or _subtests)):
        failed.append("SESSION_OR_COLLECTION_FAILURE")
    payload = {"collected": _collected, "passed": passed, "failed": failed,
               "skipped": skipped, "xfailed": xfailed, "exitstatus": int(exitstatus),
               "mode": "COLLECTION" if collection_only else "EXECUTION"}
    raw = json.dumps(payload, ensure_ascii=True, sort_keys=True).encode("ascii")
    target = Path(path)
    if not target.is_absolute() or len(raw) > 4 * 1024**2:
        raise RuntimeError("PYTEST_STATUS_BOUND")
    with target.open("xb") as out:
        out.write(raw)
    for marker in _legacy_failures:
        print("\n"+marker, flush=True)
