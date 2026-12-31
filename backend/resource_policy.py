"""P1 read-only Windows resource observations and per-device UI policy.

Low-memory mode adds bounded headroom admission checks before NEW
local training and local inference requests. This is not a peak-RAM bound,
durable task scheduler, AI model loader or E2 offline certificate.
No network calls or unrelated process enumeration occur here.
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import storage, settings_storage
except ImportError:
    import storage, settings_storage

MODES = ("adaptive", "low_memory", "performance")
_GIB_BYTES = 1024 ** 3
_lock = threading.RLock()


def _settings_store():
    return settings_storage.owned_store(storage.HOME)


def read_policy() -> dict:
    with settings_storage.SETTINGS_LOCK:
        try:
            value = _settings_store().read(settings_storage.Kind.RESOURCE)
        except settings_storage.InvalidSettings:
            return {"mode": "adaptive", "source": "fallback",
                    "warning": "Saved resource preferences are invalid; nothing was overwritten."}
        except OSError:
            return {"mode": "adaptive", "source": "fallback",
                    "warning": "Resource preferences could not be read; nothing was overwritten."}
        if value is None:
            return {"mode": "adaptive", "source": "default", "warning": None}
        return {"mode": value["mode"], "source": "saved", "warning": None}


def save_policy(mode: str) -> dict:
    if type(mode) is not str or mode not in MODES:
        raise ValueError("Unknown resource policy")
    with settings_storage.SETTINGS_LOCK:
        raw = json.dumps({"schema_version": 1, "mode": mode},
                         separators=(",", ":")).encode("utf-8")
        try:
            saved = _settings_store().replace(settings_storage.Kind.RESOURCE, raw)
        except settings_storage.InvalidSettings:
            raise settings_storage.SettingsIOError(
                "Existing resource preferences require recovery") from None
        return {"mode": saved["mode"], "source": "saved", "warning": None}


if sys.platform == "win32":
    class _MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    # Private WinDLL handle so foreign code/tests mutating ctypes.windll.kernel32
    # argtypes in the same process cannot break memory observation.
    _KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _GLOBAL_MEMORY_STATUS_EX = _KERNEL32.GlobalMemoryStatusEx
    _GLOBAL_MEMORY_STATUS_EX.argtypes = [ctypes.POINTER(_MEMORYSTATUSEX)]
    _GLOBAL_MEMORY_STATUS_EX.restype = ctypes.c_int


def _physical_memory_bytes() -> tuple[int, int, str]:
    if sys.platform == "win32":
        state = _MEMORYSTATUSEX()
        state.dwLength = ctypes.sizeof(state)
        if not _GLOBAL_MEMORY_STATUS_EX(ctypes.byref(state)):
            raise OSError("Windows physical memory observation unavailable")
        return int(state.ullTotalPhys), int(state.ullAvailPhys), "windows_global_memory_status"
    if sys.platform.startswith("linux"):
        values = {}
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            key, sep, value = line.partition(":")
            if sep and key in ("MemTotal", "MemAvailable"):
                values[key] = int(value.strip().split()[0]) * 1024
        return values["MemTotal"], values["MemAvailable"], "linux_meminfo_estimate"
    raise OSError("Memory observation unsupported on this platform")


def memory_status() -> dict:
    observed_at = datetime.now(timezone.utc).isoformat()
    try:
        total, available, source = _physical_memory_bytes()
        if total <= 0 or not 0 <= available <= total:
            raise ValueError("Invalid memory observation")
        return {
            "status": "observed", "total_gib": round(total / _GIB_BYTES, 3),
            "available_gib": round(available / _GIB_BYTES, 3),
            "available_bytes": available,
            "source": source, "measured_at_utc": observed_at,
            "note": "Instantaneous system memory; available RAM is not a model's peak budget.",
        }
    except (OSError, ValueError, KeyError, AttributeError):
        return {
            "status": "unavailable", "total_gib": None, "available_gib": None,
            "available_bytes": None,
            "source": "unavailable", "measured_at_utc": observed_at,
            "note": "Physical memory could not be measured; no capacity is assumed.",
        }


# Screening floors, NOT estimated application peaks or hardware guarantees.
# Low-memory applies only to new requests, never to an in-progress task.
# Existing per-model/row/matrix caps remain the authoritative ML limits.
LOW_MEMORY_MIN_FREE_GIB = {
    "training": 0.75,
    "model_load": 0.75,
    "local_inference": 2.0,
}

# Owner-authorized adaptive everyday 8 GB resource admission floors (active in
# real desktop sessions or when PILOTODIN_ADAPTIVE_ADMISSION=1 is set).
ADAPTIVE_MIN_FREE_GIB = {
    "training": 0.65,
    "model_load": 0.65,
    "local_inference": 1.25,
}

# Post-load safety margin when the bundled inference worker is already resident
# in RAM, preventing double-counting the loaded model's own memory against the
# cold-start screening floor.
LOW_MEMORY_LOADED_INFERENCE_MIN_FREE_GIB = 0.50


def _adaptive_admission_enabled() -> bool:
    return bool(os.environ.get("PILOTODIN_DESKTOP_SESSION")) or os.environ.get("PILOTODIN_ADAPTIVE_ADMISSION") == "1"


def _policy_enforced(policy: str) -> bool:
    return policy == "low_memory" or (policy == "adaptive" and _adaptive_admission_enabled())


def _mode_label(policy: str) -> str:
    return "Low-memory mode" if policy == "low_memory" else "Adaptive mode"


def admit_loaded_inference() -> dict:
    """Post-load headroom check for an already-ready bundled inference worker."""
    policy = read_policy()["mode"]
    minimum = LOW_MEMORY_LOADED_INFERENCE_MIN_FREE_GIB
    if not _policy_enforced(policy):
        return {
            "decision": "allow", "code": "not_enforced_for_selected_mode",
            "mode": policy, "operation": "local_inference", "available_gib": None,
            "available_bytes": None,
            "required_free_gib": minimum,
            "note": "Existing operation-specific hard resource and integrity limits still apply.",
        }
    label = _mode_label(policy)
    observed = memory_status()
    available_bytes = observed["available_bytes"]
    if observed["status"] != "observed" or available_bytes is None:
        return {
            "decision": "defer", "code": "memory_unavailable",
            "mode": policy, "operation": "local_inference", "available_gib": None,
            "available_bytes": None,
            "required_free_gib": minimum,
            "note": f"Cannot measure available RAM in {label}. Close unnecessary apps or retry later.",
        }
    if available_bytes < int(minimum * _GIB_BYTES):
        return {
            "decision": "defer", "code": "low_memory_headroom",
            "mode": policy, "operation": "local_inference", "available_gib": observed["available_gib"],
            "available_bytes": available_bytes,
            "required_free_gib": minimum,
            "note": (f"{label} deferred inference on the loaded worker because "
                     "available RAM dropped below the post-load safety margin."),
        }
    return {
        "decision": "allow", "code": "loaded_worker_headroom_met",
        "mode": policy, "operation": "local_inference", "available_gib": observed["available_gib"],
        "available_bytes": available_bytes,
        "required_free_gib": minimum,
        "note": "Already-loaded bundled worker post-load safety margin met.",
    }


def _r03_profile() -> str | None:
    profile = os.environ.get("PILOTODIN_R03_BENCHMARK")
    home = storage.HOME
    if (sys.platform == "win32" and profile in ("baseline", "candidate")
            and os.environ.get("PILOTODIN_DESKTOP_SESSION")
            and home.name == profile and home.parent.name == "data"
            and home.parent.parent.name == "com.pilotodin.p4r03benchmark"):
        return profile
    return None


def _minimum_free_gib(operation: str, *, mode: str = "low_memory") -> float:
    if mode == "adaptive":
        return ADAPTIVE_MIN_FREE_GIB[operation]
    if operation == "local_inference" and _r03_profile() == "candidate":
        return 1.50
    return LOW_MEMORY_MIN_FREE_GIB[operation]


def record_r03_event(stage: str, **fields) -> None:
    """Record only caller-supplied measurements in the disposable QA profile."""
    profile = _r03_profile()
    if profile is None:
        return
    event = {"at_utc": datetime.now(timezone.utc).isoformat(), "profile": profile,
             "stage": stage, **fields}
    try:
        with _lock:
            path = storage.HOME / "r03-benchmark.jsonl"
            storage.check_write_path(path, missing=True)
            with path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event, separators=(",", ":")) + "\n")
    except (OSError, storage.WorkspaceBoundaryError):
        # Measurement is optional and must not change the admission decision.
        return


def admit_new_work(operation: str) -> dict:
    """Bounded policy-based admission; side-effect-free and deterministic.

    Other policy modes retain the pre-existing behavior until task scheduling
    and measured model budgets are implemented. Missing RAM readings are
    treated conservatively when Low-memory or active Adaptive admission applies.
    """
    if operation not in LOW_MEMORY_MIN_FREE_GIB:
        raise ValueError("Unknown resource admission operation")
    policy = read_policy()["mode"]
    minimum = _minimum_free_gib(operation, mode=policy)
    if not _policy_enforced(policy):
        return {
            "decision": "allow", "code": "not_enforced_for_selected_mode",
            "mode": policy, "operation": operation, "available_gib": None,
            "available_bytes": None,
            "required_free_gib": minimum,
            "note": "Existing operation-specific hard resource and integrity limits still apply.",
        }
    label = _mode_label(policy)
    observed = memory_status()
    available_bytes = observed["available_bytes"]
    if observed["status"] != "observed" or available_bytes is None:
        return {
            "decision": "defer", "code": "memory_unavailable",
            "mode": policy, "operation": operation, "available_gib": None,
            "available_bytes": None,
            "required_free_gib": minimum,
            "note": f"Cannot measure available RAM in {label}. Close unnecessary apps or retry later.",
        }
    if available_bytes < int(minimum * _GIB_BYTES):
        return {
            "decision": "defer", "code": "low_memory_headroom",
            "mode": policy, "operation": operation, "available_gib": observed["available_gib"],
            "available_bytes": available_bytes,
            "required_free_gib": minimum,
            "note": (f"{label} deferred new " + operation.replace("_", " ")
                     + " because available RAM is below a conservative screening floor. "
                     "This is not a measured peak task requirement; retry when more RAM is available."),
        }
    return {
        "decision": "allow", "code": "screening_floor_met",
        "mode": policy, "operation": operation, "available_gib": observed["available_gib"],
        "available_bytes": available_bytes,
        "required_free_gib": minimum,
        "note": "Admission screening passed; this does not guarantee peak RAM fit or offline AI feasibility.",
    }


def status() -> dict:
    return {
        "policy": read_policy(),
        "memory": memory_status(),
        "policy_effect": "low_memory_new_work_preflight_only_no_scheduler",
        "offline_8gb_ai_feasibility": "NOT_TESTED",
        "low_memory_training_min_free_gib": LOW_MEMORY_MIN_FREE_GIB["training"],
        "low_memory_model_load_min_free_gib": LOW_MEMORY_MIN_FREE_GIB["model_load"],
        "low_memory_local_inference_min_free_gib": _minimum_free_gib("local_inference"),
        "adaptive_training_min_free_gib": ADAPTIVE_MIN_FREE_GIB["training"],
        "adaptive_model_load_min_free_gib": ADAPTIVE_MIN_FREE_GIB["model_load"],
        "adaptive_local_inference_min_free_gib": ADAPTIVE_MIN_FREE_GIB["local_inference"],
        "loaded_inference_min_free_gib": LOW_MEMORY_LOADED_INFERENCE_MIN_FREE_GIB,
        "adaptive_admission_active": _adaptive_admission_enabled(),
    }
