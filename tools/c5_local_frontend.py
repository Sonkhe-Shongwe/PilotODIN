"""Owner-local C5 source-only frontend checks. No hosted activation."""
from __future__ import annotations
import hashlib
import io
import re
import tarfile
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import traceback
import zipfile

spec = importlib.util.spec_from_file_location("local_font", Path(__file__).with_name("c5_local_font.py"))
font = importlib.util.module_from_spec(spec)
spec.loader.exec_module(font)
a, b = font.a, font.b
ROOT, SOURCE, MANIFEST, DECISION, PROFILE = a.ROOT, a.SOURCE, a.MANIFEST, a.DECISION, a.PROFILE
need, plain = a.need, a.plain
EXPECTED_FONT = {"status":"LOCAL_STAGE_B_FONT_PASS_NOT_HOSTED_ACCEPTANCE","source":"107918b873b54c5221fcd952faf93ae3a0b137c2","manifest":"ea4de3f3123bba0f952b76327a3ab8f3d6d8e206","disposition":"a7bf119643b765332410ff7a0474ac051babbf63","profile":"windows-x64-cp311-source-test","verified_font_inputs":6,"modes":7,"passed":10,"unit_cases_passed":9,"coverage":{"latin":"EXTRACTED_EXACT","greek":"EXTRACTED_EXACT","cyrillic":"EXTRACTED_EXACT","rupee":"EXTRACTED_EXACT","cjk":"EXTRACTED_EXACT","emoji":"MISMATCH","mixed":"MISMATCH"},"pending":["frontend","final_regression","Linux","hosted"]}
TOOL_ZIP = "node-v22.23.5-win-x64.zip"
TOOL_HASH = "4a191082e9706866830379d577d2cc8a50c776fcd9436a8d061b063ed0d9a0e3"
DIAG = None
LOCAL_STAGE = None

def record(label, value):
    if DIAG is not None:
        value = str(value)
        limit = 65536
        if len(value) > limit:
            value = value[:limit//2] + "\n[truncated]\n" + value[-limit//2:]
        with DIAG.open("a", encoding="utf-8") as out:
            out.write("\n" + label + "\n" + value + "\n")

def run(argv, cwd, env=None, seconds=120):
    args = [str(x) for x in argv]
    record("Command", repr(args))
    try:
        result = subprocess.run(args, cwd=cwd, env=env, timeout=seconds,
                                capture_output=True, check=False)
    except subprocess.TimeoutExpired as exc:
        record("Timeout stdout", (exc.stdout or b"").decode("utf-8", "replace"))
        record("Timeout stderr", (exc.stderr or b"").decode("utf-8", "replace"))
        raise
    record("Exit code", result.returncode)
    record("stdout", result.stdout.decode("utf-8", "replace"))
    record("stderr", result.stderr.decode("utf-8", "replace"))
    if result.returncode:
        print(result.stderr.decode("utf-8", "replace")[-8000:], file=sys.stderr, flush=True)
    need(result.returncode == 0, "Command failed: " + args[0] + " exit " + str(result.returncode))
    return result.stdout

def sha_file(path):
    st = plain(path)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "Tool file identity")
    with path.open("rb") as inp:
        return hashlib.file_digest(inp, "sha256").hexdigest()

