"""Tests for qa.p4_production_kit.r06_prospective_witness (PDP R06.2 / P4 Package 10).

Never reads, scans, or modifies real %LOCALAPPDATA%\\com.pilotodin.studio.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import sys
import time

import pytest

from qa.p4_production_kit import r06_prospective_witness as rw

ROOT = Path(__file__).resolve().parents[1]


def _valid_receipt() -> dict:
    return {
        "gates": {k: True for k in rw.REQUIRED_R062_GATES},
        "endpoint_compare": {
            "endpoint_status": "MATCH",
            "before_ended_lt_after_started": True,
            "root_id_match": True,
            "data_subtree_match": True,
            "data_unreadable_files": 0,
            "acl_restricted_webview_files": 0,
            "acl_restricted_webview_dirs": 0,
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
            "isolated_app_id": rw.ISOLATED_APP_ID,
            "window_observed": True,
            "clean_exit": True,
            "handles_unsettled": 0,
        },
        "settlement": {"survivors": 0, "remaining_owned_count": 0},
        "redacted_summary": {
            "endpoint_status": "MATCH",
            "negative_checks_passed": 10,
            "survivors": 0,
        },
    }


def test_canary_sensitivity_control_detects_one_byte_mutation(tmp_path):
    res = rw.run_canary_sensitivity_control(tmp_path)
    assert res == {
        "ok": True,
        "unchanged_match": True,
        "one_byte_mutation_detected": True,
    }
    assert not (tmp_path / "canary-sensitivity").exists()


def test_application_canary_controls_against_real_desktop_runner(tmp_path):
    py_path = str(ROOT) + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
    res = rw.run_application_canary_controls(
        [sys.executable, "-B", "-m", "backend.desktop_runner"],
        tmp_path,
        cwd=ROOT,
        extra_env={"PYTHONPATH": py_path},
    )
    assert res["ok"] is True
    assert res["reopen_recovery_ok"] is True
    assert res["sessions_settled"] == 2
    assert res["survivors"] == 0
    assert res["negative_checks_passed"] == 10
    assert not (tmp_path / "canary-engine-work").exists()


def test_evaluate_r062_receipt_positive_and_all_gate_negatives():
    valid = _valid_receipt()
    assert rw.evaluate_r062_receipt(valid)["ok"] is True

    for gate in rw.REQUIRED_R062_GATES:
        tampered = copy.deepcopy(valid)
        tampered["gates"][gate] = False
        with pytest.raises(rw.R06WitnessError, match=f"RECEIPT_GATE_FAILED:{gate}"):
            rw.evaluate_r062_receipt(tampered)

        tampered_int = copy.deepcopy(valid)
        tampered_int["gates"][gate] = 1
        with pytest.raises(rw.R06WitnessError, match=f"RECEIPT_GATE_FAILED:{gate}"):
            rw.evaluate_r062_receipt(tampered_int)

    bad_ep = copy.deepcopy(valid)
    bad_ep["endpoint_compare"]["endpoint_status"] = "DIFFERENT"
    with pytest.raises(rw.R06WitnessError, match="RECEIPT_ENDPOINTS_INVALID"):
        rw.evaluate_r062_receipt(bad_ep)

    bad_data_match = copy.deepcopy(valid)
    bad_data_match["endpoint_compare"]["data_subtree_match"] = False
    with pytest.raises(rw.R06WitnessError, match="RECEIPT_ENDPOINTS_INVALID"):
        rw.evaluate_r062_receipt(bad_data_match)

    bad_data_unread = copy.deepcopy(valid)
    bad_data_unread["endpoint_compare"]["data_unreadable_files"] = 1
    with pytest.raises(rw.R06WitnessError, match="RECEIPT_ENDPOINTS_INVALID"):
        rw.evaluate_r062_receipt(bad_data_unread)

    bad_neg = copy.deepcopy(valid)
    bad_neg["application_canaries"]["negative_checks_passed"] = 9
    with pytest.raises(rw.R06WitnessError, match="RECEIPT_APP_CANARIES_INVALID"):
        rw.evaluate_r062_receipt(bad_neg)

    bad_app = copy.deepcopy(valid)
    bad_app["desktop_session"]["isolated_app_id"] = "com.pilotodin.studio"
    with pytest.raises(rw.R06WitnessError, match="RECEIPT_DESKTOP_SESSION_INVALID"):
        rw.evaluate_r062_receipt(bad_app)

    bad_surv = copy.deepcopy(valid)
    bad_surv["settlement"]["survivors"] = 1
    with pytest.raises(rw.R06WitnessError, match="RECEIPT_SETTLEMENT_INVALID"):
        rw.evaluate_r062_receipt(bad_surv)

    bad_leak = copy.deepcopy(valid)
    bad_leak["redacted_summary"]["note"] = r"C:\Users\alice\AppData\Local\com.pilotodin.studio"
    with pytest.raises(rw.R06WitnessError, match="RECEIPT_REDACTION_LEAK"):
        rw.evaluate_r062_receipt(bad_leak)


def test_self_test_passes():
    assert rw._self_test() == {"ok": True, "self_test": "PASS"}


def _win_perm_error(path: Path, winerror: int) -> PermissionError:
    err = PermissionError(13, "Access is denied", str(path))
    err.winerror = winerror
    return err


def test_pdp_real_tree_handles_ebwebview_access_denied_and_rejects_data_unreadable(tmp_path, monkeypatch):
    root = tmp_path / "com.pilotodin.studio"
    data_file = root / "data" / "project.csv"
    locked_file = root / "EBWebView" / "Default" / "locked.bin"
    locked_dir = root / "EBWebView" / "LockedDir"
    data_file.parent.mkdir(parents=True)
    locked_file.parent.mkdir(parents=True)
    locked_dir.mkdir(parents=True)
    data_file.write_bytes(b"a,b\n1,2\n")
    locked_file.write_bytes(b"secret-cache")

    orig_open = Path.open
    orig_iterdir = Path.iterdir
    blocked_targets: dict[Path, int | None] = {locked_file.resolve(): None}  # simulate Python CRT winerror=None
    blocked_dirs: dict[Path, int] = {locked_dir.resolve(): 5}

    def fake_open(self, mode="r", *args, **kwargs):
        if mode == "rb" and self.resolve() in blocked_targets:
            raise _win_perm_error(self, blocked_targets[self.resolve()])
        return orig_open(self, mode, *args, **kwargs)

    def fake_iterdir(self):
        if self.resolve() in blocked_dirs:
            raise _win_perm_error(self, blocked_dirs[self.resolve()])
        return orig_iterdir(self)

    monkeypatch.setattr(Path, "open", fake_open)
    monkeypatch.setattr(Path, "iterdir", fake_iterdir)
    confirm_calls: list[int | None] = []

    def fake_confirm(entry: Path, exc: PermissionError) -> None:
        winerr = getattr(exc, "winerror", None)
        assert winerr in (None, 5)
        confirm_calls.append(winerr)

    monkeypatch.setattr(rw, "_confirm_win32_access_denied", fake_confirm)

    c1 = rw.capture_pdp_real_tree(root)
    time.sleep(0.02)
    c2 = rw.capture_pdp_real_tree(root)
    p1 = tmp_path / "c1.json"
    p2 = tmp_path / "c2.json"
    p1.write_text(json.dumps(c1), encoding="utf-8")
    p2.write_text(json.dumps(c2), encoding="utf-8")

    same = rw.compare_pdp_real_tree(p1, p2)
    assert same["endpoint_status"] == "MATCH"
    assert same["data_subtree_match"] is True
    assert same["data_unreadable_files"] == 0
    assert same["acl_restricted_webview_files"] == 1
    assert same["acl_restricted_webview_dirs"] == 1
    assert same["data_files"] == 1
    assert len(confirm_calls) == 8  # 2 double-scans * (1 dir + 1 file)

    # Mutate locked EBWebView file metadata/size -> DIFFERENT.
    blocked_targets.clear()
    locked_file.write_bytes(b"secret-cache-mutated!")
    blocked_targets[locked_file.resolve()] = 5
    time.sleep(0.02)
    c3 = rw.capture_pdp_real_tree(root)
    p3 = tmp_path / "c3.json"
    p3.write_text(json.dumps(c3), encoding="utf-8")
    diff_locked = rw.compare_pdp_real_tree(p2, p3)
    assert diff_locked["endpoint_status"] == "DIFFERENT"
    assert diff_locked["data_subtree_match"] is True

    # Mutate data/project.csv by 1 byte -> DIFFERENT and data_subtree_match=False.
    data_file.write_bytes(b"a,b\n1,3\n")
    time.sleep(0.02)
    c4 = rw.capture_pdp_real_tree(root)
    p4 = tmp_path / "c4.json"
    p4.write_text(json.dumps(c4), encoding="utf-8")
    diff_data = rw.compare_pdp_real_tree(p3, p4)
    assert diff_data["endpoint_status"] == "DIFFERENT"
    assert diff_data["data_subtree_match"] is False

    # Any unreadable file under data/ MUST fail closed.
    blocked_targets[data_file.resolve()] = 5
    with pytest.raises(rw.R06WitnessError, match="UNREADABLE_NON_WEBVIEW_FILE:data"):
        rw.capture_pdp_real_tree(root)

    # Non-5 winerror (e.g. sharing violation 32) on EBWebView MUST fail closed with real checker.
    blocked_targets.clear()
    blocked_dirs.clear()
    blocked_targets[locked_file.resolve()] = 32
    monkeypatch.undo()
    monkeypatch.setattr(Path, "open", fake_open)
    with pytest.raises(rw.R06WitnessError, match="UNREADABLE_NON_ACCESS_DENIED"):
        rw.capture_pdp_real_tree(root)
