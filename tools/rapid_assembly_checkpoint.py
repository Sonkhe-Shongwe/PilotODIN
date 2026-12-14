"""Opt-in adapter for existing uninstrumented private assembly and native QA.
No dispatch, permission grant, correction transport or deletion. Binding owns guards.
"""
import json
import csv
import hashlib
import os
from pathlib import Path


class AssemblyCheckpoint:
    def __init__(self, binding, node, bridge, config, *, observe_inputs=None):
        if binding.uninstrumented_kit is not True or config.get('syntheticCorrection') is not False:
            raise ValueError('PRIVATE_ASSEMBLY_SCOPE')
        self.binding = binding
        self.node = Path(node)
        self.bridge = Path(bridge)
        self.config = dict(config)
        self.work = Path(binding.work)
        self.capture = None
        self.observe_inputs = observe_inputs
        if (type(config.get('componentInputBinding', False)) is not bool or
                config.get('componentInputBinding', False) != callable(observe_inputs) or
                config.get('componentInputBinding') and not config.get('componentCapture')):
            raise ValueError('COMPONENT_INPUT_SCOPE')
        if type(config.get('componentCapture', False)) is not bool:
            raise ValueError('COMPONENT_CAPTURE_SCOPE')
        self.runtime_provenance_required = config.get('runtimeProvenance', False)
        if type(self.runtime_provenance_required) is not bool or (self.runtime_provenance_required and not config.get('componentStageExecution')):
            raise ValueError('RUNTIME_PROVENANCE_SCOPE')
        self.runtime_provenance = None
        self.owned_cargo_build = config.get('ownedCargoBuild',False)
        if type(self.owned_cargo_build) is not bool or (self.owned_cargo_build and not self.runtime_provenance_required):
            raise ValueError('OWNED_CARGO_BUILD_SCOPE')
        self.frontend_provenance_required = config.get('frontendProvenance', False)
        if type(self.frontend_provenance_required) is not bool or (self.frontend_provenance_required and not config.get('componentStageExecution')):
            raise ValueError('FRONTEND_PROVENANCE_SCOPE')
        self.frontend_provenance = None
        self.engine_resource_provenance = config.get('engineResourceProvenance', False)
        if type(self.engine_resource_provenance) is not bool or (self.engine_resource_provenance and not config.get('componentStageExecution')):
            raise ValueError('ENGINE_RESOURCE_PROVENANCE_SCOPE')
        self.owned_job = config.get('nativeOwnedJob', False)
        if type(self.owned_job) is not bool:
            raise ValueError('NATIVE_JOB_SCOPE')
        self.settlement_witness = None
        self.settlement_witness_required = config.get('nativeSettlementWitness', False)
        if type(self.settlement_witness_required) is not bool or (self.settlement_witness_required and not self.owned_job):
            raise ValueError('NATIVE_SETTLEMENT_SCOPE')
        self.stage_execution = config.get('componentStageExecution', False)
        if type(self.stage_execution) is not bool or (self.stage_execution and not config.get('componentInputBinding')):
            raise ValueError('COMPONENT_EXECUTION_SCOPE')
        self.hot_external = config.get('nativeHotExternal')
        if self.hot_external is not None and (not isinstance(self.hot_external,str) or len(self.hot_external)!=40 or any(c not in '0123456789abcdef' for c in self.hot_external)):
            raise ValueError('NATIVE_HOT_EXTERNAL_SCOPE')
        self.hot_post_close = config.get('nativeHotPostClose', False)
        if self.hot_external is not None and self.hot_post_close is not True:
            raise ValueError('NATIVE_HOT_EXTERNAL_SCOPE')
        if type(self.hot_post_close) is not bool or (self.hot_post_close and not (self.settlement_witness_required and self.stage_execution)):
            raise ValueError('NATIVE_HOT_SCOPE')
        if not self.node.is_absolute() or not self.bridge.is_absolute():
            raise ValueError('EXACT_TOOL_PATHS')

    def command(self, verb):
        # Reuse existing bounded runner, exact pre-admitted Node and bridge.
        return self.binding.run([self.node, self.bridge, self.work, verb],
                                cwd=self.work, seconds=270 if verb=='wait-native-hot-review' else 120)

    def preflight(self, candidate, roots):
        self.binding.preflight(candidate, roots)
        with (self.work / 'assembly-recovery-config.json').open('x', encoding='utf-8') as f:
            json.dump(self.config, f, sort_keys=True)
        if self.hot_post_close:
            with (self.work / 'expected.txt').open('xb') as f:
                f.write(b'23'); f.flush(); os.fsync(f.fileno())
        if not self.stage_execution:
            self.command('begin-kit')
        if self.config.get('componentCapture'):
            from rapid_component_capture import ComponentCapture
            self.capture = ComponentCapture(self.work.parent, self.work, self.config['kitFingerprint'],
                                            lambda stage: self.command('record-component-' + stage),
                                            require_observed=self.config.get('componentInputBinding', False))

    def __getattr__(self, name):
        return getattr(self.binding, name)


    def admit_inputs(self):
        result = self.binding.admit_inputs()
        if self.observe_inputs is not None:
            if self.capture is None:
                raise RuntimeError('COMPONENT_CAPTURE_REQUIRED')
            self.capture.bind_observed(self.observe_inputs())
        return result

    def check_observed_inputs(self):
        if self.observe_inputs is not None:
            self.capture.verify_observed(self.observe_inputs())

    def begin_component(self, stage):
        if self.stage_execution:
            self.check_observed_inputs()
            self.command('begin-component-' + stage)

    def frontend(self):
        self.begin_component('frontend')
        before = self.binding.seq if self.frontend_provenance_required else None
        receipt = self.binding.frontend()
        if self.capture is not None:
            from assembly_controller import OP
            from assembly_handoff import verify_frontend, checked_output
            root = self.work.parent / (OP + '-frontend')
            front = verify_frontend(root, receipt)
            entries = {checked_output(front['path'], name): row for name, row in front['files'].items()}
            entries[checked_output(root, 'assembly-component-receipt.json')] = None
            if self.frontend_provenance_required:
                from rapid_frontend_provenance import FrontendProvenance
                if self.binding.seq != before + 1:
                    raise RuntimeError('FRONTEND_COMMAND_SEQUENCE')
                log = self.work / ('command-%03d.log' % self.binding.seq)
                plan = Path(self.binding.candidate) / 'qa/p4_production_kit/desktop_inputs.RECONCILED.json'
                self.frontend_provenance = FrontendProvenance(self.work.parent, self.work, root, plan, log,
                                                              self.config['candidate'], receipt)
                entries[self.frontend_provenance.capture()] = None
                entries[log] = None
            self.capture.capture('frontend', entries)
        return receipt

    def engine(self):
        self.begin_component('engine')
        before = self.binding.seq if self.engine_resource_provenance else None
        receipt = self.binding.engine()
        if self.capture is not None:
            from assembly_controller import OP
            from assembly_handoff import verify_engine, checked_output
            root = self.work.parent / (OP + '-engine')
            engine = verify_engine(root, receipt)
            inv = checked_output(root, 'engine/rights-evidence/inventory.json')
            rights = json.loads(inv.read_text(encoding='utf-8'))
            if rights['engine'] != engine['identity'] or rights['redistribution_admitted'] is not False:
                raise RuntimeError('COMPONENT_ENGINE_RIGHTS_SCOPE')
            entries = {engine['path']: engine['identity'], inv: None,
                       checked_output(root, 'assembly-component-receipt.json'): None,
                       checked_output(root, 'engine-smoke.json'): None}
            for row in rights['notices']:
                path = checked_output(inv.parent, row['file'])
                if path in entries:
                    raise RuntimeError('COMPONENT_DUPLICATE_NOTICE')
                entries[path] = {k: row[k] for k in ('bytes', 'sha256')}
            if self.engine_resource_provenance:
                from rapid_engine_resource_provenance import engine_provenance
                if self.binding.seq != before + 1:
                    raise RuntimeError('ENGINE_COMMAND_SEQUENCE')
                log = self.work / ('command-%03d.log' % self.binding.seq)
                proof = engine_provenance(self.work.parent, self.work, root, Path(self.binding.candidate), log, receipt)
                for path, observed in proof.items():
                    if path in entries and entries[path] not in (None, observed):
                        raise RuntimeError('ENGINE_PROVENANCE_CONFLICT')
                    entries[path] = observed
            self.capture.capture('engine', entries)
        return receipt

    def runtime(self):
        self.begin_component('runtime')
        before = self.binding.seq if self.runtime_provenance_required else None
        receipt = self.binding.runtime()
        if self.capture is not None:
            from assembly_controller import OP, runtime_output
            from assembly_handoff import checked_output
            root = self.work.parent / (OP + '-runtime')
            path, expected = runtime_output(root, receipt)
            entries = {path: expected, checked_output(root, 'assembly-runtime-receipt.json'): None}
            if self.runtime_provenance_required:
                from rapid_runtime_provenance import RuntimeProvenance
                if self.binding.seq != before + 1:
                    raise RuntimeError('RUNTIME_COMMAND_SEQUENCE')
                log = self.work / ('command-%03d.log' % self.binding.seq)
                self.runtime_provenance = RuntimeProvenance(self.work.parent, self.work, root, log, expected,
                                                            Path(self.binding.candidate) / 'qa/p4_production_kit/assembly_runtime.ps1')
                entries[self.runtime_provenance.capture()] = None
                entries[log] = None
            if self.owned_cargo_build:
                entries[self.binding.verify_container_settlement()] = None
            self.capture.capture('runtime', entries)
        return receipt

    def verify_frontend_provenance(self):
        if self.frontend_provenance_required:
            if self.frontend_provenance is None:
                raise RuntimeError('FRONTEND_PROVENANCE_MISSING')
            self.frontend_provenance.verify()

    def verify_runtime_provenance(self):
        if self.runtime_provenance_required:
            if self.runtime_provenance is None:
                raise RuntimeError('RUNTIME_PROVENANCE_MISSING')
            self.runtime_provenance.verify()
        if self.owned_cargo_build:
            self.binding.verify_container_settlement()

    def resources(self, runtime_identity):
        self.verify_runtime_provenance()
        if self.capture is not None:
            from assembly_controller import OP
            runtime = self.work.parent / (OP + '-runtime') / 'build/bin/llama-server.exe'
            # Resources are assembled using the actual runtime server identity,
            # so admit that exact captured output before resource acquisition.
            self.capture.verify_output('runtime', runtime, runtime_identity)
        self.begin_component('resources')
        result = self.binding.resources(runtime_identity)
        self.verify_runtime_provenance()
        if self.capture is not None:
            self.capture.verify_output('runtime', runtime, runtime_identity)
            model, notices, expected, _ = result
            if set(notices) != set(expected['notices']) or runtime_identity != expected['server']:
                raise RuntimeError('COMPONENT_RESOURCE_SCOPE')
            entries = {model: expected['model']}
            for name, path in notices.items():
                if path in entries:
                    raise RuntimeError('COMPONENT_DUPLICATE_NOTICE')
                entries[path] = expected['notices'][name]
            if self.engine_resource_provenance:
                from rapid_engine_resource_provenance import resource_provenance
                proof = resource_provenance(self.work.parent, self.work, runtime.parents[2], model, notices, expected)
                for path, observed in proof.items():
                    if path in entries:
                        raise RuntimeError('RESOURCE_PROVENANCE_CONFLICT')
                    entries[path] = observed
            self.capture.capture('resources', entries)
        if self.stage_execution:
            # The existing controller stages the product immediately after
            # this callback returns. Record kit start before those writes.
            self.capture.verify()
            self.command('begin-kit')
        return result

    def compile_and_verify(self, product, manifest):
        self.verify_frontend_provenance()
        self.verify_runtime_provenance()
        self.check_observed_inputs()
        if self.capture is not None:
            self.capture.verify()
        if self.stage_execution:
            self.command('assert-kit-running')
        result=self.binding.compile_and_verify(product, manifest)
        if self.owned_cargo_build:
            self.binding.verify_cargo_settlement()
        return result

    def assemble(self, assemble, runner, candidate):
        # Existing assemble calls preflight and all existing guard/build/settle methods.
        try:
            result = assemble(runner, candidate, self)
            if (result.get('scope') != 'UNINSTRUMENTED_PRIVATE_KIT_BUILD_ONLY'
                    or result.get('desktop_launched') is not False
                    or result.get('redistribution') is not False):
                raise RuntimeError('PRIVATE_KIT_SCOPE')
            self.verify_frontend_provenance()
            self.verify_runtime_provenance()
            self.command('complete-kit')
            return result
        except Exception:
            # Do not infer settlement or allow native recovery from an unknown failure.
            if (self.work / 'assembly-recovery.json').is_file():
                try:
                    self.command('fail-assembly' if self.stage_execution else 'fail-kit')
                except Exception:
                    pass  # Preserve first failure; interrupted journal stops reuse.
            raise

    def run_owned_qa(self, argv, *, seconds):
        if not self.owned_job:
            raise RuntimeError('NATIVE_JOB_NOT_ADMITTED')
        from rapid_native_job_session import run_owned_qa
        self.check_observed_inputs()
        if self.stage_execution:
            self.capture.verify()
        self.verify_frontend_provenance()
        self.verify_runtime_provenance()
        if self.owned_cargo_build:
            self.binding.verify_cargo_settlement()
        self.command('verify-kit')
        state = json.loads((self.work / 'assembly-recovery.json').read_text(encoding='utf-8'))
        if state['terminal'] or state['stages']['qa']['status'] != 'running':
            raise RuntimeError('NATIVE_JOB_STAGE')
        identity = {k: state['plan'][k] for k in ('operation', 'run', 'attempt', 'candidate', 'tree')}
        identity.update(startSequence=state['sequence'], kitManifest=state['stages']['kit']['manifest'])
        if self.settlement_witness_required:
            from rapid_native_settlement import NativeSettlementWitness
            self.settlement_witness = NativeSettlementWitness(self.work, self.binding.env, self.binding.pwsh, identity)
        try:
            result = run_owned_qa(argv, work=self.work, env=self.binding.env, seconds=seconds,
                                  session=1, journal_identity=identity)
        except Exception:
            try:
                if (self.work / 'native-job-observation.json').is_file():
                    self.command('record-native-job')
            except Exception:
                pass  # Preserve first execution failure; outer verify fails closed.
            raise
        self.command('record-native-job')
        return result

    def hot_observation(self, audit_endpoints):
        if not callable(audit_endpoints):
            raise RuntimeError('NATIVE_HOT_AUDIT_REQUIRED')
        pair = audit_endpoints()
        source = self.work / 'rapid_synthetic_revenue.csv'
        raw = source.read_bytes()
        if len(raw) != 533 or hashlib.sha256(raw).hexdigest() != 'c3dc6ef24f791c1ce1dea7f2de2de8e4f6d05d64f18aea5519475d27608043d2':
            raise RuntimeError('NATIVE_HOT_EXACT_SYNTHETIC_SOURCE')
        rows = list(csv.reader(raw.decode('utf-8').splitlines()))
        if len(rows) != 25 or not all(len(row) == 4 for row in rows) or set(pair) != {'external', 'managed'}:
            raise RuntimeError('NATIVE_HOT_ENDPOINT_SCOPE')
        for endpoint in pair.values():
            if (set(endpoint) != {'bytes', 'sha256', 'endpoint_sha256'} or endpoint['bytes'] != len(raw)
                    or endpoint['sha256'] != hashlib.sha256(raw).hexdigest()):
                raise RuntimeError('NATIVE_HOT_ENDPOINT_SCOPE')
        if pair['external']['endpoint_sha256'] == pair['managed']['endpoint_sha256']:
            raise RuntimeError('NATIVE_HOT_ENDPOINT_ALIAS')
        return dict(schema=1, scope='ACTUAL_POST_CLOSE_ENDPOINT_ASSERTION_ONLY',
                    identity=self.settlement_witness.identity, rows=len(rows)-1, columns=4, **pair)

    def recheck_hot(self, audit_endpoints, observation):
        self.check_observed_inputs()
        self.capture.verify()
        self.verify_frontend_provenance()
        self.verify_runtime_provenance()
        if self.owned_cargo_build:
            self.binding.verify_cargo_settlement()
        if self.hot_observation(audit_endpoints) != observation:
            raise RuntimeError('NATIVE_HOT_ENDPOINT_DRIFT')
        if self.settlement_witness.observe() != self.settlement_witness.result:
            raise RuntimeError('NATIVE_HOT_SETTLEMENT_DRIFT')
        with (self.work / 'native-post-close-settlement.json').open(encoding='utf-8') as f:
            if json.load(f) != self.settlement_witness.result:
                raise RuntimeError('NATIVE_HOT_SETTLEMENT_RECEIPT_DRIFT')

    def verify(self, native_verification, *, audit_endpoints=None):
        # Callback must include all existing at-use host/rights/resource checks,
        # actual graphical journey, independent endpoints and lifecycle checks.
        self.check_observed_inputs()
        if self.stage_execution:
            self.capture.verify()
        self.verify_frontend_provenance()
        self.verify_runtime_provenance()
        self.command('begin-qa')
        try:
            result = native_verification()
            if result is not True:
                raise RuntimeError('NATIVE_VERIFICATION_NOT_PASSED')
            self.check_observed_inputs()
            if self.stage_execution:
                self.capture.verify()
            self.verify_frontend_provenance()
            self.verify_runtime_provenance()
            if self.owned_cargo_build:
                self.binding.verify_cargo_settlement()
            if self.settlement_witness_required:
                if self.settlement_witness is None:
                    raise RuntimeError('NATIVE_SETTLEMENT_WITNESS_MISSING')
                self.settlement_witness.capture()
                self.command('record-native-settlement')
            if self.hot_post_close:
                observation = self.hot_observation(audit_endpoints)
                with (self.work / 'native-hot-observation.json').open('x', encoding='utf-8') as f:
                    json.dump(observation, f, sort_keys=True)
                    f.flush(); os.fsync(f.fileno())
                self.recheck_hot(audit_endpoints, observation)
                self.command('fail-native-hot-assertion')
                self.recheck_hot(audit_endpoints, observation)
                if self.hot_external is not None:
                    state=json.loads((self.work/'assembly-recovery.json').read_text(encoding='utf-8'))
                    failed=state['stages']['qa']
                    offer=dict(activation=self.hot_external,operation=self.config['operation'],
                               run=self.config['run'],attempt=self.config['attempt'],
                               candidate=self.config['candidate'],tree=self.config['tree'],
                               stage='qa',sequence=state['sequence']+1,
                               failureSequence=failed['failure']['sequence'],
                               previousFingerprint=failed['fingerprint'],
                               deadline=failed['failure']['deadline'],before='23',after='24')
                    print('RAPID_NATIVE_HOT_REVIEW_OFFER '+json.dumps(offer,sort_keys=True),flush=True)
                    self.command('wait-native-hot-review')
                    self.recheck_hot(audit_endpoints, observation)
                    self.command('apply-native-hot-review')
                else:
                    self.command('apply-native-hot-correction')
                self.recheck_hot(audit_endpoints, observation)
                self.command('begin-native-hot-resume')
                self.recheck_hot(audit_endpoints, observation)
                if (self.work / 'expected.txt').read_bytes() != b'24':
                    raise RuntimeError('NATIVE_HOT_CORRECTED_ASSERTION')
            with (self.work / 'qa-receipt.json').open('x', encoding='utf-8') as f:
                json.dump({'scope': 'POST_CLOSE_READ_ONLY_HOT_QUALIFICATION' if self.hot_post_close
                           else 'CALLER_VERIFIED_NATIVE_QA', 'passed': True}, f)
            self.command('complete-qa')
            return result
        except Exception:
            try:
                self.command('fail-qa')
            except Exception:
                pass  # Preserve first failure; never replay on unknown settlement.
            raise
