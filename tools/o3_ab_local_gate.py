"""One-use matched O3 A/B gate. No dependency, network acquisition, CI or promotion."""
from __future__ import annotations

import hashlib
import math
import statistics
import json
import os
from pathlib import Path, PurePosixPath
import platform
import pwd
import re
import stat
import shutil
import signal
import time
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OP = "P4-O3-AB-20261203"
CANDIDATE = "cc7cd542cfbcf78a0754349ed97047cd3b76f84d"
PRODUCT = "cfdeb69fb1b29cad2e543deb03a7e4a086b808ad"
CANDIDATE_TREE = "44118445b64508b34f96fba06ea65b7bc10f0bb7"
PRODUCT_TREE = "5576a022f69ba3ffe3993a80fcc197401270587d"
ACTIVATION = ("docs/P4_O3_AB_EXECUTION_ACTIVATION_2026-12-03.json", "8be5e2a3067c6759ae40dbef32aace451519ea2e")
ACTIVE = ("tools/o3_ab_active_controller.py", "175b2084525bad6709a2cc9ec6524dfd5fb3bded")
HELD = ("tools/o3_ab_held_controller.py", "00d785cf4bec74069fd5cd939587eb1be02a374d")
WORKER = ("tools/o3_ab_held_worker.py", "d56211ce5813ce34e5e6abfdc7dad87c22389c68")
FALLBACK = ("tools/o3_ab_held_fallback.py", "0e728987dbe5ea1158252e7da216f19cfc7f95e0")
BINDING = ("docs/P4_O3_AB_MEASUREMENT_BINDING_2026-12-03.json", "5112ecbce3872a2f5ef337796ee340e37ecfca90")
BASELINE = ("docs/P4_O1_BASELINE_MEASUREMENTS_2026-12-03.json", "57d3694785372fd083204320dfac05d952c9457f")
VALIDATION = ("docs/P4_O3_VALIDATION_RESULT_2026-12-03.json", "ebd7074f673cb3c0699461127e859556d0357e71")
POLICY = ("docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md", "70cad685c76ad59e0aba4a0102fe2425f4ab263a")
HELPERS = (
    ("tools/wsl_persistent_linux_validation_r1.py", "e17a3586c4dea609eaa04d3745035cd4de4f749a"),
    ("tools/wsl_pillow_wheel_readiness.py", "4cc32bf577bf2eae668b73a5b4713c2c6b78d095"),
    ("tools/wsl_pillow_wheel_controller.py", "98f9ef0b6a2b0bf86380fabe72d85454ead242d1"),
    ("tools/wsl_pillow_wheel_review.py", "c8c03112c44b3565c048e55ab58dbb8e72cf705b"),
    ("tools/wsl_pillow_native_serial_v2.py", "ca6a576e137d046087079bf58ca374e91dc6e2cc"),
    ("tools/wsl_pillow_wheel_preparation.py", "eeedbadd5cc8dc8189d1da33d0dd849485421fb0"),
    ("tools/wsl_bootstrap.py", "c7a2ff11e22b02742df42d279c178f6d2bef2178"),
    ("tools/wsl_pillow_builder_plan.py", "84561f145d1f361aa4df28fa82d0bf5002cea270"),
)
BRANCH = "feature/live-dev-workspace-20261023"
ENV = {
    "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1",
    "GIT_ALLOW_PROTOCOL": "file", "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1",
    "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
    "PIP_CONFIG_FILE": "/dev/null", "PIP_NO_INDEX": "1",
}
HEX = re.compile(r"[0-9a-f]{40}")
SHA = re.compile(r"[0-9a-f]{64}")
ARMS = {"A": [PRODUCT, PRODUCT_TREE], "B": [CANDIDATE, CANDIDATE_TREE]}
ROWS = (1000, 10000, 100000)
PROFILES = ((8, 2), (50, 24))
KINDS = ("missingness_association", "group_comparison", "denominator_comparison")
VARIANTS = ("quoted", "crlf", "cp1252")
O2_RESULT = ("docs/P4_O2_AB_EXECUTION_RESULT_2026-12-03.json", "bf562b988cc0ed71671888c2386f58d457f2fbe1")
VIEW = (ACTIVATION, ACTIVE, HELD, WORKER, FALLBACK, BINDING, BASELINE, VALIDATION, O2_RESULT, POLICY, *HELPERS)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def emit(status, **fields):
    print(json.dumps({"operation": OP, "status": status, **fields}, sort_keys=True, separators=(",", ":")), flush=True)


