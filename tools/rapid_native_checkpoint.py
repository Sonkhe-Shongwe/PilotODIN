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
import time
from pathlib import Path

LOCAL_OPERATION = 'P4-PDP-06-07-CONDITIONAL-INTEGRATED-01'
LOCAL_BINDING = 'P4-D1-STATIC-ASSEMBLY-01-binding'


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


def require_local_host(runner):
    require(os.name == 'nt' and os.environ.get('GITHUB_ACTIONS') == 'true' and
            os.environ.get('GITHUB_REPOSITORY') == 'Sonkhe-Shongwe/PilotODIN' and
            os.environ.get('GITHUB_REF') == 'refs/heads/qa/standing-hosted-engineering' and
            os.environ.get('GITHUB_RUN_ATTEMPT') == '1' and
            os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and
            os.environ.get('RUNNER_ARCH') == 'X64' and
            runner == Path(os.environ['RUNNER_TEMP']).resolve(strict=True), 'LOCAL_PRODUCER_HOST_SCOPE')


def seal_local_producer_exit(runner, process):
    """Called by the disposable supervisor after its exact producer child exits."""
    from rapid_component_capture import canonical, read_receipt
    require_local_host(runner)
    require(isinstance(process, subprocess.Popen) and process.poll() == 0, 'LOCAL_PRODUCER_EXIT_UNADMITTED')
    work = runner / (LOCAL_BINDING + '-producer')
    require(work.resolve(strict=True) == work, 'LOCAL_PRODUCER_WORK_SCOPE')
    config, config_stamp = read_receipt(work, work / 'assembly-recovery-config.json', 8192)
    journal, journal_stamp = read_receipt(work, work / 'assembly-recovery.json')
    projection = {'role': 'producer', 'processPid': process.pid}
    identity = {k: config[k] for k in ('operation', 'run', 'attempt', 'candidate', 'tree')}
    require(config.get('localProjection') == journal['plan'].get('localProjection') == projection and
            identity['operation'] == LOCAL_OPERATION and identity['run'] == os.environ.get('GITHUB_RUN_ID') and
            identity['attempt'] == 1 and all(journal['plan'][k] == v for k, v in identity.items()) and
            journal['terminal'] is True and journal['events'][-1]['kind'] == 'finish' and
            set(journal['stages']) == {'engine', 'runtime', 'resources'} and
            all(stage['status'] == 'verified' for stage in journal['stages'].values()) and
            not os.path.lexists(work / 'assembly-recovery.json.next'), 'LOCAL_PRODUCER_UNVERIFIED')
    body = canonical({**identity, 'schema': 1, 'processPid': process.pid, 'exitCode': 0,
                     'config': config_stamp, 'journal': journal_stamp})
    with (runner / 'p4-local-producer-exit.json').open('xb') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())


def run_local_producer(runner, candidate, control, git, node):
    """Run the one pinned producer child and seal its exit before consumer entry."""
    from rapid_component_capture import read_receipt
    candidate, control, git, node = map(Path, (candidate, control, git, node))
    require_local_host(runner)
    require(candidate.parent == runner and candidate.resolve(strict=True) == candidate and
            control.resolve(strict=True) == control and
            Path(__file__).resolve(strict=True) == control / 'tools/rapid_native_checkpoint.py' and
            not any(os.path.lexists(runner / name) for name in
                    ('p4-local-producer-exit.json', LOCAL_BINDING + '-producer', LOCAL_BINDING)),
            'LOCAL_PRODUCER_HOST_SCOPE')
    intent, _ = read_receipt(control, control / 'qa/hosted-engineering/producer-request.json', 65536)
    require(intent.get('operation') == LOCAL_OPERATION and
            intent.get('quality_export_projection') == 'producer', 'LOCAL_PRODUCER_REQUEST')
    argv = [sys.executable, '-I', '-B', __file__, '--local-producer', runner, candidate, control, git, node]
    child = subprocess.Popen(list(map(str, argv)), cwd=control, stdin=subprocess.DEVNULL,
                             env={**os.environ, 'RAPID_CANDIDATE': intent['candidate']})
    require(child.wait() == 0, 'LOCAL_PRODUCER_FAILED_STOP')
    seal_local_producer_exit(runner, child)


