"""Bounded synthetic pytest failure locations; never emit exception messages."""
import json
import os
from pathlib import Path

import pytest

_ALLOWED = frozenset({'AssertionError', 'Failed', 'OperationalError', 'IntegrityError',
                      'KeyError', 'TypeError', 'ValueError', 'RuntimeError',
                      'AttributeError', 'TimeoutError', 'OSError'})
_failures = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if not report.failed or len(_failures) >= 32:
        return
    category = 'OTHER'
    line = 0
    if call.excinfo is not None:
        name = call.excinfo.type.__name__
        category = name if name in _ALLOWED else 'OTHER'
        for entry in reversed(list(call.excinfo.traceback)):
            if str(entry.path) == str(item.path):
                n = entry.lineno + 1
                if type(n) is int and 1 <= n <= 10000:
                    line = n
                break
    _failures.append({'node': item.nodeid, 'phase': report.when,
                      'line': line, 'category': category})


def pytest_sessionfinish(session, exitstatus):
    destination = os.environ.get('P4_PERSISTENT_FAILURE_WITNESS')
    if not destination:
        return
    target = Path(destination)
    raw = json.dumps(_failures, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    if not target.is_absolute() or len(raw) > 16384:
        raise RuntimeError('P4_FAILURE_WITNESS_BOUND')
    with target.open('xb') as out:
        out.write(raw)
