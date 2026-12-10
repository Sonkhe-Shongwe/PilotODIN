"""One read-only publisher batch. No installation, native build or product launch."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import wheel_archive_inspector as old
import wheel_archive_inspector_v2 as v2

OP = "P4-D1-PUBLISHER-PREFLIGHT-V2-01"

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def emit(kind, **data):
    print("PREFLIGHT_" + kind, json.dumps(data, sort_keys=True, ensure_ascii=True), flush=True)

def original_refusal(raw):
    try:
        old.central(raw)
        return None
    except old.Blocked as e:
        result = {"reason": str(e)}
        if str(e) == "ZIP_NONREGULAR":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                for item in z.infolist():
                    attrs = item.external_attr
                    if attrs & (0x10 | 0x08 | 0x40 | 0x400) or stat.S_IFMT(attrs >> 16) not in (0, stat.S_IFREG):
                        result.update(member=item.filename[:1024], attrs=hex(attrs), directory=item.is_dir(),
                                      creator=item.create_system, expanded=item.file_size)
                        break
        return result

def main():
    need(os.name == "nt" and sys.version_info[:3] == (3,11,9) and os.environ.get("GITHUB_ACTIONS") == "true"
         and os.environ.get("GITHUB_REPOSITORY") == "Sonkhe-Shongwe/PilotODIN"
         and os.environ.get("GITHUB_REF") == "refs/heads/qa/standing-hosted-engineering"
         and os.environ.get("GITHUB_RUN_ATTEMPT") == "1" and os.environ.get("PREFLIGHT_OPERATION") == OP, "HOST")
    plan = json.loads((ROOT / "python_inputs.PROPOSED.json").read_text(encoding="utf-8"))
    rows = plan["rows"]
    need(len(rows) == len({r["filename"] for r in rows}) == 42 and
         sum(r["bytes"] for r in rows) == 80685861, "BATCH")
    for r in rows:
        need(re.fullmatch(r"[A-Za-z0-9_.-]+\.whl", r["filename"]) and
             re.fullmatch(r"https://files\.pythonhosted\.org/packages/[a-f0-9]{2}/[a-f0-9]{2}/[a-f0-9]{60}/"+re.escape(r["filename"]), r["url"])
             and type(r["bytes"]) is int and 0 < r["bytes"] <= v2.MAX_ARCHIVE
             and re.fullmatch(r"[a-f0-9]{64}", r["sha256"]), "ROW")
    curl = Path(r"C:\Windows\System32\curl.exe")
    need(curl.is_file(), "CURL")
    start = time.monotonic()
    budget = v2.InspectionBudget()
    refusals = []
    prior = []
    receipts = []
    with tempfile.TemporaryDirectory(prefix=OP+"-", dir=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)) as folder:
        root = Path(folder)
        for row in rows:
            fn = row["filename"]
            path = root / fn
            remain = min(90, int(540 - (time.monotonic() - start)))
            need(remain > 0, "DEADLINE")
            subprocess.run([str(curl),"--disable","--silent","--show-error","--fail","--proto","=https",
                            "--noproxy","*","--retry","0","--connect-timeout","10","--max-time",str(remain),
                            "--max-filesize",str(row["bytes"]),"--header","Accept-Encoding: identity",
                            "--no-ssl-auto-client-cert","--max-redirs","0","--output",str(path),"--url",row["url"]],
                           check=True, timeout=remain+5)
            need(path.is_file() and not path.is_symlink() and path.stat().st_size == row["bytes"], "BODY_SIZE:"+fn)
            raw = path.read_bytes()
            need(hashlib.sha256(raw).hexdigest() == row["sha256"], "BODY_HASH:"+fn)
            before = original_refusal(raw)
            if before is not None:
                prior.append({"filename":fn, **before})
                emit("ORIGINAL_REFUSAL", filename=fn, **before)
            try:
                receipt = budget.inspect(raw, row)
                receipts.append(receipt)
                emit("ROW", filename=fn, sha256=row["sha256"], bytes=row["bytes"], status="PASS",
                     members=receipt["members"], directories=receipt["directory_entries"], metadata_sha256=receipt["metadata_sha256"])
            except v2.Blocked as e:
                failure = {"filename":fn,"reason":str(e)}
                refusals.append(failure)
                emit("ROW", status="REFUSED", **failure)
        graph = None
        if not refusals:
            # Only import the exact, fully inspected pure-Python packaging wheel.
            pkg = root / next(r["filename"] for r in rows if r["name"]=="packaging")
            sys.path.insert(0,str(pkg))
            import packaging
            need(packaging.__version__=="26.4" and str(packaging.__file__).startswith(str(pkg)+os.sep), "PACKAGING_IDENTITY")
            import python_kit as kit
            kit.validate_manifest(plan)
            records = [kit.metadata(kit.read_exact(root,r),r) for r in rows]
            provisional = {"name":"pillow","version":plan["pillow"]["version"],"requires_python":plan["pillow"]["requires_python"],"requires_dist":[],"extras":[]}
            try:
                graph = kit.validate_graph(plan,records+[provisional])
            except ValueError as e:
                emit("GRAPH_REFUSED", reason=str(e))
                refusals.append({"filename":"GRAPH","reason":str(e)})
        emit("BATCH", expected=42, inspected=len(receipts), refusals=refusals, original_refusals=prior,
             expanded_bytes=budget.expanded, graph=graph, status="PASS" if not refusals and graph else "FAIL")
    emit("SCRATCH_REMOVED", removed=not root.exists())
    need(not root.exists() and not refusals and graph is not None and len(receipts)==42,"PREFLIGHT_FAILED")

if __name__ == "__main__":
    main()
