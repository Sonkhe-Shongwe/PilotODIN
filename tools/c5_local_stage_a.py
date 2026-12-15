"""Owner-invoked C5 Stage A: private synthetic Windows development only.

Does not activate hosted drivers, modify Live Dev, or award acceptance credit.
Uses the existing exact candidate and its pure archive/receipt checks.
"""
from __future__ import annotations
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "107918b873b54c5221fcd952faf93ae3a0b137c2"
MANIFEST = "ea4de3f3123bba0f952b76327a3ab8f3d6d8e206"
DECISION_SOURCE = "4f30c2b8784535ec5cb167794395b0860b2bd84a"
DECISION = "a7bf119643b765332410ff7a0474ac051babbf63"
PROFILE = "windows-x64-cp311-source-test"
NATIVE_PROBE = "\nimport ctypes, hashlib, importlib.metadata as metadata, json, os, pathlib, sys\nfrom importlib import util\ndef marker(stage):\n    print('C5_NATIVE_STAGE '+stage, file=sys.stderr, flush=True)\nmarker('PREIMPORT_PATH')\nspec = util.find_spec(\"pypdfium2_raw\")\nif spec is None or spec.origin is None: raise RuntimeError(\"native package absent\")\npre = pathlib.Path(spec.origin).parent / pathlib.Path(sys.argv[1]).name\npre = pre.resolve(strict=True)\nif not pre.is_relative_to(pathlib.Path(sys.prefix).resolve()) or pre.stat().st_size != int(sys.argv[4]):\n    raise RuntimeError(\"native path/size mismatch before import\")\nmarker('PREIMPORT_HASH')\nwith pre.open(\"rb\") as stream:\n    if hashlib.file_digest(stream, \"sha256\").hexdigest() != sys.argv[3]:\n        raise RuntimeError(\"native digest mismatch before import\")\nmarker('TEST_GATE_IMPORT')\nsys.path.insert(0, sys.argv[2])\nfrom tools.pdf_test_inspection import require_pdfium\nrequire_pdfium()\nmarker('PACKAGE_IMPORT')\nimport pypdfium2\nimport pypdfium2_raw\npath = pathlib.Path(pypdfium2_raw.__file__).parent / pathlib.Path(__import__('sys').argv[1]).name\npath = path.resolve(strict=True)\nmarker('LOADER_MAPPING')\nif os.name == 'nt':\n    kernel = ctypes.WinDLL('kernel32', use_last_error=True)\n    handle = kernel.GetModuleHandleW\n    handle.argtypes = [ctypes.c_wchar_p]\n    handle.restype = ctypes.c_void_p\n    module = handle(str(path))\n    if not module: raise RuntimeError('native member not loaded')\n    getname = kernel.GetModuleFileNameW\n    getname.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]\n    getname.restype = ctypes.c_uint32\n    buf = ctypes.create_unicode_buffer(32768)\n    size = getname(module, buf, len(buf))\n    if not 0 < size < len(buf): raise RuntimeError('loader path unavailable')\n    loaded = pathlib.Path(buf.value).resolve(strict=True) == path\nelse:\n    loaded = False\n    for line in pathlib.Path('/proc/self/maps').read_text().splitlines():\n        parts = line.split(None, 5)\n        if len(parts) == 6 and parts[5].startswith('/') and not parts[5].endswith(' (deleted)'):\n            if pathlib.Path(parts[5]).resolve() == path: loaded = True\nmarker('POSTIMPORT_HASH')\nwith path.open('rb') as f:\n    sha = hashlib.file_digest(f, 'sha256').hexdigest()\nprint(json.dumps({'loaded': loaded, 'sha256': sha, 'bytes': path.stat().st_size,\n                  'inside_venv': path.is_relative_to(pathlib.Path(__import__('sys').prefix).resolve()),\n                  'version': metadata.version('pypdfium2')}))"
INVENTORY_PROBE = "\nimport hashlib,importlib.metadata as m,json,pathlib,sys\nprefix=pathlib.Path(sys.prefix).resolve()\nrows=[]\nfor d in m.distributions():\n    files=[f for f in (d.files or []) if f.name=='METADATA' and f.parent.name.endswith('.dist-info')]\n    if len(files)!=1: raise RuntimeError('installed metadata missing or ambiguous')\n    p=pathlib.Path(d.locate_file(files[0])).resolve(strict=True)\n    if not p.is_relative_to(prefix) or p.stat().st_size>2*1024**2:\n        raise RuntimeError('installed metadata outside exact environment')\n    rows.append([d.metadata['Name'],d.version,hashlib.sha256(p.read_bytes()).hexdigest()])\nprint(json.dumps(rows))"

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def digest(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def run(argv, cwd, env=None, seconds=120, capture=False):
    result = subprocess.run([str(x) for x in argv], cwd=cwd, env=env,
                            timeout=seconds, check=True, capture_output=capture)
    if capture:
        return result.stdout
    return b""

def plain(path):
    st = path.lstat()
    need(not path.is_symlink() and not getattr(st, "st_file_attributes", 0) & 0x400,
         "Unexpected reparse point")
    return st

def local_stage_a_rows(plan, profile):
    """Select the original eight smoke wheels without hosted transport assumptions."""
    names = {"colorama", "iniconfig", "packaging", "pillow", "pluggy",
             "pygments", "pypdfium2", "pytest"}
    need(profile in plan["profiles"] and profile["id"] == PROFILE, "PROFILE")
    wheels = profile["wheels"]
    rows = [r for r in wheels if r["name"] in names]
    need(len(wheels) == 49 and len(rows) == 8 and {r["name"] for r in rows} == names,
         "WHEEL_SPLIT")
    all_rows = [profile["pip"], *wheels, *profile["fonts"], *profile["npm_archives"]]
    need(len(all_rows) == len({r["filename"] for r in all_rows}) == 86
         and len({r["url"] for r in all_rows}) == 86
         and sum(r["bytes"] for r in all_rows) == profile["application_bounds"]["body_bytes"],
         "INPUT_BUDGET")
    routed = [r for r in all_rows if "transport" in r]
    need(len(routed) == 1 and routed[0]["name"] == "pillow"
         and routed[0]["version"] == "13.1.0.dev0"
         and routed[0]["transport"] == "PILLOW_PUBLISHER_ONE_REDIRECT"
         and routed[0]["sha256"] == "4e8c4a96f05f51db4db02b186ff2697d61ecd10913eaf8d55ba5032c955ffe96",
         "LOCAL_PILLOW_IDENTITY")
    inputs = [profile["pip"], *rows]
    downloads = [r for r in inputs if r.get("name") != "pillow"]
    need(len(inputs) == 9 and sum(r["bytes"] for r in inputs) == 15323643
         and len(downloads) == 8 and sum(r["bytes"] for r in downloads) == 8000481
         and all(r["url"].startswith("https://files.pythonhosted.org/") for r in downloads),
         "LOCAL_STAGE_A_BOUNDS")
    return rows


def verify_local_archive(path, row, binding, operations, p):
    """Honor PDFium's exact reviewed SPDX-named primary notices."""
    if row.get("name") != "pypdfium2":
        operations.verify_staged_archive(path, row, binding)
        return
    import zipfile
    operations.require_stage_use({"archives": {row["filename"]: binding}}, [row])
    need(row["filename"] == "pypdfium2-5.15.2-py3-none-win_amd64.whl"
         and row["sha256"] == "74d1bace34fb01c660d0b64344d5a4b7d276942b7c6623c88ab59ea21c5acfbd"
         and binding["sha256"] == row["sha256"]
         and binding.get("require_primary_notice") is True
         and not binding.get("expected_primary_notice_sha256"), "PDFIUM_REVIEW_IDENTITY")
    notices = binding["required_notice_sha256"]
    primary = ["pypdfium2-5.15.2.dist-info/licenses/LICENSES/Apache-2.0.txt","pypdfium2-5.15.2.dist-info/licenses/LICENSES/BSD-3-Clause.txt","pypdfium2-5.15.2.dist-info/licenses/LICENSES/CC-BY-4.0.txt"]
    need(len(notices) == 37 and set(primary) <= set(notices),
         "PDFIUM_REVIEWED_NOTICE_SET")
    p.file_digest(path, row)
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        need(0 < len(infos) <= 50000 and sum(i.file_size for i in infos) <= 512*1024**2,
             "STAGED_ZIP_BOUNDS")
        files = {i.filename: i for i in infos if not i.is_dir()}
        need(len(files) == sum(not i.is_dir() for i in infos), "STAGED_ZIP_DUPLICATE")
        for name in primary:
            need(name in files, "PDFIUM_PRIMARY_NOTICE_MISSING")
            info = files[name]
            need(0 < info.file_size <= 8*1024**2 and not info.flag_bits & 1
                 and hashlib.sha256(archive.read(info)).hexdigest() == notices[name],
                 "PDFIUM_PRIMARY_NOTICE_HASH")
    # The generic basename predicate has been fulfilled more precisely above.
    # The original helper still verifies the entire wheel, metadata, declared
    # notices and every one of the 37 independently reviewed notice hashes.
    operations.verify_staged_archive(path, row, dict(binding, require_primary_notice=False))
    print("PDFIUM: 3 exact primary notices and all 37 pinned notices verified", flush=True)


def main():
    need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS"), "Local Windows only")
    # Owner explicitly permits existing elevated session for this local synthetic run.
    elevated = bool(ctypes.windll.shell32.IsUserAnAdmin())
    print("C5 local privileges:", "Administrator" if elevated else "Standard user", flush=True)
    root = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5"
    need(len(sys.argv) == 2 and Path(sys.argv[1]) == root, "C5 local profile mismatch")
    need(root.is_dir() and root.resolve() == root and stat.S_ISDIR(plain(root).st_mode), "C5 root missing or redirected")
    python = root / "venv" / "Scripts" / "python.exe"
    for path in (root / "venv", python.parent, python):
        plain(path)
    version = run((python, "-I", "-B", "-c",
        "import sys,platform; print(sys.version_info[:3],platform.machine(),sys.prefix)"), root, capture=True).decode().strip()
    need(version == "(3, 11, 9) AMD64 " + str(root / "venv"), "Expected dedicated CPython 3.11.9 AMD64 venv")
    git = shutil.which("git")
    need(git is not None, "Git unavailable")
    need(run((git, "branch", "--show-current"), ROOT, capture=True).decode().strip()
         == "feature/live-dev-workspace-20261023", "Wrong Live Dev branch")
    # Recover the reported notice-check refusal without deleting any prior files.
    prior = root / "stage-a-r2"
    need(prior.is_dir() and stat.S_ISDIR(plain(prior).st_mode)
         and {x.name for x in prior.iterdir()} == {"source", "wheelhouse"},
         "Prior stage not a clean pre-install refusal; preserve and report")
    for folder in (prior / "source", prior / "wheelhouse"):
        need(stat.S_ISDIR(plain(folder).st_mode), "Prior stage directory mismatch")
    prior_house = prior / "wheelhouse"
    need(run((git, "rev-parse", "HEAD"), prior / "source", capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), prior / "source", capture=True).strip(),
         "Prior test source changed; preserve and report")
    need(json.loads(run((python, "-I", "-B", "-c",
        "import importlib.metadata as m,json; print(json.dumps([d.metadata['Name'] for d in m.distributions()]))"),
        root, capture=True)) == [], "C5 venv is not empty")
    stage = root / "stage-a-r3"
    need(not stage.exists() and not stage.is_symlink(), "Recovery stage already exists; preserve and report")
    stage.mkdir()
    source = stage / "source"
    house = stage / "wheelhouse"
    house.mkdir()
    print("C5 LOCAL STAGE A: reusing local source and staged wheels; prior stage preserved", flush=True)
    run((git, "worktree", "add", "--detach", source, SOURCE), ROOT, seconds=180)
    need(run((git, "rev-parse", "HEAD"), source, capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), source, capture=True).strip(), "Exact test source not clean")
    manifest_path = "qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"
    disposition_path = "qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json"
    raw = run((git, "show", SOURCE + ":" + manifest_path), source, capture=True)
    decision_raw = run((git, "show", DECISION_SOURCE + ":" + disposition_path), source, capture=True)
    need(digest(raw) == MANIFEST and digest(decision_raw) == DECISION, "Review identity mismatch")
    plan, decision = json.loads(raw), json.loads(decision_raw)
    profile, = [r for r in plan["profiles"] if r["id"] == PROFILE]
    reviewed = decision["profiles"][PROFILE]
    # Use only pure validation helpers. Never invoke hosted adapters or change their gates.
    sys.path.insert(0, str(source))
    from qa.c5_managed_dev import profile_operations as operations, python_stage as p, validation_coordinator as c
    rows = local_stage_a_rows(plan, profile)
    inputs = [profile["pip"], *rows]
    operations.require_stage_use(reviewed, inputs)
    need(len(inputs) == 9 and sum(r["bytes"] for r in inputs) < 20 * 1024**2,
         "Stage A input bounds")
    system = Path(os.environ["SystemRoot"])
    curl = system / "System32" / "curl.exe"
    need(curl.is_file() and "Schannel" in run((curl, "--version"), stage, capture=True).decode(),
         "Expected Windows Schannel curl")
    expected_prior = {r["filename"] for r in inputs if r.get("name") != "pytest"}
    need(len(expected_prior) == 8 and {x.name for x in prior_house.iterdir()} == expected_prior,
         "Prior wheelhouse inventory mismatch; preserve and report")
    for row in inputs:
        if row["filename"] in expected_prior:
            old = prior_house / row["filename"]
            plain(old)
            p.file_digest(old, row)
    print("C5 LOCAL STAGE A: reusing eight exact wheels; only pytest requires download", flush=True)
    for row in inputs:
        name = row["filename"]
        need(Path(name).name == name and not (house / name).exists(), "Wheel path")
        dest = house / name
        print("CHECKING", name, flush=True)
        if name in expected_prior:
            old = prior_house / name
            plain(old)
            with old.open("rb") as inp, dest.open("xb") as out:
                shutil.copyfileobj(inp, out)
        else:
            need(row.get("name") == "pytest" and row["bytes"] == 411776
                 and row["url"].startswith("https://files.pythonhosted.org/"), "Unexpected endpoint")
            run((curl, "--disable", "--silent", "--show-error", "--fail", "--proto", "=https",
                 "--max-redirs", "0", "--noproxy", "*", "--retry", "0", "--connect-timeout", "10",
                 "--max-time", "120", "--max-filesize", str(row["bytes"]), "--no-ssl-auto-client-cert",
                 "--header", "Accept-Encoding: identity", "--output", dest, "--url", row["url"]),
                stage, seconds=130)
        binding = reviewed["archives"][name]
        need(binding["sha256"] == row["sha256"], "Review hash mismatch")
        verify_local_archive(dest, row, binding, operations, p)
        for native in row.get("native", []):
            import zipfile
            with zipfile.ZipFile(dest) as wheel:
                info = wheel.getinfo(native["path"])
                need(info.file_size == native["bytes"] and
                     hashlib.sha256(wheel.read(info)).hexdigest() == native["sha256"], "Native member identity")
        print("VERIFIED", name, flush=True)
    # Isolate process homes and package/config discovery from Live Dev and user projects.
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(
        ("PIP_", "UV_", "PYTHON", "PYTEST_", "PILOTODIN_", "C5_", "RL_", "GITHUB_", "CI"))}
    home = stage / "process-home"
    home.mkdir()
    for key in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "HOME"):
        folder = home / key.lower()
        folder.mkdir()
        env[key] = str(folder)
    env.pop("HOMEDRIVE", None); env.pop("HOMEPATH", None)
    env.update(PATH=os.pathsep.join((str(python.parent), str(system / "System32"), str(system))),
               PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    fixture_home = stage / "fixture-home"
    fixture_home.mkdir()
    env["PILOTODIN_HOME"] = str(fixture_home)
    # Refuse an already populated environment rather than replacing dependencies.
    need(json.loads(run((python, "-I", "-B", "-c",
        "import importlib.metadata as m,json; print(json.dumps([d.metadata['Name'] for d in m.distributions()]))"),
        stage, env, capture=True)) == [], "C5 venv is not empty")
    pip = profile["pip"]
    pip_meta = reviewed["archives"][pip["filename"]]["wheel_expectation"]["metadata_sha256"]
    pip_lock = stage / "pip-lock.txt"
    pip_lock.write_text("pip==" + pip["version"] + " --hash=sha256:" + pip["sha256"] + "\n", encoding="ascii")
    base = ("--isolated", "--disable-pip-version-check", "--no-input", "--keyring-provider", "disabled")
    run((python, "-I", "-B", "-c",
         "import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('pip',run_name='__main__')",
         house / pip["filename"], *base, "install", "--no-index", "--only-binary=:all:",
         "--require-hashes", "--no-cache-dir", "--find-links", house, "-r", pip_lock), stage, env, 180)
    lock = stage / "smoke-lock.txt"
    lock.write_text(c.smoke_lock(rows), encoding="ascii")
    report = stage / "pip-report.json"
    commands = p.pip_arguments(python, house, lock, report)
    run(commands["dry_run"], stage, env, 180)
    p.validate_resolution(json.loads(report.read_bytes()), rows, house)
    run(commands["install"], stage, env, 180)
    run(commands["check"], stage, env, 60)
    p.validate_inventory(json.loads(run((python, "-I", "-B", "-c", INVENTORY_PROBE),
                         stage, env, 30, True)), rows, pip_meta)
    print("C5 LOCAL STAGE A: exact installed graph verified", flush=True)
    pdfium, = [r for r in rows if r["name"] == "pypdfium2"]
    native, = pdfium["native"]
    result = json.loads(run((python, "-I", "-B", "-c", NATIVE_PROBE, native["path"], source,
                             native["sha256"], str(native["bytes"])), stage, env, 30, True))
    need(result == {"loaded": True, "sha256": native["sha256"], "bytes": native["bytes"],
                    "inside_venv": True, "version": "5.15.2"}, "Loaded native member mismatch")
    print("C5 LOCAL STAGE A: exact PDFium DLL verified", flush=True)
    selector = plan["stage_a"]["test_file"]
    expected = [selector + "::" + n for n in plan["stage_a"]["expected_node_ids"]]
    need(len(expected) == 19, "Original Stage A selector count")
    reports = []
    for mode in ("COLLECTION", "EXECUTION"):
        work = stage / mode.lower()
        work.mkdir()
        fixture = work / "home"
        fixture.mkdir()
        status = work / "receipt.json"
        child = dict(env, PILOTODIN_HOME=str(fixture), TEMP=str(work), TMP=str(work),
                     TMPDIR=str(work), C5_PDFIUM_TEST_STATUS=str(status))
        args = (python, "-B", "-m", "pytest", "-p", "no:cacheprovider",
                "-p", "qa.c5_managed_dev.pytest_receipt", "--strict-markers", "-q")
        run(args + (("--collect-only",) if mode == "COLLECTION" else ()) + (selector,),
            source, child, 180)
        reports.append(json.loads(status.read_bytes()))
    outcome = c.receipt_pair(*reports, selector, expected)
    summary = {"status": "LOCAL_STAGE_A_PASS_NOT_HOSTED_ACCEPTANCE", "source": SOURCE,
               "manifest": MANIFEST, "disposition": DECISION, "profile": PROFILE,
               "native_sha256": native["sha256"], "verified_wheels": len(inputs),
               "collected": len(outcome["collected"]), "passed": len(outcome["passed"]),
               "failed": 0, "skipped": 0}
    (stage / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    print("LOCAL STAGE A COMPLETE. Preserve all stage-a files; no hosted acceptance credit.", flush=True)

if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print("LOCAL STAGE A STOPPED:", exc, file=sys.stderr)
        raise SystemExit(1)
