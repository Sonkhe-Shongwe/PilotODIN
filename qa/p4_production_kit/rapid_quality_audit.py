"""Independent original, Quality and lifecycle evidence for isolated Windows QA."""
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
import time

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


def endpoint_record(path, root):
    """Independent, bounded read-only endpoint stamp; never emit raw identifiers."""
    path = owned(path, root)
    before = path.lstat()
    def stamp(st):
        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
             st.st_ino != 0 and st.st_dev != 0 and
             not getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
             "QUALITY_ENDPOINT_IDENTITY")
        need(0 < st.st_size <= 65536, "QUALITY_ENDPOINT_BOUND")
        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_nlink)
    identity = stamp(before)
    with path.open("rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == identity, "QUALITY_ENDPOINT_OPEN_DRIFT")
        raw = stream.read(65537)
        need(len(raw) == before.st_size and stamp(os.fstat(stream.fileno())) == identity,
             "QUALITY_ENDPOINT_READ_DRIFT")
    need(stamp(owned(path, root).lstat()) == identity, "QUALITY_ENDPOINT_PATH_DRIFT")
    digest = hashlib.sha256(raw).hexdigest()
    return {"endpoint_sha256": hashlib.sha256(json.dumps(
                [*identity, digest], separators=(",", ":")).encode()).hexdigest(),
            "bytes": len(raw), "sha256": digest}, identity[:2]


def endpoint_pair(source, source_root, managed, managed_root):
    external, external_id = endpoint_record(source, source_root)
    original, managed_id = endpoint_record(managed, managed_root)
    need(external_id != managed_id and external["sha256"] == original["sha256"]
         and external["bytes"] == original["bytes"], "QUALITY_ENDPOINT_PAIR")
    return {"external": external, "managed": original}


def endpoint_host_scope():
    need(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("GITHUB_RUN_ATTEMPT") == "1" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "Sonkhe-Shongwe/PilotODIN" and
         os.environ.get("GITHUB_REF") == "refs/heads/qa/standing-hosted-engineering",
         "QUALITY_ENDPOINT_HOST_SCOPE")


def witness_scope(scratch, local):
    if local:
        repo = Path(__file__).resolve(strict=True).parents[2]
        root = repo / ".pilotodin-local"
        is_064 = re.fullmatch(r"p4-064-local-[0-9a-f]{8}", scratch.name) is not None
        is_09 = re.fullmatch(r"p4-09-offline-[0-9a-f]{8}", scratch.name) is not None
        need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS")
             and scratch.parent == root and (is_064 or is_09),
             "QUALITY_LOCAL_SCRATCH_SCOPE")
        owned(scratch, Path(repo.anchor))
        marker_name = "native-064-started" if is_064 else "native-09-offline-started"
        marker = owned(scratch / marker_name, scratch)
        marker_info = marker.lstat()
        need(stat.S_ISREG(marker_info.st_mode) and marker_info.st_nlink == 1 and marker_info.st_size == 0,
             "QUALITY_LOCAL_RUN_MARKER")
        home = Path.home()
        bases = [home / "AppData" / name for name in ("Local", "Roaming")]
        need(bases == [Path(os.environ[key]) for key in ("LOCALAPPDATA", "APPDATA")],
             "QUALITY_LOCAL_PROFILE_SCOPE")
        for base in bases:
            owned(base, Path(home.anchor))
        profiles = [base / "com.pilotodin.studio" for base in bases]
        marker_birth = getattr(marker_info, "st_birthtime_ns", marker_info.st_ctime_ns)
        for profile in profiles:
            if os.path.lexists(profile):
                profile_info = owned(profile, profile.parent).lstat()
                profile_birth = getattr(profile_info, "st_birthtime_ns", profile_info.st_ctime_ns)
                need(stat.S_ISDIR(profile_info.st_mode) and profile_birth >= marker_birth,
                     "QUALITY_LOCAL_PROFILE_PREEXISTING")
        return profiles, "pilotodin-rapid-export-" + scratch.name
    endpoint_host_scope()
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    need(scratch.parent == runner and scratch.name == "P4-D1-STATIC-ASSEMBLY-01-binding",
         "QUALITY_SCRATCH_SCOPE")
    owned(scratch, runner)
    local_data = Path(os.environ["LOCALAPPDATA"])
    need(local_data.is_absolute() and local_data.resolve(strict=True) == local_data, "QUALITY_LOCAL_ROOT")
    return [local_data / "com.pilotodin.studio"], "pilotodin-rapid-export-" + os.environ.get("GITHUB_RUN_ID", "")


