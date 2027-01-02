"""Detached same-job assembly coordinator. No standalone execution or authority."""
import hashlib
import json
import os
from pathlib import Path
import shutil

from assembly_handoff import checked_output, identity, require, verify_engine, verify_frontend

OP = 'P4-D1-STATIC-ASSEMBLY-01'
BASELINE = '88d5f01c278aac7267b8e5b4e8b918787c7c9cbe'
PROJECTION = {
    "frontend/src/StudioHome.tsx": ["beb602fa5b4291597453df89f1247703d00fac3d", "ec04faaa4daf63cffb0c280dabfb98e1a0ca9293"],
    "frontend/src-tauri/src/resource_integration_fixture.rs": ["c110c60638ec34eae3d18df102c0d6ff067a4ff7", "cda092efd246dc90a9771d6d86a96aa41ee154f3"],
    "frontend/src-tauri/src/dataset_file.rs": ["daacb767113b1406580256864710ef7bb44a68d9", "2f43a6eb6660daee8e17dca5ae2ecc4c09faaef5"],
    "frontend/src-tauri/src/desktop_profile.rs": ["6d91128503dc05cf34d2b2be6ba5b30a09b81a2d", "31c5c6639ce69d5527d954d67f64acbc63c8fd1a"],
    "frontend/src-tauri/src/publication_boundary.rs": [None, "873f081e0622e8bdae08076134473e6c34fd9219"],
    "frontend/src-tauri/src/report_file.rs": ["e9086f05df3f572ce0d27f7fcccc19ee2c5833d9", "af597da443c51fe502a481fb842accd1ebcd012a"],
    "desktop/verify_inference_assets.py": [
        "ca74928616b07bd3e603713983b8f6a666536333",
        "0d69a8da989f720e845aa7c4dfcbdcb234d87988"
    ],
    "desktop/static_inference_profile.py": [
        None,
        "e0f5138fcc0690b7a8ff1e92a5f39d6f6cca3ebb"
    ],
    "frontend/src-tauri/src/resource_desktop.rs": [
        "9a8d9e2e2643cd109070e9193ddfb35653e7ed76",
        "1781bdba3fca3b568a70f11703e9af7643f4952b"
    ],
    "frontend/src-tauri/tauri.conf.json": [
        "0dcf6b0650efb2da8c94e55653df5134980f2f10",
        "d2d75c7c55ebe3fed386c46ba3d7e298acd5c052"
    ],
    "frontend/src/App.tsx": [
        "e8327b7329608a65ef31b3afbfddcda8d31bb480",
        "a9798e3d54e28faff486b8063978960f55736c83"
    ],
    "frontend/src/main.tsx": [
        "2586c24eaadf028d09978c4f98779bea31f448e6",
        "b3e3bc3cadbaee00a8389bb71e1baf5becd8b3eb"
    ],
    "frontend/src/UnifiedShell.tsx": [
        "73766da6f829e8242b3299e9b4d21ea98d212881",
        "311b88db988d7626367815da472a6e358f47f534"
    ],
    "frontend/src/nativeCloseConsent.ts": [
        "a7b067d7251f8452d9ac3c29f54247c5ed41efe2",
        "c8f79a97a6b2fc61410d8d12da7a4544f82aa2c8"
    ],
    "frontend/src-tauri/src/lib.rs": [
        "fbb3763dbcb74b39e1f8a066d41df4c5f3650c5d",
        "bbe1ef2d603ef74cb597a2d5885ed6359ed7d115"
    ],
    "frontend/src/QualityWorkspace.tsx": [
        "d471c83cd69a2106e5f7d22f05bd3ce828026fb1",
        "2c0866a960ac848a4f540a530045085cb9f1c6e4"
    ],
    "frontend/tests/p1-native-close-consent.test.cjs": [
        "546cdad68e6f0d17a9644f0cd407d4a580eb45b9",
        "6cd40602107e547cccf5e2d899d7ece018a97aa8"
    ]
}
# Same exact frontend source used by the full production-profile assembly.
ANALYTICS_FRONTEND_PROJECTION = {
    "frontend/src/StudioHome.tsx": ["beb602fa5b4291597453df89f1247703d00fac3d", "ec04faaa4daf63cffb0c280dabfb98e1a0ca9293"],
    "frontend/src/App.tsx": [
        "e8327b7329608a65ef31b3afbfddcda8d31bb480",
        "a9798e3d54e28faff486b8063978960f55736c83"
    ],
    "frontend/src/main.tsx": [
        "2586c24eaadf028d09978c4f98779bea31f448e6",
        "b3e3bc3cadbaee00a8389bb71e1baf5becd8b3eb"
    ],
    "frontend/src/UnifiedShell.tsx": [
        "73766da6f829e8242b3299e9b4d21ea98d212881",
        "311b88db988d7626367815da472a6e358f47f534"
    ],
    "frontend/src/nativeCloseConsent.ts": [
        "a7b067d7251f8452d9ac3c29f54247c5ed41efe2",
        "c8f79a97a6b2fc61410d8d12da7a4544f82aa2c8"
    ],
    "frontend/src-tauri/src/lib.rs": [
        "fbb3763dbcb74b39e1f8a066d41df4c5f3650c5d",
        "bbe1ef2d603ef74cb597a2d5885ed6359ed7d115"
    ],
    "frontend/src/QualityWorkspace.tsx": [
        "d471c83cd69a2106e5f7d22f05bd3ce828026fb1",
        "2c0866a960ac848a4f540a530045085cb9f1c6e4"
    ],
    "frontend/tests/p1-native-close-consent.test.cjs": [
        "546cdad68e6f0d17a9644f0cd407d4a580eb45b9",
        "6cd40602107e547cccf5e2d899d7ece018a97aa8"
    ]
}
PLACEHOLDERS = {
    'models': 'df0b0831adff1826cf1179b459502578c83b13c5',
    'licenses': 'efeea7fde601b89d3825d7df4b5f43db064bedd6',
    'llama-runtime': 'd526b237510f5d8d575c375cd6937ff045e8c0f4',
}
ENGINE = 'pilotodin-engine-x86_64-pc-windows-msvc.exe'
RUNTIME = 'pilotodin-inference-x86_64-pc-windows-msvc.exe'
RUNTIME_SOURCE = '2924a0e26b10f75e3f970443d5fca204cea4cae1'


