"""Functional command binding for DEV-VM-01, still disarmed.
Uses the existing reviewed profile operations and run callback. No transport,
installation permission, workflow activation or browser fallback is provided.
"""
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat

from . import final_witnesses as final, validation_witnesses as w

LIVE_ENABLED = True
BACKEND = (
    "tests/test_p4_target_opportunities.py",
    "tests/test_p4_bike_public_import.py",
    "tests/test_p4_bike_time_readiness.py",
    "tests/test_p4_bike_categorical_readiness.py",
    "tests/test_p4_target_business_context.py",
    "tests/test_p4_prediction_timing_review.py",
    "tests/test_p4_two_axis_evidence.py",
    "tests/test_p4_review_queue.py",
    "tests/test_p4_manual_target_inspection.py",
    "tests/test_p4_queue_resource_bounds.py",
    "tests/test_p4_consolidated_acceptance.py",
    "tests/test_p4_r03_worker_comparison.py",
    "tests/test_p4_r03_verified_answers.py",
    "tests/test_build_e_autonomous_investigations.py",
    "tests/test_p1_resource_admission.py",
    "tests/test_p4_phase_exit_matrix.py",
    "tests/test_p4_native_acceptance_kit.py",
    "tests/test_p4_n12_trace.py",
    "tests/test_p4_n12_same_capture_restore.py",
    "tests/test_p4_n12_webview_replay.py",
    "tests/test_p4_r06_prospective_fingerprint.py",
    "tests/test_p4_n12_worker_scratch_source.py",
    "tests/test_p4_n12_app_build.py",
    "tests/test_p4_n12_mutation_triage.py",
    "tests/test_p4_n12_ambient_local_candidate.py",
    "tests/test_p4_n12_app_journey.py",
    "tests/test_p4_n12_app_lifetime.py",
    "tests/test_p4_n12_no_cdp_fileio_review.py",
    "tests/test_p4_n12_lifetime_control.py",
    "tests/test_p4_n12_lifetime_etw.py",
    "tests/test_p4_n12_exit_corroboration.py",
    "tests/test_p4_n12_egress.py",
    "tests/test_p4_n12_journey_diagnostics.py",
    "tests/test_p4_n12_webview_storage.py",
    "tests/test_p4_n12_no_cdp_native_path.py",
    "tests/test_p4_n12_no_cdp_lifecycle.py",
    "tests/test_p4_n12_no_cdp_main_window.py",
    "tests/test_p4_n12_no_cdp_browser_identity.py",
    "tests/test_p4_n12_no_cdp_child_handles.py",
    "tests/test_p4_n12_private_child_pipe.py",
    "tests/test_p4_n12_source_evidence_map.py",
    "tests/test_p4_n12_no_cdp_log_witness.py",
    "tests/test_p4_n12_calibration_socket_pair.py",
    "tests/test_p4_n12_protected_fixture_contract.py",
    "tests/test_p4_n12_product_tree_isolation_review.py",
    "tests/test_p4_n12_webview_storage_mechanism_map.py",
    "tests/test_p4_n12_fileio_identity_join.py",
    "tests/test_p4_n12_token_capability_preflight.py",
    "tests/test_p4_n12_tmp_debugger_fixture.py",
    "tests/test_p4_n12_procmon_environment_control.py",
    "tests/test_p4_installer_provenance.py",
    "tests/test_c5_build_input_preflight.py",
    "tests/test_explore_linked_filters.py",
    "tests/test_c4_cloud_intent.py",
)
NODE = (
    "frontend/tests/p4-target-opportunities-contracts.test.cjs",
    "frontend/tests/p4-business-context-contracts.test.cjs",
    "frontend/tests/p4-prediction-timing-contracts.test.cjs",
    "frontend/tests/p4-two-axis-contracts.test.cjs",
    "frontend/tests/p4-review-queue-contracts.test.cjs",
    "frontend/tests/ml-a3-feature-preparation.test.cjs",
    "frontend/tests/p4-75-selected-feature-budget.test.cjs",
    "frontend/tests/p1-primary-button-edit-markers.test.cjs",
    "frontend/tests/p4-native-dev-isolation.test.cjs",
    "frontend/tests/c5-npm-lock.test.cjs",
    "frontend/tests/a4-native-smoke-runner.test.cjs",
    "frontend/tests/desktop-ai-boundaries.test.cjs",
    "frontend/tests/p1-resource-settings.test.cjs",
    "frontend/e2e/p4-72-cdp-target-classifier.test.mjs",
    "frontend/e2e/p4-73-cdp-target-discovery.test.mjs",
    "frontend/e2e/p4-n12-native-close-readiness.test.mjs",
    "frontend/e2e/p4-n12-app-lifetime-ready.test.mjs",
    "frontend/e2e/p4-n12-native-cases.test.mjs",
    "frontend/tests/linked-analytics-filters.test.cjs",
)
WINDOWS_ENTRYPOINTS = (
    "desktop/Build_Windows_Installer.ps1",
    "desktop/Verify_Frontend_Windows.ps1",
    "tools/Verify_A4_Native_Windows.ps1",
    "tools/Verify_P2_Native_Export_Local.ps1",
    "desktop/Verify_Installed_PilotODIN.ps1",
    "desktop/Build_Python_Sidecar.ps1",
    "desktop/Stage_Pinned_Offline_AI.ps1",
    "desktop/Stage_Bundled_Inference.ps1",
)
WINDOWS = ('windows:dev-compatibility','windows:npm-installed','windows:parse-entrypoints',
           'windows:guard-fixtures','windows:bundle-refusals','windows:local-numerical',
           'windows:owned-processes','rust:object')
