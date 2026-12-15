"""QA-only same-job engine consumer. No standalone execution or promotion."""
import hashlib
import json
from pathlib import Path
import re

PIP = "pip==26.3 --hash=sha256:f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13\n"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def expected_versions(plan, lock):
    rows = {r["name"]: (r["version"], r["sha256"]) for r in plan["rows"]}
    rows["pillow"] = (plan["pillow"]["version"], None)
    need(len(rows) == 43, "LOCK_COUNT")
    seen = {}
    for line in lock.splitlines():
        m = re.fullmatch(r"([a-z0-9-]+)==([^\s]+) --hash=sha256:([a-f0-9]{64})", line)
        need(m is not None, "LOCK_SYNTAX")
        name, version, sha = m.groups()
        need(name in rows and name not in seen and version == rows[name][0], "LOCK_IDENTITY")
        need(rows[name][1] is None or sha == rows[name][1], "LOCK_HASH")
        seen[name] = version
    need(set(seen) == set(rows), "LOCK_CLOSURE")
    return {**seen, "pip": "26.3"}


def verify_inventory(raw, expected):
    items = json.loads(raw)
    observed = {normalized(row["name"]): row["version"] for row in items}
    need(len(observed) == len(items) and observed == expected, "INSTALLED_INVENTORY")


def freeze_args(python, source, work, font_policy):
    need(font_policy == {"state": "NOT_APPROVED_LEGACY_ENGINE_ONLY", "include_font_resources": False,
                         "sidecar_pdf_unicode": "DISABLED", "release_approval": "NOT_GRANTED"}, "FONT_POLICY_CHANGED")
    return [python, "-I", "-B", "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
            "--name", "pilotodin-engine", "--paths", source, "--collect-all", "sklearn", "--collect-all", "scipy",
            "--collect-submodules", "sklearn", "--hidden-import", "uvicorn.logging", "--hidden-import", "uvicorn.loops.auto",
            "--hidden-import", "uvicorn.protocols.http.auto", "--hidden-import", "uvicorn.protocols.websockets.auto",
            "--hidden-import", "uvicorn.lifespan.on", "--distpath", work / "dist", "--workpath", work / "freeze-work",
            "--specpath", work, source / "backend/desktop_runner.py"]


def artifact_identity(path):
    need(path.is_file() and not path.is_symlink() and path.resolve(strict=True) == path, "ENGINE_ARTIFACT")
    with path.open("rb") as stream:
        need(stream.read(2) == b"MZ" and path.stat().st_size > 2, "ENGINE_PE_PREFIX")
        stream.seek(0)
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"filename": path.name, "bytes": path.stat().st_size, "sha256": sha}


