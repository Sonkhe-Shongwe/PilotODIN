"""BR4 — Resource & Computational Efficiency Profiler (isolated temp PILOTODIN_HOME).

Profiles supported dataset sizes (1,000 x 12, 10,000 x 14, 30,000 x 14) for:
- analytics.describe()
- analytics.correlation('pearson' & 'spearman')
- analytics.chart('bar', 'histogram', 'box', 'scatter')
- analytics.insights()
- analytics.category_labels()
- SQLite ai_cache.get() steady-state latency + EXPLAIN QUERY PLAN

Never touches %LOCALAPPDATA%\\com.pilotodin.studio or .pilotodin-dev-data.
Usage: python qa/br4_efficiency_profile.py before|after
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

OUT_DIR = REPO_ROOT / ".pilotodin-local" / "br4-efficiency-20270101"


def _make_df(rows: int, num_cols: int, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    data: dict[str, Any] = {
        "Region": rng.choice(["North", "South", "East", "West", "Central", None], size=rows, p=[0.2, 0.2, 0.2, 0.2, 0.15, 0.05]),
        "Segment": rng.choice(["Retail", "SMB", "Enterprise", "Partner"], size=rows),
    }
    for i in range(num_cols):
        arr = rng.normal(loc=100.0 + i * 5.0, scale=20.0 + i, size=rows)
        arr[::97] = np.nan
        data[f"Metric_{i:02d}"] = arr
    return pd.DataFrame(data)


def _measure(fn: Callable[[], Any], repeats: int = 3) -> dict[str, Any]:
    times_ms: list[float] = []
    peak_bytes = 0
    result = None
    for idx in range(repeats):
        if idx == 0:
            tracemalloc.start()
        t0 = time.perf_counter()
        result = fn()
        times_ms.append((time.perf_counter() - t0) * 1000.0)
        if idx == 0:
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()
    return {
        "median_ms": round(statistics.median(times_ms), 3),
        "min_ms": round(min(times_ms), 3),
        "peak_alloc_mib": round(peak_bytes / (1024 * 1024), 3),
        "_result": result,
    }


def _strip(m: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in m.items() if k != "_result"}


def run_profile(label: str) -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix="pilotodin-br4-"))
    prev_home = os.environ.get("PILOTODIN_HOME")
    os.environ["PILOTODIN_HOME"] = str(home)
    (home / "datasets").mkdir(parents=True, exist_ok=True)
    (home / "models").mkdir(parents=True, exist_ok=True)

    from backend import ai_cache, analytics, storage

    saved_home = storage.HOME
    saved_db = storage.DB_PATH
    try:
        storage.HOME = home
        storage.DB_PATH = home / "pilotodin.sqlite3"
        storage.init()
        ai_cache.init()

        report: dict[str, Any] = {
            "label": label,
            "evidence_class": "BR4_EFFICIENCY_PROFILE_ISOLATED",
            "sizes": {},
            "parity_hashes": {},
            "sqlite": {},
        }

        for rows, num_cols in ((1_000, 10), (10_000, 12), (30_000, 12)):
            key = f"{rows}x{num_cols + 2}"
            df = _make_df(rows, num_cols)
            m_desc = _measure(lambda: analytics.describe(df, 0), repeats=3)
            m_pe = _measure(lambda: analytics.correlation(df, 0, "pearson"), repeats=3)
            m_sp = _measure(lambda: analytics.correlation(df, 0, "spearman"), repeats=2)
            m_bar = _measure(lambda: analytics.chart(df, 0, "Region", "Metric_00", kind="bar", aggregation="mean"), repeats=3)
            m_hist = _measure(lambda: analytics.chart(df, 0, "Metric_00", kind="histogram"), repeats=3)
            m_box = _measure(lambda: analytics.chart(df, 0, "Metric_00", kind="box"), repeats=3)
            m_scat = _measure(lambda: analytics.chart(df, 0, "Metric_00", "Metric_01", kind="scatter"), repeats=3)
            m_ins = _measure(lambda: analytics.insights(df, 0), repeats=2)
            m_cat = _measure(lambda: analytics.category_labels(df["Region"]), repeats=3)

            report["sizes"][key] = {
                "describe": _strip(m_desc),
                "corr_pearson": _strip(m_pe),
                "corr_spearman": _strip(m_sp),
                "chart_bar": _strip(m_bar),
                "chart_hist": _strip(m_hist),
                "chart_box": _strip(m_box),
                "chart_scatter": _strip(m_scat),
                "insights": _strip(m_ins),
                "category_labels": _strip(m_cat),
            }
            if rows == 10_000:
                for name, res in (
                    ("corr_pearson", m_pe["_result"]),
                    ("corr_spearman", m_sp["_result"]),
                    ("chart_bar", m_bar["_result"]),
                    ("category_labels", list(m_cat["_result"].iloc[:200])),
                ):
                    raw = json.dumps(res, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
                    report["parity_hashes"][name] = hashlib.sha256(raw).hexdigest()

        # SQLite ai_cache lookup latency & EXPLAIN QUERY PLAN
        with storage.connect() as con:
            con.execute(
                "INSERT INTO projects (id, name, filename, file_ext, dataset_path, profile, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("p" * 32, "br4", "br4.csv", ".csv", str(home / "datasets" / "br4.csv"), "{}", storage.now()),
            )
        probe_sha = ai_cache.canonical_sha256({"br4": True})
        ai_cache.put(
            project_id="p" * 32,
            dataset_version=0,
            context_sha256=probe_sha,
            task="overview",
            model_id="tier0:local_rules",
            payload={"answer": "br4 probe", "source": "local_computed_rules"},
            source="local_computed_rules",
            verified=True,
        )
        hit_ms: list[float] = []
        for _ in range(25):
            t0 = time.perf_counter()
            hit = ai_cache.get(
                project_id="p" * 32,
                dataset_version=0,
                context_sha256=probe_sha,
                task="overview",
                model_id="tier0:local_rules",
            )
            hit_ms.append((time.perf_counter() - t0) * 1000.0)
            assert hit is not None
        con = sqlite3.connect(storage.DB_PATH)
        try:
            plan_cache = [list(r) for r in con.execute(
                "EXPLAIN QUERY PLAN SELECT payload_json FROM ai_response_cache_v1 WHERE cache_key=?",
                ("0" * 64,),
            ).fetchall()]
            plan_exp = [list(r) for r in con.execute(
                "EXPLAIN QUERY PLAN SELECT id FROM experiments WHERE project_id=? ORDER BY created_at DESC",
                ("p" * 32,),
            ).fetchall()]
        finally:
            con.close()
        report["sqlite"] = {
            "ai_cache_hit_median_ms": round(statistics.median(hit_ms), 3),
            "ai_cache_hit_max_ms": round(max(hit_ms), 3),
            "explain_ai_cache_lookup": plan_cache,
            "explain_experiments_by_project": plan_exp,
        }
    finally:
        storage.HOME = saved_home
        storage.DB_PATH = saved_db
        if prev_home is None:
            os.environ.pop("PILOTODIN_HOME", None)
        else:
            os.environ["PILOTODIN_HOME"] = prev_home
        shutil.rmtree(home, ignore_errors=True)

    out_path = OUT_DIR / f"{label}-receipt.json"
    out_bytes = json.dumps(report, indent=2).encode("utf-8")
    out_path.write_bytes(out_bytes)
    print(f"RECEIPT_PATH={out_path}")
    print(f"RECEIPT_SHA256={hashlib.sha256(out_bytes).hexdigest()}")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    lbl = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("before", "after") else "before"
    run_profile(lbl)
