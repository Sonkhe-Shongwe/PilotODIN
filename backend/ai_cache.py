"""P7.1 evidence-keyed SQLite cache for verified PilotODIN AI responses.

Strictly project-isolated, version-bound, consent-bound, and prompt-version-bound.
Transient failures, incomplete generations, and unverified outputs are never cached.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

try:
    from . import ai_verifier, storage
except ImportError:
    import ai_verifier
    import storage

VERIFIER_VERSION = ai_verifier.VERIFIER_VERSION
PROMPT_VERSION = "p7.5-v5.1"
MAX_ENTRIES_PER_PROJECT = 128
MAX_PAYLOAD_BYTES = 65_536

CACHEABLE_SOURCES = frozenset((
    "local_computed_rules",
    "local_llm",
    "cloud_llm",
    "rule_based",
))
NON_CACHEABLE_LOCAL_STATUSES = frozenset((
    "timeout",
    "heavy_lane_busy",
    "resource_limited",
    "worker_not_reachable",
    "model_loading",
    "generation_failed",
    "empty_response",
    "authentication_failed",
    "worker_http_error",
))


def init() -> None:
    """Create the additive SQLite evidence-keyed AI cache table."""
    with storage.connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS ai_response_cache_v1 (
                cache_key TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                dataset_version INTEGER NOT NULL,
                context_sha256 TEXT NOT NULL,
                task TEXT NOT NULL,
                model_id TEXT NOT NULL,
                prompt_version TEXT NOT NULL,
                consent_revision INTEGER NOT NULL DEFAULT 0,
                source TEXT NOT NULL,
                verified INTEGER NOT NULL DEFAULT 1,
                payload_json TEXT NOT NULL,
                hit_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                last_hit_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            );
            CREATE INDEX IF NOT EXISTS ix_ai_cache_project_ver
                ON ai_response_cache_v1(project_id, dataset_version, last_hit_at DESC);
            """
        )


def canonical_sha256(obj: Any) -> str:
    """Return a deterministic SHA-256 hex digest for JSON-serializable structures."""
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_key(
    *,
    project_id: str,
    dataset_version: int,
    context_sha256: str,
    task: str,
    model_id: str,
    prompt_version: str = PROMPT_VERSION,
    consent_revision: int = 0,
    verifier_version: str = VERIFIER_VERSION,
) -> str:
    """Build the authoritative composite cache key SHA-256."""
    parts = {
        "project_id": str(project_id),
        "dataset_version": int(dataset_version),
        "context_sha256": str(context_sha256),
        "task": str(task),
        "model_id": str(model_id),
        "prompt_version": str(prompt_version),
        "consent_revision": int(consent_revision),
        "verifier_version": str(verifier_version),
    }
    return canonical_sha256(parts)


def is_cacheable(payload: dict[str, Any]) -> bool:
    """Refuse to cache incomplete, unverified, or transient-failure fallback payloads."""
    if not isinstance(payload, dict):
        return False
    source = payload.get("source")
    if source not in CACHEABLE_SOURCES:
        return False
    if payload.get("incomplete") is True:
        return False
    if payload.get("verified") is False:
        return False
    local_status = payload.get("local_status")
    if payload.get("fallback") is True:
        if local_status in NON_CACHEABLE_LOCAL_STATUSES:
            return False
        reason = str(payload.get("reason") or "").lower()
        if any(tok in reason for tok in (
            "unavailable",
            "timeout",
            "deferred",
            "heavy lane",
            "busy",
            "consent changed",
            "did not generate",
            "context changed",
        )):
            return False
    return True


def get(
    *,
    project_id: str,
    dataset_version: int,
    context_sha256: str,
    task: str,
    model_id: str,
    prompt_version: str = PROMPT_VERSION,
    consent_revision: int = 0,
    verifier_version: str = VERIFIER_VERSION,
) -> dict[str, Any] | None:
    """Look up a cached response matching every isolation and freshness key field."""
    init()
    key = build_key(
        project_id=project_id,
        dataset_version=dataset_version,
        context_sha256=context_sha256,
        task=task,
        model_id=model_id,
        prompt_version=prompt_version,
        consent_revision=consent_revision,
        verifier_version=verifier_version,
    )
    now = storage.now()
    with storage.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT project_id, dataset_version, context_sha256, task, model_id, "
            "prompt_version, consent_revision, source, verified, payload_json, hit_count "
            "FROM ai_response_cache_v1 WHERE cache_key=?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        if (
            str(row["project_id"]) != str(project_id)
            or int(row["dataset_version"]) != int(dataset_version)
            or str(row["context_sha256"]) != str(context_sha256)
            or str(row["task"]) != str(task)
            or str(row["model_id"]) != str(model_id)
            or str(row["prompt_version"]) != str(prompt_version)
            or int(row["consent_revision"]) != int(consent_revision)
        ):
            return None
        new_hits = int(row["hit_count"]) + 1
        con.execute(
            "UPDATE ai_response_cache_v1 SET hit_count=?, last_hit_at=? WHERE cache_key=?",
            (new_hits, now, key),
        )
    try:
        payload = json.loads(row["payload_json"])
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    return {
        **payload,
        "cache_hit": True,
        "cache_key": key,
        "cache_hit_count": new_hits,
    }


