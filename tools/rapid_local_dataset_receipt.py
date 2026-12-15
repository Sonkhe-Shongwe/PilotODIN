"""Run existing native receipt authentication tests without Tauri or product launch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import tomllib

from rapid_local_frontend_build import ROOT, LOCAL, plain, need, git

CANDIDATE = "c6cc65e41c3ae3795beb6925ec71d31e0159221a"
TC = "1.99.1-x86_64-pc-windows-msvc"
TARGET = "x86_64-pc-windows-msvc"
PINS = {
    "src/dataset_file.rs": "daacb767113b1406580256864710ef7bb44a68d9",
    "src/storage_boundary.rs": "1401a1fec16841f52a6a549b5395aedfb1c8a8e5",
    "src/desktop_profile.rs": "6d91128503dc05cf34d2b2be6ba5b30a09b81a2d",
    "src/dataset_attestation.rs": "08dab9d3ea1365d78927552bc0715d57f88ab837",
    "Cargo.lock": "f635ba1f8257266c242429e2b44ae94b039329b9",
}
TESTS = (
    "canonical_metadata_rejects_mismatched_filename_and_bounds",
    "rejects_duplicate_and_noncanonical_headers",
    "python_hmac_vector_and_tampering",
)
MANIFEST = """[package]
name = "pilotodin-receipt-probe"
version = "0.0.0"
edition = "2021"
[dependencies]
sha2 = "=0.10.9"
http = "=1.5.0"
[dev-dependencies]
uuid = { version = "=1.29.3", features = ["v4"] }
"""
LIB = "extern crate self as tauri;\npub extern crate http;\nmod storage_boundary;\nmod desktop_profile;\nmod dataset_file;\nmod dataset_attestation;\n"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def identities(lock):
    result = set()
    for p in tomllib.loads(lock.decode("utf-8"))["package"]:
        if "source" not in p:
            continue
        need(p["source"] == REGISTRY and re.fullmatch("[0-9a-f]{64}", p.get("checksum", "")),
             "PUBLICATION_LOCK_REGISTRY")
        result.add((p["name"], p["version"], p["source"], p["checksum"]))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    head = args.expected_head
    need(os.name == "nt" and re.fullmatch("[0-9a-f]{40}", head), "WINDOWS_HEAD")
    need(git("rev-parse", "HEAD") == head and git("branch", "--show-current") ==
         "feature/live-dev-workspace-20261023" and not git("status", "--porcelain"),
         "CHECKOUT_SCOPE")
    state = json.loads((ROOT / "CONTINUATION_STATE.json").read_text(encoding="utf-8"))
    need(state["operation"]["id"] == "P4-D1-RAPID-LOCAL-RECEIPT-01" and
         state["operation"]["state"] == "PREPARED", "OPERATION_NOT_PREPARED")
    for p in (ROOT, LOCAL, LOCAL / "desktop"):
        plain(p, True)
    n = 1
    while os.path.lexists(LOCAL / "desktop" / ("receipt-%03d" % n)):
        n += 1
    run = "desktop/receipt-%03d" % n
    work = LOCAL / run
    need(subprocess.run(["git", "check-ignore", "-q", "--", str(work.relative_to(ROOT))],
                        cwd=ROOT).returncode == 0, "WORKSPACE_NOT_IGNORED")
    work.mkdir()
    report = dict(schema=1, scope="LOCAL_NATIVE_DATASET_RECEIPT_TESTS",
                  sourceHead=head, status="FAIL", checks={}, nativeDesktopVerified=False,
                  releaseQualified=False)
    started = time.monotonic()
    stage = "publication_source"
    def mark(key):
        report["checks"][key] = True
        print(key, "PASS", flush=True)
    def write(path, data):
        with path.open("xb") as out:
            out.write(data)
    try:
        src = work / "src"
        src.mkdir()
        scratch = work / "scratch"
        scratch.mkdir()
        # Exact raw Git blobs, never a line-ending-converted checkout.
        for name, pin in PINS.items():
            obj = CANDIDATE + ":frontend/src-tauri/" + name
            need(git("rev-parse", obj) == pin, "PUBLICATION_SOURCE_PIN")
            raw = subprocess.check_output(["git", "cat-file", "blob", pin], cwd=ROOT, timeout=30)
            need(len(raw) <= 2**20 and blob(raw) == pin, "PUBLICATION_SOURCE_PIN")
            write(work / name, raw)
        canonical = identities((work / "Cargo.lock").read_bytes())
        write(work / "Cargo.toml", MANIFEST.encode())
        write(src / "lib.rs", LIB.encode())
        mark("publication_source_identity")
        stage = "publication_cache"
        home = Path.home() / ".cargo"
        plain(home, True)
        # Refuse custom configuration instead of changing it or using a mirror.
        for folder in (home, *(p / ".cargo" for p in (work, *work.parents))):
            for name in ("config", "config.toml"):
                need(not os.path.lexists(folder / name), "CUSTOM_CARGO_CONFIG_PRESENT")
        rustup = shutil.which("rustup.exe")
        need(rustup, "RUSTUP_MISSING")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
            ("PILOTODIN_", "TAURI_", "WEBVIEW2_", "RUSTFLAGS", "RUSTDOCFLAGS",
             "CARGO_", "RUSTC_", "RUSTUP_", "PYTHON", "OPENAI_", "ANTHROPIC_",
             "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"))}
        env.update(TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch),
                   CARGO_HOME=str(home), CARGO_TARGET_DIR=str(work / "target"),
                   CARGO_NET_OFFLINE="true", CARGO_NET_RETRY="0",
                   CARGO_BUILD_JOBS="1", RUSTUP_AUTO_INSTALL="0", RUSTUP_TOOLCHAIN=TC)
        def resolve(name):
            p = Path(subprocess.check_output([rustup, "which", "--toolchain", TC, name],
                        cwd=work, env=env, text=True, timeout=30).strip())
            need(p.is_absolute() and p.name.lower() == name + ".exe" and
                 p.parent.parent.name == TC, "TOOL_IDENTITY")
            plain(p.parent.parent, True)
            plain(p.parent, True)
            plain(p, False)
            version = subprocess.check_output([str(p), "--version"], cwd=work,
                                              env=env, text=True, timeout=30)
            need(version.startswith(name + " 1.99.1 "), "TOOL_VERSION")
            return p
        cargo, rustc = resolve("cargo"), resolve("rustc")
        need(cargo.parent == rustc.parent, "TOOL_PAIR")
        env["RUSTC"] = str(rustc)
        mark("publication_pinned_toolchain")
        stage = "publication_resolution"
        # Cargo may reduce the COPIED lock to this tiny crate. Never edit the original.
        with (work / "metadata.log").open("xb") as err:
            completed = subprocess.run([str(cargo), "metadata", "--offline", "--format-version", "1",
                                        "--filter-platform", TARGET], cwd=work, env=env,
                                       stdout=subprocess.PIPE, stderr=err, timeout=60)
        need(completed.returncode == 0, "PUBLICATION_OFFLINE_METADATA")
        metadata = json.loads(completed.stdout)
        reduced = identities((work / "Cargo.lock").read_bytes())
        need(reduced and reduced <= canonical, "PUBLICATION_LOCK_DRIFT")
        for p in metadata["packages"]:
            if p["source"] is None:
                need(p["name"] == "pilotodin-receipt-probe", "PUBLICATION_DEPENDENCY_SCOPE")
            else:
                need(p["source"] == REGISTRY and any(
                    row[:3] == (p["name"], p["version"], p["source"]) for row in reduced),
                    "PUBLICATION_DEPENDENCY_SCOPE")
                need(not p["name"].startswith(("tauri", "webview2")), "PUBLICATION_DEPENDENCY_SCOPE")
        mark("publication_locked_subset")
        lock_digest = hashlib.sha256((work / "Cargo.lock").read_bytes()).hexdigest()
        stage = "publication_tests"
        print("Running existing Rust receipt authentication tests, offline, one compile/test job.", flush=True)
        with (work / "tests.log").open("xb") as log:
            proc = subprocess.run([str(cargo), "test", "--frozen", "--target", TARGET,
                                   "--lib", "dataset_attestation::tests::", "--", "--test-threads=1"],
                                  cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240)
        log_path = work / "tests.log"
        with log_path.open("rb") as log:
            log.seek(max(0, log_path.stat().st_size - 65536))
            output = log.read().decode("utf-8", "replace")
        for test in TESTS:
            if re.search(r"(?m)^test dataset_attestation::tests::" + test + r" \.\.\. ok\s*$", output):
                mark(test)
        need(proc.returncode == 0 and all(report["checks"].get(t) is True for t in TESTS)
             and re.search(r"test result: ok\. 3 passed; 0 failed; 0 ignored;", output),
             "PUBLICATION_TEST_FAILURE")
        stage = "publication_settlement"
        need(hashlib.sha256((work / "Cargo.lock").read_bytes()).hexdigest() == lock_digest and
             all(blob((work / p).read_bytes()) == pin for p, pin in PINS.items() if p != "Cargo.lock")
             and git("rev-parse", "HEAD") == head and not git("status", "--porcelain"),
             "PUBLICATION_SOURCE_CHANGED")
        mark("tracked_source_unchanged")
        report["status"] = "PASS"
    except Exception as exc:
        report["failureStage"] = stage
        code = str(exc)
        report["failure"] = code if re.fullmatch(r"[A-Z][A-Z_0-9]{2,80}", code) else type(exc).__name__
    finally:
        report["durationMs"] = int((time.monotonic() - started) * 1000)
        write(work / "summary.json", (json.dumps(report, indent=2) + "\n").encode())
        print("RAPID_LOCAL_RECEIPT_RUN", run, flush=True)
        print(json.dumps(report, indent=2), flush=True)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
