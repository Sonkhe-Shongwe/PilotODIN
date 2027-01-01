"""P6 shared durable workflow orchestrator for Master Analyst and Master Scientist.

Reuses existing PilotODIN engines and P5 durability infrastructure:
- ``heavy_lane`` for atomic one-heavy-lane mutual exclusion and settlement
- ``resource_policy`` for Adaptive / Low-memory RAM screening before heavy work
- ``quality`` and ``quality_approvals`` for immutable-source versioned cleaning
- ``analytics``, ``saved_analyses``, and ``reports`` for checksummed evidence
- ``target_opportunities``, ``target_timing_review``, ``engine``, ``model_artifacts``,
  and ``storage`` for explicit-target supervised modelling

Owner-approved P6.0 policies (31 December 2026):
- A1: Master Analyst proposes-and-approves by default with optional per-run opt-in
  for strictly safe reversible ``trim_whitespace``; material edits always pause.
- A2: Master Scientist always pauses after development CV leaderboard for 1-click
  user confirmation before locking the one-time untouched holdout evaluation.
- A3: Master Scientist auto-excludes high-risk/constant/all-missing predictors and
  pauses at ``preflight_plan`` only when split strategy is ambiguous or a flagged
  predictor is explicitly requested.
"""
from __future__ import annotations

import json
import logging
import threading
import uuid
from typing import Any

import pandas as pd

try:
    from . import (
        ai_orchestrator,
        analytics,
        engine,
        heavy_lane,
        model_artifacts,
        project_lifecycle,
        quality,
        quality_approvals,
        reports,
        resource_policy,
        saved_analyses,
        semantic_profile,
        storage,
        target_opportunities,
        target_timing_review,
    )
except ImportError:
    import ai_orchestrator
    import analytics
    import engine
    import heavy_lane
    import model_artifacts
    import project_lifecycle
    import quality
    import quality_approvals
    import reports
    import resource_policy
    import saved_analyses
    import semantic_profile
    import storage
    import target_opportunities
    import target_timing_review

logger = logging.getLogger(__name__)

MASTER_MODES = frozenset(("master_analyst", "master_scientist"))
ACTIVE_STATUSES = frozenset(("queued", "running", "waiting_for_resources", "cancel_requested"))
PAUSED_STATUSES = frozenset(("waiting_for_approval", "waiting_for_resources"))
TERMINAL_STATUSES = frozenset(("completed", "failed", "cancelled", "interrupted", "stale"))

COMPACT_CLASS_MODELS = [
    "logistic_regression",
    "decision_tree",
    "random_forest",
    "hist_gradient_boosting",
]
COMPACT_REG_MODELS = [
    "linear_regression",
    "ridge",
    "decision_tree",
    "random_forest",
]

_LOCK = threading.RLock()
_ACTIVE: dict[str, threading.Thread] = {}
_CANCEL_EVENTS: dict[str, threading.Event] = {}


class MasterWorkflowError(Exception):
    """Domain error mapped cleanly to HTTP status codes."""

    def __init__(self, message: str, status: int = 422, detail: Any = None):
        super().__init__(message)
        self.status = status
        self.detail = detail if detail is not None else message


class _WorkflowCancelled(Exception):
    """Raised internally when a cooperative cancellation checkpoint trips."""


