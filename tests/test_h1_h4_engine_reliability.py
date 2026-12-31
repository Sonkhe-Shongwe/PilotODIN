"""Targeted unit & integration verification for H1–H4 engine reliability hardening.

Covers:
- H1: Concise parametrized IDs in test_c4_cloud_intent.py (no Windows 32 KB env-var error).
- H2: Schema-aware entity normalization & outer punctuation stripping in ai_verifier.py
  without weakening strict metric/entity/sign/version/qualitative rejection.
- H3: Bounded, cancellable post-load memory settling & deterministic fallback in
  resource_policy.admit_loaded_inference_with_settle().
- H4: Unified single-source resource_policy.required_free_bytes / unified_floor_resolver
  enforcing equivalent admission across main.app and build_owned_app while preserving
  default static C1 Coordinator FLOORS and atomic single-lane arbitration.
"""
from __future__ import annotations

import threading
from pathlib import Path
from unittest.mock import patch

import pytest

from backend import ai_verifier, resource_policy
from backend.resource_admission import Coordinator, FLOORS, GIB, Operation
from tests.settings_fixture import fixture_store


@pytest.fixture
def isolated_policy(monkeypatch, tmp_path):
    from backend import storage
    monkeypatch.setattr(storage, "HOME", tmp_path)
    monkeypatch.setattr(resource_policy, "_settings_store", lambda: fixture_store(tmp_path))
    monkeypatch.setattr(resource_policy, "_r03_profile", lambda: None)
    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)
    return tmp_path


# ---------------------------------------------------------------------------
# H1: test_c4_cloud_intent concise IDs
# ---------------------------------------------------------------------------

def test_h1_c4_cloud_intent_uses_concise_ids():
    src = Path("tests/test_c4_cloud_intent.py").read_text(encoding="utf-8")
    assert '"control_chars_10000"' in src
    assert '"oversize_multibyte_5501"' in src
    assert '"\\u0001"*10000' in src  # original test input preserved verbatim


# ---------------------------------------------------------------------------
# H2: Schema-aware entity normalization & punctuation stripping
# ---------------------------------------------------------------------------

def test_h2_schema_aware_entities_and_punctuation_without_weakening():
    ev = {
        "mode": "master_analyst",
        "dataset_version": 0,
        "row_count": 16,
        "column_count": 4,
        "missing_cells": 1,
        "duplicate_rows": 0,
        "beats_heldout_baseline": False,
        "columns": [
            {"name": "Score", "kind": "numeric", "missing_count": 1, "mean": 10.0, "median": 15.0},
            {"name": "Revenue", "kind": "numeric", "missing_count": 0, "mean": 190.0, "median": 180.0},
        ],
    }

    # Previously spuriously rejected narration text now passes cleanly.
    narration = (
        'The dataset contains 16 rows and 4 columns. One column is missing data for the "Score" field, '
        'while all "Revenue" entries are complete. The "Mode" is set to "master_analyst," and the dataset '
        'version is 0. Inspect "Score." and "Revenue\'s" summary before applying changes.'
    )
    res_ok = ai_verifier.verify_response(narration, ev)
    assert res_ok.verified, f"Expected schema-aware narration to pass: {res_ok}"

    # Schema keys (and space forms) present in evidence are recognized.
    assert ai_verifier.verify_response('Review "missing_cells" and `column_count` on v0.', ev).verified

    # Fabricated entities, swapped metrics/columns, reversed signs, wrong version,
    # reversed conclusions and causal overclaims remain STRICTLY REJECTED.
    assert not ai_verifier.verify_response('Check "Nonexistent_Metric" for drift.', ev).verified
    assert not ai_verifier.verify_response("Inspect `GhostField,` for leakage.", ev).verified
    assert not ai_verifier.verify_response("Dataset v1 has 16 rows and 4 columns.", ev).verified
    assert not ai_verifier.verify_response("Dataset v0 has 16 columns and 4 rows.", ev).verified
    assert not ai_verifier.verify_response("Mean Revenue is -190.0.", ev).verified
    assert not ai_verifier.verify_response("Mean Score is 190.0.", ev).verified
    assert not ai_verifier.verify_response("The model beats the heldout baseline.", ev).verified
    assert not ai_verifier.verify_response("Score causes higher Revenue.", ev).verified
    assert not ai_verifier.verify_response("The model is 100% accurate.", ev).verified
    assert not ai_verifier.verify_response("PilotODIN automatically cleaned the dataset.", ev).verified


# ---------------------------------------------------------------------------
# H3: Bounded, cancellable post-load memory settling
# ---------------------------------------------------------------------------

