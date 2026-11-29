"""Owner-invoked C5 Stage B Python/report development, not hosted acceptance."""
from __future__ import annotations
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import zipfile

# Load the exact already integrated local Stage A helpers without hosted activation.
spec = importlib.util.spec_from_file_location("local_stage_a", Path(__file__).with_name("c5_local_stage_a.py"))
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
ROOT, SOURCE, MANIFEST, DECISION, PROFILE = a.ROOT, a.SOURCE, a.MANIFEST, a.DECISION, a.PROFILE
need, run, plain = a.need, a.run, a.plain
REPORTLAB_PROBE = "\nimport ast, hashlib, importlib.metadata as metadata, os, pathlib, sys\nfrom importlib.machinery import PathFinder\nroot=pathlib.Path(sys.argv[1]).resolve(strict=True)\nscratch=pathlib.Path(sys.argv[2]).resolve(strict=True)\nprefix=pathlib.Path(sys.prefix).resolve(strict=True)\nhome=pathlib.Path.home().resolve(strict=True)\ndef need(ok, code):\n    if not ok: raise RuntimeError(code)\nneed(prefix.is_relative_to(scratch) and home.is_relative_to(scratch), 'REPORTLAB_PRIVATE_CONTEXT')\nneed(not any(k.upper().startswith('RL_') for k in os.environ), 'REPORTLAB_ENV')\nneed(not os.path.lexists(home/'.reportlab_settings'), 'REPORTLAB_HOME_SETTINGS')\nsearch=[str(root),str(root/'tools'),str(root/'backend'),str(root/'tests'),str(scratch),*sys.path]\nneed(PathFinder.find_spec('reportlab_settings', search) is None, 'REPORTLAB_EXTERNAL_SETTINGS')\nspec=PathFinder.find_spec('reportlab', search)\nneed(spec is not None and spec.origin is not None and spec.submodule_search_locations is not None, 'REPORTLAB_SPEC')\npackage=pathlib.Path(spec.origin).resolve(strict=True).parent\nneed(package.is_relative_to(prefix) and metadata.version('reportlab')=='5.1.2', 'REPORTLAB_VERSION_OR_ORIGIN')\nneed(PathFinder.find_spec('reportlab.local_rl_settings', [str(package)]) is None, 'REPORTLAB_LOCAL_SETTINGS')\nsettings=package/'rl_settings.py'\nneed(settings.is_file() and not settings.is_symlink() and settings.stat().st_size<=131072, 'REPORTLAB_SETTINGS_FILE')\nraw=settings.read_bytes()\nneed(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\\0'+raw).hexdigest()==sys.argv[3], 'REPORTLAB_SETTINGS_SOURCE')\ntree=ast.parse(raw)\nwanted={'std14Embed':False,'toColorCanUse':'rl_extended_literal_eval'}\nobserved={}\nfor node in tree.body:\n    if isinstance(node, ast.Assign):\n        for target in node.targets:\n            if isinstance(target, ast.Name) and target.id in wanted:\n                need(target.id not in observed, 'REPORTLAB_SETTING_DUPLICATE')\n                observed[target.id]=ast.literal_eval(node.value)\nneed(observed==wanted,'REPORTLAB_SETTINGS_DEFAULTS')\nprint('REPORTLAB_512_STATIC_CONTEXT_OK')"
EXPECTED_A = {"status":"LOCAL_STAGE_A_PASS_NOT_HOSTED_ACCEPTANCE","source":"107918b873b54c5221fcd952faf93ae3a0b137c2","manifest":"ea4de3f3123bba0f952b76327a3ab8f3d6d8e206","disposition":"a7bf119643b765332410ff7a0474ac051babbf63","profile":"windows-x64-cp311-source-test","native_sha256":"42d87f68957d745ce9377dfb1d8d63691e19082a7ec29ff421d22779d3142b29","verified_wheels":9,"collected":19,"passed":19,"failed":0,"skipped":0}

def read_json(path, w):
    st = plain(path)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= 2*1024**2,
         "Receipt identity or size")
    return w.strict_json(w.checked_bytes(path, st.st_size))

