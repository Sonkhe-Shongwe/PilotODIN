"""Source identity for frozen native assembly; never admits retained binaries."""
import ast
import hashlib
import json
import re
import subprocess
from pathlib import Path

STAGES = ('frontend', 'engine', 'runtime', 'resources', 'kit', 'qa')
QA_ONLY = frozenset({
    'qa/p4_production_kit/rapid_desktop_smoke.ps1',
    'qa/p4_production_kit/rapid_quality_audit.py',
})
CONTROLLER = 'qa/p4_production_kit/assembly_controller.py'
STUDIO = 'frontend/src/StudioHome.tsx'
QUALITY_EXPORT_SOURCE = 'frontend/src/QualityWorkspace.tsx'
QUALITY_EXPORT_BEFORE = 'd471c83cd69a2106e5f7d22f05bd3ce828026fb1'
QUALITY_EXPORT_AFTER = '2c0866a960ac848a4f540a530045085cb9f1c6e4'
QUALITY_EXPORT_CONTROLLER = '9bcd295e46db151fac50209f7842962a049bbdbf'
QUALITY_EXPORT_RECIPES = {
    'qa/p4_production_kit/assembly_frontend.py': '02de2bf3241a7706355d3bba96153d2c72ba31b8',
    'qa/p4_production_kit/assembly_runtime.ps1': '7de0751797782fa2932a12bdb4e4b74341ae40d8',
    'qa/p4_production_kit/engine_handoff.py': '574ab23b5fd4f5e04dc8472e56536539728fe742',
    'qa/p4_production_kit/rapid_windows_binding.py': '31b7da8515c55a2dae3a52d200fdc327d2db9f1e',
    'qa/hosted-engineering/pillow-corrected/assembly_engine.py': '81433c1572f8982a7af49c1321137543e1451aee',
}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def oid(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{40}', value) is not None


def blob(text):
    data = text.encode('utf-8')
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def projections(controller):
    names = {'BASELINE', 'PROJECTION', 'ANALYTICS_FRONTEND_PROJECTION'}
    rows = {}
    for node in ast.parse(controller).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in names:
                    require(target.id not in rows, 'DUPLICATE_PROJECTION')
                    rows[target.id] = ast.literal_eval(node.value)
    require(set(rows) == names and oid(rows['BASELINE']), 'PROJECTION_SCHEMA')
    return rows


def source_identities(*, request, baseline, candidate, controller, require_studio=False):
    """Verified Git-tree inventories are caller inputs, not live admission facts.

    Each inventory binds full Git tree identity and all regular blob identities.
    Shared recipe inputs invalidate every build component by default. The
    opt-in Quality export transition isolates one reviewed renderer change.
    Actual toolchain, host, runtime and output identity are separate checks.
    """
    for inv in (baseline, candidate):
        require(oid(inv.get('commit')) and oid(inv.get('tree')) and inv.get('complete') is True, 'TREE_IDENTITY')
        require(isinstance(inv.get('files'), dict) and all(isinstance(k, str) and oid(v) for k, v in inv['files'].items()), 'TREE_FILES')
    require(candidate['commit'] == request['candidate'] and candidate['tree'] == request['tree'], 'CANDIDATE_IDENTITY')
    parsed = projections(controller)
    require(parsed['BASELINE'] == baseline['commit'], 'BASELINE_IDENTITY')
    groups = [request[k] for k in ('pins', 'source_pins', 'lock_pins')]
    pins = {}
    for group in groups:
        require(isinstance(group, dict) and group, 'PIN_SCOPE')
        for path, expected in group.items():
            require(oid(expected) and candidate['files'].get(path) == expected and pins.get(path, expected) == expected, 'PIN_DRIFT')
            pins[path] = expected
    require(pins.get(CONTROLLER) == blob(controller), 'CONTROLLER_IDENTITY')
    maps = {name: parsed[name] for name in ('PROJECTION', 'ANALYTICS_FRONTEND_PROJECTION')}
    for mapping in maps.values():
        require(isinstance(mapping, dict) and mapping, 'PROJECTION_SCHEMA')
        for path, pair in mapping.items():
            require(isinstance(pair, (list, tuple)) and len(pair) == 2 and (pair[0] is None or oid(pair[0])) and oid(pair[1]), 'PROJECTION_SCHEMA')
            require(baseline['files'].get(path) == pair[0] and candidate['files'].get(path) == pair[1], 'PROJECTION_DRIFT')
    if require_studio or baseline['files'].get(STUDIO) != candidate['files'].get(STUDIO):
        require(all(STUDIO in mapping for mapping in maps.values()) and maps['PROJECTION'][STUDIO] == maps['ANALYTICS_FRONTEND_PROJECTION'][STUDIO], 'STUDIO_PROJECTION_REQUIRED')
    shared = {k: v for k, v in pins.items() if k not in QA_ONLY}
    qa = {k: v for k, v in pins.items() if k in QA_ONLY}
    require(set(qa) == QA_ONLY, 'QA_PIN_SCOPE')
    base = {'commit': baseline['commit'], 'tree': baseline['tree']}
    # Refuse silent invalidation gaps for unpinned candidate files. Only the
    # exact two post-build QA scripts are excluded; all other changes invalidate
    # every build source identity until a narrower recipe contract is qualified.
    candidate_scope = {k: [candidate.get('modes', {}).get(k, '100644'), v]
                       for k, v in candidate['files'].items() if k not in QA_ONLY}
    common = {'baseline': base, 'shared': shared, 'maps': maps, 'candidateScope': candidate_scope}
    independent = common
    if 'quality_export_projection' in request:
        phase = request['quality_export_projection']
        require(request.get('operation') == 'P4-PDP-06-07-CONDITIONAL-INTEGRATED-01' and
                phase in ('producer', 'consumer'), 'QUALITY_EXPORT_PROJECTION_SCOPE')
        require(all(pins.get(path) == expected for path, expected in QUALITY_EXPORT_RECIPES.items()),
                'QUALITY_EXPORT_RECIPE_DRIFT')
        expected = QUALITY_EXPORT_BEFORE if phase == 'producer' else QUALITY_EXPORT_AFTER
        require(candidate_scope.get(QUALITY_EXPORT_SOURCE) == ['100644', expected] and
                pins.get(QUALITY_EXPORT_SOURCE) == expected and
                all(mapping.get(QUALITY_EXPORT_SOURCE) == [QUALITY_EXPORT_BEFORE, expected]
                    for mapping in maps.values()), 'QUALITY_EXPORT_SOURCE_DRIFT')
        # Normalize exactly the two pinned data entries. The controller body
        # and every other recipe input must still match reviewed bytes.
        line = (f'    "{QUALITY_EXPORT_SOURCE}": [\n'
                f'        "{QUALITY_EXPORT_BEFORE}",\n'
                f'        "{expected}"\n    ],')
        require(controller.count(line) == 2, 'QUALITY_EXPORT_CONTROLLER_LAYOUT')
        normalized = controller.replace(line, line.replace(
            f'        "{expected}"\n', f'        "{QUALITY_EXPORT_AFTER}"\n'))
        require(blob(normalized) == QUALITY_EXPORT_CONTROLLER, 'QUALITY_EXPORT_CONTROLLER_DRIFT')
        independent = {
            'baseline': base,
            'shared': {**shared, CONTROLLER: QUALITY_EXPORT_CONTROLLER, QUALITY_EXPORT_SOURCE: QUALITY_EXPORT_AFTER},
            'maps': {key: {**mapping, QUALITY_EXPORT_SOURCE: [QUALITY_EXPORT_BEFORE, QUALITY_EXPORT_AFTER]}
                     for key, mapping in maps.items()},
            'candidateScope': {**candidate_scope, CONTROLLER: ['100644', QUALITY_EXPORT_CONTROLLER],
                               QUALITY_EXPORT_SOURCE: ['100644', QUALITY_EXPORT_AFTER]},
            'contract': 'QUALITY_EXPORT_RENDERER_ONLY',
        }
    sources = {stage: sha({'stage': stage, **(independent if stage in ('engine', 'runtime', 'resources') else common)})
               for stage in STAGES[:-1]}
    sources['qa'] = sha({'stage': 'qa', 'kitSource': sources['kit'], 'journey': request['journey'], 'qa': qa,
                         'qaModes': {k: candidate.get('modes', {}).get(k, '100644') for k in QA_ONLY}})
    return {'schema': 1, 'scope': 'SOURCE_IDENTITY_ONLY', 'sourceFingerprints': sources,
            'sourcePins': len(pins), 'projectionCounts': {k: len(v) for k, v in maps.items()},
            'componentReuseAdmitted': False, 'runtimeToolchainQualified': False, 'formalCredit': 0}


def git_inventory(root, git, expected_commit, expected_tree=None):
    """Read the exact clean local checkout using the already admitted Git tool."""
    root, git = Path(root), Path(git)
    require(root.is_absolute() and root.resolve(strict=True) == root and
            git.is_absolute() and git.resolve(strict=True) == git and git.is_file(), 'INVENTORY_SCOPE')
    require(oid(expected_commit) and (expected_tree is None or oid(expected_tree)), 'INVENTORY_EXPECTED_IDENTITY')
    def read(*args):
        return subprocess.check_output([str(git), '-C', str(root), *args], timeout=30)
    def head():
        return read('rev-parse', 'HEAD').decode('ascii').strip(), read('rev-parse', 'HEAD^{tree}').decode('ascii').strip()
    commit, tree = head()
    require(commit == expected_commit and oid(tree) and (expected_tree is None or tree == expected_tree), 'INVENTORY_IDENTITY')
    require(not read('status', '--porcelain', '--untracked-files=all'), 'INVENTORY_DIRTY')
    raw = read('ls-tree', '-r', '-z', '--full-tree', 'HEAD')
    require(0 < len(raw) <= 8 * 1024**2 and raw.endswith(b'\0'), 'INVENTORY_BOUND')
    files, modes, seen = {}, {}, set()
    for entry in raw[:-1].split(b'\0'):
        meta, path = entry.split(b'\t', 1)
        mode, kind, digest = meta.decode('ascii').split(' ')
        name = path.decode('ascii')
        require(mode in ('100644', '100755') and kind == 'blob' and oid(digest), 'INVENTORY_ENTRY_SCOPE')
        require(0 < len(name) <= 512 and all(p not in ('', '.', '..') and re.fullmatch(r'[ -~]+', p) and ':' not in p and chr(92) not in p for p in name.split('/')), 'INVENTORY_PATH')
        require(name.casefold() not in seen and len(files) < 16384, 'INVENTORY_DUPLICATE_OR_BOUND')
        seen.add(name.casefold()); files[name] = digest; modes[name] = mode
    require(head() == (commit, tree) and not read('status', '--porcelain', '--untracked-files=all'), 'INVENTORY_DRIFT')
    return {'commit': commit, 'tree': tree, 'complete': True, 'files': files, 'modes': modes}


def bind_observed_inputs(source, tools, host, control):
    """Bind observed common tool and host facts, not complete reuse eligibility."""
    def hex64(value):
        return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) is not None
    require(source.get('scope') == 'SOURCE_IDENTITY_ONLY' and source.get('componentReuseAdmitted') is False, 'BIND_SOURCE_SCOPE')
    fingerprints = source.get('sourceFingerprints', {})
    require(set(fingerprints) == set(STAGES) and all(hex64(v) for v in fingerprints.values()), 'BIND_SOURCE_FINGERPRINT')
    required = {'git', 'node', 'python', 'pwsh', 'cargo', 'rustc', 'linker', 'cl', 'rc'}
    require(set(tools) == required and all(hex64(v) for v in tools.values()), 'BIND_TOOL_SCOPE')
    require(set(host) == {'os', 'arch', 'image', 'pythonVersion'} and
            host['os'] == 'Windows' and host['arch'] == 'X64' and
            all(isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,96}', v) for v in host.values()), 'BIND_HOST_SCOPE')
    require(hex64(control), 'BIND_CONTROL_SCOPE')
    evidence = {'sourceFingerprints': fingerprints, 'tools': tools, 'host': host, 'control': control}
    return {'schema': 1, 'scope': 'OBSERVED_INPUT_EVIDENCE_ONLY', 'evidence': evidence,
            'componentFingerprints': {stage: sha({'stage': stage, 'source': fingerprints[stage],
                                                 'tools': tools, 'host': host, 'control': control}) for stage in STAGES},
            'runtimeToolchainQualified': False, 'componentReuseAdmitted': False}

# All executable controls in the currently reviewed native recipe. The
# operation-specific workflow/request and activation stay bound by the
# existing same-job guard, not by this cross-run comparison identity.
FRONTEND_WARM_CONTROLS = frozenset('tools/' + p for p in (
    'rapid_component_inputs.py', 'rapid_native_checkpoint.py',
    'rapid_assembly_checkpoint.py', 'rapid_assembly_recovery.mjs',
    'rapid_recovery.mjs', 'rapid_component_capture.py',
    'rapid_runtime_provenance.py', 'rapid_engine_resource_provenance.py',
    'rapid_frontend_provenance.py', 'rapid_owned_job_observer.py',
    'rapid_native_job_session.py', 'rapid_native_settlement.py',
    'rapid_owned_cargo.py', 'rapid_owned_build_observer.py',
    'rapid_owned_compiler_cleanup.py', 'rapid_owned_engine.py',
    'rapid_frontend_acquisition.py', 'rapid_settlement_diagnostics.py',
    'rapid_native_process_probe.py',
))
FRONTEND_WARM_CONFIG = 'locked offline npm ci --ignore-scripts, tsc --noEmit, vite build; no env overrides'


def frontend_warm_identity(source, observed, recipe, frontend):
    """Compare current frontend input identities across distinct activations.

    Callers must independently verify source trees, recipe bytes, managed
    tools, locked inputs and the effective build environment. This is not
    producer provenance, permission to save/restore, settlement or reuse
    admission. Existing same-job activation checks remain mandatory.
    """
    def hex64(v):
        return isinstance(v, str) and re.fullmatch('[a-f0-9]{64}', v) is not None
    require(isinstance(observed, dict) and isinstance(observed.get('evidence'), dict),
            'WARM_OBSERVED_SCOPE')
    evidence = observed['evidence']
    require(set(evidence) == {'sourceFingerprints', 'tools', 'host', 'control'},
            'WARM_OBSERVED_SCOPE')
    require(observed == bind_observed_inputs(source, evidence['tools'], evidence['host'],
                                            evidence['control']), 'WARM_OBSERVED_DRIFT')
    require(isinstance(recipe, dict) and set(recipe) == FRONTEND_WARM_CONTROLS
            and all(hex64(v) for v in recipe.values()), 'WARM_RECIPE_SCOPE')
    require(isinstance(frontend, dict) and set(frontend) == {
        'curlSha256', 'nodeArchiveSha256', 'npmVersion', 'buildConfig', 'environmentOverridesAbsent'
    } and hex64(frontend['curlSha256']) and hex64(frontend['nodeArchiveSha256'])
        and isinstance(frontend['npmVersion'], str)
        and re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', frontend['npmVersion'])
        and frontend['buildConfig'] == FRONTEND_WARM_CONFIG
        and frontend['environmentOverridesAbsent'] is True, 'WARM_FRONTEND_INPUT_SCOPE')
    inputs = {'schema': 1, 'component': 'frontend',
              'sourceFingerprint': evidence['sourceFingerprints']['frontend'],
              'host': evidence['host'], 'tools': evidence['tools'],
              'recipe': recipe, 'frontend': frontend}
    return {'schema': 1, 'scope': 'FRONTEND_WARM_INPUT_IDENTITY_ONLY',
            'key': 'rapid-frontend-native-v1-' + sha(inputs), 'inputs': inputs,
            'componentReuseAdmitted': False, 'formalCredit': 0}
