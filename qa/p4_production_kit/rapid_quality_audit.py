"""Read-only original and Quality receipt witness for isolated hosted Windows."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys

def need(ok, label):
    if not ok:
        raise RuntimeError(label)

def owned(path, root):
    need(path.is_relative_to(root) and path.resolve(strict=True) == path, "QUALITY_PATH_SCOPE")
    for item in (path, *path.parents):
        if not item.is_relative_to(root):
            break
        attrs = item.lstat()
        need(not item.is_symlink() and not getattr(attrs, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
             "QUALITY_REPARSE_POINT")
    return path

def main():
    need(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "Sonkhe-Shongwe/PilotODIN" and
         os.environ.get("GITHUB_REF") == "refs/heads/qa/standing-hosted-engineering", "QUALITY_HOST_SCOPE")
    need(len(sys.argv) == 2, "QUALITY_ARGS")
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    scratch = Path(sys.argv[1])
    need(scratch.parent == runner and scratch.name == "P4-D1-STATIC-ASSEMBLY-01-binding", "QUALITY_SCRATCH_SCOPE")
    owned(scratch, runner)
    profile = owned(scratch / "app-profile", scratch)
    source = owned(scratch / "rapid_synthetic_revenue.csv", scratch)
    need(source.is_file() and source.stat().st_size <= 65536, "QUALITY_SOURCE_SCOPE")
    raw = source.read_bytes()
    rows = ["OrderID,Segment,Amount,ReviewGroup"]
    for i in range(24):
        seg = " North " if i == 2 else ("North" if i % 2 == 0 else "South")
        group = "" if i == 4 else ("Green" if i % 2 == 0 else "Blue")
        rows.append(f"C{i+1:04d},{seg},{(i+1)*7},{group}")
    need(raw == ("\n".join(rows) + "\n").encode(), "QUALITY_SOURCE_BYTES")
    digest = hashlib.sha256(raw).hexdigest()
    dbs = []
    # Only traverse the shallow application profile, not the browser cache.
    for here, dirs, files in os.walk(profile, followlinks=False):
        p = Path(here)
        owned(p, profile)
        dirs[:] = [d for d in dirs if d != "webview" and len(p.relative_to(profile).parts) < 5]
        for name in dirs:
            owned(p / name, profile)
        if "pilotodin.sqlite3" in files:
            dbs.append(owned(p / "pilotodin.sqlite3", profile))
    need(len(dbs) == 1 and dbs[0].parent.name == "data", "QUALITY_DATABASE_IDENTITY")
    db = dbs[0]
    need(db.stat().st_size <= 32 * 1024 * 1024, "QUALITY_DATABASE_BOUND")
    con = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    try:
        con.execute("PRAGMA query_only=ON")
        con.execute("BEGIN")
        projects = con.execute("SELECT id,filename,dataset_path FROM projects").fetchall()
        need(len(projects) == 1 and projects[0][1] == source.name, "QUALITY_PROJECT_IDENTITY")
        pid, _, path = projects[0]
        need(re.fullmatch(r"[a-f0-9]{32}", pid) is not None, "QUALITY_PROJECT_ID")
        original = owned(Path(path), profile)
        need(original.parent == db.parent / "datasets" and
             re.fullmatch(r"[a-f0-9]{32}\.csv", original.name) is not None and
             original.stat().st_size == len(raw) and original.read_bytes() == raw, "QUALITY_ORIGINAL_BYTES")
        state = con.execute("SELECT original_sha256,current_version FROM quality_state WHERE project_id=?", (pid,)).fetchall()
        need(state == [(digest, 3)], "QUALITY_CURRENT_VERSION")
        actions = con.execute("SELECT id,kind,column_name,source,affected_rows FROM quality_actions WHERE project_id=?", (pid,)).fetchall()
        need(len(actions) == 1 and actions[0][1:] == ("trim_whitespace", "Segment", "explicit_receipt", 1), "QUALITY_ACTION")
        action = actions[0][0]
        history = con.execute("SELECT version,event,operations_json FROM quality_versions WHERE project_id=? ORDER BY version", (pid,)).fetchall()
        actual = [(v, event, json.loads(ops)) for v,event,ops in history]
        need(actual == [(0,"original",[]),(1,"apply",[action]),(2,"undo",[]),(3,"restore",[action])], "QUALITY_HISTORY")
        receipts = con.execute("SELECT expected_version,payload_json,consumed_at FROM quality_approval_receipts WHERE project_id=?", (pid,)).fetchall()
        evidence = sorted((v,json.loads(payload)["operation"],bool(consumed)) for v,payload,consumed in receipts)
        need(evidence == [(0,"autopilot",False),(0,"autopilot",True),(1,"undo",True),(2,"restore",True)], "QUALITY_RECEIPTS")
        print(json.dumps({"version":3,"versions":4,"consumed":3,"cancelled":1,"sha256":digest,
                          "history_sha256":hashlib.sha256(json.dumps(actual,separators=(",",":")).encode()).hexdigest()},
                         sort_keys=True))
    finally:
        con.close()

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("RAPID_SMOKE_QUALITY_AUDIT_STOP " + (str(exc) if re.fullmatch(r"QUALITY_[A-Z_]+",str(exc)) else type(exc).__name__),file=sys.stderr)
        sys.exit(1)
