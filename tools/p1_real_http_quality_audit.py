"""Read-only independent original-byte audit of the generated Quality C fixture."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

def main(pid):
    if os.environ.get("CI") != "true" or os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("P1_REAL_HTTP_E2E") != "1":
        raise RuntimeError("Disposable CI required")
    run = os.environ.get("GITHUB_RUN_ID", "")
    if not re.fullmatch(r"[0-9]+", run) or not re.fullmatch(r"[a-f0-9]{32}", pid):
        raise RuntimeError("Fixture identity")
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    home = Path(os.environ["PILOTODIN_HOME"])
    if home != runner / ("pilotodin-p1-real-http-" + run) or home.resolve(strict=True) != home:
        raise RuntimeError("Fixture workspace")
    db = home / "pilotodin.sqlite3"
    if not db.is_file() or db.is_symlink():
        raise RuntimeError("Fixture database")
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as con:
        con.execute("PRAGMA query_only=ON")
        row = con.execute("SELECT p.filename,p.dataset_path,q.original_sha256,q.current_version FROM projects p JOIN quality_state q ON p.id=q.project_id WHERE p.id=?", (pid,)).fetchone()
    if not row or row[0] != "pilotodin_p1_http_approval_C.csv":
        raise RuntimeError("Not generated Quality C")
    path = Path(row[1])
    if path.parent != home / "datasets" or path.resolve(strict=True) != path or path.is_symlink() or not re.fullmatch(r"[a-f0-9]{32}\.csv", path.name) or path.stat().st_size > 65536:
        raise RuntimeError("Fixture original path")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != row[2]:
        raise RuntimeError("Original hash mismatch")
    print(json.dumps({"version": row[3], "sha256": digest}))

if __name__ == "__main__":
    main(sys.argv[1])
