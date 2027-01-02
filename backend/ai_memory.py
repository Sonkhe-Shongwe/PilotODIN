"""P7.3 version-scoped persistent analytical memory digest.

Aggregates settled per-project analytical decisions (confirmed semantic meanings,
rejected cleaning proposals, prior Master Scientist abstentions, active baseline
scores, and user notes) strictly scoped to (project_id, dataset_version).
Prior-version entries are excluded and counted in invalidated_prior_version_count.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

try:
    from . import ai_cache, ai_context_manager, project_lifecycle, quality, storage
except ImportError:
    import ai_cache
    import ai_context_manager
    import project_lifecycle
    import quality
    import storage

ALLOWED_CATEGORIES = frozenset((
    "semantic_confirmed",
    "cleaning_rejected",
    "target_abstention",
    "baseline_recorded",
    "user_preference",
))


def init() -> None:
    """Create the additive SQLite table for explicit analytical memory notes."""
    with storage.connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS ai_memory_notes_v1 (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                dataset_version INTEGER NOT NULL,
                category TEXT NOT NULL,
                subject TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            );
            CREATE INDEX IF NOT EXISTS ix_ai_memory_project_ver
                ON ai_memory_notes_v1(project_id, dataset_version, created_at DESC);
            """
        )


def _table_exists(con, name: str) -> bool:
    return (
        con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        is not None
    )


def _json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default


def record_note(
    project_id: str,
    dataset_version: int,
    category: str,
    subject: str,
    summary: str,
) -> dict[str, Any]:
    """Upsert a bounded, version-scoped analytical memory note for one active project."""
    init()
    if category not in ALLOWED_CATEGORIES:
        raise ValueError(f"Unsupported memory category: {category!r}")
    clean_subject = str(subject or "").strip()[:120]
    clean_summary = str(summary or "").strip()[:280]
    if not clean_subject or not clean_summary:
        raise ValueError("Memory note subject and summary must be non-empty")

    now = storage.now()
    with storage.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        project_lifecycle.require_active_for_write(con, project_id)
        existing = con.execute(
            "SELECT id FROM ai_memory_notes_v1 "
            "WHERE project_id=? AND dataset_version=? AND category=? AND subject=?",
            (project_id, int(dataset_version), category, clean_subject),
        ).fetchone()
        if existing is not None:
            note_id = str(existing["id"])
            con.execute(
                "UPDATE ai_memory_notes_v1 SET summary=?, created_at=? WHERE id=?",
                (clean_summary, now, note_id),
            )
        else:
            note_id = uuid.uuid4().hex
            con.execute(
                "INSERT INTO ai_memory_notes_v1 "
                "(id, project_id, dataset_version, category, subject, summary, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (note_id, project_id, int(dataset_version), category, clean_subject, clean_summary, now),
            )
    return {
        "id": note_id,
        "project_id": project_id,
        "dataset_version": int(dataset_version),
        "category": category,
        "subject": clean_subject,
        "summary": clean_summary,
        "created_at": now,
    }