def _ambient_system_service(pid, name):
    """Return True only for an unrelated Windows OS service process.

    Never exempt product, engine, inference, WebView2, Python, or console roles.
    """
    forbidden = frozenset((
        "pilotodin-desktop.exe", "pilotodin-engine.exe", "pilotodin-inference.exe",
        "msedgewebview2.exe", "vctip.exe", "python.exe", "pythonw.exe",
        "conhost.exe", "openconsole.exe", "pwsh.exe", "powershell.exe", "cmd.exe",
    ))
    if name.casefold() in forbidden:
        return False
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.QueryFullProcessImageNameW.argtypes = (
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
    )
    k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    k32.CloseHandle.restype = wintypes.BOOL
    handle = k32.OpenProcess(0x1000, False, int(pid))
    if not handle:
        return ctypes.get_last_error() == 5
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buf))
        if not k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return False
        full = buf.value.casefold().replace("/", "\\")
    finally:
        k32.CloseHandle(handle)
    prefixes = (
        "c:\\windows\\system32\\",
        "c:\\windows\\syswow64\\",
        "c:\\windows\\winsxs\\",
        "c:\\windows\\systemapps\\",
        "c:\\windows\\immersivecontrolpanel\\",
        "c:\\programdata\\microsoft\\windows defender\\",
    )
    return full.startswith(prefixes)


