"""O1 generated-data measurement worker, held detached QA source.

No model, socket, owner dataset, external export, or product-source change.
The separately approved controller must establish custody and one-use scratch.
"""
from __future__ import annotations

import csv
import functools
import hashlib
import json
import os
import pwd
from pathlib import Path
import random
import resource
import socket
import statistics
import sys
import threading
import time
from collections import defaultdict
from contextlib import ExitStack, closing
from unittest.mock import patch

ROWS = (1000, 10000, 100000)
PROFILES = ((8, 2), (50, 24))
SEED = 20261203
REPEATS = 6
OP = "P4-O2-AB-20261203"
ARMS = {
    "A": ("cfdeb69fb1b29cad2e543deb03a7e4a086b808ad", "5576a022f69ba3ffe3993a80fcc197401270587d"),
    "B": ("2d97de5a09d8926f18d6df090403a219e39d679c", "e806a8d39d23df8506db4fcf2724e2e0f70b7ee1"),
}
OBJECTIVES = (
    ("missingness_association", 'Deterministic: Investigate whether missing "Premium" values are associated with "Region".'),
    ("group_comparison", 'Deterministic: Investigate the median of "Premium" across "Region" groups.'),
    ("denominator_comparison", 'Deterministic: Investigate the percentage of "Outcome" = "Yes" using both all and labelled rows.'),
)


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write_once(path, value):
    with path.open("xb") as f:
        f.write(canonical(value) + b"\n")
        f.flush()
        os.fsync(f.fileno())


