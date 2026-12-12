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


def consume(plan, records, build_receipt, inspection_output, kit, source, work, archives, wheel_root, bootstrap, run):
    """Call only within reviewed disposable Windows controller; run owns bounds.

    Caller must verify source/host/rights, paths and current build custody first.
    Leaves the frozen executable in same-job scratch for its actual consumer.
    No launch, staging into product, distribution or cleanup is performed here.
    """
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
    smoke = run([python, "-I", "-B", "-c", "import sys,json;sys.path.insert(0,sys.argv[1]);from python_kit import reportlab_smoke;print(json.dumps(reportlab_smoke()))", Path(kit.__file__).resolve().parent], cwd=work, seconds=90)
    need(json.loads(smoke)["status"] == "GENERATED_IMAGE_PDF_PASS", "PDF_CONSUMER")
    font = json.loads(run([python, "-I", "-B", source / "tools/p2_pdf_release_bundle_preflight.py"], cwd=work, seconds=60))
    script = Path(__file__).resolve().with_name("frozen_content_receipt.py")
    receipt = script.with_name("python_rights_inventory_48892540616.json")
    actual_pillow = {**pillow, "path": str(wheel_root / pillow["filename"])}
    admitted = run([python, "-I", "-B", script, "--preflight", archives, json.dumps(actual_pillow),
                    receipt], cwd=work, seconds=180)
    need("FROZEN_CONTENT_INPUT_PREFLIGHT_PASS" in admitted.splitlines(), "CONTENT_INPUT_PREFLIGHT")
    run(freeze_args(python, source, work, font), cwd=work, seconds=900, native=True)
    engine = work / "dist/pilotodin-engine.exe"
    captured = run([python, "-I", "-B", script, engine, archives, json.dumps(actual_pillow),
                    receipt, work / "rights-evidence", work / "freeze-work/pilotodin-engine/Analysis-00.toc",
                    source], cwd=work, seconds=180)
    rights = json.loads(captured)
    need(rights["engine"] == {k: artifact_identity(engine)[k] for k in ("bytes", "sha256")}
         and rights["redistribution_admitted"] is False, "FROZEN_RIGHTS_IDENTITY")
    return {"graph": graph, "pillow": pillow, "pdf": json.loads(smoke), "engine": artifact_identity(engine),
            "scope": "FROZEN_ENGINE_BUILD_ONLY_NOT_LAUNCHED", "rights": rights}
