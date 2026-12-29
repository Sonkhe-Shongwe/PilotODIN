"""Tests for qa.p4_production_kit.r06_prospective_witness (PDP R06.2 / P4 Package 10).

Never reads, scans, or modifies real %LOCALAPPDATA%\\com.pilotodin.studio.
"""
from __future__ import annotations

import copy
import os
from pathlib import Path
import sys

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