LINUX = ('linux:historical-graph','linux:inventory','linux:writer-lease','linux:compile',
         'linux:backend-regression','linux:bundle-refusals','linux:node-contracts','rust:compile','rust:execute',
         'browser:intercepted','browser:p1-import','browser:p1-quality','browser:p1-projects',
         'browser:p1-export','browser:p4')
BROWSER_KEYS = LINUX[-6:]
MOUNTED = frozenset((
 'C5 mounted local assistant rejects mismatched scope/version and binds continuation',
 'C5 mounted local overview rejects mismatched scope/version and binds continuation',
 'C5 mounted local assistant discards delayed response after leaving and reopening its view',
 'C5 mounted local assistant discards a delayed continuation across dataset versions',
 'C5 mounted local overview discards a delayed continuation across dataset versions',
))
CLOUD = frozenset((
 'C4 mounted consent requires explicit confirmation and a reviewed witness in both panels',
 'C4 mounted consent revocation in a second renderer suppresses an in-flight response',
 'C4 mounted consent keeps a newer assistant draft after a delayed successful response',
 'C4 mounted consent catches missed witness changes and mismatched cloud responses',
))


def expected_keys(profile_id):
    if profile_id == 'windows-x64-cp311-source-test':
        return WINDOWS
    w.need(profile_id == 'linux-x64-cp311-source-test','FUNCTIONAL_PROFILE')
    return LINUX


def browser_nodes(raw, executed):
    doc = w.strict_json(raw)
    nodes = []
    def visit(suite):
        for spec in suite.get('specs', []):
            for test in spec['tests']:
                w.need(test['expectedStatus']=='passed','BROWSER_EXPECTED_STATUS')
                if executed:
                    w.need(test['status']=='expected' and len(test['results'])==1
                           and test['results'][0]['status']=='passed','BROWSER_OUTCOME')
                else:
                    w.need(test['results']==[],'BROWSER_COLLECTION')
                nodes.append(spec['title'])
        for child in suite.get('suites', []):
            visit(child)
    for suite in doc['suites']:
        visit(suite)
    w.need(nodes and len(nodes)==len(set(nodes)),'BROWSER_CASE_SET')
    if executed:
        stats=doc['stats']
        w.need(stats['expected']==len(nodes) and stats['unexpected']==stats['flaky']==stats['skipped']==0,
               'BROWSER_COUNTS')
    return nodes


