"""User-confirmed deletion in the isolated Live Dev workspace.

SQLite is the durable journal: PREPARED keeps all catalogue rows, COMMITTED
keeps the exact quarantine manifest until cleanup succeeds. Never remove an
external file, follow a link, or purge a path merely because it is present.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from contextlib import closing
from . import storage, artifact_publication, project_delete_impact
from .project_lifecycle import ProjectLifecycleError

TABLE = "project_deletions_v1"
ID = re.compile(r"[a-f0-9]{32}\Z")
DATA = re.compile(r"[a-f0-9]{32}\.(csv|xlsx)\Z", re.I)
MODEL = re.compile(r"[a-z][a-z0-9_]{0,63}\.joblib\Z")
DDL = """CREATE TABLE IF NOT EXISTS project_deletions_v1 (
 operation_id TEXT PRIMARY KEY, state TEXT NOT NULL CHECK(state IN ('prepared','committed')),
 manifest TEXT NOT NULL)"""

def enabled():
    # server_entry independently admits only the checkout's isolated dev home.
    return (os.environ.get("PILOTODIN_SERVER_MODE") == "dev"
            and storage.HOME == Path(__file__).resolve().parents[1] / ".pilotodin-dev-data")

def refuse(message):
    raise ProjectLifecycleError(message, 409)

class ExclusiveDeletion:
    """Wait for ordinary HTTP work to settle, including response/background tasks.
    The existing process workspace lease excludes a second backend writer.
    Persisted training/ODIN/publication states are checked under the DB lock.
    """
    def __init__(self, app):
        self.app = app
        self.active = 0
        self.exclusive = False

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or not enabled():
            return await self.app(scope, receive, send)
        deleting = scope.get("method") == "POST" and scope.get("path") == "/api/projects/delete"
        if self.exclusive or (deleting and self.active):
            from starlette.responses import JSONResponse
            return await JSONResponse({"detail": "Other workspace requests are active. Close other tabs or stop work, then try again."}, status_code=409)(scope, receive, send)
        if deleting:
            self.exclusive = True
        self.active += 1
        try:
            await self.app(scope, receive, send)
        finally:
            self.active -= 1
            if deleting:
                self.exclusive = False

def _exists(path):
    try:
        path.lstat()
        return True
    except FileNotFoundError:
        return False

def _identity(path, directory=False):
    storage.check_write_path(path, directory=directory, require_owned=True)
    st = path.lstat()
    if (not st.st_ino or stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400
            or (not stat.S_ISDIR(st.st_mode) if directory else
                not stat.S_ISREG(st.st_mode) or st.st_nlink != 1)):
        refuse("A managed artifact has an unsafe identity.")
    result = {"dev": st.st_dev, "ino": st.st_ino}
    if not directory:
        with path.open("rb") as stream:
            if not os.path.samestat(st, os.fstat(stream.fileno())):
                refuse("An artifact changed during deletion review.")
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        storage.check_write_path(path, expected=st, require_owned=True)
        result.update(size=st.st_size, sha256=digest)
    return result

def _snapshot(path, directory):
    root = _identity(path, directory)
    files = {}
    if directory:
        for child in sorted(path.iterdir()):
            if not MODEL.fullmatch(child.name) or len(files) >= 6:
                refuse("Unrecognised model artifacts need review before deletion.")
            files[child.name] = _identity(child)
    return {"root": root, "files": files}

def _paths(op, index, item):
    rel = Path(item["path"])
    if not ID.fullmatch(op) or len(rel.parts) != 2 or (
        rel.parts[0] == "datasets" and not DATA.fullmatch(rel.name)
        or rel.parts[0] == "models" and not ID.fullmatch(rel.name)
        or rel.parts[0] not in ("datasets", "models")
    ):
        refuse("Deletion journal contains an invalid managed path.")
    original = storage.HOME / rel
    return original, original.parent / (".delete-" + op + "-" + str(index)), rel.parts[0] == "models"

def _tables(con):
    return {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}

def _idle(con, tables):
    # A cancelled run may still own a worker until its exit settles.
    autonomy = sys.modules.get(__package__ + ".autonomy")
    if autonomy is not None:
        with autonomy._LOCK:
            if autonomy._ACTIVE:
                refuse("Wait for ODIN workers to finish before deleting projects.")
    for table, col, states in (
        ("experiments", "status", "('queued','running')"),
        ("odin_runs", "status", "('queued','running','waiting_for_resources')"),
        ("master_runs_v1", "status", "('queued','running','waiting_for_resources')"),
        ("artifact_publications_v1", "state", "('intent','staged','publishing')"),
        ("model_publications_v1", "state", "('intent','staged','publishing')"),
        ("export_publications_v1", "state", "('intent','staged','ready','transferring')"),
    ):
        if table in tables and con.execute("SELECT 1 FROM "+table+" WHERE "+col+" IN "+states+" LIMIT 1").fetchone():
            refuse("Finish active training, ODIN work or transfers before deleting projects.")

# Child rows first; every predicate is an application-owned constant.
INDIRECT = (
    ("experiment_progress_events", "experiment_id IN (SELECT id FROM experiments WHERE project_id=?)"),
    ("experiment_run_controls", "experiment_id IN (SELECT id FROM experiments WHERE project_id=?)"),
    ("evidence_v1", "investigation_id IN (SELECT id FROM investigations_v1 WHERE project_id=?)"),
    ("odin_run_steps", "run_id IN (SELECT id FROM odin_runs WHERE project_id=?)"),
    ("master_run_steps_v1", "run_id IN (SELECT id FROM master_runs_v1 WHERE project_id=?)"),
    ("report_revisions_v1", "report_id IN (SELECT id FROM reports_v1 WHERE project_id=?)"),
)
DIRECT = (
    "quality_approval_receipts", "quality_decisions", "quality_actions", "quality_versions", "quality_state",
    "semantic_human_review_events", "semantic_human_reviews", "semantic_business_context", "target_business_context",
    "model_publications_v1", "experiments", "odin_runs", "master_runs_v1", "investigations_v1",
    "report_quality_audits_v1", "reports_v1", "explore_snapshots_v1",
    "ai_response_cache_v1", "ai_memory_notes_v1", "project_lifecycle",
)
RECEIPTS = (("artifact_publications_v1", "kind='dataset' AND subject_id=?"), ("export_publications_v1", "subject_id=?"))
DELETE_ROWS = INDIRECT + tuple((name, "project_id=?") for name in DIRECT) + RECEIPTS + (("projects", "id=?"),)

def _plan(con, selection):
    tables = _tables(con)
    if tables - project_delete_impact.KNOWN_TABLES - {TABLE}:
        refuse("Unclassified database tables must be reviewed before deletion.")
    if con.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' LIMIT 1").fetchone():
        refuse("Unreviewed database triggers prevent deletion.")
    _idle(con, tables)
    if not 1 <= len(selection) <= 100 or len({x["id"] for x in selection}) != len(selection):
        refuse("Select between one and 100 distinct projects.")
    owned = []
    all_sources = list(con.execute("SELECT id,dataset_path FROM projects"))
    for item in selection:
        pid = item["id"]
        if not ID.fullmatch(pid):
            refuse("Invalid project identity.")
        row = con.execute("SELECT p.name,p.dataset_path,COALESCE(l.revision,0) revision FROM projects p LEFT JOIN project_lifecycle l ON l.project_id=p.id WHERE p.id=?", (pid,)).fetchone()
        if row is None or row["revision"] != item["expected_revision"] or row["name"] != item["name"]:
            refuse("A selected project changed. Review the selection again.")
        count = sum(con.execute(query,(pid,)).fetchone()[0] for key,_,_,query in project_delete_impact.COUNTS if key in tables)
        if count != item["linked_sqlite_rows"]:
            refuse("Project records changed after review. Review again.")
        path = Path(row["dataset_path"])
        home = storage.HOME
        if path.parent != home / "datasets" or not DATA.fullmatch(path.name):
            refuse("An original source is outside the directly managed dataset folder. No project was deleted.")
        storage.check_write_path(path.parent, directory=True, require_owned=True)
        # A historical source may be missing, but its path must still be managed.
        if _exists(path):
            snapshot = _snapshot(path, False)
            for other in all_sources:
                if other["id"] == pid:
                    continue
                other_path = Path(other["dataset_path"])
                if not other_path.is_absolute():
                    refuse("An ambiguous catalogue source prevents deletion.")
                if other_path.resolve(strict=False) == path.resolve(strict=False):
                    refuse("Another project references this source.")
                try:
                    if os.path.samestat(path.stat(), other_path.stat()):
                        refuse("Another project references this source.")
                except FileNotFoundError:
                    pass
            owned.append({"path": path.relative_to(home).as_posix(), **snapshot})
        elif any(other["id"] != pid and Path(other["dataset_path"]).resolve(strict=False) == path.resolve(strict=False) for other in all_sources):
            refuse("Another project references this source.")
        if _exists(path.with_name(path.name+".uploading")):
            refuse("An unsettled upload artifact needs review.")
        for eid, in con.execute("SELECT id FROM experiments WHERE project_id=?", (pid,)):
            if not ID.fullmatch(eid):
                refuse("Invalid model artifact identity.")
            model = home / "models" / eid
            if _exists(model):
                owned.append({"path": model.relative_to(home).as_posix(), **_snapshot(model, True)})
    if len({item["path"].casefold() for item in owned}) != len(owned):
        refuse("Selected projects share managed artifacts.")
    return {"ids": [item["id"] for item in selection], "items": owned}

def _move(source, destination, directory, item):
    if _snapshot(source, directory) != {"root": item["root"], "files": item["files"]}:
        refuse("An artifact changed after review.")
    storage.check_write_path(destination, directory=directory, absent=True, require_owned=True)
    if _exists(destination):
        refuse("Deletion quarantine collision.")
    source.rename(destination)
    if _snapshot(destination, directory) != {"root": item["root"], "files": item["files"]}:
        refuse("Quarantine identity changed.")

def _purge(path, directory, item):
    if not _exists(path):
        return
    if directory:
        if _identity(path, True) != item["root"]:
            refuse("Quarantine directory identity changed.")
        for child in path.iterdir():
            if child.name not in item["files"] or _identity(child) != item["files"][child.name]:
                refuse("Quarantine contains an unexpected artifact.")
        for child in path.iterdir():
            storage.check_write_path(child, require_owned=True)
            child.unlink()
        storage.check_write_path(path, directory=True, require_owned=True)
        path.rmdir()
    else:
        if _identity(path) != item["root"]:
            refuse("Quarantine file identity changed.")
        path.unlink()

def recover():
    """Run before serving requests, or immediately after the deletion transaction."""
    if not enabled():
        return
    with closing(storage.connect()) as con:
        if TABLE not in _tables(con):
            return
        records = con.execute("SELECT operation_id,state,manifest FROM "+TABLE).fetchall()
    for record in records:
        op, state, raw = record
        plan = json.loads(raw)
        ids = plan["ids"]
        if not ids or not all(ID.fullmatch(pid) for pid in ids) or len(set(ids)) != len(ids):
            refuse("Deletion journal identity is invalid.")
        with closing(storage.connect()) as con:
            present = sum(con.execute("SELECT COUNT(*) FROM projects WHERE id=?", (pid,)).fetchone()[0] for pid in ids)
        if (state == "prepared" and present != len(ids)) or (state == "committed" and present):
            refuse("Deletion journal and catalogue disagree.")
        for index, item in enumerate(plan["items"]):
            original, quarantine, directory = _paths(op,index,item)
            if state == "prepared":
                if _exists(quarantine):
                    if _exists(original):
                        refuse("Original and quarantine both exist. Recovery stopped.")
                    _move(quarantine,original,directory,item)
                elif not _exists(original) or _snapshot(original,directory) != {"root":item["root"],"files":item["files"]}:
                    refuse("Original artifact could not be restored.")
            elif state == "committed":
                if _exists(original):
                    refuse("Original path reappeared after deletion. Recovery stopped.")
                _purge(quarantine,directory,item)
            else:
                refuse("Unknown deletion journal state.")
        with storage.connect() as con:
            artifact_publication.begin_durable(con)
            con.execute("DELETE FROM "+TABLE+" WHERE operation_id=? AND state=?", (op,state))

def delete_selected(selection):
    if not enabled():
        refuse("Permanent deletion is currently available only in isolated Live Dev.")
    storage.check_write_path(storage.HOME / "datasets", directory=True, require_owned=True)
    recover()
    op = storage.uid()
    with storage.connect() as con:
        artifact_publication.begin_durable(con)
        con.execute(DDL)
        plan = _plan(con,selection)
        con.execute("INSERT INTO "+TABLE+" VALUES (?,?,?)", (op,"prepared",json.dumps(plan)))
    committed = False
    try:
        with storage.connect() as con:
            artifact_publication.begin_durable(con)
            if _plan(con,selection) != plan:
                refuse("Project or artifact inventory changed. No deletion committed.")
            for index,item in enumerate(plan["items"]):
                original, quarantine, directory = _paths(op,index,item)
                _move(original,quarantine,directory,item)
            tables = _tables(con)
            for pid in plan["ids"]:
                for table, predicate in DELETE_ROWS:
                    if table in tables:
                        con.execute("DELETE FROM "+table+" WHERE "+predicate,(pid,))
                if any(con.execute(query,(pid,)).fetchone()[0] for key,_,_,query in project_delete_impact.COUNTS if key in tables):
                    refuse("Linked records remain. Deletion rolled back.")
            con.execute("UPDATE "+TABLE+" SET state='committed' WHERE operation_id=? AND state='prepared'",(op,))
        committed = True
    except Exception:
        # Transaction rollback leaves all original rows and the PREPARED journal.
        # Recovery restores staged files; if recovery fails the journal remains.
        recover()
        raise
    if committed:
        try:
            recover()
        except (OSError, RuntimeError, ValueError):
            return {"deleted": plan["ids"], "cleanup_pending": True}
    return {"deleted": plan["ids"], "cleanup_pending": False}