def test_h3_loaded_inference_settle_immediate_recovery_cancel_and_fallback(isolated_policy, monkeypatch):
    resource_policy.save_policy("adaptive")

    # 1. Healthy RAM returns immediately without settling.
    monkeypatch.setattr(
        resource_policy,
        "_physical_memory_bytes",
        lambda: (8 * GIB, int(0.80 * GIB), "fixture"),
    )
    r_imm = resource_policy.admit_loaded_inference_with_settle(max_wait_seconds=1.0, poll_interval_seconds=0.05)
    assert r_imm["decision"] == "allow"
    assert r_imm["settled"] is False
    assert r_imm["settle_attempts"] == 1
    assert resource_policy.inference_preparation_status()["state"] == "idle"

    # 2. Transient low RAM recovers within bound -> allowed after settle.
    readings = [int(0.35 * GIB), int(0.42 * GIB), int(0.62 * GIB)]
    idx = {"i": 0}
    seen_settling = {"flag": False}

    def _ramp_bytes():
        val = readings[min(idx["i"], len(readings) - 1)]
        idx["i"] += 1
        return (8 * GIB, val, "fixture")

    monkeypatch.setattr(resource_policy, "_physical_memory_bytes", _ramp_bytes)
    orig_sleep = resource_policy.time.sleep

    def _spy_sleep(dt):
        if resource_policy.inference_preparation_status()["state"] == "settling":
            seen_settling["flag"] = True
        orig_sleep(min(dt, 0.02))

    monkeypatch.setattr(resource_policy.time, "sleep", _spy_sleep)
    r_rec = resource_policy.admit_loaded_inference_with_settle(max_wait_seconds=0.5, poll_interval_seconds=0.02)
    assert r_rec["decision"] == "allow"
    assert r_rec["code"] == "loaded_worker_headroom_met_after_settle"
    assert r_rec["settled"] is True
    assert r_rec["settle_attempts"] >= 2
    assert seen_settling["flag"] is True
    assert resource_policy.inference_preparation_status()["state"] == "idle"

    # 3. Persistent low RAM falls back cleanly after bounded wait.
    monkeypatch.setattr(
        resource_policy,
        "_physical_memory_bytes",
        lambda: (8 * GIB, int(0.30 * GIB), "fixture"),
    )
    r_def = resource_policy.admit_loaded_inference_with_settle(max_wait_seconds=0.08, poll_interval_seconds=0.02)
    assert r_def["decision"] == "defer"
    assert r_def["code"] == "low_memory_headroom"
    assert r_def["settled"] is False
    assert resource_policy.inference_preparation_status()["state"] == "idle"

    # 4. Cancellation exits settle loop immediately.
    cancelled = threading.Event()
    cancelled.set()
    r_can = resource_policy.admit_loaded_inference_with_settle(
        max_wait_seconds=2.0,
        poll_interval_seconds=0.05,
        cancel_check=cancelled.is_set,
    )
    assert r_can["decision"] == "defer"
    assert r_can["code"] == "cancelled_during_settle"
    assert r_can["settle_attempts"] == 1
    assert resource_policy.inference_preparation_status()["state"] == "idle"


# ---------------------------------------------------------------------------
# H4: Unified single-source resource admission across both compositions
# ---------------------------------------------------------------------------

def test_h4_unified_floor_resolver_matches_policy_and_preserves_static_default(isolated_policy):
    # Default C1 Coordinator without floor_resolver preserves static FLOORS verbatim.
    assert FLOORS[Operation.LOCAL_INFERENCE] == 2 * GIB
    assert FLOORS[Operation.DATA] == 3 * GIB // 4
    c_static = Coordinator(lambda: "adaptive", lambda: int(0.70 * GIB))
    assert c_static.try_acquire(Operation.DATA).code == "low_memory_headroom"

    # Unified resolver matches resource_policy exact floors across modes & loaded state.
    unloaded = resource_policy.unified_floor_resolver(loaded_check=lambda: False)
    loaded = resource_policy.unified_floor_resolver(loaded_check=lambda: True)

    # Adaptive mode (unloaded): 1.25 local_inference, 0.65 data/training.
    assert unloaded(Operation.LOCAL_INFERENCE, "adaptive") == int(1.25 * GIB)
    assert unloaded(Operation.DATA, "adaptive") == int(0.65 * GIB)
    assert unloaded(Operation.TRAINING, "adaptive") == int(0.65 * GIB)

    # Adaptive mode (loaded bundled worker): 0.50 post-load margin for local_inference & data.
    assert loaded(Operation.LOCAL_INFERENCE, "adaptive") == int(0.50 * GIB)
    assert loaded(Operation.DATA, "adaptive") == int(0.50 * GIB)
    assert loaded(Operation.TRAINING, "adaptive") == int(0.65 * GIB)

    # Low-memory mode (unloaded): 2.0 local_inference, 0.75 data/training.
    assert unloaded(Operation.LOCAL_INFERENCE, "low_memory") == int(2.0 * GIB)
    assert unloaded(Operation.DATA, "low_memory") == int(0.75 * GIB)
    assert loaded(Operation.LOCAL_INFERENCE, "low_memory") == int(0.50 * GIB)
    assert loaded(Operation.DATA, "low_memory") == int(0.50 * GIB)

    # Performance mode cannot bypass Coordinator safety floor (falls back to adaptive floors).
    assert unloaded(Operation.LOCAL_INFERENCE, "performance") == int(1.25 * GIB)
    assert unloaded(Operation.TRAINING, "performance") == int(0.65 * GIB)

    # Coordinator with unified resolver admits at 0.55 GiB when loaded (vs static 0.75 refusal),
    # still denies at 0.49 GiB, and enforces single-lane mutual exclusion atomically.
    mem = [int(0.55 * GIB)]
    c_unified = Coordinator(lambda: "adaptive", lambda: mem[0], floor_resolver=loaded)
    adm = c_unified.try_acquire(Operation.DATA)
    assert adm.allowed and adm.required_bytes == int(0.50 * GIB)
    assert c_unified.start(adm.lease)
    assert c_unified.try_acquire(Operation.TRAINING).code == "resource_busy"
    assert c_unified.release(adm.lease)

    mem[0] = int(0.49 * GIB)
    assert c_unified.try_acquire(Operation.DATA).code == "low_memory_headroom"

    # Bad floor_resolver fails closed with policy_unavailable.
    c_bad = Coordinator(lambda: "adaptive", lambda: 3 * GIB, floor_resolver=lambda op, m: -1)
    assert c_bad.try_acquire(Operation.DATA).code == "policy_unavailable"
