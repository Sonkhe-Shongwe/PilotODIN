"""Process-wide atomic one-heavy-lane coordinator for PilotODIN.

Reuses ``resource_admission.Operation`` and ``resource_admission.Phase`` so
ML training, autonomous ODIN runs, and local AI inference share one atomic
reservation, running, draining, and settlement lifecycle without races.
"""
from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from typing import Any, Literal

try:
    from . import storage
    from .resource_admission import Operation, Phase
except ImportError:
    import storage
    from resource_admission import Operation, Phase

WorkloadKind = Literal["ml_training", "autonomy_run", "local_inference", "master_analyst", "master_scientist"]

_KIND_TO_OPERATION: dict[str, Operation] = {
    "ml_training": Operation.TRAINING,
    "autonomy_run": Operation.LOCAL_INFERENCE,
    "local_inference": Operation.LOCAL_INFERENCE,
    "master_analyst": Operation.DATA,
    "master_scientist": Operation.TRAINING,
}


@dataclass(frozen=True)
class HeavyLease:
    """Opaque process-local reservation token for one heavy workload."""

    lease_id: str
    operation: Operation
    kind: WorkloadKind


@dataclass
class _HolderState:
    lease: HeavyLease
    resource_id: str
    project_id: str | None
    run_id: str | None
    phase: Phase
    db_path: str
    home_path: str
    cancel_requested: bool = False

    def summary(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "operation_id": f"{self.lease.kind}:{self.resource_id}",
            "kind": self.lease.kind,
            "id": self.resource_id,
            "project_id": self.project_id,
            "status": "cancel_requested" if self.phase is Phase.DRAINING else self.phase.value,
            "phase": self.phase.value,
            "draining": self.phase is Phase.DRAINING,
        }
        if self.run_id is not None:
            payload["run_id"] = self.run_id
        return payload


_LOCK = threading.RLock()
_HOLDER: _HolderState | None = None


def _db_active_ml_experiment() -> dict[str, Any] | None:
    """Check SQLite for an active ML row (covers DB-seeded or pre-existing jobs)."""
    try:
        with storage.connect() as con:
            exists = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='experiments'"
            ).fetchone()
            if exists is None:
                return None
            row = con.execute(
                "SELECT id, project_id, status FROM experiments "
                "WHERE status IN ('queued','running') "
                "ORDER BY created_at ASC, rowid ASC LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            eid = str(row["id"])
            status = str(row["status"])
            ctrl = None
            ctrl_exists = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='experiment_run_controls'"
            ).fetchone()
            if ctrl_exists is not None:
                ctrl = con.execute(
                    "SELECT cancel_requested FROM experiment_run_controls WHERE experiment_id=?",
                    (eid,),
                ).fetchone()
            draining = bool(ctrl and ctrl["cancel_requested"] and status == "running")
            phase = Phase.DRAINING if draining else (Phase.RESERVED if status == "queued" else Phase.RUNNING)
            return {
                "operation_id": f"ml_training:{eid}",
                "kind": "ml_training",
                "id": eid,
                "project_id": str(row["project_id"]),
                "status": "cancel_requested" if draining else status,
                "phase": phase.value,
                "draining": draining,
            }
    except Exception:
        return None


def _current_db_path() -> str:
    return str(storage.DB_PATH)


def _current_home_path() -> str:
    return str(storage.HOME)


def _prune_stale_workspace_holder_locked() -> None:
    """In-process test isolation: never let a lease from another DB_PATH or HOME leak.

    In real server processes ``storage.DB_PATH`` and ``storage.HOME`` are immutable
    for the entire lifetime of the process, so active/draining leases are retained.
    """
    global _HOLDER
    if _HOLDER is not None and (
        _HOLDER.db_path != _current_db_path() or _HOLDER.home_path != _current_home_path()
    ):
        _HOLDER = None