def verify_result(profile_id, result):
    w.need(set(result)=={'state','commands','browser'} and result['state']=='PASS','FUNCTIONAL_FIELDS')
    w.need(set(result['commands'])==set(expected_keys(profile_id)) and
           all(re.fullmatch(r'[0-9a-f]{64}',x) for x in result['commands'].values()),'FUNCTIONAL_COMMAND_SET')
    browser=result['browser']
    expected=() if profile_id.startswith('windows-') else BROWSER_KEYS
    w.need(set(browser)==set(expected),'BROWSER_WITNESS_SET')
    for key,nodes in browser.items():
        w.need(isinstance(nodes,list) and nodes and all(isinstance(n,str) and n for n in nodes)
               and len(nodes)==len(set(nodes)),'BROWSER_NODE_SET')
        if key=='browser:intercepted':
            w.need(MOUNTED|CLOUD <= set(nodes),'MOUNTED_CASE_SET')
        if key=='browser:p4':
            w.need(len(nodes)==13 and not any(final.P4_EXCLUDED in n for n in nodes),'P4_CASE_SCOPE')
    return result


P4_TITLES = [
    "P4-05 real HTTP: review ordering, other targets and explicit selection only",
    "P4-06 real HTTP: explicit alternative business-context save promotes review only",
    "P4-09 real HTTP: project switch resets target review state",
    "P4-11 real HTTP: manual blocked target shows exact structural reasons",
    "P4-12 real HTTP: out-of-cap manual target inspection and no writes",
    "P4-13 real HTTP: wide target inspection displays bounded incomplete status",
    "P4-14 real HTTP: incomplete wide queue abstains without recommending",
    "P4-15 real HTTP: consolidated incomplete-queue and project isolation",
    "P4 N10 real HTTP: no-named-target manual review remains vertically readable and blocked",
    "P4-62 real HTTP: high-risk Prepare suggestions preview, cancel and additive apply",
    "P4-79 real HTTP: reopened experiment settings are read from saved record, never Prepare draft",
    "P4 N11 real HTTP: compact approval, archive, reviewed Undo v2 and persistent browser reopen",
    "P4 R03 real HTTP: Ask ODIN computes local answers without a model"
]
BROWSER_CONFIGS = ('playwright.c5-intercepted.config.ts',
                   'playwright.c5-p1-real-http.config.ts',
                   'playwright.c5-p4-real-http.config.ts')


