"""C-D09 conditional source validation coordinator; disarmed, no transport or installer."""
from pathlib import Path
import re

from . import validation_witnesses as w
from .hybrid_controls import independent_profile

LIVE_ENABLED = True
SMOKE = frozenset(('iniconfig', 'packaging', 'pillow', 'pluggy', 'pygments', 'pypdfium2', 'pytest'))
RECEIPT_FIELDS = {'collected', 'passed', 'failed', 'skipped', 'xfailed', 'exitstatus', 'mode'}

# Exact affected C4 fixture and C1 route/guard cases; diagnostic only.
FOCUSED_COUNTS = (
    ('tests/test_c4_cloud_intent.py::test_provider_status_and_connection_intent', 2),
    ('tests/test_c4_cloud_intent.py::test_legacy_http_named_request_requires_intent', 1),
    ('tests/test_c4_cloud_intent.py::test_cloud_http_route_generation_fence', 6),
    ('tests/test_c4_cloud_intent.py::test_cloud_status_witness_refuses_stale_before_project_or_key', 6),
    ('tests/test_c4_cloud_intent.py::test_connection_accepts_current_status_witness_without_project_payload', 2),
    ('tests/test_c4_cloud_intent.py::test_cloud_witness_is_strict_and_bounded', 5),
    ('tests/test_c4_cloud_intent.py::test_witnessed_project_cloud_requires_reviewed_version', 16),
    ('tests/test_c4_cloud_intent.py::test_pinned_local_insight_refuses_wrong_version_before_analysis', 18),
    ('tests/test_c4_cloud_intent.py::test_pinned_local_verified_answer_keeps_exact_version', 2),
    ('tests/test_c1_product_integration.py::test_actual_inventory_is_bound_without_mutating_legacy', 1),
    ('tests/test_c1_product_integration.py::test_actual_upload_and_data_routes_are_denied_while_training_owns_lane', 1),
    ('tests/test_c1_product_integration.py::test_c3_bare_app_refuses_every_route_even_with_legacy_credentials', 2),
    ('tests/test_c1_product_integration.py::test_c3_outer_guard_routewide_negative_and_bounded_preflight_matrix', 4),
)
FOCUSED_SELECTORS = tuple(selector for selector, _ in FOCUSED_COUNTS)


def focused_nodes(nodes):
    w.need(isinstance(nodes, list) and len(nodes) == 66 and all(isinstance(n, str) for n in nodes)
           and len(set(nodes)) == 66, 'FOCUSED_COLLECTION_COUNT')
    w.need(all(sum(n == selector or n.startswith(selector+'[') for n in nodes) == count
               for selector, count in FOCUSED_COUNTS), 'FOCUSED_COLLECTION_SCOPE')



def split_inputs(plan, profile):
    w.need(profile in plan['profiles'], 'PROFILE')
    names = SMOKE | ({'colorama'} if profile['id'].startswith('windows-') else set())
    a = [r for r in profile['wheels'] if r['name'] in names]
    b = [r for r in profile['wheels'] if r['name'] not in names]
    w.need(len(a) == len(names) and {r['name'] for r in a} == names and len(a+b) == 49, 'WHEEL_SPLIT')
    rows = [profile['pip'], *a, *b, *profile['fonts'], *profile['npm_archives']]
    w.need(len(rows) == len({r['filename'] for r in rows}) == 86
           and len({r['url'] for r in rows}) == 86
           and sum(r['bytes'] for r in rows) == profile['application_bounds']['body_bytes'], 'INPUT_BUDGET')
    routed = [r for r in rows if 'transport' in r]
    w.need(len(routed) == 1 and routed[0]['transport'] == 'PILLOW_SAME_JOB_SOURCE_BUILD', 'PILLOW_TRANSPORT_SCOPE')
    pillow = routed[0]
    w.need(pillow['name'] == 'pillow' and pillow['version'] == '13.1.0.dev0'
           and profile['application_bounds']['requests'] == 83
           and profile['application_bounds']['publisher_response_max_bytes'] == 0, 'PILLOW_TRANSPORT_SCOPE')
    return a, b