def build_digest(
    project_id: str,
    dataset_version: int | None = None,
    *,
    issues: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a strictly project- and version-isolated analytical memory digest."""
    init()
    version = int(quality.current_version(project_id)) if dataset_version is None else int(dataset_version)
    notes: list[dict[str, Any]] = []
    confirmed_semantics: list[dict[str, Any]] = []
    rejected_cleaning: list[dict[str, Any]] = []
    prior_abstentions: list[dict[str, Any]] = []
    active_baselines: list[dict[str, Any]] = []
    invalidated_count = 0

    with storage.connect() as con:
        # 1. Explicit version-scoped notes
        for row in con.execute(
            "SELECT category, subject, summary FROM ai_memory_notes_v1 "
            "WHERE project_id=? AND dataset_version=? ORDER BY created_at DESC LIMIT 20",
            (project_id, version),
        ).fetchall():
            notes.append({
                "category": str(row["category"]),
                "subject": str(row["subject"]),
                "summary": str(row["summary"]),
            })
        invalidated_count += int(
            con.execute(
                "SELECT COUNT(*) FROM ai_memory_notes_v1 WHERE project_id=? AND dataset_version != ?",
                (project_id, version),
            ).fetchone()[0]
        )

        # 2. Prior Master Scientist abstentions & completed runs
        if _table_exists(con, "master_runs_v1"):
            for row in con.execute(
                "SELECT mode, status, result_json FROM master_runs_v1 "
                "WHERE project_id=? AND dataset_version=? AND status='completed' "
                "ORDER BY updated_at DESC LIMIT 12",
                (project_id, version),
            ).fetchall():
                res = _json_loads(row["result_json"], {})
                if isinstance(res, dict) and res.get("abstained") is True:
                    prior_abstentions.append({
                        "mode": str(row["mode"]),
                        "reason": str(res.get("reason") or "Abstained")[:180],
                    })
            invalidated_count += int(
                con.execute(
                    "SELECT COUNT(*) FROM master_runs_v1 WHERE project_id=? AND dataset_version != ?",
                    (project_id, version),
                ).fetchone()[0]
            )

        # 3. Active baseline scores from experiments matching current dataset_version
        if _table_exists(con, "experiments"):
            for row in con.execute(
                "SELECT id, status, config, results, selected_model, final_results "
                "FROM experiments WHERE project_id=? ORDER BY created_at DESC LIMIT 12",
                (project_id,),
            ).fetchall():
                cfg = _json_loads(row["config"], {})
                q_ver = int(cfg.get("quality_version", 0)) if isinstance(cfg, dict) else 0
                if q_ver != version:
                    invalidated_count += 1
                    continue
                results = _json_loads(row["results"], {})
                final_res = _json_loads(row["final_results"], None)
                if row["status"] == "completed" and isinstance(results, dict):
                    entry: dict[str, Any] = {
                        "target": str(cfg.get("target") or ""),
                        "task": str(results.get("task") or ""),
                        "baseline_cv": results.get("baseline_cv"),
                        "selected_model": row["selected_model"],
                    }
                    if isinstance(final_res, dict) and final_res.get("beats_heldout_baseline") is not None:
                        entry["beats_heldout_baseline"] = bool(final_res.get("beats_heldout_baseline"))
                    active_baselines.append(entry)

        # 4. Semantic reviews & target contexts scoped strictly to project_id
        if _table_exists(con, "semantic_reviews"):
            for row in con.execute(
                "SELECT * FROM semantic_reviews WHERE project_id=? LIMIT 20",
                (project_id,),
            ).fetchall():
                d = dict(row)
                rev_ver = d.get("dataset_version")
                if rev_ver is not None and int(rev_ver) != version:
                    invalidated_count += 1
                    continue
                confirmed_semantics.append({
                    "column": str(d.get("column_name") or d.get("column") or "")[:100],
                    "role": str(d.get("confirmed_role") or d.get("role") or "")[:80],
                })

    # 5. Dismissed / rejected quality cleaning proposals at current version
    if issues is not None:
        for item in issues:
            if isinstance(item, dict) and item.get("decision") in ("ignored", "dismissed", "rejected"):
                rejected_cleaning.append({
                    "kind": str(item.get("kind") or ""),
                    "column": str(item.get("column") or "")[:100],
                    "decision": str(item.get("decision")),
                })
    else:
        try:
            snap = quality.snapshot(project_id)
            if int(snap.get("version", -1)) == version:
                for item in snap.get("issues") or []:
                    if item.get("decision") in ("ignored", "dismissed", "rejected"):
                        rejected_cleaning.append({
                            "kind": str(item.get("kind") or ""),
                            "column": str(item.get("column") or "")[:100],
                            "decision": str(item.get("decision")),
                        })
        except Exception:
            pass

    digest: dict[str, Any] = {
        "project_id": project_id,
        "dataset_version": version,
        "confirmed_semantics": confirmed_semantics[:12],
        "rejected_cleaning": rejected_cleaning[:12],
        "prior_abstentions": prior_abstentions[:6],
        "active_baselines": active_baselines[:6],
        "notes": notes[:12],
        "invalidated_prior_version_count": invalidated_count,
    }
    digest["memory_sha256"] = ai_cache.canonical_sha256({
        k: v for k, v in digest.items() if k != "invalidated_prior_version_count"
    })
    ai_context_manager.assert_no_raw_rows(digest, "memory_digest")
    return digest


def compact_for_context(digest: dict[str, Any]) -> dict[str, Any] | None:
    """Return a compact digest for LLM prompts, or None when no active memory exists."""
    if not isinstance(digest, dict):
        return None
    has_data = any(
        bool(digest.get(k))
        for k in ("confirmed_semantics", "rejected_cleaning", "prior_abstentions", "active_baselines", "notes")
    )
    if not has_data:
        return None
    return {
        "dataset_version": digest["dataset_version"],
        "confirmed_semantics": digest.get("confirmed_semantics", [])[:8],
        "rejected_cleaning": digest.get("rejected_cleaning", [])[:8],
        "prior_abstentions": digest.get("prior_abstentions", [])[:4],
        "active_baselines": digest.get("active_baselines", [])[:4],
        "notes": digest.get("notes", [])[:6],
    }