def git(*args, root=ROOT, data=None):
    p = subprocess.run(
        ["/usr/bin/git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-C", str(root), *args],
        input=data, env=ENV, capture_output=True, timeout=90,
    )
    need(len(p.stdout) <= 8*1024**2 and len(p.stderr) <= 65536, "GIT_OUTPUT_BOUND")
    need(p.returncode == 0, "GIT_QUERY_REFUSED")
    return p.stdout


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def git_blob(commit, pair):
    rel, expected = pair
    need(git("rev-parse", "--verify", commit + ":" + rel).decode("ascii").strip() == expected, "SOURCE_PIN")
    raw = git("cat-file", "blob", expected)
    need(len(raw) <= 2*1024**2 and blob(raw) == expected, "SOURCE_BLOB")
    return raw


def private(path):
    s = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISDIR(s.st_mode)
         and s.st_uid == os.getuid() and not s.st_mode & 0o077, "PRIVATE_SCOPE")
    return path


def read_private(path, limit):
    need(path.resolve() == path, "PRIVATE_FILE_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        a = os.fstat(stream.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_uid == os.getuid()
             and not a.st_mode & 0o022 and a.st_size <= limit, "PRIVATE_FILE_CUSTODY")
        raw = stream.read(limit + 1)
        b = os.fstat(stream.fileno())
    need(len(raw) == a.st_size and (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) ==
         (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns), "PRIVATE_FILE_DRIFT")
    return raw