def browser_failure_summary(raw, argv):
    """Bounded public identities/categories only; never emit raw Playwright errors."""
    configs = [x for x in BROWSER_CONFIGS if '--config='+x in argv]
    if len(configs) != 1 or '--reporter=json' not in argv or 'test' not in argv:
        return None
    config = configs[0]
    def category(error):
        msg = error.get('message', '') if isinstance(error, dict) else ''
        if not isinstance(msg, str):
            return 'UNKNOWN'
        msg = msg[:32768].lower()
        for label, tokens in (
            ('SANDBOX', ('no usable sandbox', 'namespace sandbox', 'suid sandbox', 'sandbox_host_linux')),
            ('BROWSER_LAUNCH', ('browsertype.launch', 'failed to launch', "executable doesn't exist")),
            ('WEB_SERVER', ('webserver', 'web server', 'eaddrinuse', 'strictport')),
            ('TIMEOUT', ('timeout', 'timed out')),
            ('ASSERTION', ('expect(', 'assertionerror')),
            ('BROWSER_CLOSED', ('target page, context or browser has been closed', 'browser has been closed')),
            ('NETWORK', ('err_connection', 'err_name_not_resolved', 'net::err_')),
        ):
            if any(token in msg for token in tokens):
                return label
        return 'UNKNOWN'
    try:
        # Failure reporting may inspect the existing adapter's bounded 16 MiB output;
        # the original acceptance parser and its 2 MiB cap remain unchanged.
        w.need(len(raw)<=16*1024**2, 'BROWSER_FAILURE_REPORT_CAP')
        def unique(pairs):
            result = {}
            for key, value in pairs:
                w.need(key not in result, 'DUPLICATE_JSON_KEY')
                result[key] = value
            return result
        doc = json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: w.need(False, 'NONFINITE_JSON'))
        seen = set()
        counts = dict.fromkeys(('passed','failed','timedOut','skipped','interrupted','notrun'), 0)
        bad = []
        def visit(suite, depth=0):
            w.need(depth <= 16, 'BROWSER_REPORT_DEPTH')
            for spec in suite.get('specs', []):
                title = spec['title']
                w.need(isinstance(title, str) and 0 < len(title) <= 512
                       and title not in seen and len(seen) < 128, 'BROWSER_REPORT_CASE')
                if config == BROWSER_CONFIGS[2]:
                    w.need(title in P4_TITLES, 'P4_REPORT_CASE')
                seen.add(title)
                tests = spec['tests']
                w.need(len(tests) == 1 and len(tests[0]['results']) <= 1, 'BROWSER_REPORT_ATTEMPT')
                result = tests[0]['results'][0] if tests[0]['results'] else {}
                status = result.get('status', 'notrun')
                w.need(status in counts, 'BROWSER_REPORT_STATUS')
                counts[status] += 1
                if status != 'passed':
                    errors = result.get('errors', [])[:4]
                    if not errors and isinstance(result.get('error'),dict):
                        errors = [result['error']]
                    item = {'case':title if config == BROWSER_CONFIGS[2] else len(seen),
                            'status':status, 'categories':sorted(set(category(e) for e in errors)) or ['UNKNOWN']}
                    if config == BROWSER_CONFIGS[2]:
                        # Fixed public fixture basename and bounded source line, not paths or stack text.
                        locations = []
                        matchers = set()
                        for error in errors:
                            loc = error.get('location', {}) if isinstance(error, dict) else {}
                            if isinstance(loc, dict) and isinstance(loc.get('file'), str) and type(loc.get('line')) is int:
                                if loc['file'].replace(chr(92), '/').endswith('/p4-real-http-review-queue.spec.ts') and 1 <= loc['line'] <= 1131:
                                    locations.append(loc['line'])
                            if isinstance(error, dict):
                                stack = error.get('stack', '')
                                if isinstance(stack, str):
                                    locations.extend(int(n) for n in re.findall(r'p4-real-http-review-queue\.spec\.ts:(\d{1,4}):\d+',stack[:32768]) if 1<=int(n)<=1131)
                                msg = error.get('message','')
                                if isinstance(msg,str):
                                    matchers.update(x for x in ('toBe','toEqual','toBeVisible','toHaveText','toContainText','toHaveCount','toHaveValue','toBeEnabled','toBeDisabled','toBeTruthy','toBeFalsy','toMatch','toHaveURL','toBeGreaterThan','toBeLessThan') if re.search(r'\b'+x+r'\b',msg[:32768]))
                        item['fixture_lines'] = sorted(set(locations))[:8]
                        item['matchers'] = sorted(matchers)
                    else:
                        item['title_sha256'] = hashlib.sha256(title.encode()).hexdigest()
                    bad.append(item)
            for child in suite.get('suites', []):
                visit(child, depth+1)
        for suite in doc.get('suites', []):
            visit(suite)
        return dict(config=config, phase='collection' if '--list' in argv else 'execution',
                    reported=len(seen), counts=counts, nonpass=bad,
                    global_categories=sorted(set(category(e) for e in doc.get('errors', [])[:8])))
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError, UnicodeError):
        return dict(config=config, phase='collection' if '--list' in argv else 'execution',
                    status='REPORT_UNAVAILABLE_OR_UNREVIEWED')



def intercepted_environment(env):
    child=dict(env)
    child.pop('PILOTODIN_HOME',None)
    child.pop('P1_REAL_HTTP_E2E',None)
    if any(re.match(r'^(?:PILOTODIN_|VITE_PILOTODIN_)',key,re.I) for key in child):
        raise ValueError('INTERCEPTED_SERVING_ENV')
    return child


