"""Publish only allowlisted synthetic summary facts; raw logs never leave the PC."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import rapid_local_engine_diagnostic as diag

REMOTE = "https://github.com/Sonkhe-Shongwe/PilotODIN.git"
REF = "refs/heads/qa/local-evidence"
RUN = re.compile(r"(?:engine/packaged|diagnostics/(?:engine|frozen-import|stat|doctor|cargo-cache|native-incident)|desktop/(?:frontend|native|save-dialog|publication|receipt|handoff))-[0-9]{3,6}")
HEX = re.compile(r"[0-9a-f]{64}")
HEAD = re.compile(r"[0-9a-f]{40}")
CHECKS = {
    "handoff_python_signed_receipt", "signed_payload_owned_save_completion", "handoff_independent_bytes",
    "canonical_metadata_rejects_mismatched_filename_and_bounds", "rejects_duplicate_and_noncanonical_headers", "python_hmac_vector_and_tampering",
    "publication_source_identity", "publication_pinned_toolchain", "publication_locked_subset",
    "rejects_wrong_version_format_size_digest_and_controls", "publication_failures_do_not_clobber_or_certify_uncertain_destination", "new_file_publication_refuses_existing_and_protected_paths",
    "dialog_owned", "filename_readback", "save_button_posted", "returned_expected_path", "independent_new_file_bytes", "fixture_exited", "tracked_source_unchanged",
    "retained_inputs", "isolated_staging", "locked_cache_verified", "pinned_toolchain", "cargo_build", "desktop_binary",
    "native_window_1", "native_window_2", "native_engine_1", "native_engine_2",
    "native_exit_1", "native_exit_2", "native_engine_settled_1", "native_engine_settled_2",
    "native_persistence_1", "native_persistence_2", "owner_ui_1", "owner_ui_2",
    "dependency_check", "existing_dependencies_consistent", "freeze", "retained_executable",
    "source_and_binary_unchanged", "original_source_unchanged", "fresh_catalogue",
    "persisted_catalogue", "synthetic_import_profile", "authenticated_health_1",
    "authenticated_health_2", "desktop_auth_and_cors_1", "desktop_auth_and_cors_2",
    "profile_1", "profile_2", "engine_exit_1", "engine_exit_2",
}
DETAIL_CODES = {
    "Could not process dataset: Dataset publication identity changed": "DATASET_PUBLICATION_IDENTITY_CHANGED",
    "Could not process dataset: Dataset publication bytes changed": "DATASET_PUBLICATION_BYTES_CHANGED",
    "Could not process dataset: Dataset publication digest mismatch": "DATASET_PUBLICATION_DIGEST_MISMATCH",
}
STAGES = {"publication_source", "publication_cache", "publication_resolution", "publication_tests", "publication_settlement", "dialog_setup", "dialog_launch", "dialog_ownership", "dialog_filename", "dialog_save", "dialog_return", "dialog_publication", "dialog_settlement", "doctor_receipt", "locked_registry", "staged_inputs", "standard_cache_config", "pinned_toolchain", "locked_fetch", "offline_metadata", "toolchain_admission", "retained_inputs", "desktop_staging", "cargo_build", "desktop_binary", "native_session_1", "native_session_2", "native_persistence_1", "native_persistence_2", "admission", "builder_discovery", "dependency_check", "freeze", "binary_identity",
          "frozen_engine_smoke", "import", "engine_start_1", "engine_start_2", "health_1",
          "health_2", "catalogue_1", "catalogue_2", "profile_1", "profile_2"}
FAILURES = {"HANDOFF_SIGNER_HEADERS", "HANDOFF_FIXTURE_LEDGER", "HANDOFF_INDEPENDENT_BYTES", "PUBLICATION_SOURCE_PIN", "PUBLICATION_LOCK_REGISTRY", "PUBLICATION_OFFLINE_METADATA", "PUBLICATION_LOCK_DRIFT", "PUBLICATION_DEPENDENCY_SCOPE", "PUBLICATION_TEST_FAILURE", "PUBLICATION_SOURCE_CHANGED", "WINDOWS_POWERSHELL_REQUIRED", "DESTINATION_EXISTS", "FIXTURE_EARLY_EXIT", "FIXTURE_WINDOW_NOT_OBSERVED", "SAVE_DIALOG_NOT_OBSERVED", "AMBIGUOUS_OWNED_DIALOG", "AMBIGUOUS_TOPLEVEL_DIALOG", "NATIVE_CONTROL_OWNERSHIP", "NATIVE_FILENAME_NOT_UNIQUE", "NATIVE_FILENAME_VALUE", "NATIVE_FILENAME_FOCUS_OR_INPUT", "SAVE_RETURN_CLASS_NOT_OBSERVED", "NATIVE_BUTTON_NOT_UNIQUE", "NATIVE_BUTTON_POST", "SAVE_RETURN_NOT_OBSERVED", "SAVE_RETURN_CANCELLED", "SAVE_RETURN_PATH_MISMATCH", "FIXTURE_HOST_FAILURE", "SAVE_PUBLICATION_NOT_OBSERVED", "SAVE_FILE_MISSING", "SAVE_FILE_BYTES", "FIXTURE_CLOSE_UNVERIFIED", "CHECKOUT_CHANGED", "CACHE_RECEIPT_SIZE", "CACHE_RECEIPT_IDENTITY", "DOWNLOAD_DECLINED", "CUSTOM_CARGO_CONFIG_PRESENT", "CARGO_DEPENDENCIES_UNRESOLVED", "DOCTOR_RECEIPT_IDENTITY", "CRATE_SOURCE_CHANGED", "LOCK_BLOB_CHANGED", "LOCK_REGISTRY", "STAGED_LOCK", "LOCK_CHANGED", "TOOL_IDENTITY", "TOOL_VERSION", "TOOL_PAIR", "RUSTUP_MISSING", "PINNED_TOOLCHAIN_UNAVAILABLE", "PINNED_TOOLCHAIN_IDENTITY", "PINNED_TOOLCHAIN_VERSION", "CARGO_BUILD_FAILED", "CARGO_MISSING", "NATIVE_WINDOW_NOT_OBSERVED", "NATIVE_ENGINE_NOT_OBSERVED", "NATIVE_CLOSE_NOT_SETTLED", "NATIVE_ENGINE_NOT_SETTLED", "NATIVE_EXIT_NONZERO", "OWNER_UI_NOT_CONFIRMED", "FRONTEND_RECEIPT_SCOPE", "FRONTEND_RECEIPT_IDENTITY", "FRONTEND_LOCK_IDENTITY", "FRONTEND_MANIFEST_IDENTITY", "FRONTEND_OUTPUT_IDENTITY", "FRONTEND_SOURCE_CHANGED", "ENGINE_OUTPUT_IDENTITY", "ENGINE_SOURCE_CHANGED", "PROJECT_COUNT", "SYNTHETIC_DATASET_SCOPE", "QUALITY_ORIGINAL_STATE", "ORIGINAL_DATA_DIGEST", "REOPEN_IDENTITY", "HTTP_STATUS_422", "ENGINE_SHUTDOWN_UNSETTLED", "ENGINE_READINESS_TIMEOUT",
            "PROBE_PROCESS_FAILED", "NO_EXISTING_COMPLETE_BUILDER", "PROFILE_MISMATCH", "IDENTITY_CHANGED",
            "AttributeError", "RuntimeError", "TimeoutExpired", "ValueError", "OSError"}
SCOPES = {"LOCAL_SIGNED_NATIVE_SAVE_HANDOFF", "LOCAL_NATIVE_DATASET_RECEIPT_TESTS", "LOCAL_NATIVE_DATASET_PUBLICATION_TESTS", "LOCAL_SYNTHETIC_POSITIVE_SAVE_DIALOG", "LOCAL_NATIVE_INTERRUPTION_INSPECTION", "LOCAL_LOCKED_CARGO_PROVISIONING", "LOCAL_BUILD_DOCTOR_OFFLINE", "LOCAL_ISOLATED_NATIVE_SYNTHETIC_DESKTOP", "SYNTHETIC_WINDOWS_STAT_COMPARISON", "LOCAL_DEVELOPMENT_FROZEN_LEGACY_SYNTHETIC", "SOURCE_ENGINE_LEGACY_SYNTHETIC",
          "EXACT_RETAINED_BINARY_FRESH_SYNTHETIC_IMPORT_DIAGNOSTIC"}

def integer(x):
    return type(x) is int and 0 <= x <= 10**12

def project(raw, run):
    # Construct a new object, never redact/copy an arbitrary log or free-form field.
    diag.need(raw.get("scope") in SCOPES, "UNSUPPORTED_SUMMARY_SCOPE")
    diag.need(raw.get("status") in ("PASS", "FAIL"), "SUMMARY_STATUS")
    diag.need(isinstance(raw.get("sourceHead"), str) and HEAD.fullmatch(raw["sourceHead"]), "SUMMARY_HEAD")
    result = {"schema": 1, "run": run, "scope": raw["scope"], "sourceHead": raw["sourceHead"],
              "status": raw["status"], "checks": {}}
    for key in ("durationMs", "importHttpStatus", "cargoExitCode"):
        if integer(raw.get(key)):
            result[key] = raw[key]
    for key in ("nativeDesktopVerified", "releaseQualified", "sourceAndBinaryUnchanged"):
        if type(raw.get(key)) is bool:
            result[key] = raw[key]
    for key, allowed in (("failureStage", STAGES), ("failure", FAILURES)):
        if isinstance(raw.get(key), str):
            result[key] = raw[key] if raw[key] in allowed else "UNCLASSIFIED"
    if raw["scope"] == "LOCAL_SYNTHETIC_POSITIVE_SAVE_DIALOG":
        if raw.get("inputMethod") == "OWNER_MANUAL":
            result["inputMethod"] = "OWNER_MANUAL"
        classes = {"EXPECTED_PATH", "UNCHANGED_DEFAULT", "EXPECTED_NAME_OTHER_DIRECTORY",
                   "DEFAULT_NAME_OTHER_DIRECTORY", "OTHER_NAME_SAME_DIRECTORY", "OTHER_PATH"}
        path_class = raw.get("returnedPathClass")
        if isinstance(path_class, str) and path_class in classes:
            result["returnedPathClass"] = path_class
    detail = raw.get("importDetail")
    if isinstance(detail, str):
        try:
            detail = json.loads(detail)
        except ValueError:
            pass
        result["importDetailCode"] = DETAIL_CODES.get(detail, "UNCLASSIFIED") if isinstance(detail, str) else "UNCLASSIFIED"
    if raw["scope"] == "LOCAL_ISOLATED_NATIVE_SYNTHETIC_DESKTOP":
        if raw.get("rustToolchain") == "1.99.1-x86_64-pc-windows-msvc":
            result["rustToolchain"] = raw["rustToolchain"]
        allowed_cargo = {"RUSTUP_COMPONENT_UNAVAILABLE", "OFFLINE_PACKAGE_UNAVAILABLE",
                         "OFFLINE_DOWNLOAD_REQUIRED", "DEPENDENCY_DOWNLOAD_FAILED", "LOCKFILE_ERROR",
                         "LINKER_ERROR", "NATIVE_LIBRARY_MISSING", "BUILD_SCRIPT_FAILED",
                         "RUST_COMPILE_FAILED", "UNCLASSIFIED"}
        code = raw.get("cargoDetailCode")
        if isinstance(code, str) and code in allowed_cargo:
            result["cargoDetailCode"] = code
        codes = raw.get("rustErrorCodes")
        if isinstance(codes, list):
            result["rustErrorCodes"] = [x for x in codes[:10] if isinstance(x, str) and re.fullmatch(r"E[0-9]{4}", x)]
    if raw["scope"] in ("LOCAL_BUILD_DOCTOR_OFFLINE", "LOCAL_LOCKED_CARGO_PROVISIONING"):
        from rapid_build_doctor import CHECKS as doctor_checks, packages, safe_diagnostic, TC
        if raw.get("rustToolchain") == TC:
            result["rustToolchain"] = TC
        allowed_labels = {"prior_cargo", "cargo-version", "rustc-version", "cargo_metadata",
                          "minimal_default", "minimal_explicit", "minimal_default-execute",
                          "minimal_explicit-execute"}
        if raw["scope"] == "LOCAL_LOCKED_CARGO_PROVISIONING":
            from rapid_local_cargo_cache import CHECKS as doctor_checks, LABELS
            allowed_labels = set(LABELS)
        source = raw.get("doctorDiagnostics", {})
        if isinstance(source, dict):
            public = packages()
            result["doctorDiagnostics"] = {k: safe_diagnostic(v, public) for k,v in source.items()
                                           if k in allowed_labels}
        for k in doctor_checks:
            value = raw.get("checks", {}).get(k)
            if type(value) is bool:
                result["checks"][k] = value
    if raw["scope"] == "LOCAL_ISOLATED_NATIVE_SYNTHETIC_DESKTOP":
        from rapid_build_doctor import packages, safe_diagnostic
        source=raw.get("doctorDiagnostics",{})
        if isinstance(source,dict) and isinstance(source.get("native_cargo"),dict):
            result["doctorDiagnostics"]={"native_cargo":safe_diagnostic(source["native_cargo"],packages())}
    if raw["scope"] == "LOCAL_NATIVE_INTERRUPTION_INSPECTION":
        from rapid_native_incident import CHECKS as incident_checks, SIGNALS
        for k in incident_checks:
            v=raw.get("checks",{}).get(k)
            if type(v) is bool:
                result["checks"][k]=v
        source=raw.get("incidentSignals",{})
        if isinstance(source,dict):
            result["incidentSignals"]={k:source[k] for k in SIGNALS if type(source.get(k)) is bool}
    manifest = raw.get("frontendManifestSha256")
    if raw["scope"] == "LOCAL_ISOLATED_NATIVE_SYNTHETIC_DESKTOP" and isinstance(manifest, str) and HEX.fullmatch(manifest):
        result["frontendManifestSha256"] = manifest
    binary = raw.get("binary", {})
    if not isinstance(binary, dict):
        binary = {}
    digest = raw.get("binarySha256", binary.get("sha256"))
    if isinstance(digest, str) and HEX.fullmatch(digest):
        result["binarySha256"] = digest
    if integer(binary.get("bytes")):
        result["binaryBytes"] = binary["bytes"]
    for name, value in raw.get("checks", {}).items():
        stat_check = raw["scope"] == "SYNTHETIC_WINDOWS_STAT_COMPARISON" and re.fullmatch(r"(builder|live)_(?:(?:created|opened|handle|after)_(?:st_dev|st_ino|st_size|st_mtime_ns|st_ctime_ns|samestat)|digest|python_(?:major|minor|patch))", name)
        if name not in CHECKS and not stat_check:
            continue
        if stat_check and "_python_" in name:
            if isinstance(value, dict) and integer(value.get("value")) and value["value"] <= 255:
                result["checks"][name] = {"value": value["value"]}
            continue
        if type(value) is bool:
            result["checks"][name] = value
        elif isinstance(value, dict):
            # Per-check bounded numeric/boolean fields only; never PID or arbitrary text.
            safe = {k: v for k, v in value.items() if
                    (k in ("readyMs", "rows", "columns", "missing") and integer(v))
                    or (k == "settled" and type(v) is bool)
                    or (k == "exitCode" and type(v) is int and -2**31 <= v < 2**31)}
            if safe:
                result["checks"][name] = safe
    return result

def self_test():
    fake = {"scope": "EXACT_RETAINED_BINARY_FRESH_SYNTHETIC_IMPORT_DIAGNOSTIC",
            "sourceHead": "a"*40, "status": "FAIL", "failureStage": "import",
            "importDetail": json.dumps("Could not process dataset: Dataset publication identity changed"),
            "secret": "PRIVATE-MARKER", "failure": "PRIVATE-MARKER",
            "checks": {"engine_exit_1": {"settled": True, "exitCode": 0, "pid": 123,
                                          "token": "PRIVATE-MARKER"}, "unknown": "PRIVATE-MARKER"}}
    out = project(fake, "diagnostics/frozen-import-001")
    diag.need("PRIVATE-MARKER" not in json.dumps(out) and "pid" not in json.dumps(out)
              and out["importDetailCode"] == "DATASET_PUBLICATION_IDENTITY_CHANGED"
              and out["failure"] == "UNCLASSIFIED"
              and out["checks"]["engine_exit_1"] == {"settled": True, "exitCode": 0}, "SANITIZER_SELF_TEST")
    save = {"scope": "LOCAL_SYNTHETIC_POSITIVE_SAVE_DIALOG", "sourceHead": "b"*40,
            "status": "PASS", "nativeDesktopVerified": False, "releaseQualified": False,
            "checks": {"dialog_owned": True, "filename_readback": True, "save_button_posted": True,
                       "returned_expected_path": True, "independent_new_file_bytes": True,
                       "fixture_exited": True, "tracked_source_unchanged": True,
                       "secret": "PRIVATE-MARKER"}}
    saved = project(save, "desktop/save-dialog-001")
    diag.need(RUN.fullmatch("desktop/save-dialog-001") and len(saved["checks"]) == 7
              and saved["checks"]["independent_new_file_bytes"] is True
              and saved["nativeDesktopVerified"] is False
              and "PRIVATE-MARKER" not in json.dumps(saved), "SAVE_SANITIZER_SELF_TEST")
    save["returnedPathClass"] = "UNCHANGED_DEFAULT"
    diag.need(project(save, "desktop/save-dialog-002")["returnedPathClass"] == "UNCHANGED_DEFAULT",
              "SAVE_CLASS_ALLOWLIST_SELF_TEST")
    save["returnedPathClass"] = "PRIVATE-MARKER"
    diag.need("returnedPathClass" not in project(save, "desktop/save-dialog-002"),
              "SAVE_CLASS_PRIVACY_SELF_TEST")
    save["inputMethod"] = "OWNER_MANUAL"
    diag.need(project(save, "desktop/save-dialog-003")["inputMethod"] == "OWNER_MANUAL",
              "SAVE_MANUAL_SCOPE_SELF_TEST")
    save["inputMethod"] = "PRIVATE-MARKER"
    diag.need("inputMethod" not in project(save, "desktop/save-dialog-003"),
              "SAVE_MANUAL_PRIVACY_SELF_TEST")
    print("RAPID_EVIDENCE_SANITIZER_PASS", flush=True)

def git(*args, data=None):
    env = os.environ.copy()
    env.update(GIT_AUTHOR_NAME="PilotODIN Local Evidence", GIT_AUTHOR_EMAIL="pilotodin-evidence@localhost",
               GIT_COMMITTER_NAME="PilotODIN Local Evidence", GIT_COMMITTER_EMAIL="pilotodin-evidence@localhost")
    return subprocess.check_output(["git", *args], input=data, cwd=diag.ROOT, env=env, timeout=120).decode("utf-8").strip()

def publish(payload, digest):
    # Evidence-only branch, no checkout or changes to the development worktree.
    remote = git("ls-remote", "--refs", REMOTE, REF)
    parent = None
    entries = []
    if remote:
        parts = remote.split()
        diag.need(len(parts) == 2 and HEAD.fullmatch(parts[0]) and parts[1] == REF, "EVIDENCE_REMOTE_REF")
        parent = parts[0]
        git("fetch", "--no-tags", REMOTE, REF)
        diag.need(git("rev-parse", "FETCH_HEAD") == parent, "EVIDENCE_REMOTE_CHANGED")
        listing = git("ls-tree", parent)
        entries = listing.splitlines() if listing else []
        diag.need(len(entries) < 2000 and all(re.fullmatch(r"100644 blob [0-9a-f]{40}\tevidence-[0-9a-f]{64}\.json", x)
                                             for x in entries), "EVIDENCE_TREE_SCOPE")
    name = "evidence-" + digest + ".json"
    blob = git("hash-object", "-w", "--stdin", data=payload)
    row = "100644 blob " + blob + "\t" + name
    matching = [x for x in entries if x.endswith("\t" + name)]
    if matching:
        diag.need(matching == [row], "EVIDENCE_DIGEST_COLLISION")
        print("RAPID_EVIDENCE_ALREADY_PUBLISHED", parent, name, flush=True)
        return
    tree = git("mktree", data=("\n".join(entries + [row]) + "\n").encode())
    args = ["-c", "commit.gpgsign=false", "commit-tree", tree]
    if parent:
        args += ["-p", parent]
    commit = git(*args, data=b"Publish reviewed synthetic diagnostic summary\n")
    # Normal non-force push rejects a concurrent incompatible update.
    subprocess.run(["git", "push", REMOTE, commit + ":" + REF], cwd=diag.ROOT, check=True, timeout=120)
    diag.need(git("ls-remote", "--refs", REMOTE, REF) == commit + "\t" + REF, "PUBLISH_RECONCILE_REQUIRED")
    print("RAPID_EVIDENCE_PUBLISHED", commit, name, flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    diag.need(os.name == "nt" and HEAD.fullmatch(args.expected_head), "WINDOWS_HEAD")
    diag.need(diag.git("rev-parse", "HEAD") == args.expected_head, "HEAD_MISMATCH")
    diag.need(diag.git("branch", "--show-current") == "feature/live-dev-workspace-20261023", "BRANCH")
    diag.need(not diag.git("status", "--porcelain"), "WORKTREE_NOT_CLEAN")
    diag.need(RUN.fullmatch(args.run), "RUN_SCOPE")
    self_test()
    path = diag.LOCAL
    diag.plain_dir(path)
    for part in args.run.split("/"):
        path = path / part
        diag.plain_dir(path)
    source = path / "summary.json"
    info = source.lstat()
    diag.need(source.is_file() and not source.is_symlink() and not getattr(info, "st_file_attributes", 0) & 0x400
              and info.st_size <= 65536, "SUMMARY_FILE_SCOPE")
    raw = json.loads(source.read_text(encoding="utf-8"))
    result = project(raw, args.run)
    # Confirm the claimed source is in the current history, without running it.
    subprocess.run(["git", "merge-base", "--is-ancestor", result["sourceHead"], args.expected_head],
                   cwd=diag.ROOT, check=True, timeout=30)
    payload = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    digest = hashlib.sha256(payload).hexdigest()
    print(payload.decode(), end="", flush=True)
    print("RAPID_EVIDENCE_PREVIEW_SHA256", digest, flush=True)
    if not args.publish:
        print("RAPID_EVIDENCE_PREVIEW_ONLY", flush=True)
        return
    print("Public GitHub evidence branch. Only the preview above will be published.", flush=True)
    if input("Publish this exact preview to public GitHub? [y/N]: ").strip().lower() != "y":
        print("RAPID_EVIDENCE_NOT_PUBLISHED", flush=True)
        return
    publish(payload, digest)

if __name__ == "__main__":
    main()
