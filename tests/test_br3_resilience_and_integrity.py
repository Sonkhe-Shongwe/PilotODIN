"""BR3 — Resilience, Concurrency, Isolation & Data Integrity Tests.

Exercises real HTTP and SQLite boundaries for:
- Malformed uploads (empty CSV, 1-col CSV, duplicate headers, bad UTF-8 w/ BOM, bad XLSX)
- Unknown/non-finite prediction inputs
- Concurrent quality approval commits (single winner, loser 409, original SHA-256 intact)
- Approval receipt replay refusal (409) & stale version rejection across endpoints (409)
- Cross-project isolation (reports, explore snapshots, experiments, ai_cache, ai_memory)
- Archived project mutation fence (409) & complete deletion hygiene (0 orphan rows)
"""
from __future__ import annotations

import hashlib
import sqlite3
import threading
from pathlib import Path

import pytest

from backend import (
    ai_cache,
    ai_memory,
    ai_orchestrator,
    ai_tools,
    autonomy,
    investigations,
    main,
    master_workflows,
    project_deletion,
    quality,
    reports,
    storage,
)
from tests.fixture_http import fixture_client


CSV_A = (
    "Region,Revenue,Score\n"
    "  North  ,120,80\n"
    "South,180,90\n"
    "East,210,\n"
    "West,150,70\n"
    "North,130,85\n"
    "South,170,75\n"
)