def isolate_p4_home(env, scratch):
    """Retain the completed P1 fixture; the P4 backend must create a fresh home."""
    run_id = os.environ.get('GITHUB_RUN_ID', '')
    w.need(os.name == 'posix' and run_id.isascii() and run_id.isdecimal()
           and env.get('GITHUB_RUN_ID') == run_id
           and env.get('CI') == env.get('GITHUB_ACTIONS') == 'true'
           and os.environ.get('GITHUB_ACTIONS') == 'true'
           and env.get('GITHUB_RUN_ATTEMPT') == os.environ.get('GITHUB_RUN_ATTEMPT') == '1'
           and env.get('P1_REAL_HTTP_E2E') == '1', 'BROWSER_ISOLATION_SCOPE')
    runner = Path(os.environ['RUNNER_TEMP'])
    w.need(runner.is_absolute() and runner.resolve(strict=True) == runner
           and env.get('RUNNER_TEMP') == str(runner), 'BROWSER_RUNNER_SCOPE')
    scratch = w.host_scratch(scratch)
    home = runner / ('pilotodin-p1-real-http-' + run_id)
    retained = scratch / 'p1-browser-home'
    w.need(env.get('PILOTODIN_HOME') == str(home), 'BROWSER_HOME_SCOPE')
    w.owned(home, runner)
    w.owned(retained, scratch)
    w.need(not os.path.lexists(retained), 'BROWSER_RETAINED_HOME_EXISTS')
    before, private = home.lstat(), scratch.lstat()
    w.need(stat.S_ISDIR(before.st_mode) and stat.S_ISDIR(private.st_mode)
           and before.st_uid == private.st_uid == os.geteuid()
           and private.st_mode & 0o077 == 0 and before.st_dev == private.st_dev,
           'BROWSER_HOME_IDENTITY')
    # Adapter.run already requires successful exit and no remaining process
    # group. Refuse any observed serving listener before moving the fixture.
    for port in (8000, 5178):
        with socket.socket() as listener:
            listener.settimeout(1)
            w.need(listener.connect_ex(('127.0.0.1', port)) == errno.ECONNREFUSED,
                   'BROWSER_LISTENER_NOT_CONFIRMED_CLOSED')
    w.need(os.path.samestat(before, home.lstat()) and not os.path.lexists(retained),
           'BROWSER_HOME_CHANGED')
    home.rename(retained)  # Same-device relocation; no copy or deletion.
    w.need(not os.path.lexists(home) and os.path.samestat(before, retained.lstat()),
           'BROWSER_ISOLATION_RESULT')