def freeze_private_system_runtime(python, source, work, font, run, *, locked_openmp=False):
    """Explicit private-development alternative; no production or default activation."""
    from engine_system_runtime import rewrite_spec
    args = freeze_args(python, source, work, font)
    need(locked_openmp is True or locked_openmp is False, "LOCKED_OPENMP_SCOPE")
    openmp_helper = Path(__file__).resolve().with_name("engine_openmp_selection.py")
    if locked_openmp:
        from engine_openmp_selection import MARKER
        # Check actual installed source before Analysis or freezing; never fetch
        # a DLL from an unreviewed source or substitute a host DLL.
        probe = run([python, "-I", "-B", "-c",
                     "import runpy,sys;from pathlib import Path;m=runpy.run_path(sys.argv[1]);"
                     "m['require'](sys.platform=='win32' and sys.prefix!=sys.base_prefix,'OPENMP_PRIVATE_WINDOWS_VENV');"
                     "m['identity'](Path(sys.prefix)/m['MEMBER']);print(m['MARKER'],flush=True)",
                     openmp_helper], cwd=work, seconds=60)
        need(probe.splitlines().count(MARKER) == 1, "LOCKED_OPENMP_PREFLIGHT")
    # Use the same generated recipe options; only build-only flags are removed.
    make = [python, "-I", "-B", "-c",
            "from PyInstaller.utils.cliutils.makespec import run; run()"]
    tail = list(args[args.index("--onefile"):])
    for flag in ("--distpath", "--workpath"):
        i = tail.index(flag)
        del tail[i:i+2]
    run(make + tail, cwd=work, seconds=90)
    spec = work / "pilotodin-engine.spec"
    need(spec.is_file() and not spec.is_symlink() and spec.resolve(strict=True) == spec,
         "PRIVATE_SPEC_IDENTITY")
    helper = Path(__file__).resolve().with_name("engine_system_runtime.py")
    corrected = rewrite_spec(spec.read_text(encoding="utf-8"), helper)
    if locked_openmp:
        anchor = "print('PILOT_SYSTEM_RUNTIME_REMOVED', len(_pilot_system_runtime_removed), flush=True)\n"
        need(corrected.count(anchor) == 1, "LOCKED_OPENMP_SPEC_ANCHOR")
        insertion = (f"_pilot_openmp = _pilot_system_runtime_runpy.run_path({str(openmp_helper)!r})\n"
                     "a.binaries = _pilot_openmp['select_installed'](a.binaries)\n"
                     "print(_pilot_openmp['MARKER'], flush=True)\n")
        corrected = corrected.replace(anchor, anchor + insertion, 1)
        compile(corrected, "<private-locked-openmp-spec>", "exec")
    # Preserve the generated original, and keep the spec basename stable:
    # PyInstaller derives its work directory from the spec name.
    original = work / "pilotodin-engine-original.spec"
    need(not original.exists(), "PRIVATE_SPEC_ORIGINAL_EXISTS")
    spec.rename(original)
    with spec.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(corrected)
    output = run([python, "-I", "-B", "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", work / "dist", "--workpath", work / "freeze-work", spec],
        cwd=work, seconds=900, native=True)
    markers = [line.strip() for line in output.splitlines()
               if line.startswith("PILOT_SYSTEM_RUNTIME_REMOVED ")]
    need(markers == ["PILOT_SYSTEM_RUNTIME_REMOVED 44"], "SYSTEM_RUNTIME_REMOVAL_SCOPE")
    if locked_openmp:
        need(output.splitlines().count(MARKER) == 1, "LOCKED_OPENMP_SPEC_WITNESS")
    return 44


