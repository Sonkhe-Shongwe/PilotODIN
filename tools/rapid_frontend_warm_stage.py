"""Stage only verified frontend output and notices; no build, network or cache API."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tarfile

from assembly_controller import copy_exact
from assembly_frontend import inventory_tar
from assembly_handoff import identity, checked_output, require, verify_frontend

CAP = 16 * 1024**2
LICENSES = {"MIT", "ISC", "BSD-3-Clause", "Apache-2.0", "Apache-2.0 OR MIT", "OFL-1.1"}
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
def digest(data):
    return hashlib.sha256(data).hexdigest()

def managed_tool_identity(path):
    """Fingerprint a fixed provider-managed tool, not a cacheable build output."""
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and not path.is_symlink()
            and not getattr(before, 'st_file_attributes', 0) & 0x400
            and path.resolve(strict=True) == path and before.st_size > 0,
            'UNSAFE_MANAGED_TOOL')
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    after = path.lstat()
    keys = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
    require(all(getattr(after, k) == getattr(before, k) for k in keys), 'MANAGED_TOOL_CHANGED')
    return {'bytes': before.st_size, 'sha256': sha}


def inventory(root):
    rows = []
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink() and not getattr(p.lstat(), "st_file_attributes", 0) & 0x400, "CACHE_REDIRECT")
        if p.is_dir():
            continue
        rel = p.relative_to(root).as_posix()
        require(re.fullmatch(r"[a-zA-Z0-9_@./-]+", rel) is not None, "CACHE_PATH")
        rows.append({"path": rel, **identity(checked_output(root, rel))})
    require(0 < len(rows) <= 512 and 0 < sum(r["bytes"] for r in rows) <= CAP, "CACHE_PAYLOAD_CAP")
    return rows

def stage_notices(work, out, plan):
    # Preserve exact publisher notices from already lock-verified tar archives.
    # No archive, installed module or compiler is copied to the cache.
    index = []
    for i, row in enumerate(plan["npm"]["rows"]):
        require(row["declared_license"] in LICENSES, "CACHE_LICENSE_SCOPE")
        archive = checked_output(work, "archives/" + row["filename"])
        import base64
        with archive.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha512").digest() == base64.b64decode(row["integrity"][7:], validate=True), "CACHE_NOTICE_INPUT")
        notices = inventory_tar(archive, row)
        require(all(notices.get(k) == v for k,v in row["prior_review"].get("required_notice_sha256", {}).items()), "CACHE_NOTICE_PRIOR")
        require(not row["prior_review"].get("require_primary_notice") or notices, "CACHE_NOTICE_MISSING")
        files = []
        with tarfile.open(archive, "r:gz") as t:
            for j, (name, sha) in enumerate(sorted(notices.items())):
                member = t.getmember(name)
                require(member.isfile() and 0 < member.size <= 8*1024**2, "CACHE_NOTICE_SIZE")
                with t.extractfile(member) as src:
                    raw = src.read(member.size+1)
                require(len(raw) == member.size and digest(raw) == sha, "CACHE_NOTICE_DRIFT")
                rel = "notices/%02d-%02d.txt" % (i,j)
                (out/rel).write_bytes(raw)
                files.append({"original": name, "retained": rel, "sha256": sha})
        index.append({"package":row["id"],"version":row["version"],"license":row["declared_license"],"files":files})
    # Platform-only packages without their own notice are covered by the
    # corresponding parent package's notice; require parent presence.
    for child, parent in (("@esbuild/win32-x64","esbuild"),("@rollup/rollup-win32-x64-gnu","rollup"),
                          ("@rollup/rollup-win32-x64-msvc","rollup"),("@tauri-apps/cli-win32-x64-msvc","@tauri-apps/cli")):
        require(any(r["package"]=="node_modules/"+parent and r["files"] for r in index), "CACHE_PARENT_NOTICE")
    return index


PUBLIC = {"index.html","licenses/inter-OFL.txt","licenses/manrope-OFL.txt",
          "p2-native-fixtures/report.html","p2-native-fixtures/report.pdf",
          "pilotodin-symbol.svg","pilotodin-wordmark.svg"}

def stage_verified_frontend(runner, work, receipt, plan, warm, final, provenance_digest, handoff_digest, recipe_digest):
    runner, work = Path(runner), Path(work)
    out = runner/"rapid-frontend-cache-v1"
    require(work.parent == runner and work.resolve(strict=True) == work and not os.path.lexists(out), "CACHE_OWNED_SCRATCH")
    require(final["cleanSamples"] == 2 and final["survivors"] == 0, "CACHE_SETTLEMENT")
    require(warm["scope"] == "FRONTEND_WARM_INPUT_IDENTITY_ONLY" and warm["componentReuseAdmitted"] is False, "CACHE_INPUT_SCOPE")
    key = warm["key"]
    require(key == "rapid-frontend-native-v1-" + digest(canonical(warm["inputs"])), "CACHE_KEY")
    require(all(re.fullmatch(r"[a-f0-9]{64}", v) for v in (provenance_digest, handoff_digest, recipe_digest)), "CACHE_PROOF_DIGEST")
    require(all(r["declared_license"] in LICENSES for r in plan["npm"]["rows"]), "CACHE_LICENSE_SCOPE")
    front = verify_frontend(work, receipt)
    require(PUBLIC <= set(front["files"]), "CACHE_PUBLIC_ASSETS")
    out.mkdir()
    (out/"notices").mkdir()
    dist = out/"product/frontend/dist"
    dist.mkdir(parents=True)
    for name, row in sorted(front["files"].items()):
        require(name in PUBLIC or re.fullmatch(r"assets/[A-Za-z0-9_.-]+\.(?:js|css|woff2)", name), "CACHE_DIST_SCOPE")
        dest=dist/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        copy_exact(checked_output(front["path"],name),dest,row)
    require(verify_frontend(out,receipt)["files"] == front["files"] and verify_frontend(work,receipt)==front, "CACHE_HANDOFF_DRIFT")
    notices = stage_notices(work,out,plan)
    manifest = {"schema":1,"key":key,"candidate":os.environ["RAPID_CANDIDATE"],
                "producer_run":int(os.environ["GITHUB_RUN_ID"]),"producer_attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),
                "activation":os.environ["GITHUB_SHA"],"inputs":warm["inputs"],"receipt":receipt,
                "notices":notices,"files":inventory(out),"settlement":final,
                "provenance_sha256":provenance_digest,"handoff_sha256":handoff_digest,"staging_recipe_sha256":recipe_digest}
    raw=canonical(manifest)
    require(len(raw)<=1024**2,"CACHE_MANIFEST_BOUND")
    with (out/"manifest.json").open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    total=sum(r["bytes"] for r in inventory(out))
    verify_staged(out,key,digest(raw),total)
    return {"key":key,"manifest_sha256":digest(raw),"payload_bytes":total,"dist_files":receipt["count"],"notice_packages":len(notices)}

def verify_staged(root,key,manifest_sha256,payload_bytes):
    root=Path(root)
    require(root.resolve(strict=True)==root and not root.is_symlink() and not getattr(root.lstat(),"st_file_attributes",0)&0x400,"CACHE_ROOT")
    path=checked_output(root,"manifest.json")
    require(identity(path)["bytes"]<=1024**2,"CACHE_MANIFEST_BOUND")
    raw=path.read_bytes()
    require(digest(raw)==manifest_sha256,"CACHE_MANIFEST_DIGEST")
    m=json.loads(raw)
    require(canonical(m)==raw and m["schema"]==1 and m["key"]==key=="rapid-frontend-native-v1-"+digest(canonical(m["inputs"])),"CACHE_MANIFEST_IDENTITY")
    require(m["settlement"]["cleanSamples"]==2 and m["settlement"]["survivors"]==0,"CACHE_SETTLEMENT")
    rows=inventory(root)
    require(sum(r["bytes"] for r in rows)==payload_bytes and [r for r in rows if r["path"]!="manifest.json"]==m["files"],"CACHE_INVENTORY_DRIFT")
    front=verify_frontend(root,m["receipt"])
    require(PUBLIC<=set(front["files"]) and all(p in PUBLIC or re.fullmatch(r"assets/[A-Za-z0-9_.-]+\.(?:js|css|woff2)",p) for p in front["files"]),"CACHE_DIST_SCOPE")
    retained=set()
    for n in m["notices"]:
        require(n["license"] in LICENSES,"CACHE_LICENSE_SCOPE")
        for f in n["files"]:
            p=f["retained"]
            require(re.fullmatch(r"notices/[0-9]{2}-[0-9]{2}\.txt",p) and p not in retained and identity(checked_output(root,p))["sha256"]==f["sha256"],"CACHE_NOTICE_IDENTITY")
            retained.add(p)
    require(len(m["notices"])==30 and {r["path"] for r in rows}==retained|{"manifest.json"}|{"product/frontend/dist/"+p for p in front["files"]},"CACHE_ROOT_CLOSURE")
    return True