def init() -> None:
    """Create additive SQLite tables for Master workflow durability."""
    with storage.connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS master_runs_v1 (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                mode TEXT NOT NULL,
                dataset_version INTEGER NOT NULL,
                status TEXT NOT NULL,
                stage_label TEXT NOT NULL,
                objective TEXT,
                policy_json TEXT NOT NULL,
                pending_gate_json TEXT,
                state_json TEXT NOT NULL,
                result_json TEXT,
                report_id TEXT,
                experiment_id TEXT,
                last_error TEXT,
                stop_reason TEXT,
                cancel_requested INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            );
            CREATE INDEX IF NOT EXISTS ix_master_runs_project
                ON master_runs_v1(project_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS ix_master_runs_status
                ON master_runs_v1(status, updated_at DESC);

            CREATE TABLE IF NOT EXISTS master_run_steps_v1 (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                step_key TEXT NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                artifact_id TEXT,
                dataset_version INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(run_id, ordinal),
                FOREIGN KEY(run_id) REFERENCES master_runs_v1(id)
            );
            CREATE INDEX IF NOT EXISTS ix_master_steps_run
                ON master_run_steps_v1(run_id, ordinal);
            """
        )


def _json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def _table_exists(con, name: str) -> bool:
    return (
        con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        is not None
    )


def recover_interrupted_runs() -> int:
    """At fresh backend startup, mark abandoned in-flight Master runs interrupted
    and reconcile any orphaned linked ML experiments still marked queued/running.
    """
    init()
    now = storage.now()
    with storage.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        if not _table_exists(con, "master_runs_v1"):
            return 0
        orphan_rows = con.execute(
            "SELECT id, experiment_id FROM master_runs_v1 "
            "WHERE status IN ('queued','running','waiting_for_resources','cancel_requested')"
        ).fetchall()
        changed = con.execute(
            "UPDATE master_runs_v1 SET status='interrupted', "
            "stage_label='Interrupted by restart', "
            "stop_reason=COALESCE(NULLIF(stop_reason, ''), "
            "'Workflow interrupted by application restart. Resume to continue from the last verified step.'), "
            "updated_at=? "
            "WHERE status IN ('queued','running','waiting_for_resources','cancel_requested')",
            (now,),
        )
        if _table_exists(con, "experiments"):
            for r in orphan_rows:
                eid = r["experiment_id"]
                if not eid:
                    continue
                con.execute(
                    "UPDATE experiments SET status='failed', "
                    "error=COALESCE(NULLIF(error, ''), 'Interrupted by backend restart during Master Scientist run.') "
                    "WHERE id=? AND status IN ('queued','running')",
                    (eid,),
                )
        return int(changed.rowcount or 0)


def external_selection_blocked_reason(experiment_id: str) -> str | None:
    """Return a 409 reason when an experiment is governed by Master Scientist holdout protection."""
    if not experiment_id or not isinstance(experiment_id, str):
        return None
    with storage.connect() as con:
        if not _table_exists(con, "master_runs_v1"):
            return None
        row = con.execute(
            "SELECT id, status, pending_gate_json FROM master_runs_v1 "
            "WHERE mode='master_scientist' AND experiment_id=? "
            "ORDER BY updated_at DESC LIMIT 1",
            (experiment_id,),
        ).fetchone()
    if row is None:
        return None
    status = str(row["status"])
    pending_gate = _json_loads(row["pending_gate_json"], None)
    if status == "waiting_for_approval" and isinstance(pending_gate, dict) and pending_gate.get("gate_type") == "model_selection":
        return (
            "This experiment is governed by a Master Scientist run waiting for explicit holdout approval. "
            "Confirm or stop holdout evaluation inside Master Scientist instead of using the external Model Lab selection endpoint."
        )
    return (
        f"This experiment is governed by Master Scientist holdout protection (status: {status}). "
        "Holdout evaluation cannot be unlocked via the external Model Lab selection endpoint."
    )


def _hydrate_run(con, row) -> dict[str, Any]:
    rid = str(row["id"])
    steps_rows = con.execute(
        "SELECT * FROM master_run_steps_v1 WHERE run_id=? ORDER BY ordinal ASC",
        (rid,),
    ).fetchall()
    steps = [
        {
            "id": str(s["id"]),
            "ordinal": int(s["ordinal"]),
            "step_key": str(s["step_key"]),
            "title": str(s["title"]),
            "status": str(s["status"]),
            "summary": _json_loads(s["summary_json"], {}),
            "artifact_id": s["artifact_id"],
            "dataset_version": int(s["dataset_version"]),
            "created_at": str(s["created_at"]),
        }
        for s in steps_rows
    ]
    d = dict(row)
    d["cancel_requested"] = bool(d.get("cancel_requested"))
    d["policy"] = _json_loads(d.pop("policy_json", None), {})
    d["pending_gate"] = _json_loads(d.pop("pending_gate_json", None), None)
    d["state"] = _json_loads(d.pop("state_json", None), {})
    d["result"] = _json_loads(d.pop("result_json", None), None)
    d["steps"] = steps
    return d


def _is_thread_alive(run_id: str) -> bool:
    with _LOCK:
        t = _ACTIVE.get(run_id)
        return bool(t and t.is_alive())


def _is_stale(project_id: str, dataset_version: int) -> tuple[bool, int | None]:
    try:
        cur = quality.current_version(project_id)
        return (cur != dataset_version), cur
    except Exception:
        return True, None


def get_run(run_id: str) -> dict[str, Any] | None:
    """Return a hydrated Master run, reconciling dead in-flight worker threads."""
    init()
    if not run_id or not isinstance(run_id, str):
        return None
    with storage.connect() as con:
        row = con.execute("SELECT * FROM master_runs_v1 WHERE id=?", (run_id,)).fetchone()
        if row is None:
            return None
        run = _hydrate_run(con, row)

    alive = _is_thread_alive(run_id)
    if run["status"] in ("running", "cancel_requested") and not alive:
        with storage.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            if run["status"] == "cancel_requested" or run["cancel_requested"]:
                changed = con.execute(
                    "UPDATE master_runs_v1 SET status='cancelled', stage_label='Cancelled', "
                    "stop_reason=COALESCE(NULLIF(stop_reason,''),'Cancelled.'), "
                    "completed_at=?, updated_at=? "
                    "WHERE id=? AND status IN ('running','cancel_requested')",
                    (storage.now(), storage.now(), run_id),
                )
                if changed.rowcount:
                    run["status"] = "cancelled"
                    run["stage_label"] = "Cancelled"
            else:
                changed = con.execute(
                    "UPDATE master_runs_v1 SET status='interrupted', "
                    "stage_label='Interrupted', "
                    "stop_reason=COALESCE(NULLIF(stop_reason,''),'Worker exited unexpectedly. Resume to continue.'), "
                    "updated_at=? "
                    "WHERE id=? AND status='running'",
                    (storage.now(), run_id),
                )
                if changed.rowcount:
                    run["status"] = "interrupted"
                    run["stage_label"] = "Interrupted"
            if not changed.rowcount:
                latest = con.execute("SELECT * FROM master_runs_v1 WHERE id=?", (run_id,)).fetchone()
                if latest:
                    run = _hydrate_run(con, latest)

    stale, current_version = _is_stale(run["project_id"], int(run["dataset_version"]))
    run["current_version"] = current_version
    run["is_stale"] = stale
    run["worker_alive"] = alive
    run["draining"] = heavy_lane.is_draining(run["mode"], run_id)
    return run


def list_runs(project_id: str | None = None, *, limit: int = 50) -> list[dict[str, Any]]:
    init()
    clauses = []
    params: list[Any] = []
    if project_id is not None:
        clauses.append("project_id=?")
        params.append(project_id)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with storage.connect() as con:
        rows = con.execute(
            f"SELECT id FROM master_runs_v1 {where} ORDER BY updated_at DESC, created_at DESC LIMIT ?",
            (*params, max(1, min(int(limit), 100))),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        item = get_run(str(row["id"]))
        if item is not None:
            out.append(item)
    return out


def _record_step_once(
    run_id: str,
    step_key: str,
    title: str,
    status: str,
    summary: dict[str, Any],
    dataset_version: int,
    *,
    artifact_id: str | None = None,
) -> dict[str, Any]:
    """Idempotent step append so resuming after a crash never duplicates step rows."""
    with storage.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        existing = con.execute(
            "SELECT * FROM master_run_steps_v1 "
            "WHERE run_id=? AND step_key=? AND dataset_version=? AND status=? "
            "ORDER BY ordinal DESC LIMIT 1",
            (run_id, step_key, int(dataset_version), status),
        ).fetchone()
        if existing is not None:
            return {
                "id": str(existing["id"]),
                "ordinal": int(existing["ordinal"]),
                "step_key": str(existing["step_key"]),
                "title": str(existing["title"]),
                "status": str(existing["status"]),
                "summary": _json_loads(existing["summary_json"], {}),
                "artifact_id": existing["artifact_id"],
                "dataset_version": int(existing["dataset_version"]),
                "created_at": str(existing["created_at"]),
            }
        row = con.execute(
            "SELECT COALESCE(MAX(ordinal), 0) AS max_ord FROM master_run_steps_v1 WHERE run_id=?",
            (run_id,),
        ).fetchone()
        ordinal = int(row["max_ord"] or 0) + 1
        sid = uuid.uuid4().hex
        now = storage.now()
        con.execute(
            "INSERT INTO master_run_steps_v1 "
            "(id, run_id, ordinal, step_key, title, status, summary_json, artifact_id, dataset_version, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (sid, run_id, ordinal, step_key, title, status, _json_dumps(summary), artifact_id, int(dataset_version), now),
        )
        return {
            "id": sid,
            "ordinal": ordinal,
            "step_key": step_key,
            "title": title,
            "status": status,
            "summary": summary,
            "artifact_id": artifact_id,
            "dataset_version": int(dataset_version),
            "created_at": now,
        }


def _record_step(
    run_id: str,
    step_key: str,
    title: str,
    status: str,
    summary: dict[str, Any],
    dataset_version: int,
    *,
    artifact_id: str | None = None,
) -> dict[str, Any]:
    return _record_step_once(
        run_id,
        step_key,
        title,
        status,
        summary,
        dataset_version,
        artifact_id=artifact_id,
    )


def _update_run(
    run_id: str,
    *,
    status: str | None = None,
    stage_label: str | None = None,
    dataset_version: int | None = None,
    pending_gate: dict[str, Any] | None | object = ...,
    state: dict[str, Any] | None = None,
    result: dict[str, Any] | None | object = ...,
    report_id: str | None = None,
    experiment_id: str | None = None,
    last_error: str | None | object = ...,
    stop_reason: str | None | object = ...,
    completed: bool = False,
) -> None:
    sets: list[str] = ["updated_at=?"]
    params: list[Any] = [storage.now()]
    if status is not None:
        sets.append("status=?")
        params.append(status)
    if stage_label is not None:
        sets.append("stage_label=?")
        params.append(stage_label)
    if dataset_version is not None:
        sets.append("dataset_version=?")
        params.append(int(dataset_version))
    if pending_gate is not ...:
        sets.append("pending_gate_json=?")
        params.append(None if pending_gate is None else _json_dumps(pending_gate))
    if state is not None:
        sets.append("state_json=?")
        params.append(_json_dumps(state))
    if result is not ...:
        sets.append("result_json=?")
        params.append(None if result is None else _json_dumps(result))
    if report_id is not None:
        sets.append("report_id=?")
        params.append(report_id)
    if experiment_id is not None:
        sets.append("experiment_id=?")
        params.append(experiment_id)
    if last_error is not ...:
        sets.append("last_error=?")
        params.append(last_error)
    if stop_reason is not ...:
        sets.append("stop_reason=?")
        params.append(stop_reason)
    if completed:
        sets.append("completed_at=?")
        params.append(storage.now())
    params.append(run_id)
    with storage.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        con.execute(f"UPDATE master_runs_v1 SET {', '.join(sets)} WHERE id=?", tuple(params))


def _check_cancel(run_id: str, cancel_event: threading.Event) -> None:
    if cancel_event.is_set():
        raise _WorkflowCancelled("Cancellation requested by user.")
    with storage.connect() as con:
        row = con.execute(
            "SELECT cancel_requested FROM master_runs_v1 WHERE id=?", (run_id,)
        ).fetchone()
    if row and row["cancel_requested"]:
        cancel_event.set()
        raise _WorkflowCancelled("Cancellation requested by user.")


def _preflight_or_defer(run_id: str, mode: str) -> bool:
    """Screen RAM before heavy steps. Returns True if admitted, False if deferred."""
    op = "training" if mode == "master_scientist" else "model_load"
    if mode == "master_analyst":
        # Lightweight deterministic analytics do not require cold LLM headroom.
        mem = resource_policy.memory_status()
        if resource_policy.read_policy()["mode"] == "low_memory" and mem["status"] == "observed":
            avail = mem.get("available_bytes")
            if avail is not None and avail < int(0.35 * 1024 ** 3):
                _update_run(
                    run_id,
                    status="waiting_for_resources",
                    stage_label="Waiting for available RAM",
                    stop_reason="Low-memory headroom below 0.35 GiB safety margin; resume when RAM frees up.",
                )
                return False
        return True
    admission = resource_policy.admit_new_work(op)
    if admission["decision"] == "defer":
        _update_run(
            run_id,
            status="waiting_for_resources",
            stage_label="Waiting for available RAM",
            stop_reason=str(admission["note"]),
        )
        return False
    return True


def _require_project_active(project_id: str) -> dict[str, Any]:
    project = storage.get_project(project_id)
    if project is None:
        raise MasterWorkflowError("Project not found", 404)
    with storage.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            project_lifecycle.require_active_for_write(con, project_id)
        except project_lifecycle.ProjectLifecycleError as exc:
            raise MasterWorkflowError(str(exc), exc.status) from exc
    return project


def _validate_start_request(mode: str) -> str:
    if mode not in MASTER_MODES:
        raise MasterWorkflowError(f"Unsupported Master workflow mode: {mode!r}", 422)
    return mode


def start_run(
    project_id: str,
    mode: str,
    *,
    objective: str | None = None,
    auto_apply_safe_whitespace: bool = False,
    spawn_worker: bool = True,
) -> dict[str, Any]:
    """Create and launch a durable Master Analyst or Master Scientist workflow."""
    init()
    mode = _validate_start_request(mode)
    _require_project_active(project_id)
    try:
        version = quality.current_version(project_id)
    except quality.QualityError as exc:
        raise MasterWorkflowError(str(exc), exc.status) from exc

    run_id = uuid.uuid4().hex
    lease, active_holder = heavy_lane.try_acquire(
        mode, resource_id=run_id, project_id=project_id, run_id=run_id
    )
    if lease is None:
        raise MasterWorkflowError(
            "Another heavy workload is currently using the workstation heavy lane. Retry once it finishes and releases resources.",
            503,
            detail={
                "code": "heavy_lane_busy",
                "operation": "data" if mode == "master_analyst" else "training",
                "draining": bool(active_holder and active_holder.get("draining")),
                "active_operation": active_holder,
                "message": "Another heavy workload is currently using the workstation heavy lane. Retry once it finishes and releases resources.",
                "retryable": True,
            },
        )

    now = storage.now()
    policy = {
        "auto_apply_safe_whitespace": bool(auto_apply_safe_whitespace) if mode == "master_analyst" else False,
        "cleaning_policy": "A1_propose_approve_opt_in_whitespace",
        "holdout_policy": "A2_pause_after_cv_for_user_lock",
        "split_feature_policy": "A3_auto_exclude_pause_on_ambiguity",
        "automatic_target_selection": False,
    }
    clean_obj = (objective or "").strip()[:350] or None
    initial_state: dict[str, Any] = {
        "next_step": "profile_and_semantics" if mode == "master_analyst" else "profile_and_quality_check",
    }
    try:
        with storage.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            project_lifecycle.require_active_for_write(con, project_id)
            con.execute(
                "INSERT INTO master_runs_v1 "
                "(id, project_id, mode, dataset_version, status, stage_label, objective, "
                "policy_json, pending_gate_json, state_json, result_json, report_id, experiment_id, "
                "last_error, stop_reason, cancel_requested, created_at, updated_at, completed_at) "
                "VALUES (?, ?, ?, ?, 'queued', 'Queued to start', ?, ?, NULL, ?, NULL, NULL, NULL, NULL, NULL, 0, ?, ?, NULL)",
                (run_id, project_id, mode, int(version), clean_obj, _json_dumps(policy), _json_dumps(initial_state), now, now),
            )
    except BaseException:
        heavy_lane.release(lease)
        raise

    if spawn_worker:
        _spawn_worker(run_id, lease)
    else:
        heavy_lane.release(lease)
    return get_run(run_id)  # type: ignore[return-value]


def _spawn_worker(run_id: str, lease: heavy_lane.HeavyLease) -> None:
    cancel_event = threading.Event()
    with _LOCK:
        existing = _ACTIVE.get(run_id)
        if existing is not None and existing.is_alive():
            heavy_lane.release(lease)
            raise MasterWorkflowError("Workflow worker is already active.", 409)
        _CANCEL_EVENTS[run_id] = cancel_event

        def _runner() -> None:
            try:
                _execute_worker(run_id, lease, cancel_event)
            finally:
                with _LOCK:
                    _ACTIVE.pop(run_id, None)
                    _CANCEL_EVENTS.pop(run_id, None)
                heavy_lane.release(lease)

        thread = threading.Thread(target=_runner, name=f"pilotodin-master-{run_id[:8]}", daemon=True)
        _ACTIVE[run_id] = thread
        try:
            thread.start()
        except BaseException:
            _ACTIVE.pop(run_id, None)
            _CANCEL_EVENTS.pop(run_id, None)
            heavy_lane.release(lease)
            _update_run(
                run_id,
                status="failed",
                stage_label="Failed to start worker",
                last_error="Unable to start background workflow thread.",
                completed=True,
            )
            raise


def _execute_worker(run_id: str, lease: heavy_lane.HeavyLease, cancel_event: threading.Event) -> None:
    try:
        heavy_lane.mark_running(lease)
        run = get_run(run_id)
        if run is None:
            return
        if run["status"] in TERMINAL_STATUSES:
            return
        _check_cancel(run_id, cancel_event)
        stale, _ = _is_stale(run["project_id"], int(run["dataset_version"]))
        if stale:
            _update_run(
                run_id,
                status="stale",
                stage_label="Dataset version changed (stale)",
                stop_reason="Working dataset changed outside this workflow. Start a new Master run on the current version.",
                completed=True,
            )
            return
        _update_run(
            run_id,
            status="running",
            stage_label="Starting workflow",
            last_error=None,
            stop_reason=None,
            pending_gate=None,
        )
        mode = run["mode"]
        if mode == "master_analyst":
            _run_master_analyst(run_id, cancel_event)
        else:
            _run_master_scientist(run_id, cancel_event)
    except _WorkflowCancelled:
        _update_run(
            run_id,
            status="cancelled",
            stage_label="Cancelled",
            pending_gate=None,
            stop_reason="Cancelled by user.",
            completed=True,
        )
    except storage.TrainingInterrupted as exc:
        _update_run(
            run_id,
            status="cancelled" if exc.status == "cancelled" else "interrupted",
            stage_label="Cancelled" if exc.status == "cancelled" else "Interrupted",
            pending_gate=None,
            stop_reason=f"Training stopped ({exc.status}).",
            completed=True,
        )
    except quality.QualityError as exc:
        _update_run(
            run_id,
            status="failed",
            stage_label="Data quality check failed",
            last_error=str(exc)[:600],
            completed=True,
        )
    except Exception as exc:
        logger.exception("Master workflow %s failed", run_id)
        _update_run(
            run_id,
            status="failed",
            stage_label="Workflow failed",
            last_error=f"{type(exc).__name__}: {str(exc)[:600]}",
            completed=True,
        )


def _run_master_analyst(run_id: str, cancel_event: threading.Event) -> None:
    """Master Analyst pipeline: profile -> cleaning gate (A1) -> audit -> EDA -> report."""
    run = get_run(run_id)
    if run is None:
        return
    pid = run["project_id"]
    state = dict(run["state"])
    policy = dict(run["policy"])
    version = int(run["dataset_version"])

    # Step 1: Profile & semantics
    if state.get("next_step") == "profile_and_semantics":
        _check_cancel(run_id, cancel_event)
        if not _preflight_or_defer(run_id, "master_analyst"):
            return
        _update_run(run_id, stage_label="Profiling dataset and semantics")
        project = storage.get_project(pid)
        df, version = quality.current_data(pid)
        prof = engine.profile(df, project["filename"] if project else "dataset")
        desc = analytics.describe(df, version)
        ins = analytics.insights(df, version)
        try:
            sem = semantic_profile.build_overview(df, version, project_id=pid)
        except Exception:
            sem = {"columns": [], "note": "Semantic profile unavailable."}
        missing_cols = [c for c in desc["columns"] if c["missing"] > 0]
        state["profile_summary"] = {
            "rows": desc["rows"],
            "columns": len(desc["columns"]),
            "missing_cells": desc["missing_cells"],
            "exact_duplicates": desc["exact_duplicates"],
            "missing_columns_count": len(missing_cols),
            "findings_count": len(ins.get("findings", [])),
            "warnings": prof.get("warnings", [])[:10],
            "top_findings": [f.get("title") for f in ins.get("findings", [])[:6]],
            "semantic_column_count": len(sem.get("columns", [])) if isinstance(sem, dict) else 0,
        }
        state["next_step"] = "cleaning_gate"
        _record_step(
            run_id,
            "profile_and_semantics",
            "Profile dataset & semantic roles",
            "completed",
            state["profile_summary"],
            version,
        )
        _update_run(run_id, dataset_version=version, state=state)

    # Step 2: Cleaning gate (Policy A1)
    if state.get("next_step") == "cleaning_gate":
        _check_cancel(run_id, cancel_event)
        _update_run(run_id, stage_label="Reviewing data quality proposals")
        snap = quality.snapshot(pid)
        version = int(snap["version"])
        applied_actions: list[dict[str, Any]] = list(state.get("cleaning_applied", []))

        pending_safe = [
            i for i in snap["issues"]
            if i.get("automatic") and i.get("proposal") and i.get("decision") == "pending"
        ]
        # Policy A1 opt-in: strictly reversible safe whitespace normalization only.
        if policy.get("auto_apply_safe_whitespace") and pending_safe:
            req = quality_approvals.ProposalRequest(operation="autopilot", expected_version=version)
            preview = quality_approvals.prepare(pid, req)
            commit_res = quality_approvals.commit(
                pid,
                quality_approvals.ApprovalCommit(
                    proposal_id=preview["proposal_id"],
                    proposal_hash=preview["proposal_hash"],
                ),
            )
            version = int(commit_res["version"])
            applied_actions.append({
                "mode": "opt_in_safe_whitespace",
                "changed_cells": preview.get("changed_cells", 0),
                "new_version": version,
                "issues": [i["id"] for i in pending_safe],
            })
            state["cleaning_applied"] = applied_actions
            _record_step(
                run_id,
                "cleaning_safe_whitespace",
                "Applied opt-in safe whitespace trimming",
                "completed",
                applied_actions[-1],
                version,
            )
            _update_run(run_id, dataset_version=version, state=state)
            snap = quality.snapshot(pid)
            version = int(snap["version"])
            pending_safe = [
                i for i in snap["issues"]
                if i.get("automatic") and i.get("proposal") and i.get("decision") == "pending"
            ]

        pending_material = [
            i for i in snap["issues"]
            if (not i.get("automatic"))
            and i.get("decision") == "pending"
            and i.get("severity") != "information"
        ]
        if pending_safe or pending_material:
            safe_preview = None
            if pending_safe:
                try:
                    req = quality_approvals.ProposalRequest(operation="autopilot", expected_version=version)
                    pv = quality_approvals.prepare(pid, req)
                    safe_preview = {
                        "count": len(pending_safe),
                        "changed_cells": pv.get("changed_cells", 0),
                        "examples": pv.get("preview", [])[:6],
                        "columns": sorted({str(i.get("column")) for i in pending_safe if i.get("column")}),
                    }
                except quality.QualityError:
                    safe_preview = None
            gate_payload = {
                "gate_type": "cleaning_approval",
                "dataset_version": version,
                "policy": "A1_propose_approve_opt_in_whitespace",
                "safe_fixes": safe_preview,
                "safe_issues": [
                    {
                        "id": i["id"],
                        "kind": i["kind"],
                        "column": i.get("column"),
                        "title": i["title"],
                        "affected_rows": i["affected_rows"],
                        "explanation": i["explanation"],
                    }
                    for i in pending_safe
                ],
                "material_issues": [
                    {
                        "id": i["id"],
                        "kind": i["kind"],
                        "column": i.get("column"),
                        "title": i["title"],
                        "affected_rows": i["affected_rows"],
                        "explanation": i["explanation"],
                        "can_approve_proposal": bool(i.get("proposal")),
                        "can_impute_median": bool(
                            i.get("kind") == "missing"
                            and i.get("column")
                            and _is_numeric_column(pid, i["column"])
                        ),
                        "proposal": i.get("proposal"),
                    }
                    for i in pending_material
                ],
                "already_applied": applied_actions,
                "options": ["apply_proposals", "continue_unchanged"],
            }
            _update_run(
                run_id,
                status="waiting_for_approval",
                stage_label="Waiting for cleaning approval",
                pending_gate=gate_payload,
                state=state,
                dataset_version=version,
            )
            return

        _record_step(
            run_id,
            "cleaning_gate",
            "Quality review (no pending changes required)",
            "completed",
            {"applied_count": len(applied_actions), "dataset_version": version},
            version,
        )
        state["next_step"] = "capture_quality_audit"
        _update_run(run_id, state=state, dataset_version=version)

    # Step 3: Capture immutable quality audit evidence (idempotent across crash/resume)
    if state.get("next_step") == "capture_quality_audit":
        _check_cancel(run_id, cancel_event)
        _update_run(run_id, stage_label="Capturing verified quality audit")
        audit_id = state.get("quality_audit_id")
        if audit_id and _quality_audit_exists(pid, str(audit_id), version):
            audit_id = str(audit_id)
        else:
            existing_audit = _find_existing_quality_audit(pid, version, str(run["created_at"]))
            if existing_audit:
                audit_id = existing_audit
            else:
                audit = reports.capture_quality(pid, version)
                audit_id = str(audit["id"])
            state["quality_audit_id"] = audit_id
            _update_run(run_id, state=state, dataset_version=version)
        state["next_step"] = "deterministic_eda"
        _record_step_once(
            run_id,
            "capture_quality_audit",
            "Captured checksummed Quality audit",
            "completed",
            {"audit_id": audit_id, "dataset_version": version},
            version,
            artifact_id=audit_id,
        )
        _update_run(run_id, state=state, dataset_version=version)

    # Step 4: Deterministic EDA & saved checksummed exhibits (incremental checkpoint per chart)
    if state.get("next_step") == "deterministic_eda":
        _check_cancel(run_id, cancel_event)
        if not _preflight_or_defer(run_id, "master_analyst"):
            return
        _update_run(run_id, stage_label="Running deterministic exploratory analysis")
        df, version = quality.current_data(pid)
        recs = analytics.recommended_charts(df, version).get("recommendations", [])
        selected = _pick_diverse_charts(recs, limit=4)
        snapshot_ids: list[str] = list(state.get("explore_snapshot_ids") or [])
        saved_charts: list[dict[str, Any]] = list(state.get("saved_charts") or [])
        already_keys = {(c.get("x"), c.get("y"), c.get("kind")) for c in saved_charts}
        for idx, rec in enumerate(selected, start=1):
            _check_cancel(run_id, cancel_event)
            chart_key = (rec.get("x"), rec.get("y"), rec.get("kind", "auto"))
            if chart_key in already_keys:
                continue
            title = str(rec.get("title") or f"Exploration chart {idx}")[:115]
            if len(title) < 4:
                title = f"EDA exhibit {idx}"
            try:
                existing_snap_id = _find_existing_explore_snapshot(
                    pid,
                    version,
                    title,
                    x=rec["x"],
                    y=rec.get("y"),
                    kind=rec.get("kind", "auto"),
                    aggregation=rec.get("aggregation", "mean"),
                    bins=16,
                    correlation_method="pearson",
                    created_since=str(run["created_at"]),
                )
                if existing_snap_id:
                    snap_id = existing_snap_id
                else:
                    saved = saved_analyses.save(
                        pid,
                        title=title,
                        expected_version=version,
                        x=rec["x"],
                        y=rec.get("y"),
                        kind=rec.get("kind", "auto"),
                        aggregation=rec.get("aggregation", "mean"),
                        bins=16,
                        correlation_method="pearson",
                        filters=[],
                    )
                    snap_id = saved["id"]
                snapshot_ids.append(snap_id)
                saved_charts.append({
                    "id": snap_id,
                    "title": title,
                    "x": rec["x"],
                    "y": rec.get("y"),
                    "kind": rec.get("kind", "auto"),
                })
                already_keys.add(chart_key)
                state["explore_snapshot_ids"] = snapshot_ids
                state["saved_charts"] = saved_charts
                _update_run(run_id, state=state, dataset_version=version)
            except (saved_analyses.SavedAnalysisError, ValueError) as exc:
                logger.info("Skipped unsaveable EDA chart %s: %s", title, exc)

        missing_diag = state.get("missingness_summary")
        if missing_diag is None:
            missing_cols = [c for c in df.columns if df[c].isna().any()]
            if missing_cols:
                top_col = max(missing_cols, key=lambda c: int(df[c].isna().sum()))
                try:
                    raw_diag = analytics.missingness_diagnostics(df, version, top_col)
                    missing_diag = {
                        "column": top_col,
                        "missing_rows": raw_diag["missing_rows"],
                        "missing_pct": raw_diag["missing_pct"],
                    }
                except ValueError:
                    missing_diag = None

        state["explore_snapshot_ids"] = snapshot_ids
        state["saved_charts"] = saved_charts
        state["missingness_summary"] = missing_diag
        state["next_step"] = "assemble_report"
        _record_step_once(
            run_id,
            "deterministic_eda",
            "Saved verified exploratory exhibits",
            "completed",
            {
                "saved_charts_count": len(saved_charts),
                "saved_charts": saved_charts,
                "missingness_summary": missing_diag,
            },
            version,
            artifact_id=snapshot_ids[0] if snapshot_ids else None,
        )
        _update_run(run_id, state=state, dataset_version=version)

    # Step 5: Assemble immutable checksummed report (idempotent via existing report_id)
    if state.get("next_step") == "assemble_report":
        _check_cancel(run_id, cancel_event)
        _update_run(run_id, stage_label="Assembling checksummed analyst report")
        evidence_ids = [
            eid for eid in [state.get("quality_audit_id"), *state.get("explore_snapshot_ids", [])]
            if isinstance(eid, str) and eid
        ][:15]
        project = storage.get_project(pid)
        proj_name = (project["name"] if project else "Dataset").replace("_", " ")
        prof = state.get("profile_summary", {})
        applied = state.get("cleaning_applied", [])
        narrative_lines = [
            f"Master Analyst summary for {proj_name} (working dataset v{version}).",
            (
                f"Records: {prof.get('rows', 0):,} · Columns: {prof.get('columns', 0)} · "
                f"Missing cells (initial): {prof.get('missing_cells', 0):,} · "
                f"Exact duplicates (initial): {prof.get('exact_duplicates', 0):,}."
            ),
            f"Approved cleaning commits applied during this workflow: {len(applied)}. Original uploaded file remained immutable.",
            f"Verified exploratory exhibits attached: {len(state.get('saved_charts', []))}.",
        ]
        if state.get("missingness_summary"):
            ms = state["missingness_summary"]
            narrative_lines.append(
                f"Largest remaining missingness: {ms['column']} ({ms['missing_rows']:,} rows, {ms['missing_pct']}%)."
            )
        narrative_lines.append(
            "All findings are computed deterministically from the local approved snapshot and are descriptive, not causal."
        )
        deterministic_narrative = "\n\n".join(narrative_lines)[:6000]
        narration_evidence = {
            "dataset_version": version,
            "profile_summary": prof,
            "cleaning_applied_count": len(applied),
            "saved_charts": [
                {"title": c["title"], "x": c["x"], "y": c.get("y"), "kind": c.get("kind")}
                for c in state.get("saved_charts", [])
            ],
            "missingness_summary": state.get("missingness_summary"),
        }
        narr = ai_orchestrator.narrate_master_report(
            project_id=pid,
            mode="master_analyst",
            dataset_version=version,
            evidence_bundle=narration_evidence,
            deterministic_narrative=deterministic_narrative,
            owns_heavy_lane=True,
        )
        rep_title = f"Master Analyst Report — {proj_name} (v{version})"[:180]
        existing_rep_id = state.get("report_id") or run.get("report_id")
        if existing_rep_id and _report_exists(pid, str(existing_rep_id)):
            report = reports.load(str(existing_rep_id))
        else:
            found_rep_id = _find_existing_report(pid, rep_title, str(run["created_at"]), run_id)
            if found_rep_id:
                report = reports.load(found_rep_id)
            else:
                report = reports.save(
                    pid,
                    title=rep_title,
                    narrative=str(narr["narrative"])[:6000],
                    evidence_ids=evidence_ids,
                    report_id=str(existing_rep_id) if existing_rep_id else None,
                )
        rep_id = str(report["id"])
        state["report_id"] = rep_id
        summary = {
            "mode": "master_analyst",
            "dataset_version": version,
            "report_id": rep_id,
            "report_revision": report["revision"],
            "report_sha256": report["content_sha256"],
            "evidence_ids": evidence_ids,
            "cleaning_applied": applied,
            "saved_charts": state.get("saved_charts", []),
            "missingness_summary": state.get("missingness_summary"),
            "profile_summary": prof,
            "narration": {
                k: narr[k]
                for k in (
                    "source",
                    "tier",
                    "verified",
                    "cache_hit",
                    "verification_rejected_llm",
                    "fallback_reason",
                    "evidence_sha256",
                )
            },
        }
        _record_step_once(
            run_id,
            "assemble_report",
            "Created immutable evidence-backed report",
            "completed",
            {"report_id": rep_id, "revision": report["revision"], "sha256": report["content_sha256"]},
            version,
            artifact_id=rep_id,
        )
        _update_run(
            run_id,
            status="completed",
            stage_label="Completed",
            pending_gate=None,
            state=state,
            result=summary,
            report_id=rep_id,
            dataset_version=version,
            completed=True,
        )


def _quality_audit_exists(project_id: str, audit_id: str, version: int) -> bool:
    try:
        with storage.connect() as con:
            if not _table_exists(con, "report_quality_audits_v1"):
                return False
            row = con.execute(
                "SELECT 1 FROM report_quality_audits_v1 "
                "WHERE id=? AND project_id=? AND dataset_version=?",
                (audit_id, project_id, int(version)),
            ).fetchone()
            return row is not None
    except Exception:
        return False


def _report_exists(project_id: str, report_id: str) -> bool:
    try:
        with storage.connect() as con:
            if not _table_exists(con, "reports_v1"):
                return False
            row = con.execute(
                "SELECT 1 FROM reports_v1 WHERE id=? AND project_id=?",
                (report_id, project_id),
            ).fetchone()
            return row is not None
    except Exception:
        return False


def _find_existing_quality_audit(project_id: str, version: int, created_since: str) -> str | None:
    """Recover an already-committed quality audit written just before a hard kill."""
    try:
        with storage.connect() as con:
            if not _table_exists(con, "report_quality_audits_v1"):
                return None
            row = con.execute(
                "SELECT id FROM report_quality_audits_v1 "
                "WHERE project_id=? AND dataset_version=? AND captured_at >= ? "
                "ORDER BY captured_at DESC LIMIT 1",
                (project_id, int(version), created_since),
            ).fetchone()
            return str(row["id"]) if row is not None else None
    except Exception:
        return None


def _find_existing_explore_snapshot(
    project_id: str,
    version: int,
    title: str,
    *,
    x: str,
    y: str | None,
    kind: str,
    aggregation: str,
    bins: int,
    correlation_method: str,
    created_since: str,
) -> str | None:
    """Recover an already-committed Explore snapshot written just before a hard kill."""
    try:
        cfg = saved_analyses._config(x, y, kind, aggregation, bins, correlation_method, [], None)
        config_json = json.dumps(cfg, sort_keys=True, allow_nan=False, separators=(",", ":"))
        with storage.connect() as con:
            if not _table_exists(con, "explore_snapshots_v1"):
                return None
            row = con.execute(
                "SELECT id FROM explore_snapshots_v1 "
                "WHERE project_id=? AND dataset_version=? AND title=? AND configuration_json=? "
                "AND created_at >= ? ORDER BY created_at DESC LIMIT 1",
                (project_id, int(version), title, config_json, created_since),
            ).fetchone()
            return str(row["id"]) if row is not None else None
    except Exception:
        return None


def _find_existing_report(project_id: str, title: str, created_since: str, run_id: str) -> str | None:
    """Recover an already-committed report written just before a hard kill."""
    try:
        with storage.connect() as con:
            if not (_table_exists(con, "reports_v1") and _table_exists(con, "report_revisions_v1")):
                return None
            row = con.execute(
                "SELECT r.id FROM reports_v1 r "
                "JOIN report_revisions_v1 rev ON rev.report_id = r.id "
                "WHERE r.project_id=? AND rev.title=? AND r.created_at >= ? "
                "AND NOT EXISTS ("
                "  SELECT 1 FROM master_runs_v1 mr WHERE mr.report_id = r.id AND mr.id != ?"
                ") "
                "ORDER BY r.created_at DESC LIMIT 1",
                (project_id, title, created_since, run_id),
            ).fetchone()
            return str(row["id"]) if row is not None else None
    except Exception:
        return None


def _is_numeric_column(project_id: str, column: str) -> bool:
    try:
        df, _ = quality.current_data(project_id)
        if column not in df.columns:
            return False
        s = df[column]
        return bool(pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s))
    except Exception:
        return False


def _pick_diverse_charts(recs: list[dict[str, Any]], limit: int = 4) -> list[dict[str, Any]]:
    chosen: list[dict[str, Any]] = []
    seen_kinds: set[str] = set()
    for rec in recs:
        kind = str(rec.get("kind") or "auto")
        if kind not in seen_kinds:
            chosen.append(rec)
            seen_kinds.add(kind)
            if len(chosen) >= limit:
                return chosen
    for rec in recs:
        if rec not in chosen:
            chosen.append(rec)
            if len(chosen) >= limit:
                break
    return chosen


def _detect_split_ambiguity(df: pd.DataFrame, target: str) -> dict[str, Any]:
    """Identify temporal or repeated-entity columns that make random splits ambiguous."""
    temporal_cols: list[str] = []
    group_cols: list[str] = []
    for col in df.columns:
        if col == target:
            continue
        s = df[col]
        if quality._temporal_column(col) or pd.api.types.is_datetime64_any_dtype(s):
            temporal_cols.append(str(col))
        elif engine.is_identifier_column(col):
            nunique = int(s.nunique(dropna=True))
            if 1 < nunique < len(df):
                group_cols.append(str(col))
    return {
        "ambiguous": bool(temporal_cols or group_cols),
        "temporal_columns": temporal_cols[:6],
        "group_columns": group_cols[:6],
    }


def _run_master_scientist(run_id: str, cancel_event: threading.Event) -> None:
    """Master Scientist pipeline: profile -> target gate -> preflight (A3) -> CV -> lock (A2) -> holdout & report."""
    run = get_run(run_id)
    if run is None:
        return
    pid = run["project_id"]
    state = dict(run["state"])
    version = int(run["dataset_version"])

    # Step 1: Read-only profile & quality check
    if state.get("next_step") == "profile_and_quality_check":
        _check_cancel(run_id, cancel_event)
        _update_run(run_id, stage_label="Checking dataset readiness")
        df, version = quality.current_data(pid)
        desc = analytics.describe(df, version)
        snap = quality.snapshot(pid)
        state["profile_summary"] = {
            "rows": desc["rows"],
            "columns": len(desc["columns"]),
            "missing_cells": desc["missing_cells"],
            "exact_duplicates": desc["exact_duplicates"],
            "pending_quality_issues": sum(1 for i in snap["issues"] if i.get("decision") == "pending"),
        }
        state["next_step"] = "target_discovery"
        _record_step(
            run_id,
            "profile_and_quality_check",
            "Read-only dataset & quality check",
            "completed",
            state["profile_summary"],
            version,
        )
        _update_run(run_id, dataset_version=version, state=state)

    # Step 2: Target discovery — ALWAYS pauses for explicit user target selection (never auto-trains)
    if state.get("next_step") == "target_discovery":
        _check_cancel(run_id, cancel_event)
        _update_run(run_id, stage_label="Ranking target opportunities")
        df, version = quality.current_data(pid)
        user_contexts = storage.list_target_contexts(pid) if hasattr(storage, "list_target_contexts") else {}
        overview = target_opportunities.recommend(df, version, user_contexts=user_contexts)
        gate_payload = {
            "gate_type": "target_selection",
            "dataset_version": version,
            "automatic_target_selection": False,
            "abstained": bool(overview.get("abstained")),
            "abstention_reason": overview.get("abstention_reason"),
            "suggestions": overview.get("suggestions", []),
            "other_reviewable": overview.get("other_reviewable", []),
            "blocked_examples": overview.get("blocked_examples", []),
            "all_columns": [str(c) for c in df.columns],
            "options": ["select_target", "abstain"],
        }
        _update_run(
            run_id,
            status="waiting_for_approval",
            stage_label="Waiting for explicit target selection",
            pending_gate=gate_payload,
            state=state,
            dataset_version=version,
        )
        return

    # Step 3: Feature & split governance (Policy A3)
    if state.get("next_step") == "feature_and_split_governance":
        _check_cancel(run_id, cancel_event)
        _update_run(run_id, stage_label="Checking split strategy and feature risks")
        df, version = quality.current_data(pid)
        selection = dict(state["target_selection"])
        target = selection["target"]
        task = selection["task"]
        prep = engine.preparation(df, target)
        high_risk = sorted(set(prep.get("high_risk_features", [])))
        user_excluded = set(selection.get("excluded_features") or [])
        requested_include_risk = sorted(set(selection.get("requested_high_risk") or []))

        # Auto-exclude high-risk, constant, and all-missing predictors by default (Policy A3).
        auto_excluded: list[dict[str, str]] = []
        excluded_set = set(user_excluded)
        for col in df.columns:
            if col == target:
                continue
            s = df[col]
            if col in high_risk and col not in requested_include_risk:
                excluded_set.add(col)
                auto_excluded.append({"column": str(col), "reason": "high_risk_identifier_or_leakage"})
            elif s.isna().all():
                excluded_set.add(col)
                auto_excluded.append({"column": str(col), "reason": "all_missing"})
            elif s.nunique(dropna=True) <= 1:
                excluded_set.add(col)
                auto_excluded.append({"column": str(col), "reason": "constant"})
            elif (
                (pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s))
                and len(s.dropna()) >= 10
                and s.nunique(dropna=True) > 0.95 * len(s.dropna())
                and col not in requested_include_risk
            ):
                excluded_set.add(col)
                auto_excluded.append({"column": str(col), "reason": "high_cardinality_text"})

        split_info = _detect_split_ambiguity(df, target)
        split_confirmed = bool(selection.get("split_confirmed"))
        risk_acknowledged = bool(selection.get("acknowledge_feature_risks"))
        needs_preflight = (
            (split_info["ambiguous"] and not split_confirmed)
            or (bool(requested_include_risk) and not risk_acknowledged)
        )
        models = COMPACT_CLASS_MODELS if task == "classification" else COMPACT_REG_MODELS

        if needs_preflight:
            remaining = [str(c) for c in df.columns if c != target and c not in excluded_set]
            timing_review = target_timing_review.review_prediction_context(df.columns, target, None)
            gate_payload = {
                "gate_type": "preflight_plan",
                "dataset_version": version,
                "policy": "A3_auto_exclude_pause_on_ambiguity",
                "target": target,
                "task": task,
                "split_ambiguity": split_info,
                "suggested_split_strategy": selection.get("split_strategy") or "random",
                "suggested_split_column": selection.get("split_column"),
                "auto_excluded": auto_excluded,
                "active_features": remaining,
                "requested_high_risk": requested_include_risk,
                "candidate_models": models,
                "timing_review": timing_review,
                "options": ["confirm_preflight", "abstain"],
            }
            _update_run(
                run_id,
                status="waiting_for_approval",
                stage_label="Waiting for split & feature confirmation",
                pending_gate=gate_payload,
                state=state,
                dataset_version=version,
            )
            return

        split_strategy = selection.get("split_strategy") or "random"
        split_column = selection.get("split_column") if split_strategy != "random" else None
        effective_excluded = sorted(
            set(excluded_set) | ({split_column} if split_column else set())
        )
        state["training_plan"] = {
            "target": target,
            "task": task,
            "split_strategy": split_strategy,
            "split_column": split_column,
            "excluded_features": effective_excluded,
            "auto_excluded": auto_excluded,
            "models": models,
            "acknowledge_feature_risks": risk_acknowledged,
        }
        state["next_step"] = "bounded_cv_training"
        _record_step(
            run_id,
            "feature_and_split_governance",
            "Verified split policy and feature exclusions",
            "completed",
            {
                "target": target,
                "task": task,
                "split_strategy": split_strategy,
                "split_column": split_column,
                "auto_excluded_count": len(auto_excluded),
                "models": models,
            },
            version,
        )
        _update_run(run_id, state=state, dataset_version=version)

    # Step 4: Bounded CV training under the active heavy-lane lease
    if state.get("next_step") == "bounded_cv_training":
        _check_cancel(run_id, cancel_event)
        if not _preflight_or_defer(run_id, "master_scientist"):
            return
        _update_run(run_id, stage_label="Running bounded cross-validation")
        df, version = quality.current_data(pid)
        plan = dict(state["training_plan"])
        fit_excluded = list(dict.fromkeys([
            *plan["excluded_features"],
            *([plan["split_column"]] if plan["split_strategy"] != "random" and plan["split_column"] else []),
        ]))
        engine.validate_config(
            df,
            plan["target"],
            fit_excluded,
            plan["models"],
            plan["task"],
            categorical_imputation="most_frequent",
        )
        config = {
            "target": plan["target"],
            "task": plan["task"],
            "excluded": plan["excluded_features"],
            "models": plan["models"],
            "quality_version": version,
            "split_strategy": plan["split_strategy"],
            "split_column": plan["split_column"],
            "acknowledge_feature_risks": bool(plan.get("acknowledge_feature_risks")),
            "numeric_imputation": "median",
            "categorical_imputation": "most_frequent",
            "reviewed_high_risk_features": [],
            "max_duration_seconds": None,
        }
        # Reuse a completed CV experiment on resume instead of creating a duplicate.
        existing_eid = state.get("experiment_id") or run.get("experiment_id")
        reused_exp = None
        if existing_eid:
            cand = storage.get_experiment(str(existing_eid))
            if cand is not None:
                if (
                    cand.get("status") == "completed"
                    and int(cand.get("config", {}).get("quality_version", -1)) == version
                    and isinstance(cand.get("results"), dict)
                ):
                    reused_exp = cand
                elif cand.get("status") in ("queued", "running"):
                    try:
                        storage.finish_interrupted_experiment(str(existing_eid), "failed")
                    except Exception:
                        pass

        if reused_exp is not None:
            eid = str(reused_exp["id"])
            exp = reused_exp
        else:
            # Reserve/create experiment row directly; worker already holds heavy_lane lease.
            eid = storage.new_experiment_with_capacity(
                pid, config, expected_quality_version=version
            )
            state["experiment_id"] = eid
            _update_run(run_id, state=state, experiment_id=eid, dataset_version=version)
            try:
                if not storage.claim_queued_experiment(eid):
                    raise RuntimeError("Experiment could not be claimed for Master Scientist run.")
                source_sha256 = storage.model_training_source(eid, pid, config)
                storage.advance_running_experiment(
                    eid, "training_models", "Master Scientist bounded cross-validation in progress."
                )

                def _stop_check() -> None:
                    if cancel_event.is_set():
                        storage.request_training_cancel(eid)
                        raise storage.TrainingInterrupted("cancelled")
                    storage.check_training_interruption(eid)

                result, pipes, x_test, y_test = engine.run_training(
                    df,
                    target=config["target"],
                    excluded=config["excluded"],
                    models=config["models"],
                    task=config["task"],
                    split_strategy=config["split_strategy"],
                    split_column=config["split_column"],
                    stop_check=_stop_check,
                    numeric_imputation=config["numeric_imputation"],
                    categorical_imputation=config["categorical_imputation"],
                )
                storage.advance_running_experiment(
                    eid, "saving_artifacts", "Saving fitted pipelines and untouched holdout split."
                )
                model_artifacts.publish(eid, config, source_sha256, result, pipes, (x_test, y_test))
            except storage.TrainingInterrupted as exc:
                storage.finish_interrupted_experiment(eid, exc.status)
                raise
            except Exception as exc:
                storage.finish_running_experiment(eid, "failed", error=f"{type(exc).__name__}: {str(exc)[:600]}")
                raise

            exp = storage.get_experiment(eid)
        leaderboard = _build_leaderboard(exp["results"])
        state["leaderboard"] = leaderboard
        state["next_step"] = "model_selection_gate"
        _record_step_once(
            run_id,
            "bounded_cv_training",
            "Completed development cross-validation",
            "completed",
            {
                "experiment_id": eid,
                "ready_models": sum(1 for m in leaderboard["models"] if m["status"] == "ready"),
                "recommended_model": leaderboard["recommended_model"],
                "beats_dev_baseline": leaderboard["beats_dev_baseline"],
                "baseline_cv": leaderboard["baseline_cv"],
            },
            version,
            artifact_id=eid,
        )
        _update_run(run_id, state=state, experiment_id=eid, dataset_version=version)

    # Step 5: Model selection & holdout lock gate (Policy A2) — ALWAYS pauses before holdout
    if state.get("next_step") == "model_selection_gate":
        _check_cancel(run_id, cancel_event)
        lb = state["leaderboard"]
        gate_payload = {
            "gate_type": "model_selection",
            "dataset_version": version,
            "policy": "A2_pause_after_cv_for_user_lock",
            "experiment_id": state["experiment_id"],
            "task": lb["task"],
            "metric_label": lb["metric_label"],
            "baseline_cv": lb["baseline_cv"],
            "recommended_model": lb["recommended_model"],
            "beats_dev_baseline": lb["beats_dev_baseline"],
            "models": lb["models"],
            "holdout_evaluated": False,
            "warning": (
                None if lb["beats_dev_baseline"]
                else "No candidate model outperformed the simple development baseline. Review before evaluating holdout."
            ),
            "options": ["confirm_holdout", "stop_without_holdout"],
        }
        _update_run(
            run_id,
            status="waiting_for_approval",
            stage_label="Waiting for model selection to lock holdout",
            pending_gate=gate_payload,
            state=state,
            dataset_version=version,
        )
        return

    # Step 6: One-time untouched holdout evaluation & immutable report (crash-safe / idempotent)
    if state.get("next_step") == "holdout_evaluation_and_report":
        _check_cancel(run_id, cancel_event)
        _update_run(run_id, stage_label="Evaluating untouched holdout and assembling report")
        eid = state["experiment_id"]
        model_key = state["confirmed_model_key"]
        stale_now, _ = _is_stale(pid, version)
        if stale_now:
            _update_run(
                run_id,
                status="stale",
                stage_label="Dataset version changed (stale)",
                pending_gate=None,
                stop_reason="Working dataset changed before holdout evaluation. Start a new run.",
                completed=True,
            )
            return
        exp = storage.get_experiment(eid)
        if exp is None:
            raise MasterWorkflowError("Linked experiment not found", 404)
        if int(exp.get("config", {}).get("quality_version", -1)) != version:
            _update_run(
                run_id,
                status="stale",
                stage_label="Dataset version changed (stale)",
                pending_gate=None,
                stop_reason="Experiment dataset version no longer matches workflow version.",
                completed=True,
            )
            return
        if exp["selected_model"]:
            if exp["selected_model"] != model_key:
                raise MasterWorkflowError(
                    "Holdout evaluation was already executed for a different model.", 409
                )
            if not exp["final_results"]:
                raise MasterWorkflowError(
                    "Holdout evaluation record is incomplete for the locked model.", 409
                )
            # Crash happened after holdout lock and before report persistence; reuse locked metrics.
            metrics = exp["final_results"]
        else:
            model, (x_test, y_test) = model_artifacts.load_verified(exp, model_key, holdout=True)
            predictions = model.predict(x_test)
            prob = None
            if exp["results"]["task"] == "classification" and hasattr(model, "predict_proba"):
                if len(model.named_steps["model"].classes_) == 2:
                    prob = model.predict_proba(x_test)[:, 1]
            metrics = engine.model_report(exp["results"]["task"], y_test, predictions, prob)
            metrics["sample_count"] = len(y_test)
            metrics["target"] = exp["config"]["target"]
            metrics["evaluation_rows"] = [
                {"actual": engine.native(a), "predicted": engine.native(b)}
                for a, b in list(zip(y_test, predictions))[:120]
            ]
            metrics["baseline_cv"] = exp["results"]["baseline_cv"]
            metrics["cv_score"] = next(
                (m.get("cv_metric") for m in exp["results"]["models"] if m["key"] == model_key),
                None,
            )
            if "baseline_reference" in exp["results"]:
                baseline_test = engine.heldout_baseline_metric(
                    exp["results"]["task"], y_test, exp["results"]["baseline_reference"]
                )
                metric_key = "f1_macro" if exp["results"]["task"] == "classification" else "mae"
                metrics["baseline_test_metric"] = baseline_test
                metrics["baseline_test_label"] = "Macro F1" if exp["results"]["task"] == "classification" else "MAE"
                metrics["beats_heldout_baseline"] = bool(
                    metrics[metric_key] > baseline_test
                    if exp["results"]["task"] == "classification"
                    else metrics[metric_key] < baseline_test
                )
            metrics["reliability"] = engine.reliability_report(exp["results"], metrics, model_key)
            saved_sel = storage.select_model(eid, model_key, metrics)
            if not saved_sel:
                raise MasterWorkflowError("Model was already selected for this experiment.", 409)

        audit_id = state.get("quality_audit_id")
        if audit_id and _quality_audit_exists(pid, str(audit_id), version):
            audit_id = str(audit_id)
        else:
            existing_audit = _find_existing_quality_audit(pid, version, str(run["created_at"]))
            if existing_audit:
                audit_id = existing_audit
            else:
                audit = reports.capture_quality(pid, version)
                audit_id = str(audit["id"])
            state["quality_audit_id"] = audit_id
            _update_run(run_id, state=state, dataset_version=version)
        project = storage.get_project(pid)
        proj_name = (project["name"] if project else "Dataset").replace("_", " ")
        plan = state["training_plan"]
        primary_key = "f1_macro" if exp["results"]["task"] == "classification" else "mae"
        narrative = "\n\n".join([
            f"Master Scientist report for {proj_name} (working dataset v{version}).",
            (
                f"Target: {plan['target']} ({plan['task']}). "
                f"Split strategy: {plan['split_strategy']}"
                + (f" ({plan['split_column']})" if plan.get("split_column") else "")
                + f". Seed: {engine.SEED}."
            ),
            (
                f"Selected model: {model_key} (explicitly confirmed before one-time holdout evaluation). "
                f"Held-out {primary_key}: {metrics.get(primary_key)}. "
                f"Outperforms held-out baseline: {metrics.get('beats_heldout_baseline')}."
            ),
            (
                f"Auto-excluded high-risk/invalid features: {len(plan.get('auto_excluded', []))}. "
                f"Reliability: {metrics.get('reliability', {}).get('message', 'Review before use.')}"
            ),
        ])[:6000]
        narration_evidence = {
            "dataset_version": version,
            "seed": engine.SEED,
            "target": plan["target"],
            "task": plan["task"],
            "split_strategy": plan["split_strategy"],
            "split_column": plan.get("split_column"),
            "selected_model": model_key,
            "primary_metric_key": primary_key,
            "primary_metric_value": metrics.get(primary_key),
            "baseline_cv": metrics.get("baseline_cv"),
            "baseline_test_metric": metrics.get("baseline_test_metric"),
            "beats_heldout_baseline": metrics.get("beats_heldout_baseline"),
            "auto_excluded_count": len(plan.get("auto_excluded", [])),
            "reliability_level": (metrics.get("reliability") or {}).get("level"),
        }
        narr = ai_orchestrator.narrate_master_report(
            project_id=pid,
            mode="master_scientist",
            dataset_version=version,
            evidence_bundle=narration_evidence,
            deterministic_narrative=narrative,
            owns_heavy_lane=True,
        )
        rep_title = f"Master Scientist Report — {plan['target']} ({proj_name}, v{version})"[:180]
        existing_rep_id = state.get("report_id") or run.get("report_id")
        if existing_rep_id and _report_exists(pid, str(existing_rep_id)):
            report = reports.load(str(existing_rep_id))
        else:
            found_rep_id = _find_existing_report(pid, rep_title, str(run["created_at"]), run_id)
            if found_rep_id:
                report = reports.load(found_rep_id)
            else:
                report = reports.save(
                    pid,
                    title=rep_title,
                    narrative=str(narr["narrative"])[:6000],
                    evidence_ids=[audit_id, eid],
                    report_id=str(existing_rep_id) if existing_rep_id else None,
                )
        rep_id = str(report["id"])
        state["report_id"] = rep_id
        ledger = {
            "experiment_id": eid,
            "dataset_version": version,
            "seed": engine.SEED,
            "target": plan["target"],
            "task": plan["task"],
            "split_strategy": plan["split_strategy"],
            "split_column": plan.get("split_column"),
            "excluded_features": plan["excluded_features"],
            "auto_excluded": plan.get("auto_excluded", []),
            "selected_model": model_key,
            "holdout_evaluated": True,
            "beats_heldout_baseline": metrics.get("beats_heldout_baseline"),
            "primary_metric": {primary_key: metrics.get(primary_key)},
            "reliability": metrics.get("reliability"),
            "quality_audit_id": audit_id,
            "report_id": rep_id,
            "report_revision": report["revision"],
            "report_sha256": report["content_sha256"],
        }
        summary = {
            "mode": "master_scientist",
            "abstained": False,
            "holdout_evaluated": True,
            "dataset_version": version,
            "experiment_id": eid,
            "report_id": rep_id,
            "report_revision": report["revision"],
            "report_sha256": report["content_sha256"],
            "selected_model": model_key,
            "ledger": ledger,
            "narration": {
                k: narr[k]
                for k in (
                    "source",
                    "tier",
                    "verified",
                    "cache_hit",
                    "verification_rejected_llm",
                    "fallback_reason",
                    "evidence_sha256",
                )
            },
        }
        _record_step_once(
            run_id,
            "holdout_evaluation_and_report",
            "Locked holdout evaluation & assembled report",
            "completed",
            {"report_id": rep_id, "selected_model": model_key, "sha256": report["content_sha256"]},
            version,
            artifact_id=rep_id,
        )
        _update_run(
            run_id,
            status="completed",
            stage_label="Completed",
            pending_gate=None,
            state=state,
            result=summary,
            report_id=rep_id,
            experiment_id=eid,
            dataset_version=version,
            completed=True,
        )


def _build_leaderboard(results: dict[str, Any]) -> dict[str, Any]:
    task = results["task"]
    higher_is_better = task == "classification"
    baseline_cv = results.get("baseline_cv")
    ready = [m for m in results.get("models", []) if m.get("status") == "ready" and m.get("cv_metric") is not None]
    ready_sorted = sorted(
        ready,
        key=lambda m: float(m["cv_metric"]),
        reverse=higher_is_better,
    )
    recommended = ready_sorted[0]["key"] if ready_sorted else None
    beats = False
    if recommended and baseline_cv is not None:
        top_score = float(ready_sorted[0]["cv_metric"])
        beats = (top_score > float(baseline_cv)) if higher_is_better else (top_score < float(baseline_cv))
    return {
        "task": task,
        "metric_label": "Macro F1" if task == "classification" else "MAE",
        "baseline_cv": baseline_cv,
        "recommended_model": recommended,
        "beats_dev_baseline": beats,
        "models": [
            {
                "key": m["key"],
                "label": m.get("label", m["key"]),
                "status": m.get("status"),
                "cv_metric": m.get("cv_metric"),
                "error": m.get("error"),
            }
            for m in results.get("models", [])
        ],
    }


def respond_gate(run_id: str, payload: dict[str, Any], *, spawn_worker: bool = True) -> dict[str, Any]:
    """Handle an explicit user decision at a paused Master workflow gate."""
    init()
    run = get_run(run_id)
    if run is None:
        raise MasterWorkflowError("Master workflow run not found", 404)
    _require_project_active(run["project_id"])
    if run["status"] != "waiting_for_approval" or not run.get("pending_gate"):
        raise MasterWorkflowError("Workflow is not waiting for an approval decision.", 409)
    if run["is_stale"]:
        _update_run(
            run_id,
            status="stale",
            stage_label="Dataset version changed (stale)",
            pending_gate=None,
            stop_reason="Dataset changed outside this workflow. Start a new run.",
            completed=True,
        )
        raise MasterWorkflowError("Dataset changed since this workflow started. Start a new run.", 409)

    gate = run["pending_gate"]
    gate_type = gate.get("gate_type")
    action = str(payload.get("action") or "").strip()
    state = dict(run["state"])
    pid = run["project_id"]
    version = int(run["dataset_version"])

    if gate_type == "cleaning_approval":
        if action == "continue_unchanged":
            _record_step(
                run_id,
                "cleaning_gate_decision",
                "User continued without applying changes",
                "completed",
                {"action": "continue_unchanged", "dataset_version": version},
                version,
            )
            state["next_step"] = "capture_quality_audit"
        elif action == "apply_proposals":
            applied = list(state.get("cleaning_applied", []))
            if payload.get("apply_safe_fixes"):
                req = quality_approvals.ProposalRequest(operation="autopilot", expected_version=version)
                pv = quality_approvals.prepare(pid, req)
                cm = quality_approvals.commit(
                    pid,
                    quality_approvals.ApprovalCommit(
                        proposal_id=pv["proposal_id"], proposal_hash=pv["proposal_hash"]
                    ),
                )
                version = int(cm["version"])
                applied.append({"mode": "user_approved_safe_fixes", "changed_cells": pv.get("changed_cells", 0), "new_version": version})
            for issue_id in payload.get("approve_issue_ids") or []:
                req = quality_approvals.ProposalRequest(
                    operation="approve", expected_version=version, issue_id=str(issue_id)
                )
                pv = quality_approvals.prepare(pid, req)
                cm = quality_approvals.commit(
                    pid,
                    quality_approvals.ApprovalCommit(
                        proposal_id=pv["proposal_id"], proposal_hash=pv["proposal_hash"]
                    ),
                )
                version = int(cm["version"])
                applied.append({"mode": "user_approved_issue", "issue_id": str(issue_id), "changed_cells": pv.get("changed_cells", 0), "new_version": version})
            for imp in payload.get("impute_columns") or []:
                req = quality_approvals.ProposalRequest(
                    operation="impute",
                    expected_version=version,
                    issue_id=str(imp["issue_id"]),
                    column=str(imp["column"]),
                    strategy="median",
                )
                pv = quality_approvals.prepare(pid, req)
                cm = quality_approvals.commit(
                    pid,
                    quality_approvals.ApprovalCommit(
                        proposal_id=pv["proposal_id"], proposal_hash=pv["proposal_hash"]
                    ),
                )
                version = int(cm["version"])
                applied.append({"mode": "user_approved_impute", "column": str(imp["column"]), "changed_cells": pv.get("changed_cells", 0), "new_version": version})
            state["cleaning_applied"] = applied
            _record_step(
                run_id,
                "cleaning_gate_decision",
                "User approved cleaning changes",
                "completed",
                {"action": "apply_proposals", "commits": len(applied), "dataset_version": version},
                version,
            )
            state["next_step"] = "capture_quality_audit"
        else:
            raise MasterWorkflowError(f"Unsupported cleaning gate action: {action!r}", 422)

    elif gate_type == "target_selection":
        if action == "abstain":
            reason = str(payload.get("reason") or gate.get("abstention_reason") or "User declined predictive target selection.")
            _record_step(
                run_id,
                "target_selection_abstain",
                "Abstained from predictive modelling",
                "completed",
                {"abstained": True, "reason": reason},
                version,
            )
            _update_run(
                run_id,
                status="completed",
                stage_label="Completed (abstained — no model trained)",
                pending_gate=None,
                state=state,
                result={
                    "mode": "master_scientist",
                    "abstained": True,
                    "reason": reason,
                    "recommendation": "Use Master Analyst for descriptive exploration.",
                    "experiment_id": None,
                },
                completed=True,
            )
            return get_run(run_id)  # type: ignore[return-value]
        if action != "select_target":
            raise MasterWorkflowError(f"Unsupported target selection action: {action!r}", 422)
        target = str(payload.get("target") or "").strip()
        df, version = quality.current_data(pid)
        if not target or target not in df.columns:
            raise MasterWorkflowError("Select an existing target column from the working dataset.", 422)
        if engine.is_identifier_column(target):
            raise MasterWorkflowError(
                f"Column {target!r} resembles an identifier and cannot be trained as a supervised target.", 422
            )
        series = df[target].dropna()
        if series.nunique() < 2:
            raise MasterWorkflowError(
                f"Column {target!r} has fewer than 2 distinct non-missing values and cannot be modelled.", 422
            )
        requested_task = payload.get("task")
        task = requested_task if requested_task in ("classification", "regression") else engine.infer_task(df[target])
        if task == "classification" and int(series.value_counts().min()) < 2:
            raise MasterWorkflowError(
                f"Classification target {target!r} has a rare class with fewer than 2 rows.", 422
            )
        split_strategy = payload.get("split_strategy")
        split_confirmed = False
        if split_strategy in ("random", "group", "time"):
            if split_strategy == "random":
                split_confirmed = bool(payload.get("acknowledge_random_split"))
            else:
                if not payload.get("split_column") or payload.get("split_column") not in df.columns:
                    raise MasterWorkflowError("Choose a valid group or date split column.", 422)
                if payload.get("split_column") == target:
                    raise MasterWorkflowError("Split column cannot be the same as the target.", 422)
                split_confirmed = True
        state["target_selection"] = {
            "target": target,
            "task": task,
            "split_strategy": split_strategy or "random",
            "split_column": payload.get("split_column"),
            "split_confirmed": split_confirmed,
            "excluded_features": list(payload.get("excluded_features") or []),
            "requested_high_risk": list(payload.get("requested_high_risk") or []),
            "acknowledge_feature_risks": bool(payload.get("acknowledge_feature_risks")),
        }
        _record_step(
            run_id,
            "target_selection",
            f"User selected target '{target}'",
            "completed",
            {"target": target, "task": task},
            version,
        )
        state["next_step"] = "feature_and_split_governance"

    elif gate_type == "preflight_plan":
        if action == "abstain":
            _update_run(
                run_id,
                status="completed",
                stage_label="Completed (stopped at pre-flight review)",
                pending_gate=None,
                state=state,
                result={"mode": "master_scientist", "abstained": True, "reason": "Stopped during split/feature pre-flight review.", "experiment_id": None},
                completed=True,
            )
            return get_run(run_id)  # type: ignore[return-value]
        if action != "confirm_preflight":
            raise MasterWorkflowError(f"Unsupported pre-flight action: {action!r}", 422)
        df, version = quality.current_data(pid)
        sel = dict(state["target_selection"])
        split_strategy = str(payload.get("split_strategy") or "random")
        if split_strategy not in ("random", "group", "time"):
            raise MasterWorkflowError("Choose random, group, or time validation.", 422)
        split_column = payload.get("split_column")
        if split_strategy == "random" and not payload.get("acknowledge_random_split"):
            raise MasterWorkflowError("Confirm that a random split is appropriate for this dataset.", 422)
        if split_strategy != "random":
            if not split_column or split_column not in df.columns or split_column == sel["target"]:
                raise MasterWorkflowError("Choose a valid split column distinct from the target.", 422)
        sel["split_strategy"] = split_strategy
        sel["split_column"] = split_column if split_strategy != "random" else None
        sel["split_confirmed"] = True
        if payload.get("excluded_features") is not None:
            sel["excluded_features"] = list(payload["excluded_features"])
        if payload.get("acknowledge_feature_risks"):
            sel["acknowledge_feature_risks"] = True
        state["target_selection"] = sel
        _record_step(
            run_id,
            "preflight_confirmed",
            "User confirmed split strategy & feature policy",
            "completed",
            {"split_strategy": split_strategy, "split_column": sel["split_column"]},
            version,
        )
        state["next_step"] = "feature_and_split_governance"

    elif gate_type == "model_selection":
        if action == "stop_without_holdout":
            _record_step(
                run_id,
                "model_selection_stop",
                "User stopped without evaluating holdout",
                "completed",
                {"holdout_evaluated": False},
                version,
            )
            _update_run(
                run_id,
                status="completed",
                stage_label="Completed (holdout untouched)",
                pending_gate=None,
                state=state,
                result={
                    "mode": "master_scientist",
                    "abstained": False,
                    "holdout_evaluated": False,
                    "experiment_id": state.get("experiment_id"),
                    "leaderboard": state.get("leaderboard"),
                },
                experiment_id=state.get("experiment_id"),
                completed=True,
            )
            return get_run(run_id)  # type: ignore[return-value]
        if action != "confirm_holdout":
            raise MasterWorkflowError(f"Unsupported model selection action: {action!r}", 422)
        model_key = str(payload.get("model_key") or "").strip()
        ready_keys = {m["key"] for m in gate.get("models", []) if m.get("status") == "ready"}
        if model_key not in ready_keys:
            raise MasterWorkflowError("Select a successfully cross-validated candidate model.", 422)
        eid = state.get("experiment_id") or gate.get("experiment_id")
        exp = storage.get_experiment(str(eid)) if eid else None
        if exp is None:
            raise MasterWorkflowError("Linked experiment not found.", 404)
        if exp.get("status") != "completed":
            raise MasterWorkflowError("Linked experiment is not completed.", 409)
        if int(exp.get("config", {}).get("quality_version", -1)) != version:
            raise MasterWorkflowError("Experiment dataset version no longer matches workflow version.", 409)
        if exp.get("selected_model") or exp.get("final_results"):
            raise MasterWorkflowError(
                "Holdout evaluation was already locked for this experiment.", 409
            )
        state["confirmed_model_key"] = model_key
        _record_step_once(
            run_id,
            "model_selection_confirmed",
            f"User locked '{model_key}' for holdout evaluation",
            "completed",
            {"model_key": model_key},
            version,
        )
        state["next_step"] = "holdout_evaluation_and_report"
    else:
        raise MasterWorkflowError(f"Unknown workflow gate type: {gate_type!r}", 409)

    lease, active_holder = heavy_lane.try_acquire(
        run["mode"], resource_id=run_id, project_id=pid, run_id=run_id
    )
    if lease is None:
        _update_run(
            run_id,
            status="waiting_for_resources",
            stage_label="Waiting for heavy lane to resume",
            pending_gate=None,
            state=state,
            dataset_version=version,
            stop_reason="Another heavy workload is using the heavy lane. Resume once it completes.",
        )
        return get_run(run_id)  # type: ignore[return-value]

    _update_run(
        run_id,
        status="queued",
        stage_label="Resuming workflow",
        pending_gate=None,
        state=state,
        dataset_version=version,
        stop_reason=None,
    )
    if spawn_worker:
        _spawn_worker(run_id, lease)
    else:
        heavy_lane.release(lease)
    return get_run(run_id)  # type: ignore[return-value]


def resume_run(run_id: str, *, spawn_worker: bool = True) -> dict[str, Any]:
    """Resume a non-stale interrupted, failed, or waiting_for_resources Master run."""
    init()
    run = get_run(run_id)
    if run is None:
        raise MasterWorkflowError("Master workflow run not found", 404)
    _require_project_active(run["project_id"])
    if run["is_stale"]:
        raise MasterWorkflowError("Dataset version changed since this workflow started. Start a new run.", 409)
    if run["status"] not in ("interrupted", "failed", "waiting_for_resources"):
        raise MasterWorkflowError(f"Workflow in status '{run['status']}' cannot be resumed.", 409)
    if _is_thread_alive(run_id):
        raise MasterWorkflowError("Workflow worker is still active.", 409)

    lease, active_holder = heavy_lane.try_acquire(
        run["mode"], resource_id=run_id, project_id=run["project_id"], run_id=run_id
    )
    if lease is None:
        raise MasterWorkflowError(
            "Another heavy workload is currently using the workstation heavy lane.",
            503,
            detail={
                "code": "heavy_lane_busy",
                "active_operation": active_holder,
                "retryable": True,
            },
        )
    _update_run(
        run_id,
        status="queued",
        stage_label="Resuming workflow",
        last_error=None,
        stop_reason=None,
    )
    if spawn_worker:
        _spawn_worker(run_id, lease)
    else:
        heavy_lane.release(lease)
    return get_run(run_id)  # type: ignore[return-value]


def cancel_run(run_id: str) -> dict[str, Any]:
    """Cooperatively cancel a Master run while retaining heavy-lane ownership until settled."""
    init()
    run = get_run(run_id)
    if run is None:
        raise MasterWorkflowError("Master workflow run not found", 404)
    if run["status"] in TERMINAL_STATUSES:
        return {
            "status": "already_finished",
            "settled": True,
            "message": "Workflow already finished and was not modified.",
            "run": run,
        }
    alive = _is_thread_alive(run_id)
    with storage.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        if alive:
            con.execute(
                "UPDATE master_runs_v1 SET cancel_requested=1, status='cancel_requested', "
                "stage_label='Cancellation requested', updated_at=? WHERE id=?",
                (storage.now(), run_id),
            )
        else:
            con.execute(
                "UPDATE master_runs_v1 SET cancel_requested=1, status='cancelled', "
                "stage_label='Cancelled', pending_gate_json=NULL, stop_reason='Cancelled by user.', "
                "completed_at=?, updated_at=? WHERE id=?",
                (storage.now(), storage.now(), run_id),
            )
    if run.get("experiment_id"):
        try:
            storage.request_training_cancel(run["experiment_id"])
        except Exception:
            pass
    if alive:
        with _LOCK:
            ev = _CANCEL_EVENTS.get(run_id)
            if ev is not None:
                ev.set()
        heavy_lane.mark_draining(run["mode"], run_id)
        return {
            "status": "cancellation_requested",
            "settled": False,
            "message": "Cancellation requested. The workflow will stop at its next safe checkpoint and release resources.",
            "run": get_run(run_id),
        }
    heavy_lane.release_if_reserved(run["mode"], run_id)
    return {
        "status": "cancelled",
        "settled": True,
        "message": "Workflow cancelled.",
        "run": get_run(run_id),
    }


def reset_for_tests() -> None:
    """Clear in-memory worker references strictly between tests."""
    with _LOCK:
        _ACTIVE.clear()
        _CANCEL_EVENTS.clear()