def consume(plan, records, build_receipt, inspection_output, kit, source, work, archives, wheel_root, bootstrap, run, *, private_system_runtime=False, private_locked_openmp=False):
    """Call only within reviewed disposable Windows controller; run owns bounds.

    Caller must verify source/host/rights, paths and current build custody first.
    Leaves the frozen executable in same-job scratch for its actual consumer.
    No launch, staging into product, distribution or cleanup is performed here.
    """
    need(private_locked_openmp is False or
         (private_locked_openmp is True and private_system_runtime is True), "LOCKED_OPENMP_PRIVATE_ONLY")
    need(work.parent.resolve(strict=True) == work.parent and not work.exists(), "FRESH_ENGINE_WORK")
    lock, graph, pillow = kit.complete(plan, records, wheel_root, build_receipt, inspection_output)
    expected = expected_versions(plan, lock)
    work.mkdir()
    lock_path = work / "engine-lock.txt"
    lock_path.write_text(lock, encoding="ascii")
    pip_lock = work / "pip-lock.txt"
    pip_lock.write_text(PIP, encoding="ascii")
    run([bootstrap, "-I", "-B", "-m", "venv", work / "venv"], cwd=work, seconds=150)
    python = work / "venv/Scripts/python.exe"
    prefix = [python, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-input"]
    install = prefix + ["install", "--no-index", "--no-deps", "--only-binary=:all:", "--require-hashes", "--no-cache-dir", "--force-reinstall"]
    run(install + ["--find-links", archives, "-r", pip_lock], cwd=work, seconds=180)
    run(install + ["--find-links", archives, "--find-links", wheel_root, "-r", lock_path], cwd=work, seconds=300)
    run(prefix + ["check"], cwd=work, seconds=60)
    verify_inventory(run(prefix + ["list", "--format=json"], cwd=work, seconds=60), expected)
    if private_system_runtime is True:
        fixture = Path(__file__).resolve().parents[2] / "tests/test_correlation_matrix.py"
        # Test the exact projected source with the locked engine environment.
        need(fixture.is_file() and not fixture.is_symlink(), "SPEARMAN_FIXTURE_PATH")
        data = fixture.read_bytes()
        need(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
             == "26771ac507694ecdead3c8b8806314e48ce38357", "SPEARMAN_FIXTURE_PIN")
        result = run([python, "-I", "-B", "-c",
                      "import runpy,sys;sys.path.insert(0,sys.argv[1]);runpy.run_path(sys.argv[2],run_name='__main__')",
                      source, fixture], cwd=work, seconds=90)
        need("RAPID_SMOKE_SPEARMAN_SOURCE_FIXTURES_PASS 5" in result.splitlines(), "SPEARMAN_SOURCE_FIXTURES")
        print("RAPID_SMOKE_SPEARMAN_SOURCE_FIXTURES_PASS 5", flush=True)
    smoke = run([python, "-I", "-B", "-c", "import sys,json;sys.path.insert(0,sys.argv[1]);from python_kit import reportlab_smoke;print(json.dumps(reportlab_smoke()))", Path(kit.__file__).resolve().parent], cwd=work, seconds=90)
    need(json.loads(smoke)["status"] == "GENERATED_IMAGE_PDF_PASS", "PDF_CONSUMER")
    font = json.loads(run([python, "-I", "-B", source / "tools/p2_pdf_release_bundle_preflight.py"], cwd=work, seconds=60))
    script = Path(__file__).resolve().with_name("frozen_content_receipt.py")
    receipt = script.with_name("python_rights_inventory_48892540616.json")
    actual_pillow = {**pillow, "path": str(wheel_root / pillow["filename"])}
    admitted = run([python, "-I", "-B", script, "--preflight", archives, json.dumps(actual_pillow),
                    receipt], cwd=work, seconds=180)
    need("FROZEN_CONTENT_INPUT_PREFLIGHT_PASS" in admitted.splitlines(), "CONTENT_INPUT_PREFLIGHT")
    if private_system_runtime is True:
        removed = freeze_private_system_runtime(python, source, work, font, run, locked_openmp=private_locked_openmp)
        need(removed == 44, "PRIVATE_RUNTIME_COUNT")
    else:
        need(private_system_runtime is False, "PRIVATE_RUNTIME_SCOPE")
        run(freeze_args(python, source, work, font), cwd=work, seconds=900, native=True)
    engine = work / "dist/pilotodin-engine.exe"
    captured = run([python, "-I", "-B", script, engine, archives, json.dumps(actual_pillow),
                    receipt, work / "rights-evidence", work / "freeze-work/pilotodin-engine/Analysis-00.toc",
                    source], cwd=work, seconds=180)
    rights = json.loads(captured)
    need(rights["engine"] == {k: artifact_identity(engine)[k] for k in ("bytes", "sha256")}
         and rights["redistribution_admitted"] is False, "FROZEN_RIGHTS_IDENTITY")
    result = {"graph": graph, "pillow": pillow, "pdf": json.loads(smoke), "engine": artifact_identity(engine),
              "scope": "FROZEN_ENGINE_BUILD_ONLY_NOT_LAUNCHED", "rights": rights}
    if private_system_runtime is True:
        from engine_system_runtime import OS_RUNTIME
        inv = work / "rights-evidence/inventory.json"
        need(not inv.is_symlink() and inv.stat().st_size <= 32*1024**2
             and hashlib.sha256(inv.read_bytes()).hexdigest() == rights["inventory"]["sha256"],
             "PRIVATE_INVENTORY_IDENTITY")
        inventory = json.loads(inv.read_text(encoding="utf-8"))
        assets = inventory["contents"]["assets"]
        need(not any(row["path"].casefold() in OS_RUNTIME for row in assets),
             "PRIVATE_RUNTIME_STILL_BUNDLED")
        vcomp = [row for row in assets if row["path"].casefold() == "vcomp140.dll"]
        need(len(vcomp) == 1, "PRIVATE_OPENMP_PRESERVATION")
        result["private_system_runtime"] = {"removed": removed, "bundled_os_runtime": 0,
            "openmp": {k: vcomp[0][k] for k in ("bytes", "sha256")},
            "redistribution_admitted": False}
        if private_locked_openmp:
            from engine_openmp_selection import verify_frozen_assets
            # The pre-transform Analysis-00.toc is not a receipt for the
            # selected member. This is a separate exact frozen-byte witness.
            result["private_system_runtime"]["locked_openmp"] = verify_frozen_assets(assets)
    return result