class NativeCheckpoint:
    def __init__(self, binding, candidate, control, git, node, request, *, run, activation):
        from rapid_assembly_checkpoint import AssemblyCheckpoint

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
                request['operation'] == LOCAL_OPERATION),
                'PDP_FULL_JOURNEY_SCOPE')
        self.full_quality_receipt = None
        self.owned_cargo_build = request.get('owned_cargo_build', False)
        require(type(self.owned_cargo_build) is bool and (not self.owned_cargo_build or
                self.settlement_witness and self.runtime_provenance and self.stage_execution),
                'OWNED_CARGO_BUILD_SCOPE')
        if self.owned_cargo_build:
            from rapid_owned_cargo import recovery_build_binding
            require(type(binding) is recovery_build_binding(),'OWNED_CARGO_BUILD_BINDING')
        role = self.request.get('quality_export_projection')
        self.hot_external = request.get('native_hot_external', False)
        require(type(self.hot_external) is bool, 'NATIVE_HOT_EXTERNAL_SCOPE')
        self.hot_post_close = request.get('native_hot_post_close', False)
        require(not self.hot_external or self.hot_post_close is True, 'NATIVE_HOT_EXTERNAL_SCOPE')
        require(type(self.hot_post_close) is bool and (not self.hot_post_close or
                self.settlement_witness and self.stage_execution and self.frontend_provenance and
                self.runtime_provenance and self.engine_resource_provenance and
                (request['journey'] == 'RECOVERY_HOT_POST_CLOSE_ASSERTION_ONLY' or
                 role in ('producer', 'consumer') and self.full_quality_journey and self.hot_external) and
                request.get('hot_review') == {'scope': ('LIVE_EXTERNAL_SYNTHETIC_ASSERTION_ONLY'
                                                       if self.hot_external else 'FIXED_SYNTHETIC_ASSERTION_ONLY'),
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
        if self.hot_post_close and role != 'producer':
            config['nativeHotPostClose'] = True
            if self.hot_external:
                config['nativeHotExternal'] = activation
        if role is not None:
            from assembly_controller import OP
            require(self.full_quality_journey and self.owned_cargo_build and self.hot_external and
                    request['operation'] == LOCAL_OPERATION and
                    binding.env.get('GITHUB_RUN_ID') == run and
                    Path(binding.env['RUNNER_TEMP']).resolve(strict=True) == binding.runner and
                    binding.work == binding.runner / (OP + '-binding'),
                    'LOCAL_NATIVE_HANDOFF_SCOPE')
            deadline = binding.env.get('RAPID_PDP_DEADLINE_UNIX', '')
            require(re.fullmatch(r'[1-9][0-9]{9}', deadline), 'LOCAL_RUN_DEADLINE_SCOPE')
            remaining = int(deadline) - time.time()
            require(0 < remaining <= 90 * 60, 'LOCAL_RUN_DEADLINE_SCOPE')
            binding.deadline = min(binding.deadline, time.monotonic() + remaining)
            config['localProjection'] = {'role': role, 'processPid': os.getpid()}
            if role == 'producer':
                binding.work = binding.runner / (OP + '-binding-producer')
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
        if self.hot_external:
            control_files.append('tools/rapid_recovery_channel.mjs')
        if self.owned_cargo_build:
            control_files.extend(['tools/rapid_owned_cargo.py','tools/rapid_owned_build_observer.py',
                                  'tools/rapid_owned_compiler_cleanup.py'])
            if 'quality_export_projection' in req:
                control_files.extend(['tools/rapid_owned_engine.py','tools/rapid_frontend_acquisition.py',
                                      'qa/hosted-engineering/producer-request.json'])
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
        if self.request.get('quality_export_projection') == 'consumer':
            assemble = self.checkpoint.assemble_local_consumer
        result = self.checkpoint.assemble(assemble, runner, self.candidate)
        self.check_inputs()
        return result

    def produce_local_components(self, runner):
        require(self.request.get('quality_export_projection') == 'producer' and
                runner == self.binding.runner, 'QUALITY_EXPORT_PRODUCER_ONLY')
        self.check_inputs()
        try:
            self.checkpoint.produce_local_components(runner, self.candidate)
            self.check_inputs()
        except Exception:
            if (self.binding.work / 'assembly-recovery.json').is_file():
                try:
                    self.checkpoint.command('fail-assembly')
                except Exception:
                    pass  # An incomplete or unknown producer never receives an exit seal.
            raise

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


if __name__ == '__main__':
    require(len(sys.argv) == 7 and sys.argv[1] == '--local-producer', 'LOCAL_PRODUCER_ARGUMENTS')
    runner, candidate, control, git, node = map(Path, sys.argv[2:])
    require_local_host(runner)
    require(Path(__file__).resolve(strict=True) == control / 'tools/rapid_native_checkpoint.py' and
            candidate.parent == runner, 'LOCAL_PRODUCER_HOST_SCOPE')
    sys.path[:0] = [str(control / 'tools'), str(candidate / 'qa/p4_production_kit')]
    from rapid_component_capture import read_receipt
    from rapid_owned_cargo import recovery_build_binding
    request, _ = read_receipt(control, control / 'qa/hosted-engineering/producer-request.json', 65536)
    require(request.get('operation') == LOCAL_OPERATION and
            request.get('quality_export_projection') == 'producer', 'LOCAL_PRODUCER_REQUEST')
    binding = recovery_build_binding()(candidate, runner, uninstrumented_kit=True)
    checkpoint = NativeCheckpoint(binding, candidate, control, git, node, request,
                                  run=os.environ['GITHUB_RUN_ID'], activation=os.environ['GITHUB_SHA'])
    checkpoint.produce_local_components(runner)