def try_acquire(
    kind: WorkloadKind,
    *,
    resource_id: str,
    project_id: str | None = None,
    run_id: str | None = None,
) -> tuple[HeavyLease | None, dict[str, Any] | None]:
    """Atomically reserve the single heavy lane or return the active holder."""
    global _HOLDER
    op = _KIND_TO_OPERATION.get(kind)
    if op is None:
        raise ValueError(f"Unsupported heavy-lane workload kind: {kind!r}")
    with _LOCK:
        _prune_stale_workspace_holder_locked()
        if _HOLDER is not None:
            return None, _HOLDER.summary()
        db_ml = _db_active_ml_experiment()
        if db_ml is not None:
            return None, db_ml
        lease = HeavyLease(lease_id=uuid.uuid4().hex, operation=op, kind=kind)
        _HOLDER = _HolderState(
            lease=lease,
            resource_id=str(resource_id),
            project_id=str(project_id) if project_id is not None else None,
            run_id=str(run_id) if run_id is not None else None,
            phase=Phase.RESERVED,
            db_path=_current_db_path(),
            home_path=_current_home_path(),
        )
        return lease, None


def bind_resource_id(lease: HeavyLease, resource_id: str) -> bool:
    """Attach the persisted experiment/run ID to an already-held lease."""
    with _LOCK:
        if _HOLDER is None or _HOLDER.lease.lease_id != lease.lease_id:
            return False
        _HOLDER.resource_id = str(resource_id)
        return True


def mark_running(lease: HeavyLease) -> bool:
    """Transition a RESERVED lease to RUNNING unless already draining."""
    with _LOCK:
        if _HOLDER is None or _HOLDER.lease.lease_id != lease.lease_id:
            return False
        if _HOLDER.phase is Phase.RESERVED:
            _HOLDER.phase = Phase.RUNNING
        return True


def mark_draining(kind: WorkloadKind, resource_id: str) -> bool:
    """Mark an active holder as draining while retaining exclusive ownership."""
    with _LOCK:
        if (
            _HOLDER is None
            or _HOLDER.lease.kind != kind
            or _HOLDER.resource_id != str(resource_id)
        ):
            return False
        _HOLDER.phase = Phase.DRAINING
        _HOLDER.cancel_requested = True
        return True


def release_if_reserved(kind: WorkloadKind, resource_id: str) -> bool:
    """Release ONLY a queued (RESERVED) holder that never started executing."""
    global _HOLDER
    with _LOCK:
        if (
            _HOLDER is None
            or _HOLDER.lease.kind != kind
            or _HOLDER.resource_id != str(resource_id)
            or _HOLDER.phase is not Phase.RESERVED
        ):
            return False
        _HOLDER = None
        return True


def release(lease: HeavyLease | None) -> bool:
    """Idempotently release the exact lease once the worker has settled."""
    global _HOLDER
    if lease is None:
        return False
    with _LOCK:
        if _HOLDER is None or _HOLDER.lease.lease_id != lease.lease_id:
            return False
        _HOLDER = None
        return True


def is_holding(kind: WorkloadKind, resource_id: str) -> bool:
    """True while the specified workload still retains the heavy-lane lease."""
    with _LOCK:
        _prune_stale_workspace_holder_locked()
        return (
            _HOLDER is not None
            and _HOLDER.lease.kind == kind
            and _HOLDER.resource_id == str(resource_id)
        )


def is_draining(kind: WorkloadKind, resource_id: str) -> bool:
    """True while the specified workload is cancelling but not yet settled."""
    with _LOCK:
        _prune_stale_workspace_holder_locked()
        return (
            _HOLDER is not None
            and _HOLDER.lease.kind == kind
            and _HOLDER.resource_id == str(resource_id)
            and _HOLDER.phase is Phase.DRAINING
        )


def status() -> dict[str, Any]:
    """Return a consistent snapshot of the workstation heavy lane."""
    with _LOCK:
        _prune_stale_workspace_holder_locked()
        active = _HOLDER.summary() if _HOLDER is not None else _db_active_ml_experiment()
    draining = bool(active and active.get("draining"))
    phase_value = active.get("phase") if active else None
    kind = active.get("kind") if active else None
    return {
        "busy": active is not None,
        "draining": draining,
        "phase": phase_value,
        "active_operation": active,
        "ml_training_active": kind == "ml_training",
        "autonomy_active": kind == "autonomy_run",
        "local_inference_active": kind == "local_inference",
        "master_active": kind in ("master_analyst", "master_scientist"),
    }


def reset_for_tests() -> None:
    """Clear in-memory holder state strictly for test teardown isolation."""
    global _HOLDER
    with _LOCK:
        _HOLDER = None
