"""PilotODIN Final Functional Acceptance — Integrated 4-Workflow Real-HTTP Harness.

Executes real end-to-end application workflows (NOT mocked demonstrations) inside
an isolated temporary PILOTODIN_HOME using real FastAPI HTTP routes, SQLite,
pandas, scikit-learn, HTML/PDF report exports, shared heavy_lane arbitration,
ai_verifier v4-strict-qualitative fallbacks, and real OS subprocess hard-kill
recovery for both Master Analyst and Master Scientist.

Also writes the 4 representative CSV datasets to:
  .pilotodin-local/owner-critique-datasets/
so the owner can upload and test the exact same workflows in the live desktop UI.

Evidence class: REAL_HTTP_FUNCTIONAL_ACCEPTANCE
Never touches %LOCALAPPDATA%\\com.pilotodin.studio or .pilotodin-dev-data.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


OUT_DIR = REPO_ROOT / ".pilotodin-local" / "final-functional-acceptance-20270101"
DATASETS_DIR = REPO_ROOT / ".pilotodin-local" / "owner-critique-datasets"


def _studio_profile_state() -> dict[str, Any]:
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "com.pilotodin.studio"
    if not base.exists():
        return {"exists": False, "top_level_count": 0}
    return {"exists": True, "top_level_count": sum(1 for _ in base.iterdir())}


def _build_datasets() -> dict[str, bytes]:
    rng = random.Random(20270101)

    # 1. Data Analyst (~80 rows, whitespace, missing values, exact dup, skewed Revenue, formula cell)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["OrderID", "OrderDate", "Region", "Category", "Units", "Revenue", "Discount", "Note"])
    regions = ["North", "South", "East", "West"]
    cats = ["Software", "Hardware", "Services", "Support"]
    rows_a = []
    start_d = date(2026, 1, 1)
    for i in range(78):
        reg = regions[i % 4]
        if i % 7 == 0:
            reg = f"  {reg}  "  # leading/trailing whitespace for trim_whitespace
        cat = cats[(i // 2) % 4]
        units = 1 + (i % 12)
        rev = round(units * (45.0 + (i % 9) * 15.0) + (850.0 if i in (10, 42) else 0.0), 2)
        disc = "" if i in (5, 19, 33, 51) else str(round((i % 5) * 2.5, 1))
        note = "=SUM(A1)" if i == 0 else f"Standard order {i + 1}"
        row = [f"ORD-{1000 + i}", (start_d + timedelta(days=i * 3)).isoformat(), reg, cat, str(units), f"{rev:.2f}", disc, note]
        rows_a.append(row)
    rows_a.append(list(rows_a[2]))  # exact duplicate row
    rows_a.append(list(rows_a[6]))  # second exact duplicate row
    for r in rows_a:
        w.writerow(r)
    analyst_csv = buf.getvalue().encode("utf-8")

    # 2. Data Scientist (~150 rows, learnable Churn signal + ID col + minor missingness)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["CustomerID", "SignupDate", "Region", "PlanTier", "TenureMonths", "MonthlyCharges", "SupportTickets", "Churned"])
    tiers = ["Starter", "Growth", "Enterprise"]
    for i in range(150):
        reg = regions[i % 4]
        tier = tiers[i % 3]
        tenure = 1 + rng.randint(0, 47)
        charges = round(29.0 + (0 if tier == "Starter" else (45.0 if tier == "Growth" else 110.0)) + rng.uniform(-5, 25), 2)
        tickets = rng.randint(0, 7)
        # Clear learnable churn propensity
        score = (tickets * 1.35) + (charges / 40.0) - (tenure / 10.0) + (0.6 if reg == "West" else -0.3)
        churned = "Yes" if score > 3.2 else "No"
        charges_s = "" if i in (12, 67, 121) else f"{charges:.2f}"
        w.writerow([
            f"CUST-{2000 + i}",
            (date(2024, 1, 1) + timedelta(days=i * 4)).isoformat(),
            reg,
            tier,
            str(tenure),
            charges_s,
            str(tickets),
            churned,
        ])
    scientist_csv = buf.getvalue().encode("utf-8")

    # 3. Master Analyst (~90 rows, whitespace + missingness + skewed amounts + segments)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["Region", "Segment", "Channel", "Amount", "Units", "Satisfaction"])
    segs = ["Retail", "SMB", "MidMarket"]
    chans = ["Web", "Partner", "Direct"]
    for i in range(90):
        reg = regions[i % 4]
        if i % 9 == 0:
            reg = f" {reg} "
        seg = segs[i % 3]
        chan = chans[(i // 3) % 3]
        units = 1 + (i % 10)
        amt = round(units * 55.0 + (900.0 if i in (15, 60) else rng.uniform(0, 40)), 2)
        sat = "" if i in (4, 22, 48, 71) else str(round(3.0 + (i % 5) * 0.45, 2))
        w.writerow([reg, seg, chan, f"{amt:.2f}", str(units), sat])
    master_analyst_csv = buf.getvalue().encode("utf-8")

    # 4. Master Scientist (~140 rows, explicit Approved target + whitespace + ID + learnable signal)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["ApplicationID", "Region", "Income", "DebtRatio", "CreditScore", "LoanAmount", "Approved"])
    for i in range(140):
        reg = regions[i % 4]
        if i % 10 == 0:
            reg = f" {reg} "
        income = round(32000 + rng.randint(0, 95000), 2)
        debt_ratio = round(rng.uniform(0.08, 0.72), 3)
        credit_score = rng.randint(520, 820)
        loan_amt = round(rng.randint(5000, 45000), 2)
        signal = (credit_score - 640) / 55.0 + (income / 45000.0) - (debt_ratio * 3.8) - (loan_amt / 35000.0)
        approved = "Yes" if signal > 0.35 else "No"
        w.writerow([
            f"APP-{3000 + i}",
            reg,
            f"{income:.2f}",
            f"{debt_ratio:.3f}",
            str(credit_score),
            f"{loan_amt:.2f}",
            approved,
        ])
    master_scientist_csv = buf.getvalue().encode("utf-8")

    return {
        "01_retail_sales_analyst.csv": analyst_csv,
        "02_customer_churn_scientist.csv": scientist_csv,
        "03_operations_master_analyst.csv": master_analyst_csv,
        "04_credit_approval_master_scientist.csv": master_scientist_csv,
    }


def _wait_experiment(client: Any, eid: str, timeout: float = 45.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = client.get(f"/api/experiments/{eid}")
        assert r.status_code == 200, r.text
        data = r.json()
        if data["status"] in ("completed", "failed", "cancelled", "timed_out"):
            return data
        time.sleep(0.1)
    raise TimeoutError(f"Experiment {eid} did not finish within {timeout}s")


def _wait_master(master_workflows: Any, run_id: str, timeout: float = 45.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run = master_workflows.get_run(run_id)
        if run and not run["worker_alive"] and run["status"] not in ("queued", "running"):
            return run
        time.sleep(0.1)
    return master_workflows.get_run(run_id)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _wait_for_marker(proc: subprocess.Popen, marker: Path, timeout: float = 35.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if marker.exists():
            return
        if proc.poll() is not None:
            out, err = proc.communicate(timeout=2)
            raise AssertionError(f"Child exited early rc={proc.returncode}\nSTDOUT:\n{out}\nSTDERR:\n{err}")
        time.sleep(0.05)
    raise TimeoutError(f"Timed out waiting for marker {marker}")


def _run_subprocess_hard_kill_recovery(home: Path, mode: str, pid: str, target: str | None = None) -> dict[str, Any]:
    """Hard-kill a real OS subprocess mid-workflow and verify duplicate-free cold recovery."""
    marker = home / f"kill-marker-{mode}.txt"
    run_id_file = home / f"run-id-{mode}.txt"

    if mode == "master_analyst":
        child_code = f"""
        import time
        from pathlib import Path
        from backend import storage, quality, investigations, autonomy, reports, master_workflows, heavy_lane
        storage.init(); quality._init_tables(); investigations.init(); autonomy.init(); reports.init(); master_workflows.init()
        run = master_workflows.start_run({pid!r}, "master_analyst", objective="Hard-kill acceptance test", auto_apply_safe_whitespace=False)
        Path({str(run_id_file)!r}).write_text(run["id"], encoding="utf-8")
        # Wait until quality audit or first artifact checkpoint is persisted, then pause for hard kill.
        orig = master_workflows._record_step_once
        def hook(rid, step_key, *args, **kwargs):
            res = orig(rid, step_key, *args, **kwargs)
            if step_key == "capture_quality_audit":
                Path({str(marker)!r}).write_text(step_key, encoding="utf-8")
                time.sleep(30.0)
            return res
        master_workflows._record_step_once = hook
        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            r = master_workflows.get_run(run["id"])
            if r and r["status"] == "waiting_for_approval" and not r["worker_alive"]:
                master_workflows.respond_gate(run["id"], {{"action": "continue_unchanged"}})
                break
            time.sleep(0.05)
        time.sleep(35.0)
        """
    else:
        child_code = f"""
        import time
        from pathlib import Path
        from backend import storage, quality, investigations, autonomy, reports, master_workflows, heavy_lane
        storage.init(); quality._init_tables(); investigations.init(); autonomy.init(); reports.init(); master_workflows.init()
        run = master_workflows.start_run({pid!r}, "master_scientist", objective="Hard-kill scientist acceptance", auto_apply_safe_whitespace=False)
        Path({str(run_id_file)!r}).write_text(run["id"], encoding="utf-8")
        orig = master_workflows._record_step_once
        def hook(rid, step_key, *args, **kwargs):
            res = orig(rid, step_key, *args, **kwargs)
            if step_key == "holdout_evaluation_and_report":
                Path({str(marker)!r}).write_text(step_key, encoding="utf-8")
                time.sleep(30.0)
            return res
        master_workflows._record_step_once = hook
        deadline = time.monotonic() + 45.0
        while time.monotonic() < deadline:
            r = master_workflows.get_run(run["id"])
            if r and r["status"] == "waiting_for_approval" and not r["worker_alive"]:
                gt = r["pending_gate"]["gate_type"]
                if gt == "cleaning_approval":
                    master_workflows.respond_gate(run["id"], {{"action": "continue_unchanged"}})
                elif gt == "target_selection":
                    master_workflows.respond_gate(run["id"], {{"action": "select_target", "target": {target!r}}})
                elif gt == "preflight_plan":
                    master_workflows.respond_gate(run["id"], {{"action": "confirm_preflight", "split_strategy": "random", "acknowledge_random_split": True, "excluded_features": ["ApplicationID"]}})
                elif gt == "model_selection":
                    ready = [m["key"] for m in r["pending_gate"]["models"] if m["status"] == "ready"]
                    master_workflows.respond_gate(run["id"], {{"action": "confirm_holdout", "model_key": ready[0]}})
                    break
            time.sleep(0.08)
        time.sleep(35.0)
        """

    env = {**os.environ, "PILOTODIN_HOME": str(home), "PYTHONPATH": str(REPO_ROOT)}
    proc = subprocess.Popen(
        [sys.executable, "-c", textwrap.dedent(child_code)],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        _wait_for_marker(proc, marker, timeout=45.0)
        proc.kill()
        rc = proc.wait(timeout=5)
        assert rc != 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    run_id = run_id_file.read_text(encoding="utf-8").strip()

    # Cold process recovery & resume
    recover_code = f"""
    import json, time
    from backend import storage, quality, investigations, autonomy, reports, master_workflows, heavy_lane
    storage.init(); quality._init_tables(); investigations.init(); autonomy.init(); reports.init(); master_workflows.init()
    heavy_lane.reset_for_tests(); master_workflows.reset_for_tests()
    before = master_workflows.get_run({run_id!r})
    resumed = master_workflows.resume_run({run_id!r})
    deadline = time.monotonic() + 40.0
    while time.monotonic() < deadline:
        cur = master_workflows.get_run({run_id!r})
        if cur and not cur["worker_alive"] and cur["status"] not in ("queued", "running"):
            break
        time.sleep(0.08)
    cur = master_workflows.get_run({run_id!r})
    reps = [r for r in reports.listing({pid!r}) if cur.get("report_id") and r["id"] == cur["report_id"]]
    step_keys = [s["step_key"] for s in (cur.get("steps") or [])]
    print(json.dumps({{
        "run_id": {run_id!r},
        "status_before_resume": before["status"] if before else None,
        "status_after_resume": cur["status"],
        "report_id": cur.get("report_id"),
        "matching_reports": len(reps),
        "total_reports_for_project": len(reports.listing({pid!r})),
        "holdout_step_count": step_keys.count("holdout_evaluation_and_report"),
        "heavy_lane_busy": heavy_lane.status()["busy"],
    }}))
    """
    rec = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(recover_code)],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert rec.returncode == 0, f"Recovery failed:\nSTDOUT:\n{rec.stdout}\nSTDERR:\n{rec.stderr}"
    payload = json.loads(rec.stdout.strip().splitlines()[-1])
    assert payload["status_after_resume"] == "completed", payload
    assert payload["matching_reports"] == 1, payload
    assert payload["heavy_lane_busy"] is False, payload
    if mode == "master_scientist":
        assert payload["holdout_step_count"] == 1, payload
    return payload


def run_acceptance() -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)

    datasets = _build_datasets()
    for fname, raw in datasets.items():
        (DATASETS_DIR / fname).write_bytes(raw)

    studio_before = _studio_profile_state()
    home = Path(tempfile.mkdtemp(prefix="pilotodin-final-accept-"))
    prev_home = os.environ.get("PILOTODIN_HOME")
    os.environ["PILOTODIN_HOME"] = str(home)
    (home / "datasets").mkdir(parents=True, exist_ok=True)
    (home / "models").mkdir(parents=True, exist_ok=True)

    import pandas as pd
    from backend import (
        ai_cache,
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
        resource_policy,
        storage,
    )
    from tests.fixture_http import fixture_client

    saved_home = storage.HOME
    saved_db = storage.DB_PATH
    saved_admit = resource_policy.admit_new_work
    saved_settle = resource_policy.admit_loaded_inference_with_settle
    saved_offline = ai_provider.offline_inference_enabled
    saved_respond = ai_provider.respond
    saved_narrator = ai_orchestrator._generate_local_narration

    receipt: dict[str, Any] = {
        "evidence_class": "REAL_HTTP_FUNCTIONAL_ACCEPTANCE",
        "verifier_version": ai_verifier.VERIFIER_VERSION,
        "cache_prompt_version": ai_cache.PROMPT_VERSION,
        "ok": False,
        "workflows": {},
        "studio_profile_before": studio_before,
        "datasets_saved_to": str(DATASETS_DIR.relative_to(REPO_ROOT)),
    }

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

        resource_policy.admit_new_work = lambda *_a, **_k: {"decision": "allow", "mode": "adaptive"}
        resource_policy.admit_loaded_inference_with_settle = lambda *_a, **_k: {"decision": "allow", "mode": "adaptive"}
        ai_provider.offline_inference_enabled = lambda: True

        with fixture_client(app_main.app) as client:
            # ===============================================================
            # WORKFLOW 1: DATA ANALYST
            # ===============================================================
            raw1 = datasets["01_retail_sales_analyst.csv"]
            sha1 = _sha256_bytes(raw1)
            df1_gt = pd.read_csv(io.BytesIO(raw1))
            r_up = client.post("/api/projects", files={"file": ("01_retail_sales_analyst.csv", raw1, "text/csv")})
            assert r_up.status_code == 201, r_up.text
            p1 = r_up.json()["id"]
            prof1 = r_up.json()["profile"]
            assert prof1["rows"] == len(df1_gt) == 80
            assert prof1["columns_count"] == len(df1_gt.columns) == 8

            # Semantic business context save & reload
            sem_save = client.post(
                f"/api/projects/{p1}/semantic-business-context",
                json={
                    "expected_version": 0,
                    "domain_description": "Retail sales order transactions across four regions.",
                    "record_grain_description": "One row per customer sales order line item.",
                    "field_definitions": [{"column": "Revenue", "meaning": "Gross order revenue before regional tax adjustments."}],
                },
            )
            assert sem_save.status_code == 200, sem_save.text
            sem_get = client.get(f"/api/projects/{p1}/semantics?expected_version=0")
            assert sem_get.status_code == 200 and sem_get.json()["user_context"] is not None

            # Quality: single-use approval v0 -> v1, replay rejected, undo v2, restore v1 -> v3
            pv0 = client.post(f"/api/projects/{p1}/quality/proposals", json={"operation": "autopilot", "expected_version": 0})
            assert pv0.status_code == 200, pv0.text
            tok0 = pv0.json()
            cm0 = client.post(f"/api/projects/{p1}/quality/commit", json={"proposal_id": tok0["proposal_id"], "proposal_hash": tok0["proposal_hash"]})
            assert cm0.status_code == 200 and cm0.json()["version"] == 1, cm0.text
            # Replay must fail
            replay = client.post(f"/api/projects/{p1}/quality/commit", json={"proposal_id": tok0["proposal_id"], "proposal_hash": tok0["proposal_hash"]})
            assert replay.status_code == 409, replay.text
            # Undo v1 -> v2
            hist = client.get(f"/api/projects/{p1}/quality/history").json()
            last_action_id = hist["actions"][-1]["id"]
            pv_u = client.post(f"/api/projects/{p1}/quality/proposals", json={"operation": "undo", "expected_version": 1, "action_id": last_action_id})
            assert pv_u.status_code == 200, pv_u.text
            cm_u = client.post(f"/api/projects/{p1}/quality/commit", json={"proposal_id": pv_u.json()["proposal_id"], "proposal_hash": pv_u.json()["proposal_hash"]})
            assert cm_u.status_code == 200 and cm_u.json()["version"] == 2
            # Restore v1 -> v3
            pv_r = client.post(f"/api/projects/{p1}/quality/proposals", json={"operation": "restore", "expected_version": 2, "target_version": 1})
            assert pv_r.status_code == 200, pv_r.text
            cm_r = client.post(f"/api/projects/{p1}/quality/commit", json={"proposal_id": pv_r.json()["proposal_id"], "proposal_hash": pv_r.json()["proposal_hash"]})
            assert cm_r.status_code == 200 and cm_r.json()["version"] == 3

            # Exports at v3: CSV formula escaping + valid XLSX
            exp_csv = client.post(f"/api/projects/{p1}/quality/export", json={"version": 3, "format": "csv"})
            assert exp_csv.status_code == 200, exp_csv.text
            csv_text = exp_csv.content.decode("utf-8")
            assert "'=SUM(A1)" in csv_text, "Formula prefix was not escaped in CSV export!"
            exp_xlsx = client.post(f"/api/projects/{p1}/quality/export", json={"version": 3, "format": "xlsx"})
            assert exp_xlsx.status_code == 200 and exp_xlsx.content[:2] == b"PK", "Invalid XLSX export bytes!"

            # Explore parity & saved snapshot
            ov = client.get(f"/api/projects/{p1}/explore/overview").json()
            assert ov["rows"] == 80
            ch_bar = client.get(f"/api/projects/{p1}/explore/chart?x=Region&y=Revenue&kind=bar&aggregation=mean")
            assert ch_bar.status_code == 200
            ch_hist = client.get(f"/api/projects/{p1}/explore/chart?x=Revenue&kind=histogram")
            assert ch_hist.status_code == 200
            ch_box = client.get(f"/api/projects/{p1}/explore/chart?x=Revenue&kind=box")
            assert ch_box.status_code == 200
            ch_scat = client.get(f"/api/projects/{p1}/explore/chart?x=Units&y=Revenue&kind=scatter")
            assert ch_scat.status_code == 200
            corr_p = client.get(f"/api/projects/{p1}/explore/correlation?method=pearson")
            assert corr_p.status_code == 200
            corr_s = client.get(f"/api/projects/{p1}/explore/correlation?method=spearman")
            assert corr_s.status_code == 200

            snap = client.post(
                f"/api/projects/{p1}/explore/saved",
                json={
                    "title": "Revenue by Region v3",
                    "expected_version": 3,
                    "x": "Region",
                    "y": "Revenue",
                    "kind": "bar",
                    "aggregation": "mean",
                    "bins": 16,
                    "correlation_method": "pearson",
                    "filters": [],
                },
            )
            assert snap.status_code == 201, snap.text
            snap_id = snap.json()["id"]

            # Governed read-only tools + 403 write refusal + 409 stale version refusal
            for tname, tparams in (
                ("overview", {}),
                ("compare", {"x": "Region", "y": "Revenue"}),
                ("missingness", {"column": "Discount"}),
                ("distribution", {"column": "Revenue"}),
                ("correlation", {"method": "pearson"}),
                ("recommended_charts", {"limit": 3}),
            ):
                tres = ai_tools.execute_tool(p1, tname, tparams, expected_version=3)
                assert tres["read_only"] is True and tres["dataset_version"] == 3
            try:
                ai_tools.execute_tool(p1, "drop_column", {"column": "Note"}, expected_version=3)
                raise AssertionError("Write tool should have been refused")
            except ai_tools.GovernedToolError as exc:
                assert exc.status == 403, exc
            try:
                ai_tools.execute_tool(p1, "overview", {}, expected_version=0)
                raise AssertionError("Stale version should have raised GovernedToolError(409)")
            except ai_tools.GovernedToolError as exc:
                assert exc.status == 409, exc

            # Ask ODIN: Tier 0 exact math + v4 qualitative hallucination rejection fallback
            w1 = quality.current_data_with_findings(p1)
            expected_mean = float(df1_gt["Revenue"].mean())
            r_t0 = ai_orchestrator.run_insight(
                project_id=p1,
                task="assistant",
                question="What is the mean of Revenue?",
                working_data=w1,
                selected_provider="auto",
            )
            assert r_t0["tier"] == 0 and r_t0["verified"] is True
            assert f"{expected_mean:.2f}" in r_t0["answer"] or f"{expected_mean:,.2f}" in r_t0["answer"] or str(round(expected_mean, 1)) in r_t0["answer"], r_t0["answer"]

            ai_provider.respond = lambda *_a, **_k: {
                "answer": "Revenue is strongly correlated with Units and the dataset is completely clean and ready for production.",
                "source": "local_llm",
                "provider": "ollama",
                "model": "qwen3:1.7b",
                "fallback": False,
                "reason": None,
                "attempts": [],
                "intelligence_mode": "hybrid",
                "local_status": "ready",
            }
            r_rej = ai_orchestrator.run_insight(
                project_id=p1,
                task="overview",
                question="Give executive interpretation of this sales dataset.",
                working_data=w1,
                selected_provider="ollama",
            )
            assert r_rej["verification_rejected_llm"] is True and r_rej["fallback"] is True and r_rej["tier"] == 0

            # Deliver: quality audit + report rev1 + rev2 + HTML & PDF export
            qa1 = client.post(f"/api/projects/{p1}/report-quality", json={"expected_version": 3})
            assert qa1.status_code == 201, qa1.text
            rep1 = client.post(
                f"/api/projects/{p1}/reports",
                json={"title": "Analyst Sales Report", "narrative": "Initial verified summary of retail sales v3.", "evidence_ids": [snap_id, qa1.json()["id"]]},
            )
            assert rep1.status_code == 201, rep1.text
            rep1_id = rep1.json()["id"]
            rep1_v2 = client.post(
                f"/api/reports/{rep1_id}/revisions",
                json={"title": "Analyst Sales Report", "narrative": "Revised summary confirming v3 exports and quality audit.", "evidence_ids": [snap_id, qa1.json()["id"]]},
            )
            assert rep1_v2.status_code == 201 and rep1_v2.json()["revision"] == 2
            html1 = client.get(f"/api/reports/{rep1_id}/export/html?revision=2")
            pdf1 = client.get(f"/api/reports/{rep1_id}/export/pdf?revision=2")
            assert html1.status_code == 200 and "Analyst Sales Report" in html1.text
            assert pdf1.status_code == 200 and pdf1.content.startswith(b"%PDF-")

            orig_sha1_after = _sha256_bytes(Path(storage.get_project(p1)["dataset_path"]).read_bytes())
            assert orig_sha1_after == sha1
            receipt["workflows"]["data_analyst"] = {
                "ok": True,
                "rows": prof1["rows"],
                "quality_version_final": 3,
                "formula_escaped_csv": True,
                "xlsx_valid": True,
                "tier0_mean_matches_pandas": True,
                "v4_qualitative_rejection_fallback": True,
                "report_revisions": 2,
                "html_bytes": len(html1.content),
                "pdf_bytes": len(pdf1.content),
                "original_sha256_intact": True,
            }

            # ===============================================================
            # WORKFLOW 2: DATA SCIENTIST
            # ===============================================================
            raw2 = datasets["02_customer_churn_scientist.csv"]
            sha2 = _sha256_bytes(raw2)
            r_up2 = client.post("/api/projects", files={"file": ("02_customer_churn_scientist.csv", raw2, "text/csv")})
            assert r_up2.status_code == 201, r_up2.text
            p2 = r_up2.json()["id"]

            to2 = client.get(f"/api/projects/{p2}/target-opportunities?expected_version=0")
            assert to2.status_code == 200, to2.text
            to_data = to2.json()
            assert to_data["ranking_contract"]["automatic_target_selection"] is False
            assert to_data["suggestions"], to_data
            assert all(s["decision_utility"]["training_authorised"] is False for s in to_data["suggestions"])

            prep2 = client.get(f"/api/projects/{p2}/preparation?target=Churned")
            assert prep2.status_code == 200, prep2.text
            assert "CustomerID" in prep2.json()["high_risk_features"]

            exp_r = client.post(
                f"/api/projects/{p2}/experiments",
                json={
                    "target": "Churned",
                    "task": "classification",
                    "excluded_features": ["CustomerID", "SignupDate"],
                    "models": ["logistic_regression", "random_forest", "gradient_boosting"],
                    "split_strategy": "random",
                    "acknowledge_random_split": True,
                    "expected_quality_version": 0,
                },
            )
            assert exp_r.status_code == 202, exp_r.text
            eid2 = exp_r.json()["id"]
            exp_done = _wait_experiment(client, eid2)
            assert exp_done["status"] == "completed", exp_done
            ready_models = [m for m in exp_done["results"]["models"] if m["status"] == "ready"]
            assert len(ready_models) == 3
            best_m = max(ready_models, key=lambda m: m["cv_metric"])
            assert best_m["cv_metric"] > exp_done["results"]["baseline_cv"]

            sel2 = client.post(f"/api/experiments/{eid2}/select", json={"model_key": best_m["key"]})
            assert sel2.status_code == 200, sel2.text
            assert sel2.json()["selected_model"] == best_m["key"]
            assert sel2.json()["final_results"]["sample_count"] > 0

            pred_ok = client.post(
                f"/api/experiments/{eid2}/predict",
                json={"values": {"Region": "West", "PlanTier": "Starter", "TenureMonths": 3, "MonthlyCharges": 75.0, "SupportTickets": 6}},
            )
            assert pred_ok.status_code == 200 and pred_ok.json()["prediction"] in ("Yes", "No"), pred_ok.text
            pred_warn = client.post(
                f"/api/experiments/{eid2}/predict",
                json={"values": {"Region": "West", "PlanTier": "Starter", "TenureMonths": 999, "MonthlyCharges": 5000.0, "SupportTickets": 6}},
            )
            assert pred_warn.status_code == 200 and pred_warn.json().get("input_warnings"), pred_warn.text

            # Deliver report pinning experiment evidence
            ev_opts2 = client.get(f"/api/projects/{p2}/report-evidence").json()
            exp_ev_id = next(item["id"] for item in ev_opts2 if item["operation"] == "model_evaluation")
            rep2 = client.post(
                f"/api/projects/{p2}/reports",
                json={"title": "Churn Scientist Report", "narrative": "Cross-validated and held-out churn model evaluation.", "evidence_ids": [exp_ev_id]},
            )
            assert rep2.status_code == 201, rep2.text
            html2 = client.get(f"/api/reports/{rep2.json()['id']}/export/html")
            pdf2 = client.get(f"/api/reports/{rep2.json()['id']}/export/pdf")
            assert html2.status_code == 200 and pdf2.status_code == 200 and pdf2.content.startswith(b"%PDF-")

            # Stale evidence check after quality edit
            pv_m2 = client.post(f"/api/projects/{p2}/quality/proposals", json={"operation": "autopilot", "expected_version": 0})
            if pv_m2.status_code == 200:
                cm_m2 = client.post(f"/api/projects/{p2}/quality/commit", json={"proposal_id": pv_m2.json()["proposal_id"], "proposal_hash": pv_m2.json()["proposal_hash"]})
                assert cm_m2.status_code == 200
                stale_check = client.get(f"/api/experiments/{eid2}").json()["is_stale"]
            else:
                # Impute missing MonthlyCharges to advance version
                qsnap2 = client.get(f"/api/projects/{p2}/quality").json()
                miss_issue = next(i for i in qsnap2["issues"] if i["kind"] == "missing" and i["column"] == "MonthlyCharges")
                pv_imp = client.post(f"/api/projects/{p2}/quality/proposals", json={"operation": "impute", "expected_version": 0, "issue_id": miss_issue["id"], "column": "MonthlyCharges", "strategy": "median"})
                assert pv_imp.status_code == 200, pv_imp.text
                cm_imp = client.post(f"/api/projects/{p2}/quality/commit", json={"proposal_id": pv_imp.json()["proposal_id"], "proposal_hash": pv_imp.json()["proposal_hash"]})
                assert cm_imp.status_code == 200
                stale_check = client.get(f"/api/experiments/{eid2}").json()["is_stale"]
            assert stale_check is True

            assert _sha256_bytes(Path(storage.get_project(p2)["dataset_path"]).read_bytes()) == sha2
            receipt["workflows"]["data_scientist"] = {
                "ok": True,
                "best_model": best_m["key"],
                "best_cv_metric": round(float(best_m["cv_metric"]), 4),
                "baseline_cv": round(float(exp_done["results"]["baseline_cv"]), 4),
                "prediction_ok": pred_ok.json()["prediction"],
                "out_of_range_warned": True,
                "stale_evidence_detected": True,
                "html_bytes": len(html2.content),
                "pdf_bytes": len(pdf2.content),
                "original_sha256_intact": True,
            }

            # ===============================================================
            # WORKFLOW 3: MASTER ANALYST (+ heavy_lane + hard-kill recovery)
            # ===============================================================
            raw3 = datasets["03_operations_master_analyst.csv"]
            sha3 = _sha256_bytes(raw3)
            r_up3 = client.post("/api/projects", files={"file": ("03_operations_master_analyst.csv", raw3, "text/csv")})
            assert r_up3.status_code == 201
            p3 = r_up3.json()["id"]

            start3 = client.post(f"/api/projects/{p3}/master/start", json={"mode": "master_analyst", "objective": "Full operations analysis", "auto_apply_safe_whitespace": False})
            assert start3.status_code == 202
            run3_paused = _wait_master(master_workflows, start3.json()["id"])
            assert run3_paused["status"] == "waiting_for_approval"

            # Gate explain while heavy_lane is busy -> deterministic fallback without poisoning cache
            ai_orchestrator._generate_local_narration = lambda *_a, **_k: "Policy A1 paused at dataset v0 awaiting review before changing any rows."
            busy_l, _ = heavy_lane.try_acquire("ml_training", resource_id="accept-busy", project_id=p3)
            assert busy_l is not None
            try:
                ge_busy = client.post(f"/api/master/runs/{run3_paused['id']}/explain-gate")
                assert ge_busy.status_code == 200
                assert ge_busy.json()["source"] == "local_computed_rules"
                assert ge_busy.json()["fallback_reason"] == "heavy_lane_busy"
            finally:
                heavy_lane.release(busy_l)

            ge_ok = client.post(f"/api/master/runs/{run3_paused['id']}/explain-gate")
            assert ge_ok.status_code == 200 and ge_ok.json()["source"] == "local_llm"
            ge_hit = client.post(f"/api/master/runs/{run3_paused['id']}/explain-gate")
            assert ge_hit.status_code == 200 and ge_hit.json()["cache_hit"] is True

            # Approve cleaning & run to completion
            resp3 = client.post(f"/api/master/runs/{run3_paused['id']}/respond", json={"action": "apply_proposals", "apply_safe_fixes": True})
            assert resp3.status_code == 202
            run3_done = _wait_master(master_workflows, run3_paused["id"])
            assert run3_done["status"] == "completed", run3_done
            assert run3_done.get("report_id")
            html3 = client.get(f"/api/reports/{run3_done['report_id']}/export/html")
            pdf3 = client.get(f"/api/reports/{run3_done['report_id']}/export/pdf")
            assert html3.status_code == 200 and pdf3.status_code == 200 and pdf3.content.startswith(b"%PDF-")
            assert _sha256_bytes(Path(storage.get_project(p3)["dataset_path"]).read_bytes()) == sha3

            # Subprocess hard-kill recovery (isolated fresh project)
            r_up3k = client.post("/api/projects", files={"file": ("03_ma_kill.csv", raw3, "text/csv")})
            assert r_up3k.status_code == 201
            p3k = r_up3k.json()["id"]
            hk3 = _run_subprocess_hard_kill_recovery(home, "master_analyst", p3k)

            receipt["workflows"]["master_analyst"] = {
                "ok": True,
                "final_status": run3_done["status"],
                "gate_explain_busy_fallback": True,
                "gate_explain_cache_hit": True,
                "report_id": run3_done["report_id"],
                "html_bytes": len(html3.content),
                "pdf_bytes": len(pdf3.content),
                "hard_kill_recovery": hk3,
                "original_sha256_intact": True,
            }

            # ===============================================================
            # WORKFLOW 4: MASTER SCIENTIST (+ holdout lock + hard-kill recovery)
            # ===============================================================
            raw4 = datasets["04_credit_approval_master_scientist.csv"]
            sha4 = _sha256_bytes(raw4)
            r_up4 = client.post("/api/projects", files={"file": ("04_credit_approval_master_scientist.csv", raw4, "text/csv")})
            assert r_up4.status_code == 201
            p4 = r_up4.json()["id"]

            start4 = client.post(f"/api/projects/{p4}/master/start", json={"mode": "master_scientist", "objective": "Predict loan approval", "auto_apply_safe_whitespace": False})
            assert start4.status_code == 202
            run4 = _wait_master(master_workflows, start4.json()["id"])
            assert run4["pending_gate"]["gate_type"] == "target_selection", run4

            # Gate 1: refuse identifier column, then explicitly select Approved
            bad_tgt = client.post(f"/api/master/runs/{run4['id']}/respond", json={"action": "select_target", "target": "ApplicationID"})
            assert bad_tgt.status_code == 422
            r_g2 = client.post(
                f"/api/master/runs/{run4['id']}/respond",
                json={
                    "action": "select_target",
                    "target": "Approved",
                    "split_strategy": "random",
                    "acknowledge_random_split": True,
                    "excluded_features": ["ApplicationID"],
                },
            )
            assert r_g2.status_code == 202, r_g2.text
            run4 = _wait_master(master_workflows, run4["id"], timeout=60.0)

            # Optional preflight gate if split ambiguity triggers
            if run4["pending_gate"] and run4["pending_gate"]["gate_type"] == "preflight_plan":
                r_g3 = client.post(
                    f"/api/master/runs/{run4['id']}/respond",
                    json={"action": "confirm_preflight", "split_strategy": "random", "acknowledge_random_split": True, "excluded_features": ["ApplicationID"]},
                )
                assert r_g3.status_code == 202, r_g3.text
                run4 = _wait_master(master_workflows, run4["id"], timeout=60.0)

            assert run4["pending_gate"] and run4["pending_gate"]["gate_type"] == "model_selection", run4
            eid4 = run4["experiment_id"]
            ready4 = [m["key"] for m in run4["pending_gate"]["models"] if m["status"] == "ready"]
            assert ready4

            # Verify explain-gate on the holdout model_selection gate
            ge4 = client.post(f"/api/master/runs/{run4['id']}/explain-gate")
            assert ge4.status_code == 200 and ge4.json().get("verified") is True, ge4.text

            # External selection bypass MUST be rejected (409) while holdout gate is locked!
            bypass = client.post(f"/api/experiments/{eid4}/select", json={"model_key": ready4[0]})
            assert bypass.status_code == 409, bypass.text

            # Gate 4: approve one-time holdout evaluation
            r_g4 = client.post(f"/api/master/runs/{run4['id']}/respond", json={"action": "confirm_holdout", "model_key": ready4[0]})
            assert r_g4.status_code == 202
            run4_done = _wait_master(master_workflows, run4["id"], timeout=45.0)
            assert run4_done["status"] == "completed", run4_done
            assert run4_done.get("report_id")

            # Verify prediction works on selected model
            pred4 = client.post(
                f"/api/experiments/{eid4}/predict",
                json={"values": {"Region": "North", "Income": 90000, "DebtRatio": 0.22, "CreditScore": 760, "LoanAmount": 15000}},
            )
            assert pred4.status_code == 200 and pred4.json()["prediction"] in ("Yes", "No"), pred4.text

            html4 = client.get(f"/api/reports/{run4_done['report_id']}/export/html")
            pdf4 = client.get(f"/api/reports/{run4_done['report_id']}/export/pdf")
            assert html4.status_code == 200 and pdf4.status_code == 200 and pdf4.content.startswith(b"%PDF-")
            assert _sha256_bytes(Path(storage.get_project(p4)["dataset_path"]).read_bytes()) == sha4

            # Subprocess hard-kill recovery at holdout evaluation boundary
            r_up4k = client.post("/api/projects", files={"file": ("04_ms_kill.csv", raw4, "text/csv")})
            assert r_up4k.status_code == 201
            p4k = r_up4k.json()["id"]
            hk4 = _run_subprocess_hard_kill_recovery(home, "master_scientist", p4k, target="Approved")

            receipt["workflows"]["master_scientist"] = {
                "ok": True,
                "final_status": run4_done["status"],
                "identifier_target_refused_422": True,
                "holdout_gate_explain_verified": True,
                "external_select_bypass_blocked_409": True,
                "selected_model": ready4[0],
                "prediction_ok": pred4.json()["prediction"],
                "report_id": run4_done["report_id"],
                "html_bytes": len(html4.content),
                "pdf_bytes": len(pdf4.content),
                "hard_kill_recovery": hk4,
                "original_sha256_intact": True,
            }

        assert heavy_lane.status()["busy"] is False
        receipt["heavy_lane_clean"] = True
        receipt["ok"] = all(w["ok"] for w in receipt["workflows"].values())
    finally:
        storage.HOME = saved_home
        storage.DB_PATH = saved_db
        resource_policy.admit_new_work = saved_admit
        resource_policy.admit_loaded_inference_with_settle = saved_settle
        ai_provider.offline_inference_enabled = saved_offline
        ai_provider.respond = saved_respond
        ai_orchestrator._generate_local_narration = saved_narrator
        if prev_home is None:
            os.environ.pop("PILOTODIN_HOME", None)
        else:
            os.environ["PILOTODIN_HOME"] = prev_home
        shutil.rmtree(home, ignore_errors=True)

    studio_after = _studio_profile_state()
    receipt["studio_profile_after"] = studio_after
    receipt["studio_profile_untouched"] = studio_before == studio_after
    assert receipt["studio_profile_untouched"], (studio_before, studio_after)

    out_path = OUT_DIR / "acceptance-receipt.json"
    out_bytes = json.dumps(receipt, indent=2).encode("utf-8")
    out_path.write_bytes(out_bytes)
    sha = hashlib.sha256(out_bytes).hexdigest()
    print(f"RECEIPT_PATH={out_path}")
    print(f"RECEIPT_SHA256={sha}")
    print(json.dumps(receipt, indent=2))
    return receipt


if __name__ == "__main__":
    res = run_acceptance()
    raise SystemExit(0 if res.get("ok") else 1)
