"""Read-only original and Quality receipt witness for isolated hosted Windows."""
import csv
import hashlib
import io
import json
import zipfile
import xml.etree.ElementTree as ET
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

def decoded_xlsx(raw):
    """Independent bounded OOXML read, not the product's writer."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.testzip() is None and len(z.infolist()) < 30 and
             sum(i.file_size for i in z.infolist()) <= 262144, "QUALITY_XLSX_BOUND")
        sheet_names = [n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", n)]
        need(sheet_names == ["xl/worksheets/sheet1.xml"], "QUALITY_XLSX_SHEET")
        root = ET.fromstring(z.read(sheet_names[0]))
        need(not root.findall(".//" + ns + "f"), "QUALITY_XLSX_FORMULA")
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = ["".join(t.text or "" for t in si.iter(ns + "t"))
                      for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(ns + "si")]
        result = []
        for index, row in enumerate(root.findall("./" + ns + "sheetData/" + ns + "row"), 1):
            need(row.get("r") == str(index), "QUALITY_XLSX_ROW")
            values = [""] * 4
            seen = set()
            for cell in row.findall(ns + "c"):
                m = re.fullmatch(r"([A-D])([0-9]+)", cell.get("r", ""))
                need(m is not None and int(m[2]) == index and m[1] not in seen, "QUALITY_XLSX_CELL")
                seen.add(m[1])
                kind = cell.get("t", "n")
                value = cell.findtext(ns + "v", default="")
                if kind == "inlineStr":
                    value = "".join(t.text or "" for t in cell.iter(ns + "t"))
                elif kind == "s":
                    value = shared[int(value)]
                else:
                    need(kind in ("n", "str"), "QUALITY_XLSX_TYPE")
                values[ord(m[1]) - ord("A")] = value
            result.append(values)
        return result

def verify_exports(con, pid, export_dir, expected_rows, db):
    need(export_dir.parent == Path.home() / "Documents" and
         export_dir.name == "pilotodin-rapid-export-" + os.environ["GITHUB_RUN_ID"], "QUALITY_EXPORT_SCOPE")
    owned(export_dir, Path.home())
    need(sorted(p.name for p in export_dir.iterdir()) ==
         ["rapid_current_v3.csv", "rapid_historical_v0.xlsx"], "QUALITY_EXPORT_FILES")
    records = con.execute("SELECT operation_id,quality_version,format,expected_bytes,sha256,state "
                          "FROM export_publications_v1 WHERE subject_id=? ORDER BY created_at", (pid,)).fetchall()
    need(len(records) == 3 and all(r[5] == "released" for r in records), "QUALITY_EXPORT_RECEIPTS")
    need(sorted((r[1],r[2]) for r in records) == [(0,"xlsx"),(3,"csv"),(3,"csv")], "QUALITY_EXPORT_VERSIONS")
    outputs = []
    for filename, version, fmt in (("rapid_current_v3.csv",3,"csv"),("rapid_historical_v0.xlsx",0,"xlsx")):
        path = owned(export_dir / filename, export_dir)
        need(path.is_file() and 0 < path.stat().st_size <= 65536, "QUALITY_EXPORT_BOUND")
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        matches = [r for r in records if r[1:6] == (version,fmt,len(raw),digest,"released")]
        need(len(matches) == (2 if fmt == "csv" else 1), "QUALITY_EXPORT_RECEIPT_HASH")
        expected = [r.copy() for r in expected_rows]
        if version == 3:
            expected[3][1] = "North"
        if fmt == "csv":
            need(raw.startswith(bytes.fromhex("efbbbf")), "QUALITY_EXPORT_CSV_BOM")
            actual = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline="")))
        else:
            actual = decoded_xlsx(raw)
        need(actual == expected, "QUALITY_EXPORT_CELLS")
        outputs.append({"format":fmt,"version":version,"rows":len(actual)-1,"sha256":digest})
    for op, _, fmt, _, _, _ in records:
        need(re.fullmatch(r"[a-f0-9]{32}",op) is not None and
             not os.path.lexists(db.parent / "export_tmp" / ("pilotodin-"+op+"."+fmt)), "QUALITY_EXPORT_SCRATCH")
    return {"outputs":outputs,"released":3,"cancel_destination_absent":True}

def main():
    need(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "Sonkhe-Shongwe/PilotODIN" and
         os.environ.get("GITHUB_REF") == "refs/heads/qa/standing-hosted-engineering", "QUALITY_HOST_SCOPE")
    need(len(sys.argv) == 3, "QUALITY_ARGS")
    need(re.fullmatch(r"[0-9]+",os.environ.get("GITHUB_RUN_ID","")) is not None, "QUALITY_RUN_SCOPE")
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
        exports=verify_exports(con,pid,Path(sys.argv[2]),list(csv.reader(io.StringIO(raw.decode("utf-8"),newline=""))),db)
        print(json.dumps({"version":3,"versions":4,"consumed":3,"cancelled":1,"sha256":digest,"exports":exports,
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
