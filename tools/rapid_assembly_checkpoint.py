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
        self.runtime_admission_log = None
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
        projection = config.get('localProjection')
        self.local_projection = projection['role'] if projection else None
        if projection is not None and (self.local_projection not in ('producer', 'consumer') or
                projection['processPid'] != os.getpid() or not self.owned_cargo_build or
                not self.engine_resource_provenance or not self.runtime_provenance_required):
            raise ValueError('COMPONENT_LOCAL_PROJECTION_SCOPE')
        self.hot_post_close = config.get('nativeHotPostClose', False)
        if type(self.hot_post_close) is not bool or (self.hot_post_close and not (self.settlement_witness_required and self.stage_execution)):
            raise ValueError('NATIVE_HOT_SCOPE')
        self.hot_external = config.get('nativeHotExternal')
        if self.hot_external is not None and (not self.hot_post_close or
                not isinstance(self.hot_external, str) or len(self.hot_external) != 40 or
                any(c not in '0123456789abcdef' for c in self.hot_external)):
            raise ValueError('NATIVE_HOT_EXTERNAL_SCOPE')
        if not self.node.is_absolute() or not self.bridge.is_absolute():
            raise ValueError('EXACT_TOOL_PATHS')

    def command(self, verb):
        # Reuse existing bounded runner, exact pre-admitted Node and bridge.
        return self.binding.run([self.node, self.bridge, self.work, verb],
                                cwd=self.work, seconds=260 if verb == 'wait-native-hot-review' else 120)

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
                                            require_observed=self.config.get('componentInputBinding', False),
                                            local_projection=self.local_projection)

    def __getattr__(self, name):
        return getattr(self.binding, name)


    def admit_inputs(self):
        if self.local_projection == 'consumer':
            self.binding.admit_local_consumer_toolchain()
            before = self.binding.seq
            self.binding.components.runtime_admission()
            if self.binding.seq != before + 1:
                raise RuntimeError('LOCAL_HOST_ADMISSION_SEQUENCE')
            self.runtime_admission_log = self.work / ('command-%03d.log' % self.binding.seq)
            result = None
        else:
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
            if self.local_projection == 'consumer':
                self.runtime_provenance.verify_retained(self.capture)
            else:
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
        if self.stage_execution and self.local_projection is None:
            # The existing controller stages the product immediately after
            # this callback returns. Record kit start before those writes.
            self.capture.verify()
            self.command('begin-kit')
        return result

    def produce_local_components(self, runner, candidate):
        from assembly_controller import BASELINE, OP, runtime_output
        if self.local_projection != 'producer':
            raise RuntimeError('LOCAL_PRODUCER_SCOPE')
        roots = {name: runner / (OP + '-' + name) for name in ('frontend', 'engine', 'runtime')}
        if any(os.path.lexists(path) for path in roots.values()):
            raise RuntimeError('ASSEMBLY_SCRATCH_EXISTS')
        self.preflight(candidate, roots)
        self.admit_inputs()
        self.engine()
        runtime = runtime_output(roots['runtime'], self.runtime())
        self.verify_source(roots['engine'] / 'product', BASELINE)
        self.resources(runtime[1])
        self.capture.verify()
        self.verify_runtime_provenance()
        self.check_observed_inputs()
        self.command('finish-local-producer')

    def assemble_local_consumer(self, runner, candidate, binding):
        import importlib
        import sys
        from assembly_controller import (BASELINE, OP, read_receipt, runtime_output,
                                         stage, verify_engine, verify_frontend)
        from rapid_component_capture import RETAINED_STAGES, read_receipt as read_handoff
        from rapid_frontend_provenance import bounded_read
        from rapid_runtime_provenance import RuntimeProvenance
        from rapid_windows_binding import MODEL, MODEL_FILE, MIT_BLOB, RUNTIME_REV, GIT, git_blob
        if self.local_projection != 'consumer' or binding is not self:
            raise RuntimeError('LOCAL_CONSUMER_SCOPE')
        roots = {name: runner / (OP + '-' + name) for name in ('frontend', 'engine', 'runtime')}
        if os.path.lexists(roots['frontend']):
            raise RuntimeError('LOCAL_FRONTEND_EXISTS')
        producer = runner / (OP + '-binding-producer')
        exit_receipt, _ = read_handoff(runner, runner / 'p4-local-producer-exit.json', 4096)
        if (exit_receipt.get('exitCode') != 0 or exit_receipt.get('processPid') == os.getpid() or
                any(exit_receipt.get(k) != self.config[k] for k in ('operation', 'run', 'attempt'))):
            raise RuntimeError('LOCAL_PRODUCER_EXIT_IDENTITY')
        journal, saved = read_handoff(runner, producer / 'assembly-recovery.json')
        if (not journal.get('terminal') or journal['events'][-1]['kind'] != 'finish' or
                {**saved, 'path': 'assembly-recovery.json'} != exit_receipt['journal']):
            raise RuntimeError('LOCAL_PRODUCER_UNVERIFIED')
        self.preflight(candidate, roots)
        self.admit_inputs()
        for name in RETAINED_STAGES:
            self.check_observed_inputs()
            recorded = journal['stages'][name]['manifest']
            if len(recorded) != 1 or recorded[0]['path'] != 'component-' + name + '.json':
                raise RuntimeError('LOCAL_PRODUCER_RECEIPT_SCOPE')
            stamp = {**recorded[0], 'path': producer.name + '/' + recorded[0]['path']}
            self.capture.restore(name, producer, stamp)
        engine = verify_engine(roots['engine'], read_receipt(roots['engine'], 'assembly-component-receipt.json'))
        runtime = runtime_output(roots['runtime'], read_receipt(roots['runtime'], 'assembly-runtime-receipt.json'))
        proof, _ = read_handoff(runner, producer / 'runtime-provenance.json', 65536)
        _, body = bounded_read(runner, self.runtime_admission_log, 1024**2)
        lines = body.decode('utf-8').splitlines()
        for tag, key in (('M01_CACHED_IMAGE', 'image'), ('M01_HOST', 'host')):
            rows = [json.loads(line.removeprefix(tag + ' ')) for line in lines if line.startswith(tag + ' ')]
            if rows != [proof['evidence'][key]]:
                raise RuntimeError('LOCAL_RUNTIME_HOST_IMAGE_DRIFT')
        self.runtime_provenance = RuntimeProvenance(runner, producer, roots['runtime'],
                                                   runner / proof['commandLog']['path'], runtime[1],
                                                   runner / proof['evidence']['recipe']['path'])
        self.binding.admit_retained_runtime(producer, runtime[1])
        self.verify_runtime_provenance()
        model = producer / MODEL_FILE
        runtime_source = roots['runtime'] / 'src'
        notices = {'llama.cpp-MIT-LICENSE.txt': runtime_source / 'LICENSE',
                   'Qwen3-Apache-2.0-LICENSE.txt': producer / 'Qwen3-Apache-2.0-LICENSE.txt',
                   'THIRD-PARTY-SOURCES.txt': producer / 'THIRD-PARTY-SOURCES.txt',
                   'runtime-third-party-notices.txt': producer / 'runtime-third-party-notices.txt'}
        rows = {row['path']: {k: row[k] for k in ('bytes', 'sha256')}
                for row in self.capture.verify_stage('resources')['files']}
        if (rows.get(model.relative_to(runner).as_posix()) != MODEL or
                self.binding.run([GIT, '-C', runtime_source, 'rev-parse', 'HEAD']) != RUNTIME_REV or
                git_blob(notices['llama.cpp-MIT-LICENSE.txt']) != MIT_BLOB):
            raise RuntimeError('LOCAL_RESOURCE_RIGHTS_DRIFT')
        expected = {'runtime_profile': 'static-b12864', 'model': MODEL, 'server': runtime[1],
                    'dlls': {}, 'notices': {k: rows[p.relative_to(runner).as_posix()] for k, p in notices.items()}}
        product = roots['engine'] / 'product'
        self.verify_source(product, BASELINE)
        front = verify_frontend(roots['frontend'], self.frontend())
        self.capture.verify()
        self.command('begin-kit')
        sys.path.insert(0, str(candidate))
        try:
            assets = importlib.import_module('desktop.verify_inference_assets')
            if Path(assets.__file__).resolve(strict=True) != candidate / 'desktop/verify_inference_assets.py':
                raise RuntimeError('LOCAL_RESOURCE_VERIFIER_SCOPE')
            manifest = stage(product, candidate, engine, front, runtime, model, notices, expected, assets)
        finally:
            sys.path.pop(0)
        result = self.compile_and_verify(product, manifest)
        self.binding.settle(roots, result)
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

    def verify(self, native_verification, *, audit_endpoints=None, audit_journey=None):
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
                if self.hot_external is None:
                    self.command('apply-native-hot-correction')
                else:
                    state = json.loads((self.work / 'assembly-recovery.json').read_text(encoding='utf-8'))
                    failed = state['stages']['qa']
                    offer = {k: self.config[k] for k in ('operation', 'run', 'attempt', 'candidate', 'tree')}
                    offer.update(schema=1, activation=self.hot_external, stage='qa',
                                 sequence=state['sequence']+1, failureSequence=failed['failure']['sequence'],
                                 previousFingerprint=failed['fingerprint'], deadline=failed['failure']['deadline'],
                                 before=hashlib.sha256(b'23').hexdigest(), after=hashlib.sha256(b'24').hexdigest(),
                                 expected='24', settlement='OBSERVED_SETTLED')
                    print('RAPID_NATIVE_HOT_REVIEW_OFFER '+json.dumps(offer, sort_keys=True), flush=True)
                    self.command('wait-native-hot-review')
                    self.recheck_hot(audit_endpoints, observation)
                    self.command('apply-native-hot-review')
                self.recheck_hot(audit_endpoints, observation)
                self.command('begin-native-hot-resume')
                self.recheck_hot(audit_endpoints, observation)
                if (self.work / 'expected.txt').read_bytes() != b'24':
                    raise RuntimeError('NATIVE_HOT_CORRECTED_ASSERTION')
            journey = None
            if audit_journey is not None:
                journey = audit_journey()
                if self.settlement_witness.observe() != self.settlement_witness.result:
                    raise RuntimeError('PDP_FULL_JOURNEY_SETTLEMENT_DRIFT')
            receipt = {'scope': 'POST_CLOSE_READ_ONLY_HOT_QUALIFICATION' if self.hot_post_close
                       else 'CALLER_VERIFIED_NATIVE_QA', 'passed': True}
            if journey is not None:
                receipt['quality_journey'] = journey
            with (self.work / 'qa-receipt.json').open('x', encoding='utf-8') as f:
                json.dump(receipt, f)
            self.command('complete-qa')
            return result
        except Exception:
            try:
                self.command('fail-qa')
            except Exception:
                pass  # Preserve first failure; never replay on unknown settlement.
            raise