def local_lifecycle(mode, scratch, session):
    profiles, _ = witness_scope(scratch, local=True)
    need(session in ("admission", "first", "reopen"), "QUALITY_LOCAL_SESSION")
    sys.path.insert(0, str(Path(__file__).resolve(strict=True).parents[2] / "tools"))
    from rapid_native_process_probe import native_snapshot
    from rapid_native_settlement import (
        ROLE_NAMES, checked_process_rows, exclusive_digest, inventory, reject_survivors,
    )

    def sample():
        rows = native_snapshot()
        del rows[os.getpid()]
        return rows

    baseline = scratch / (session + "-baseline.json")
    if mode == "--local-baseline":
        before = sample()
        if session == "admission":
            need(not any(os.path.lexists(profile) for profile in profiles),
                 "QUALITY_LOCAL_PROFILE_PREEXISTING")
        reject_survivors(before, before)
        with baseline.open("x", encoding="utf-8") as output:
            json.dump([{"pid": pid, "birth": birth, "name": name}
                       for pid, (birth, name) in before.items()], output)
        return {"baseline": True}

    baseline = owned(baseline, scratch)
    need(0 < baseline.stat().st_size <= 1024 * 1024, "QUALITY_LOCAL_BASELINE")
    before = checked_process_rows(json.loads(baseline.read_text(encoding="utf-8")), exclude=None)
    reject_survivors(before, before)

    def classify(after):
        need(not any(name in ROLE_NAMES for _, name in after.values()), "QUALITY_LOCAL_ACTIVE_ROLE")
        new = {pid: ident for pid, ident in after.items() if before.get(pid) != ident}
        ambient = {}
        non_system = {}
        for pid, ident in new.items():
            if _ambient_system_service(pid, ident[1]):
                ambient[pid] = ident
            else:
                non_system[pid] = ident
        return non_system, ambient

    deadline = time.monotonic() + 30
    consecutive = 0
    observations = 0
    ambient_names = set()
    last_non_system = {}
    while time.monotonic() < deadline and observations < 60:
        after = sample()
        observations += 1
        non_system, ambient = classify(after)
        last_non_system = non_system
        ambient_names.update(n for _, n in ambient.values())
        if not non_system:
            consecutive += 1
            if consecutive == 2:
                break
        else:
            consecutive = 0
        if time.monotonic() + 0.5 >= deadline:
            break
        time.sleep(0.5)
    if consecutive != 2 and last_non_system:
        names = sorted({n for _, n in last_non_system.values()})
        print("RAPID_SMOKE_QUALITY_SURVIVORS " + json.dumps(names), file=sys.stderr)
    need(consecutive == 2, "QUALITY_LOCAL_SURVIVORS")
    protected_source = scratch / "rapid_synthetic_revenue.csv"
    source = exclusive_digest(scratch, protected_source)
    expected = synthetic_source_bytes()
    need(source == (len(expected), hashlib.sha256(expected).hexdigest()), "QUALITY_SOURCE_BYTES")
    first = [inventory(profile) for profile in profiles]
    need(first[0] is not None and first[0]["entries"] > 0, "QUALITY_LOCAL_PROFILE_MISSING")
    time.sleep(.25)
    need(first == [inventory(profile) for profile in profiles]
         and source == exclusive_digest(scratch, protected_source), "QUALITY_LOCAL_SCRATCH_DRIFT")
    non_system, ambient = classify(sample())
    ambient_names.update(n for _, n in ambient.values())
    if non_system:
        names = sorted({n for _, n in non_system.values()})
        print("RAPID_SMOKE_QUALITY_SURVIVORS " + json.dumps(names), file=sys.stderr)
    need(not non_system, "QUALITY_LOCAL_SURVIVORS")
    return {
        "samples": observations,
        "cleanSamples": 2,
        "survivors": 0,
        "ambientSystemNew": sorted(ambient_names),
    }


def synthetic_source_bytes():
    rows = ["OrderID,Segment,Amount,ReviewGroup"]
    for i in range(24):
        seg = " North " if i == 2 else ("North" if i % 2 == 0 else "South")
        group = "" if i == 4 else ("Green" if i % 2 == 0 else "Blue")
        rows.append(f"C{i+1:04d},{seg},{(i+1)*7},{group}")
    return ("\n".join(rows) + "\n").encode()


def checked_approval_receipts(rows):
    """Independently corroborate each persisted receipt's identity and payload digest.

    A matching digest is consistency evidence, not an authenticated audit log.
    The backend stores the SHA-256 of the exact UTF-8 payload_json bytes.
    """
    seen = set()
    evidence = []
    for proposal_id, version, digest, encoded, consumed in rows:
        need(isinstance(proposal_id, str) and re.fullmatch(r"[a-f0-9]{48}", proposal_id)
             and proposal_id not in seen, "QUALITY_APPROVAL_ID")
        seen.add(proposal_id)
        need(isinstance(encoded, str) and isinstance(digest, str)
             and re.fullmatch(r"[a-f0-9]{64}", digest)
             and hashlib.sha256(encoded.encode("utf-8")).hexdigest() == digest,
             "QUALITY_APPROVAL_HASH")
        payload = json.loads(encoded)
        need(isinstance(payload, dict) and payload.get("expected_version") == version
             and isinstance(payload.get("review_binding"), str)
             and re.fullmatch(r"[a-f0-9]{64}", payload["review_binding"]),
             "QUALITY_APPROVAL_BINDING")
        evidence.append((version, payload, consumed))
    return evidence