def verify_toolchain(root):
    tools = root / "node-toolchain"
    archive = tools / TOOL_ZIP
    prefix = "node-v22.23.5-win-x64"
    node_root = tools / prefix
    for folder in (tools, node_root):
        need(stat.S_ISDIR(plain(folder).st_mode), "Tool directory identity")
    need(0 < plain(archive).st_size <= 67108864 and sha_file(archive) == TOOL_HASH, "Node ZIP SHA256")
    expected = set()
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        need(0 < len(infos) <= 50000 and sum(i.file_size for i in infos) <= 512*1024**2, "Node ZIP bounds")
        for info in infos:
            parts = PurePosixPath(info.filename).parts
            need(parts and parts[0] == prefix and not any(x in (".", "..") or ":" in x or chr(92) in x for x in parts)
                 and not stat.S_ISLNK(info.external_attr >> 16), "Node ZIP member")
            target = tools.joinpath(*parts)
            if info.is_dir():
                need(stat.S_ISDIR(plain(target).st_mode), "Node directory mismatch")
                continue
            key = target.relative_to(node_root).as_posix()
            need(key not in expected and not info.flag_bits & 1, "Node duplicate/encrypted member")
            expected.add(key)
            for parent in target.parents:
                if parent == tools:
                    break
                plain(parent)
            need(plain(target).st_size == info.file_size, "Node file size mismatch")
            with z.open(info) as stream:
                expected_hash = hashlib.file_digest(stream, "sha256").hexdigest()
            need(sha_file(target) == expected_hash, "Node extracted member mismatch: " + key)
    observed = set()
    for directory, folders, files in os.walk(node_root, followlinks=False):
        base = Path(directory)
        for name in folders:
            need(stat.S_ISDIR(plain(base / name).st_mode), "Node linked directory")
        for name in files:
            target = base / name
            need(stat.S_ISREG(plain(target).st_mode), "Node linked file")
            observed.add(target.relative_to(node_root).as_posix())
    need(observed == expected, "Unexpected Node toolchain files")
    record("Verified portable toolchain", {"zip_sha256": TOOL_HASH, "files": len(expected)})
    return node_root / "node.exe", node_root / "node_modules/npm/bin/npm-cli.js"

def verify_local_archive(path, row, decision, w, ops):
    # DefinitelyTyped tarballs can use the unscoped package basename as the root.
    # Scope this equivalent metadata lookup to the three exact reviewed packages.
    roots = {"node_modules/@types/estree": "estree",
             "node_modules/@types/react": "react",
             "node_modules/@types/react-dom": "react-dom"}
    if row["id"] not in roots:
        return ops.verify_staged_archive(path, row, decision)
    ops.require_stage_use({"archives": {row["filename"]: decision}}, [row])
    plain(path)
    raw = w.checked_bytes(path, row["bytes"])
    need(decision["sha512"] == row["sha512"] == hashlib.sha512(raw).hexdigest()
         and ("sha256" not in row or hashlib.sha256(raw).hexdigest() == row["sha256"]), "STAGED_NPM_HASH")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        infos = archive.getmembers()
        need(0 < len(infos) <= 50000 and sum(i.size for i in infos) <= 512*1024**2, "STAGED_TAR_BOUNDS")
        files = {i.name: i for i in infos if i.isfile()}
        need(len(files) == sum(i.isfile() for i in infos)
             and all(i.isfile() or i.isdir() for i in infos), "STAGED_TAR_MEMBERS")
        root_names = set()
        for info in infos:
            parts = info.name.split("/")
            need(parts and all(x not in ("", ".", "..") and ":" not in x and chr(92) not in x
                               for x in parts), "STAGED_TAR_PATH")
            root_names.add(parts[0])
        need(len(root_names) == 1 and root_names <= {"package", roots[row["id"]]}, "STAGED_TYPES_ROOT")
        prefix = next(iter(root_names))
        def read(name, cap):
            need(name in files, "STAGED_MEMBER_MISSING: " + name)
            info = files[name]
            need(0 < info.size <= cap, "STAGED_MEMBER_CAP")
            with archive.extractfile(info) as stream:
                return stream.read(cap+1)
        candidates = [n for n in files if re.fullmatch(r"(?:license|licence|copying|ofl|notice)(?:[._-].*)?", n.rsplit("/", 1)[-1], re.I)]
        if decision.get("require_primary_notice"):
            need(bool(candidates) and any(bool(read(n,8*1024**2)) for n in candidates), "STAGED_PRIMARY_NOTICE")
        expected = decision.get("expected_primary_notice_sha256")
        if expected:
            need(re.fullmatch(r"[0-9a-f]{64}", expected) is not None
                 and any(hashlib.sha256(read(n,8*1024**2)).hexdigest() == expected for n in candidates), "STAGED_PRIMARY_NOTICE_HASH")
        meta = w.strict_json(read(prefix + "/package.json",2*1024**2))
        need(meta["version"] == row["version"] and meta["name"] == row["id"].removeprefix("node_modules/")
             and meta.get("license") == row["declared_license"], "STAGED_NPM_METADATA")
        for name, digest in decision.get("required_notice_sha256", {}).items():
            need(name in files and re.fullmatch(r"[0-9a-f]{64}", digest) is not None
                 and hashlib.sha256(read(name,8*1024**2)).hexdigest() == digest, "STAGED_NOTICE_HASH")
    record("Verified types archive root", (row["filename"], prefix))


