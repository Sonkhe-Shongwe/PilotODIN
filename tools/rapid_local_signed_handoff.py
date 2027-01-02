"""Connect exact Python signer, Rust receipt, publisher and Save owner in an isolated fixture."""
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
import sqlite3
import sys

from rapid_local_frontend_build import ROOT, LOCAL, plain, need, git

CANDIDATE = "c6cc65e41c3ae3795beb6925ec71d31e0159221a"
TC = "1.99.1-x86_64-pc-windows-msvc"
TARGET = "x86_64-pc-windows-msvc"
PINS = {
    "src/dataset_file.rs": "daacb767113b1406580256864710ef7bb44a68d9",
    "src/storage_boundary.rs": "1401a1fec16841f52a6a549b5395aedfb1c8a8e5",
    "src/desktop_profile.rs": "6d91128503dc05cf34d2b2be6ba5b30a09b81a2d",
    "src/dataset_attestation.rs": "08dab9d3ea1365d78927552bc0715d57f88ab837",
    "src/resource_save.rs": "fd721d481cc015cbaba96f45c77c2a9f7ba7a96f",
    "src/resource_wire.rs": "f4d8a3c3c53d76486fe1b4214d1c43501a4b8d32",
    "Cargo.lock": "f635ba1f8257266c242429e2b44ae94b039329b9",
}
PY_PINS = {
    "export_attestation.py": "1cffa1e4c83ba8024cb641b4fb75d9a4a0af9ffd",
    "export_publication.py": "76365e9520ca1f99961e670e4d4c920b23f1334a",
    "artifact_publication.py": "9012ae221838ae419b57c8365cab3163a5b85b41",
}
TESTS = ("signed_payload_owned_save_completion",)
PAYLOAD = b"\xef\xbb\xbfID,Amount\r\nA001,12\r\n"
MANIFEST = """[package]
name = "pilotodin-handoff-probe"
version = "0.0.0"
edition = "2021"
[dependencies]
sha2 = "=0.10.9"
http = "=1.5.0"
[dev-dependencies]
uuid = { version = "=1.29.3", features = ["v4"] }
"""
LIB = """extern crate self as tauri;
pub extern crate http;
mod storage_boundary;
mod desktop_profile;
mod dataset_file;
mod dataset_attestation;
mod resource_wire;
mod resource_save;
// Shape of the real native response, without the Tauri serialization derive.
struct NativeReportSave { status: &'static str, filename: Option<String> }
#[cfg(test)]
mod handoff;
"""
HANDOFF = r'''
use crate::{NativeReportSave, dataset_attestation::Metadata, dataset_file,
    resource_save::SaveOwner, resource_wire::{Wire, SaveKind, Reply}};
use std::{fs, path::PathBuf, sync::mpsc::TryRecvError, thread, time::{Duration,Instant}};
use http::{HeaderMap, HeaderName, HeaderValue};

#[test]
fn signed_payload_owned_save_completion() {
    let root = PathBuf::from(std::env::var_os("TEMP").unwrap()).join("handoff");
    let protected = root.join("protected");
    let allowed = root.join("exports");
    let source = protected.join("original.csv");
    let bytes = fs::read(&source).unwrap();
    let target = allowed.join("chosen.csv");
    assert!(!target.exists());
    let mut headers = HeaderMap::new();
    for line in fs::read_to_string(root.join("headers.tsv")).unwrap().lines() {
        let (name,value) = line.split_once('\t').unwrap();
        headers.append(HeaderName::from_bytes(name.as_bytes()).unwrap(),
                       HeaderValue::from_str(value).unwrap());
    }
    assert_eq!(headers.len(),9);
    let meta = Metadata::from_headers(&headers).unwrap();
    meta.verify(&"1".repeat(64)).unwrap();
    assert!(meta.verify(&"2".repeat(64)).is_err());
    let (mut owner,ticket) = SaveOwner::pair(SaveKind::Export);
    let generation = "a".repeat(32);
    let capability = "b".repeat(64);
    let grant = "c".repeat(32);
    let mut wire = Wire::fixture_ready(generation.clone(),capability.clone());
    assert_eq!(wire.save_grant(SaveKind::Export).unwrap(),
               format!("POD1 {generation} {capability} 1 SAVE_GRANT EXPORT\n").into_bytes());
    // Fixture peer acknowledgement, not a live broker or transport.
    assert_eq!(wire.receive(format!("POD1 {generation} 1 SAVE_GRANTED {grant}\n").as_bytes()).unwrap(),
               Some(Reply::Granted));
    owner.granted().unwrap();
    let expected = bytes.clone();
    let chosen = target.clone();
    let allowed_copy = allowed.clone();
    let protected_copy = protected.clone();
    let result = ticket.wait_grant().unwrap().submit(Box::new(move |entered| {
        let payload = dataset_file::validate(meta.format,&meta.filename,meta.version,
            meta.size,&meta.sha256,&bytes)?;
        *entered = true;
        dataset_file::publish_new(&chosen,&payload,1,&[allowed_copy],&[protected_copy])?;
        Ok(NativeReportSave{status:"saved",filename:Some("chosen.csv".into())})
    })).unwrap();
    assert!(!owner.poll(false).unwrap());
    let deadline = Instant::now()+Duration::from_secs(5);
    while !owner.poll(false).unwrap() {
        assert!(Instant::now()<deadline);
        thread::sleep(Duration::from_millis(5));
    }
    assert_eq!(fs::read(&target).unwrap(),expected);
    assert_eq!(fs::read(&source).unwrap(),expected);
    assert_eq!(fs::read_dir(&allowed).unwrap().count(),1);
    assert!(matches!(result.try_recv(),Err(TryRecvError::Empty)));
    assert_eq!(wire.save_release().unwrap(),
        format!("POD1 {generation} {capability} 2 SAVE_RELEASE {grant} SETTLED\n").into_bytes());
    assert!(wire.has_grant());
    assert!(matches!(result.try_recv(),Err(TryRecvError::Empty)));
    assert_eq!(wire.receive(format!("POD1 {generation} 2 SAVE_RELEASED {grant}\n").as_bytes()).unwrap(),
               Some(Reply::Released));
    assert!(!wire.has_grant());
    owner.released().unwrap();
    let outcome=result.recv_timeout(Duration::from_secs(5)).unwrap().unwrap();
    assert_eq!(outcome.status,"saved");
    assert_eq!(outcome.filename.as_deref(),Some("chosen.csv"));
}
'''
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
    need(state["operation"]["id"] == "P4-D1-RAPID-LOCAL-HANDOFF-01" and
         state["operation"]["state"] == "PREPARED", "OPERATION_NOT_PREPARED")
    for p in (ROOT, LOCAL, LOCAL / "desktop"):
        plain(p, True)
    n = 1
    while os.path.lexists(LOCAL / "desktop" / ("handoff-%03d" % n)):
        n += 1
    run = "desktop/handoff-%03d" % n
    work = LOCAL / run
    need(subprocess.run(["git", "check-ignore", "-q", "--", str(work.relative_to(ROOT))],
                        cwd=ROOT).returncode == 0, "WORKSPACE_NOT_IGNORED")
    work.mkdir()
    report = dict(schema=1, scope="LOCAL_SIGNED_NATIVE_SAVE_HANDOFF",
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
        # Stage exact stdlib-only backend signer/ledger modules in the owned test crate.
        py = work / "backend_fixture"
        py.mkdir()
        for name, pin in PY_PINS.items():
            obj = CANDIDATE + ":backend/" + name
            need(git("rev-parse", obj) == pin, "PUBLICATION_SOURCE_PIN")
            raw = subprocess.check_output(["git", "cat-file", "blob", pin], cwd=ROOT, timeout=30)
            need(len(raw) <= 2**20 and blob(raw) == pin, "PUBLICATION_SOURCE_PIN")
            write(py / name, raw)
        write(src / "handoff.rs", HANDOFF.encode())
        fixture = scratch / "handoff"
        fixture.mkdir()
        (fixture / "protected").mkdir()
        (fixture / "exports").mkdir()
        write(fixture / "protected" / "original.csv", PAYLOAD)
        # Load only the exact staged modules, not the application or live database.
        sys.path.insert(0, str(py))
        import export_publication as ledger
        import export_attestation as signer
        from artifact_publication import begin_durable
        need(all(Path(m.__file__).parent == py for m in (
            ledger, signer, sys.modules["artifact_publication"])), "PUBLICATION_SOURCE_PIN")
        pid, op = "a"*32, "b"*32
        db = fixture / "fixture.sqlite3"
        with sqlite3.connect(db) as con:
            con.executescript("CREATE TABLE projects(id TEXT PRIMARY KEY);"
                              "CREATE TABLE quality_versions(project_id TEXT,version INTEGER);"
                              "CREATE TABLE project_lifecycle(project_id TEXT,archived_at TEXT);")
            con.execute("INSERT INTO projects VALUES (?)",(pid,))
            con.execute("INSERT INTO quality_versions VALUES (?,0)",(pid,))
            ledger.ensure_schema(con)
            con.commit()
            begin_durable(con)
            receipt = ledger.insert_intent(con,op,pid,0,"csv")
            digest = hashlib.sha256(PAYLOAD).hexdigest()
            receipt = ledger.advance(con,receipt,"staged",expected_bytes=len(PAYLOAD),sha256=digest)
            for state_name in ("ready","transferring"):
                receipt = ledger.advance(con,receipt,state_name)
            # Fixed synthetic key/session in THIS Python process only; restore immediately.
            variables = {signer.KEY_ENV:"1"*64,"PILOTODIN_DESKTOP_SESSION":"2"*64}
            previous = {k:os.environ.get(k) for k in variables}
            try:
                os.environ.update(variables)
                signed = signer.headers_for_transfer(receipt,"Generated_cleaned_v0.csv",1)
            finally:
                for k,v in previous.items():
                    if v is None:
                        os.environ.pop(k,None)
                    else:
                        os.environ[k]=v
            headers = {**signed,"X-PilotODIN-Dataset-Version":"0","X-PilotODIN-Dataset-Format":"csv",
                "X-PilotODIN-Dataset-Filename":"Generated_cleaned_v0.csv",
                "X-PilotODIN-Export-Size":str(len(PAYLOAD)),
                "X-PilotODIN-Export-SHA256":digest,"X-PilotODIN-Exported-Rows":"1"}
            need(len(headers)==9,"HANDOFF_SIGNER_HEADERS")
            write(fixture/"headers.tsv", "".join(k+"\t"+v+"\n" for k,v in headers.items()).encode("ascii"))
            # Explicit fixture transition, NOT actual HTTP transfer/scratch cleanup evidence.
            receipt=ledger.advance(con,receipt,"released")
            con.commit()
            need(ledger.read(con,op)==receipt and not ledger.pending_page(con),"HANDOFF_FIXTURE_LEDGER")
        mark("handoff_python_signed_receipt")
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
                need(p["name"] == "pilotodin-handoff-probe", "PUBLICATION_DEPENDENCY_SCOPE")
            else:
                need(p["source"] == REGISTRY and any(
                    row[:3] == (p["name"], p["version"], p["source"]) for row in reduced),
                    "PUBLICATION_DEPENDENCY_SCOPE")
                need(not p["name"].startswith(("tauri", "webview2")), "PUBLICATION_DEPENDENCY_SCOPE")
        mark("publication_locked_subset")
        lock_digest = hashlib.sha256((work / "Cargo.lock").read_bytes()).hexdigest()
        stage = "publication_tests"
        print("Running signed native handoff integration test, offline, one compile/test job.", flush=True)
        with (work / "tests.log").open("xb") as log:
            proc = subprocess.run([str(cargo), "test", "--frozen", "--target", TARGET,
                                   "--lib", "handoff::", "--", "--test-threads=1"],
                                  cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240)
        log_path = work / "tests.log"
        with log_path.open("rb") as log:
            log.seek(max(0, log_path.stat().st_size - 65536))
            output = log.read().decode("utf-8", "replace")
        for test in TESTS:
            if re.search(r"(?m)^test handoff::" + test + r" \.\.\. ok\s*$", output):
                mark(test)
        need(proc.returncode == 0 and all(report["checks"].get(t) is True for t in TESTS)
             and re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;", output),
             "PUBLICATION_TEST_FAILURE")
        stage = "publication_settlement"
        dest = fixture / "exports" / "chosen.csv"
        plain(dest, False)
        need(dest.read_bytes() == PAYLOAD and
             (fixture/"protected"/"original.csv").read_bytes() == PAYLOAD and
             [p.name for p in (fixture/"exports").iterdir()] == ["chosen.csv"],
             "HANDOFF_INDEPENDENT_BYTES")
        mark("handoff_independent_bytes")
        need(all(blob((py / name).read_bytes()) == pin for name,pin in PY_PINS.items()),
             "PUBLICATION_SOURCE_CHANGED")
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
        print("RAPID_LOCAL_HANDOFF_RUN", run, flush=True)
        print(json.dumps(report, indent=2), flush=True)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
