"""Bounded local development reuse admission; never build or launch the product."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys

from rapid_hybrid_plan import BASELINES, BRANCH, git, verify, classify, diff

ROOT = Path(__file__).resolve().parents[1]
ENGINE_HASH = "ef04cc4eeedb8d9dc2216d2eff13c76bc5aa95f72237fd8b15e513c0b7b089c5"
ENGINE_BYTES = 109040595
KIT = "qa/p4_production_kit/"
PILLOW = "qa/hosted-engineering/pillow-corrected/"
# Fixed scope of the analytics preflight; every file is bound to the selected Git tree.
FILES = (
    KIT+"rapid_windows_binding.py",
    KIT+"assembly_controller.py",
    KIT+"assembly_frontend.py",
    KIT+"assembly_handoff.py",
    PILLOW+"diagnostic_runner.py",
    PILLOW+"diagnostic_capture.py",
    PILLOW+"cleanup_owned.py",
    PILLOW+"build.py",
    "frontend/src/main.tsx",
    "frontend/src/UnifiedShell.tsx",
    "frontend/src/nativeCloseConsent.ts",
    "frontend/src-tauri/src/lib.rs",
    "frontend/src/QualityWorkspace.tsx",
    "frontend/tests/p1-native-close-consent.test.cjs",
    "backend/dataset_publication.py",
    "frontend/src-tauri/Cargo.lock",
    "frontend/src-tauri/src/storage_boundary.rs",
)
TC = "1.99.1-x86_64-pc-windows-msvc"
TARGET = "x86_64-pc-windows-msvc"


def need(ok, code):
    if not ok:
        raise ValueError(code)


def safe(root, relative, directory=False):
    p = root
    need(root.resolve(strict=True) == root, "ROOT_REDIRECT")
    for i, part in enumerate(Path(relative).parts):
        need(part not in (".", "..", "") and ":" not in part and not Path(part).is_absolute(), "PATH_SCOPE")
        p = p / part
        st = p.lstat()
        want_dir = i < len(Path(relative).parts)-1 or directory
        need(not p.is_symlink() and not getattr(st, "st_file_attributes", 0) & 0x400
             and (stat.S_ISDIR(st.st_mode) if want_dir else stat.S_ISREG(st.st_mode)), "RETAINED_PATH_UNSAFE")
    return p


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def same(root, a, b, paths):
    return not git(root, "diff", "--name-only", "--no-renames", a, b, "--", *paths)


def read_receipt(root, relative):
    p = safe(root, relative)
    need(p.stat().st_size <= 65536, "RECEIPT_SIZE")
    return json.loads(p.read_bytes())


def engine_check(root, target, head):
    row = read_receipt(root, ".pilotodin-local/engine/packaged-003/summary.json")
    p = safe(root, ".pilotodin-local/engine/packaged-003/dist/pilotodin-engine.exe")
    expected = row.get("binary", {})
    checks = row.get("checks", {})
    need(row.get("sourceHead") == BASELINES["engine"] and row.get("status") == "PASS"
         and row.get("scope") == "LOCAL_DEVELOPMENT_FROZEN_LEGACY_SYNTHETIC"
         and all(checks.get(k) is True for k in ("dependency_check", "freeze", "retained_executable", "source_and_binary_unchanged"))
         and expected.get("bytes") == ENGINE_BYTES and expected.get("sha256") == ENGINE_HASH, "ENGINE_RECEIPT")
    before = p.stat()
    need(before.st_size == ENGINE_BYTES, "ENGINE_SIZE")
    with p.open("rb") as f:
        need(f.read(2) == b"MZ", "ENGINE_PE")
        f.seek(0)
        need(hashlib.file_digest(f, "sha256").hexdigest() == ENGINE_HASH, "ENGINE_DIGEST")
    after = p.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "ENGINE_CHANGED")
    # The local freezer recipe lives on the live engineering branch, not the
    # detached hosted product candidate. Bind it to the actual retained build.
    unchanged = same(root, BASELINES["engine"], target, ["backend", "contracts"])
    recipe_same = same(root, BASELINES["engine"], head, ["tools/rapid_local_packaged_engine.py"])
    unchanged = unchanged and recipe_same
    return "DEV_REUSE_CANDIDATE" if unchanged else "RECIPE_OR_SOURCE_REVIEW_REQUIRED"


def text_checkout_matches(actual, canonical):
    # Only exact canonical bytes or complete Windows CRLF checkout conversion.
    # No whitespace, encoding, mixed line-ending or content substitutions.
    return actual == canonical or (
        b"\r" not in canonical and actual == canonical.replace(b"\n", b"\r\n")
    )


def npm_check(root, head, target):
    paths = ["frontend/package.json", "frontend/package-lock.json", "frontend/scripts/verify-npm-lock.mjs"]
    need(same(root, head, target, paths), "NPM_INPUTS_CHANGED")
    for relative in paths:
        p = safe(root, relative)
        canonical = git(root, "show", target+":"+relative)
        need(blob(canonical) == git(root, "rev-parse", target+":"+relative).decode().strip(), "NPM_GIT_PIN")
        need(text_checkout_matches(p.read_bytes(), canonical), "NPM_WORKTREE_PIN_" + ("MANIFEST" if relative.endswith("/package.json") else "LOCK" if relative.endswith("/package-lock.json") else "VERIFIER"))
    safe(root, "frontend/node_modules", True)
    node = shutil.which("node")
    need(node, "NODE_MISSING")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("NODE_", "NPM_CONFIG_"))}
    p = subprocess.run([node, str(root/paths[-1]), "--installed"], cwd=root/"frontend", env=env, capture_output=True, timeout=30)
    need(p.returncode == 0 and b"NPM_EXISTING_DEV_METADATA_READY" in p.stdout, "NPM_METADATA_FAILED")
    return "INSTALLED_DEV_METADATA_READY"


def cargo_check(root, target, work):
    row = read_receipt(root, ".pilotodin-local/diagnostics/cargo-cache-001/summary.json")
    need(row.get("sourceHead") == BASELINES["cargo"] and row.get("status") == "PASS"
         and row.get("scope") == "LOCAL_LOCKED_CARGO_PROVISIONING"
         and all(row.get("checks", {}).get(k) is True for k in ("doctor_receipt", "locked_registry", "staged_inputs", "standard_cache_config", "pinned_toolchain", "locked_fetch", "offline_metadata", "lock_unchanged", "source_unchanged")), "CARGO_RECEIPT")
    need(same(root, BASELINES["cargo"], target, ["frontend/src-tauri/Cargo.lock", "frontend/src-tauri/Cargo.toml", "frontend/src-tauri/build.rs", "third_party/tauri-plugin-shell-2.6.0"]), "CARGO_DEPENDENCY_INPUTS_CHANGED")
    # Use the existing pinned toolchain and locked registry cache; do not fetch or compile.
    crate = work / "frontend/src-tauri"
    paths = git(root, "ls-tree", "-r", "-z", "--name-only", target, "--", "frontend/src-tauri", "third_party/tauri-plugin-shell-2.6.0").split(b"\0")
    for raw in paths:
        if raw:
            stage(root, target, work, raw.decode("utf-8"))
    lock = crate / "Cargo.lock"
    lock_hash = blob(lock.read_bytes())
    need(lock_hash == git(root, "rev-parse", target+":frontend/src-tauri/Cargo.lock").decode().strip(), "CARGO_LOCK_PIN")
    home = Path.home() / ".cargo"
    need(home.is_dir() and home.resolve(strict=True) == home and not getattr(home.lstat(), "st_file_attributes", 0) & 0x400, "CARGO_HOME_SCOPE")
    for parent in (home, *(p / ".cargo" for p in (crate, *crate.parents))):
        for name in ("config", "config.toml"):
            need(not os.path.lexists(parent/name), "CUSTOM_CARGO_CONFIG_PRESENT")
    scratch = work / "cargo-scratch"
    scratch.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CARGO_", "RUSTC_", "RUSTFLAGS", "RUSTUP_", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"))}
    env.update(CARGO_HOME=str(home), CARGO_TARGET_DIR=str(work/"metadata-target"), CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="1", RUSTUP_AUTO_INSTALL="0", RUSTUP_TOOLCHAIN=TC, TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch))
    rustup = shutil.which("rustup")
    need(rustup, "RUSTUP_MISSING")
    tools = {}
    for name in ("cargo", "rustc"):
        p = Path(subprocess.check_output([rustup, "which", "--toolchain", TC, name], cwd=crate, env=env, timeout=15, text=True).strip())
        need(p.is_absolute() and p.name.lower() == name+".exe" and p.parent.parent.name == TC and p.resolve(strict=True) == p, "TOOLCHAIN_IDENTITY")
        version = subprocess.check_output([str(p), "--version"], cwd=crate, env=env, timeout=15, text=True)
        need(version.startswith(name+" 1.99.1 "), "TOOLCHAIN_VERSION")
        tools[name] = p
    need(tools["cargo"].parent == tools["rustc"].parent, "TOOLCHAIN_PAIR")
    env.update(RUSTC=str(tools["rustc"]), PATH=str(tools["cargo"].parent)+os.pathsep+env.get("PATH", ""))
    with (work/"cargo-metadata.log").open("xb") as out:
        result = subprocess.run([str(tools["cargo"]), "metadata", "--format-version", "1", "--frozen", "--filter-platform", TARGET, "--features", "tauri/custom-protocol"], cwd=crate, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=90)
    need(blob(lock.read_bytes()) == lock_hash, "CARGO_LOCK_DRIFT")
    need(result.returncode == 0, "OFFLINE_METADATA_FAILED")
    return "LOCKED_OFFLINE_METADATA_READY"


def stage(root, target, work, relative):
    rel = Path(relative)
    need(not rel.is_absolute() and all(x not in ("", ".", "..") and ":" not in x for x in rel.parts), "STAGE_PATH")
    expected = git(root, "rev-parse", target+":"+relative).decode().strip()
    data = git(root, "show", target+":"+relative)
    need(blob(data) == expected, "STAGED_SOURCE_PIN")
    p = work / rel
    if p.exists():
        need(blob(safe(work, relative).read_bytes()) == expected, "STAGED_SOURCE_DRIFT")
    else:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as out:
            out.write(data)


def workspace(root):
    parent = safe(root, ".pilotodin-local/diagnostics", True)
    need(subprocess.run(["git", "check-ignore", "-q", "--", ".pilotodin-local/diagnostics/hybrid-reuse-probe"], cwd=root, timeout=15).returncode == 0, "WORKSPACE_NOT_IGNORED")
    n = 1
    while os.path.lexists(parent/("hybrid-reuse-%03d" % n)):
        n += 1
    work = parent/("hybrid-reuse-%03d" % n)
    work.mkdir()
    return work


def preflight(root, target, work):
    for rel in FILES:
        stage(root, target, work, rel)
    code = "import sys,pathlib; p=pathlib.Path(sys.argv[1]); sys.path.insert(0,str(p/'qa/p4_production_kit')); import rapid_windows_binding as b; import assembly_frontend as f; assert b.ANALYTICS_FRONTEND_PROJECTION is f.ANALYTICS_FRONTEND_PROJECTION; b.responsiveness_source_preflight(p)"
    p = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(work)], cwd=work, capture_output=True, timeout=30)
    with (work/"source-preflight.log").open("xb") as out:
        out.write(p.stdout + p.stderr)
    need(p.returncode == 0 and b"RAPID_ANALYTICS_SOURCE_PREFLIGHT_PASS" in p.stdout, "MODULE_PREFLIGHT_FAILED")
    return "EXACT_MODULE_IMPORT_AND_PREFLIGHT_PASS"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--remaining", action="store_true", help="Only engine and npm; prior successful checks remain recorded.")
    args = parser.parse_args()
    target = args.target
    report = {"scope": "LOCAL_HYBRID_REUSE_DIAGNOSTIC", "sourceHead": args.expected_head, "candidate": target,
              "nativeBuild": False, "nativeLaunch": False, "releaseQualified": False, "formalCredit": 0}
    try:
        need(os.name == "nt", "WINDOWS_REQUIRED")
        verify(ROOT, args.expected_head)
        need(git(ROOT, "rev-parse", "HEAD").decode().strip() == args.expected_head and git(ROOT, "branch", "--show-current").decode().strip() == BRANCH, "HEAD_OR_BRANCH")
        need(not git(ROOT, "status", "--porcelain"), "WORKTREE_NOT_CLEAN")
        state = json.loads(git(ROOT, "show", args.expected_head+":CONTINUATION_STATE.json"))
        need(state.get("task", {}).get("local_first_migration", {}).get("hosted_activation")
             != "SUSPENDED_DURING_MIGRATION", "MIGRATION_LEGACY_REUSE_HELD")
        need(state["authority"]["rapid_development"]["candidate_sha"] == target, "CANDIDATE_MISMATCH")
        need(state["task"]["hybrid"]["local_reuse"]["candidate"] == target, "LOCAL_SCOPE_MISMATCH")
        need(not state.get("pending_runs"), "PENDING_HOSTED_RUN")
        for ref in (target, *BASELINES.values()):
            verify(ROOT, ref)
        need(git(ROOT, "rev-parse", target+"^{tree}").decode().strip() == state["authority"]["rapid_development"]["candidate_tree"], "CANDIDATE_TREE")
        work = workspace(ROOT)
        remaining = (("engine", lambda: engine_check(ROOT, target, args.expected_head)),
                     ("npm", lambda: npm_check(ROOT, args.expected_head, target)))
        if args.remaining:
            need(state["task"]["hybrid"]["local_reuse"].get("scope_mode") == "ENGINE_NPM_ONLY", "FOLLOWUP_SCOPE")
            report["priorChecksNotRepeated"] = True
            checks = remaining
        else:
            need(state["task"]["hybrid"]["local_reuse"].get("scope_mode") != "ENGINE_NPM_ONLY", "FOLLOWUP_SCOPE")
            checks = (("sourcePreflight", lambda: preflight(ROOT, target, work)), *remaining,
                      ("cargo", lambda: cargo_check(ROOT, target, work)))
        for name, fn in checks:
            try:
                report[name] = fn()
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                report[name] = "BLOCKED_" + (str(e) if isinstance(e, ValueError) and re.fullmatch(r"[A-Z_]+", str(e)) else type(e).__name__.upper())
        report["frontend"] = classify("frontend", diff(ROOT, BASELINES["frontend"], target))["reuse"]
        need(git(ROOT, "rev-parse", "HEAD").decode().strip() == args.expected_head and not git(ROOT, "status", "--porcelain"), "SOURCE_CHANGED")
        report["status"] = "COMPLETE"
        with (work/"summary.json").open("x", encoding="utf-8") as out:
            json.dump(report, out, indent=2)
    except (ValueError, OSError, subprocess.SubprocessError, KeyError) as e:
        report["status"] = "BLOCKED"
        report["reason"] = str(e) if isinstance(e, ValueError) and re.fullmatch(r"[A-Z_]+", str(e)) else type(e).__name__.upper()
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
