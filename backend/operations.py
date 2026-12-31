"""P5.1 unified durable operation registry over existing SQLite task stores.

Provides a single read-only projection and status normalization contract for
long-running PilotODIN operations (ML training experiments and autonomous ODIN
runs) without introducing duplicate tables, speculative percentages, or ETAs.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

try:
    from . import autonomy, heavy_lane, master_workflows, quality, resource_policy, storage
except ImportError:
    import autonomy, heavy_lane, master_workflows, quality, resource_policy, storage

OPERATION_KINDS = frozenset(("ml_training", "autonomy_run", "master_analyst", "master_scientist"))
CANONICAL_STATUSES = frozenset((
    "queued",
    "running",
    "waiting_for_resources",
    "waiting_for_approval",
    "cancel_requested",
    "completed",
    "failed",
    "cancelled",
    "interrupted",
    "timed_out",
    "unsupported",
    "stale",
))
IN_FLIGHT_STATUSES = frozenset((
    "queued",
    "running",
    "waiting_for_resources",
    "cancel_requested",
))
TERMINAL_STATUSES = frozenset((
    "completed",
    "failed",
    "cancelled",
    "interrupted",
    "timed_out",
    "unsupported",
    "stale",
))

_AUTONOMY_STAGE_LABELS = {
    "queued": "Waiting to start",
    "running": "Running autonomous investigation",
    "waiting_for_resources": "Waiting for local resources",
    "waiting_for_approval": "Waiting for your review",
    "cancel_requested": "Cancellation requested",
    "completed": "Completed",
    "failed": "Failed",
    "cancelled": "Cancelled",
    "interrupted": "Interrupted",
    "needs_review": "Needs your review",
    "ready_for_review": "Ready for your review",
    "needs_approval": "Approval required in Quality",
    "needs_clarification": "Clarification needed",
    "unsupported": "Unsupported request",
    "stale": "Dataset version changed (stale)",
}


def _validate_kind(kind: str) -> str:
    if kind not in OPERATION_KINDS:
        raise ValueError(f"Unsupported operation kind: {kind!r}")
    return kind


def _validate_status(status: str) -> str:
    if status not in CANONICAL_STATUSES:
        raise ValueError(f"Unsupported operation status: {status!r}")
    return status


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts or not isinstance(ts, str):
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _elapsed_seconds(start_iso: str | None, end_iso: str | None, *, is_terminal: bool) -> float | None:
    """Observed elapsed duration only; never an ETA or completion estimate."""
    start = _parse_iso(start_iso)
    if start is None:
        return None
    if is_terminal:
        end = _parse_iso(end_iso)
        if end is None:
            return None
    else:
        end = datetime.now(timezone.utc)
    delta = (end - start).total_seconds()
    return round(max(0.0, delta), 1)


def _table_exists(con, name: str) -> bool:
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def _current_quality_versions(con, project_ids: set[str]) -> dict[str, int]:
    if not project_ids or not _table_exists(con, "quality_state"):
        return {}
    placeholders = ",".join("?" for _ in project_ids)
    rows = con.execute(
        f"SELECT project_id, current_version FROM quality_state "
        f"WHERE project_id IN ({placeholders})",
        tuple(project_ids),
    ).fetchall()
    return {row["project_id"]: int(row["current_version"]) for row in rows}


def _ml_title(config: dict[str, Any]) -> str:
    target = str(config.get("target") or "target").strip() or "target"
    task = str(config.get("task") or "").strip()
    if task:
        return f"Train {task} model for {target}"
    return f"Train model for {target}"


def _build_ml_operation(
    con,
    row,
    *,
    project_name: str,
    current_version: int | None,
) -> dict[str, Any]:
    eid = str(row["id"])
    pid = str(row["project_id"])
    raw_status = str(row["status"])
    try:
        config = json.loads(row["config"]) if row["config"] else {}
    except (TypeError, ValueError):
        config = {}
    if not isinstance(config, dict):
        config = {}
    dataset_version = int(config.get("quality_version", 0) or 0)
    is_stale = (current_version is not None and dataset_version != current_version)

    progress = storage._progress_for(con, eid, raw_status)
    ctrl_row = con.execute(
        "SELECT cancel_requested, deadline_at FROM experiment_run_controls WHERE experiment_id=?",
        (eid,),
    ).fetchone()
    cancel_requested = bool(ctrl_row["cancel_requested"]) if ctrl_row else False
    deadline_at = ctrl_row["deadline_at"] if ctrl_row else None
    control = {
        "cancel_requested": cancel_requested,
        "deadline_at": deadline_at,
        "interruption_is_cooperative": True,
    }

    if raw_status == "running" and cancel_requested:
        status = "cancel_requested"
        stage_label = "Cancellation requested"
        detail = "Waiting for the active training step to reach a safe checkpoint."
    else:
        status = raw_status if raw_status in CANONICAL_STATUSES else "failed"
        stage_label = str(progress.get("label") or status)
        detail = str(progress.get("detail") or "")

    is_terminal = status in TERMINAL_STATUSES
    control["settled"] = is_terminal
    created_at = row["created_at"]
    updated_at = progress.get("updated_at") or created_at
    events = [
        {
            "stage": ev.get("stage"),
            "label": ev.get("label"),
            "detail": ev.get("detail"),
            "at": ev.get("at"),
        }
        for ev in (progress.get("history") or [])
    ]
    can_cancel = raw_status in ("queued", "running") and not cancel_requested

    return {
        "operation_id": f"ml_training:{eid}",
        "id": eid,
        "run_id": eid,
        "kind": "ml_training",
        "title": _ml_title(config),
        "project_id": pid,
        "project_name": project_name,
        "dataset_version": dataset_version,
        "current_version": current_version,
        "is_stale": is_stale,
        "status": status,
        "raw_status": raw_status,
        "stage": str(progress.get("stage") or raw_status),
        "stage_label": stage_label,
        "detail": detail,
        "created_at": created_at,
        "updated_at": updated_at,
        "elapsed_seconds": _elapsed_seconds(created_at, updated_at, is_terminal=is_terminal),
        "step_count": len(events),
        "max_steps": None,
        "events": events,
        "can_cancel": can_cancel,
        "can_resume": False,
        "is_terminal": is_terminal,
        "error": row["error"],
        "control": control,
    }


def _autonomy_title(objective: str | None) -> str:
    text = str(objective or "").strip()
    if not text:
        return "Autonomous investigation"
    compact = " ".join(text.split())
    if len(compact) <= 72:
        return f"Investigate: {compact}"
    return f"Investigate: {compact[:69]}..."


def _build_autonomy_operation(
    run_row: dict[str, Any],
    *,
    objective: str | None,
    project_name: str,
    current_version: int | None,
) -> dict[str, Any]:
    run_id = str(run_row["id"])
    inv_id = str(run_row["investigation_id"])
    pid = str(run_row["project_id"])
    raw_status = str(run_row["status"])
    dataset_version = int(run_row.get("dataset_version", 0) or 0)
    is_stale = bool(run_row.get("stale")) or (
        current_version is not None and dataset_version != current_version
    )

    worker_alive = autonomy.is_worker_alive(run_id) or heavy_lane.is_holding("autonomy_run", inv_id)
    control: dict[str, Any] | None = None

    if raw_status == "cancelled" and worker_alive:
        status = "cancel_requested"
        control = {
            "cancel_requested": True,
            "deadline_at": None,
            "interruption_is_cooperative": True,
            "settled": False,
        }
    elif raw_status == "cancelled":
        status = "cancelled"
        control = {
            "cancel_requested": True,
            "deadline_at": None,
            "interruption_is_cooperative": True,
            "settled": True,
        }
    elif raw_status in ("needs_review", "ready_for_review", "needs_approval", "needs_clarification"):
        status = "waiting_for_approval"
    elif raw_status == "unsupported":
        status = "unsupported"
    elif raw_status == "stale":
        status = "stale"
        is_stale = True
    elif raw_status in CANONICAL_STATUSES:
        status = raw_status
    else:
        status = "failed"

    is_terminal = status in TERMINAL_STATUSES
    steps = run_row.get("steps") or []
    events: list[dict[str, Any]] = []
    for step in steps:
        proposal = step.get("proposal") or {}
        tool = proposal.get("tool")
        intent = step.get("intent") or "step"
        reason = str(proposal.get("reason") or "").strip()
        label = (
            f"Step {step.get('ordinal')}: {tool}"
            if tool and tool != "none"
            else f"Step {step.get('ordinal')}: {intent}"
        )
        events.append({
            "stage": str(step.get("status") or intent),
            "label": label,
            "detail": reason or str(intent),
            "at": step.get("created_at"),
        })

    if status == "cancel_requested":
        stage_label = "Cancellation requested"
        detail = "Waiting for the active investigation step to finish and release resources."
    else:
        stage_label = _AUTONOMY_STAGE_LABELS.get(raw_status) or _AUTONOMY_STAGE_LABELS.get(status) or raw_status
        stop_reason = run_row.get("stop_reason")
        last_error = run_row.get("last_error")
        detail = str(stop_reason or last_error or (events[-1]["detail"] if events else stage_label))
    last_error = run_row.get("last_error")
    created_at = run_row.get("created_at")
    updated_at = run_row.get("updated_at") or created_at

    can_cancel = raw_status in ("queued", "running", "waiting_for_resources")
    # Match autonomy.resume() exactly: waiting_for_resources cannot be resumed,
    # while non-stale failed/interrupted/needs_review runs can.
    can_resume = (not is_stale) and raw_status in ("interrupted", "failed", "needs_review")

    return {
        "operation_id": f"autonomy_run:{inv_id}",
        "id": inv_id,
        "run_id": run_id,
        "kind": "autonomy_run",
        "title": _autonomy_title(objective),
        "project_id": pid,
        "project_name": project_name,
        "dataset_version": dataset_version,
        "current_version": current_version,
        "is_stale": is_stale,
        "status": status,
        "raw_status": raw_status,
        "stage": raw_status,
        "stage_label": stage_label,
        "detail": detail,
        "created_at": created_at,
        "updated_at": updated_at,
        "elapsed_seconds": _elapsed_seconds(created_at, updated_at, is_terminal=is_terminal),
        "step_count": len(steps),
        "max_steps": int(run_row["max_steps"]) if run_row.get("max_steps") is not None else None,
        "events": events,
        "can_cancel": can_cancel,
        "can_resume": can_resume,
        "is_terminal": is_terminal,
        "error": last_error,
        "control": control,
    }


def _build_master_operation(
    run_row: dict[str, Any],
    *,
    project_name: str,
    current_version: int | None,
) -> dict[str, Any]:
    rid = str(run_row["id"])
    pid = str(run_row["project_id"])
    mode = str(run_row["mode"])
    raw_status = str(run_row["status"])
    dataset_version = int(run_row.get("dataset_version", 0) or 0)
    is_stale = bool(run_row.get("is_stale")) or (current_version is not None and dataset_version != current_version)
    status = raw_status if raw_status in CANONICAL_STATUSES else "failed"
    is_terminal = status in TERMINAL_STATUSES
    created_at = run_row.get("created_at")
    updated_at = run_row.get("updated_at") or created_at
    completed_at = run_row.get("completed_at")
    draining = bool(run_row.get("draining"))
    cancel_requested = bool(run_row.get("cancel_requested"))
    worker_alive = bool(run_row.get("worker_alive"))
    steps = run_row.get("steps") or []
    events = [
        {
            "ordinal": int(s["ordinal"]),
            "label": str(s["title"]),
            "status": str(s["status"]),
            "created_at": s["created_at"],
        }
        for s in steps[-8:]
    ]
    can_cancel = (not is_terminal) and (status in IN_FLIGHT_STATUSES or status == "waiting_for_approval")
    can_resume = (not is_stale) and status in ("interrupted", "failed", "waiting_for_resources")
    mode_label = "Master Analyst" if mode == "master_analyst" else "Master Scientist"
    clean_proj = project_name.replace("_", " ")
    return {
        "operation_id": f"{mode}:{rid}",
        "id": rid,
        "run_id": rid,
        "kind": mode,
        "title": f"{mode_label} — {clean_proj}",
        "project_id": pid,
        "project_name": project_name,
        "dataset_version": dataset_version,
        "current_version": current_version,
        "is_stale": is_stale,
        "status": status,
        "raw_status": raw_status,
        "stage": raw_status,
        "stage_label": str(run_row.get("stage_label") or status),
        "detail": run_row.get("stop_reason") or run_row.get("last_error"),
        "created_at": created_at,
        "updated_at": completed_at if is_terminal and completed_at else updated_at,
        "elapsed_seconds": _elapsed_seconds(
            created_at,
            completed_at if is_terminal and completed_at else updated_at,
            is_terminal=is_terminal,
        ),
        "step_count": len(steps),
        "max_steps": 5 if mode == "master_analyst" else 6,
        "events": events,
        "can_cancel": can_cancel,
        "can_resume": can_resume,
        "is_terminal": is_terminal,
        "error": run_row.get("last_error"),
        "control": {
            "cancel_requested": cancel_requested,
            "settled": not (worker_alive or draining),
            "draining": draining,
        },
        "report_id": run_row.get("report_id"),
        "experiment_id": run_row.get("experiment_id"),
    }


def _active_heavy_summary(items: list[dict[str, Any]]) -> dict[str, Any] | None:
    priority = ("running", "cancel_requested", "queued", "waiting_for_resources")
    for wanted in priority:
        for item in items:
            if item["status"] == wanted:
                return {
                    "operation_id": item["operation_id"],
                    "kind": item["kind"],
                    "id": item["id"],
                    "project_id": item["project_id"],
                    "status": item["status"],
                    "title": item["title"],
                }
    return None


def active_ml_experiment() -> dict[str, Any] | None:
    """Return the oldest queued or running ML training experiment, if any."""
    with storage.connect() as con:
        if not _table_exists(con, "experiments"):
            return None
        row = con.execute(
            "SELECT id, project_id, status FROM experiments "
            "WHERE status IN ('queued','running') "
            "ORDER BY created_at ASC, rowid ASC LIMIT 1"
        ).fetchone()
    if row is None:
        return None
    eid = str(row["id"])
    return {
        "operation_id": f"ml_training:{eid}",
        "kind": "ml_training",
        "id": eid,
        "project_id": str(row["project_id"]),
        "status": str(row["status"]),
    }


def active_autonomy_run() -> dict[str, Any] | None:
    """Return the live running autonomous investigation, reconciling dead rows."""
    with storage.connect() as con:
        if not _table_exists(con, "odin_runs"):
            return None
        rows = con.execute(
            "SELECT id FROM odin_runs WHERE status='running' "
            "ORDER BY updated_at DESC, created_at DESC"
        ).fetchall()
    for row in rows:
        run_row = autonomy._row(str(row["id"]))
        if run_row is not None and run_row.get("status") == "running":
            inv_id = str(run_row["investigation_id"])
            return {
                "operation_id": f"autonomy_run:{inv_id}",
                "kind": "autonomy_run",
                "id": inv_id,
                "run_id": str(run_row["id"]),
                "project_id": str(run_row["project_id"]),
                "status": "running",
            }
    return None


def heavy_lane_status() -> dict[str, Any]:
    """Unified read-only snapshot of the atomic workstation one-heavy-lane state."""
    snap = heavy_lane.status()
    waiting_count = 0
    with storage.connect() as con:
        if _table_exists(con, "odin_runs"):
            waiting_rows = con.execute(
                "SELECT id FROM odin_runs WHERE status IN ('queued','waiting_for_resources')"
            ).fetchall()
        else:
            waiting_rows = []
    for row in waiting_rows:
        run_row = autonomy._row(str(row["id"]))
        if run_row is not None and run_row.get("status") in ("queued", "waiting_for_resources"):
            waiting_count += 1
    snap["waiting_count"] = waiting_count
    return snap


def _resource_snapshot(all_items: list[dict[str, Any]]) -> dict[str, Any]:
    snap = dict(resource_policy.status())
    snap["active_heavy_operation"] = _active_heavy_summary(all_items)
    snap["heavy_lane"] = heavy_lane_status()
    return snap


def resolve_autonomy_investigation_id(identifier: str) -> str | None:
    """Accept either investigation_id or odin_runs.id for autonomy endpoints."""
    if not identifier or not isinstance(identifier, str):
        return None
    with storage.connect() as con:
        if not _table_exists(con, "odin_runs"):
            return None
        row = con.execute(
            "SELECT r.investigation_id FROM odin_runs r "
            "LEFT JOIN project_lifecycle l ON r.project_id=l.project_id "
            "WHERE (r.investigation_id=? OR r.id=?) AND l.archived_at IS NULL",
            (identifier, identifier),
        ).fetchone()
    return str(row["investigation_id"]) if row else None


def get_operation(kind: str, operation_id: str, *, include_archived: bool = False) -> dict[str, Any] | None:
    _validate_kind(kind)
    if not operation_id or not isinstance(operation_id, str):
        return None
    archive_clause = "" if include_archived else "AND l.archived_at IS NULL"
    if kind == "ml_training":
        with storage.connect() as con:
            row = con.execute(
                f"SELECT e.*, p.name AS project_name "
                f"FROM experiments e "
                f"JOIN projects p ON p.id=e.project_id "
                f"LEFT JOIN project_lifecycle l ON l.project_id=e.project_id "
                f"WHERE e.id=? {archive_clause}",
                (operation_id,),
            ).fetchone()
            if row is None:
                return None
            versions = _current_quality_versions(con, {str(row["project_id"])})
            return _build_ml_operation(
                con,
                row,
                project_name=str(row["project_name"]),
                current_version=versions.get(str(row["project_id"])),
            )

    if kind in ("master_analyst", "master_scientist"):
        with storage.connect() as con:
            if not _table_exists(con, "master_runs_v1"):
                return None
            meta = con.execute(
                f"SELECT r.id, r.project_id, r.mode, p.name AS project_name "
                f"FROM master_runs_v1 r "
                f"JOIN projects p ON p.id=r.project_id "
                f"LEFT JOIN project_lifecycle l ON l.project_id=r.project_id "
                f"WHERE r.id=? AND r.mode=? {archive_clause}",
                (operation_id, kind),
            ).fetchone()
            if meta is None:
                return None
            versions = _current_quality_versions(con, {str(meta["project_id"])})
        run_row = master_workflows.get_run(str(meta["id"]))
        if run_row is None:
            return None
        return _build_master_operation(
            run_row,
            project_name=str(meta["project_name"]),
            current_version=versions.get(str(meta["project_id"])),
        )

    # autonomy_run: read metadata in one query, then call autonomy._row for authoritative liveness.
    with storage.connect() as con:
        if not _table_exists(con, "odin_runs"):
            return None
        has_inv = _table_exists(con, "investigations_v1")
        obj_expr = "i.objective" if has_inv else "NULL"
        inv_join = "LEFT JOIN investigations_v1 i ON i.id=r.investigation_id" if has_inv else ""
        meta = con.execute(
            f"SELECT r.id, r.project_id, p.name AS project_name, {obj_expr} AS objective "
            f"FROM odin_runs r "
            f"JOIN projects p ON p.id=r.project_id "
            f"LEFT JOIN project_lifecycle l ON l.project_id=r.project_id "
            f"{inv_join} "
            f"WHERE (r.investigation_id=? OR r.id=?) {archive_clause}",
            (operation_id, operation_id),
        ).fetchone()
        if meta is None:
            return None
        versions = _current_quality_versions(con, {str(meta["project_id"])})
    run_row = autonomy._row(str(meta["id"]))
    if run_row is None:
        return None
    return _build_autonomy_operation(
        run_row,
        objective=meta["objective"],
        project_name=str(meta["project_name"]),
        current_version=versions.get(str(meta["project_id"])),
    )


def list_operations(
    *,
    project_id: str | None = None,
    status: str | None = None,
    kind: str | None = None,
    limit: int = 50,
    include_archived: bool = False,
) -> dict[str, Any]:
    if kind is not None:
        _validate_kind(kind)
    if status is not None:
        _validate_status(status)
    if type(limit) is not int or not (1 <= limit <= 100):
        raise ValueError("limit must be an integer between 1 and 100")

    archive_clause = "" if include_archived else "l.archived_at IS NULL"
    items: list[dict[str, Any]] = []
    autonomy_meta: list[tuple[str, str | None, str, int | None]] = []

    with storage.connect() as con:
        project_ids: set[str] = set()
        ml_rows = []
        if kind in (None, "ml_training"):
            clauses = []
            params: list[Any] = []
            if archive_clause:
                clauses.append(archive_clause)
            if project_id is not None:
                clauses.append("e.project_id=?")
                params.append(project_id)
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            ml_rows = con.execute(
                f"SELECT e.*, p.name AS project_name "
                f"FROM experiments e "
                f"JOIN projects p ON p.id=e.project_id "
                f"LEFT JOIN project_lifecycle l ON l.project_id=e.project_id "
                f"{where} "
                f"ORDER BY e.created_at DESC, e.rowid DESC LIMIT 200",
                tuple(params),
            ).fetchall()
            project_ids.update(str(r["project_id"]) for r in ml_rows)

        auto_rows = []
        if kind in (None, "autonomy_run") and _table_exists(con, "odin_runs"):
            clauses = []
            params = []
            if archive_clause:
                clauses.append(archive_clause)
            if project_id is not None:
                clauses.append("r.project_id=?")
                params.append(project_id)
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            has_inv = _table_exists(con, "investigations_v1")
            obj_expr = "i.objective" if has_inv else "NULL"
            inv_join = "LEFT JOIN investigations_v1 i ON i.id=r.investigation_id" if has_inv else ""
            auto_rows = con.execute(
                f"SELECT r.id, r.project_id, p.name AS project_name, {obj_expr} AS objective "
                f"FROM odin_runs r "
                f"JOIN projects p ON p.id=r.project_id "
                f"LEFT JOIN project_lifecycle l ON l.project_id=r.project_id "
                f"{inv_join} "
                f"{where} "
                f"ORDER BY r.updated_at DESC, r.created_at DESC LIMIT 200",
                tuple(params),
            ).fetchall()
            project_ids.update(str(r["project_id"]) for r in auto_rows)

        master_meta: list[tuple[str, str, int | None]] = []
        if kind in (None, "master_analyst", "master_scientist") and _table_exists(con, "master_runs_v1"):
            clauses = []
            params = []
            if archive_clause:
                clauses.append(archive_clause)
            if project_id is not None:
                clauses.append("r.project_id=?")
                params.append(project_id)
            if kind in ("master_analyst", "master_scientist"):
                clauses.append("r.mode=?")
                params.append(kind)
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            m_rows = con.execute(
                f"SELECT r.id, r.project_id, p.name AS project_name "
                f"FROM master_runs_v1 r "
                f"JOIN projects p ON p.id=r.project_id "
                f"LEFT JOIN project_lifecycle l ON l.project_id=r.project_id "
                f"{where} "
                f"ORDER BY r.updated_at DESC, r.created_at DESC LIMIT 200",
                tuple(params),
            ).fetchall()
            project_ids.update(str(r["project_id"]) for r in m_rows)
            for r in m_rows:
                master_meta.append((str(r["id"]), str(r["project_name"]), None))

        versions = _current_quality_versions(con, project_ids)
        master_meta_with_ver = []
        for rid, proj_name, _ in master_meta:
            m_row = con.execute("SELECT project_id FROM master_runs_v1 WHERE id=?", (rid,)).fetchone()
            pid_val = str(m_row["project_id"]) if m_row else ""
            master_meta_with_ver.append((rid, proj_name, versions.get(pid_val)))
        for row in ml_rows:
            items.append(
                _build_ml_operation(
                    con,
                    row,
                    project_name=str(row["project_name"]),
                    current_version=versions.get(str(row["project_id"])),
                )
            )
        for row in auto_rows:
            autonomy_meta.append((
                str(row["id"]),
                row["objective"],
                str(row["project_name"]),
                versions.get(str(row["project_id"])),
            ))

    for run_id, objective, proj_name, cur_ver in autonomy_meta:
        run_row = autonomy._row(run_id)
        if run_row is not None:
            items.append(
                _build_autonomy_operation(
                    run_row,
                    objective=objective,
                    project_name=proj_name,
                    current_version=cur_ver,
                )
            )

    for run_id, proj_name, cur_ver in master_meta_with_ver:
        run_row = master_workflows.get_run(run_id)
        if run_row is not None:
            items.append(
                _build_master_operation(
                    run_row,
                    project_name=proj_name,
                    current_version=cur_ver,
                )
            )

    items.sort(
        key=lambda op: (
            1 if op["is_terminal"] else 0,
            -(_parse_iso(op["updated_at"] or op["created_at"]).timestamp()
              if _parse_iso(op["updated_at"] or op["created_at"]) is not None else 0.0),
        )
    )

    counts_by_status: dict[str, int] = {}
    for op in items:
        counts_by_status[op["status"]] = counts_by_status.get(op["status"], 0) + 1
    active_count = sum(1 for op in items if not op["is_terminal"])
    running_count = sum(1 for op in items if op["status"] in IN_FLIGHT_STATUSES)
    resource_snap = _resource_snapshot(items)

    filtered = [op for op in items if status is None or op["status"] == status]
    return {
        "operations": filtered[:limit],
        "total": len(filtered),
        "active_count": active_count,
        "running_count": running_count,
        "counts_by_status": counts_by_status,
        "resource": resource_snap,
    }