def put(
    *,
    project_id: str,
    dataset_version: int,
    context_sha256: str,
    task: str,
    model_id: str,
    payload: dict[str, Any],
    source: str,
    verified: bool = True,
    prompt_version: str = PROMPT_VERSION,
    consent_revision: int = 0,
    verifier_version: str = VERIFIER_VERSION,
) -> str | None:
    """Persist a verified, cacheable response and enforce bounded per-project retention."""
    init()
    candidate = {**payload, "source": payload.get("source", source)}
    if not verified or not is_cacheable(candidate):
        return None
    stored = {
        k: v
        for k, v in candidate.items()
        if k not in ("cache_hit", "cache_key", "cache_hit_count")
    }
    raw = json.dumps(stored, ensure_ascii=False, separators=(",", ":"), default=str)
    if len(raw.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        return None
    key = build_key(
        project_id=project_id,
        dataset_version=dataset_version,
        context_sha256=context_sha256,
        task=task,
        model_id=model_id,
        prompt_version=prompt_version,
        consent_revision=consent_revision,
        verifier_version=verifier_version,
    )
    now = storage.now()
    try:
        with storage.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            con.execute(
                "INSERT INTO ai_response_cache_v1 "
                "(cache_key, project_id, dataset_version, context_sha256, task, model_id, "
                "prompt_version, consent_revision, source, verified, payload_json, hit_count, "
                "created_at, last_hit_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?) "
                "ON CONFLICT(cache_key) DO UPDATE SET "
                "payload_json=excluded.payload_json, source=excluded.source, "
                "verified=excluded.verified, last_hit_at=excluded.last_hit_at",
                (
                    key,
                    str(project_id),
                    int(dataset_version),
                    str(context_sha256),
                    str(task),
                    str(model_id),
                    str(prompt_version),
                    int(consent_revision),
                    str(source),
                    1 if verified else 0,
                    raw,
                    now,
                    now,
                ),
            )
            con.execute(
                "DELETE FROM ai_response_cache_v1 "
                "WHERE project_id=? AND cache_key NOT IN ("
                "  SELECT cache_key FROM ai_response_cache_v1 "
                "  WHERE project_id=? ORDER BY last_hit_at DESC, created_at DESC LIMIT ?"
                ")",
                (str(project_id), str(project_id), MAX_ENTRIES_PER_PROJECT),
            )
    except (sqlite3.IntegrityError, sqlite3.OperationalError):
        return None
    return key


def invalidate_project(project_id: str, *, keep_version: int | None = None) -> int:
    """Remove cached entries for a project, optionally preserving one dataset version."""
    init()
    with storage.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        if keep_version is None:
            cur = con.execute(
                "DELETE FROM ai_response_cache_v1 WHERE project_id=?", (str(project_id),)
            )
        else:
            cur = con.execute(
                "DELETE FROM ai_response_cache_v1 WHERE project_id=? AND dataset_version != ?",
                (str(project_id), int(keep_version)),
            )
        return int(cur.rowcount or 0)


def stats(project_id: str | None = None) -> dict[str, Any]:
    """Return aggregate cache entry and hit counts."""
    init()
    with storage.connect() as con:
        if project_id is not None:
            row = con.execute(
                "SELECT COUNT(*) AS entries, COALESCE(SUM(hit_count), 0) AS hits "
                "FROM ai_response_cache_v1 WHERE project_id=?",
                (str(project_id),),
            ).fetchone()
        else:
            row = con.execute(
                "SELECT COUNT(*) AS entries, COALESCE(SUM(hit_count), 0) AS hits "
                "FROM ai_response_cache_v1"
            ).fetchone()
    return {
        "entries": int(row["entries"] or 0),
        "hits": int(row["hits"] or 0),
    }