def execute(profile_id, python, node, work, scratch, env, reviewed, run):
    w.need(LIVE_ENABLED is True,'FUNCTIONAL_REGRESSION_DISARMED')
    w.require_live()
    work=w.owned(work,scratch)
    source=work.parent
    w.need(work.name=='frontend' and (source/'backend/main.py').is_file(),'FULL_SOURCE_COPY_REQUIRED')
    w.need(w.blob((source/'backend/main.py').read_bytes().replace(b'\r\n',b'\n'))==
           w.blob((w.ROOT/'backend/main.py').read_bytes().replace(b'\r\n',b'\n')),'COPY_SOURCE_IDENTITY')
    child=dict(env)
    child['PATH']=str(Path(python).parent)+os.pathsep+str(Path(node).parent)+os.pathsep+child['PATH']
    child.update(PYTHONDONTWRITEBYTECODE='1', PYTHONPYCACHEPREFIX=str(scratch/'pycache'),
                 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1',NPM_CONFIG_OFFLINE='true',
                 NPM_CONFIG_IGNORE_SCRIPTS='true',NPM_CONFIG_AUDIT='false',NPM_CONFIG_FUND='false')
    home=w.owned(scratch/'functional-home',scratch);home.mkdir()
    child['PILOTODIN_HOME']=str(home)
    commands={};browser={}
    def call(key,argv,cwd=source,seconds=300,command_env=None):
        w.need(key not in commands,'DUPLICATE_FUNCTIONAL_COMMAND')
        output=run(tuple(map(str,argv)),cwd=cwd,env=child if command_env is None else command_env,seconds=seconds)
        commands[key]=hashlib.sha256(output).hexdigest()
        return output
    py=(str(python),'-B')
    pytest=py+('-m','pytest','-q','-p','no:cacheprovider')
    rust=Path(reviewed['rustc']['path'])
    w.need(rust.is_absolute(),'RUST_TOOL_PATH')
    rusts, output=final.rust_commands(rust,profile_id,source/final.RUST_SOURCE,scratch)
    if profile_id.startswith('windows-'):
        call('windows:dev-compatibility',py+('-c',"import sys; from pathlib import Path; from tools import live_dev; live_dev.verify_python_environment(Path(sys.executable),Path(sys.prefix),Path('backend/requirements.txt'))"))
        call('windows:npm-installed',(node,'frontend/scripts/verify-npm-lock.mjs','--installed'))
        script="$ErrorActionPreference='Stop'; foreach ($file in @("+','.join("'"+p+"'" for p in WINDOWS_ENTRYPOINTS)+")) { $tokens=$null; $errors=$null; [void][System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path $file).Path,[ref]$tokens,[ref]$errors); if($errors.Count){throw 'C5 entrypoint parser failed'} }"
        call('windows:parse-entrypoints',(reviewed['powershell']['path'],'-NoProfile','-NonInteractive','-Command',script))
        call('windows:guard-fixtures',pytest+('tests/test_c5_build_input_preflight.py',))
        call('windows:bundle-refusals',pytest+('tests/test_build_e_offline_inference.py','-k','bundle_preflight'))
        call('windows:local-numerical',py+('qa/p4_research/measure_local_answers.py',))
        call('windows:owned-processes',pytest+('tests/test_packaged_engine_smoke.py','tests/test_desktop_runner_process_smoke.py','tests/test_workspace_boundary.py','tests/test_owned_server.py'))
        call('rust:object',rusts[0]);w.need(output.is_file() and output.stat().st_size>0,'RUST_OBJECT')
    else:
        call('linux:historical-graph',py+('-m','qa.c5_metadata.graph_review'))
        call('linux:inventory',py+('-m','qa.c5_metadata.input_inventory','--summary'))
        call('linux:writer-lease',py+('-m','unittest','-v','tests.test_workspace_boundary','tests.test_owned_server'))
        call('linux:compile',py+('-m','py_compile','backend/target_opportunities.py','backend/target_timing_review.py'))
        call('linux:backend-regression',pytest+BACKEND,seconds=900)
        call('linux:bundle-refusals',pytest+('tests/test_build_e_offline_inference.py','-k','bundle_preflight'))
        call('linux:node-contracts',(node,'--test',*NODE))
        call('rust:compile',rusts[0]);w.need(output.is_file() and output.stat().st_size>0,'RUST_EXECUTABLE')
        call('rust:execute',rusts[1])
        approved=reviewed['browser']
        w.need(approved['path']=='/opt/google/chrome/chrome' and approved['route']=='MANAGED_OR_AUTHENTICATED_STANDARD_INSTALL'
               and approved['compatibility']=='REVIEWED' and re.fullmatch(r'\d+\.\d+\.\d+\.\d+',approved['version'])
               and approved['use']=='REVIEWED' and re.fullmatch(r'[a-f0-9]{64}',approved['sha256']),'BROWSER_DISPOSITION')
        child.update(C5_DEV_VM_01_BROWSER='1',C5_CHROME_SHA256=approved['sha256'],P1_REAL_HTTP_E2E='1')
        child['PILOTODIN_HOME']=str(Path(os.environ['RUNNER_TEMP'])/('pilotodin-p1-real-http-'+os.environ['GITHUB_RUN_ID']))
        w.need(not os.path.lexists(child['PILOTODIN_HOME']),'BROWSER_HOME_EXISTS')
        child['C5_CHROME']=approved['path']
        child['C5_CHROME_CREDITS_SHA256']=approved['credits_sha256']
        run((str(node),str(source/'qa/c5_managed_dev/chrome_credits.cjs')),
            cwd=work,env=dict(child,LC_ALL='C'),seconds=90)
        for key,argv in zip(BROWSER_KEYS,final.browser_commands(node,work),strict=True):
            if key=='browser:p4':
                w.need('browser:p1-export' in browser,'BROWSER_P1_EXPORT_REQUIRED')
                isolate_p4_home(child,scratch)
                print('C5_P1_P4_FIXTURE_ISOLATION_PASS',flush=True)
            command_env=intercepted_environment(child) if key=='browser:intercepted' else child
            listed=browser_nodes(run(argv+('--list','--reporter=json'),cwd=work,env=command_env,seconds=60),False)
            ran=browser_nodes(call(key,argv+('--reporter=json',),cwd=work,seconds=900,command_env=command_env),True)
            w.need(listed==ran,'BROWSER_COLLECTION_EXECUTION_DRIFT')
            browser[key]=ran
    return verify_result(profile_id,{'state':'PASS','commands':commands,'browser':browser})


if __name__=='__main__':
    raise SystemExit('FUNCTIONAL_REGRESSION_DISARMED')