def endpoint_capture(mode, scratch, local=False):
    profiles, _ = witness_scope(scratch, local)
    source = owned(scratch / "rapid_synthetic_revenue.csv", scratch)
    expected = synthetic_source_bytes()
    external, _ = endpoint_record(source, scratch)
    need(external["bytes"] == len(expected) and external["sha256"] == hashlib.sha256(expected).hexdigest(),
         "QUALITY_SOURCE_BYTES")
    if mode == "--endpoint-source":
        return {"external": external}
    profile = owned(profiles[0], profiles[0].parent)
    db = owned(profile / "data" / "pilotodin.sqlite3", profile)
    need(db.is_file() and db.stat().st_size <= 32 * 1024 * 1024, "QUALITY_DATABASE_BOUND")
    con = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    try:
        con.execute("PRAGMA query_only=ON")
        con.execute("BEGIN")
        rows = con.execute("SELECT filename,dataset_path FROM projects").fetchall()
        need(len(rows) == 1 and rows[0][0] == source.name, "QUALITY_PROJECT_IDENTITY")
        managed = owned(Path(rows[0][1]), profile)
        need(managed.parent == db.parent / "datasets" and
             re.fullmatch(r"[a-f0-9]{32}\.csv", managed.name) is not None,
             "QUALITY_ORIGINAL_SCOPE")
        pair = endpoint_pair(source, scratch, managed, profile)
        need(pair["external"] == external, "QUALITY_ENDPOINT_PATH_DRIFT")
        if mode != "--endpoint-pair":
            pid_rows = con.execute("SELECT id FROM projects").fetchall()
            need(len(pid_rows) == 1 and re.fullmatch(r"[a-f0-9]{32}", pid_rows[0][0]), "QUALITY_PROJECT_ID")
            pid = pid_rows[0][0]
            version = 1 if mode == "--endpoint-v1" else 0
            need(con.execute("SELECT original_sha256,current_version FROM quality_state WHERE project_id=?", (pid,)).fetchall()
                 == [(external["sha256"],version)], "QUALITY_CURRENT_VERSION")
            has_receipts = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='quality_approval_receipts'"
            ).fetchone() is not None
            if not has_receipts and mode == "--endpoint-v0":
                receipts = []
            else:
                receipts = con.execute(
                    "SELECT proposal_id,expected_version,proposal_hash,payload_json,consumed_at FROM quality_approval_receipts WHERE project_id=?",
                    (pid,),
                ).fetchall()
            checked = checked_approval_receipts(receipts)
            evidence = sorted((v,payload["operation"],bool(consumed)) for v,payload,consumed in checked)
            expected = {"--endpoint-v0":[], "--endpoint-v0-cancel":[(0,"autopilot",False)],
                        "--endpoint-v0-review":[(0,"autopilot",False)]*2,
                        "--endpoint-v1":[(0,"autopilot",False),(0,"autopilot",True)]}
            need(evidence == expected[mode], "QUALITY_RECEIPTS")
            for _, payload, _ in checked:
                steps = payload["steps"]
                need(payload["project_id"] == pid and payload["expected_version"] == 0
                     and len(steps) == 1 and steps[0]["affected_rows"] == 1
                     and steps[0]["proposal"]["kind"] == "trim_whitespace"
                     and steps[0]["proposal"]["column"] == "Segment", "QUALITY_EXACT_APPROVAL_SCOPE")

            actions = con.execute("SELECT id,kind,column_name,source,affected_rows FROM quality_actions WHERE project_id=?", (pid,)).fetchall()
            history = [(v,event,json.loads(ops)) for v,event,ops in con.execute("SELECT version,event,operations_json FROM quality_versions WHERE project_id=? ORDER BY version",(pid,))]
            if version == 1:
                need(len(actions)==1 and actions[0][1:]==("trim_whitespace","Segment","explicit_receipt",1), "QUALITY_ACTION")
                need(history == [(0,"original",[]),(1,"apply",[actions[0][0]])], "QUALITY_HISTORY")
            else:
                need(not actions and history == [(0,"original",[])], "QUALITY_HISTORY")
            pair["quality_version"] = version
        return pair
    finally:
        con.close()


