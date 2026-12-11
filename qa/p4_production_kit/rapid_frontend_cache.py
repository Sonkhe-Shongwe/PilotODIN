"""Bounded frontend cache producer. Existing build and handoff; no cache API or launch."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import stat
import time
import tarfile

from assembly_controller import OP, ANALYTICS_FRONTEND_PROJECTION, copy_exact
from assembly_frontend import inventory_tar
from assembly_handoff import identity, checked_output, require, verify_frontend
from rapid_windows_binding import Binding, responsiveness_source_preflight, ROOT, GIT

CAP = 16 * 1024**2
LICENSES = {"MIT", "ISC", "BSD-3-Clause", "Apache-2.0", "Apache-2.0 OR MIT", "OFL-1.1"}
RECIPE = (
    "qa/p4_production_kit/assembly_frontend.py",
    "qa/p4_production_kit/assembly_controller.py",
    "qa/p4_production_kit/assembly_handoff.py",
    "qa/p4_production_kit/desktop_inputs.RECONCILED.json",
    "qa/p4_production_kit/rapid_windows_binding.py",
    "qa/hosted-engineering/pillow-corrected/diagnostic_runner.py",
    "qa/hosted-engineering/pillow-corrected/diagnostic_capture.py",
    "qa/hosted-engineering/pillow-corrected/cleanup_owned.py",
    "qa/hosted-engineering/pillow-corrected/build.py",
    "qa/p4_production_kit/rapid_frontend_cache.py",
)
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


def source_manifest(binding, plan):
    # Conservative exact baseline tree, known projections, locked recipe bytes
    # and current managed environment. No full-candidate hash in key; candidate
    # is independently verified before build; QA observer is not an input.
    image = os.environ.get("ImageVersion")
    require(bool(image and re.fullmatch(r"[0-9.]+", image)), "CACHE_IMAGE_VERSION")
    require(not any(k.upper().startswith(("VITE_", "PILOTODIN_")) for k in os.environ), "CACHE_APP_ENV_OVERRIDE")
    require(not any(k.upper().startswith(("NODE_OPTIONS", "NODE_PATH", "NPM_CONFIG_")) for k in os.environ), "CACHE_TOOL_ENV_OVERRIDE")
    return {"schema": 1, "component": "frontend", "scope": "analytics-only-dev-windows-x64",
            "baseline_tree": plan["tree"], "frontend_tree": plan["frontend_tree"],
            "baseline": plan["product"], "projection": ANALYTICS_FRONTEND_PROJECTION,
            "recipe_sha256": {p: identity(checked_output(ROOT, p))["sha256"] for p in RECIPE},
            "toolchain": {"image": image, "python": identity(Path(sys.executable))["sha256"],
                          "python_version": list(sys.version_info[:3]), "git": identity(GIT)["sha256"],
                          "node_archive": plan["npm"]["node"]["sha256"], "npm": plan["npm"]["npm_version"],
                          "curl": managed_tool_identity(Path(r"C:\Windows\System32\curl.exe"))["sha256"]},
            "build_config": "locked offline npm ci --ignore-scripts, tsc --noEmit, vite build; no env overrides"}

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

def main():
    start = time.monotonic()
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    out = runner/"rapid-frontend-cache-v1"
    work = runner/(OP+"-frontend")
    require(not out.exists() and not work.exists(), "CACHE_OWNED_SCRATCH")
    # The locked builder already removes inherited npm/Node overrides.
    # Normalise the same non-product variables before fingerprinting and
    # constructing Binding; retain the hard stop for any application override.
    removed = [k for k in os.environ if k.upper().startswith(
        ("NPM_CONFIG_", "NODE_OPTIONS", "NODE_PATH"))]
    for k in removed:
        os.environ.pop(k)
    print("RAPID_FRONTEND_CACHE_ENV_NORMALISED count="+str(len(removed)), flush=True)
    responsiveness_source_preflight(ROOT)
    b = Binding(ROOT, runner)
    b.preflight(ROOT, {"frontend":work})
    plan = json.loads((ROOT/"qa/p4_production_kit/desktop_inputs.RECONCILED.json").read_text(encoding="utf-8"))
    inputs = source_manifest(b,plan)
    key = "rapid-frontend-v1-" + digest(canonical(inputs))
    print("RAPID_FRONTEND_CACHE_INPUTS_PASS "+json.dumps({"key":key,"recipe_count":len(inputs["recipe_sha256"]),
        "package_count":len(plan["npm"]["rows"]),"image":inputs["toolchain"]["image"]},sort_keys=True),flush=True)
    require(all(r["declared_license"] in LICENSES for r in plan["npm"]["rows"]), "CACHE_LICENSE_SCOPE")
    build_start = time.monotonic()
    receipt = b.frontend()
    front = verify_frontend(work, receipt)
    elapsed = round(time.monotonic()-build_start,3)
    out.mkdir()
    (out/"notices").mkdir()
    dist = out/"product/frontend/dist"
    dist.mkdir(parents=True)
    # Fixed known public asset set plus generated hashed assets. No source maps,
    # environment files, logs, profiles, executable sidecars or npm caches.
    public = {"index.html","licenses/inter-OFL.txt","licenses/manrope-OFL.txt",
              "p2-native-fixtures/report.html","p2-native-fixtures/report.pdf",
              "pilotodin-symbol.svg","pilotodin-wordmark.svg"}
    require(public <= set(front["files"]), "CACHE_PUBLIC_ASSETS")
    for name, row in sorted(front["files"].items()):
        require(name in public or re.fullmatch(r"assets/[A-Za-z0-9_.-]+\.(?:js|css|woff2)", name), "CACHE_DIST_SCOPE")
        dest=dist/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        copy_exact(checked_output(front["path"],name),dest,row)
    require(verify_frontend(out,receipt)["files"] == front["files"], "CACHE_HANDOFF_DRIFT")
    notices = stage_notices(work,out,plan)
    manifest = {"schema":1,"key":key,"candidate":os.environ["RAPID_CANDIDATE"],"producer_run":int(os.environ["GITHUB_RUN_ID"]),
                "inputs":inputs,"receipt":receipt,"notices":notices,"files":inventory(out)}
    raw=canonical(manifest)
    require(len(raw)<=1024**2,"CACHE_MANIFEST_BOUND")
    (out/"manifest.json").write_bytes(raw)
    total=sum(r["bytes"] for r in inventory(out))
    print("RAPID_FRONTEND_CACHE_READY "+json.dumps({"key":key,"manifest_sha256":digest(raw),"bytes":total,"dist_bytes":receipt["bytes"],
          "dist_files":receipt["count"],"notice_packages":len(notices),"build_seconds":elapsed,"elapsed_seconds":round(time.monotonic()-start,3)},sort_keys=True),flush=True)
    with open(os.environ["GITHUB_OUTPUT"],"a",encoding="utf-8") as stream:
        stream.write("key="+key+"\n")
        stream.write("manifest_sha256="+digest(raw)+"\n")
        stream.write("payload_bytes="+str(total)+"\n")

if __name__=="__main__":
    main()