def make_fixture(path, n, width, cardinality):
    """Independent scalar oracle from generated records, outside timed runs."""
    need(n in ROWS and (width, cardinality) in PROFILES, "FIXTURE_SCOPE")
    rng = random.Random(SEED + n * 100 + width)
    names = ["RecordCode", "Premium", "Region", "Outcome"] + [f"Measure{i:02d}" for i in range(width - 4)]
    grouped = defaultdict(list)
    missing_cells = duplicates = labelled = positives = 0
    previous = None
    with path.open("x", encoding="ascii", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(names)
        for i in range(n):
            if i and i % 101 == 0:
                row = previous
                duplicates += 1
            else:
                row = [f"R{i:06d}", "" if i % 11 == 0 else rng.randrange(1, 1001),
                       "" if i % 29 == 0 else f"G{i % cardinality:02d}",
                       "" if i % 13 == 0 else ("Yes" if i % 3 == 0 else "No")]
                row += ["" if (i+j) % 17 == 0 else rng.randrange(1, 10) for j in range(width - 4)]
            writer.writerow(row)
            previous = row
            missing_cells += sum(x == "" for x in row)
            grouped[row[2] or None].append(None if row[1] == "" else row[1])
            labelled += row[3] != ""
            positives += row[3] == "Yes"
    need(path.stat().st_size <= 40 * 1024**2 and n * width <= 6000000, "FIXTURE_LIMIT")
    need(set(grouped) == {None, *(f"G{i:02d}" for i in range(cardinality))}, "FIXTURE_GROUPS")
    all_values = [v for rows in grouped.values() for v in rows]
    def missing(rows):
        count = sum(v is None for v in rows)
        return {"matching_rows": len(rows), "missing_rows": count,
                "percent": round(100 * count / len(rows), 4) if rows else None}
    def summary(rows):
        usable = [v for v in rows if v is not None]
        return {"matching_rows": len(rows), "usable_rows": len(usable),
                "excluded_rows": len(rows)-len(usable),
                "value": float(statistics.median(usable)) if usable else None}
    def group_facts(fn, order):
        named = [{"group": label, **fn(grouped[label])} for label in grouped if label is not None]
        return {"groups": sorted(named, key=order), "blank_group": {"group": None, **fn(grouped[None])}}
    def rate(denom):
        return {"positives": positives, "denominator": denom, "percent": round(100 * positives / denom, 4)}
    def plan(operation, measure=None, group_by=None, label=None, denominator=None):
        if operation == "overview":
            return {"operation": "overview"}
        return {"operation": operation, "measure": measure, "group_by": group_by,
                "filter_column": measure if operation == "rate" else None,
                "filter_value": label, "denominator": denominator}
    overview = {"analysis": plan("overview"), "facts": {"rows": n, "columns": width,
                "missing_cells": missing_cells, "exact_duplicate_rows": duplicates}}
    def item(op, facts, measure, group=None, label=None, denom=None):
        return {"analysis": plan(op, measure, group, label, denom), "facts": facts}
    expect = {
        "missingness_association": [overview,
            item("missingness", {"missing_rows": missing(all_values)["missing_rows"], "cause": None}, "Premium"),
            item("grouped_missingness", group_facts(missing, lambda x: (-x["missing_rows"], x["group"].casefold())), "Premium", "Region")],
        "group_comparison": [overview, item("median", summary(all_values), "Premium"),
            item("median", group_facts(summary, lambda x: x["group"].casefold()), "Premium", "Region")],
        "denominator_comparison": [overview,
            item("missingness", {"missing_rows": n-labelled, "cause": None}, "Outcome"),
            item("rate", rate(n), "Outcome", label="Yes", denom="all_rows"),
            item("rate", rate(labelled), "Outcome", label="Yes", denom="labelled")],
    }
    return expect


def available_bytes():
    values = {}
    for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
        key, _, rest = line.partition(":")
        if key in ("MemTotal", "MemAvailable"):
            values[key] = int(rest.split()[0]) * 1024
    need(0 < values["MemAvailable"] <= values["MemTotal"], "MEMORY_OBSERVATION")
    return values["MemAvailable"]


def rss_bytes():
    for line in Path("/proc/self/status").read_text(encoding="ascii").splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("RSS_OBSERVATION")


class SampleRSS:
    """Approximate sampled per-run RSS; cumulative ru_maxrss is separate."""
    def __enter__(self):
        self.stop = threading.Event()
        self.peak = rss_bytes()
        self.error = None
        self.count = 1
        def sample():
            try:
                while not self.stop.wait(.02):
                    self.peak = max(self.peak, rss_bytes())
                    self.count += 1
            except BaseException as exc:
                self.error = type(exc).__name__
        self.thread = threading.Thread(target=sample, name="o1-rss-sampler")
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join()
        self.peak = max(self.peak, rss_bytes())
        self.count += 1
        need(self.error is None, "RSS_SAMPLE")


def fail(*args, **kwargs):
    raise RuntimeError("FORBIDDEN_PROVIDER_OR_NETWORK")


def hooks(stack, counter, coordinator, active, quality, aa, pa, va, analytics, filters, autonomy):
    """Observe calls only. Timings are inclusive; nested timings are not additive."""
    phase = threading.local()
    def wrap(module, name, label, *, data=False, stage=None):
        original = getattr(module, name)
        @functools.wraps(original)
        def timed(*args, **kwargs):
            if not active[0]:
                return original(*args, **kwargs)
            if data:
                need(coordinator.status()["operation"] == "data", "DATA_LEASE")
            previous = getattr(phase, "name", None)
            if stage is not None:
                phase.name = stage
            start = time.perf_counter_ns()
            try:
                return original(*args, **kwargs)
            finally:
                elapsed = time.perf_counter_ns() - start
                count = counter.setdefault(label, {"calls": 0, "ns": 0})
                count["calls"] += 1
                count["ns"] += elapsed
                if previous is not None:
                    scoped = counter.setdefault(previous + "." + label, {"calls": 0, "ns": 0})
                    scoped["calls"] += 1
                    scoped["ns"] += elapsed
                phase.name = previous
        stack.enter_context(patch.object(module, name, timed))
    wrap(quality, "current_data", "materialise", data=True)
    wrap(quality, "_read_source", "source_read")
    wrap(quality, "_source_df", "parse")
    wrap(quality, "_replay_snapshot", "replay")
    wrap(quality, "_apply", "replay_action_copy_site")
    wrap(aa, "compile_objective", "compile")
    wrap(va, "answer", "registry", data=True)
    wrap(analytics, "dataset_counts", "overview_scan")
    wrap(analytics, "category_labels", "category_label_scan")
    wrap(analytics, "finite_numeric", "numeric_filter_scan")
    wrap(filters, "label_matches", "label_match_scan")
    wrap(pa, "_run", "journal_run_read")
    wrap(pa, "_journal", "journal_steps_read")
    wrap(pa, "_prior", "journal_validate")
    wrap(pa, "advance", "advance", data=True, stage="advance")
    wrap(autonomy, "_owned_prepare", "prepare", data=True, stage="prepare")


def checked_receipts(client, inv, ident, project, kind, expected, owner, coordinator, pa):
    run = client.get(f"/api/investigations/{inv}/autonomy")
    need(run.status_code == 200, "RUN_READ")
    run = run.json()
    need(run["id"] == ident and run["status"] == "ready_for_review" and
         run["stop_reason"] == "OBJECTIVE_COVERAGE_VERIFIED" and not run["stale"], "TERMINAL_STATE")
    need(len(run["steps"]) == len(expected) and not coordinator.status()["active"], "STEP_COUNT_OR_LEASE")
    r = client.get(f"/api/investigations/{inv}")
    need(r.status_code == 200, "EVIDENCE_READ")
    evidence = r.json()["artifacts"]
    need(len(evidence) == len(expected), "EVIDENCE_COUNT")
    by_id = {e["id"]: e for e in evidence}
    ids = []
    for ordinal, (step, oracle) in enumerate(zip(run["steps"], expected)):
        need(step["ordinal"] == ordinal and step["status"] == "completed" and step["evidence_id"] in by_id, "JOURNAL_STEP")
        artifact = by_id[step["evidence_id"]]
        need(artifact["operation"] == pa.TOOL and artifact["tool_version"] == pa.TOOL_VERSION and
             artifact["version"] == 0 and artifact["status"] == "completed" and not artifact["stale"] and
             artifact["execution_key"] == step["id"], "EVIDENCE_IDENTITY")
        body = {"scope": {"project_id": project, "version": 0}, "objective_kind": kind, "ordinal": ordinal, **oracle}
        receipt = {**body, "evidence_id": digest(body)}
        need(artifact["result"] == receipt, "INDEPENDENT_FACT_OR_DIGEST_PARITY")
        need(artifact["params"] == step["proposal"]["plan"]["steps"][ordinal], "PARAM_PARITY")
        ids.append(receipt["evidence_id"])
    need(len(set(ids)) == len(ids), "DUPLICATE_RECEIPT")
    return {"facts_sha256": digest(expected), "ordered_receipt_sha256": digest(ids),
            "status": run["status"], "stop_reason": run["stop_reason"], "steps": len(expected)}


def run_profile(source, scratch, n, width, cardinality):
    need(sys.platform == "linux" and os.getuid() == 1000 and sys.version_info[:3] == (3, 11, 18), "WORKER_SCOPE")
    need(n in ROWS and (width, cardinality) in PROFILES, "WORKER_PROFILE")
    root = Path(pwd.getpwuid(os.getuid()).pw_dir) / "PilotODIN-DevBridge-v2" / "o2-ab-20261203"
    arm = source.name
    view = root.parent / "o2-ab-launch-20261203" / "source-view"
    need(arm in ARMS and scratch == root / f"{arm}_r{n}_w{width}" and source == root / arm and
         Path(__file__).resolve() == view / "tools/o2_ab_held_worker.py", "WORKER_PATH")
    need(scratch.resolve() == scratch and source.resolve() == source and scratch.is_dir() and source.is_dir(), "SCRATCH")
    home = scratch / "home"
    need(home.is_dir() and Path(os.environ["PILOTODIN_HOME"]) == home and Path(os.environ["HOME"]) == home, "HOME_SCOPE")
    reserved = root / "reserved.json"
    need(reserved.resolve() == reserved and reserved.is_file() and reserved.stat().st_size <= 4096 and
         not (scratch / "result.json").exists(), "RESERVATION")
    reservation = json.loads(reserved.read_bytes())
    need(reservation == {"operation": OP, "arms": {k: list(v) for k, v in ARMS.items()}}, "RESERVATION_BINDING")
    need(Path(os.environ["TMPDIR"]) == scratch / "tmp", "TMP_SCOPE")
    sys.path.insert(0, str(source))
    from backend import main, storage, quality, investigations, autonomy, autonomous_analysis as aa
    from backend import persistent_analysis as pa, verified_answers as va, analytics, explore_filters, resource_policy
    from backend.resource_admission import Coordinator, FLOORS, Operation
    from backend.resource_autonomy import AutonomyStages
    from tests.fixture_http import fixture_client
    need(Path(main.__file__).resolve() == source / "backend/main.py", "BACKEND_ORIGIN")
    need(storage.HOME == home and storage.DB_PATH == home / "pilotodin.sqlite3", "STORAGE_SCOPE")
    need(pa.MAX_SECONDS == 60, "DEADLINE_CONTRACT")
    need(available_bytes() >= FLOORS[Operation.DATA], "RESOURCE_FLOOR")
    fixture = scratch / "generated.csv"
    oracle = make_fixture(fixture, n, width, cardinality)
    original_hash = file_sha(fixture)
    storage.init()
    quality._init_tables()
    investigations.init()
    autonomy.init()
    coordinator = Coordinator(lambda: resource_policy.read_policy()["mode"], available_bytes)
    owner = autonomy.OwnedAutonomy(AutonomyStages(coordinator, fail))
    app = main.build_owned_app(coordinator, owner, fail)
    counter = {}
    active = [False]
    records = []
    peak_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    try:
        with ExitStack() as stack:
            # Synthetic fixture consent only. All provider transports must refuse.
            stack.enter_context(patch.object(main.ai_provider, "offline_inference_enabled", lambda: True))
            for obj, name in ((autonomy, "default_planner"), (main.ai_provider, "respond"),
                              (main.ai_provider, "_call_provider"), (main.ai_provider, "_call_ollama"),
                              (autonomy.bundled_inference, "generate")):
                stack.enter_context(patch.object(obj, name, fail))
            for name in ("connect", "connect_ex"):
                original = getattr(socket.socket, name)
                def guarded(sock, *args, _original=original, **kwargs):
                    if sock.family in (socket.AF_INET, socket.AF_INET6):
                        fail()
                    return _original(sock, *args, **kwargs)
                stack.enter_context(patch.object(socket.socket, name, guarded))
            stack.enter_context(patch.object(socket, "getaddrinfo", fail))
            hooks(stack, counter, coordinator, active, quality, aa, pa, va, analytics, explore_filters, autonomy)
            client = stack.enter_context(closing(fixture_client(app)))
            import_start = time.perf_counter_ns()
            with fixture.open("rb") as raw:
                r = client.post("/api/projects", files={"file": ("generated.csv", raw, "text/csv")})
            import_ns = time.perf_counter_ns() - import_start
            if r.status_code != 201:
                write_once(scratch / "refused.json", {"stage": "IMPORT", "http_status": r.status_code})
                raise RuntimeError("IMPORT_REFUSED")
            pid = r.json()["id"]
            original = Path(storage.get_project(pid)["dataset_path"])
            need(original.resolve().is_relative_to(home) and file_sha(original) == original_hash, "ORIGINAL_HASH")
            for kind, objective in OBJECTIVES:
                for repeat in range(REPEATS):
                    need(available_bytes() >= FLOORS[Operation.DATA], "RESOURCE_FLOOR")
                    inv_r = client.post(f"/api/projects/{pid}/investigations", json={"objective": objective})
                    need(inv_r.status_code == 201, "INVESTIGATION_CREATE")
                    inv = inv_r.json()["id"]
                    counter.clear()
                    before = available_bytes()
                    active[0] = True
                    try:
                        with SampleRSS() as sample:
                            start_ns = time.perf_counter_ns()
                            r = client.post(f"/api/investigations/{inv}/autonomy/start", json={"max_steps": 5})
                            if r.status_code != 202:
                                write_once(scratch / "refused.json", {"stage": "START", "http_status": r.status_code,
                                            "kind": kind, "repeat": repeat})
                                raise RuntimeError("START_REFUSED")
                            ident = r.json()["id"]
                            thread = owner._thread
                            need(thread is not None, "WORKER_IDENTITY")
                            thread.join(65)
                            need(not thread.is_alive() and owner.reap(), "WORKER_EXIT")
                            elapsed_ns = time.perf_counter_ns() - start_ns
                    finally:
                        active[0] = False
                    parity = checked_receipts(client, inv, ident, pid, kind, oracle[kind], owner, coordinator, pa)
                    need(file_sha(original) == original_hash and quality.current_version(pid) == 0, "ORIGINAL_VERSION")
                    need(not storage.recent_experiments(pid), "UNEXPECTED_TRAINING")
                    # Counts are observed; these are call sites, not CPU-level scan or allocator counts.
                    need(counter.get("advance", {}).get("calls") == parity["steps"] and
                         counter.get("registry", {}).get("calls") == parity["steps"], "CALL_COUNT")
                    advance_other = counter["advance"]["ns"] - sum(counter.get("advance." + k, {}).get("ns", 0)
                        for k in ("materialise", "compile", "registry", "journal_run_read", "journal_steps_read", "journal_validate"))
                    need(advance_other >= 0, "TIMING_OVERLAP")
                    row = {"kind": kind, "repeat": repeat, "warmup": repeat == 0, "elapsed_ns": elapsed_ns,
                           "advance_other_including_publication_ns": advance_other,
                           "available_before_bytes": before, "available_after_bytes": available_bytes(),
                           "sampled_peak_rss_bytes": sample.peak, "rss_samples": sample.count,
                           "timings_inclusive": dict(counter), **parity}
                    write_once(scratch / f"{kind}-{repeat}.json", row)
                    records.append(row)
    finally:
        need(owner.drain(2), "OWNER_DRAIN")
    need(len(records) == 18, "PROFILE_COUNT")
    profile = {"arm": arm, "commit": ARMS[arm][0], "tree": ARMS[arm][1],
               "rows": n, "width": width, "groups": cardinality, "seed": SEED+n*100+width,
               "fixture_sha256": original_hash, "fixture_bytes": fixture.stat().st_size,
               "import_ns": import_ns, "cumulative_peak_before_bytes": peak_before,
               "cumulative_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
               "runs": records, "status": "PASS"}
    write_once(scratch / "result.json", profile)
    print(canonical({"status": "PASS", "rows": n, "width": width, "groups": cardinality,
                     "runs": len(records), "receipt_sha256": file_sha(scratch / "result.json")}).decode("ascii"), flush=True)


if __name__ == "__main__":
    # No public CLI beyond the separately bound controller's fixed child arguments.
    if len(sys.argv) != 6:
        raise SystemExit("HELD_O2_AB_WORKER_REQUIRES_BOUND_CONTROLLER")
    try:
        run_profile(Path(sys.argv[1]), Path(sys.argv[2]), *map(int, sys.argv[3:]))
    except BaseException as exc:
        print(canonical({"status": "STOP", "reason": type(exc).__name__,
                         "code": str(exc) if isinstance(exc, RuntimeError) and str(exc).isascii() and
                         str(exc).replace("_", "").isalnum() and len(str(exc)) <= 80 else "WITHHELD"}).decode("ascii"), flush=True)
        raise SystemExit(1)
