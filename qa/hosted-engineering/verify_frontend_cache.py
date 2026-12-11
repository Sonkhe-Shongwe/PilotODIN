"""Exact cross-run frontend handoff verification; no build, launch or save."""
import json
import os
from pathlib import Path
import sys
import time

start = time.monotonic()
runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
candidate = runner/"rapid-candidate"
request = json.loads((runner/"rapid-control/qa/hosted-engineering/request.json").read_text(encoding="utf-8"))
assert request["mode"] == "frontend-cache-restore"
sys.path.insert(0,str(candidate/"qa/p4_production_kit"))
os.environ["RAPID_CANDIDATE"] = request["candidate"]
os.environ["PILLOW_OPERATION"] = "P4-D1-STATIC-ASSEMBLY-01"
for k in list(os.environ):
    if k.upper().startswith(("NPM_CONFIG_", "NODE_OPTIONS", "NODE_PATH")):
        os.environ.pop(k)
from rapid_frontend_cache import (source_manifest, canonical, digest, inventory, ROOT, Binding,
                                  responsiveness_source_preflight, checked_output, require,
                                  identity, verify_frontend)
require(ROOT == candidate, "CACHE_CANDIDATE")
plan = json.loads((ROOT/"qa/p4_production_kit/desktop_inputs.RECONCILED.json").read_text(encoding="utf-8"))
root = runner/"rapid-frontend-cache-v1"
mode = sys.argv[1]
responsiveness_source_preflight(ROOT)
b = Binding(ROOT, runner)
if mode == "prepare":
    b.preflight(ROOT, {"frontend":runner/"P4-D1-STATIC-ASSEMBLY-01-frontend"})
else:
    require(b.work.is_dir(), "CACHE_PREFLIGHT_MISSING")
inputs = source_manifest(b,plan)
key = "rapid-frontend-v1-"+digest(canonical(inputs))
require(key == request["cache_key"], "CACHE_INPUT_MISMATCH")
if mode == "prepare":
    require(not root.exists(), "RESTORE_SCRATCH_EXISTS")
    print("RAPID_FRONTEND_RESTORE_INPUTS_PASS key="+key,flush=True)
elif mode == "verify":
    require(os.environ["EXACT_HIT"] == "true", "CACHE_EXACT_HIT")
    raw = checked_output(root,"manifest.json").read_bytes()
    require(len(raw)<=1024**2 and digest(raw)==request["manifest_sha256"], "CACHE_MANIFEST_DIGEST")
    m = json.loads(raw)
    require(canonical(m)==raw and m["schema"]==1 and m["key"]==key
            and m["inputs"]==inputs and m["candidate"]==request["candidate"]
            and m["producer_run"]==request["producer_run"], "CACHE_MANIFEST_IDENTITY")
    rows=inventory(root)
    require(sum(r["bytes"] for r in rows)==request["payload_bytes"], "CACHE_PAYLOAD_SIZE")
    require([r for r in rows if r["path"]!="manifest.json"]==m["files"], "CACHE_FILE_INVENTORY")
    front=verify_frontend(root,m["receipt"])
    require(len(front["files"])==21 and m["receipt"]["bytes"]==1299970, "CACHE_DIST_SCOPE")
    require(len(m["notices"])==len(plan["npm"]["rows"])==30, "CACHE_NOTICE_COUNT")
    retained=set()
    for n,r in zip(m["notices"],plan["npm"]["rows"]):
        require((n["package"],n["version"],n["license"])==(r["id"],r["version"],r["declared_license"]), "CACHE_NOTICE_PACKAGE")
        seen={}
        for f in n["files"]:
            require(f["original"] not in seen and f["retained"] not in retained
                    and f["retained"].startswith("notices/"), "CACHE_NOTICE_PATH")
            require(identity(checked_output(root,f["retained"]))["sha256"]==f["sha256"], "CACHE_NOTICE_IDENTITY")
            seen[f["original"]]=f["sha256"]
            retained.add(f["retained"])
        require(not r["prior_review"].get("require_primary_notice") or seen, "CACHE_NOTICE_MISSING")
        require(all(seen.get(k)==v for k,v in r["prior_review"].get("required_notice_sha256",{}).items()), "CACHE_NOTICE_PRIOR")
    require(retained=={r["path"] for r in rows if r["path"].startswith("notices/")}, "CACHE_NOTICE_CLOSURE")
    require({r["path"] for r in rows}==retained|{"manifest.json"}|{"product/frontend/dist/"+p for p in front["files"]}, "CACHE_ROOT_CLOSURE")
    print("RAPID_FRONTEND_CROSS_RUN_PASS "+json.dumps({"producer":m["producer_run"],"consumer":int(os.environ["GITHUB_RUN_ID"]),
        "manifest_sha256":digest(raw),"key":key,"dist_files":len(front["files"]),"dist_bytes":m["receipt"]["bytes"],
        "payload_bytes":request["payload_bytes"],"notice_packages":len(m["notices"]),"verify_seconds":round(time.monotonic()-start,3),
        "build":False,"save":False,"exact_hit":True},sort_keys=True),flush=True)
else:
    raise ValueError("CACHE_MODE")