def write_json(path, payload):
    with path.open("x", encoding="utf-8") as out:
        json.dump(payload, out, indent=2)
        out.write("\n")

def clean_environment(stage, python, system):
    # No inherited user credentials, product configuration, package indexes or Python hooks.
    env = {k:v for k,v in os.environ.items() if k.upper() in
           {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT",
            "OS", "PROCESSOR_ARCHITECTURE", "PROCESSOR_IDENTIFIER", "NUMBER_OF_PROCESSORS"}}
    home = stage / "process-home"
    home.mkdir()
    for key in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "HOME"):
        folder = home / key.lower()
        folder.mkdir()
        env[key] = str(folder)
    env.update(PATH=os.pathsep.join((str(python.parent), str(system / "System32"), str(system))),
               PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PIP_CONFIG_FILE=os.devnull,
               PIP_NO_INDEX="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    fixture_home = stage / "fixture-home"
    fixture_home.mkdir()
    env["PILOTODIN_HOME"] = str(fixture_home)
    return env

def native_check(python, profile, source, stage, env):
    pdfium, = [r for r in profile["wheels"] if r["name"] == "pypdfium2"]
    native, = pdfium["native"]
    result = json.loads(run((python, "-I", "-B", "-c", a.NATIVE_PROBE, native["path"], source,
                             native["sha256"], str(native["bytes"])), stage, env, 30, True))
    need(result == {"loaded": True, "sha256": native["sha256"], "bytes": native["bytes"],
                    "inside_venv": True, "version": "5.15.2"}, "Loaded native member mismatch")
    return native["sha256"]

def inventory(python, rows, stage, env, pip_meta, p):
    p.validate_inventory(json.loads(run((python, "-I", "-B", "-c", a.INVENTORY_PROBE),
                         stage, env, 30, True)), rows, pip_meta)

def verify_wheel(path, row, decision, ops, p):
    plain(path)
    need(decision["sha256"] == row["sha256"], "Review hash mismatch")
    a.verify_local_archive(path, row, decision, ops, p)
    for member in row.get("native", []):
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo(member["path"])
            need(info.file_size == member["bytes"] and
                 a.hashlib.sha256(archive.read(info)).hexdigest() == member["sha256"],
                 "Native member identity")

LOCAL_RECEIPT_PLUGIN = "import json\nimport os\nfrom pathlib import Path\nfrom _pytest.subtests import SubtestReport\nfrom qa.c5_managed_dev import pytest_receipt as base\npytest_collection_finish = base.pytest_collection_finish\npytest_collectreport = base.pytest_collectreport\npytest_internalerror = base.pytest_internalerror\n_subtests = {}\ndef pytest_runtest_logreport(report):\n    if isinstance(report, SubtestReport):\n        if report.when != \"call\" or report.outcome != \"passed\" or hasattr(report, \"wasxfail\"):\n            base._errors = True\n            base.pytest_runtest_logreport(report)\n        else:\n            _subtests[report.nodeid] = _subtests.get(report.nodeid, 0) + 1\n        return\n    base.pytest_runtest_logreport(report)\ndef pytest_sessionfinish(session, exitstatus):\n    if set(_subtests) - set(base._collected) or (session.config.option.collectonly and _subtests):\n        base._errors = True\n    base.pytest_sessionfinish(session, exitstatus)\n    with Path(os.environ[\"C5_PDFIUM_TEST_STATUS\"] + \".subtests.json\").open(\"x\", encoding=\"ascii\") as stream:\n        json.dump(_subtests, stream, sort_keys=True)\n"

def run_selector(python, source, stage, env, selector, expected, c, w, plugin_dir):
    stage.mkdir()
    reports = []
    for mode in ("COLLECTION", "EXECUTION"):
        child = c.consolidated_fixture_environment(selector, mode, stage, env)
        status = stage / (mode.lower() + ".json")
        child["C5_PDFIUM_TEST_STATUS"] = str(status)
        child["PYTHONPATH"] = os.pathsep.join((str(source), str(plugin_dir)))
        args = (python, "-B", "-m", "pytest", "-p", "no:cacheprovider",
                "-p", "c5_local_receipt", "--strict-markers", "-q")
        run(args + (("--collect-only",) if mode == "COLLECTION" else ()) + (selector,),
            source, child, 180)
        reports.append(read_json(status, w))
        subtests = read_json(Path(str(status) + ".subtests.json"), w)
        need(isinstance(subtests, dict) and set(subtests) <= set(reports[-1]["collected"])
             and all(type(n) is int and n > 0 for n in subtests.values())
             and (mode != "COLLECTION" or not subtests), "SUBTEST_RECEIPT")
        if mode == "EXECUTION" and selector == "tests/test_p2_pdf_unicode_context_devqa.py":
            need(sum(subtests.values()) == 8, "EXPECTED_EIGHT_SUBTESTS")
    return c.receipt_pair(*reports, selector, expected)

def main():
    need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS"), "Local Windows only")
    print("C5 local privileges:", "Administrator" if ctypes.windll.shell32.IsUserAnAdmin()
          else "Standard user", flush=True)
    root = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5"
    need(len(sys.argv) == 2 and Path(sys.argv[1]) == root and root.resolve() == root
         and stat.S_ISDIR(plain(root).st_mode), "C5 local profile mismatch")
    python = root / "venv" / "Scripts" / "python.exe"
    prior = root / "stage-a-r3"
    for folder in (root / "venv", python.parent, prior, prior / "source", prior / "wheelhouse",
                   prior / "collection", prior / "execution"):
        need(stat.S_ISDIR(plain(folder).st_mode), "Missing prior C5 directory")
    plain(python)
    git = shutil.which("git")
    need(git is not None, "Git unavailable")
    need(run((git, "branch", "--show-current"), ROOT, capture=True).decode().strip()
         == "feature/live-dev-workspace-20261023", "Wrong Live Dev branch")
    need(run((git, "rev-parse", "HEAD"), prior / "source", capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), prior / "source", capture=True).strip(),
         "Prior source changed")
    old_stage = root / "stage-b-python"
    for folder in (old_stage, old_stage / "source", old_stage / "wheelhouse"):
        need(stat.S_ISDIR(plain(folder).st_mode), "Prior Stage B directory")
    need(run((git, "rev-parse", "HEAD"), old_stage / "source", capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), old_stage / "source", capture=True).strip(),
         "Prior Stage B source changed")
    need(not (old_stage / "summary.json").exists()
         and not (old_stage / "pytest-12" / "verified.json").exists()
         and not any((old_stage / ("pytest-" + str(i))).exists() for i in range(13, 20))
         and not (old_stage / "mixed-worker").exists(), "Unexpected prior execution state")
    stage = root / "stage-b-python-r2"
    need(not stage.exists() and not stage.is_symlink(), "Stage B recovery exists; preserve and report")
    stage.mkdir()
    source = stage / "source"
    house = old_stage / "wheelhouse"
    # Fresh worktree, same verified local Git object; never touch the Stage A worktree.
    run((git, "worktree", "add", "--detach", source, SOURCE), ROOT, seconds=180)
    need(run((git, "rev-parse", "HEAD"), source, capture=True).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), source, capture=True).strip(), "Source mismatch")
    raw = run((git, "show", SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"),
              source, capture=True)
    dr = run((git, "show", a.DECISION_SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json"),
             source, capture=True)
    need(a.digest(raw) == MANIFEST and a.digest(dr) == DECISION, "Review identity mismatch")
    plan, decision = json.loads(raw), json.loads(dr)
    profile, = [r for r in plan["profiles"] if r["id"] == PROFILE]
    reviewed = decision["profiles"][PROFILE]
    sys.path.insert(0, str(source))
    from qa.c5_managed_dev import profile_operations as ops, python_stage as p, validation_coordinator as c
    from qa.c5_managed_dev import validation_witnesses as w
    smoke = a.local_stage_a_rows(plan, profile)
    remaining = [r for r in profile["wheels"] if r not in smoke]
    full = profile["wheels"]
    need(len(remaining) == 41 and sum(r["bytes"] for r in remaining) == 78107308
         and all(r["url"].startswith("https://files.pythonhosted.org/") for r in remaining),
         "Stage B download bounds")
    ops.require_stage_use(reviewed, [profile["pip"], *full])
    need(read_json(prior / "summary.json", w) == EXPECTED_A, "Stage A summary mismatch")
    selector = plan["stage_a"]["test_file"]
    expected = [selector + "::" + n for n in plan["stage_a"]["expected_node_ids"]]
    c.receipt_pair(read_json(prior / "collection" / "receipt.json", w),
                   read_json(prior / "execution" / "receipt.json", w), selector, expected)
    print("Stage A 19/19 receipt verified; no repeat tests", flush=True)
    system = Path(os.environ["SystemRoot"])
    env = clean_environment(stage, python, system)
    version = run((python, "-I", "-B", "-c",
        "import sys,platform; print(sys.version_info[:3],platform.machine(),sys.prefix)"),
        stage, env, capture=True).decode().strip()
    need(version == "(3, 11, 9) AMD64 " + str(root / "venv"), "C5 venv identity")
    pip = profile["pip"]
    pip_meta = reviewed["archives"][pip["filename"]]["wheel_expectation"]["metadata_sha256"]
    inventory(python, full, stage, env, pip_meta, p)
    need(native_check(python, profile, source, stage, env) == EXPECTED_A["native_sha256"],
         "Stage A native identity")
    need({x.name for x in (prior / "wheelhouse").iterdir()} ==
         {r["filename"] for r in [pip, *smoke]}, "Stage A wheelhouse mismatch")
    verify_wheel(prior / "wheelhouse" / pip["filename"], pip, reviewed["archives"][pip["filename"]], ops, p)
    need({x.name for x in house.iterdir()} == {r["filename"] for r in full}, "Full wheelhouse inventory")
    for row in full:
        verify_wheel(house / row["filename"], row, reviewed["archives"][row["filename"]], ops, p)
    lock_path = source / "backend" / "locks" / (PROFILE + ".txt")
    lock = p.check_lock(lock_path.read_bytes(), profile)
    need(p.check_lock((old_stage / "full-lock.txt").read_bytes(), profile) == lock, "Prior lock mismatch")
    report = read_json(old_stage / "pip-report.json", w)
    p.validate_resolution(report, full, house)
    commands = p.pip_arguments(python, house, old_stage / "full-lock.txt", old_stage / "pip-report.json")
    run(commands["check"], stage, env, 60)
    print("C5 STAGE B: prior exact graph verified; no downloads or installation", flush=True)
    # Original static ReportLab probe, with the C5-owned root covering its existing venv.
    need(run((python, "-I", "-B", "-c", REPORTLAB_PROBE, source, root,
              "d60e6262cb1e3d19cbea70e250ade9c5ee1bc0ab"), stage, env, 30, True
             ).decode("ascii").strip() == "REPORTLAB_512_STATIC_CONTEXT_OK", "ReportLab context")
    print("C5 LOCAL STAGE B: full exact Python graph and ReportLab pre-use verified", flush=True)
    stage_plan = plan["stage_b"]
    selectors = stage_plan["regular_modules"] + stage_plan["contract_modules"] + stage_plan["selected_nodes"]
    need(len(selectors) == len(set(selectors)) == 19, "Original Stage B selectors")
    legacy = "tests/test_p2_legacy_pdf_pagination.py"
    legacy_expected = [legacy + "::P2BE030LegacyPDFPagination::" + n for n in (
        "test_exact_synthetic_example_reduced_and_chart_values_kept_together",
        "test_chart_default_size_and_opt_in_size_are_distinct")]
    outcomes = {}
    for index, selector in enumerate(selectors[:11], 1):
        old = old_stage / ("pytest-" + str(index))
        need(stat.S_ISDIR(plain(old).st_mode), "Prior selector directory")
        result = c.receipt_pair(read_json(old / "collection.json", w), read_json(old / "execution.json", w),
                                selector, legacy_expected if selector == legacy else None)
        need(result == read_json(old / "verified.json", w), "Prior selector receipt mismatch")
        outcomes[selector] = result
    selector = selectors[11]
    need(selector == "tests/test_p2_pdf_unicode_context_devqa.py", "Prior selector mismatch")
    old = old_stage / "pytest-12"
    need(stat.S_ISDIR(plain(old).st_mode), "Prior selector 12 directory")
    collection = read_json(old / "collection.json", w)
    execution = read_json(old / "execution.json", w)
    nodes = collection["collected"]
    need(len(nodes) == 10 and collection["exitstatus"] == execution["exitstatus"] == 0
         and collection["mode"] == "COLLECTION" and execution["mode"] == "EXECUTION"
         and collection["passed"] == collection["failed"] == collection["skipped"] == collection["xfailed"] == []
         and execution["collected"] == nodes and execution["skipped"] == execution["xfailed"] == []
         and bool(execution["failed"]) and set(execution["failed"]).isdisjoint(execution["passed"])
         and set(execution["failed"]) | set(execution["passed"]) == set(nodes), "Prior receipt refusal differs")
    print("C5 STAGE B: 11 prior selector receipts verified; resuming at 12/19", flush=True)
    plugin_dir = stage / "receipt-plugin"
    plugin_dir.mkdir()
    (plugin_dir / "c5_local_receipt.py").write_text(LOCAL_RECEIPT_PLUGIN, encoding="utf-8")
    for index, selector in enumerate(selectors[11:], 12):
        print("C5 STAGE B TEST", index, "/19", selector, flush=True)
        testdir = stage / ("pytest-" + str(index))
        result = run_selector(python, source, testdir, env, selector,
                              legacy_expected if selector == legacy else None, c, w, plugin_dir)
        outcomes[selector] = result
        write_json(testdir / "verified.json", result)
    from tools.qa_foundation import create_run
    from tools.p2_mixed_report_devqa import worker_status_path, simple_status
    mixed = stage / "mixed-worker"
    mixed.mkdir()
    run_dir, manifest = create_run(mixed / "mixed", "P2-MIXED-REPORT", source)
    need(manifest["rules"]["synthetic_only"] is True and manifest["state"] == "READY_NOT_TESTED"
         and manifest["product_acceptance"] == "NOT_TESTED", "Mixed fixture manifest")
    child = dict(env, PILOTODIN_HOME=str(run_dir / "workspace"), PILOTODIN_DEVQA_RUN=str(run_dir),
                 PYTHONPATH=str(source), RL_invariant="1", TEMP=str(mixed), TMP=str(mixed), TMPDIR=str(mixed))
    for kind, count in (("contract", 3), ("mixed", 9)):
        print("C5 STAGE B MIXED", kind, flush=True)
        run((python, "-B", source / "tools" / "p2_mixed_report_devqa.py", "--worker", kind),
            source, child, 180)
        reply = read_json(worker_status_path(run_dir, kind), w)
        need(simple_status(reply, count) == "PASS", "Mixed report " + kind + " refused")
        outcomes["mixed:" + kind] = {"collected": reply["cases"], "passed": reply["cases"], "state": "PASS"}
    summary = {"status": "LOCAL_STAGE_B_PYTHON_PASS_NOT_HOSTED_ACCEPTANCE", "source": SOURCE,
               "manifest": MANIFEST, "disposition": DECISION, "profile": PROFILE,
               "verified_wheels": 50, "additional_wheels": 41, "selectors_passed": 19,
               "mixed_cases_passed": 12, "reused_selectors": 11, "passed": sum(len(r["passed"]) for r in outcomes.values()),
               "failed": 0, "skipped": 0, "pending": ["font", "frontend", "final_regression", "Linux", "hosted"]}
    write_json(stage / "outcomes.json", outcomes)
    write_json(stage / "summary.json", summary)
    print(json.dumps(summary, indent=2), flush=True)

if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print("LOCAL STAGE B STOPPED:", exc, file=sys.stderr)
        raise SystemExit(1)
