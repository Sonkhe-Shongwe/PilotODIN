"""One read-only diagnostic: two pinned publisher wheels, no extraction or install."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import wheel_archive_inspector_v2 as v2
import path_refusal_diagnostic as diag

OP = "P4-D1-TWO-WHEEL-PATH-DIAG-01"

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def emit(kind, **data):
    print("PATH_DIAG_" + kind, json.dumps(data, sort_keys=True, ensure_ascii=True), flush=True)

def inventory(raw):
    # Secondary inventory only; never overrides strict v2 result.
    findings = []
    count = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) <= v2.MAX_MEMBERS, "INVENTORY_LIMIT")
        for entry in entries:
            encoding = "utf-8" if entry.flag_bits & 0x800 else "cp437"
            name = entry.orig_filename.encode(encoding)
            try:
                v2.classify_entry(name, entry.external_attr)
            except v2.Blocked as exc:
                if str(exc) == "UNSAFE_PATH":
                    count += 1
                    if len(findings) < 64:
                        findings.append(dict(diag.describe(name, "central_inventory"),
                                             attrs=hex(entry.external_attr), flags=hex(entry.flag_bits),
                                             creator=entry.create_system, directory=entry.is_dir(),
                                             expanded=entry.file_size))
    return {"count": count, "truncated": count > len(findings), "findings": findings}

def main():
    need(os.name == "nt" and sys.version_info[:3] == (3,11,9) and os.environ.get("GITHUB_ACTIONS") == "true"
         and os.environ.get("GITHUB_REPOSITORY") == "Sonkhe-Shongwe/PilotODIN"
         and os.environ.get("GITHUB_REF") == "refs/heads/qa/standing-hosted-engineering"
         and os.environ.get("GITHUB_RUN_ATTEMPT") == "1" and os.environ.get("PREFLIGHT_OPERATION") == OP, "HOST")
    plan = json.loads((ROOT / "python_inputs.PROPOSED.json").read_text(encoding="utf-8"))
    rows = [r for r in plan["rows"] if r["filename"] in diag.PINS]
    need(len(rows) == len({r["filename"] for r in rows}) == 2
         and sum(r["bytes"] for r in rows) == 37483775, "BATCH")
    for r in rows:
        need((r["bytes"], r["sha256"]) == diag.PINS[r["filename"]]
             and re.fullmatch(r"https://files\.pythonhosted\.org/packages/[a-f0-9]{2}/[a-f0-9]{2}/[a-f0-9]{60}/"+re.escape(r["filename"]), r["url"]), "ROW")
    curl = Path(r"C:\Windows\System32\curl.exe")
    need(curl.is_file(), "CURL")
    start = time.monotonic()
    results = []
    with tempfile.TemporaryDirectory(prefix=OP+"-", dir=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)) as folder:
        root = Path(folder)
        for row in rows:
            fn = row["filename"]
            path = root / fn
            remain = min(90, int(180 - (time.monotonic() - start)))
            need(remain > 0, "DEADLINE")
            subprocess.run([str(curl),"--disable","--silent","--show-error","--fail","--proto","=https",
                            "--noproxy","*","--retry","0","--connect-timeout","10","--max-time",str(remain),
                            "--max-filesize",str(row["bytes"]),"--header","Accept-Encoding: identity",
                            "--no-ssl-auto-client-cert","--max-redirs","0","--output",str(path),"--url",row["url"]],
                           check=True, timeout=remain+5)
            need(path.is_file() and not path.is_symlink() and path.stat().st_size == row["bytes"], "BODY_SIZE:"+fn)
            raw = path.read_bytes()
            need(hashlib.sha256(raw).hexdigest() == row["sha256"], "BODY_HASH:"+fn)
            result = diag.observe(v2, raw, row)
            if result["status"] == "REFUSED" and result["reason"] == "UNSAFE_PATH":
                try:
                    result["central_inventory"] = inventory(raw)
                except (ValueError, UnicodeError, zipfile.BadZipFile, RuntimeError) as exc:
                    result["inventory_error"] = type(exc).__name__
            if result["status"] == "PASS":
                result["receipt"] = {k: result["receipt"][k] for k in ("filename","bytes","sha256","metadata_sha256","members","directory_entries")}
            emit("ROW", body_sha256=row["sha256"], body_bytes=row["bytes"], **result)
            results.append(result)
    emit("SCRATCH_REMOVED", removed=not root.exists())
    complete = len(results) == 2 and all(x["status"] == "REFUSED" and x.get("reason") == "UNSAFE_PATH" and x.get("path") and not x["path"].get("truncated") and "inventory_error" not in x and not x.get("central_inventory",{}).get("truncated") for x in results)
    emit("SUMMARY", expected=2, observed=len(results), diagnosis_complete=bool(complete), archive_acceptance=False)
    need(not root.exists() and complete, "DIAGNOSTIC_INCOMPLETE")

if __name__ == "__main__":
    main()