def endpoint_self_test(local=False):
    """Actual NTFS controls in a fresh disposable root, not product acceptance."""
    import tempfile
    import unittest
    if local:
        repo = Path(__file__).resolve(strict=True).parents[2]
        need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS"), "QUALITY_LOCAL_HOST_SCOPE")
        runner = owned(repo / ".pilotodin-local", Path(repo.anchor))
    else:
        endpoint_host_scope()
        runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    class Tests(unittest.TestCase):
        def setUp(self):
            self.tmp = tempfile.TemporaryDirectory(prefix="pilotodin-endpoint-", dir=runner)
            self.addCleanup(self.tmp.cleanup)
            self.root = Path(self.tmp.name).resolve(strict=True)
            self.external = self.root / "external.csv"
            self.managed = self.root / "managed.csv"
            self.raw = b"OrderID,Amount\n1,7\n"
            for file in (self.external, self.managed):
                file.write_bytes(self.raw)
        def pair(self):
            return endpoint_pair(self.external, self.root, self.managed, self.root)
        def test_distinct_equal_content_and_stability(self):
            before = self.pair()
            self.assertEqual(before, self.pair())
            self.assertEqual(before["external"]["sha256"], before["managed"]["sha256"])
            self.assertNotEqual(before["external"]["endpoint_sha256"],
                                before["managed"]["endpoint_sha256"])
        def test_content_mutation_refused(self):
            self.managed.write_bytes(b"OrderID,Amount\n1,8\n")
            with self.assertRaisesRegex(RuntimeError, "QUALITY_ENDPOINT_PAIR"):
                self.pair()
        def test_same_bytes_replacement_detected(self):
            before = self.pair()
            replacement = self.root / "replacement.csv"
            replacement.write_bytes(self.raw)
            os.replace(replacement, self.managed)
            after = self.pair()
            self.assertNotEqual(before["managed"]["endpoint_sha256"],
                                after["managed"]["endpoint_sha256"])
            self.assertEqual(before["managed"]["sha256"], after["managed"]["sha256"])
        def test_hardlink_refused(self):
            os.link(self.external, self.root / "alias.csv")
            with self.assertRaisesRegex(RuntimeError, "QUALITY_ENDPOINT_IDENTITY"):
                self.pair()
        def test_same_endpoint_refused(self):
            with self.assertRaisesRegex(RuntimeError, "QUALITY_ENDPOINT_PAIR"):
                endpoint_pair(self.external, self.root, self.external, self.root)
        def test_empty_and_out_of_scope_refused(self):
            self.managed.write_bytes(b"")
            with self.assertRaisesRegex(RuntimeError, "QUALITY_ENDPOINT_BOUND"):
                self.pair()
            other = self.root / "other"
            other.mkdir()
            with self.assertRaisesRegex(RuntimeError, "QUALITY_PATH_SCOPE"):
                endpoint_record(self.external, other)
        def test_timestamp_change_detected(self):
            before = self.pair()
            info = self.managed.stat()
            os.utime(self.managed, ns=(info.st_atime_ns, info.st_mtime_ns - 2000000000))
            self.assertNotEqual(before["managed"]["endpoint_sha256"],
                                self.pair()["managed"]["endpoint_sha256"])
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    need(result.wasSuccessful() and result.testsRun == 7, "QUALITY_ENDPOINT_SELF_TEST")
    print("PDP_INDEPENDENT_ENDPOINT_METHOD_FIXTURES_PASS 7", flush=True)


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