def git_blob(path):
    identity(path)
    data = path.read_bytes()
    return hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()


def directory(root, relative):
    p = checked_output(root, relative)
    require(p.is_dir() and not getattr(p.lstat(), 'st_file_attributes', 0) & 0x400, 'UNSAFE_DIRECTORY')
    return p


def copy_exact(source, destination, expected):
    require(identity(source) == expected, 'SOURCE_OUTPUT_IDENTITY')
    require(destination.parent.resolve(strict=True) == destination.parent, 'DESTINATION_REDIRECT')
    with source.open('rb') as src, destination.open('xb') as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
    require(identity(destination) == expected, 'STAGED_OUTPUT_IDENTITY')


def projection_changes(product, candidate):
    changes = []
    for relative, (before, after) in PROJECTION.items():
        src = checked_output(candidate, relative)
        require(git_blob(src) == after, 'PROJECTION_CANDIDATE_DRIFT')
        dst = product / relative
        require(dst.parent.resolve(strict=True) == dst.parent, 'PROJECTION_REDIRECT')
        if before is None:
            require(not os.path.lexists(dst), 'PROJECTION_NEW_FILE_EXISTS')
        else:
            require(git_blob(checked_output(product, relative)) == before, 'PROJECTION_BASELINE_DRIFT')
        changes.append((src, dst, before, after))
    return changes


def project_source(product, candidate):
    changes = projection_changes(product, candidate)
    for src, dst, before, after in changes:
        if before is not None:
            dst.unlink()
        copy_exact(src, dst, identity(src))
        require(git_blob(dst) == after, 'PROJECTION_WRITE_DRIFT')


