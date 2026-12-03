"""O1 detached held controller. No benchmark execution authority in this file.

A later reviewed one-use activation must bind the exact candidate, immutable
worker and controller, retained environment, local Git object availability and
owner consent. The existing R1 worker is used solely as pinned helper source;
its execute/main paths are never called.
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
ACTIVATION = ("docs/P4_O1_EXECUTION_ACTIVATION_2026-12-03.json", "5bbba3ad7cef14e59a81a815a73a2f1e478d2437")
OP = "P4-O1-BASELINE-20261203"
PRODUCT = "cfdeb69fb1b29cad2e543deb03a7e4a086b808ad"
PRODUCT_TREE = "5576a022f69ba3ffe3993a80fcc197401270587d"
R1 = ("tools/wsl_persistent_linux_validation_r1.py", "e17a3586c4dea609eaa04d3745035cd4de4f749a")
APP = ("docs/WSL_V21_PILLOW_RETAINED_WHEEL_APP_RESULT_2026-12-03.json", "762e3ab864c9631fef6899851dadcb8869c7c571")
WORKER = "qa/o1_measurement/held_o1_baseline.py"
CONTROLLER = "qa/o1_measurement/held_o1_controller.py"
ROWS = (1000, 10000, 100000)
PROFILES = ((8, 2), (50, 24))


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


def execute(root, binding):
    need(not HELD and ACTIVATION is not None, "HELD_NO_EXECUTION_AUTHORITY")
    need(root.resolve() == root and root.is_dir(), "REPOSITORY_SCOPE")
    need(binding == json.loads(pinned(root, ACTIVATION)), "ACTIVATION_PIN")
    need(binding["operation"] == OP and binding["status"] == "APPROVED_SINGLE_OWNER_LOCAL_O1_EXECUTION" and
         binding["product"] == PRODUCT and binding["product_tree"] == PRODUCT_TREE and
         binding["max_runs"] == 108 and binding["max_seconds"] == 2700 and binding["attempt"] == 1, "EXECUTION_SCOPE")
    need(os.getuid() == 1000 and os.environ.get("WSL_DISTRO_NAME") == "Ubuntu-24.04" and
         platform.machine() == "x86_64" and "microsoft-standard-wsl2" in platform.release().lower() and
         not os.environ.get("GITHUB_ACTIONS"), "WSL_SCOPE")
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
        scratch = base/"o1-baseline-20261203"
        need(not os.path.lexists(scratch), "ATTEMPT_EXISTS_NO_REPLAY")
        scratch.mkdir(mode=0o700)
        ctl.write_once(scratch/"reserved.json", json.dumps({"operation": OP, "candidate": binding["candidate"], "tree": binding["candidate_tree"]}).encode())
        runner = r1.Run(scratch, ctl.write_once, review)
        runner.deadline = time.monotonic() + 2700
        for name in ("home", "tmp"):
            (scratch/name).mkdir(mode=0o700)
        env = {"PATH": str(python.parent)+":/usr/bin:/bin", "HOME": str(scratch/"home"), "TMPDIR": str(scratch/"tmp"),
               "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "PIP_CONFIG_FILE": "/dev/null", "PIP_NO_INDEX": "1",
               "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_OPTIONAL_LOCKS": "0",
               "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "file", "GIT_NO_LAZY_FETCH": "1",
               "GIT_LFS_SKIP_SMUDGE": "1", "GIT_NO_REPLACE_OBJECTS": "1",
               "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
        source = scratch/"candidate"
        candidate = r1.snapshot(runner, "candidate", binding["candidate"], binding["candidate_tree"],
                                binding["candidate_files"], source, env)
        baseline = scratch/"baseline"
        original = r1.snapshot(runner, "baseline", PRODUCT, PRODUCT_TREE, binding["product_files"], baseline, env)
        need(set(candidate) - set(original) == {WORKER, CONTROLLER} and
             all(candidate.get(p) == value for p, value in original.items()) and
             candidate[WORKER][1] == binding["worker_blob"] and candidate[CONTROLLER][1] == binding["controller_blob"],
             "EXACT_SOURCE_PROJECTION")
        # All helpers are now read from exact candidate projection, not owner worktree.
        r1.ROOT = source
        after = custody(r1, base, app, runtime, venv, python, runner, env, source)
        profiles = []
        completed = False
        try:
            for n in ROWS:
                for width, groups in PROFILES:
                    name = f"r{n}_w{width}"
                    work = scratch/name
                    work.mkdir(mode=0o700)
                    home = work/"home"
                    tmp = work/"tmp"
                    home.mkdir(mode=0o700)
                    tmp.mkdir(mode=0o700)
                    child = dict(env, HOME=str(home), PILOTODIN_HOME=str(home), TMPDIR=str(tmp),
                                 TEMP=str(tmp), TMP=str(tmp))
                    raw = runner.run(name, [python, "-I", "-B", source/WORKER, source, work,
                                           str(n), str(width), str(groups)], work, child, 2700)
                    summary = json.loads(raw)
                    result_path = work/"result.json"
                    need(result_path.is_file() and result_path.stat().st_size <= 2*1024**2 and
                         sha(result_path.read_bytes()) == summary["receipt_sha256"], "PROFILE_RECEIPT")
                    result = json.loads(result_path.read_bytes())
                    need(summary["status"] == result["status"] == "PASS" and
                         (result["rows"], result["width"], result["groups"]) == (n, width, groups) and
                         len(result["runs"]) == 18, "PROFILE_SCOPE")
                    for kind in ("missingness_association", "group_comparison", "denominator_comparison"):
                        runs = [r for r in result["runs"] if r["kind"] == kind]
                        need([r["repeat"] for r in runs] == list(range(6)) and
                             [r["warmup"] for r in runs] == [True, False, False, False, False, False] and
                             len({r["facts_sha256"] for r in runs}) == 1, "REPEAT_PARITY")
                        samples = [r["elapsed_ns"] for r in runs[1:]]
                        profiles.append({"rows": n, "width": width, "groups": groups, "kind": kind,
                            "median_ns": statistics.median(samples), "max_ns": max(samples),
                            "sampled_peak_rss_bytes": max(r["sampled_peak_rss_bytes"] for r in runs[1:]),
                            "profile_cumulative_peak_rss_bytes": result["cumulative_peak_rss_bytes"],
                            "profile_receipt_sha256": summary["receipt_sha256"], "measured": 5})
            completed = True
        finally:
            # No retries after a failed stage; preserve scratch and attempt custody.
            preservation = after()
            runner.record(scratch/"preservation.json", preservation)
        need(completed and len(profiles) == 18 and sum(x["measured"] for x in profiles) == 90, "BATCH_COUNT")
        receipt = {"operation": OP, "status": "PASS", "scope": "OWNER_LOCAL_WSL_SYNTHETIC_BASELINE_ONLY",
                   "candidate": binding["candidate"], "product": PRODUCT, "measured": 90, "warmups": 18,
                   "profiles": profiles, "preservation": preservation, "official_credit": 0, "source_credit": 0}
        runner.record(scratch/"complete.json", receipt)
        # Sanitised local result only. No issue comment, private logs or automatic publication.
        print(json.dumps({"operation": OP, "status": "PASS", "measured": 90, "warmups": 18,
                          "receipt_sha256": sha((scratch/"complete.json").read_bytes())}, sort_keys=True), flush=True)


if __name__ == "__main__":
    # The detached preparation cannot launch. Future activation must pin both
    # exact held files and separately approve a specific controller projection.
    if HELD or ACTIVATION is None:
        raise SystemExit("HELD_O1_NO_EXECUTION_AUTHORITY")
    if len(sys.argv) != 2:
        raise SystemExit("O1_REQUIRES_EXACT_REPOSITORY")
    root = Path(sys.argv[1])
    try:
        execute(root, json.loads(pinned(root, ACTIVATION)))
    except BaseException as exc:
        code = str(exc)
        reason = code if isinstance(exc, RuntimeError) and re.fullmatch(r"[A-Z0-9_]{1,80}", code) else type(exc).__name__
        print(json.dumps({"operation": OP, "status": "STOP", "reason": reason,
                          "disposition": "PRESERVE_PRIVATE_JOURNAL_NO_REPLAY"}), flush=True)
        raise SystemExit(1)
