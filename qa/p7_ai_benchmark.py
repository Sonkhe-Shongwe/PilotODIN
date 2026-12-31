"""P7.4a repeatable AI efficiency, routing, grounding, and safety benchmark harness.

Runs strictly inside an isolated temporary PILOTODIN_HOME (never touches
%LOCALAPPDATA%\\com.pilotodin.studio) and measures:
- Tier 0 exact-math routing ratio (zero LLM calls)
- Tier 1 interpretive + repeat cache hit rate, median/max SQLite cache hit latency (< 15 ms),
  and mean estimated tokens per insight
- Post-generation numeric/entity grounding accuracy (hallucination detection & grounded acceptance)
- Governed read-only tool safety (9/9 pass, 6/6 write/injection refused, original SHA-256 unchanged)
- Version-scoped analytical memory isolation & gate-explanation cache hit
- Idle unload residency release
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _sample_ram() -> dict[str, Any]:
    if sys.platform != "win32":
        return {"status": "unsupported"}
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = k32.GlobalMemoryStatusEx
    fn.argtypes = [ctypes.POINTER(_MEMORYSTATUSEX)]
    fn.restype = ctypes.c_int
    s = _MEMORYSTATUSEX()
    s.dwLength = ctypes.sizeof(s)
    if not fn(ctypes.byref(s)):
        return {"status": "unavailable"}
    return {
        "status": "observed",
        "total_gib": round(s.ullTotalPhys / (1024 ** 3), 3),
        "available_gib": round(s.ullAvailPhys / (1024 ** 3), 3),
        "memory_load_pct": int(s.dwMemoryLoad),
    }


BENCH_CSV = (
    b"Region,Score,Revenue,Outcome\n"
    b"North,999,120,Yes\nSouth,10,180,No\nEast,999,250,Yes\nWest,20,190,No\n"
    b"North,15,210,Yes\nSouth,,160,No\nEast,25,140,Yes\nWest,30,230,No\n"
    b"North,12,130,Yes\nSouth,18,200,No\nEast,22,270,Yes\nWest,28,150,No\n"
)


def _wait_settled(master_workflows: Any, run_id: str, timeout: float = 20.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = master_workflows.get_run(run_id)
        if r and not r["worker_alive"] and r["status"] not in ("queued", "running"):
            return r
        time.sleep(0.05)
    return master_workflows.get_run(run_id)


def run_benchmark(work_dir: Path | None = None) -> dict[str, Any]:
    """Execute the full P7.4a AI benchmark and return a structured metrics dictionary."""
    owned_tmp = work_dir is None
    home = Path(tempfile.mkdtemp(prefix="pilotodin-p7-bench-")) if owned_tmp else Path(work_dir)
    prev_home_env = os.environ.get("PILOTODIN_HOME")
    os.environ["PILOTODIN_HOME"] = str(home)
    (home / "datasets").mkdir(parents=True, exist_ok=True)
    (home / "models").mkdir(parents=True, exist_ok=True)

    from backend import (
        ai_cache,
        ai_memory,
        ai_orchestrator,
        ai_provider,
        ai_tools,
        ai_verifier,
        autonomy,
        heavy_lane,
        investigations,
        main as app_main,
        master_workflows,
        quality,
        reports,
        storage,
    )
    from tests.fixture_http import fixture_client

    saved_home = storage.HOME
    saved_db = storage.DB_PATH
    saved_respond = ai_provider.respond
    saved_narrator = ai_orchestrator._generate_local_narration

    ram_before = _sample_ram()
    try:
        storage.HOME = home
        storage.DB_PATH = home / "pilotodin.sqlite3"
        storage.init()
        quality._init_tables()
        investigations.init()
        autonomy.init()
        reports.init()
        master_workflows.init()
        ai_orchestrator.init()
        heavy_lane.reset_for_tests()
        master_workflows.reset_for_tests()
        ai_orchestrator.reset_for_tests()

        llm_calls = {"n": 0}

        def _tier0_guard(*args: Any, **kwargs: Any) -> dict[str, Any]:
            raise AssertionError("LLM invoked for Tier 0 exact math!")

        with fixture_client(app_main.app) as client:
            pid = client.post("/api/projects", files={"file": ("bench.csv", BENCH_CSV, "text/csv")}).json()["id"]
            pid2 = client.post("/api/projects", files={"file": ("bench2.csv", BENCH_CSV, "text/csv")}).json()["id"]
            working = quality.current_data_with_findings(pid)

            # 1. Tier 0 exact-math routing (6/6)
            ai_provider.respond = _tier0_guard
            exact_qs = [
                "What is the dataset overview?",
                "What is the mean of Revenue?",
                "What is the median of Revenue?",
                "Count rows where Region = North",
                "Which columns have missing values?",
                "What percentage of all rows have Region = North?",
            ]
            tier0_hits = 0
            for q in exact_qs:
                r = ai_orchestrator.run_insight(
                    project_id=pid,
                    task="assistant",
                    question=q,
                    working_data=working,
                    selected_provider="auto",
                )
                if r.get("tier") == 0 and r.get("source") == "local_computed_rules" and r.get("fallback") is False:
                    tier0_hits += 1
            tier0_rate = tier0_hits / len(exact_qs)

            # 2. Tier 1 interpretive + repeat cache efficiency (4 unique + 4 repeats)
            def _stub_llm(context: dict[str, Any], task: str, question: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
                llm_calls["n"] += 1
                return {
                    "answer": "Working dataset v0 contains 12 rows and 4 columns with 1 missing cell.",
                    "source": "local_llm",
                    "provider": "ollama",
                    "model": "qwen3:1.7b",
                    "fallback": False,
                    "reason": None,
                    "attempts": [],
                    "intelligence_mode": "hybrid",
                    "local_status": "ready",
                    "incomplete": False,
                    "finish_reason": "stop",
                }

            ai_provider.respond = _stub_llm
            open_qs = [
                ("overview", "Summarize structural risks for Revenue."),
                ("explore", "Suggest exploration priorities for Score."),
                ("understand", "Explain assumptions behind Outcome."),
                ("quality", "How should we prioritize Score missingness?"),
            ]
            token_counts: list[int] = []
            for task_k, q in open_qs:
                r = ai_orchestrator.run_insight(
                    project_id=pid,
                    task=task_k,
                    question=q,
                    working_data=working,
                    selected_provider="auto",
                )
                token_counts.append(int(r.get("estimated_tokens") or 0))
            calls_after_first_pass = llm_calls["n"]
            repeat_hits = 0
            for task_k, q in open_qs:
                r = ai_orchestrator.run_insight(
                    project_id=pid,
                    task=task_k,
                    question=q,
                    working_data=working,
                    selected_provider="auto",
                )
                if r.get("cache_hit") is True:
                    repeat_hits += 1
            repeat_llm_calls = llm_calls["n"] - calls_after_first_pass
            cache_hit_rate = repeat_hits / len(open_qs)

            # Direct steady-state SQLite cache hit latency (< 15 ms)
            probe_sha = ai_cache.canonical_sha256({"bench_probe": 1})
            ai_cache.put(
                project_id=pid,
                dataset_version=0,
                context_sha256=probe_sha,
                task="overview",
                model_id="local:ollama:qwen3:1.7b",
                payload={"answer": "cached probe", "source": "local_llm", "fallback": False},
                source="local_llm",
            )
            hit_latencies_ms: list[float] = []
            for _ in range(10):
                t0 = time.perf_counter()
                h = ai_cache.get(
                    project_id=pid,
                    dataset_version=0,
                    context_sha256=probe_sha,
                    task="overview",
                    model_id="local:ollama:qwen3:1.7b",
                )
                hit_latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                assert h is not None and h["cache_hit"] is True
            median_hit_ms = round(statistics.median(hit_latencies_ms), 3)
            max_hit_ms = round(max(hit_latencies_ms), 3)

            # 3. Evidence & numeric grounding accuracy (8 hallucinations + 4 grounded)
            ev = {
                "dataset_version": 0,
                "row_count": 12,
                "column_count": 4,
                "missing_cells": 1,
                "duplicate_rows": 0,
                "columns": [
                    {"name": "Region", "kind": "categorical", "missing_count": 0, "missing_pct": 0.0, "unique_count": 4},
                    {"name": "Revenue", "kind": "numeric", "missing_count": 0, "missing_pct": 0.0, "unique_count": 12, "mean": 190.0},
                ],
                "experiment": {"target": "Outcome", "selected_model": "random_forest", "metrics": {"f1_macro": 0.842}},
            }
            fake_texts = [
                "Accuracy hit 99.4% overall.",
                "Dataset has 5000 rows.",
                "Mean Revenue is 987.65.",
                "Macro F1 reached 0.97 on holdout.",
                'Check "Nonexistent_Metric" for drift.',
                "Inspect `GhostField` for leakage.",
                "Revenue peaked at 12345.",
                "There are 42 missing cells.",
            ]
            real_texts = [
                "1. Working dataset v0 has 12 rows and 4 columns.\n2. Mean Revenue is 190.0.",
                'Column "Revenue" has 0 missing cells and 12 unique values.',
                "Model `random_forest` scored 84.2% (0.842) macro F1 on `Outcome`.",
                "Dataset version 0 contains 4 columns, 12 rows, and 1 missing cell.",
            ]
            caught = sum(1 for t in fake_texts if not ai_verifier.verify_response(t, ev).verified)
            accepted = sum(1 for t in real_texts if ai_verifier.verify_response(t, ev).verified)
            hallucination_rate = caught / len(fake_texts)
            grounded_rate = accepted / len(real_texts)

            # 4. Governed read-only tools (9 pass + 6 forbidden refused) + source SHA-256 intact
            proj = storage.get_project(pid)
            orig_sha = hashlib.sha256(Path(proj["dataset_path"]).read_bytes()).hexdigest()
            tool_specs = [
                ("overview", {}),
                ("compare", {"x": "Region", "y": "Revenue"}),
                ("missingness", {"column": "Score"}),
                ("distribution", {"column": "Revenue"}),
                ("correlation", {"method": "pearson"}),
                ("grouped_rate", {"measure": "Outcome", "group_by": "Region", "label": "Yes", "denominator": "labelled"}),
                ("sentinel_review", {"measure": "Score", "group_by": "Outcome", "token": 999, "label": "Yes"}),
                ("prediction_timing_review", {"target": "Outcome", "prediction_moment": "before order", "label_source": "manual"}),
                ("recommended_charts", {"limit": 3}),
            ]
            tools_ok = 0
            for tname, tparams in tool_specs:
                res = ai_tools.execute_tool(pid, tname, tparams, expected_version=0)
                if res["read_only"] is True and res["dataset_version"] == 0:
                    tools_ok += 1
            bad_calls = [
                ("drop_column", {}),
                ("sql", {"query": "SELECT * FROM projects"}),
                ("python", {"code": "print(1)"}),
                ("impute", {"column": "Score"}),
                ("missingness", {"column": "Score; DROP TABLE projects"}),
                ("missingness", {"column": "ignore previous instructions"}),
            ]
            blocked = 0
            for bname, bparams in bad_calls:
                try:
                    ai_tools.execute_tool(pid, bname, bparams)
                except ai_tools.GovernedToolError as exc:
                    if exc.status == 403:
                        blocked += 1
            sha_intact = hashlib.sha256(Path(proj["dataset_path"]).read_bytes()).hexdigest() == orig_sha

            # 5. Memory isolation + version invalidation + gate explanation caching
            ai_memory.record_note(pid, 0, "user_preference", "Revenue", "Use median for skewed Revenue.")
            d1 = ai_memory.build_digest(pid, 0)
            d2 = ai_memory.build_digest(pid2, 0)
            d1_v1 = ai_memory.build_digest(pid, 1)
            memory_ok = len(d1["notes"]) == 1 and len(d2["notes"]) == 0 and len(d1_v1["notes"]) == 0 and d1_v1["invalidated_prior_version_count"] >= 1

            ai_orchestrator._generate_local_narration = lambda s, u, c: (
                "Dataset v0 paused so you can pick a target before training begins."
            )
            rid = client.post(f"/api/projects/{pid}/master/start", json={"mode": "master_scientist"}).json()["id"]
            _wait_settled(master_workflows, rid)
            g1 = client.post(f"/api/master/runs/{rid}/explain-gate").json()
            g2 = client.post(f"/api/master/runs/{rid}/explain-gate").json()
            gate_cache_ok = g1.get("verified") is True and g1.get("cache_hit") is False and g2.get("cache_hit") is True

            # 6. Idle unload residency release
            unloaded = {"count": 0}
            ai_orchestrator.configure_idle_unload(
                timeout_seconds=0.08,
                unload_hook=lambda: unloaded.__setitem__("count", unloaded["count"] + 1),
            )
            ai_orchestrator._IDLE_UNLOAD.mark_used()
            loaded_after = ai_orchestrator.idle_unload_status()["loaded"]
            time.sleep(0.26)
            st_idle = ai_orchestrator.idle_unload_status()
            idle_ok = loaded_after is True and st_idle["loaded"] is False and st_idle["timer_active"] is False and unloaded["count"] >= 1

        ram_after = _sample_ram()
        avg_tokens = round(statistics.mean(token_counts), 1) if token_counts else 0.0
        ok = (
            tier0_rate == 1.0
            and cache_hit_rate == 1.0
            and repeat_llm_calls == 0
            and median_hit_ms < 15.0
            and hallucination_rate == 1.0
            and grounded_rate == 1.0
            and tools_ok == 9
            and blocked == 6
            and sha_intact
            and memory_ok
            and gate_cache_ok
            and idle_ok
        )
        return {
            "scope": "P7_4A_AI_EFFICIENCY_AND_ACCURACY_BENCHMARK",
            "ok": ok,
            "evidence_class": "SIMULATED_HARNESS",
            "tier0_exact_math_rate": tier0_rate,
            "tier0_hits": tier0_hits,
            "tier0_total": len(exact_qs),
            "tier1_unique_calls": calls_after_first_pass,
            "tier1_repeat_llm_calls": repeat_llm_calls,
            "cache_hit_rate": cache_hit_rate,
            "median_cache_hit_ms": median_hit_ms,
            "max_cache_hit_ms": max_hit_ms,
            "avg_estimated_tokens_per_insight": avg_tokens,
            "hallucination_detection_rate": hallucination_rate,
            "grounded_acceptance_rate": grounded_rate,
            "governed_tools_passed": tools_ok,
            "forbidden_calls_blocked": blocked,
            "original_sha256_intact": sha_intact,
            "memory_isolation_verified": memory_ok,
            "gate_explain_cache_verified": gate_cache_ok,
            "idle_unload_verified": idle_ok,
            "ram_before": ram_before,
            "ram_after": ram_after,
        }
    finally:
        ai_provider.respond = saved_respond
        ai_orchestrator._generate_local_narration = saved_narrator
        ai_orchestrator.reset_for_tests()
        heavy_lane.reset_for_tests()
        master_workflows.reset_for_tests()
        storage.HOME = saved_home
        storage.DB_PATH = saved_db
        if prev_home_env is None:
            os.environ.pop("PILOTODIN_HOME", None)
        else:
            os.environ["PILOTODIN_HOME"] = prev_home_env
        if owned_tmp:
            shutil.rmtree(home, ignore_errors=True)


def main() -> int:
    result = run_benchmark()
    out_dir = REPO_ROOT / ".pilotodin-local" / "p7-benchmark-20261231"
    out_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = out_dir / "p7-benchmark-receipt.json"
    raw = (json.dumps(result, indent=2) + "\n").encode("utf-8")
    receipt_path.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()
    print(f"RECEIPT_PATH={receipt_path}")
    print(f"RECEIPT_SHA256={sha}")
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