def write_once(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def scope(head):
    need(HEX.fullmatch(head) and os.getuid() == 1000 and
         os.environ.get("WSL_DISTRO_NAME") == "Ubuntu-24.04" and
         platform.machine() == "x86_64" and "microsoft-standard-wsl2" in platform.release().lower()
         and not os.environ.get("GITHUB_ACTIONS"), "WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$', Path("/etc/os-release").read_text(), re.M), "NOBLE")
    need(git("rev-parse", "HEAD").decode().strip() == head
         and git("branch", "--show-current").decode().strip() == BRANCH
         and Path(git("rev-parse", "--show-toplevel").decode().strip()) == ROOT, "HEAD_OR_BRANCH")
    # Normalize the Windows checkout only for cleanliness. All object/tree reads
    # remain canonical and filemode checking is not disabled.
    need(git("-c", "core.autocrlf=true", "status", "--porcelain", "--untracked-files=all") == b"", "DIRTY_CHECKOUT")
    gitdir = Path(git("rev-parse", "--absolute-git-dir").decode().strip())
    need(gitdir == ROOT / ".git" and gitdir.is_dir() and gitdir.resolve() == gitdir, "ORDINARY_CHECKOUT")
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    base = private(home / "PilotODIN-DevBridge-v2")
    need(not os.path.lexists(base / "o3-ab-20261203") and
         not os.path.lexists(base / "o3-ab-launch-20261203"), "ALREADY_RESERVED_NO_REPLAY")
    need(read_private(base / "stage.lock", 2) == b"1\n", "STAGE_LOCK")
    runtime = private(base / "runtime-cp31118-20261124") / "python"
    executable = runtime / "bin/python3.11"
    actual = executable.resolve(strict=True)
    s = actual.stat()
    need(runtime.resolve() == runtime and actual.is_relative_to(runtime) and
         stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and not s.st_mode & 0o022
         and s.st_mode & 0o100, "RUNTIME_EXECUTABLE")
    need(shutil.disk_usage(base).free >= 12*1024**3, "INITIAL_DISK_FLOOR")
    memory = re.search(r"^MemAvailable:\s+(\d+)\s+kB$", Path("/proc/meminfo").read_text(), re.M)
    need(memory is not None and int(memory.group(1))*1024 >= 2*1024**3, "GUEST_MEMORY_FLOOR")
    return base, gitdir, executable


def tree(commit, expected, count):
    listing = git("ls-tree", "-r", "-z", commit)
    need(git("rev-parse", "--verify", commit + "^{tree}").decode().strip() == expected, "SOURCE_TREE")
    result = {}
    for line in listing.split(b"\0"):
        if not line:
            continue
        meta, raw_name = line.split(b"\t", 1)
        mode, kind, pin = meta.decode("ascii").split()
        name = raw_name.decode("utf-8")
        p = PurePosixPath(name)
        need(mode in ("100644", "100755") and kind == "blob" and HEX.fullmatch(pin)
             and name == p.as_posix() and not p.is_absolute() and not any(x in (".git", "..") for x in p.parts)
             and name not in result, "SOURCE_MEMBER")
        result[name] = (mode, pin)
    need(len(result) == count, "SOURCE_COUNT")
    ids = sorted({x[1] for x in result.values()})
    rows = git("cat-file", "--batch-check", data=("\n".join(ids) + "\n").encode("ascii")).decode("ascii").splitlines()
    need(len(rows) == len(ids), "SOURCE_OBJECT_COUNT")
    for pin, row in zip(ids, rows):
        fields = row.split()
        need(len(fields) == 3 and fields[:2] == [pin, "blob"] and fields[2].isdigit()
             and int(fields[2]) <= 8*1024**2, "SOURCE_OBJECT_MISSING_OR_INVALID")
    return result


def compile_only(executable, sources):
    script = ("import json,sys\n"
              "if sys.version_info[:3] != (3,11,18): raise RuntimeError('VERSION')\n"
              "for name,source in json.load(sys.stdin): compile(source,name,'exec',dont_inherit=True)\n"
              "print('SYNTAX_PASS')\n")
    data = json.dumps([(name, raw.decode("utf-8")) for name, raw in sources]).encode("utf-8")
    need(len(data) < 2*1024**2, "SYNTAX_INPUT_BOUND")
    result = subprocess.run([str(executable), "-I", "-B", "-S", "-c", script], input=data,
                            env=ENV, capture_output=True, timeout=45)
    need(result.returncode == 0 and result.stdout.strip() == b"SYNTAX_PASS", "RETAINED_PYTHON_SYNTAX")


def preflight(head):
    base, gitdir, executable = scope(head)
    live = {rel: git_blob(head, (rel, pin)) for rel, pin in VIEW}
    own = git("show", head + ":tools/o3_ab_local_gate.py")
    need(Path(__file__).read_bytes().replace(b"\r\n", b"\n") == own, "GATE_WORKTREE_BYTES")
    act = json.loads(live[ACTIVATION[0]])
    bound = json.loads(live[BINDING[0]])
    need(act["status"] == "APPROVED_SINGLE_OWNER_LOCAL_O3_AB" and act["operation"] == OP
         and act["authority_ref"]["blob_sha"] == POLICY[1]
         and act["owner_instruction"].encode() in live[POLICY[0]]
         and all(act[k] == {"path": p[0], "blob_sha": p[1]} for k,p in (
             ("binding", BINDING), ("held_controller", HELD), ("worker", WORKER),
             ("fallback_worker", FALLBACK), ("baseline_receipt", BASELINE), ("validation_receipt", VALIDATION), ("o2_result", O2_RESULT)))
         and act["candidate"] == bound["candidate"] == CANDIDATE
         and act["product"] == bound["product"] == PRODUCT
         and act["candidate_tree"] == bound["candidate_tree"] == CANDIDATE_TREE
         and act["product_tree"] == bound["product_tree"] == PRODUCT_TREE
         and act["attempt"] == 1 and act["max_seconds"] == bound["max_seconds"] == 2700
         and act["max_runs"] == bound["max_runs"] == 216
         and act["fallback_calls"] == bound["fallback_calls"] == 36
         and act["screening_rules"] == bound["proposed_decision_rules"]
         and bound["proposed_decision_rules"]["primary"]["metric"] == "registry_ns"
         and bound["proposed_decision_rules"]["primary"]["max_geometric_mean_ratio"] == .85
         and bound["proposed_decision_rules"]["primary"]["each_target_registry_median_ratio_max"] == 1
         and bound["proposed_decision_rules"]["primary"]["each_target_end_to_end_median_ratio_max"] == 1
         and bound["proposed_decision_rules"]["latency"]["all_18_median_ratio_max"] == 1.10
         and bound["proposed_decision_rules"]["fallback"]["relative_allowance"] == .10
         and bound["proposed_decision_rules"]["fallback"]["absolute_allowance_ns"] == 2000000
         and bound["proposed_decision_rules"]["memory"]["relative_allowance"] == .10
         and bound["proposed_decision_rules"]["memory"]["absolute_allowance_bytes"] == 5*2**20
         and act["source_fetch"] == "NOT_AUTHORISED_IF_MISSING_STOP"
         and all(act[k] is True for k in ("no_replay", "no_promotion", "no_phase_advance"))
         and bound["status"] == "HELD_O3_AB_PREPARED_NOT_EXECUTION_AUTHORITY", "ACTIVATION_CONTRACT")
    need(json.loads(live[BASELINE[0]])["status"] == "O1_SCOPED_BASELINE_MEASUREMENT_ACCEPTED_OWNER_REPORTED"
         and json.loads(live[VALIDATION[0]])["status"] == "O3_SCOPED_CORRECTNESS_VALIDATION_ACCEPTED_OWNER_REPORTED",
         "PRIOR_EVIDENCE")
    validated = json.loads(live[VALIDATION[0]])
    need(validated["candidate"] == CANDIDATE and validated["tree"] == CANDIDATE_TREE
         and validated["reviewed"]["top_level_tests"] == 47 and validated["reviewed"]["subtests"] == 49
         and validated["reviewed"]["complete_receipt_digest_matches"] is True, "O3_CORRECTNESS_RECEIPT")
    held = live[HELD[0]]
    old = b"HELD = True\nACTIVATION = None"
    new = ('HELD = False\nACTIVATION = ("%s", "%s")' % ACTIVATION).encode()
    need(held.count(old) == 1 and held.replace(old, new) == live[ACTIVE[0]], "ACTIVATION_ONLY_DIFF")
    sources = [(rel, live[rel]) for rel, _ in (ACTIVE, HELD, WORKER, FALLBACK, *HELPERS)]
    sources.append(("tools/o3_ab_local_gate.py", own))
    requested = (CANDIDATE, PRODUCT)
    seen = git("cat-file", "--batch-check", data=("\n".join(requested) + "\n").encode()).decode().splitlines()
    need(len(seen) == 2, "COMMIT_OBSERVATION")
    missing = []
    for pin, row in zip(requested, seen):
        if row == pin + " missing":
            missing.append(pin)
        else:
            fields = row.split()
            need(len(fields) == 3 and fields[:2] == [pin, "commit"] and fields[2].isdigit(), "COMMIT_OBJECT")
    if missing:
        compile_only(executable, sources)
        return missing, base, gitdir, live
    candidate = tree(CANDIDATE, CANDIDATE_TREE, 2018)
    product = tree(PRODUCT, PRODUCT_TREE, 2017)
    modified = "backend/verified_answers.py"
    added = "tests/test_p4_o3_grouped_missingness_parity.py"
    need(set(candidate) - set(product) == {added} and set(product) <= set(candidate)
         and all(candidate[p] == v for p, v in product.items() if p != modified)
         and product[modified] == ("100644", "273bc8fbe6971c9fbb51389dfdc62c6543b2fa79")
         and candidate[modified] == ("100644", "2370dc544354e55a2e1898d6665bdd86989a7bdd")
         and candidate[added] == ("100644", "84ec2a0875288238fbc126f2d113e2f83431b19a")
         and all(candidate.get(rel, (None, None))[1] == pin for rel, pin in HELPERS), "EXACT_SOURCE_PROJECTION")
    sources.extend((rel, git_blob(commit, (rel, table[rel][1])))
                   for commit, table, rel in ((PRODUCT, product, modified), (CANDIDATE, candidate, modified),
                                              (CANDIDATE, candidate, added)))
    compile_only(executable, sources)
    return [], base, gitdir, live


def code(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_]{1,80}", value) else "WITHHELD"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_stats(profile, runs):
    need([r["repeat"] for r in runs] == list(range(6))
         and [r["warmup"] for r in runs] == [True, False, False, False, False, False]
         and len({r["facts_sha256"] for r in runs}) == 1
         and all(SHA.fullmatch(r["facts_sha256"]) and SHA.fullmatch(r["ordered_receipt_sha256"])
                 and r["status"] == "ready_for_review" and r["stop_reason"] == "OBJECTIVE_COVERAGE_VERIFIED"
                 and r["steps"] == (4 if r["kind"] == "denominator_comparison" else 3)
                 and r["elapsed_ns"] > 0 and r["sampled_peak_rss_bytes"] > 0 and r["rss_samples"] >= 2
                 and r["timings_inclusive"]["registry"]["ns"] > 0
                 and r["timings_inclusive"]["registry"]["calls"] == r["steps"]
                 and r["available_before_bytes"] >= 2*2**30 and r["available_after_bytes"] >= 2*2**30
                 for r in runs), "PROFILE_RUN_PARITY")
    m = runs[1:]
    def timing(*names):
        return statistics.median(sum(r["timings_inclusive"].get(k, {}).get("ns", 0) for k in names) for r in m)
    def calls(name):
        return statistics.median(r["timings_inclusive"].get(name, {}).get("calls", 0) for r in m)
    return {"facts_sha256": runs[0]["facts_sha256"], "median_ns": statistics.median(r["elapsed_ns"] for r in m),
            "max_ns": max(r["elapsed_ns"] for r in m),
            "sampled_peak_rss_bytes": max(r["sampled_peak_rss_bytes"] for r in m),
            "cumulative_peak_rss_bytes": profile["cumulative_peak_rss_bytes"],
            "materialise_ns": timing("materialise"), "parse_ns": timing("parse"), "source_read_ns": timing("source_read"),
            "registry_ns": timing("registry"), "compile_ns": timing("compile"), "replay_ns": timing("replay"),
            "journal_ns": timing("journal_run_read", "journal_steps_read", "journal_validate"),
            "advance_other_ns": statistics.median(r["advance_other_including_publication_ns"] for r in m),
            "materialise_calls": calls("materialise"), "source_read_calls": calls("source_read"),
            "replay_copy_calls": calls("replay_action_copy_site"),
            "guest_available_before_min": min(r["available_before_bytes"] for r in m),
            "guest_available_after_min": min(r["available_after_bytes"] for r in m)}


def summarise(base, summary):
    scratch = private(base / "o3-ab-20261203")
    complete = read_private(scratch / "complete.json", 2*1024**2)
    digest = sha(complete)
    result = json.loads(complete)
    need(summary["receipt_sha256"] == digest and result["operation"] == OP and result["status"] == "PASS"
         and result["scope"] == "OWNER_LOCAL_WSL_SYNTHETIC_MATCHED_AB" and result["arms"] == ARMS
         and all(result[k] == summary[k] == v for k,v in (("measured",180),("warmups",36),
             ("fallback_measured",30),("fallback_warmups",6),("official_credit",0),("source_credit",0),("optimisation_credit",0)))
         and len(result["pairs"]) == 18 and len(result["fallback"]) == 3, "RECEIPT_SCOPE")
    preservation = json.loads(read_private(scratch / "preservation.json", 65536))
    need(preservation == result["preservation"] and set(preservation) == {"application_inventory_sha256","lock_sha256",
         "wheel_sha256","native_sha256","native_projection_sha256"}
         and all(SHA.fullmatch(v) for v in preservation.values())
         and preservation["wheel_sha256"] == "5f0484984582b1f52388b4fde2326aa7c9a79a129b0da7ef260a68471c471567", "PRESERVATION")
    schedule = [(n,w,g) for i,n in enumerate(ROWS) for w,g in (PROFILES if i%2==0 else tuple(reversed(PROFILES)))]
    expected = []
    for i,(n,w,g) in enumerate(schedule):
        order = ["A","B"] if i%2==0 else ["B","A"]
        profiles, hashes = {}, {}
        for arm in ARMS:
            work = private(scratch / f"{arm}_r{n}_w{w}")
            raw = read_private(work/"result.json", 2*1024**2)
            profile = json.loads(raw)
            need(profile["status"] == "PASS" and profile["arm"] == arm
                 and [profile["commit"],profile["tree"]] == ARMS[arm]
                 and (profile["rows"],profile["width"],profile["groups"]) == (n,w,g)
                 and profile["seed"] == 20261203+n*100+w and len(profile["runs"]) == 18
                 and SHA.fullmatch(profile["fixture_sha256"]) and 0 < profile["fixture_bytes"] <= 40*1024**2,
                 "PROFILE_RECEIPT")
            for run in profile["runs"]:
                need(run["kind"] in KINDS and type(run["repeat"]) is int and 0 <= run["repeat"] < 6, "RUN_ID")
                need(json.loads(read_private(work/f'{run["kind"]}-{run["repeat"]}.json',65536)) == run, "RUN_RECEIPT")
            profiles[arm],hashes[arm] = profile,sha(raw)
        a,b = profiles["A"],profiles["B"]
        need(a["fixture_sha256"] == b["fixture_sha256"] and a["fixture_bytes"] == b["fixture_bytes"], "FIXTURE_PARITY")
        for kind in KINDS:
            x,y = (checked_stats(profiles[arm],[r for r in profiles[arm]["runs"] if r["kind"]==kind]) for arm in ARMS)
            need(x["facts_sha256"]==y["facts_sha256"] and x["replay_copy_calls"]==y["replay_copy_calls"]==0
                 and x["materialise_calls"]==y["materialise_calls"] and x["source_read_calls"]==y["source_read_calls"], "ARM_PARITY")
            expected.append({"rows":n,"width":w,"groups":g,"objective":kind,"order":order,"fixture_sha256":a["fixture_sha256"],
                             "A":x,"B":y,"profile_receipts":hashes})
    need(expected == result["pairs"], "AGGREGATE_PARITY")
    fallback,fh,fr = {},{},[]
    for arm in ARMS:
        raw = read_private(private(scratch/(arm+"_fallback"))/"result.json",65536)
        obj = json.loads(raw)
        need(obj["operation"]==OP and obj["status"]=="PASS" and obj["arm"]==arm and obj["commit"]==ARMS[arm][0]
             and [x["variant"] for x in obj["variants"]]==list(VARIANTS), "FALLBACK_RECEIPT")
        fallback[arm],fh[arm]=obj["variants"],sha(raw)
    for a,b in zip(fallback["A"],fallback["B"]):
        need(a["fixture_sha256"]==b["fixture_sha256"] and SHA.fullmatch(a["fixture_sha256"])
             and a["fixture_bytes"]==b["fixture_bytes"] and a["rows"]==b["rows"]==10000 and a["width"]==b["width"]==50
             and all(len(x["elapsed_ns"])==6 and all(type(v) is int and v>0 for v in x["elapsed_ns"]) for x in (a,b)),
             "FALLBACK_PARITY")
        fr.append({"variant":a["variant"],"fixture_sha256":a["fixture_sha256"],
                   "A_median_ns":statistics.median(a["elapsed_ns"][1:]),"B_median_ns":statistics.median(b["elapsed_ns"][1:]),
                   "A_max_ns":max(a["elapsed_ns"][1:]),"B_max_ns":max(b["elapsed_ns"][1:]),"receipts":fh})
    need(fr==result["fallback"],"FALLBACK_AGGREGATE")
    targets=[p for p in expected if p["rows"]==100000 and p["objective"]=="missingness_association"]
    need([(p["width"],p["groups"]) for p in targets]==[(8,2),(50,24)]
         and all(p[arm]["registry_ns"]>0 for p in targets for arm in ARMS),"O3_TARGET_CELLS")
    ratios=[p["B"]["registry_ns"]/p["A"]["registry_ns"] for p in targets]
    totals=[p["B"]["median_ns"]/p["A"]["median_ns"] for p in targets]
    geo=math.exp(sum(math.log(v) for v in ratios)/2)
    screens={"target_registry_geomean_ratio":geo,"target_registry_ratios":ratios,
             "target_end_to_end_ratios":totals,
             "target_registry_pass":geo<=.85 and all(v<=1 for v in ratios),
             "target_end_to_end_pass":all(v<=1 for v in totals),
             "all_cell_latency_pass":all(p["B"]["median_ns"]<=1.10*p["A"]["median_ns"] for p in expected),
             "fallback_latency_pass":all(p["B_median_ns"]<=p["A_median_ns"]+max(.10*p["A_median_ns"],2000000) for p in fr),
             "memory_pass":all(p["B"][k]<=p["A"][k]+max(.10*p["A"][k],5*2**20)
                               for p in expected for k in ("sampled_peak_rss_bytes","cumulative_peak_rss_bytes")),
             "disposition":"OWNER_REVIEW_REQUIRED_HEADROOM_TAIL_ORDER_AND_CUSTODY"}
    return {"arms":ARMS,"receipt_sha256":digest,"measured":180,"warmups":36,"fallback_measured":30,"fallback_warmups":6,
            "pairs":expected,"fallback":fr,"preservation":preservation,"screens":screens,
            "official_credit":0,"source_credit":0,"optimisation_credit":0}


def failure_receipts(base, live):
    for label in [f"{arm}_r{n}_w{w}" for arm in ARMS for n in ROWS for w,g in PROFILES] + ["A_fallback","B_fallback"]:
        path = base/"o3-ab-20261203"/"logs"/(label+".out")
        if path.is_file():
            try:
                item = json.loads(read_private(path,8192))
                if item.get("status")=="STOP":
                    emit("PROFILE_STOP",profile=label,reason=code(item.get("reason")),code=code(item.get("code")))
            except (ValueError,OSError,TypeError,AttributeError):
                continue


WATCHDOG = ("import runpy,signal,sys\n"
            "def timeout(signum,frame): raise RuntimeError('OUTER_DEADLINE')\n"
            "signal.signal(signal.SIGALRM,timeout)\n"
            "signal.setitimer(signal.ITIMER_REAL,2640)\n"
            "sys.argv=sys.argv[1:]\n"
            "runpy.run_path(sys.argv[0],run_name='__main__')\n")


def launch(head):
    missing, base, gitdir, live = preflight(head)
    need(not missing, "MISSING_SOURCE_NO_EXECUTION")
    os.umask(0o077)
    launch_dir = base / "o3-ab-launch-20261203"
    launch_dir.mkdir(mode=0o700)
    write_once(launch_dir / "reserved.json", json.dumps({"operation": OP, "head": head, "candidate": CANDIDATE}).encode())
    view = launch_dir / "source-view"
    view.mkdir(mode=0o700)
    for rel, pin in VIEW:
        need(blob(live[rel]) == pin, "VIEW_PIN")
        write_once(view / rel, live[rel])
    need("\n" not in str(gitdir) and "\r" not in str(gitdir), "GITDIR_PATH")
    write_once(view / ".git", ("gitdir: " + str(gitdir) + "\n").encode())
    need(Path(git("rev-parse", "--show-toplevel", root=view).decode().strip()) == view
         and Path(git("rev-parse", "--absolute-git-dir", root=view).decode().strip()) == gitdir
         and git("rev-parse", "HEAD", root=view).decode().strip() == head, "VIEW_GIT_CONTEXT")
    need(git("rev-parse", "--verify", CANDIDATE + "^{tree}", root=view).decode().strip() == CANDIDATE_TREE
         and git("rev-parse", "--verify", PRODUCT + "^{tree}", root=view).decode().strip() == PRODUCT_TREE
         and all(blob(read_private(view / rel, 2*1024**2)) == pin for rel, pin in VIEW), "VIEW_PINS")
    home = launch_dir / "home"
    home.mkdir(mode=0o700)
    env = dict(ENV, HOME=str(home), WSL_DISTRO_NAME="Ubuntu-24.04")
    emit("INVOCATION_RESERVED", candidate=CANDIDATE, head=head)
    # Controller commands already have per-child bounds and cleanup. The alarm
    # also interrupts non-subprocess custody. At the hard limit preserve the
    # journal and treat any remaining child/preservation state as uncertain.
    end = time.monotonic() + 2700
    out = launch_dir / "controller.out"
    err = launch_dir / "controller.err"
    stopped = None
    with out.open("xb") as stdout, err.open("xb") as stderr:
        with subprocess.Popen(["/usr/bin/python3", "-I", "-B", "-c", WATCHDOG, str(view / ACTIVE[0]), str(view)],
                              cwd=view, env=env, stdout=stdout, stderr=stderr,
                              stdin=subprocess.DEVNULL, start_new_session=True) as proc:
            while proc.poll() is None:
                if time.monotonic() >= end or out.stat().st_size + err.stat().st_size > 1024**2:
                    stopped = "OUTER_DEADLINE_UNCERTAIN" if time.monotonic() >= end else "CONTROLLER_OUTPUT_BOUND"
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    break
                time.sleep(.2)
            rc = proc.wait()
    emit("CONTROLLER_EXIT", exit_code=rc)
    if stopped:
        write_once(launch_dir / "terminal.json", json.dumps({"status": "STOP", "reason": stopped,
                   "exit_code": rc, "custody": "UNKNOWN_NO_REPLAY"}).encode())
        raise ValueError(stopped)
    raw = read_private(out, 1024**2)
    summaries = []
    invalid = False
    lines = raw.splitlines()
    need(len(lines) <= 160, "OUTPUT_BOUND")
    for line in lines:
        if len(line) > 8192:
            invalid = True
            continue
        try:
            item = json.loads(line)
        except (ValueError, UnicodeError):
            invalid = True
            continue
        if not isinstance(item, dict) or item.get("operation") != OP:
            invalid = True
            continue
        status = code(item.get("status"))
        if status == "PASS" and "receipt_sha256" in item:
            summaries.append(item)
        else:
            fields = {k: code(item[k]) for k in ("stage", "reason", "disposition") if k in item}
            if type(item.get("stderr_bytes")) is int:
                fields["stderr_bytes"] = item["stderr_bytes"]
            emit(status, **fields)
    if rc != 0 or invalid or len(summaries) != 1:
        failure_receipts(base, live)
        write_once(launch_dir / "terminal.json", json.dumps({"status": "STOP", "exit_code": rc,
                   "reason": "CONTROLLER_STOP_NO_REPLAY"}).encode())
        raise ValueError("CONTROLLER_STOP_NO_REPLAY")
    projection = summarise(base, summaries[0])
    encoded = json.dumps(projection, sort_keys=True, separators=(",", ":")).encode()
    need(len(encoded) < 65536, "SUMMARY_BOUND")
    write_once(launch_dir / "terminal.json", encoded + b"\n")
    for item in projection["pairs"]:
        emit("PAIR", **item)
    for item in projection["fallback"]:
        emit("FALLBACK", **item)
    emit("AB_COMPLETE", **{k:v for k,v in projection.items() if k not in ("pairs","fallback")}, pair_count=18, fallback_count=3)


def main():
    need(len(sys.argv) == 3 and sys.argv[1] in ("preflight", "run"), "CLI_SCOPE")
    head = sys.argv[2]
    if sys.argv[1] == "preflight":
        missing, _, _, _ = preflight(head)
        emit("MISSING_SOURCE" if missing else "PREFLIGHT_PASS", missing=missing,
             syntax="ACTIVE_ONLY" if missing else "PASS", candidate=CANDIDATE, head=head)
        return 2 if missing else 0
    launch(head)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        emit("STOP", reason=code(str(exc)) if isinstance(exc, ValueError) else code(type(exc).__name__),
             disposition="PRESERVE_NO_REPLAY")
        sys.exit(1)
