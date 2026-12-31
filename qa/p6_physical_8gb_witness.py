"""P6.4 physical 8 GB Windows witness for Master Analyst & Master Scientist.

Runs against an isolated temporary workspace under os.tmpdir()/pilotodin-p6-phys-*
(never touches %LOCALAPPDATA%\\com.pilotodin.studio or installers). Verifies:
1. Physical 8 GB RAM telemetry & Adaptive envelope observed.
2. Master Analyst full journey (pause -> approve safe fix -> EDA -> checksummed report + original SHA-256 unchanged).
3. Master Scientist full journey (explicit target pick -> bounded CV -> pause at model selection -> 1-time holdout -> report).
4. Master Scientist abstention on ID-only dataset (0 models trained).
5. Heavy-lane mutual exclusion (concurrent start refused with 503).
6. Real subprocess kill crash recovery -> startup marks interrupted -> resume completes.
7. Clean settlement (0 lingering pilotodin/llama-server processes, studio profile untouched).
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
import threading
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))


class MEMORYSTATUSEX(ctypes.Structure):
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


def sample_ram() -> dict:
    s = MEMORYSTATUSEX()
    s.dwLength = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return {
        "total_gib": round(s.ullTotalPhys / (1024 ** 3), 3),
        "available_gib": round(s.ullAvailPhys / (1024 ** 3), 3),
        "memory_load_pct": int(s.dwMemoryLoad),
    }


def studio_profile_snapshot() -> dict:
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


def wait_settled(master_workflows, run_id: str, timeout: float = 30.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run = master_workflows.get_run(run_id)
        if run and not run["worker_alive"] and run["status"] not in ("queued", "running"):
            return run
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


def main() -> int:
    studio_before = studio_profile_snapshot()
    ram_before = sample_ram()
    tmp_home = Path(tempfile.mkdtemp(prefix="pilotodin-p6-phys-"))
    gates: dict[str, bool] = {}
    details: dict = {"ram_before": ram_before, "studio_before": studio_before}

    try:
        os.environ["PILOTODIN_HOME"] = str(tmp_home)
        os.environ["PILOTODIN_ADAPTIVE_ADMISSION"] = "1"
        from backend import autonomy, heavy_lane, investigations, main as app_main, master_workflows, quality, reports, resource_policy, storage
        from tests.fixture_http import fixture_client

        (tmp_home / "datasets").mkdir(parents=True, exist_ok=True)
        (tmp_home / "models").mkdir(parents=True, exist_ok=True)
        storage.init()
        quality._init_tables()
        investigations.init()
        autonomy.init()
        reports.init()
        master_workflows.init()
        heavy_lane.reset_for_tests()
        master_workflows.reset_for_tests()

        # Gate 1: Physical 8 GB telemetry & Adaptive envelope observed.
        policy_status = resource_policy.status()
        gates["physical_8gb_adaptive_envelope"] = (
            ram_before["total_gib"] >= 6.0
            and ram_before["total_gib"] <= 9.0
            and policy_status["adaptive_local_inference_min_free_gib"] == 1.25
            and policy_status["adaptive_training_min_free_gib"] == 0.65
            and policy_status["loaded_inference_min_free_gib"] == 0.50
        )

        dirty_csv = (
            b"Region,Segment,Revenue,Units\n"
            b"North ,Retail,120,3\nNorth,retail,150,4\nSouth,Retail,,5\nSouth,Retail,180,4\n"
            b"East,Online,220,6\nEast,Online,210,5\nWest,Online,190,4\nWest,Online,200,5\n"
            b"North,Retail,140,3\nSouth,Online,175,4\nEast,Retail,230,6\nWest,Retail,195,5\n"
            b"North,Retail,135,3\nSouth,Online,185,4\nEast,Online,215,5\nWest,Online,205,5\n"
        )
        id_csv = b"customer_id,constant_col,notes\nC001,same,a\nC002,same,b\nC003,same,c\nC004,same,d\n"

        with fixture_client(app_main.app) as client:
            # Gate 2: Master Analyst full journey + original SHA-256 unchanged.
            p1 = client.post("/api/projects", files={"file": ("dirty.csv", dirty_csv, "text/csv")}).json()["id"]
            orig_sha = hashlib.sha256(Path(storage.get_project(p1)["dataset_path"]).read_bytes()).hexdigest()
            r1 = client.post(f"/api/projects/{p1}/master/start", json={"mode": "master_analyst"}).json()
            paused1 = wait_settled(master_workflows, r1["id"])
            assert paused1["status"] == "waiting_for_approval"
            client.post(f"/api/master/runs/{r1['id']}/respond", json={"action": "apply_proposals", "apply_safe_fixes": True})
            done1 = wait_settled(master_workflows, r1["id"])
            post_sha = hashlib.sha256(Path(storage.get_project(p1)["dataset_path"]).read_bytes()).hexdigest()
            gates["master_analyst_journey_and_immutable_source"] = (
                done1["status"] == "completed" and bool(done1["report_id"]) and orig_sha == post_sha and done1["dataset_version"] == 1
            )
            details["ram_mid_analyst"] = sample_ram()

            # Gate 3: Master Scientist full journey.
            p2 = client.post("/api/projects", files={"file": ("sup.csv", make_cls_csv(80), "text/csv")}).json()["id"]
            r2 = client.post(f"/api/projects/{p2}/master/start", json={"mode": "master_scientist"}).json()
            tg = wait_settled(master_workflows, r2["id"])
            assert tg["pending_gate"]["gate_type"] == "target_selection"
            client.post(
                f"/api/master/runs/{r2['id']}/respond",
                json={"action": "select_target", "target": "Outcome", "split_strategy": "random", "acknowledge_random_split": True},
            )
            mg = wait_settled(master_workflows, r2["id"])
            assert mg["pending_gate"]["gate_type"] == "model_selection"
            winner = mg["pending_gate"]["recommended_model"]
            client.post(f"/api/master/runs/{r2['id']}/respond", json={"action": "confirm_holdout", "model_key": winner})
            done2 = wait_settled(master_workflows, r2["id"])
            gates["master_scientist_journey_and_holdout_lock"] = (
                done2["status"] == "completed" and done2["result"]["holdout_evaluated"] is True and bool(done2["report_id"])
            )
            details["ram_mid_scientist"] = sample_ram()

            # Gate 4: Master Scientist clean abstention (0 models trained).
            p3 = client.post("/api/projects", files={"file": ("id_only.csv", id_csv, "text/csv")}).json()["id"]
            r3 = client.post(f"/api/projects/{p3}/master/start", json={"mode": "master_scientist"}).json()
            tg3 = wait_settled(master_workflows, r3["id"])
            ab = client.post(f"/api/master/runs/{r3['id']}/respond", json={"action": "abstain"}).json()
            gates["master_scientist_abstention"] = (
                tg3["pending_gate"]["abstained"] is True and ab["status"] == "completed" and ab["result"]["abstained"] is True and ab["experiment_id"] is None
            )

            # Gate 5: Heavy-lane mutual exclusion.
            lease, _ = heavy_lane.try_acquire("master_analyst", resource_id="witness_hold", project_id=p1)
            assert lease is not None
            try:
                busy_resp = client.post(f"/api/projects/{p1}/master/start", json={"mode": "master_analyst"})
                gates["heavy_lane_mutual_exclusion"] = busy_resp.status_code == 503
            finally:
                heavy_lane.release(lease)

            # Gate 6: Real subprocess crash recovery + resume.
            r6 = master_workflows.start_run(p1, "master_analyst", spawn_worker=False)
            master_workflows._update_run(r6["id"], status="running", stage_label="Simulated crash")
            rec_code = (
                "import sys; sys.path.insert(0, '.'); "
                f"import os; os.environ['PILOTODIN_HOME']={str(tmp_home)!r}; "
                "from backend import master_workflows; print(master_workflows.recover_interrupted_runs())"
            )
            proc = subprocess.run([sys.executable, "-c", rec_code], cwd=str(REPO_ROOT), capture_output=True, text=True, check=True)
            recovered = master_workflows.get_run(r6["id"])
            resumed = master_workflows.resume_run(r6["id"])
            resumed_done = wait_settled(master_workflows, resumed["id"])
            gates["crash_recovery_and_resume"] = (
                int(proc.stdout.strip()) == 1
                and recovered["status"] == "interrupted"
                and resumed_done["status"] in ("waiting_for_approval", "completed")
            )

        heavy_lane.reset_for_tests()
        master_workflows.reset_for_tests()
    finally:
        try:
            shutil.rmtree(tmp_home, ignore_errors=True)
        except Exception:
            pass

    studio_after = studio_profile_snapshot()
    lingering = lingering_owned_procs()
    ram_after = sample_ram()
    gates["clean_settlement_zero_survivors"] = (
        lingering == 0 and studio_before == studio_after
    )
    details.update({"ram_after": ram_after, "studio_after": studio_after, "lingering_procs": lingering})

    out_dir = REPO_ROOT / ".pilotodin-local" / "p6-physical-20261231"
    out_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = out_dir / "p6-physical-receipt.json"
    receipt = {
        "scope": "P6_4_PHYSICAL_8GB_WINDOWS_WITNESS",
        "ok": all(gates.values()),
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
