"""Source identity for frozen native assembly; never admits retained binaries."""
import ast
import hashlib
import json
import re

STAGES = ('frontend', 'engine', 'runtime', 'resources', 'kit', 'qa')
QA_ONLY = frozenset({
    'qa/p4_production_kit/rapid_desktop_smoke.ps1',
    'qa/p4_production_kit/rapid_quality_audit.py',
})
CONTROLLER = 'qa/p4_production_kit/assembly_controller.py'
STUDIO = 'frontend/src/StudioHome.tsx'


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
    Shared recipe inputs deliberately invalidate every build component until a
    narrower reviewed dependency contract exists. Excludes only the two known
    post-build witness scripts. Actual toolchain, host, runtime and output
    identity remain independently required; source fingerprints are not keys.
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
    # A changed frozen shared recipe conservatively invalidates all components.
    # The baseline includes transitively loaded product files and locked inputs.
    sources = {stage: sha({'stage': stage, 'baseline': base, 'shared': shared, 'maps': maps}) for stage in STAGES[:-1]}
    sources['qa'] = sha({'stage': 'qa', 'kitSource': sources['kit'], 'journey': request['journey'], 'qa': qa})
    return {'schema': 1, 'scope': 'SOURCE_IDENTITY_ONLY', 'sourceFingerprints': sources,
            'sourcePins': len(pins), 'projectionCounts': {k: len(v) for k, v in maps.items()},
            'componentReuseAdmitted': False, 'runtimeToolchainQualified': False, 'formalCredit': 0}
