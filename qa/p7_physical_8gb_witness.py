"""P7.4b physical 8 GB Windows witness for PilotODIN P7 AI Intelligence Architecture.

Runs strictly against an isolated temporary workspace under os.tmpdir()/pilotodin-p7-phys-*
(never touches %LOCALAPPDATA%\\com.pilotodin.studio or installers). Verifies 8 gates:
1. physical_8gb_adaptive_envelope
2. tier0_routing_and_evidence_cache_speed
3. numeric_verifier_and_privacy_boundary
4. governed_tools_and_analytical_memory
5. master_analyst_narration_and_gate_explain
6. master_scientist_holdout_and_narration
7. idle_unload_and_heavy_lane_exclusion
8. clean_settlement_zero_survivors
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import subprocess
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


def sample_ram() -> dict[str, Any]:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = k32.GlobalMemoryStatusEx
    fn.argtypes = [ctypes.POINTER(_MEMORYSTATUSEX)]
    fn.restype = ctypes.c_int
    s = _MEMORYSTATUSEX()
    s.dwLength = ctypes.sizeof(s)
    fn(ctypes.byref(s))
    return {
        "total_gib": round(s.ullTotalPhys / (1024 ** 3), 3),
        "available_gib": round(s.ullAvailPhys / (1024 ** 3), 3),
        "memory_load_pct": int(s.dwMemoryLoad),
    }


def studio_profile_snapshot() -> dict[str, Any]:
    profile = Path(os.environ.get("LOCALAPPDATA", "")) / "com.pilotodin.studio"
    exists = profile.exists()
    count = len(list(profile.iterdir())) if exists else 0
    return {"exists": exists, "top_level_count": count}


def lingering_owned_procs() -> int:
    cmd = (
        "Get-Process | Where-Object { $_.ProcessName -match 'pilotodin|llama-server' } "
        "| Measure-Object | Select-Object -ExpandProperty Count"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True)
    try:
        return int((res.stdout or "0").strip() or "0")
    except ValueError:
        return 0


def wait_settled(master_workflows: Any, run_id: str, timeout: float = 30.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = master_workflows.get_run(run_id)
        if r and not r["worker_alive"] and r["status"] not in ("queued", "running"):
            return r
        time.sleep(0.05)
    return master_workflows.get_run(run_id)


def make_cls_csv(rows: int = 80) -> bytes:
    lines = ["Region,F1,F2,F3,Outcome"]
    for i in range(rows):
        reg = ["North", "South", "East", "West"][i % 4]
        f1 = round((i * 1.7) % 100, 2)
        f2 = round((i * 3.1) % 50, 2)
        f3 = round(((i % 13) - 6) * 1.5, 2)
        outcome = "Y" if f1 + f2 + (12 if reg in ("North", "East") else -10) > 75 else "N"
        lines.append(f"{reg},{f1},{f2},{f3},{outcome}")
    return ("\n".join(lines) + "\n").encode("utf-8")


DIRTY_CSV = (
    b"Region,Segment,Revenue,Units\n"
    b"North ,SECRET_VAL_1,120,3\nNorth,retail,150,4\nSouth,Retail,,5\nSouth,Retail,180,4\n"
    b"East,Online,220,6\nEast,Online,210,5\nWest,Online,190,4\nWest,Online,200,5\n"
    b"North,Retail,140,3\nSouth,Online,175,4\nEast,Retail,230,6\nWest,Retail,195,5\n"
    b"North,Retail,135,3\nSouth,Online,185,4\nEast,Online,215,5\nWest,Online,205,5\n"
)
ID_CSV = b"customer_id,constant_col,notes\nC001,same,a\nC002,same,b\nC003,same,c\nC004,same,d\n"


def main() -> int:
    studio_before = studio_profile_snapshot()
    ram_before = sample_ram()
    tmp_home = Path(tempfile.mkdtemp(prefix="pilotodin-p7-phys-"))
    gates: dict[str, bool] = {}
    details: dict[str, Any] = {"ram_before": ram_before, "studio_before": studio_before}

    try:
        os.environ["PILOTODIN_HOME"] = str(tmp_home)
        os.environ["PILOTODIN_ADAPTIVE_ADMISSION"] = "1"
        from backend import (
            ai_cache,
            ai_memory,
            ai_orchestrator,
            ai_provider,
            ai_tools,
            autonomy,
            heavy_lane,
            investigations,
            main as app_main,
            master_workflows,
            network_policy,
            quality,
            reports,
            resource_policy,
            storage,
        )
        from tests.fixture_http import fixture_client

        (tmp_home / "datasets").mkdir(parents=True, exist_ok=True)
        (tmp_home / "models").mkdir(parents=True, exist_ok=True)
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

        # Gate 1: Physical 8 GB telemetry & Adaptive envelope.
        ps = resource_policy.status()
        gates["physical_8gb_adaptive_envelope"] = (
            6.0 <= ram_before["total_gib"] <= 9.0
            and ps["adaptive_local_inference_min_free_gib"] == 1.25
            and ps["adaptive_training_min_free_gib"] == 0.65
            and ps["loaded_inference_min_free_gib"] == 0.50
        )

        saved_respond = ai_provider.respond
        saved_local_only = network_policy.local_only
        saved_narrator = ai_orchestrator._generate_local_narration
        try:
            with fixture_client(app_main.app) as client:
                p1 = client.post("/api/projects", files={"file": ("dirty.csv", DIRTY_CSV, "text/csv")}).json()["id"]
                p_other = client.post("/api/projects", files={"file": ("other.csv", DIRTY_CSV, "text/csv")}).json()["id"]
                orig_sha = hashlib.sha256(Path(storage.get_project(p1)["dataset_path"]).read_bytes()).hexdigest()
                working = quality.current_data_with_findings(p1)

                # Gate 2: Tier 0 routing + evidence cache hit (< 15 ms) + version invalidation.
                t0_res = ai_orchestrator.run_insight(
                    project_id=p1,
                    task="assistant",
                    question="What is the mean of Revenue?",
                    working_data=working,
                    selected_provider="auto",
                )
                t0_repeat = ai_orchestrator.run_insight(
                    project_id=p1,
                    task="assistant",
                    question="What is the mean of Revenue?",
                    working_data=working,
                    selected_provider="auto",
                )
                t_start = time.perf_counter()
                probe_sha = ai_cache.canonical_sha256({"phys": 1})
                ai_cache.put(
                    project_id=p1,
                    dataset_version=0,
                    context_sha256=probe_sha,
                    task="overview",
                    model_id="local:ollama:qwen3:1.7b",
                    payload={"answer": "ok", "source": "local_llm", "fallback": False},
                    source="local_llm",
                )
                t_hit_start = time.perf_counter()
                hit = ai_cache.get(
                    project_id=p1,
                    dataset_version=0,
                    context_sha256=probe_sha,
                    task="overview",
                    model_id="local:ollama:qwen3:1.7b",
                )
                hit_ms = (time.perf_counter() - t_hit_start) * 1000.0
                miss_v1 = ai_cache.get(
                    project_id=p1,
                    dataset_version=1,
                    context_sha256=probe_sha,
                    task="overview",
                    model_id="local:ollama:qwen3:1.7b",
                )
                gates["tier0_routing_and_evidence_cache_speed"] = (
                    t0_res["tier"] == 0
                    and t0_res["fallback"] is False
                    and t0_repeat["cache_hit"] is True
                    and hit is not None
                    and hit_ms < 15.0
                    and miss_v1 is None
                )
                details["cache_hit_ms"] = round(hit_ms, 3)

                # Gate 3: Verifier catches hallucinated LLM text + zero raw rows + local-only cloud 403.
                seen_ctx: list[str] = []

                def _fake_halluc(ctx, *a, **kw):
                    seen_ctx.append(json.dumps(ctx))
                    return {
                        "answer": "Revenue jumped 99.4% across 5000 rows.",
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

                ai_provider.respond = _fake_halluc
                v_res = ai_orchestrator.run_insight(
                    project_id=p1,
                    task="overview",
                    question="Summarize Revenue",
                    working_data=working,
                    selected_provider="auto",
                )
                network_policy.local_only = lambda: True
                cloud_403 = client.post(
                    f"/api/projects/{p1}/ai/insight",
                    json={"context": "overview", "question": "Test", "selected_provider": "gemini", "cloud_intent": True},
                ).status_code
                network_policy.local_only = saved_local_only
                ai_provider.respond = saved_respond
                gates["numeric_verifier_and_privacy_boundary"] = (
                    v_res["verification_rejected_llm"] is True
                    and v_res["source"] == "local_computed_rules"
                    and len(seen_ctx) == 1
                    and "SECRET_VAL_1" not in seen_ctx[0]
                    and cloud_403 == 403
                )

                # Gate 4: Governed tools (9/9) + write/injection refusal (403) + memory isolation.
                tool_calls = [
                    ("overview", {}),
                    ("compare", {"x": "Region", "y": "Revenue"}),
                    ("missingness", {"column": "Revenue"}),
                    ("distribution", {"column": "Revenue"}),
                    ("correlation", {"method": "pearson"}),
                    ("grouped_rate", {"measure": "Segment", "group_by": "Region", "label": "Online", "denominator": "labelled"}),
                    ("sentinel_review", {"measure": "Units", "group_by": "Region", "token": 5, "label": "North"}),
                    ("prediction_timing_review", {"target": "Revenue"}),
                    ("recommended_charts", {"limit": 3}),
                ]
                tools_ok = sum(
                    1 for n, p in tool_calls if ai_tools.execute_tool(p1, n, p, expected_version=0)["read_only"] is True
                )
                blocked_403 = 0
                for bn, bp in (("drop_table", {}), ("missingness", {"column": "Revenue; DROP TABLE projects"})):
                    try:
                        ai_tools.execute_tool(p1, bn, bp)
                    except ai_tools.GovernedToolError as exc:
                        if exc.status == 403:
                            blocked_403 += 1
                ai_memory.record_note(p1, 0, "user_preference", "Revenue", "Check median first.")
                mem_p1 = ai_memory.build_digest(p1, 0)
                mem_p2 = ai_memory.build_digest(p_other, 0)
                mem_v1 = ai_memory.build_digest(p1, 1)
                post_tools_sha = hashlib.sha256(Path(storage.get_project(p1)["dataset_path"]).read_bytes()).hexdigest()
                gates["governed_tools_and_analytical_memory"] = (
                    tools_ok == 9
                    and blocked_403 == 2
                    and post_tools_sha == orig_sha
                    and len(mem_p1["notes"]) == 1
                    and len(mem_p2["notes"]) == 0
                    and len(mem_v1["notes"]) == 0
                )

                # Gate 5: Master Analyst explain-gate (cached) + grounded narration + immutable source.
                ai_orchestrator._generate_local_narration = lambda s, u, c: (
                    "Working dataset v1 paused or completed with verified evidence attached."
                )
                r1 = client.post(f"/api/projects/{p1}/master/start", json={"mode": "master_analyst"}).json()
                paused1 = wait_settled(master_workflows, r1["id"])
                ge1 = client.post(f"/api/master/runs/{r1['id']}/explain-gate").json()
                ge2 = client.post(f"/api/master/runs/{r1['id']}/explain-gate").json()
                client.post(f"/api/master/runs/{r1['id']}/respond", json={"action": "apply_proposals", "apply_safe_fixes": True})
                done1 = wait_settled(master_workflows, r1["id"])
                post_sha = hashlib.sha256(Path(storage.get_project(p1)["dataset_path"]).read_bytes()).hexdigest()
                gates["master_analyst_narration_and_gate_explain"] = (
                    paused1["status"] == "waiting_for_approval"
                    and ge1.get("verified") is True
                    and ge2.get("cache_hit") is True
                    and done1["status"] == "completed"
                    and bool(done1["report_id"])
                    and post_sha == orig_sha
                )
                details["ram_mid_analyst"] = sample_ram()

                # Gate 6: Master Scientist external /select 409 block + explain-gate + holdout lock + abstention.
                p2 = client.post("/api/projects", files={"file": ("sup.csv", make_cls_csv(80), "text/csv")}).json()["id"]
                r2 = client.post(f"/api/projects/{p2}/master/start", json={"mode": "master_scientist"}).json()
                wait_settled(master_workflows, r2["id"])
                client.post(
                    f"/api/master/runs/{r2['id']}/respond",
                    json={"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
                )
                mg = wait_settled(master_workflows, r2["id"])
                eid = mg["experiment_id"]
                winner = mg["pending_gate"]["recommended_model"]
                ext_409 = client.post(f"/api/experiments/{eid}/select", json={"model_key": winner}).status_code
                ge_m = client.post(f"/api/master/runs/{r2['id']}/explain-gate").json()
                client.post(f"/api/master/runs/{r2['id']}/respond", json={"action": "confirm_holdout", "model_key": winner})
                done2 = wait_settled(master_workflows, r2["id"])

                p3 = client.post("/api/projects", files={"file": ("id.csv", ID_CSV, "text/csv")}).json()["id"]
                r3 = client.post(f"/api/projects/{p3}/master/start", json={"mode": "master_scientist"}).json()
                wait_settled(master_workflows, r3["id"])
                ab = client.post(f"/api/master/runs/{r3['id']}/respond", json={"action": "abstain"}).json()
                gates["master_scientist_holdout_and_narration"] = (
                    ext_409 == 409
                    and ge_m.get("verified") is True
                    and done2["status"] == "completed"
                    and done2["result"]["holdout_evaluated"] is True
                    and ab["status"] == "completed"
                    and ab["result"]["abstained"] is True
                    and ab["experiment_id"] is None
                )
                details["ram_mid_scientist"] = sample_ram()

                # Gate 7: Idle unload + heavy lane mutual exclusion.
                unloaded = {"n": 0}
                ai_orchestrator.configure_idle_unload(
                    timeout_seconds=0.08,
                    unload_hook=lambda: unloaded.__setitem__("n", unloaded["n"] + 1),
                )
                ai_orchestrator._IDLE_UNLOAD.mark_used()
                time.sleep(0.25)
                st_idle = ai_orchestrator.idle_unload_status()
                lease, _ = heavy_lane.try_acquire("master_analyst", resource_id="p7_witness_hold", project_id=p1)
                assert lease is not None
                try:
                    busy_503 = client.post(f"/api/projects/{p1}/master/start", json={"mode": "master_analyst"}).status_code
                finally:
                    heavy_lane.release(lease)
                gates["idle_unload_and_heavy_lane_exclusion"] = (
                    st_idle["loaded"] is False
                    and st_idle["timer_active"] is False
                    and unloaded["n"] >= 1
                    and busy_503 == 503
                )
        finally:
            ai_provider.respond = saved_respond
            network_policy.local_only = saved_local_only
            ai_orchestrator._generate_local_narration = saved_narrator
            ai_orchestrator.reset_for_tests()
            heavy_lane.reset_for_tests()
            master_workflows.reset_for_tests()
    finally:
        shutil.rmtree(tmp_home, ignore_errors=True)

    studio_after = studio_profile_snapshot()
    lingering = lingering_owned_procs()
    ram_after = sample_ram()
    gates["clean_settlement_zero_survivors"] = lingering == 0 and studio_before == studio_after
    details.update({"ram_after": ram_after, "studio_after": studio_after, "lingering_procs": lingering})

    out_dir = REPO_ROOT / ".pilotodin-local" / "p7-physical-20261231"
    out_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = out_dir / "p7-physical-receipt.json"
    receipt = {
        "scope": "P7_4B_PHYSICAL_8GB_WINDOWS_WITNESS",
        "ok": all(gates.values()),
        "evidence_class": "SIMULATED_LLM_PHYSICAL_HOST",
        "gates_passed": sum(1 for v in gates.values() if v),
        "gates_total": len(gates),
        "gates": gates,
        "details": details,
    }
    raw = (json.dumps(receipt, indent=2) + "\n").encode("utf-8")
    receipt_path.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()
    print(f"RECEIPT_PATH={receipt_path}")
    print(f"RECEIPT_SHA256={sha}")
    print(json.dumps({"ok": receipt["ok"], "gates_passed": receipt["gates_passed"], "gates_total": receipt["gates_total"], "gates": gates}))
    return 0 if receipt["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
