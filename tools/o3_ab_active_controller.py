"""Held matched A/B controller; no execution authority. O1 custody definitions unchanged."""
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
ACTIVATION = ("docs/P4_O3_AB_EXECUTION_ACTIVATION_2026-12-03.json", "8be5e2a3067c6759ae40dbef32aace451519ea2e")
OP = "P4-O3-AB-20261203"
PRODUCT = "cfdeb69fb1b29cad2e543deb03a7e4a086b808ad"
PRODUCT_TREE = "5576a022f69ba3ffe3993a80fcc197401270587d"
R1 = ("tools/wsl_persistent_linux_validation_r1.py", "e17a3586c4dea609eaa04d3745035cd4de4f749a")
APP = ("docs/WSL_V21_PILLOW_RETAINED_WHEEL_APP_RESULT_2026-12-03.json", "762e3ab864c9631fef6899851dadcb8869c7c571")
WORKER = ("tools/o3_ab_held_worker.py", "d56211ce5813ce34e5e6abfdc7dad87c22389c68")
FALLBACK = ("tools/o3_ab_held_fallback.py", "0e728987dbe5ea1158252e7da216f19cfc7f95e0")
CANDIDATE = "cc7cd542cfbcf78a0754349ed97047cd3b76f84d"
CANDIDATE_TREE = "44118445b64508b34f96fba06ea65b7bc10f0bb7"
ARMS = {"A": (PRODUCT, PRODUCT_TREE), "B": (CANDIDATE, CANDIDATE_TREE)}
KINDS = ("missingness_association", "group_comparison", "denominator_comparison")
VARIANTS = ("quoted", "crlf", "cp1252")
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


def available():
    match = re.search(r"^MemAvailable:\s+(\d+)\s+kB$", Path("/proc/meminfo").read_text(), re.M)
    need(match is not None and int(match.group(1)) * 1024 >= 2*1024**3, "GUEST_MEMORY_FLOOR")


