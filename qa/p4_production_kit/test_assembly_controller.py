import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import assembly_controller as c
from assembly_handoff import identity


class ControllerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def write(self, root, name, data):
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def test_copy_exact(self):
        a = self.write(self.root, 'a', b'inert')
        b = self.root / 'b'
        c.copy_exact(a, b, identity(a))
        self.assertEqual(a.read_bytes(), b.read_bytes())
        with self.assertRaises(FileExistsError):
            c.copy_exact(a, b, identity(a))

    def test_copy_rejects_wrong_identity_before_write(self):
        a = self.write(self.root, 'a', b'inert')
        b = self.root / 'b'
        with self.assertRaisesRegex(ValueError, 'SOURCE_OUTPUT_IDENTITY'):
            c.copy_exact(a, b, {'bytes': 5, 'sha256': '0' * 64})
        self.assertFalse(b.exists())

    def test_projection_and_new_file(self):
        product, candidate = self.root / 'product', self.root / 'candidate'
        a = self.write(product, 'dir/a', b'old')
        b = self.write(candidate, 'dir/a', b'new')
        n = self.write(candidate, 'dir/b', b'added')
        with patch.object(c, 'PROJECTION', {'dir/a': (c.git_blob(a), c.git_blob(b)), 'dir/b': (None, c.git_blob(n))}):
            c.project_source(product, candidate)
        self.assertEqual(a.read_bytes(), b'new')
        self.assertEqual((product / 'dir/b').read_bytes(), b'added')

    def test_projection_drift_prevents_mutation(self):
        product, candidate = self.root / 'product', self.root / 'candidate'
        a = self.write(product, 'dir/a', b'old')
        b = self.write(candidate, 'dir/a', b'new')
        n = self.write(candidate, 'dir/b', b'added')
        with patch.object(c, 'PROJECTION', {'dir/a': (c.git_blob(a), c.git_blob(b)), 'dir/b': (None, '0' * 40)}):
            with self.assertRaisesRegex(ValueError, 'PROJECTION_CANDIDATE_DRIFT'):
                c.project_source(product, candidate)
        self.assertEqual(a.read_bytes(), b'old')
        self.assertFalse((product / 'dir/b').exists())

    def test_runtime_identity_and_scope(self):
        p = self.write(self.root, 'build/bin/llama-server.exe', b'inert')
        receipt = {'schema': 1, 'scope': 'STATIC_RUNTIME_NO_MODEL_SAME_JOB', 'source': c.RUNTIME_SOURCE, 'relative': 'build/bin/llama-server.exe', 'privateDlls': [], 'sourceNotices': 10, 'toolNotices': 29, **identity(p)}
        self.assertEqual(c.runtime_output(self.root, receipt), (p, identity(p)))
        with self.assertRaisesRegex(ValueError, 'RUNTIME_RECEIPT'):
            c.runtime_output(self.root, dict(receipt, privateDlls=['fake.dll']))
        p.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'RUNTIME_IDENTITY'):
            c.runtime_output(self.root, receipt)

    def fixture(self):
        product, candidate = self.root / 'product', self.root / 'candidate'
        candidate.mkdir()
        res = product / 'frontend/src-tauri/resources'
        placeholders = {name: c.git_blob(self.write(res, name + '/README.md', name.encode())) for name in c.PLACEHOLDERS}
        (product / 'frontend/src-tauri/binaries').mkdir()
        engine = self.write(self.root, 'engine.exe', b'inert engine')
        runtime = self.write(self.root, 'runtime.exe', b'inert runtime')
        model = self.write(self.root, 'model.gguf', b'inert model')
        notice = self.write(self.root, 'notice.txt', b'inert notice')
        front = self.write(self.root, 'dist/index.html', b'inert html')
        expected = {'dlls': {}, 'server': identity(runtime), 'model': identity(model), 'notices': {'notice.txt': identity(notice)}}
        calls = []
        assets = SimpleNamespace(MODEL_FILE='model.gguf', RECEIPT='model-manifest.json', expected_receipt=lambda _: {'schema_version': 2}, verify_candidate_bundle=lambda *args: calls.append(args))
        args = (product, candidate, {'path': engine, 'identity': identity(engine)}, {'path': front.parent, 'files': {'index.html': identity(front)}}, (runtime, identity(runtime)), model, {'notice.txt': notice}, expected, assets)
        return args, res, placeholders, calls

    def test_stage_layout_with_inert_fixture_and_mock_verifier(self):
        args, res, placeholders, calls = self.fixture()
        with patch.object(c, 'PROJECTION', {}), patch.object(c, 'PLACEHOLDERS', placeholders):
            self.assertEqual(c.stage(*args), {'schema_version': 2})
        self.assertFalse((res / 'llama-runtime').exists())
        self.assertEqual({p.name for p in (res / 'models').iterdir()}, {'model.gguf', 'model-manifest.json'})
        self.assertEqual({p.name for p in (res / 'licenses').iterdir()}, {'notice.txt'})
        self.assertEqual((args[0] / 'frontend/dist/index.html').read_bytes(), b'inert html')
        self.assertEqual(len(calls), 1)

    def test_stage_refuses_unexpected_resource_before_mutation(self):
        args, res, placeholders, calls = self.fixture()
        self.write(res, 'llama-runtime/unexpected.dll', b'inert')
        with patch.object(c, 'PROJECTION', {}), patch.object(c, 'PLACEHOLDERS', placeholders):
            with self.assertRaisesRegex(ValueError, 'RESOURCE_PLACEHOLDER_DRIFT'):
                c.stage(*args)
        self.assertTrue((res / 'models/README.md').exists())
        self.assertFalse((args[0] / 'frontend/dist').exists())
        self.assertEqual(calls, [])

    def test_preflight_failure_does_not_build(self):
        class Binding:
            def preflight(self, *args):
                raise ValueError('HOST_NOT_ADMITTED')
            def engine(self):
                raise AssertionError('must not build')
        with self.assertRaisesRegex(ValueError, 'HOST_NOT_ADMITTED'):
            c.assemble(self.root, self.root, Binding())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_component_runner_isolated_commands(self):
        candidate = self.root / 'candidate'
        self.write(candidate, 'qa/hosted-engineering/pillow-corrected/assembly_engine.py', b'inert')
        self.write(candidate, 'qa/p4_production_kit/assembly_frontend.py', b'inert')
        script = self.write(candidate, 'qa/p4_production_kit/assembly_runtime.ps1', b'inert')
        calls = []
        def run(argv, **kwargs):
            calls.append((argv, kwargs))
            if argv[0] == 'python':
                self.write(argv[-1], 'assembly-component-receipt.json', b'{"ok":true}')
            else:
                self.write(self.root / (c.OP + '-runtime'), 'assembly-runtime-receipt.json', b'{"ok":true}')
        runner = c.ComponentRunner(candidate, self.root, 'python', 'pwsh', run)
        self.assertEqual([runner.engine(), runner.frontend(), runner.runtime()], [{'ok': True}] * 3)
        self.assertEqual([k['seconds'] for _, k in calls], [6900, 1020, 1800])
        self.assertEqual(calls[0][0][1:4], ['-I', '-B', '-c'])
        self.assertEqual(calls[1][0][-2], 'assembly_frontend')
        self.assertEqual(calls[2][0], ['pwsh', '-NoProfile', '-NonInteractive', '-File', script])

    def test_locked_engine_adapter_is_explicit(self):
        self.assertEqual(c.component_adapter("engine"), c.PYTHON_ADAPTER)
        self.assertEqual(c.component_adapter("frontend", True), c.PYTHON_ADAPTER)
        adapter = c.component_adapter("engine", True)
        self.assertIn("module.build_for_assembly(private_system_runtime=True, private_locked_openmp=True)", adapter)
        self.assertNotIn("module.build_for_assembly()", adapter)
        compile(adapter, "<locked-assembly-adapter>", "exec")
        with self.assertRaisesRegex(ValueError, "LOCKED_ASSEMBLY_SCOPE"):
            c.component_adapter("engine", 1)

    def test_uninstrumented_compile_environment(self):
        env = {"PATH": "inert", "CARGO_NET_OFFLINE": "true"}
        self.assertEqual(c.private_compile_environment(env, True), env)
        self.assertEqual(c.private_compile_environment(env)["PILOTODIN_RAPID_PROFILE_WITNESS"], "synthetic-operation-63")
        self.assertNotIn("PILOTODIN_RAPID_PROFILE_WITNESS", env)
        for key in ("PILOTODIN_RAPID_PROFILE_WITNESS", "pilotodin_rapid_profile_witness"):
            with self.assertRaisesRegex(ValueError, "WITNESS_ENV_PREEXISTING"):
                c.private_compile_environment({key: "unexpected"}, True)
        with self.assertRaisesRegex(ValueError, "UNINSTRUMENTED_SCOPE"):
            c.private_compile_environment(env, 1)

    def test_existing_scratch_refused(self):
        (self.root / (c.OP + '-engine')).mkdir()
        with self.assertRaisesRegex(ValueError, 'ASSEMBLY_SCRATCH_EXISTS'):
            c.assemble(self.root, self.root, object())


if __name__ == '__main__':
    unittest.main()
