"""Bind the RAPID checkpoint to the existing private kit assembly recipe.
This is not native correction authority. Unknown native failures stay terminal.
"""
import hashlib
import os
import platform
import sys
import json
import re
import subprocess
from pathlib import Path
from rapid_assembly_checkpoint import AssemblyCheckpoint


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def file_digest(path):
    p = Path(path)
    require(p.is_absolute() and p.resolve(strict=True) == p and p.is_file(), 'RECOVERY_INPUT_SCOPE')
    before = p.stat()
    with p.open('rb') as f:
        value = hashlib.file_digest(f, 'sha256').hexdigest()
    after = p.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'RECOVERY_INPUT_DRIFT')
    return value


class NativeCheckpoint:
    def __init__(self, binding, candidate, control, git, node, request, *, run, activation):
        self.binding = binding
        self.candidate, self.control, self.git, self.node = map(Path, (candidate, control, git, node))
        self.request = json.loads(json.dumps(request))
        self.activation = activation
        self.run = run
        self.capture_components = request.get('component_capture', False)
        require(type(self.capture_components) is bool, 'COMPONENT_CAPTURE_SCOPE')
        self.bind_component_inputs = request.get('component_inputs', False)
        require(type(self.bind_component_inputs) is bool and (not self.bind_component_inputs or self.capture_components), 'COMPONENT_INPUT_SCOPE')
        self.stage_execution = request.get('component_stage_execution', False)
        require(type(self.stage_execution) is bool and (not self.stage_execution or self.bind_component_inputs), 'COMPONENT_EXECUTION_SCOPE')
        self.runtime_provenance = request.get('runtime_provenance', False)
        require(type(self.runtime_provenance) is bool and (not self.runtime_provenance or self.stage_execution), 'RUNTIME_PROVENANCE_SCOPE')
        self.engine_resource_provenance = request.get('engine_resource_provenance', False)
        require(type(self.engine_resource_provenance) is bool and (not self.engine_resource_provenance or self.stage_execution), 'ENGINE_RESOURCE_PROVENANCE_SCOPE')
        self.frontend_provenance = request.get('frontend_provenance', False)
        require(type(self.frontend_provenance) is bool and (not self.frontend_provenance or self.stage_execution), 'FRONTEND_PROVENANCE_SCOPE')
        self.owned_job = request.get('native_owned_job', False)
        require(type(self.owned_job) is bool and (not self.owned_job or self.stage_execution), 'NATIVE_JOB_SCOPE')
        self.settlement_witness = request.get('native_settlement_witness', False)
        require(type(self.settlement_witness) is bool and (not self.settlement_witness or self.owned_job), 'NATIVE_SETTLEMENT_SCOPE')
        self.full_quality_journey = request.get('full_quality_journey', False)
        require(type(self.full_quality_journey) is bool and (not self.full_quality_journey or
                self.settlement_witness and self.frontend_provenance and self.runtime_provenance and
                self.engine_resource_provenance and
                request['operation'] == 'P4-PDP-06-07-CONDITIONAL-INTEGRATED-01'),
                'PDP_FULL_JOURNEY_SCOPE')
        self.full_quality_receipt = None
        self.owned_cargo_build = request.get('owned_cargo_build', False)
        require(type(self.owned_cargo_build) is bool and (not self.owned_cargo_build or
                self.settlement_witness and self.runtime_provenance and self.stage_execution),
                'OWNED_CARGO_BUILD_SCOPE')
        if self.owned_cargo_build:
            from rapid_owned_cargo import recovery_build_binding
            require(type(binding) is recovery_build_binding(),'OWNED_CARGO_BUILD_BINDING')
        self.hot_post_close = request.get('native_hot_post_close', False)
        require(type(self.hot_post_close) is bool and (not self.hot_post_close or
                self.settlement_witness and self.stage_execution and self.frontend_provenance and
                self.runtime_provenance and self.engine_resource_provenance and
                request['journey'] == 'RECOVERY_HOT_POST_CLOSE_ASSERTION_ONLY' and
                request.get('hot_review') == {'scope': 'FIXED_SYNTHETIC_ASSERTION_ONLY',
                                              'before': '23', 'after': '24',
                                              'nativeRelaunch': False}), 'NATIVE_HOT_SCOPE')
        self.bridge = self.control / 'tools/rapid_assembly_recovery.mjs'
        require(re.fullmatch(r'[0-9]+', run) and re.fullmatch(r'[a-f0-9]{40}', activation), 'RECOVERY_RUN_SCOPE')
        require(binding.uninstrumented_kit is True, 'RECOVERY_PRIVATE_SCOPE')
        self.initial = self.snapshot()
        self.component_control = digest(self.initial['build'])
        if 'quality_export_projection' in self.request:
            require(self.bind_component_inputs and self.stage_execution and
                    self.request['quality_export_projection'] in ('producer', 'consumer'),
                    'QUALITY_EXPORT_COMPONENT_CONTROL_SCOPE')
            # The immutable activation and all executable controls remain bound.
            # The validated stage source fingerprints own the two source projections.
            shared = {k: v for k, v in self.initial['build'].items()
                      if k not in ('candidate', 'tree', 'pins')}
            intent = {k: v for k, v in self.request.items()
                      if k not in ('candidate', 'tree', 'pins', 'source_pins', 'lock_pins', 'quality_export_projection')}
            self.component_control = digest({'control': shared, 'request': intent})
        config = dict(operation=request['operation'], run=run, attempt=1,
                      candidate=request['candidate'], tree=request['tree'],
                      kitFingerprint=self.component_control,
                      qaFingerprint=digest(self.initial['qa']), syntheticCorrection=False)
        if self.capture_components:
            config['componentCapture'] = True
        if self.bind_component_inputs:
            config['componentInputBinding'] = True
        if self.stage_execution:
            config['componentStageExecution'] = True
        if self.runtime_provenance:
            config['runtimeProvenance'] = True
        if self.engine_resource_provenance:
            config['engineResourceProvenance'] = True
        if self.frontend_provenance:
            config['frontendProvenance'] = True
        if self.owned_job:
            config['nativeOwnedJob'] = True
        if self.settlement_witness:
            config['nativeSettlementWitness'] = True
        if self.owned_cargo_build:
            config['ownedCargoBuild'] = True
        if self.hot_post_close:
            config['nativeHotPostClose'] = True
        self.checkpoint = AssemblyCheckpoint(binding, self.node, self.bridge, config,
                                             observe_inputs=self.observe_component_inputs if self.bind_component_inputs else None)

    def git_read(self, root, *args):
        return subprocess.check_output([str(self.git), '-C', str(root), *args], timeout=30).decode().strip()

    def snapshot(self):
        req = self.request
        for root, expected in ((self.candidate, req['candidate']), (self.control, self.activation)):
            require(root.is_absolute() and root.resolve(strict=True) == root, 'RECOVERY_ROOT_SCOPE')
            require(self.git_read(root, 'rev-parse', 'HEAD') == expected, 'RECOVERY_HEAD_DRIFT')
            require(not self.git_read(root, 'status', '--porcelain', '--untracked-files=no'), 'RECOVERY_TRACKED_DRIFT')
        require(self.git_read(self.candidate, 'rev-parse', 'HEAD^{tree}') == req['tree'], 'RECOVERY_TREE_DRIFT')
        require(self.git_read(self.control, 'rev-parse', 'HEAD^{tree}'), 'RECOVERY_CONTROL_TREE')
        pins = {}
        for group in ('pins', 'source_pins', 'lock_pins'):
            for p, expected in req[group].items():
                require(re.fullmatch(r'[a-zA-Z0-9_./-]+', p) and all(x not in ('', '.', '..') for x in p.split('/')), 'RECOVERY_PIN_PATH')
                require(re.fullmatch(r'[a-f0-9]{40}', expected), 'RECOVERY_PIN_FORMAT')
                require(self.git_read(self.candidate, 'hash-object', '--no-filters', '--', p) == expected, 'RECOVERY_PIN_DRIFT')
                pins[p] = file_digest(self.candidate / p)
        control_files = ['.github/workflows/standing-hosted-engineering.yml', 'qa/hosted-engineering/request.json',
                         'tools/rapid_native_checkpoint.py', 'tools/rapid_assembly_checkpoint.py',
                         'tools/rapid_assembly_recovery.mjs', 'tools/rapid_recovery.mjs']
        if self.capture_components:
            control_files.append('tools/rapid_component_capture.py')
        if self.bind_component_inputs:
            control_files.append('tools/rapid_component_inputs.py')
        if self.runtime_provenance:
            control_files.append('tools/rapid_runtime_provenance.py')
        if self.engine_resource_provenance:
            control_files.append('tools/rapid_engine_resource_provenance.py')
        if self.frontend_provenance or self.engine_resource_provenance:
            control_files.append('tools/rapid_frontend_provenance.py')
        if self.owned_job:
            control_files.extend(['tools/rapid_owned_job_observer.py', 'tools/rapid_native_job_session.py'])
        if self.settlement_witness:
            control_files.append('tools/rapid_native_settlement.py')
        if self.owned_cargo_build:
            control_files.extend(['tools/rapid_owned_cargo.py','tools/rapid_owned_build_observer.py',
                                  'tools/rapid_owned_compiler_cleanup.py'])
        controls = {p: file_digest(self.control / p) for p in control_files}
        # Request tree binds all source; no claim that QA-only edits are reusable across a different candidate yet.
        return {'build': {'candidate': req['candidate'], 'tree': req['tree'], 'pins': pins,
                          'control': self.activation, 'control_files': controls,
                          'node': file_digest(self.node), 'git': file_digest(self.git)},
                'qa': {'journey': req['journey'], 'pins': pins, 'control_files': controls}}

    def observe_component_inputs(self):
        # Existing binding must first have completed actual host/toolchain,
        # projection-baseline and input admission. No second checkout or fetch.
        from rapid_component_inputs import git_inventory, source_identities, bind_observed_inputs, projections, CONTROLLER
        self.check_inputs()
        controller = (self.candidate / CONTROLLER).read_bytes().decode('utf-8')
        base_commit = projections(controller)['BASELINE']
        baseline = git_inventory(Path(self.binding.work) / 'projection-baseline', self.git, base_commit)
        candidate = git_inventory(self.candidate, self.git, self.request['candidate'], self.request['tree'])
        source = source_identities(request=self.request, baseline=baseline, candidate=candidate, controller=controller)
        linker = Path(self.binding.cargo_env['CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER'])
        search = self.binding.cargo_env['PATH'].split(os.pathsep)
        require(len(search) >= 2 and Path(search[0]) == linker.parent, 'COMPONENT_TOOLCHAIN_PATH')
        paths = {'git': self.git, 'node': self.node, 'python': Path(sys.executable).resolve(strict=True),
                 'pwsh': Path(self.binding.pwsh), 'cargo': Path(self.binding.cargo), 'rustc': Path(self.binding.rustc),
                 'linker': linker, 'cl': linker.parent / 'cl.exe', 'rc': Path(search[1]) / 'rc.exe'}
        tools = {k: file_digest(v) for k, v in paths.items()}
        for k in ('cargo', 'rustc'):
            require(self.binding.rust_identity[str(paths[k])]['sha256'] == tools[k], 'COMPONENT_TOOLCHAIN_DRIFT')
        env = self.binding.env
        host = {'os': env['RUNNER_OS'], 'arch': env['RUNNER_ARCH'],
                'image': env.get('IMAGEVERSION') or env.get('ImageVersion'),
                'pythonVersion': platform.python_version()}
        return bind_observed_inputs(source, tools, host, self.component_control)

    def check_inputs(self):
        require(self.snapshot() == self.initial, 'RECOVERY_AT_USE_DRIFT')

    def assemble(self, assemble, runner):
        require(self.request.get('quality_export_projection') != 'producer', 'QUALITY_EXPORT_PRODUCER_ONLY')
        self.check_inputs()
        result = self.checkpoint.assemble(assemble, runner, self.candidate)
        self.check_inputs()
        return result

    def run_owned_qa(self, *, seconds=900):
        # Exact ordinary native smoke command only, no caller-provided argv.
        require(self.owned_job and type(seconds) is int and 1 <= seconds <= 900, 'NATIVE_JOB_SCOPE')
        require(self.request.get('quality_export_projection') != 'producer', 'QUALITY_EXPORT_PRODUCER_ONLY')
        self.check_inputs()
        exe = Path(self.binding.work) / 'desktop-launch/pilotodin-desktop.exe'
        script = self.candidate / 'qa/p4_production_kit/rapid_desktop_smoke.ps1'
        audit = self.candidate / 'qa/p4_production_kit/rapid_quality_audit.py'
        for p in (script, audit):
            require(str(p.relative_to(self.candidate)).replace(os.sep, '/') in self.request['pins'], 'NATIVE_JOB_SCRIPT_PIN')
        argv = [self.binding.pwsh, '-NoProfile', '-NonInteractive', '-File', script,
            '-Exe', exe, '-Scratch', self.binding.work, '-UninstrumentedImport',
            '-AuditPython', Path(sys.executable).resolve(strict=True), '-AuditScript', audit]
        if self.full_quality_journey:
            argv.append('-FullQualityJourney')
        result = self.checkpoint.run_owned_qa(argv, seconds=seconds)
        self.check_inputs()
        if self.full_quality_journey and result[0] == 0:
            require(result[1].splitlines().count('RAPID_SMOKE_PDP_FULL_JOURNEY_AUDIT_PASS version=3 exports=2') == 1,
                    'PDP_FULL_JOURNEY_AUDIT_NOT_OBSERVED')
            self.audit_full_quality(audit)
        return result

    def audit_full_quality(self, audit):
        match = re.fullmatch(r'[1-9][0-9]*', self.binding.env.get('GITHUB_RUN_ID', ''))
        require(match is not None and match[0] == self.run, 'PDP_FULL_JOURNEY_RUN_ID')
        exports = Path(self.binding.env['USERPROFILE']) / 'Documents' / ('pilotodin-rapid-export-' + self.run)
        output = self.binding.run([Path(sys.executable).resolve(strict=True), '-I', '-B', audit,
                                   self.binding.work, exports], seconds=60)
        verification = json.loads(output)
        require(verification.get('version') == 3 and verification.get('versions') == 4 and
                verification.get('consumed') == 3 and verification.get('cancelled') == 1 and
                len(verification.get('exports', {}).get('outputs', [])) == 2,
                'PDP_FULL_JOURNEY_AUDIT_SCOPE')
        if self.full_quality_receipt is None:
            self.full_quality_receipt = verification
        require(verification == self.full_quality_receipt, 'PDP_FULL_JOURNEY_AUDIT_DRIFT')
        self.check_inputs()
        return verification

    def verify(self, native_verification):
        self.check_inputs()
        def checked():
            value = native_verification()
            self.check_inputs()
            return value
        def audit_endpoints():
            audit = self.candidate / 'qa/p4_production_kit/rapid_quality_audit.py'
            self.check_inputs()
            require('qa/p4_production_kit/rapid_quality_audit.py' in self.request['pins'], 'NATIVE_HOT_AUDIT_PIN')
            if self.full_quality_journey:
                return audit_journey()['endpoints']
            output = self.binding.run([Path(sys.executable).resolve(strict=True), '-I', '-B', audit,
                                       '--endpoint-pair', self.binding.work], seconds=60)
            self.check_inputs()
            return json.loads(output)

        def audit_journey():
            require(self.full_quality_receipt is not None, 'PDP_FULL_JOURNEY_AUDIT_MISSING')
            audit = self.candidate / 'qa/p4_production_kit/rapid_quality_audit.py'
            self.check_inputs()
            require('qa/p4_production_kit/rapid_quality_audit.py' in self.request['pins'], 'PDP_FULL_JOURNEY_AUDIT_PIN')
            return self.audit_full_quality(audit)

        return self.checkpoint.verify(checked, audit_endpoints=audit_endpoints if self.hot_post_close else None,
                                      audit_journey=audit_journey if self.full_quality_journey else None)
