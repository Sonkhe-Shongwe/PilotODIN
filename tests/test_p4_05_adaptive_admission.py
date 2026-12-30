"""Unit tests for owner-authorized adaptive everyday 8 GB resource admission."""
from __future__ import annotations

import pytest

from backend import ai_provider, autonomy, bundled_inference, resource_policy, storage
from tests.settings_fixture import fixture_store


@pytest.fixture
def isolated_home(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "HOME", tmp_path)
    monkeypatch.setattr(resource_policy, "_settings_store", lambda: fixture_store(tmp_path))
    monkeypatch.setattr(resource_policy, "_r03_profile", lambda: None)
    return tmp_path


def _set_free_bytes(monkeypatch, avail_bytes: int | None) -> None:
    if avail_bytes is None:
        def unavailable():
            raise OSError("probe unavailable")
        monkeypatch.setattr(resource_policy, "_physical_memory_bytes", unavailable)
    else:
        monkeypatch.setattr(
            resource_policy,
            "_physical_memory_bytes",
            lambda: (8 * 1024 ** 3, avail_bytes, "test_fixture"),
        )


def test_adaptive_cold_inference_exact_byte_boundary(isolated_home, monkeypatch):
    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)
    resource_policy.save_policy("adaptive")
    floor_bytes = int(1.25 * 1024 ** 3)

    _set_free_bytes(monkeypatch, int(1.24 * 1024 ** 3))
    r_low = resource_policy.admit_new_work("local_inference")
    assert r_low["decision"] == "defer"
    assert r_low["code"] == "low_memory_headroom"
    assert r_low["mode"] == "adaptive"
    assert r_low["required_free_gib"] == 1.25

    _set_free_bytes(monkeypatch, floor_bytes - 4096)
    r_under = resource_policy.admit_new_work("local_inference")
    assert r_under["decision"] == "defer"
    assert r_under["code"] == "low_memory_headroom"

    _set_free_bytes(monkeypatch, floor_bytes)
    r_exact = resource_policy.admit_new_work("local_inference")
    assert r_exact["decision"] == "allow"
    assert r_exact["code"] == "screening_floor_met"
    assert r_exact["required_free_gib"] == 1.25


def test_adaptive_training_and_loaded_margin_and_unavailable(isolated_home, monkeypatch):
    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)
    resource_policy.save_policy("adaptive")

    _set_free_bytes(monkeypatch, int(0.64 * 1024 ** 3))
    t_low = resource_policy.admit_new_work("training")
    assert t_low["decision"] == "defer"
    assert t_low["code"] == "low_memory_headroom"
    assert t_low["required_free_gib"] == 0.65

    _set_free_bytes(monkeypatch, int(0.65 * 1024 ** 3))
    t_ok = resource_policy.admit_new_work("training")
    assert t_ok["decision"] == "allow"
    assert t_ok["required_free_gib"] == 0.65

    _set_free_bytes(monkeypatch, int(0.49 * 1024 ** 3))
    l_low = resource_policy.admit_loaded_inference()
    assert l_low["decision"] == "defer"
    assert l_low["code"] == "low_memory_headroom"
    assert l_low["required_free_gib"] == 0.50

    _set_free_bytes(monkeypatch, int(0.50 * 1024 ** 3))
    l_ok = resource_policy.admit_loaded_inference()
    assert l_ok["decision"] == "allow"
    assert l_ok["code"] == "loaded_worker_headroom_met"
    assert l_ok["required_free_gib"] == 0.50

    _set_free_bytes(monkeypatch, None)
    unavail = resource_policy.admit_new_work("training")
    assert unavail["decision"] == "defer"
    assert unavail["code"] == "memory_unavailable"


def test_status_exposes_both_low_memory_and_adaptive_floors(isolated_home, monkeypatch):
    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)
    _set_free_bytes(monkeypatch, int(1.4 * 1024 ** 3))
    st = resource_policy.status()
    assert st["low_memory_training_min_free_gib"] == 0.75
    assert st["low_memory_model_load_min_free_gib"] == 0.75
    assert st["low_memory_local_inference_min_free_gib"] == 2.0
    assert st["adaptive_training_min_free_gib"] == 0.65
    assert st["adaptive_model_load_min_free_gib"] == 0.65
    assert st["adaptive_local_inference_min_free_gib"] == 1.25
    assert st["loaded_inference_min_free_gib"] == 0.50
    assert st["adaptive_admission_active"] is True


def test_low_memory_and_performance_modes_preserved(isolated_home, monkeypatch):
    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)

    resource_policy.save_policy("low_memory")
    _set_free_bytes(monkeypatch, int(1.50 * 1024 ** 3))
    assert resource_policy.admit_new_work("local_inference")["decision"] == "defer"
    assert resource_policy.admit_new_work("local_inference")["required_free_gib"] == 2.0
    _set_free_bytes(monkeypatch, int(0.70 * 1024 ** 3))
    assert resource_policy.admit_new_work("training")["decision"] == "defer"
    assert resource_policy.admit_new_work("training")["required_free_gib"] == 0.75

    resource_policy.save_policy("performance")
    _set_free_bytes(monkeypatch, int(0.10 * 1024 ** 3))
    perf = resource_policy.admit_new_work("training")
    assert perf["decision"] == "allow"
    assert perf["code"] == "not_enforced_for_selected_mode"
    perf_loaded = resource_policy.admit_loaded_inference()
    assert perf_loaded["decision"] == "allow"
    assert perf_loaded["code"] == "not_enforced_for_selected_mode"


def test_autonomy_planner_message_formats_adaptive_floor(isolated_home, monkeypatch):
    monkeypatch.setenv("PILOTODIN_DESKTOP_SESSION", "a" * 64)
    monkeypatch.setattr(ai_provider, "offline_inference_enabled", lambda: True)
    monkeypatch.setattr(bundled_inference, "status", lambda: {"status": "idle"})
    resource_policy.save_policy("adaptive")
    _set_free_bytes(monkeypatch, int(1.10 * 1024 ** 3))
    with pytest.raises(RuntimeError, match=r"Adaptive mode requires 1\.25 GiB"):
        autonomy._require_planner_admission()
