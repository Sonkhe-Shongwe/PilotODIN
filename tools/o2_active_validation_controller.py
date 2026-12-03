"""Held O2 validation controller. Preparation only; no execution authority.
Reuses exact previously reviewed O1 custody helper definitions, never old entrypoints.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shutil
import statistics
import sys
import time
import types

HELD = False
ACTIVATION = ("docs/P4_O2_VALIDATION_ACTIVATION_2026-12-03.json", "a08d7321feedc6903602e22389858b73e6476d5e")
OP = "P4-O2-VALIDATION-20261203"
PRODUCT = "cfdeb69fb1b29cad2e543deb03a7e4a086b808ad"
PRODUCT_TREE = "5576a022f69ba3ffe3993a80fcc197401270587d"
R1 = ("tools/wsl_persistent_linux_validation_r1.py", "e17a3586c4dea609eaa04d3745035cd4de4f749a")
APP = ("docs/WSL_V21_PILLOW_RETAINED_WHEEL_APP_RESULT_2026-12-03.json", "762e3ab864c9631fef6899851dadcb8869c7c571")
CANDIDATE = "2d97de5a09d8926f18d6df090403a219e39d679c"
CANDIDATE_TREE = "e806a8d39d23df8506db4fcf2724e2e0f70b7ee1"
WORKER = ("tools/o2_held_validation_worker.py", "5ec81c52eff77ed8c6e87e747bc0505d90f2ccaf")
SELECTOR = ("docs/P4_O2_VALIDATION_SELECTORS_2026-12-03.json", "a51213e98498e4913a33920133bba63360974455")
GROUPS = {"import_parity": 75, "quality_transactions": 29, "persistent_analytics": 32}
SUBTESTS = {"import_parity": 0, "quality_transactions": 0, "persistent_analytics": 24}
SECONDS = 2700


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(root, pair):
    rel, expected = pair
    path = root / rel
    need(path.resolve() == path and path.is_file() and path.stat().st_size <= 2 * 1024**2, "SOURCE_PATH")
    raw = path.read_bytes()
    need(blob(raw) == expected, "SOURCE_PIN")
    return raw


def load_r1(root):
    # Pinned, disarmed helper definitions only; never call execute, main, make_venv,
    # verify_pair, or publisher. No old validation attempt or installation replay.
    module = types.ModuleType("o1_pinned_r1_helpers")
    module.__file__ = str(root / R1[0])
    exec(compile(pinned(root, R1), module.__file__, "exec"), module.__dict__)
    need(module.HELD is True, "R1_DISARMED")
    module.OP = OP
    return module


def custody(r1, base, app, runtime, venv, python, runner, env, source):
    """Read-only original native and application admission, adapted from R1."""
    rd, ctl, review = r1.module("readiness"), r1.module("controller"), r1.module("review")
    serial, prep, boot, builder = (rd.module(k) for k in ("serial", "prep", "bootstrap", "builder"))
    retained = r1.fixed_module(r1.APP_WORKER)
    evidence = json.loads(r1.pinned(APP))
    prior = evidence["events"][-1]
    need(prior["status"] == "WHEEL_AND_LOCKED_PYTHON_GRAPH_PASS" and prior["application_packages"] == 49 and
         prior["original_native_preserved"] is True and prior["historical_macro_rights"] == "UNRESOLVED", "APP_RECEIPT")
    need(json.loads(rd.read(app/"complete.json", 65536, True)) == prior, "APP_TERMINAL_DRIFT")
    native = ctl.private(base/"pillow-native-build-20261202")
    installed = ctl.private(native/"installed")
    prefix = installed/"pilotodin-x64-linux"
    journal = ctl.private(base/"pillow-native-serial-20261202")
    ready = json.loads(r1.pinned(r1.READINESS))["results"]
    status = serial.raw(installed/"vcpkg/status", 8*1024**2)
    prep.verify_native_status(status, serial.parse_status)
    need(json.loads(serial.raw(journal/"native-exit.json", 65536))["exit"] == 0, "SERIAL_EXIT")
    before = json.loads(serial.raw(journal/"original-installed-witness.json", 8*1024**2))
    need(serial.installed_witness(installed, serial.HELPER_PATCHED)[0] == before, "ORIGINAL_FILES")
    serial.verify_cache(native/"downloads")
    projected = prep.native_projection_plan(prefix)
    need(len(projected) == 740 and sha(json.dumps(projected).encode()) == ready["native_projection"]["result"]["plan_sha256"], "PROJECTION_PIN")
    pinned_dir = ctl.private(base/"reviewed-inputs")
    files = set(boot.PINS) | {"qa/__init__.py", "qa/c5_managed_dev/__init__.py"}
    dirs = {str(p) for n in files for p in Path(n).parents if p != Path(".")}
    for p in pinned_dir.rglob("*"):
        rel = str(p.relative_to(pinned_dir))
        need(rel in files or rel in dirs, "UNREVIEWED_VERIFIER_FILE")
        if rel in dirs:
            ctl.private(p)
        else:
            data = serial.raw(p, 2*1024**2)
            need(blob(data) == boot.PINS[rel] if rel in boot.PINS else not data, "VERIFIER_PIN")
    need(all((pinned_dir/n).is_file() for n in files), "VERIFIER_MISSING")
    need(not any(n == "qa" or n.startswith("qa.") for n in sys.modules), "VERIFIER_PRELOADED")
    sys.path.insert(0, str(pinned_dir))
    from qa.c5_managed_dev import profile_operations as ops, python_stage as stage
    need(Path(ops.__file__).resolve() == pinned_dir/"qa/c5_managed_dev/profile_operations.py" and
         Path(stage.__file__).resolve() == pinned_dir/"qa/c5_managed_dev/python_stage.py", "VERIFIER_ORIGIN")
    plan = json.loads(rd.read(pinned_dir/boot.MANIFEST, 2*1024**2, True))
    profile, reviewed, rows = boot.rows_for(plan, json.loads(rd.read(pinned_dir/boot.DECISION, 2*1024**2, True)))
    original_lock = stage.check_lock(rd.read(pinned_dir/boot.LOCK, 2*1024**2, True), profile)
    wheel = prior["wheel"]
    house = ctl.private(app/"app-house")
    original = ctl.private(base/"pillow-wheel-app-gcc-20261202"/"repaired")/wheel["filename"]
    need(sha(rd.read(original, 128*1024**2, True)) == wheel["sha256"], "RETAINED_WHEEL_HASH")
    notice = rd.read(base/"pillow-wheel-app-gcc-20261202"/"source/LICENSE", 4*1024**2, True)
    need(sha(notice) == wheel["notice_sha256"] and retained.verify_repaired_wheel(original, notice) == wheel, "RETAINED_WHEEL_NOTICE")
    new_lock, new_profile, new_review = ctl.bind_wheel(original, wheel, original_lock, profile, reviewed, prep, ops, stage)
    need(rd.read(app/"application.lock", 2*1024**2, True) == new_lock, "APP_LOCK_DRIFT")
    need({p.name for p in house.iterdir()} == {r["filename"] for r in new_profile["wheels"]}, "APP_HOUSE_SET")
    for row in new_profile["wheels"]:
        stage.file_digest(house/row["filename"], row)
        ops.verify_staged_archive(house/row["filename"], row, new_review["archives"][row["filename"]])
    pip_row = profile["pip"]
    pip = base/"archives"/pip_row["filename"]
    stage.file_digest(pip, pip_row)
    ops.verify_staged_archive(pip, pip_row, reviewed["archives"][pip_row["filename"]])
    stage.validate_resolution(json.loads(rd.read(app/"app/pip-report.json", 8*1024**2, True)), new_profile["wheels"], house)
    def inventory(label):
        items = json.loads(runner.run(label, [python, "-I", "-B", "-c", r1.INVENTORY, venv, runtime], runner.root, env, 30))
        stage.validate_inventory(items, new_profile["wheels"], builder.PIP_META)
        return sha(json.dumps(sorted(items), separators=(",", ":")).encode())
    before_inventory = inventory("app_inventory_before")
    runner.run("app_check", [python, "-I", "-B", "-m", "pip", "--isolated", "check"], runner.root, env, 60)
    native_before = r1.native_check(python, new_profile, source, runner, env, "app_native_before")
    need(runner.run("pillow_runtime", [python, "-I", "-B", "-c", r1.FEATURE_PROBE], runner.root, env, 60).decode().strip() ==
         "C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK", "PILLOW_RUNTIME")
    def after():
        need(inventory("app_inventory_after") == before_inventory, "APP_INVENTORY_DRIFT")
        need(r1.native_check(python, new_profile, source, runner, env, "app_native_after") == native_before, "NATIVE_CHANGED")
        need(sha(rd.read(original, 128*1024**2, True)) == wheel["sha256"] and
             rd.read(app/"application.lock", 2*1024**2, True) == new_lock, "RETAINED_APP_DRIFT")
        need(prep.native_projection_plan(prefix) == projected and
             serial.raw(installed/"vcpkg/status", 8*1024**2) == status and
             serial.installed_witness(installed, serial.HELPER_PATCHED)[0] == before, "ORIGINAL_DRIFT")
        serial.verify_cache(native/"downloads")
        return {"application_inventory_sha256": before_inventory, "lock_sha256": sha(new_lock),
                "wheel_sha256": wheel["sha256"], "native_sha256": native_before,
                "native_projection_sha256": ready["native_projection"]["result"]["plan_sha256"]}
    return after


def available():
    match = re.search(r"^MemAvailable:\s+(\d+)\s+kB$", Path("/proc/meminfo").read_text(), re.M)
    need(match is not None and int(match.group(1)) * 1024 >= 2*1024**3, "GUEST_MEMORY_FLOOR")


def execute(root, activation):
    need(not HELD and ACTIVATION is not None, "HELD_NO_EXECUTION_AUTHORITY")
    need(root.resolve() == root and root.is_dir(), "SOURCE_VIEW")
    need(activation == json.loads(pinned(root, ACTIVATION))
         and activation["operation"] == OP and activation["status"] == "APPROVED_SINGLE_OWNER_LOCAL_O2_VALIDATION"
         and activation["candidate"] == CANDIDATE and activation["attempt"] == 1
         and activation["max_seconds"] == SECONDS, "EXECUTION_BINDING")
    authority = activation["authority_ref"]
    need(activation["owner_instruction"].encode() in pinned(root, (authority["path"], authority["blob_sha"])), "AUTHORITY_PIN")
    br = activation["binding"]
    binding = json.loads(pinned(root, (br["path"], br["blob_sha"])))
    need(binding["status"] == "HELD_O2_VALIDATION_PREPARED_NOT_EXECUTION_AUTHORITY"
         and binding["operation"] == OP and binding["candidate"] == CANDIDATE
         and binding["candidate_tree"] == CANDIDATE_TREE and binding["product"] == PRODUCT
         and binding["product_tree"] == PRODUCT_TREE and binding["candidate_files"] == 2018
         and binding["product_files"] == 2017 and binding["counts"] == GROUPS
         and binding["expected_subtests"] == SUBTESTS and binding["max_seconds"] == SECONDS
         and binding["worker"] == {"path": WORKER[0], "blob_sha": WORKER[1]}
         and binding["selector"] == {"path": SELECTOR[0], "blob_sha": SELECTOR[1]}, "HELD_BINDING")
    pinned(root, WORKER)
    manifest = json.loads(pinned(root, SELECTOR))
    need(manifest["counts"] == GROUPS and manifest["candidate"] == CANDIDATE, "SELECTOR_PIN")
    need(os.getuid() == 1000 and os.environ.get("WSL_DISTRO_NAME") == "Ubuntu-24.04"
         and platform.machine() == "x86_64" and "microsoft-standard-wsl2" in platform.release().lower()
         and not os.environ.get("GITHUB_ACTIONS"), "WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$', Path("/etc/os-release").read_text(), re.M), "NOBLE")
    os.umask(0o077)
    sys.dont_write_bytecode = True
    r1 = load_r1(root)
    rd, ctl, review = r1.module("readiness"), r1.module("controller"), r1.module("review")
    serial = rd.module("serial")
    base = ctl.private(Path(pwd.getpwuid(os.getuid()).pw_dir)/"PilotODIN-DevBridge-v2")
    app = ctl.private(base/"pillow-wheel-retained-app-20261203")
    runtime = review.runtime_root(base, ctl.private)
    venv = ctl.private(app/"app"/"venv")
    python = venv/"bin/python"
    need(python.is_file() and python.resolve().is_relative_to(venv), "APP_PYTHON")
    lock = base/"stage.lock"
    need(serial.raw(lock, 2) == b"1\n", "STAGE_LOCK")
    with lock.open("rb") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(shutil.disk_usage(base).free >= 12*1024**3, "INITIAL_DISK_FLOOR")
        available()
        scratch = base/"o2-validation-20261203"
        need(not os.path.lexists(scratch), "ATTEMPT_EXISTS_NO_REPLAY")
        scratch.mkdir(mode=0o700)
        ctl.write_once(scratch/"reserved.json", json.dumps({"operation": OP, "candidate": CANDIDATE, "tree": CANDIDATE_TREE}).encode())
        runner = r1.Run(scratch, ctl.write_once, review)
        runner.deadline = time.monotonic() + SECONDS
        for name in ("home", "tmp"):
            (scratch/name).mkdir(mode=0o700)
        env = {"PATH": str(python.parent)+":/usr/bin:/bin", "HOME": str(scratch/"home"), "TMPDIR": str(scratch/"tmp"),
               "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "PIP_CONFIG_FILE": "/dev/null", "PIP_NO_INDEX": "1",
               "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
               "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_OPTIONAL_LOCKS": "0",
               "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "file", "GIT_NO_LAZY_FETCH": "1",
               "GIT_LFS_SKIP_SMUDGE": "1", "GIT_NO_REPLACE_OBJECTS": "1",
               "PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD": "1", "NPM_CONFIG_OFFLINE": "true", "NPM_CONFIG_IGNORE_SCRIPTS": "true",
               "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
        source = scratch/"candidate"
        baseline = scratch/"baseline"
        candidate = r1.snapshot(runner, "candidate", CANDIDATE, CANDIDATE_TREE, 2018, source, env)
        original = r1.snapshot(runner, "baseline", PRODUCT, PRODUCT_TREE, 2017, baseline, env)
        modified = "backend/import_preflight.py"
        added = "tests/test_p4_o2_csv_preflight_parity.py"
        need(set(candidate) - set(original) == {added}
             and set(original) <= set(candidate)
             and all(candidate[p] == value for p, value in original.items() if p != modified)
             and original[modified] == ("100644", "58b89d6ee59319a5b4127e667f78f43c1ca6c893")
             and candidate[modified] == ("100644", "a24a738913b7208c07346f75c55ae1cbab633ce1")
             and candidate[added] == ("100644", "c930a493d0f300d0820767233ee73720085ed980")
             and all(candidate[p][1] == row["blob"] for p, row in manifest["modules"].items()), "EXACT_SOURCE_PROJECTION")
        r1.ROOT = source
        # Gate requires fresh retained Python syntax checks of these exact files
        # before admission. No bytecode writes, imports or test collection there.
        runner.budget()
        after = custody(r1, base, app, runtime, venv, python, runner, env, source)
        outcomes = {}
        collected = {}
        completed = False
        try:
            for mode in ("collection", "execution"):
                for group, count in GROUPS.items():
                    available()
                    runner.budget()
                    label = group + "_" + mode
                    work = scratch/label
                    work.mkdir(mode=0o700)
                    home, tmp = work/"home", work/"tmp"
                    home.mkdir(mode=0o700)
                    tmp.mkdir(mode=0o700)
                    child = dict(env, HOME=str(home), PILOTODIN_HOME=str(home), TMPDIR=str(tmp),
                                 TEMP=str(tmp), TMP=str(tmp))
                    seconds = 180 if mode == "collection" else (600 if group == "import_parity" else 300)
                    runner.run(label, [python, "-I", "-B", root/WORKER[0], root, source, work, group, mode],
                               work, child, seconds)
                    raw = rd.read(work/"result.json", 65536, True)
                    result = json.loads(raw)
                    need(result["operation"] == OP and result["candidate"] == CANDIDATE
                         and result["group"] == group and result["mode"] == mode and result["status"] == "PASS"
                         and result["pytest_exit"] == 0 and result["collected"] == count
                         and result["phase_coverage"] is True and result["errors"] == []
                         and re.fullmatch(r"[0-9a-f]{64}", result["collection_sha256"]), "TEST_RECEIPT")
                    if mode == "collection":
                        need(result["passed"] == result["subtests"] == 0, "COLLECTION_ONLY")
                        collected[group] = result["collection_sha256"]
                    else:
                        need(result["collection_sha256"] == collected[group] and result["passed"] == count
                             and result["subtests"] == SUBTESTS[group], "COLLECTION_EXECUTION_PARITY")
                        outcomes[group] = {"passed": count, "subtests": result["subtests"],
                                           "collection_sha256": collected[group], "receipt_sha256": sha(raw)}
            completed = True
        finally:
            preservation = after()
            runner.record(scratch/"preservation.json", preservation)
        runner.budget()
        need(completed and set(outcomes) == set(GROUPS)
             and sum(x["passed"] for x in outcomes.values()) == 136, "BATCH_COUNT")
        receipt = {"operation": OP, "status": "PASS", "scope": "OWNER_LOCAL_WSL_SYNTHETIC_O2_VALIDATION_ONLY",
                   "candidate": CANDIDATE, "tree": CANDIDATE_TREE, "groups": outcomes, "passed": 136,
                   "subtests": 24, "preservation": preservation, "benchmark_runs": 0,
                   "official_credit": 0, "source_credit": 0, "optimisation_credit": 0}
        runner.record(scratch/"complete.json", receipt)
        print(json.dumps({"operation": OP, "status": "PASS", "candidate": CANDIDATE, "groups": outcomes,
                          "passed": 136, "subtests": 24, "benchmark_runs": 0,
                          "receipt_sha256": sha((scratch/"complete.json").read_bytes()),
                          "official_credit": 0, "source_credit": 0, "optimisation_credit": 0}, sort_keys=True), flush=True)


if __name__ == "__main__":
    if HELD or ACTIVATION is None:
        raise SystemExit("HELD_O2_NO_EXECUTION_AUTHORITY")
    if len(sys.argv) != 2:
        raise SystemExit("O2_REQUIRES_EXACT_SOURCE_VIEW")
    root = Path(sys.argv[1])
    try:
        execute(root, json.loads(pinned(root, ACTIVATION)))
    except BaseException as exc:
        reason = str(exc)
        print(json.dumps({"operation": OP, "status": "STOP",
                          "reason": reason if re.fullmatch(r"[A-Z0-9_]{1,80}", reason) else type(exc).__name__,
                          "disposition": "PRESERVE_PRIVATE_JOURNAL_NO_REPLAY"}, sort_keys=True), flush=True)
        raise SystemExit(1)