def verify_exports(con, pid, export_dir, expected_rows, db, export_name):
    need(export_dir.parent == Path.home() / "Documents" and
         export_dir.name == export_name, "QUALITY_EXPORT_SCOPE")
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
        output_stamp, _ = endpoint_record(path, export_dir)
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        need(len(raw) == output_stamp["bytes"] and digest == output_stamp["sha256"]
             and endpoint_record(path, export_dir)[0] == output_stamp, "QUALITY_EXPORT_PATH_DRIFT")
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
        outputs.append({"format":fmt,"version":version,"rows":len(actual)-1,"sha256":digest,
                        "endpoint_sha256":output_stamp["endpoint_sha256"]})
    for op, _, fmt, _, _, _ in records:
        need(re.fullmatch(r"[a-f0-9]{32}",op) is not None and
             not os.path.lexists(db.parent / "export_tmp" / ("pilotodin-"+op+"."+fmt)), "QUALITY_EXPORT_SCRATCH")
    return {"outputs":outputs,"released":3,"cancel_destination_absent":True}

def main(scratch, export_dir, local=False):
    profiles, export_name = witness_scope(scratch, local)
    if not local:
        need(re.fullmatch(r"[0-9]+", os.environ.get("GITHUB_RUN_ID", "")) is not None, "QUALITY_RUN_SCOPE")
    profile = owned(profiles[0], profiles[0].parent)
    source = owned(scratch / "rapid_synthetic_revenue.csv", scratch)
    need(source.is_file() and source.stat().st_size <= 65536, "QUALITY_SOURCE_SCOPE")
    raw = source.read_bytes()
    need(raw == synthetic_source_bytes(), "QUALITY_SOURCE_BYTES")
    digest = hashlib.sha256(raw).hexdigest()
    db = owned(profile / "data" / "pilotodin.sqlite3", profile)
    need(db.is_file(), "QUALITY_DATABASE_IDENTITY")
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
        receipts = con.execute("SELECT proposal_id,expected_version,proposal_hash,payload_json,consumed_at FROM quality_approval_receipts WHERE project_id=?", (pid,)).fetchall()
        checked = checked_approval_receipts(receipts)
        need(all(payload.get("project_id") == pid for _,payload,_ in checked), "QUALITY_APPROVAL_BINDING")
        evidence = sorted((v,payload["operation"],bool(consumed)) for v,payload,consumed in checked)
        need(evidence == [(0,"autopilot",False),(0,"autopilot",True),(1,"undo",True),(2,"restore",True)], "QUALITY_RECEIPTS")
        endpoints=endpoint_pair(source,scratch,original,profile)
        exports=verify_exports(con,pid,export_dir,list(csv.reader(io.StringIO(raw.decode("utf-8"),newline=""))),db,export_name)
        print(json.dumps({"version":3,"versions":4,"consumed":3,"cancelled":1,"sha256":digest,"exports":exports,"endpoints":endpoints,
                          "history_sha256":hashlib.sha256(json.dumps(actual,separators=(",",":")).encode()).hexdigest()},
                         sort_keys=True))
    finally:
        con.close()

if __name__ == "__main__":
    try:
        args = sys.argv[1:]
        local = args[:1] == ["--local"]
        if local:
            args = args[1:]
        if args == ["--endpoint-self-test"]:
            endpoint_self_test(local)
        elif len(args) == 2 and args[0] in ("--endpoint-source", "--endpoint-pair", "--endpoint-v0", "--endpoint-v0-cancel", "--endpoint-v0-review", "--endpoint-v1"):
            print(json.dumps(endpoint_capture(args[0], Path(args[1]), local), sort_keys=True))
        elif local and len(args) == 3 and args[0] in ("--local-baseline", "--local-settlement"):
            print(json.dumps(local_lifecycle(args[0], Path(args[1]), args[2]), sort_keys=True))
        else:
            need(len(args) == 2, "QUALITY_ARGS")
            main(Path(args[0]), Path(args[1]), local)
    except Exception as exc:
        print("RAPID_SMOKE_QUALITY_AUDIT_STOP " + (str(exc) if re.fullmatch(r"QUALITY_[A-Z_]+",str(exc)) else type(exc).__name__),file=sys.stderr)
        sys.exit(1)
