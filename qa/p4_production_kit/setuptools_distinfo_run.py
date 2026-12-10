"""Read-only exact setuptools diagnosis and conditional v4 validation; no extraction or install."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import wheel_archive_inspector_v3 as strict
import wheel_archive_inspector_v4 as v
import setuptools_distinfo_policy as policy
import exact_windows_wheel_paths as exact
OP="P4-D1-SETUPTOOLS-DISTINFO-01"
def need(ok,message):
    if not ok: raise RuntimeError(message)
def emit(kind,**data):
    print("DISTINFO_"+kind,json.dumps(data,sort_keys=True,ensure_ascii=True),flush=True)
def main():
    need(os.name=="nt" and sys.version_info[:3]==(3,11,9) and os.environ.get("GITHUB_ACTIONS")=="true"
         and os.environ.get("GITHUB_REPOSITORY")=="Sonkhe-Shongwe/PilotODIN"
         and os.environ.get("GITHUB_REF")=="refs/heads/qa/standing-hosted-engineering"
         and os.environ.get("GITHUB_RUN_ATTEMPT")=="1" and os.environ.get("PREFLIGHT_OPERATION")==OP,"HOST")
    plan=json.loads((ROOT/"python_inputs.PROPOSED.json").read_text(encoding="utf-8"))
    rows=[r for r in plan["rows"] if policy.bound(r)]
    need(len(rows)==len({r["filename"] for r in rows})==1 and sum(r["bytes"] for r in rows)==876263,"BATCH")
    for r in rows:
        need(re.fullmatch(r"https://files\.pythonhosted\.org/packages/[a-f0-9]{2}/[a-f0-9]{2}/[a-f0-9]{60}/"+re.escape(r["filename"]),r["url"]),"ROW")
    budget=v.InspectionBudget()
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
            fn2, distinfo, _ = strict.identities(raw,row)
            need(fn2==fn,"IDENTITY")
            _, central_rows, _ = strict.central(raw,exact.selected(row))
            report=policy.inventory({r[0] for r in central_rows},distinfo)
            emit("INVENTORY",**report)
            try:
                strict.InspectionBudget().inspect(raw,row)
                emit("STRICT",status="PASS")
            except strict.Blocked as exc:
                emit("STRICT",status="REFUSED",reason=str(exc))
                need(str(exc)=="DIST_INFO_IDENTITY","UNEXPECTED_STRICT_REFUSAL")
            try:
                receipt=budget.inspect(raw,row)
                result={"status":"PASS",**{k:receipt[k] for k in ("filename","bytes","sha256","metadata_sha256","members","directory_entries","expanded_bytes","exact_member_paths","dist_info_inventory","notices","native_candidates","declared_license_files","license_expression","license_reviewed")}}
            except v.Blocked as exc:
                result={"status":"REFUSED","filename":fn,"reason":str(exc)}
            emit("ROW",**result)
            results.append(result)
    emit("SCRATCH_REMOVED",removed=not root.exists())
    emit("SUMMARY",expected=1,passed=sum(x["status"]=="PASS" for x in results),expanded_bytes=budget.expanded)
    need(not root.exists() and len(results)==1 and all(x["status"]=="PASS" for x in results),"DISTINFO_INCOMPLETE")
if __name__=="__main__":
    main()
