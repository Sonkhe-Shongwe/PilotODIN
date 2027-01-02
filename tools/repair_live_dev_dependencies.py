"""One owner-approved, offline dependency repair for ordinary Windows Live Dev.
No product launch, project access, new acquisition, or replay.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "c08fc768e6a9141bcd53829345448d2c"
PINS = {
    "tools/live_dev_m1.py": "b27fb005e09e2512fb59bbe96f976b8717e309c3",
    "backend/requirements.txt": "c3f0978a31913c60f88a21d6af277260402bfbe4",
    "frontend/package.json": "f221df76e7d1093f628bb0acd8c31153b4a66564",
    "frontend/package-lock.json": "5ee5736f9672e117c981b97446376cfb907d27c6",
    "frontend/scripts/verify-npm-lock.mjs": "daefd7c974c105deaac90d24b1afa28bbf02813a",
    "qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json": "ea4de3f3123bba0f952b76327a3ab8f3d6d8e206",
    "qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json": "b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754",
}
stage = "ADMISSION"
attempt = None
result = {"operation": TOKEN, "status": "STOP_NO_RETRY", "acceptance_credit": 0}

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def step(name):
    global stage
    stage = name
    print("STAGE=" + stage, flush=True)

def checked(args, cwd=ROOT, env=None, timeout=180):
    subprocess.run([str(x) for x in args], cwd=cwd, env=env, timeout=timeout, check=True)

def main():
    global attempt
    raise RuntimeError("REPAIR_CONSUMED_DISARMED_NO_REPLAY")
    need(os.name == "nt" and len(sys.argv) == 3 and sys.argv[2] == TOKEN, "EXACT_INVOCATION")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True, timeout=30).strip()
    need(git("rev-parse", "HEAD") == sys.argv[1], "HEAD_CHANGED")
    need(git("branch", "--show-current") == "feature/live-dev-workspace-20261023", "BRANCH")
    need(not git("status", "--porcelain", "--untracked-files=all"), "LOCAL_WORK_PRESENT")
    for name, pin in PINS.items():
        need(git("hash-object", "--path=" + name, "--", name) == pin, "SOURCE_PIN")
    # Import only previously reviewed pure retained-cache helpers, not its main.
    spec = importlib.util.spec_from_file_location("retained_graph_helpers", ROOT / "tools/live_dev_m1.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    need(helper.EXECUTION_GRANTED is False, "OLD_BINDING_ACTIVE")
    helper.plain(ROOT, True)
    cache = ROOT / ".pilotodin-dev-cache"
    helper.plain(cache, True)
    for port in (8000, 5173):
        helper.port_free(port)
    live = ROOT / ".venv-live/Scripts/python.exe"
    helper.plain(live)
    frontend = ROOT / "frontend"
    modules = frontend / "node_modules"
    helper.plain(modules, True)
    for n in ("python-requirements.sha256", "frontend-requirements.sha256"):
        helper.plain(cache / n)
    work = cache / ("repair-" + TOKEN)
    need(not os.path.lexists(work), "PRIOR_ATTEMPT")
    work.mkdir()
    attempt = work
    (work / "attempt.txt").write_text(TOKEN, encoding="ascii")

    step("PREPARE_RETAINED_FRONTEND")
    target = work / "frontend"
    (target / "scripts").mkdir(parents=True)
    for name in ("package.json", "package-lock.json", "scripts/verify-npm-lock.mjs"):
        shutil.copyfile(frontend / name, target / name)
    helper.stage_graph(Path(os.environ["TEMP"]) / "PilotODIN-IPD-2-Cache-Preparation-20261205", work)
    result["frontend_verified_files"] = 4334
    node = Path(shutil.which("node.exe") or "")
    npm_cmd = Path(shutil.which("npm.cmd") or "")
    need(node.is_absolute() and npm_cmd.is_absolute(), "NODE_NPM_MISSING")
    npm_cli = npm_cmd.parent / "node_modules/npm/bin/npm-cli.js"
    helper.plain(node)
    helper.plain(npm_cli)
    env = {k:v for k,v in os.environ.items() if not k.lower().startswith("npm_config_") and k.upper() not in ("NODE_OPTIONS","NODE_PATH")}
    for n in ("npm-user.conf", "npm-global.conf"):
        (work / n).write_text("", encoding="ascii")
    env.update(npm_config_userconfig=str(work/"npm-user.conf"), npm_config_globalconfig=str(work/"npm-global.conf"),
               npm_config_cache=str(work/"npm-cache"), npm_config_offline="true",
               npm_config_ignore_scripts="true", npm_config_audit="false", npm_config_fund="false")
    checked([node, npm_cli, "rebuild", "--offline", "--ignore-scripts", "--no-audit", "--no-fund"], target, env)
    checked([node, target/"scripts/verify-npm-lock.mjs", "--installed"], target, env)
    need(all((target/n).read_bytes() == (frontend/n).read_bytes() for n in ("package.json","package-lock.json")), "STAGED_MANIFEST_CHANGED")
    result["frontend_staged_metadata"] = "PASS"

    step("PLAN_PYTHON_REPAIR")
    house = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5/stage-b-python/wheelhouse"
    helper.plain(house, True)
    plan = json.loads((ROOT/"qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json").read_bytes())
    review = json.loads((ROOT/"qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json").read_bytes())
    profile = next(x for x in plan["profiles"] if x["id"] == "windows-x64-cp311-source-test")
    approved = review["profiles"][profile["id"]]["archives"]
    by_name = {x["filename"]:x for x in profile["wheels"]}
    need({p.name for p in house.iterdir()} == set(by_name), "RETAINED_WHEEL_SET")
    # Verify only exact reviewed wheels; no package code is run in resolver dry-run.
    for name, row in by_name.items():
        wheel = house / name
        need(all(approved[name][k] == "REVIEWED" for k in ("use","security","licence_use")), "WHEEL_USE_NOT_REVIEWED")
        need(approved[name]["sha256"] == row["sha256"], "WHEEL_REVIEW_PIN")
        need(helper.sha(helper.read(wheel, row["bytes"], row["bytes"])) == row["sha256"], "WHEEL_HASH_MISMATCH")
    envp = {k:v for k,v in os.environ.items() if not k.upper().startswith("PIP_") and k.upper() not in ("PYTHONPATH","PYTHONHOME")}
    envp["PIP_CONFIG_FILE"] = os.devnull
    pip = [live,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","--no-input"]
    req = ROOT / "backend/requirements.txt"
    report = work/"pip-plan.json"
    checked(pip+["install","--dry-run","--report",report,"--no-index","--no-cache-dir","--only-binary=:all:","--find-links",house,"-r",req], env=envp)
    chosen = json.loads(report.read_bytes())["install"]
    from urllib.parse import urlsplit
    from urllib.request import url2pathname
    selected = []
    for item in chosen:
        url = urlsplit(item["download_info"]["url"])
        need(url.scheme == "file" and not url.netloc, "NONLOCAL_RESOLUTION")
        file = Path(url2pathname(url.path))
        need(file.parent.resolve() == house.resolve() and file.name in by_name, "UNREVIEWED_RESOLUTION")
        row = by_name[file.name]
        need(item["metadata"]["version"] == row["version"], "RESOLVED_VERSION")
        selected.append(row)
    result["python_selected"] = [x["name"]+"=="+x["version"] for x in selected]
    step("APPLY_PYTHON_REPAIR")
    if selected:
        repair = work/"repair-requirements.txt"
        repair.write_text("".join((house/x["filename"]).as_uri()+" --hash=sha256:"+x["sha256"]+"\n" for x in selected), encoding="ascii")
        checked(pip+["install","--no-index","--no-cache-dir","--no-deps","--require-hashes","-r",repair], env=envp)
    checked(pip+["check"], env=envp)
    final_report = work/"pip-verified.json"
    checked(pip+["install","--dry-run","--report",final_report,"--no-index","--no-cache-dir","--only-binary=:all:","-r",req], env=envp)
    need(not json.loads(final_report.read_bytes())["install"], "PYTHON_REQUIREMENTS_NOT_SATISFIED")
    result["python_metadata"] = "PASS"

    step("SWAP_FRONTEND")
    backup = work/"previous-node_modules"
    need(not os.path.lexists(backup), "BACKUP_EXISTS")
    modules.rename(backup)
    try:
        (target/"node_modules").rename(modules)
    except OSError:
        if not os.path.lexists(modules):
            backup.rename(modules)
        raise
    result["previous_frontend_preserved"] = True
    checked([node,frontend/"scripts/verify-npm-lock.mjs","--installed"], frontend, env)
    result["frontend_metadata"] = "PASS"

    step("REFRESH_READINESS")
    need(not git("status", "--porcelain", "--untracked-files=all"), "SOURCE_CHANGED")
    fingerprints = {
        "python-requirements.sha256": hashlib.sha256(req.read_bytes()).hexdigest(),
        "frontend-requirements.sha256": hashlib.sha256((frontend/"package.json").read_bytes()+(frontend/"package-lock.json").read_bytes()).hexdigest(),
    }
    for name, digest in fingerprints.items():
        original = cache/name
        shutil.copyfile(original, work/("previous-"+name))
        pending = work/("new-"+name)
        pending.write_text(digest+"\n", encoding="ascii")
        os.replace(pending, original)
    result["status"] = "REPAIR_VERIFIED_METADATA_READY"
    result["readiness_stamps_updated"] = True
    result["product_launched"] = False

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        result["error"] = str(exc) if isinstance(exc, RuntimeError) and str(exc).replace("_","").isalnum() else type(exc).__name__
        if isinstance(exc, subprocess.CalledProcessError):
            result["exit_code"] = exc.returncode
    result["stage"] = stage
    out = json.dumps(result, separators=(",",":"))
    if attempt is not None:
        (attempt/"receipt.json").write_text(out+"\n", encoding="utf-8")
    print(out, flush=True)
    sys.exit(0 if result["status"] == "REPAIR_VERIFIED_METADATA_READY" else 1)