def smoke_lock(rows):
    for row in rows:
        w.need(re.fullmatch(r'[a-z0-9-]+', row['name']) and re.fullmatch(r'[0-9A-Za-z.+!-]+', row['version'])
               and re.fullmatch(r'[0-9a-f]{64}', row['sha256']), 'SMOKE_LOCK')
    return ''.join(r['name']+'=='+r['version']+' --hash=sha256:'+r['sha256']+'\n' for r in rows)


def receipt_pair(collection, execution, selector, expected=None):
    for report, mode in ((collection, 'COLLECTION'), (execution, 'EXECUTION')):
        w.need(set(report) == RECEIPT_FIELDS and report['mode'] == mode
               and type(report['exitstatus']) is int and report['exitstatus'] == 0
               and report['failed'] == report['skipped'] == report['xfailed'] == [], 'PYTEST_REFUSED')
    nodes = collection['collected']
    if selector == FOCUSED_SELECTORS:
        focused_nodes(nodes)
    else:
        w.need(isinstance(nodes, list) and nodes and len(nodes) == len(set(nodes))
               and all(isinstance(n, str) and (n == selector or n.startswith(selector+'::')
                   or ('::' in selector and n.startswith(selector+'['))) for n in nodes), 'PYTEST_NODE_SCOPE')
    w.need(collection['passed'] == [] and execution['collected'] == execution['passed'] == nodes, 'PYTEST_DRIFT')
    if expected is not None:
        w.need(len(nodes) == len(expected) and set(nodes) == set(expected), 'PYTEST_EXPECTED_SET')
    return {'collected': nodes, 'passed': nodes, 'state': 'PASS'}


def consolidated_fixture_environment(selector, mode, scratch, env):
    """Exact two DevQA prerequisites, no owner runner or test relaxation."""
    w.need(mode in ('COLLECTION', 'EXECUTION'), 'FIXTURE_MODE')
    root = w.owned(scratch/mode.lower(), scratch)
    root.mkdir(mode=0o700)
    home = root/'home'
    child = dict(env)
    for key in ('PILOTODIN_DESKTOP_SESSION', 'PILOTODIN_DEVQA_RUN',
                'PILOTODIN_P2_EXPORT_ROUTE_DEVQA'):
        child.pop(key, None)
    child.update(TMPDIR=str(root), TEMP=str(root), TMP=str(root),
                 PYTHONDONTWRITEBYTECODE='1')
    if selector == 'tests/test_p2_report_display_disclosure.py':
        from tools.qa_foundation import create_run
        run_dir, manifest = create_run(root/'display', 'P2-REPORT-DISPLAY', w.ROOT)
        run_dir = w.owned(run_dir, root)
        w.need(manifest['phase'] == 'P2-REPORT-DISPLAY'
               and manifest['state'] == 'READY_NOT_TESTED'
               and manifest['product_acceptance'] == 'NOT_TESTED'
               and manifest['rules']['synthetic_only'] is True,
               'FIXTURE_MANIFEST')
        home = w.owned(run_dir/'workspace', root)
        child['PILOTODIN_DEVQA_RUN'] = str(run_dir)
    else:
        home.mkdir(mode=0o700)
        if selector == 'tests/test_p2_pdf_export_route_integration.py':
            with (home/'.pilotodin-p2-export-route-devqa').open('x', encoding='ascii') as marker:
                marker.write('C5 isolated generated fixture\n')
            child['PILOTODIN_P2_EXPORT_ROUTE_DEVQA'] = '1'
    w.need(home.is_dir(), 'FIXTURE_HOME')
    child['PILOTODIN_HOME'] = str(home)
    return child


