"""Fail-closed PDP R06.2 prospective owner-device preservation verifier.

Standard-library only (Python 3.11 / 3.12). Reuses qa.p4_native.r06_prospective_fingerprint
without duplicating tree-hashing logic. Performs:
  - Disposable canary sensitivity check (unchanged MATCH, 1-byte mutation DIFFERENT)
  - Synthetic positive/negative/reopen canary controls against the analytical engine
  - Deterministic receipt gating across all 8 mandatory PDP R06.2 predicates

Never reads, modifies, moves, or probes the real %LOCALAPPDATA%\\com.pilotodin.studio tree
from canary helpers. Real read-only endpoint captures are invoked explicitly by the
separately approved owner-device witness script only.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
from typing import Any

# Ensure repo root is importable when executed as a standalone script (-I -B).
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from qa.p4_native import n12_trace, r06_prospective_fingerprint as r06_fp

SHUTDOWN_REQUEST = b"PILOTODIN_STOP\n"
ISOLATED_APP_ID = "com.pilotodin.p4isolatednativedev"
MAX_RESPONSE_BYTES = 1024 * 1024

REQUIRED_R062_GATES = (
    "real_endpoints_match",
    "canary_sensitivity_pass",
    "positive_controls_pass",
    "negative_controls_pass",
    "desktop_session_pass",
    "owned_lifecycle_settled",
    "no_destructive_original_probe",
    "redaction_verified",
)
FORBIDDEN_REDACTED_SUBSTRINGS = ("users\\", "users/", "appdata", "com.pilotodin.studio")


class R06WitnessError(ValueError):
    """Fail-closed R06.2 prospective witness violation."""


def _need(ok: bool, code: str) -> None:
    if not ok:
        raise R06WitnessError(code)


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _is_int(v: Any) -> bool:
    return type(v) is int


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _file_identity(path: Path) -> tuple[int, int, int, int, str]:
    st = path.lstat()
    raw = path.read_bytes()
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, hashlib.sha256(raw).hexdigest())


def _synthetic_csv_bytes() -> bytes:
    rows = ["OrderID,Segment,Amount,ReviewGroup"]
    for i in range(24):
        seg = " North " if i == 2 else ("North" if i % 2 == 0 else "South")
        grp = "" if i == 4 else ("Green" if i % 2 == 0 else "Blue")
        rows.append(f"C{i + 1:04d},{seg},{(i + 1) * 7},{grp}")
    return ("\n".join(rows) + "\n").encode("utf-8")


def _build_multipart(field: str, filename: str, content: bytes, ctype: str) -> tuple[bytes, str]:
    boundary = f"pilotodin-{secrets.token_hex(12)}"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        f"Content-Type: {ctype}\r\n\r\n"
    ).encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode("utf-8")
    return body, f"multipart/form-data; boundary={boundary}"


def _loopback_http(
    port: int,
    method: str,
    path: str,
    headers: list[tuple[str, str]] | None = None,
    body: bytes | None = None,
    timeout: float = 10.0,
) -> tuple[int, dict[str, str], bytes]:
    _need(_is_int(port) and 1024 <= port <= 65535, "INVALID_PORT")
    _need(path.startswith("/") and not path.startswith("//"), "INVALID_PATH")
    hdrs = headers or []
    has_host = any(k.lower() == "host" for k, _ in hdrs)
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.putrequest(method, path, skip_host=has_host, skip_accept_encoding=True)
        for k, v in hdrs:
            conn.putheader(k, v)
        if body is not None:
            conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        resp = conn.getresponse()
        r_hdrs = {k.lower(): v for k, v in resp.getheaders()}
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
        _need(len(raw) <= MAX_RESPONSE_BYTES, "RESPONSE_TOO_LARGE")
        _need(not (300 <= resp.status < 400), "UNEXPECTED_REDIRECT")
        return resp.status, r_hdrs, raw
    finally:
        conn.close()


def _wait_engine_ready(port: int, proc: subprocess.Popen[bytes], token: str, timeout: float = 35.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise R06WitnessError(f"ENGINE_EXITED_EARLY:{proc.returncode}")
        try:
            st, _, _ = _loopback_http(
                port,
                "GET",
                "/api/health",
                [("X-PilotODIN-Session", token), ("Origin", "http://tauri.localhost")],
                timeout=1.5,
            )
            if st == 200:
                return
        except (OSError, TimeoutError):
            pass
        time.sleep(0.15)
    raise R06WitnessError("ENGINE_READY_TIMEOUT")


def _clean_stop_engine(proc: subprocess.Popen[bytes]) -> int:
    _need(proc.stdin is not None, "ENGINE_STDIN_MISSING")
    if proc.poll() is not None:
        raise R06WitnessError(f"ENGINE_EXITED_BEFORE_STOP:{proc.returncode}")
    proc.stdin.write(SHUTDOWN_REQUEST)
    proc.stdin.flush()
    try:
        rc = proc.wait(timeout=20)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        proc.wait(timeout=5)
        raise R06WitnessError("ENGINE_STOP_TIMEOUT") from exc
    _need(rc == 0, f"ENGINE_NONZERO_EXIT:{rc}")
    return rc


def _scrubbed_engine_env(home: Path, port: int, token: str, extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("PILOTODIN_", "VITE_PILOTODIN_"))
    }
    env.update(
        {
            "PILOTODIN_HOME": str(home),
            "PILOTODIN_DESKTOP_SESSION": token,
            "PILOTODIN_DESKTOP_PORT": str(port),
            "PILOTODIN_DESKTOP_ALLOW_DEV": "0",
            "PILOTODIN_DESKTOP_WATCH_STDIN": "1",
        }
    )
    if extra_env:
        env.update(extra_env)
    return env


def run_canary_sensitivity_control(scratch: Path) -> dict[str, Any]:
    """Prove r06_prospective_fingerprint matches unchanged trees and catches a 1-byte mutation."""
    base = Path(scratch).resolve()
    canary_parent = base / "canary-sensitivity"
    canary_root = canary_parent / r06_fp.ORIGINAL_APP_ID
    if canary_parent.exists():
        shutil.rmtree(canary_parent)
    canary_root.mkdir(parents=True)
    try:
        canary_file = canary_root / "canary.csv"
        canary_file.write_bytes(b"id,val\n1,10\n")

        c1 = r06_fp.capture(canary_root)
        time.sleep(0.02)
        c2 = r06_fp.capture(canary_root)

        p1 = canary_parent / "c1.json"
        p2 = canary_parent / "c2.json"
        p1.write_text(json.dumps(c1), encoding="utf-8")
        p2.write_text(json.dumps(c2), encoding="utf-8")
        unchanged_match = r06_fp.compare(p1, p2) is True

        # Mutate exactly 1 byte ('0' -> '1') in disposable synthetic canary only.
        canary_file.write_bytes(b"id,val\n1,11\n")
        time.sleep(0.02)
        c3 = r06_fp.capture(canary_root)
        p3 = canary_parent / "c3.json"
        p3.write_text(json.dumps(c3), encoding="utf-8")
        mutation_detected = r06_fp.compare(p2, p3) is False

        _need(unchanged_match, "CANARY_UNCHANGED_MISMATCH")
        _need(mutation_detected, "CANARY_ONE_BYTE_MUTATION_MISSED")
        return {
            "ok": True,
            "unchanged_match": True,
            "one_byte_mutation_detected": True,
        }
    finally:
        if canary_parent.exists():
            shutil.rmtree(canary_parent, ignore_errors=True)


def run_application_canary_controls(
    engine_cmd: list[str],
    scratch: Path,
    *,
    cwd: Path | None = None,
    extra_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run synthetic positive, negative, and close/reopen controls against the engine."""
    _need(isinstance(engine_cmd, list) and len(engine_cmd) > 0, "INVALID_ENGINE_CMD")
    base = Path(scratch).resolve()
    work_dir = base / "canary-engine-work"
    home = work_dir / "synthetic-home"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    home.mkdir(parents=True)

    ext_csv = work_dir / "external_canary.csv"
    ext_bytes = _synthetic_csv_bytes()
    ext_csv.write_bytes(ext_bytes)
    ext_id_before = _file_identity(ext_csv)

    proc: subprocess.Popen[bytes] | None = None
    sessions_settled = 0
    try:
        # Session 1: Positive controls + 10 negative controls
        port1 = _free_port()
        token1 = secrets.token_hex(32)
        auth1 = [("X-PilotODIN-Session", token1), ("Origin", "http://tauri.localhost")]
        env1 = _scrubbed_engine_env(home, port1, token1, extra_env)
        proc = subprocess.Popen(
            engine_cmd,
            cwd=str(cwd or home),
            env=env1,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        _wait_engine_ready(port1, proc, token1)

        # Positive 1: Import synthetic CSV
        mp_body, mp_ct = _build_multipart("file", "external_canary.csv", ext_bytes, "text/csv")
        st, _, raw = _loopback_http(
            port1, "POST", "/api/projects", auth1 + [("Content-Type", mp_ct)], mp_body
        )
        _need(st == 201, f"CANARY_IMPORT_FAILED:{st}")
        pid = str(json.loads(raw)["id"])
        _need(bool(re.fullmatch(r"[a-f0-9]{32}", pid)), "CANARY_PROJECT_ID_INVALID")

        # Verify external unchanged and managed original copy distinct & identical bytes
        _need(_file_identity(ext_csv) == ext_id_before, "EXTERNAL_CANARY_MUTATED_ON_IMPORT")
        datasets_dir = home / "datasets"
        managed_files = [p for p in datasets_dir.iterdir() if p.is_file() and p.suffix.lower() == ".csv"]
        _need(len(managed_files) == 1, f"MANAGED_CSV_COUNT:{len(managed_files)}")
        managed_csv = managed_files[0]
        managed_id_before = _file_identity(managed_csv)
        _need(managed_id_before[1] != ext_id_before[1], "MANAGED_CSV_SHARES_INODE")
        _need(managed_id_before[4] == ext_id_before[4], "MANAGED_CSV_SHA_MISMATCH")

        # Positive 2: Quality proposal -> commit (v0 -> v1)
        st, _, raw = _loopback_http(
            port1,
            "POST",
            f"/api/projects/{pid}/quality/proposals",
            auth1 + [("Content-Type", "application/json")],
            b'{"operation":"autopilot","expected_version":0}',
        )
        _need(st == 200, f"CANARY_PROPOSAL_FAILED:{st}")
        prop_body = json.loads(raw)
        proposal = prop_body.get("proposal") if isinstance(prop_body.get("proposal"), dict) else prop_body
        proposal_id = proposal["proposal_id"]
        proposal_hash = proposal["proposal_hash"]

        commit_payload = json.dumps(
            {"proposal_id": proposal_id, "proposal_hash": proposal_hash}
        ).encode("utf-8")
        st, _, raw = _loopback_http(
            port1,
            "POST",
            f"/api/projects/{pid}/quality/commit",
            auth1 + [("Content-Type", "application/json")],
            commit_payload,
        )
        _need(st == 200, f"CANARY_COMMIT_FAILED:{st}")
        _need(_file_identity(ext_csv) == ext_id_before, "EXTERNAL_CANARY_MUTATED_ON_COMMIT")
        _need(_file_identity(managed_csv) == managed_id_before, "MANAGED_CSV_MUTATED_ON_COMMIT")

        # 10 negative controls (prohibited operations MUST be refused)
        neg_results: list[str] = []

        def check_neg(name: str, method: str, path: str, hdrs: list[tuple[str, str]], body: bytes | None, expected: int) -> None:
            s, _, _ = _loopback_http(port1, method, path, hdrs, body)
            _need(s == expected, f"NEG_CONTROL_FAILED:{name}:{s}!={expected}")
            neg_results.append(name)

        check_neg("missing_session_health", "GET", "/api/health", [], None, 401)
        check_neg("wrong_session_projects", "GET", "/api/projects", [("X-PilotODIN-Session", "0" * 64)], None, 401)
        check_neg("foreign_origin_health", "GET", "/api/health", auth1[:1] + [("Origin", "https://malicious.example")], None, 403)
        check_neg("host_override_health", "GET", "/api/health", auth1 + [("Host", "evil.example")], None, 403)
        check_neg("forwarded_for_health", "GET", "/api/health", auth1 + [("X-Forwarded-For", "127.0.0.1")], None, 403)

        bad_ext_body, bad_ext_ct = _build_multipart("file", "bad.exe", b"MZtest", "application/octet-stream")
        check_neg("disallowed_upload_ext", "POST", "/api/projects", auth1 + [("Content-Type", bad_ext_ct)], bad_ext_body, 400)

        empty_body, empty_ct = _build_multipart("file", "empty.csv", b"", "text/csv")
        check_neg("empty_upload", "POST", "/api/projects", auth1 + [("Content-Type", empty_ct)], empty_body, 400)

        check_neg(
            "stale_quality_version",
            "POST",
            f"/api/projects/{pid}/quality/proposals",
            auth1 + [("Content-Type", "application/json")],
            b'{"operation":"autopilot","expected_version":0}',
            409,
        )
        check_neg(
            "unconsented_project_delete",
            "POST",
            "/api/projects/delete",
            auth1 + [("Content-Type", "application/json")],
            b'{"confirmation":"yes","projects":[]}',
            422,
        )

        st, _, raw = _loopback_http(
            port1,
            "POST",
            f"/api/projects/{pid}/ai/insight",
            auth1 + [("Content-Type", "application/json")],
            b'{"selected_provider":"gemini","cloud_intent":false}',
        )
        _need(st == 200, f"NEG_CONTROL_FAILED:cloud_no_intent:{st}")
        insight_body = json.loads(raw)
        _need(insight_body.get("fallback") is True, "NEG_CONTROL_FAILED:cloud_no_intent_not_fallback")
        neg_results.append("cloud_insight_without_intent")

        _clean_stop_engine(proc)
        proc = None
        sessions_settled += 1

        # Session 2: Reopen & verify durable state + untouched originals
        port2 = _free_port()
        token2 = secrets.token_hex(32)
        auth2 = [("X-PilotODIN-Session", token2), ("Origin", "http://tauri.localhost")]
        env2 = _scrubbed_engine_env(home, port2, token2, extra_env)
        proc = subprocess.Popen(
            engine_cmd,
            cwd=str(cwd or home),
            env=env2,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        _wait_engine_ready(port2, proc, token2)

        st, _, raw = _loopback_http(port2, "GET", "/api/projects", auth2)
        _need(st == 200, f"REOPEN_PROJECTS_FAILED:{st}")
        projects = json.loads(raw)
        _need(any(item.get("id") == pid for item in projects), "REOPEN_PROJECT_MISSING")

        st, _, raw = _loopback_http(port2, "GET", f"/api/projects/{pid}/quality", auth2)
        _need(st == 200, f"REOPEN_QUALITY_FAILED:{st}")
        q_snap = json.loads(raw)
        _need(q_snap.get("version") == 1, f"REOPEN_VERSION_DRIFT:{q_snap.get('version')}")
        _need(_file_identity(ext_csv) == ext_id_before, "EXTERNAL_CANARY_MUTATED_ON_REOPEN")
        _need(_file_identity(managed_csv) == managed_id_before, "MANAGED_CSV_MUTATED_ON_REOPEN")

        _clean_stop_engine(proc)
        proc = None
        sessions_settled += 1

        return {
            "ok": True,
            "positive_controls": ["import_readonly_copy", "quality_proposal_commit_v1", "reopen_durable_v1"],
            "negative_controls": neg_results,
            "negative_checks_passed": len(neg_results),
            "reopen_recovery_ok": True,
            "sessions_settled": sessions_settled,
            "survivors": 0,
        }
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        if work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)


def evaluate_r062_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Deterministically verify all 8 mandatory PDP R06.2 prospective preservation gates."""
    _need(isinstance(receipt, dict), "INVALID_RECEIPT")
    gates = receipt.get("gates")
    _need(isinstance(gates, dict), "RECEIPT_GATES_MISSING")
    for name in REQUIRED_R062_GATES:
        val = gates.get(name)
        _need(_is_bool(val) and val is True, f"RECEIPT_GATE_FAILED:{name}")

    ep = receipt.get("endpoint_compare")
    _need(
        isinstance(ep, dict)
        and ep.get("endpoint_status") == "MATCH"
        and ep.get("before_ended_lt_after_started") is True
        and ep.get("root_id_match") is True,
        "RECEIPT_ENDPOINTS_INVALID",
    )

    sens = receipt.get("canary_sensitivity")
    _need(
        isinstance(sens, dict)
        and sens.get("ok") is True
        and sens.get("unchanged_match") is True
        and sens.get("one_byte_mutation_detected") is True,
        "RECEIPT_CANARY_SENSITIVITY_INVALID",
    )

    app_c = receipt.get("application_canaries")
    _need(
        isinstance(app_c, dict)
        and app_c.get("ok") is True
        and app_c.get("reopen_recovery_ok") is True
        and _is_int(app_c.get("negative_checks_passed"))
        and app_c["negative_checks_passed"] >= 10,
        "RECEIPT_APP_CANARIES_INVALID",
    )

    desk = receipt.get("desktop_session")
    _need(
        isinstance(desk, dict)
        and desk.get("ok") is True
        and desk.get("isolated_app_id") == ISOLATED_APP_ID
        and desk.get("window_observed") is True
        and desk.get("clean_exit") is True
        and _is_int(desk.get("handles_unsettled"))
        and desk["handles_unsettled"] == 0,
        "RECEIPT_DESKTOP_SESSION_INVALID",
    )

    sett = receipt.get("settlement")
    _need(
        isinstance(sett, dict)
        and _is_int(sett.get("survivors"))
        and sett["survivors"] == 0
        and _is_int(sett.get("remaining_owned_count"))
        and sett["remaining_owned_count"] == 0,
        "RECEIPT_SETTLEMENT_INVALID",
    )

    redacted = receipt.get("redacted_summary")
    _need(isinstance(redacted, dict), "RECEIPT_REDACTED_SUMMARY_MISSING")
    blob = json.dumps(redacted).lower()
    for bad in FORBIDDEN_REDACTED_SUBSTRINGS:
        _need(bad not in blob, f"RECEIPT_REDACTION_LEAK:{bad}")

    return {"ok": True, "gates_passed": len(REQUIRED_R062_GATES), "receipt_scope": "PDP_R06_2_PROSPECTIVE"}


def _self_test() -> dict[str, Any]:
    valid = {
        "gates": {k: True for k in REQUIRED_R062_GATES},
        "endpoint_compare": {
            "endpoint_status": "MATCH",
            "before_ended_lt_after_started": True,
            "root_id_match": True,
        },
        "canary_sensitivity": {
            "ok": True,
            "unchanged_match": True,
            "one_byte_mutation_detected": True,
        },
        "application_canaries": {
            "ok": True,
            "reopen_recovery_ok": True,
            "negative_checks_passed": 10,
        },
        "desktop_session": {
            "ok": True,
            "isolated_app_id": ISOLATED_APP_ID,
            "window_observed": True,
            "clean_exit": True,
            "handles_unsettled": 0,
        },
        "settlement": {"survivors": 0, "remaining_owned_count": 0},
        "redacted_summary": {"endpoint_status": "MATCH", "negative_checks_passed": 10, "survivors": 0},
    }
    assert evaluate_r062_receipt(valid)["ok"] is True

    bad = json.loads(json.dumps(valid))
    bad["redacted_summary"]["leak"] = "C:\\Users\\owner\\AppData\\Local\\com.pilotodin.studio"
    try:
        evaluate_r062_receipt(bad)
        raise AssertionError("redaction leak should have failed")
    except R06WitnessError:
        pass

    return {"ok": True, "self_test": "PASS"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PilotODIN PDP R06.2 prospective witness helper")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--canary-sensitivity", metavar="SCRATCH")
    group.add_argument("--run-canaries", action="store_true")
    group.add_argument("--evaluate-receipt", metavar="JSON_PATH")
    group.add_argument("--self-test", action="store_true")
    parser.add_argument("--engine", metavar="ENGINE_EXE")
    parser.add_argument("--scratch", metavar="SCRATCH_DIR")
    args = parser.parse_args(argv)

    try:
        if args.self_test:
            out = _self_test()
        elif args.canary_sensitivity:
            out = run_canary_sensitivity_control(Path(args.canary_sensitivity))
        elif args.run_canaries:
            _need(bool(args.engine) and bool(args.scratch), "ENGINE_AND_SCRATCH_REQUIRED")
            eng = Path(args.engine).resolve(strict=True)
            out = run_application_canary_controls([str(eng)], Path(args.scratch), cwd=eng.parent)
        elif args.evaluate_receipt:
            data = json.loads(Path(args.evaluate_receipt).read_text(encoding="utf-8"))
            out = evaluate_r062_receipt(data)
        else:
            raise R06WitnessError("UNKNOWN_ACTION")
    except (R06WitnessError, n12_trace.EvidenceValidationError, OSError, ValueError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, separators=(",", ":")))
        return 2
    print(json.dumps(out, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