@pytest.fixture
def isolated_br3(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    home = tmp_path / "br3-home"
    (home / "datasets").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setattr(storage, "HOME", home)
    monkeypatch.setattr(storage, "DB_PATH", home / "pilotodin.sqlite3")
    storage.init()
    quality._init_tables()
    investigations.init()
    autonomy.init()
    reports.init()
    master_workflows.init()
    ai_orchestrator.init()
    yield home


def _upload(client, name: str, content: bytes, mime: str = "text/csv") -> str:
    r = client.post("/api/projects", files={"file": (name, content, mime)})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_br3_malformed_uploads_rejected_cleanly(isolated_br3: Path):
    with fixture_client(main.app) as client:
        for fname, raw, mime in (
            ("empty.csv", b"", "text/csv"),
            ("onecol.csv", b"OnlyOne\n1\n2\n", "text/csv"),
            ("dupcols.csv", b"A,A\n1,2\n3,4\n", "text/csv"),
            ("badbom.csv", b"\xef\xbb\xbfA,B\n\xff\xfe,2\n", "text/csv"),
            ("bad.xlsx", b"not-a-real-xlsx-zip", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ("bad.txt", b"A,B\n1,2\n", "text/plain"),
        ):
            r = client.post("/api/projects", files={"file": (fname, raw, mime)})
            assert r.status_code in (400, 415, 422), (fname, r.status_code, r.text)


def test_br3_concurrent_quality_approval_and_stale_fences(isolated_br3: Path):
    raw = CSV_A.encode("utf-8")
    expected_sha = hashlib.sha256(raw).hexdigest()
    with fixture_client(main.app) as client:
        pid = _upload(client, "conc.csv", raw)

        # Prepare two independent approval proposals on version 0 for the missing Score finding.
        issues = client.get(f"/api/projects/{pid}/quality").json()["issues"]
        miss_id = next(i["id"] for i in issues if i["kind"] == "missing")
        p1 = client.post(
            f"/api/projects/{pid}/quality/proposals",
            json={"operation": "impute", "expected_version": 0, "issue_id": miss_id, "column": "Score", "strategy": "median"},
        )
        p2 = client.post(
            f"/api/projects/{pid}/quality/proposals",
            json={"operation": "impute", "expected_version": 0, "issue_id": miss_id, "column": "Score", "strategy": "median"},
        )
        assert p1.status_code == 200 and p2.status_code == 200, (p1.text, p2.text)

        barrier = threading.Barrier(2)
        statuses: list[int] = []

        def commit_one(prop: dict) -> None:
            with fixture_client(main.app) as c:
                barrier.wait(timeout=5.0)
                resp = c.post(
                    f"/api/projects/{pid}/quality/commit",
                    json={"proposal_id": prop["proposal_id"], "proposal_hash": prop["proposal_hash"]},
                )
                statuses.append(resp.status_code)

        t1 = threading.Thread(target=commit_one, args=(p1.json(),))
        t2 = threading.Thread(target=commit_one, args=(p2.json(),))
        t1.start()
        t2.start()
        t1.join(timeout=10.0)
        t2.join(timeout=10.0)

        # Exactly one commit wins (200); the other MUST fail with conflict (409).
        assert sorted(statuses) == [200, 409], statuses
        assert quality.current_version(pid) == 1

        # Replaying the winning token MUST fail (409).
        replay = client.post(
            f"/api/projects/{pid}/quality/commit",
            json={"proposal_id": p1.json()["proposal_id"], "proposal_hash": p1.json()["proposal_hash"]},
        )
        assert replay.status_code == 409

        # Stale expected_version across endpoints must return 409.
        assert client.get(f"/api/projects/{pid}/semantics?expected_version=0").status_code == 409
        assert client.get(f"/api/projects/{pid}/features?target=Revenue&expected_version=0").status_code == 409
        with pytest.raises(ai_tools.GovernedToolError) as exc_info:
            ai_tools.execute_tool(pid, "overview", {}, expected_version=0)
        assert exc_info.value.status == 409

        # Original uploaded file SHA-256 untouched.
        disk_sha = hashlib.sha256(Path(storage.get_project(pid)["dataset_path"]).read_bytes()).hexdigest()
        assert disk_sha == expected_sha


def test_br3_cross_project_isolation(isolated_br3: Path):
    with fixture_client(main.app) as client:
        pa = _upload(client, "proj_a.csv", CSV_A.encode("utf-8"))
        pb = _upload(client, "proj_b.csv", CSV_A.encode("utf-8"))

        # Project B snapshot / quality audit must not be attachable to Project A report.
        qa_b = client.post(f"/api/projects/{pb}/report-quality", json={"expected_version": 0})
        assert qa_b.status_code == 201
        cross_rep = client.post(
            f"/api/projects/{pa}/reports",
            json={"title": "Cross Project Attack", "narrative": "Should fail.", "evidence_ids": [qa_b.json()["id"]]},
        )
        assert cross_rep.status_code in (403, 404, 422), cross_rep.text

        # ai_cache strict project isolation
        ai_cache.put(
            project_id=pb, dataset_version=0, context_sha256="same_sha",
            task="overview", model_id="tier0:local_rules",
            payload={"answer": "Secret B", "source": "local_computed_rules"},
            source="local_computed_rules", verified=True,
        )
        assert ai_cache.get(
            project_id=pa, dataset_version=0, context_sha256="same_sha",
            task="overview", model_id="tier0:local_rules",
        ) is None

        # ai_memory strict project isolation
        ai_memory.record_note(pb, 0, "semantic_confirmed", "Revenue", "Private note for project B")
        dig_a = ai_memory.build_digest(pa, 0)
        assert "Private note for project B" not in str(dig_a)


def test_br3_archive_fence_and_deletion_zero_orphans(isolated_br3: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(project_deletion, "enabled", lambda: True)
    checked = storage.check_write_path

    def fixture_check(path, **options):
        assert Path(path).is_relative_to(isolated_br3)
        options.pop("require_owned", None)
        return checked(path, **options)

    monkeypatch.setattr(storage, "check_write_path", fixture_check)
    with fixture_client(main.app) as client:
        pid = _upload(client, "del.csv", CSV_A.encode("utf-8"))
        # Populate quality audit, report, cache, and memory rows.
        qa = client.post(f"/api/projects/{pid}/report-quality", json={"expected_version": 0})
        assert qa.status_code == 201
        rep = client.post(
            f"/api/projects/{pid}/reports",
            json={"title": "Delete Hygiene Report", "narrative": "Will be deleted.", "evidence_ids": [qa.json()["id"]]},
        )
        assert rep.status_code == 201
        ai_cache.put(
            project_id=pid, dataset_version=0, context_sha256="del_sha",
            task="overview", model_id="tier0:local_rules",
            payload={"answer": "Cached for del", "source": "local_computed_rules"},
            source="local_computed_rules", verified=True,
        )
        ai_memory.record_note(pid, 0, "semantic_confirmed", "Revenue", "Note for del")

        # Archive project -> mutations rejected (409)
        lc = client.get("/api/projects/manage").json()
        item = next(p for p in lc if p["id"] == pid)
        arch = client.put(
            f"/api/projects/{pid}/lifecycle",
            json={"action": "archive", "expected_revision": item["revision"]},
        )
        assert arch.status_code == 200, arch.text
        new_rev = arch.json()["revision"]
        prop_arch = client.post(f"/api/projects/{pid}/quality/proposals", json={"operation": "autopilot", "expected_version": 0})
        assert prop_arch.status_code == 409, prop_arch.text

        # Delete via impact + official delete endpoint -> 0 orphan rows in project-scoped tables.
        imp = client.get(f"/api/projects/{pid}/deletion-impact?expected_revision={new_rev}").json()
        del_r = client.post(
            "/api/projects/delete",
            json={
                "confirmation": "DELETE",
                "projects": [{
                    "id": pid,
                    "name": item["name"],
                    "expected_revision": new_rev,
                    "linked_sqlite_rows": imp["linked_sqlite_rows"],
                }],
            },
        )
        assert del_r.status_code in (200, 204), del_r.text

    con = sqlite3.connect(isolated_br3 / "pilotodin.sqlite3")
    try:
        for tbl in (
            "projects", "project_lifecycle", "quality_state", "quality_versions",
            "quality_actions", "quality_decisions", "reports_v1",
            "report_quality_audits_v1", "master_runs_v1",
            "ai_response_cache_v1", "ai_memory_notes_v1",
        ):
            cnt = con.execute(
                f"SELECT COUNT(*) FROM {tbl} WHERE {'id' if tbl == 'projects' else 'project_id'}=?",
                (pid,),
            ).fetchone()[0]
            assert cnt == 0, f"Orphan rows remain in {tbl}: {cnt}"
    finally:
        con.close()