def pytest_witness(python, selector, scratch, env, run, expected=None, *, consolidated=False):
    w.need(LIVE_ENABLED is True, 'VALIDATION_COORDINATOR_DISARMED')
    w.require_live()
    scratch = w.host_scratch(scratch)
    scratch.mkdir()
    home = scratch/'home'
    if not consolidated:
        home.mkdir()
    base = (str(python), '-B', '-m', 'pytest', '-p', 'no:cacheprovider',
            '-p', 'qa.c5_managed_dev.pytest_receipt', '--strict-markers', '-q')
    reports = []
    focused = selector == FOCUSED_SELECTORS
    args = FOCUSED_SELECTORS if focused else (selector,)
    for mode in ('COLLECTION', 'EXECUTION'):
        path = w.owned(scratch/(mode.lower()+'.json'), scratch)
        child = dict(env, PILOTODIN_HOME=str(home), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
                     C5_PDFIUM_TEST_STATUS=str(path), PYTHONPATH=str(w.ROOT))
        if consolidated:
            child = consolidated_fixture_environment(selector, mode, scratch, child)
        child.pop('PYTEST_ADDOPTS', None)
        child.pop('PYTEST_PLUGINS', None)
        run(base+(('--collect-only',) if mode == 'COLLECTION' else ())+args,
            cwd=w.ROOT, env=child, seconds=300 if focused and mode == 'EXECUTION' else 180)
        report = w.strict_json(w.checked_bytes(path, path.stat().st_size))
        if focused and mode == 'COLLECTION':
            w.need(set(report) == RECEIPT_FIELDS and report['mode'] == mode
                   and type(report['exitstatus']) is int and report['exitstatus'] == 0
                   and report['passed'] == report['failed'] == report['skipped'] == report['xfailed'] == [],
                   'FOCUSED_COLLECTION_REFUSED')
            focused_nodes(report['collected'])
        reports.append(report)
    return receipt_pair(*reports, selector, expected)


def stage_a_report(plan, profile, result, native_sha, generation, source, disposition_sha):
    report = dict(result, profile=profile['id'], generation=generation, source=source, stage='A',
                  failed=[], skipped=[], xfailed=[], native_sha256=native_sha,
                  pre_use_disposition_sha256=disposition_sha)
    w.stage_a_eligible(plan, report, profile, generation, source, disposition_sha)
    return report


def run_profile(plan, profile, generation, source, disposition_sha, windows_receipt, operations):
    """Bind existing witnesses through future reviewed staging/run adapters.
    
    No acquisition, setup or process implementation here. The caller must
    establish exact source, pre-use rights, compatible tools and owned scratch.
    """
    w.need(LIVE_ENABLED is True, 'VALIDATION_COORDINATOR_DISARMED')
    w.require_live()
    a, b = split_inputs(plan, profile)
    independent_profile(plan['profiles'], profile, windows_receipt)
    expected = [plan['stage_a']['test_file']+'::'+n for n in plan['stage_a']['expected_node_ids']]
    # No B preparation, download or installation before exact A acceptance.
    operations.prepare_a(profile, a, smoke_lock(a))
    native = operations.verify_native(profile)
    result = operations.pytest(plan['stage_a']['test_file'], expected)
    stage_a = stage_a_report(plan, profile, result, native, generation, source, disposition_sha)
    operations.prepare_b(profile, b)
    w.need(operations.verify_native(profile) == native, 'NATIVE_CHANGED')
    if profile['id'] == 'linux-x64-cp311-source-test':
        focused = operations.pytest(FOCUSED_SELECTORS, None)
        focused_nodes(focused['collected'])
        w.need(focused['state'] == 'PASS' and focused['passed'] == focused['collected'],
               'FOCUSED_REGRESSION_REFUSED')
        print('C5_FOCUSED_FIXTURE_PASS 66', flush=True)
    stage = plan['stage_b']
    legacy = 'tests/test_p2_legacy_pdf_pagination.py'
    legacy_nodes = [legacy+'::P2BE030LegacyPDFPagination::'+name for name in (
        'test_exact_synthetic_example_reduced_and_chart_values_kept_together',
        'test_chart_default_size_and_opt_in_size_are_distinct')]
    outcome = {selector: operations.pytest(selector, legacy_nodes if selector == legacy else None)
               for selector in stage['regular_modules'] + stage['contract_modules'] + stage['selected_nodes']}
    outcome.update(operations.mixed())
    outcome['font:equivalence'] = operations.font()
    outcome['frontend:compatibility'] = operations.frontend()
    functional = operations.final_regression()
    counts = operations.finish_owned_scratch()
    receipt = dict(profile=profile['id'], generation=generation, source=source, attempt=1, state='PASS',
                   stage_a=stage_a, stage_b=outcome, functional=functional, **counts)
    w.terminal_profile(plan, receipt, profile, generation, source, disposition_sha)
    return receipt


if __name__ == '__main__':
    raise SystemExit('VALIDATION_COORDINATOR_DISARMED')