def runtime_output(work, receipt):
    require(receipt['schema'] == 1 and receipt['scope'] == 'STATIC_RUNTIME_NO_MODEL_SAME_JOB'
            and receipt['source'] == RUNTIME_SOURCE and receipt['relative'] == 'build/bin/llama-server.exe'
            and receipt['privateDlls'] == [] and receipt['sourceNotices'] == 10
            and 4 <= receipt['toolNotices'] <= 500, 'RUNTIME_RECEIPT')
    path = checked_output(work, receipt['relative'])
    expected = {k: receipt[k] for k in ('bytes', 'sha256')}
    require(identity(path) == expected, 'RUNTIME_IDENTITY')
    return path, expected


def stage(product, candidate, engine, front, runtime, model, notices, expected, assets):
    """Stage only in the fresh verified product checkout; no acquisition here.

    expected is independently bound by the caller, not a staged manifest.
    assets is the verified candidate's existing inference verifier module.
    On failure retain disposable scratch for reconciliation; never retry here.
    """
    receipt = assets.expected_receipt(expected)
    require(receipt['schema_version'] == 2 and expected['dlls'] == {}, 'STATIC_PROFILE_REQUIRED')
    require(runtime[1] == expected['server'] and set(notices) == set(expected['notices']), 'RESOURCE_BINDING')
    require(identity(model) == expected['model'], 'MODEL_IDENTITY')
    for name, source in notices.items():
        require(identity(source) == expected['notices'][name], 'NOTICE_IDENTITY')
    res = directory(product, 'frontend/src-tauri/resources')
    for name, blob in PLACEHOLDERS.items():
        folder = directory(res, name)
        require({p.name for p in folder.iterdir()} == {'README.md'} and git_blob(checked_output(folder, 'README.md')) == blob, 'RESOURCE_PLACEHOLDER_DRIFT')
    binaries = directory(product, 'frontend/src-tauri/binaries')
    dist = product / 'frontend/dist'
    require(not os.path.lexists(dist) and not any(os.path.lexists(binaries / n) for n in (ENGINE, RUNTIME)), 'STAGE_DESTINATION_EXISTS')
    project_source(product, candidate)
    for name in PLACEHOLDERS:
        (res / name / 'README.md').unlink()
    (res / 'llama-runtime').rmdir()
    copy_exact(engine['path'], binaries / ENGINE, engine['identity'])
    copy_exact(runtime[0], binaries / RUNTIME, runtime[1])
    copy_exact(model, res / 'models' / assets.MODEL_FILE, expected['model'])
    for name, source in notices.items():
        copy_exact(source, res / 'licenses' / name, expected['notices'][name])
    with (res / 'models' / assets.RECEIPT).open('x', encoding='utf-8') as out:
        json.dump(receipt, out, sort_keys=True)
    dist.mkdir()
    for name, row in sorted(front['files'].items()):
        src = checked_output(front['path'], name)
        dst = dist / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        copy_exact(src, dst, row)
    assets.verify_candidate_bundle(product, expected)
    require(identity(binaries / ENGINE) == engine['identity'], 'STAGED_ENGINE_DRIFT')
    return receipt


def read_receipt(root, name):
    path = checked_output(root, name)
    row = identity(path)
    require(0 < row['bytes'] <= 1024 * 1024, 'COMPONENT_RECEIPT_BOUND')
    return json.loads(path.read_text(encoding='utf-8'))


# Child interpreters prevent the engine adapter's temporary venv imports from
# contaminating the frontend or outer controller. The admitted runner owns
# environment, subprocess bounds, logs, exact tools and failure settlement.
PYTHON_ADAPTER = """import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
module=__import__(sys.argv[2])
work,receipt=module.build_for_assembly()
if work != Path(sys.argv[3]): raise RuntimeError('COMPONENT_WORK_ROOT')
with (work/'assembly-component-receipt.json').open('x',encoding='utf-8') as f:
    json.dump(receipt,f,sort_keys=True)
"""


def component_adapter(name, locked_openmp=False):
    require(type(locked_openmp) is bool, "LOCKED_ASSEMBLY_SCOPE")
    if not locked_openmp or name != "engine":
        return PYTHON_ADAPTER
    original = "module.build_for_assembly()"
    require(PYTHON_ADAPTER.count(original) == 1, "LOCKED_ASSEMBLY_ADAPTER")
    return PYTHON_ADAPTER.replace(original,
        "module.build_for_assembly(private_system_runtime=True, private_locked_openmp=True)", 1)