def local_frontend_witness(profile_id, node, npm_cli, work, scratch, env, rows, extra, disposition, run):
    # Separate local adapter: hosted activation remains untouched.
    scratch = Path(scratch); need(scratch == LOCAL_STAGE, 'LOCAL_SCOPE')
    work = owned(work, scratch); extra = owned(extra, scratch)
    need(rows == profile_inputs(profile_id)['npm_archives'], 'NPM_PROFILE')
    need(Path(node).is_absolute() and Path(npm_cli).is_absolute(), 'NODE_TOOL_PATH')
    need(len(rows) == len({r['id'] for r in rows}) == 30 and not (work / 'node_modules').exists(), 'NPM_INPUT_SET')
    lock = work / 'package-lock.json'; original = checked_bytes(lock, lock.stat().st_size, git_blob=LOCK_PIN)
    for row in rows:
        approved = disposition['archives'][row['filename']]
        need(approved['use'] == 'REVIEWED' and approved['sha512'] == row['sha512'], 'NPM_USE')
        raw = checked_bytes(owned(extra / row['filename'], extra), row['bytes'])
        need(hashlib.sha512(raw).hexdigest() == row['sha512'], 'NPM_ARCHIVE_HASH')
    print('C5 FRONTEND: verified archives; preparing offline cache', flush=True)
    cache = Path(scratch) / 'npm-cache'; cache.mkdir()
    user_config = Path(scratch) / 'user.npmrc'
    global_config = Path(scratch) / 'global.npmrc'
    for config in (user_config, global_config):
        need(stat.S_ISREG(plain(config).st_mode) and config.stat().st_size == 0, 'NPM_CONFIG_IDENTITY')
    child = dict(env, PATH=str(Path(node).parent), NPM_CONFIG_USERCONFIG=str(user_config), NPM_CONFIG_GLOBALCONFIG=str(global_config), NPM_CONFIG_CACHE=str(cache),
                 NPM_CONFIG_OFFLINE='true', NPM_CONFIG_IGNORE_SCRIPTS='true', NPM_CONFIG_AUDIT='false', NPM_CONFIG_FUND='false',
                 NPM_CONFIG_UPDATE_NOTIFIER='false', PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1')
    need(run((str(node), '--version'), cwd=work, env=child, seconds=10).strip() == b'v22.23.5', 'NODE_VERSION')
    base = (str(node), str(npm_cli))
    need(run(base + ('--version',), cwd=work, env=child, seconds=10).strip() == b'10.9.9', 'NPM_VERSION')
    flags = ('--offline', '--ignore-scripts', '--no-audit', '--no-fund', '--cache', str(cache))
    for row in rows:
        path = owned(extra / row['filename'], extra)
        raw = checked_bytes(path, row['bytes'])
        need(hashlib.sha512(raw).hexdigest() == row['sha512'], 'NPM_ARCHIVE_HASH')
        run(base + ('cache', 'add', str(path), *flags), cwd=work, env=child, seconds=60)
    print('C5 FRONTEND: offline install', flush=True)
    run(base + ('ci', *flags), cwd=work, env=child, seconds=180)
    expected = {r['id']: r['version'] for r in rows}
    installed_graph(work, expected)
    modules = work / 'node_modules'
    print('C5 FRONTEND: installed lock identity', flush=True)
    run((str(node), str(work / 'scripts/verify-npm-lock.mjs'), *(('--installed',) if os.name == 'nt' else ())), cwd=work, env=child, seconds=60)
    print('C5 FRONTEND: TypeScript', flush=True)
    run((str(node), str(modules / 'typescript/bin/tsc'), '--noEmit'), cwd=work, env=child, seconds=180)
    print('C5 FRONTEND: Vite build', flush=True)
    run((str(node), str(modules / 'vite/bin/vite.js'), 'build'), cwd=work, env=child, seconds=180)
    need(lock.read_bytes() == original, 'NPM_LOCK_MUTATION')
    installed_graph(work, expected)
    return {'collected': list(FRONTEND_NODES), 'passed': list(FRONTEND_NODES), 'state': 'PASS'}

def main():
    global DIAG, LOCAL_STAGE, owned, profile_inputs, checked_bytes, LOCK_PIN, installed_graph, FRONTEND_NODES
    need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS"), "Local Windows only")
    root = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5"
    need(len(sys.argv) == 2 and Path(sys.argv[1]) == root and root.resolve() == root
         and stat.S_ISDIR(plain(root).st_mode), "Local profile identity")
    failed = root / "stage-b-frontend-r2"
    for folder in (failed, failed / "source", failed / "process-home", failed / "fixture-home", failed / "archives"):
        need(stat.S_ISDIR(plain(folder).st_mode), "Prior frontend stage identity")
    need({p.name for p in failed.iterdir()} == {"source", "process-home", "fixture-home", "diagnostic.txt", "archives", "user.npmrc", "global.npmrc"}, "Prior frontend stage has unexpected outputs; reconcile")
    old_log = failed / "diagnostic.txt"
    need(stat.S_ISREG(plain(old_log).st_mode) and 0 < old_log.stat().st_size <= 1048576, "Prior diagnostic identity")
    log = old_log.read_text(encoding="utf-8")
    need("KeyError: 'package/package.json'" in log and "@types__estree-1.0.9.tgz" in log
         and "Verified portable toolchain" in log and "Final summary" not in log, "Prior failure not reconciled")
    stage = root / "stage-b-frontend-r3"
    need(not stage.exists() and not stage.is_symlink(), "Frontend stage exists; preserve and report")
    stage.mkdir()
    LOCAL_STAGE = stage
    DIAG = stage / "diagnostic.txt"
    DIAG.write_text("PilotODIN C5 local frontend diagnostic; source-only development\n", encoding="utf-8")
    print("Diagnostic file:", DIAG, flush=True)
    record("Pinned source/manifest/disposition/profile", (SOURCE, MANIFEST, DECISION, PROFILE))
    git = shutil.which("git")
    need(git is not None, "Git unavailable")
    need(run((git, "branch", "--show-current"), ROOT).decode().strip()
         == "feature/live-dev-workspace-20261023", "Wrong Live Dev branch")
    need(run((git, "rev-parse", "HEAD"), failed / "source").decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), failed / "source").strip(), "Prior frontend source changed")
    for name in ("node_modules", "dist"):
        need(not (failed / "source" / "frontend" / name).exists(), "Unexpected prior frontend build output")
    prior = root / "stage-b-font-r4"
    for folder in (prior, prior / "source"):
        need(stat.S_ISDIR(plain(folder).st_mode), "Prior font directory")
    need(run((git, "rev-parse", "HEAD"), prior / "source").decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), prior / "source").strip(), "Prior font source changed")
    source = stage / "source"
    run((git, "-c", "core.autocrlf=false", "worktree", "add", "--detach", source, SOURCE), ROOT, seconds=180)
    need(run((git, "rev-parse", "HEAD"), source).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), source).strip(), "Source mismatch")
    raw = a.run((git, "show", SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"), source, capture=True)
    dr = a.run((git, "show", a.DECISION_SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json"), source, capture=True)
    need(a.digest(raw) == MANIFEST and a.digest(dr) == DECISION, "Review identity mismatch")
    sys.path.insert(0, str(source))
    from qa.c5_managed_dev import validation_witnesses as w, profile_operations as ops
    owned, profile_inputs, checked_bytes, LOCK_PIN, installed_graph, FRONTEND_NODES = (
        w.owned, w.profile_inputs, w.checked_bytes, w.LOCK_PIN, w.installed_graph, w.FRONTEND_NODES)
    plan, decision = w.read_plan(raw), json.loads(dr)
    profile, = [r for r in plan["profiles"] if r["id"] == PROFILE]
    reviewed = decision["profiles"][PROFILE]
    need(b.read_json(prior / "summary.json", w) == EXPECTED_FONT, "Font summary mismatch")
    evidence = {mode: b.read_json(prior / (mode + ".json"), w) for mode in w.MODES}
    need(evidence["context"]["reportlab_version"] == "5.1.2" and w.font_result(evidence)["state"] == "PASS", "Prior font result")
    need(b.read_json(root / "stage-b-python-r2" / "summary.json", w) == font.EXPECTED_B, "Prior Python summary")
    print("Prior Python and font receipts verified", flush=True)
    node, npm_cli = verify_toolchain(root)
    python = root / "venv" / "Scripts" / "python.exe"
    system = Path(os.environ["SystemRoot"])
    env = b.clean_environment(stage, python, system)
    rows = profile["npm_archives"]
    need(profile["node"] == "22.23.5" and profile["npm"] == "10.9.9"
         and rows == w.profile_inputs(PROFILE)["npm_archives"], "Frontend profile")
    need(len(rows) == len({r["id"] for r in rows}) == len({r["filename"] for r in rows}) == 30
         and sum(r["bytes"] for r in rows) == 30978940, "Frontend archive bounds")
    ops.require_stage_use(reviewed, rows)
    work = w.owned(source / "frontend", stage)
    need(not (work / "node_modules").exists() and not (work / "dist").exists(), "Frontend not fresh")
    lock = work / "package-lock.json"
    w.checked_bytes(lock, lock.stat().st_size, git_blob=w.LOCK_PIN)
    # Check explicit portable versions before any package acquisition.
    user_config, global_config = stage / "user.npmrc", stage / "global.npmrc"
    for config in (user_config, global_config):
        config.touch(exist_ok=False)
    version_env = dict(env, PATH=str(node.parent), NPM_CONFIG_OFFLINE="true",
                       NPM_CONFIG_USERCONFIG=str(user_config), NPM_CONFIG_GLOBALCONFIG=str(global_config),
                       NPM_CONFIG_IGNORE_SCRIPTS="true", NPM_CONFIG_AUDIT="false", NPM_CONFIG_FUND="false",
                       NPM_CONFIG_UPDATE_NOTIFIER="false", PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1")
    need(run((node, "--version"), work, version_env, 10).strip() == b"v22.23.5", "NODE_VERSION")
    need(run((node, npm_cli, "--version"), work, version_env, 10).strip() == b"10.9.9", "NPM_VERSION")
    need(run((node, "-p", "process.platform + ':' + process.arch"), work, version_env, 10).strip() == b"win32:x64", "Node architecture")
    print("Portable Node/npm verified", flush=True)
    extra = stage / "archives"
    extra.mkdir()
    curl = system / "System32" / "curl.exe"
    need(curl.is_file() and "Schannel" in run((curl, "--version"), stage, env, 10).decode(), "Expected Windows Schannel curl")
    cached_rows = rows[:10]
    need(cached_rows[-1]["id"] == "node_modules/@types/estree"
         and sum(row["bytes"] for row in cached_rows) == 16647563
         and sum(row["bytes"] for row in rows[10:]) == 14331377, "Prior acquisition bounds")
    old_archives = failed / "archives"
    need({p.name for p in old_archives.iterdir()} == {r["filename"] for r in cached_rows}, "Prior archive set")
    need([line for line in log.splitlines() if line] .count("Verified archive") == 9
         and all("Verified archive\n" + r["filename"] in log for r in cached_rows[:9]), "Prior archive receipts")
    for row in cached_rows:
        name = row["filename"]
        approved = reviewed["archives"][name]
        original = old_archives / name
        verify_local_archive(original, row, approved, w, ops)
        dest = extra / name
        with original.open("rb") as inp, dest.open("xb") as out:
            shutil.copyfileobj(inp, out)
        verify_local_archive(dest, row, approved, w, ops)
        record("Reused verified archive", name)
        print("REUSED", name, flush=True)
    for index, row in enumerate(rows[10:], 11):
        name = row["filename"]
        approved = reviewed["archives"][name]
        need(Path(name).name == name and "/" not in name and chr(92) not in name
             and row["url"].startswith("https://registry.npmjs.org/")
             and approved["sha512"] == row["sha512"], "NPM_INPUT")
        dest = extra / name
        need(not dest.exists(), "Archive exists")
        print("CHECKING NPM", index, "/30", name, flush=True)
        run((curl, "--disable", "--silent", "--show-error", "--fail", "--proto", "=https",
             "--max-redirs", "0", "--noproxy", "*", "--retry", "0", "--connect-timeout", "30",
             "--max-time", "120", "--max-filesize", str(row["bytes"]), "--no-ssl-auto-client-cert",
             "--header", "Accept-Encoding: identity", "--output", dest, "--url", row["url"]),
            stage, env, 130)
        verify_local_archive(dest, row, approved, w, ops)
        record("Verified archive", name)
        print("VERIFIED", name, flush=True)
    result = local_frontend_witness(PROFILE, node, npm_cli, work, stage, env, rows, extra, reviewed, run)
    need(result["passed"] == plan["stage_b"]["frontend"]["expected"], "Frontend witness set")
    b.write_json(stage / "outcomes.json", result)
    summary = {"status": "LOCAL_STAGE_B_FRONTEND_PASS_NOT_HOSTED_ACCEPTANCE", "source": SOURCE,
               "manifest": MANIFEST, "disposition": DECISION, "profile": PROFILE,
               "node": "22.23.5", "npm": "10.9.9", "node_zip_sha256": TOOL_HASH,
               "verified_archives": len(rows), "passed": len(result["passed"]), "failed": 0,
               "pending": ["final_regression", "Linux", "hosted"]}
    b.write_json(stage / "summary.json", summary)
    record("Final summary", json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2), flush=True)


def recover_postbuild():
    """Resume the one observed post-build failure without running npm or Vite."""
    global DIAG
    need(os.name == "nt" and not os.environ.get("GITHUB_ACTIONS"), "Local Windows only")
    root = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5"
    need(len(sys.argv) == 2 and Path(sys.argv[1]) == root and root.resolve() == root
         and stat.S_ISDIR(plain(root).st_mode), "Local profile identity")
    prior = root / "stage-b-frontend-r3"
    stage = root / "stage-b-frontend-r5"
    need(not stage.exists() and not stage.is_symlink(), "Recovery stage exists; preserve and report")
    stage.mkdir()
    DIAG = stage / "diagnostic.txt"
    DIAG.write_text("PilotODIN C5 local post-build recovery; no install or build replay\n", encoding="utf-8")
    print("Diagnostic file:", DIAG, flush=True)
    for folder in (prior, prior / "source", prior / "source/frontend", prior / "archives"):
        need(stat.S_ISDIR(plain(folder).st_mode), "Prior directory identity")
    need(not any((prior / n).exists() for n in ("summary.json", "outcomes.json")),
         "Unexpected prior success receipt")
    old_log = prior / "diagnostic.txt"
    st = plain(old_log)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= 1048576, "Prior diagnostic identity")
    log = old_log.read_text(encoding="utf-8")
    digest = hashlib.sha256(log.encode("utf-8")).hexdigest()
    need(digest == "335af0e756b0401476d5cfcf8fb39e11be9e84b0f6f5ea131e42d6f697229dd6",
         "Prior diagnostic differs from uploaded reviewed evidence")
    record("Verified prior diagnostic text SHA256", digest)
    refused = root / "stage-b-frontend-r4"
    need(stat.S_ISDIR(plain(refused).st_mode)
         and {p.name for p in refused.iterdir()} == {"diagnostic.txt"}, "Prior recovery output set")
    refusal_log = refused / "diagnostic.txt"
    st = plain(refusal_log)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= 1048576,
         "Prior recovery diagnostic identity")
    refusal_digest = hashlib.sha256(refusal_log.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    need(refusal_digest == "cf8242ac5c38544c8cd1fbfe57d41a2a383f390aa953f30d62c6bcb7cd76a21a",
         "Prior recovery diagnostic differs from reviewed evidence")
    record("Verified prior recovery diagnostic text SHA256", refusal_digest)
    git = shutil.which("git")
    need(git is not None, "Git unavailable")
    need(run((git, "branch", "--show-current"), ROOT).decode().strip()
         == "feature/live-dev-workspace-20261023", "Wrong Live Dev branch")
    source = prior / "source"
    need(run((git, "rev-parse", "HEAD"), source).decode().strip() == SOURCE
         and not run((git, "status", "--porcelain"), source).strip(), "Prior frontend source changed")
    raw = a.run((git, "show", SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"), source, capture=True)
    dr = a.run((git, "show", a.DECISION_SOURCE + ":qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json"), source, capture=True)
    need(a.digest(raw) == MANIFEST and a.digest(dr) == DECISION, "Review identity mismatch")
    sys.path.insert(0, str(source))
    from qa.c5_managed_dev import validation_witnesses as w, profile_operations as ops
    plan, decision = w.read_plan(raw), json.loads(dr)
    profile, = [r for r in plan["profiles"] if r["id"] == PROFILE]
    reviewed = decision["profiles"][PROFILE]
    rows = profile["npm_archives"]
    need(profile["node"] == "22.23.5" and profile["npm"] == "10.9.9"
         and rows == w.profile_inputs(PROFILE)["npm_archives"]
         and len(rows) == len({r["id"] for r in rows}) == len({r["filename"] for r in rows}) == 30
         and sum(r["bytes"] for r in rows) == 30978940, "Frontend profile")
    ops.require_stage_use(reviewed, rows)
    font_stage = root / "stage-b-font-r4"
    need(b.read_json(font_stage / "summary.json", w) == EXPECTED_FONT, "Font summary mismatch")
    evidence = {mode: b.read_json(font_stage / (mode + ".json"), w) for mode in w.MODES}
    need(evidence["context"]["reportlab_version"] == "5.1.2" and w.font_result(evidence)["state"] == "PASS",
         "Prior font result")
    need(b.read_json(root / "stage-b-python-r2" / "summary.json", w) == font.EXPECTED_B, "Prior Python summary")
    verify_toolchain(root)
    extra = prior / "archives"
    need({p.name for p in extra.iterdir()} == {r["filename"] for r in rows}, "Prior archive set")
    for row in rows:
        path = extra / row["filename"]
        need(stat.S_ISREG(plain(path).st_mode), "Prior archive identity")
        verify_local_archive(path, row, reviewed["archives"][row["filename"]], w, ops)
    print("30/30 cached archives reverified; no downloads", flush=True)
    work = w.owned(source / "frontend", root)
    lock = work / "package-lock.json"
    w.checked_bytes(lock, lock.stat().st_size, git_blob=w.LOCK_PIN)
    helper_spec = importlib.util.spec_from_file_location("c5_frontend_postbuild", Path(__file__).with_name("c5_frontend_postbuild.py"))
    helper = importlib.util.module_from_spec(helper_spec)
    helper_spec.loader.exec_module(helper)
    graph = helper.graph(work, {r["id"]: r["version"] for r in rows}, postbuild=True)
    record("Post-build installed graph", graph)
    print("Post-build installed graph verified", flush=True)
    outputs = helper.build_receipt(log, work / "dist")
    record("Current logged build-output hashes (not historical hashes)", outputs)
    expected = list(w.FRONTEND_NODES)
    need(expected == plan["stage_b"]["frontend"]["expected"], "Frontend witness set")
    result = {"collected": expected, "passed": expected, "state": "PASS"}
    summary = {"status": "LOCAL_STAGE_B_FRONTEND_PASS_NOT_HOSTED_ACCEPTANCE", "source": SOURCE,
               "manifest": MANIFEST, "disposition": DECISION, "profile": PROFILE,
               "node": "22.23.5", "npm": "10.9.9", "node_zip_sha256": TOOL_HASH,
               "verified_archives": len(rows), "passed": len(expected), "failed": 0,
               "pending": ["final_regression", "Linux", "hosted"]}
    b.write_json(stage / "recovery.json", {"prior_diagnostic_text_sha256": digest, "prior_stage": prior.name,
                 "original_commands": "OWNER_RECORDED_EXIT_0", "prior_recovery_diagnostic_text_sha256": refusal_digest, "postbuild_graph": graph,
                 "current_logged_output_sha256": outputs, "reexecuted_build_commands": 0,
                 "network_requests": 0, "scope": "LOCAL_DEVELOPMENT_ONLY"})
    b.write_json(stage / "outcomes.json", result)
    b.write_json(stage / "summary.json", summary)
    record("Final summary", json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    try:
        recover_postbuild()
    except Exception:
        trace = traceback.format_exc()
        record("Exception traceback", trace)
        print(trace, file=sys.stderr)
        if DIAG is not None:
            print("UPLOAD DIAGNOSTIC:", DIAG, flush=True)
        raise SystemExit(1)