def execute(root, activation):
    need(not HELD and ACTIVATION is not None, "HELD_NO_EXECUTION_AUTHORITY")
    need(root.resolve() == root and root.is_dir(), "SOURCE_VIEW")
    need(activation == json.loads(pinned(root, ACTIVATION))
         and activation["operation"] == OP
         and activation["status"] == "APPROVED_SINGLE_OWNER_LOCAL_O3_AB"
         and activation["attempt"] == 1 and activation["max_seconds"] == 2700
         and activation["max_runs"] == 216 and activation["fallback_calls"] == 36, "EXECUTION_SCOPE")
    authority = activation["authority_ref"]
    need(activation["owner_instruction"].encode() in pinned(root, (authority["path"], authority["blob_sha"])), "AUTHORITY_PIN")
    br = activation["binding"]
    binding = json.loads(pinned(root, (br["path"], br["blob_sha"])))
    need(binding["status"] == "HELD_O3_AB_PREPARED_NOT_EXECUTION_AUTHORITY"
         and binding["operation"] == OP and binding["product"] == PRODUCT
         and binding["product_tree"] == PRODUCT_TREE and binding["candidate"] == CANDIDATE
         and binding["candidate_tree"] == CANDIDATE_TREE and binding["max_runs"] == 216
         and binding["fallback_calls"] == 36 and binding["max_seconds"] == 2700
         and binding["worker"] == {"path": WORKER[0], "blob_sha": WORKER[1]}
         and binding["fallback_worker"] == {"path": FALLBACK[0], "blob_sha": FALLBACK[1]}, "HELD_BINDING")
    pinned(root, WORKER)
    pinned(root, FALLBACK)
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
        scratch = base/"o3-ab-20261203"
        need(not os.path.lexists(scratch), "ATTEMPT_EXISTS_NO_REPLAY")
        scratch.mkdir(mode=0o700)
        ctl.write_once(scratch/"reserved.json", json.dumps({"operation": OP, "arms": ARMS}).encode())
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
        available()
        source = scratch/"B"
        baseline = scratch/"A"
        candidate = r1.snapshot(runner, "candidate", CANDIDATE, CANDIDATE_TREE, 2018, source, env)
        original = r1.snapshot(runner, "baseline", PRODUCT, PRODUCT_TREE, 2017, baseline, env)
        modified = "backend/verified_answers.py"
        added = "tests/test_p4_o3_grouped_missingness_parity.py"
        need(set(candidate) - set(original) == {added} and set(original) <= set(candidate)
             and all(candidate[p] == value for p, value in original.items() if p != modified)
             and original[modified] == ("100644", "273bc8fbe6971c9fbb51389dfdc62c6543b2fa79")
             and candidate[modified] == ("100644", "2370dc544354e55a2e1898d6665bdd86989a7bdd")
             and candidate[added] == ("100644", "84ec2a0875288238fbc126f2d113e2f83431b19a"), "EXACT_SOURCE_PROJECTION")
        r1.ROOT = source
        after = custody(r1, base, app, runtime, venv, python, runner, env, source)
        pairs = []
        fallback = []
        completed = False

        def child_env(label):
            available()
            runner.budget()
            work = scratch/label
            work.mkdir(mode=0o700)
            home, tmp = work/"home", work/"tmp"
            home.mkdir(mode=0o700)
            tmp.mkdir(mode=0o700)
            return work, dict(env, HOME=str(home), PILOTODIN_HOME=str(home), TMPDIR=str(tmp),
                              TEMP=str(tmp), TMP=str(tmp))

        def receipt(label, worker, args, seconds):
            work, child = child_env(label)
            raw = runner.run(label, [python, "-I", "-B", root/worker[0], scratch/args[0], work, *args[1:]],
                             work, child, seconds)
            summary = json.loads(raw)
            data = rd.read(work/"result.json", 2*1024**2, True)
            need(summary["status"] == "PASS" and summary["receipt_sha256"] == sha(data), "CHILD_DIGEST")
            result = json.loads(data)
            need(result["status"] == "PASS" and result["arm"] == args[0]
                 and result["commit"] == ARMS[args[0]][0], "CHILD_SCOPE")
            return result, sha(data)

        def timing(runs, names):
            return statistics.median(sum(r["timings_inclusive"].get(k, {}).get("ns", 0)
                                         for k in names) for r in runs)

        def stats(result, kind):
            runs = [r for r in result["runs"] if r["kind"] == kind]
            need([r["repeat"] for r in runs] == list(range(6))
                 and [r["warmup"] for r in runs] == [True, False, False, False, False, False]
                 and len({r["facts_sha256"] for r in runs}) == 1
                 and all(r["status"] == "ready_for_review" and r["stop_reason"] == "OBJECTIVE_COVERAGE_VERIFIED"
                         and r["steps"] == (4 if kind == "denominator_comparison" else 3)
                         and r["elapsed_ns"] > 0 and r["sampled_peak_rss_bytes"] > 0
                         and r["rss_samples"] >= 2 for r in runs), "RUN_PARITY")
            m = runs[1:]
            return {"facts_sha256": runs[0]["facts_sha256"],
                    "median_ns": statistics.median(r["elapsed_ns"] for r in m),
                    "max_ns": max(r["elapsed_ns"] for r in m),
                    "sampled_peak_rss_bytes": max(r["sampled_peak_rss_bytes"] for r in m),
                    "cumulative_peak_rss_bytes": result["cumulative_peak_rss_bytes"],
                    "materialise_ns": timing(m, ("materialise",)), "parse_ns": timing(m, ("parse",)),
                    "source_read_ns": timing(m, ("source_read",)), "registry_ns": timing(m, ("registry",)),
                    "compile_ns": timing(m, ("compile",)), "replay_ns": timing(m, ("replay",)),
                    "journal_ns": timing(m, ("journal_run_read", "journal_steps_read", "journal_validate")),
                    "advance_other_ns": statistics.median(r["advance_other_including_publication_ns"] for r in m),
                    "materialise_calls": statistics.median(r["timings_inclusive"]["materialise"]["calls"] for r in m),
                    "source_read_calls": statistics.median(r["timings_inclusive"]["source_read"]["calls"] for r in m),
                    "replay_copy_calls": statistics.median(r["timings_inclusive"].get("replay_action_copy_site", {}).get("calls", 0) for r in m),
                    "guest_available_before_min": min(r["available_before_bytes"] for r in m),
                    "guest_available_after_min": min(r["available_after_bytes"] for r in m)}

        try:
            # Reverse width traversal at the middle size so arm order is not tied to width.
            schedule = [(n, w, g) for i, n in enumerate(ROWS)
                        for w, g in (PROFILES if i % 2 == 0 else tuple(reversed(PROFILES)))]
            for index, (n, width, groups) in enumerate(schedule):
                order = ("A", "B") if index % 2 == 0 else ("B", "A")
                results = {}
                hashes = {}
                for arm in order:
                    label = f"{arm}_r{n}_w{width}"
                    result, digest = receipt(label, WORKER, [arm, str(n), str(width), str(groups)], 2700)
                    need((result["rows"], result["width"], result["groups"]) == (n, width, groups)
                         and result["tree"] == ARMS[arm][1] and result["seed"] == 20261203+n*100+width
                         and len(result["runs"]) == 18 and result["fixture_bytes"] <= 40*1024**2, "PROFILE_SCOPE")
                    results[arm], hashes[arm] = result, digest
                a, b = results["A"], results["B"]
                need(a["fixture_sha256"] == b["fixture_sha256"] and a["fixture_bytes"] == b["fixture_bytes"], "FIXTURE_PARITY")
                for kind in KINDS:
                    x, y = stats(a, kind), stats(b, kind)
                    need(x["facts_sha256"] == y["facts_sha256"] and x["replay_copy_calls"] == y["replay_copy_calls"] == 0
                         and x["materialise_calls"] == y["materialise_calls"] and x["source_read_calls"] == y["source_read_calls"],
                         "CROSS_ARM_PARITY")
                    pairs.append({"rows": n, "width": width, "groups": groups, "objective": kind,
                                  "order": list(order), "fixture_sha256": a["fixture_sha256"],
                                  "A": x, "B": y, "profile_receipts": hashes})
            f = {}
            fh = {}
            # Separate preflight-only fallback qualification; not mixed into investigation metrics.
            for arm in ("B", "A"):
                f[arm], fh[arm] = receipt(arm+"_fallback", FALLBACK, [arm], 120)
                need(f[arm]["operation"] == OP and [x["variant"] for x in f[arm]["variants"]] == list(VARIANTS), "FALLBACK_SCOPE")
            for a, b in zip(f["A"]["variants"], f["B"]["variants"]):
                need(a["fixture_sha256"] == b["fixture_sha256"] and a["fixture_bytes"] == b["fixture_bytes"]
                     and a["rows"] == b["rows"] == 10000 and a["width"] == b["width"] == 50
                     and all(len(x["elapsed_ns"]) == 6 and all(type(v) is int and v > 0 for v in x["elapsed_ns"]) for x in (a,b)),
                     "FALLBACK_PARITY")
                fallback.append({"variant": a["variant"], "fixture_sha256": a["fixture_sha256"],
                                 "A_median_ns": statistics.median(a["elapsed_ns"][1:]),
                                 "B_median_ns": statistics.median(b["elapsed_ns"][1:]),
                                 "A_max_ns": max(a["elapsed_ns"][1:]), "B_max_ns": max(b["elapsed_ns"][1:]),
                                 "receipts": fh})
            completed = True
        finally:
            preservation = after()
            runner.record(scratch/"preservation.json", preservation)
        runner.budget()
        need(completed and len(pairs) == 18 and len(fallback) == 3, "BATCH_COUNT")
        receipt_doc = {"operation": OP, "status": "PASS", "scope": "OWNER_LOCAL_WSL_SYNTHETIC_MATCHED_AB",
                       "arms": ARMS, "measured": 180, "warmups": 36, "fallback_measured": 30, "fallback_warmups": 6,
                       "pairs": pairs, "fallback": fallback, "preservation": preservation,
                       "official_credit": 0, "source_credit": 0, "optimisation_credit": 0}
        runner.record(scratch/"complete.json", receipt_doc)
        print(json.dumps({"operation": OP, "status": "PASS", "measured": 180, "warmups": 36,
                          "fallback_measured": 30, "fallback_warmups": 6,
                          "receipt_sha256": sha((scratch/"complete.json").read_bytes()),
                          "official_credit": 0, "source_credit": 0, "optimisation_credit": 0}, sort_keys=True), flush=True)


if __name__ == "__main__":
    if HELD or ACTIVATION is None:
        raise SystemExit("HELD_O3_AB_NO_EXECUTION_AUTHORITY")
    if len(sys.argv) != 2:
        raise SystemExit("O3_AB_REQUIRES_EXACT_SOURCE_VIEW")
    root = Path(sys.argv[1])
    try:
        execute(root, json.loads(pinned(root, ACTIVATION)))
    except BaseException as exc:
        reason = str(exc)
        print(json.dumps({"operation": OP, "status": "STOP",
                          "reason": reason if re.fullmatch(r"[A-Z0-9_]{1,80}", reason) else type(exc).__name__,
                          "disposition": "PRESERVE_PRIVATE_JOURNAL_NO_REPLAY"}, sort_keys=True), flush=True)
        raise SystemExit(1)