def private_compile_environment(environment, uninstrumented=False):
    require(type(uninstrumented) is bool, "UNINSTRUMENTED_SCOPE")
    require(not any(k.upper() == "PILOTODIN_RAPID_PROFILE_WITNESS" for k in environment),
            "WITNESS_ENV_PREEXISTING")
    result = dict(environment)
    if not uninstrumented:
        result["PILOTODIN_RAPID_PROFILE_WITNESS"] = "synthetic-operation-63"
    return result


class ComponentRunner:
    def __init__(self, candidate, runner, python, pwsh, run, *, locked_openmp=False):
        require(type(locked_openmp) is bool, 'LOCKED_ASSEMBLY_SCOPE')
        self.locked_openmp = locked_openmp
        self.candidate, self.runner = Path(candidate), Path(runner)
        self.python, self.pwsh, self.run = python, pwsh, run

    def python_component(self, name, folder, module, seconds):
        root = self.runner / (OP + '-' + name)
        path = directory(self.candidate, folder)
        self.run([self.python, '-I', '-B', '-c', component_adapter(name, self.locked_openmp), path, module, root],
                 cwd=self.candidate, seconds=seconds, native=True)
        return read_receipt(root, 'assembly-component-receipt.json')

    def engine(self):
        return self.python_component('engine', 'qa/hosted-engineering/pillow-corrected', 'assembly_engine', 6900)

    def frontend(self):
        return self.python_component('frontend', 'qa/p4_production_kit', 'assembly_frontend', 1020)

    def runtime_admission(self):
        # The same exact host/image guards run again in the normal runtime build.
        script = checked_output(self.candidate, 'qa/p4_production_kit/assembly_runtime.ps1')
        output = self.run([self.pwsh, '-NoProfile', '-NonInteractive', '-File', script, '-AdmissionOnly'],
                          cwd=self.candidate, seconds=120)
        require(sum(line.startswith('M01_HOST_ADMISSION_PASS ') for line in output.splitlines()) == 1,
                'RUNTIME_ADMISSION_RECEIPT_MISSING')

    def runtime(self):
        script = checked_output(self.candidate, 'qa/p4_production_kit/assembly_runtime.ps1')
        self.run([self.pwsh, '-NoProfile', '-NonInteractive', '-File', script],
                 cwd=self.candidate, seconds=1800, native=True)
        return read_receipt(self.runner / (OP + '-runtime'), 'assembly-runtime-receipt.json')


def assemble(runner, candidate, binding):
    """Call only from a separately admitted outer Windows operation.

    Binding owns exact host/authority, aggregate deadline, isolated subprocess
    execution, source/rights checks, and final output verification. No CLI.
    This function never grants authority, downloads independently, or launches
    the product; native compile and model custody are supplied by that binding.
    """
    runner = Path(runner)
    require(runner.is_absolute() and runner.resolve(strict=True) == runner, 'RUNNER_ROOT')
    roots = {name: runner / (OP + '-' + name) for name in ('engine', 'frontend', 'runtime')}
    require(not any(os.path.lexists(p) for p in roots.values()), 'ASSEMBLY_SCRATCH_EXISTS')
    binding.preflight(candidate, roots)
    # Model/notice and shell feasibility are admitted before expensive builds.
    binding.admit_inputs()
    # Verify the changed React/TypeScript witness before the expensive engine build.
    front = verify_frontend(roots['frontend'], binding.frontend())
    engine = verify_engine(roots['engine'], binding.engine())
    runtime = runtime_output(roots['runtime'], binding.runtime())
    product = directory(roots['engine'], 'product')
    binding.verify_source(product, BASELINE)
    model, notices, expected, assets = binding.resources(runtime[1])
    manifest = stage(product, candidate, engine, front, runtime, model, notices, expected, assets)
    result = binding.compile_and_verify(product, manifest)
    # Only a successful independently checked result allows normal settlement.
    binding.settle(roots, result)
    return result


if __name__ == '__main__':
    raise SystemExit('STOP: no admitted assembly execution binding')
