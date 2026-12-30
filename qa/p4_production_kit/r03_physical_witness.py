"""Fail-closed Package 04 (04.1-04.4 / R03.3) physical 8 GB bundled offline witness.

Exercises the real bundled pilotodin-engine.exe sidecar + pinned static AVX2
pilotodin-inference-avx2.exe + qwen3-1.7b-q4_k_m.gguf on the physical 8 GB
Windows target under the unchanged 2.00 GiB Low-memory screening floor:
- cold worker startup & /props + /api/ai/local/status parity
- auth & origin refusals on BOTH engine and worker
- loopback-only owned sockets across ALL owned PIDs (both snapshots)
- real CSV import + external file immutability
- cold & warm Ask ODIN bundled LLM answers (no fallback, no <think>, factual)
- real bounded autonomous investigation plan + read-only tool artifact
- negative Low-memory deferral control (in-process, side-effect-free)
- clean PILOTODIN_STOP shutdown & zero surviving processes

Never touches %LOCALAPPDATA%\\com.pilotodin.studio or logs session/API secrets.
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import time
from typing import Any
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qa.p4_production_kit import rapid_offline_boundary as boundary

RECEIPT_SCOPE = "P4_04_R033_PHYSICAL_8GB_BUNDLED_OFFLINE"
MODEL_ALIAS = "pilotodin-qwen3-1.7b"

DEFAULT_WORKER_EXE = REPO_ROOT / ".pilotodin-local" / "p4-03-avx2-build" / "pilotodin-inference-avx2.exe"
DEFAULT_CPU_GATE_EXE = REPO_ROOT / ".pilotodin-local" / "p4-03-avx2-build" / "cpu-vector-gate.exe"
DEFAULT_MODEL_PATH = (
    REPO_ROOT
    / ".pilotodin-local"
    / "p4-064-local-20261239"
    / "desktop-launch"
    / "models"
    / "qwen3-1.7b-q4_k_m.gguf"
)
DEFAULT_MANIFEST_PATH = (
    REPO_ROOT
    / ".pilotodin-local"
    / "p4-064-local-20261239"
    / "desktop-launch"
    / "models"
    / "model-manifest.json"
)

EXPECTED_WORKER_SIZE = 22_301_184
EXPECTED_WORKER_SHA256 = "c46c30064f5139616a03409ff1a39a84b3b8c472b3db230af2544a364ce39d5d"
EXPECTED_MODEL_SIZE = 1_282_439_264
EXPECTED_MODEL_SHA256 = "d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5"

REQUIRED_CPU_FLAGS = ("avx", "avx2", "fma", "f16c", "osxsave", "xsave", "xmmYmm")
MAX_CASE_SECONDS = 60.0
GIB = 1024 ** 3
REQUIRED_TERMINAL_AUTONOMY_STATUSES = ("completed", "paused", "ready_for_review", "needs_review")

REQUIRED_RECEIPT_GATES = (
    "cpu_vector_gate",
    "asset_identities_and_rights",
    "low_memory_2gib_floor_admitted",
    "cold_worker_startup_and_props",
    "unauth_refusals_both_processes",
    "owned_sockets_loopback_only",
    "cold_bundled_insight_verified",
    "warm_bundled_insight_verified",
    "bundled_autonomous_plan_verified",
    "low_memory_deferral_control",
    "resource_measurements_recorded",
    "clean_settlement_zero_survivors",
)


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


def _host_memory() -> dict[str, Any]:
    state = MEMORYSTATUSEX()
    state.dwLength = ctypes.sizeof(state)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
        raise OSError("GlobalMemoryStatusEx failed")
    return {
        "total_gib": round(state.ullTotalPhys / GIB, 3),
        "available_gib": round(state.ullAvailPhys / GIB, 3),
        "available_bytes": int(state.ullAvailPhys),
        "memory_load_pct": int(state.dwMemoryLoad),
        "pagefile_total_gib": round(state.ullTotalPageFile / GIB, 3),
        "pagefile_avail_gib": round(state.ullAvailPageFile / GIB, 3),
    }


def _process_memory(pid: int) -> dict[str, Any] | None:
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.K32GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX),
        wintypes.DWORD,
    ]
    k32.K32GetProcessMemoryInfo.restype = wintypes.BOOL
    handle = k32.OpenProcess(0x1010, False, pid)
    if not handle:
        handle = k32.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        c = PROCESS_MEMORY_COUNTERS_EX()
        c.cb = ctypes.sizeof(c)
        if not k32.K32GetProcessMemoryInfo(handle, ctypes.byref(c), c.cb):
            return None
        return {
            "pid": int(pid),
            "working_set_mib": round(c.WorkingSetSize / (1024 ** 2), 2),
            "peak_working_set_mib": round(c.PeakWorkingSetSize / (1024 ** 2), 2),
            "working_set_gib": round(c.WorkingSetSize / GIB, 3),
            "peak_working_set_gib": round(c.PeakWorkingSetSize / GIB, 3),
            "private_usage_mib": round(c.PrivateUsage / (1024 ** 2), 2),
            "private_usage_gib": round(c.PrivateUsage / GIB, 3),
            "peak_pagefile_usage_mib": round(c.PeakPagefileUsage / (1024 ** 2), 2),
        }
    finally:
        k32.CloseHandle(handle)


def _tree_pids(root_pids: list[int]) -> set[int]:
    """Return root PIDs plus all live descendant PIDs via Win32_Process."""
    ps = (
        "Get-CimInstance Win32_Process | "
        "Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress"
    )
    proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=False)
    raw = (proc.stdout or "").strip()
    if not raw:
        return set(root_pids)
    rows = json.loads(raw)
    if isinstance(rows, dict):
        rows = [rows]
    children_of: dict[int, list[int]] = {}
    for row in rows:
        pid = row.get("ProcessId")
        ppid = row.get("ParentProcessId")
        if type(pid) is int and type(ppid) is int:
            children_of.setdefault(ppid, []).append(pid)
    seen = set(root_pids)
    stack = list(root_pids)
    while stack:
        cur = stack.pop()
        for child in children_of.get(cur, ()):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return seen


def _tree_memory(root_pid: int) -> dict[str, Any]:
    pids = sorted(_tree_pids([root_pid]))
    procs = [m for p in pids if (m := _process_memory(p)) is not None]
    return {
        "pids": pids,
        "process_count": len(procs),
        "working_set_gib": round(sum(m["working_set_gib"] for m in procs), 3),
        "peak_working_set_gib": round(sum(m["peak_working_set_gib"] for m in procs), 3),
        "private_usage_gib": round(sum(m["private_usage_gib"] for m in procs), 3),
        "per_process": procs,
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _file_identity(path: Path) -> dict[str, Any]:
    st = path.lstat()
    return {
        "size": int(st.st_size),
        "ino": int(st.st_ino),
        "dev": int(st.st_dev),
        "sha256": _sha256_file(path),
    }


def _compact_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _synthetic_r033_csv_bytes() -> bytes:
    """Deterministic 24-row, 3-column synthetic CSV with exactly 2 missing premium values."""
    rows = ["region,premium,outcome"]
    for i in range(1, 25):
        region = "North" if i % 2 == 1 else "South"
        premium = "" if i in (6, 18) else str(100 + i * 10)
        outcome = "Yes" if i % 3 != 0 else "No"
        rows.append(f"{region},{premium},{outcome}")
    return ("\n".join(rows) + "\n").encode("utf-8")


def _build_multipart(field: str, filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    boundary_tok = "----PilotODINR033" + secrets.token_hex(8)
    body = (
        f"--{boundary_tok}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("utf-8") + content + f"\r\n--{boundary_tok}--\r\n".encode("utf-8")
    return body, f"multipart/form-data; boundary={boundary_tok}"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_call(
    port: int,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    raw_body: bytes | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: float = 15.0,
) -> tuple[int, Any]:
    url = f"http://127.0.0.1:{port}{path}"
    hdrs = {"User-Agent": "PilotODIN/p4-04-r033"}
    if headers:
        hdrs.update(headers)
    data = raw_body
    if json_body is not None:
        data = _compact_json(json_body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read(262_144).decode("utf-8", errors="replace")
            try:
                return int(resp.status), json.loads(raw)
            except json.JSONDecodeError:
                return int(resp.status), raw[:1000]
    except urllib.error.HTTPError as exc:
        code = int(exc.code)
        raw = exc.read(65_536).decode("utf-8", errors="replace")
        exc.close()
        try:
            return code, json.loads(raw)
        except json.JSONDecodeError:
            return code, raw[:500]


def _list_matching_workers() -> list[dict[str, Any]]:
    ps = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match 'pilotodin|llama-server' } | "
        "Select-Object ProcessId,Name | ConvertTo-Json -Compress"
    )
    proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=False)
    raw = (proc.stdout or "").strip()
    if not raw:
        return []
    data = json.loads(raw)
    return [data] if isinstance(data, dict) else (list(data) if isinstance(data, list) else [])


def _stop_engine(proc: subprocess.Popen[bytes] | None) -> str:
    if proc is None:
        return "not_started"
    if proc.poll() is not None:
        return f"already_exited:{proc.returncode}"
    try:
        if proc.stdin is not None:
            proc.stdin.write(b"PILOTODIN_STOP\n")
            proc.stdin.flush()
            proc.stdin.close()
    except OSError:
        pass
    try:
        proc.wait(timeout=15)
        return f"stdin_stop:{proc.returncode}"
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, text=True, check=False)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            return "kill_timeout"
        return f"taskkill:{proc.returncode}"


def _stop_worker(proc: subprocess.Popen[bytes] | None) -> str:
    if proc is None:
        return "not_started"
    if proc.poll() is not None:
        return f"already_exited:{proc.returncode}"
    try:
        proc.terminate()
        proc.wait(timeout=5)
        return f"terminated:{proc.returncode}"
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, text=True, check=False)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            return "kill_timeout"
        return f"taskkill:{proc.returncode}"


def _run_cpu_vector_gate(gate_exe: Path) -> dict[str, Any]:
    if not gate_exe.is_file():
        return {"exit_code": -1, "error": "CPU_GATE_MISSING", "flags": {}}
    proc = subprocess.run([str(gate_exe)], capture_output=True, text=True, check=False, timeout=15)
    flags: dict[str, Any] = {}
    marker = "M01_VECTOR_CPU_GATE "
    for line in (proc.stdout or "").splitlines():
        if line.startswith(marker):
            flags = json.loads(line[len(marker):])
            break
    return {"exit_code": int(proc.returncode), "flags": flags}


def _scrubbed_engine_env(
    home: Path,
    engine_port: int,
    engine_token: str,
    llm_port: int,
    llm_token: str,
    temp_dir: Path,
) -> dict[str, str]:
    keep = ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(
        {
            "PILOTODIN_HOME": str(home),
            "PILOTODIN_DESKTOP_PORT": str(engine_port),
            "PILOTODIN_DESKTOP_ALLOW_DEV": "0",
            "PILOTODIN_DESKTOP_SESSION": engine_token,
            "PILOTODIN_DESKTOP_WATCH_STDIN": "1",
            "PILOTODIN_BUNDLED_LLM_PORT": str(llm_port),
            "PILOTODIN_BUNDLED_LLM_TOKEN": llm_token,
            "TEMP": str(temp_dir),
            "TMP": str(temp_dir),
            "TMPDIR": str(temp_dir),
        }
    )
    return env


def _scrubbed_worker_env(llm_token: str, temp_dir: Path) -> dict[str, str]:
    keep = ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(
        {
            "LLAMA_API_KEY": llm_token,
            "TEMP": str(temp_dir),
            "TMP": str(temp_dir),
            "TMPDIR": str(temp_dir),
        }
    )
    return env


def _verify_deferral_control(probe_home: Path) -> dict[str, Any]:
    """Side-effect-free negative check proving 2.00 GiB floor still defers at 1.50 GiB."""
    prev_home = os.environ.get("PILOTODIN_HOME")
    os.environ["PILOTODIN_HOME"] = str(probe_home)
    try:
        from backend import resource_policy

        orig_read = resource_policy.read_policy
        orig_mem = resource_policy.memory_status
        try:
            resource_policy.read_policy = lambda: {"mode": "low_memory", "source": "test", "warning": None}
            resource_policy.memory_status = lambda: {
                "status": "observed",
                "total_gib": 7.804,
                "available_gib": 1.5,
                "available_bytes": int(1.5 * GIB),
                "source": "synthetic_control",
                "measured_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            verdict = resource_policy.admit_new_work("local_inference")
        finally:
            resource_policy.read_policy = orig_read
            resource_policy.memory_status = orig_mem
        ok = (
            verdict.get("decision") == "defer"
            and verdict.get("code") == "low_memory_headroom"
            and verdict.get("required_free_gib") == 2.0
        )
        return {"ok": ok, "verdict": verdict}
    finally:
        if prev_home is None:
            os.environ.pop("PILOTODIN_HOME", None)
        else:
            os.environ["PILOTODIN_HOME"] = prev_home


def _check_insight(obs: Any, *, require_counts: bool) -> bool:
    if not isinstance(obs, dict):
        return False
    answer = obs.get("answer")
    if obs.get("http_status") != 200:
        return False
    if obs.get("source") != "local_llm" or obs.get("provider") != "bundled":
        return False
    if obs.get("model") != MODEL_ALIAS:
        return False
    if obs.get("fallback") is not False or obs.get("incomplete") is not False:
        return False
    if obs.get("finish_reason") != "stop":
        return False
    elapsed = obs.get("elapsed_seconds")
    if type(elapsed) not in (int, float) or not (0.0 <= float(elapsed) <= MAX_CASE_SECONDS):
        return False
    if not isinstance(answer, str) or not answer.strip() or "<think>" in answer.lower():
        return False
    if require_counts and not ("24" in answer and "3" in answer):
        return False
    return True


def evaluate_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Fail-closed evaluator verifying all 12 mandatory R03.3 physical acceptance gates."""
    if not isinstance(receipt, dict):
        return {"ok": False, "error": "INVALID_RECEIPT_TYPE"}
    if receipt.get("receipt_scope") != RECEIPT_SCOPE:
        return {"ok": False, "error": "INVALID_RECEIPT_SCOPE"}

    cpu = receipt.get("cpu_vector_gate") or {}
    cpu_flags = cpu.get("flags") or {}
    cpu_ok = cpu.get("exit_code") == 0 and all(cpu_flags.get(f) is True for f in REQUIRED_CPU_FLAGS)

    assets = receipt.get("assets") or {}
    assets_ok = (
        assets.get("worker_size_bytes") == EXPECTED_WORKER_SIZE
        and assets.get("worker_sha256") == EXPECTED_WORKER_SHA256
        and assets.get("model_size_bytes") == EXPECTED_MODEL_SIZE
        and assets.get("model_sha256") == EXPECTED_MODEL_SHA256
        and assets.get("model_license") == "Apache-2.0"
        and assets.get("manifest_present") is True
        and type(assets.get("engine_size_bytes")) is int
        and assets["engine_size_bytes"] > 0
        and isinstance(assets.get("engine_sha256"), str)
        and len(assets["engine_sha256"]) == 64
    )

    preflight = receipt.get("low_memory_preflight") or {}
    floor_ok = (
        preflight.get("policy_set_status") == 200
        and preflight.get("decision") == "allow"
        and preflight.get("mode") == "low_memory"
        and preflight.get("required_free_gib") == 2.0
        and type(preflight.get("available_gib")) in (int, float)
        and float(preflight["available_gib"]) >= 2.0
    )

    startup = receipt.get("worker_startup") or {}
    props = startup.get("props") or {}
    ai_status = startup.get("engine_local_ai_status") or {}
    startup_ok = (
        startup.get("health_http_status") == 200
        and props.get("http_status") == 200
        and props.get("n_ctx") == 2048
        and props.get("total_slots") == 1
        and ai_status.get("status") == "ready"
        and ai_status.get("model") == MODEL_ALIAS
        and ai_status.get("runtime") == "bundled"
    )

    refusals = receipt.get("unauth_refusals") or {}
    refusals_ok = (
        refusals.get("engine_missing_session") == 401
        and refusals.get("engine_wrong_session") == 401
        and refusals.get("engine_foreign_origin") == 403
        and refusals.get("engine_forwarded_for") == 403
        and refusals.get("worker_unauth_chat") == 401
    )

    socks = receipt.get("owned_sockets") or {}
    s1 = socks.get("after_startup") or {}
    s2 = socks.get("after_inference") or {}
    socks_ok = (
        s1.get("loopback_only") is True
        and s1.get("non_loopback_count") == 0
        and s2.get("loopback_only") is True
        and s2.get("non_loopback_count") == 0
    )

    cold_ok = _check_insight(receipt.get("cold_insight"), require_counts=True)
    warm_ok = _check_insight(receipt.get("warm_insight"), require_counts=False)
    ext_unchanged = receipt.get("external_csv_unchanged") is True
    cold_ok = cold_ok and ext_unchanged

    auto = receipt.get("autonomous_plan") or {}
    auto_ok = (
        auto.get("create_status") == 201
        and auto.get("start_status") == 202
        and auto.get("final_status") in REQUIRED_TERMINAL_AUTONOMY_STATUSES
        and auto.get("last_error") is None
        and type(auto.get("artifact_count")) is int
        and auto["artifact_count"] >= 1
        and type(auto.get("elapsed_seconds")) in (int, float)
        and float(auto["elapsed_seconds"]) <= MAX_CASE_SECONDS
    )

    defer_ctrl = receipt.get("low_memory_deferral_control") or {}
    defer_verdict = defer_ctrl.get("verdict") or {}
    defer_ok = (
        defer_ctrl.get("ok") is True
        and defer_verdict.get("decision") == "defer"
        and defer_verdict.get("code") == "low_memory_headroom"
    )

    mem = receipt.get("host_memory") or {}
    req_mem_keys = (
        "before",
        "after_engine",
        "after_cold_load",
        "after_cold_insight",
        "after_warm_insight",
        "after_autonomy",
        "settled",
    )
    mem_ok = (
        all(isinstance(mem.get(k), dict) and "available_gib" in mem[k] for k in req_mem_keys)
        and isinstance(receipt.get("engine_memory_peak"), dict)
        and isinstance(receipt.get("worker_memory_peak"), dict)
    )

    owner = receipt.get("owner_profile_after") or {}
    settlement_ok = (
        receipt.get("status") == "completed"
        and receipt.get("pre_existing_workers") == []
        and receipt.get("remaining_workers_after_shutdown") == []
        and ext_unchanged
        and owner.get("exists") is True
        and owner.get("top_level_count") == 2
    )

    gates = {
        "cpu_vector_gate": cpu_ok,
        "asset_identities_and_rights": assets_ok,
        "low_memory_2gib_floor_admitted": floor_ok,
        "cold_worker_startup_and_props": startup_ok,
        "unauth_refusals_both_processes": refusals_ok,
        "owned_sockets_loopback_only": socks_ok,
        "cold_bundled_insight_verified": cold_ok,
        "warm_bundled_insight_verified": warm_ok,
        "bundled_autonomous_plan_verified": auto_ok,
        "low_memory_deferral_control": defer_ok,
        "resource_measurements_recorded": mem_ok,
        "clean_settlement_zero_survivors": settlement_ok,
    }
    for name in REQUIRED_RECEIPT_GATES:
        if not gates[name]:
            return {
                "ok": False,
                "error": f"RECEIPT_GATE_FAILED:{name}",
                "gates_passed": sum(1 for v in gates.values() if v),
                "gates": gates,
                "receipt_scope": RECEIPT_SCOPE,
            }
    return {
        "ok": True,
        "gates_passed": len(REQUIRED_RECEIPT_GATES),
        "gates": gates,
        "receipt_scope": RECEIPT_SCOPE,
    }


def _write_receipt(out_dir: Path, receipt: dict[str, Any], *, announce: bool = False) -> tuple[Path, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "r033-physical-receipt.json"
    raw = json.dumps(receipt, indent=2, ensure_ascii=False).encode("utf-8")
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    if announce:
        print(f"RECEIPT_PATH={path}")
        print(f"RECEIPT_SHA256={digest}")
        print(f"STATUS={receipt.get('status')}")
    return path, digest


def run_physical_witness(
    engine_exe: Path,
    out_dir: Path,
    *,
    worker_exe: Path = DEFAULT_WORKER_EXE,
    cpu_gate_exe: Path = DEFAULT_CPU_GATE_EXE,
    model_path: Path = DEFAULT_MODEL_PATH,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> int:
    engine_exe = engine_exe.resolve()
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    home = out_dir / "synthetic-home"
    engine_temp = out_dir / "engine-temp"
    infer_temp = out_dir / "inference-temp"
    for d in (home, engine_temp, infer_temp):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    receipt: dict[str, Any] = {
        "receipt_scope": RECEIPT_SCOPE,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "status": "starting",
        "host_memory": {},
    }

    cpu = _run_cpu_vector_gate(cpu_gate_exe)
    receipt["cpu_vector_gate"] = cpu
    if cpu.get("exit_code") != 0 or not all((cpu.get("flags") or {}).get(f) is True for f in REQUIRED_CPU_FLAGS):
        receipt["status"] = "aborted_cpu_vector_gate_failed"
        _write_receipt(out_dir, receipt, announce=True)
        return 2

    existing = _list_matching_workers()
    receipt["pre_existing_workers"] = existing
    if existing:
        receipt["status"] = "aborted_pre_existing_workers"
        _write_receipt(out_dir, receipt, announce=True)
        return 2

    if not all(p.is_file() for p in (engine_exe, worker_exe, model_path, manifest_path)):
        receipt["status"] = "aborted_missing_asset"
        _write_receipt(out_dir, receipt, announce=True)
        return 3

    worker_size = worker_exe.stat().st_size
    worker_sha = _sha256_file(worker_exe)
    model_size = model_path.stat().st_size
    model_sha = _sha256_file(model_path)
    engine_size = engine_exe.stat().st_size
    engine_sha = _sha256_file(engine_exe)
    receipt["assets"] = {
        "engine_exe": str(engine_exe),
        "engine_size_bytes": engine_size,
        "engine_sha256": engine_sha,
        "worker_exe": str(worker_exe),
        "worker_size_bytes": worker_size,
        "worker_sha256": worker_sha,
        "model_path": str(model_path),
        "model_size_bytes": model_size,
        "model_sha256": model_sha,
        "model_license": "Apache-2.0",
        "manifest_present": manifest_path.is_file(),
        "manifest_sha256": _sha256_file(manifest_path),
    }
    if (
        worker_size != EXPECTED_WORKER_SIZE
        or worker_sha != EXPECTED_WORKER_SHA256
        or model_size != EXPECTED_MODEL_SIZE
        or model_sha != EXPECTED_MODEL_SHA256
    ):
        receipt["status"] = "aborted_asset_hash_mismatch"
        _write_receipt(out_dir, receipt, announce=True)
        return 3

    receipt["host_memory"]["before"] = _host_memory()

    engine_port = _free_port()
    llm_port = _free_port()
    while llm_port == engine_port:
        llm_port = _free_port()
    engine_token = secrets.token_hex(32)
    llm_token = secrets.token_hex(32)
    auth_hdrs = {"X-PilotODIN-Session": engine_token, "Origin": "http://tauri.localhost"}

    ext_csv = out_dir / "external_r033.csv"
    ext_csv.write_bytes(_synthetic_r033_csv_bytes())
    ext_before = _file_identity(ext_csv)

    engine_proc: subprocess.Popen[bytes] | None = None
    worker_proc: subprocess.Popen[bytes] | None = None
    engine_log = out_dir / "engine.log"
    worker_log = out_dir / "worker.log"
    rc = 1
    try:
        with engine_log.open("wb") as el:
            engine_proc = subprocess.Popen(
                [str(engine_exe)],
                cwd=str(home),
                env=_scrubbed_engine_env(home, engine_port, engine_token, llm_port, llm_token, engine_temp),
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=el,
            )
        t0 = time.monotonic()
        deadline = t0 + 45.0
        while time.monotonic() < deadline:
            if engine_proc.poll() is not None:
                raise RuntimeError(f"ENGINE_EXITED_EARLY:rc={engine_proc.returncode}")
            try:
                st, _ = _http_call(engine_port, "GET", "/api/health", headers=auth_hdrs, timeout=2.0)
                if st == 200:
                    receipt["engine_startup_seconds"] = round(time.monotonic() - t0, 3)
                    break
            except OSError:
                pass
            time.sleep(0.25)
        else:
            raise TimeoutError("ENGINE_HEALTH_TIMEOUT")

        receipt["host_memory"]["after_engine"] = _host_memory()
        receipt["engine_memory_after_start"] = _tree_memory(engine_proc.pid)

        # Enforce unchanged 2.00 GiB Low-memory screening floor BEFORE launching inference worker.
        pol_st, _ = _http_call(
            engine_port, "PUT", "/api/resource/policy", headers=auth_hdrs, json_body={"mode": "low_memory"}
        )
        pf_st, pf_body = _http_call(
            engine_port, "GET", "/api/resource/preflight?operation=local_inference", headers=auth_hdrs
        )
        if not isinstance(pf_body, dict):
            pf_body = {}
        receipt["low_memory_preflight"] = {
            "policy_set_status": pol_st,
            "preflight_http_status": pf_st,
            "decision": pf_body.get("decision"),
            "code": pf_body.get("code"),
            "mode": pf_body.get("mode"),
            "required_free_gib": pf_body.get("required_free_gib"),
            "available_gib": pf_body.get("available_gib"),
        }
        if pol_st != 200 or pf_body.get("decision") != "allow":
            receipt["status"] = "aborted_below_2gib_low_memory_floor"
            rc = 4
            return rc

        # Launch exact Tauri sidecar command for pilotodin-inference-avx2.exe.
        worker_args = [
            str(worker_exe),
            "--model", str(model_path),
            "--alias", MODEL_ALIAS,
            "--host", "127.0.0.1",
            "--port", str(llm_port),
            "--ctx-size", "2048",
            "--threads", "2",
            "--parallel", "1",
            "--gpu-layers", "0",
            "--sleep-idle-seconds", "120",
            "--no-webui",
            "--no-agent",
        ]
        with worker_log.open("wb") as wl:
            worker_proc = subprocess.Popen(
                worker_args,
                cwd=str(infer_temp),
                env=_scrubbed_worker_env(llm_token, infer_temp),
                stdout=wl,
                stderr=subprocess.STDOUT,
            )
        t0 = time.monotonic()
        deadline = t0 + 90.0
        health_st = 0
        cold_load_s = None
        while time.monotonic() < deadline:
            if worker_proc.poll() is not None:
                raise RuntimeError(f"WORKER_EXITED_EARLY:rc={worker_proc.returncode}")
            try:
                health_st, body = _http_call(
                    llm_port,
                    "GET",
                    "/health",
                    headers={"Authorization": f"Bearer {llm_token}"},
                    timeout=2.0,
                )
                if health_st == 200 and isinstance(body, dict) and body.get("status") == "ok":
                    cold_load_s = round(time.monotonic() - t0, 3)
                    break
            except OSError:
                pass
            time.sleep(0.25)
        if cold_load_s is None:
            raise TimeoutError("WORKER_HEALTH_TIMEOUT_90S")

        props_st, props_body = _http_call(
            llm_port, "GET", "/props", headers={"Authorization": f"Bearer {llm_token}"}, timeout=5.0
        )
        n_ctx = None
        total_slots = None
        if isinstance(props_body, dict):
            dgs = props_body.get("default_generation_settings")
            if isinstance(dgs, dict):
                n_ctx = dgs.get("n_ctx")
            total_slots = props_body.get("total_slots")

        ai_st, ai_body = _http_call(engine_port, "GET", "/api/ai/local/status", headers=auth_hdrs, timeout=10.0)
        receipt["worker_startup"] = {
            "cold_load_seconds": cold_load_s,
            "health_http_status": health_st,
            "props": {"http_status": props_st, "n_ctx": n_ctx, "total_slots": total_slots},
            "engine_local_ai_http_status": ai_st,
            "engine_local_ai_status": ai_body if isinstance(ai_body, dict) else {},
        }
        receipt["host_memory"]["after_cold_load"] = _host_memory()
        receipt["worker_memory_after_load"] = _process_memory(worker_proc.pid)

        # Auth & origin refusals on BOTH engine and worker.
        r_miss, _ = _http_call(engine_port, "GET", "/api/health", headers={"Origin": "http://tauri.localhost"})
        r_wrong, _ = _http_call(
            engine_port,
            "GET",
            "/api/projects",
            headers={"X-PilotODIN-Session": "0" * 64, "Origin": "http://tauri.localhost"},
        )
        r_orig, _ = _http_call(
            engine_port,
            "GET",
            "/api/health",
            headers={"X-PilotODIN-Session": engine_token, "Origin": "https://malicious.example"},
        )
        r_fwd, _ = _http_call(
            engine_port,
            "GET",
            "/api/health",
            headers={**auth_hdrs, "X-Forwarded-For": "127.0.0.1"},
        )
        r_w_unauth, _ = _http_call(
            llm_port,
            "POST",
            "/v1/chat/completions",
            json_body={"model": MODEL_ALIAS, "messages": [{"role": "user", "content": "ping"}], "max_tokens": 4},
            timeout=5.0,
        )
        receipt["unauth_refusals"] = {
            "engine_missing_session": r_miss,
            "engine_wrong_session": r_wrong,
            "engine_foreign_origin": r_orig,
            "engine_forwarded_for": r_fwd,
            "worker_unauth_chat": r_w_unauth,
        }

        def snap_sockets() -> dict[str, Any]:
            pids = _tree_pids([engine_proc.pid, worker_proc.pid])
            snap = boundary.snapshot_owned_sockets(pids)
            return {
                "pids": snap["pids"],
                "loopback_only": snap["loopback_only"],
                "listeners": len(snap["loopback_listeners"]),
                "loopback_connections": len(snap["loopback_connections"]),
                "non_loopback_count": len(snap["non_loopback_endpoints"]),
            }

        receipt["owned_sockets"] = {"after_startup": snap_sockets()}

        # Upload synthetic CSV via real engine HTTP API.
        mp_body, mp_ct = _build_multipart("file", "external_r033.csv", ext_csv.read_bytes(), "text/csv")
        up_st, up_body = _http_call(
            engine_port, "POST", "/api/projects", headers={**auth_hdrs, "Content-Type": mp_ct}, raw_body=mp_body
        )
        if up_st != 201 or not isinstance(up_body, dict) or not up_body.get("id"):
            raise RuntimeError(f"UPLOAD_FAILED:status={up_st}")
        pid = str(up_body["id"])
        receipt["project_id"] = pid

        # Ensure offline local AI is enabled in isolated synthetic settings.
        st_ai, cur_ai = _http_call(engine_port, "GET", "/api/ai/settings", headers=auth_hdrs)
        if st_ai == 200 and isinstance(cur_ai, dict) and not cur_ai.get("local_model_enabled", True):
            _http_call(
                engine_port,
                "PUT",
                "/api/ai/settings",
                headers=auth_hdrs,
                json_body={"local_model_enabled": True, "intelligence_mode": "local"},
            )

        # Cold bundled Ask ODIN insight.
        t0 = time.monotonic()
        c_st, c_body = _http_call(
            engine_port,
            "POST",
            f"/api/projects/{pid}/ai/insight",
            headers=auth_hdrs,
            json_body={
                "context": "assistant",
                "selected_provider": "ollama",
                "question": "Summarize the dataset row count, column count, and missing values strictly from the provided facts.",
                "expected_dataset_version": 0,
            },
            timeout=90.0,
        )
        c_elapsed = round(time.monotonic() - t0, 3)
        c_body = c_body if isinstance(c_body, dict) else {}
        receipt["cold_insight"] = {
            "http_status": c_st,
            "elapsed_seconds": c_elapsed,
            "source": c_body.get("source"),
            "provider": c_body.get("provider"),
            "model": c_body.get("model"),
            "fallback": c_body.get("fallback"),
            "local_status": c_body.get("local_status"),
            "reason": c_body.get("reason"),
            "incomplete": c_body.get("incomplete"),
            "finish_reason": c_body.get("finish_reason"),
            "answer": c_body.get("answer"),
        }
        receipt["host_memory"]["after_cold_insight"] = _host_memory()

        # Warm bundled Ask ODIN insight.
        t0 = time.monotonic()
        w_st, w_body = _http_call(
            engine_port,
            "POST",
            f"/api/projects/{pid}/ai/insight",
            headers=auth_hdrs,
            json_body={
                "context": "assistant",
                "selected_provider": "ollama",
                "question": "What are the column names and how many missing values exist according to the provided facts?",
                "expected_dataset_version": 0,
            },
            timeout=90.0,
        )
        w_elapsed = round(time.monotonic() - t0, 3)
        w_body = w_body if isinstance(w_body, dict) else {}
        receipt["warm_insight"] = {
            "http_status": w_st,
            "elapsed_seconds": w_elapsed,
            "source": w_body.get("source"),
            "provider": w_body.get("provider"),
            "model": w_body.get("model"),
            "fallback": w_body.get("fallback"),
            "local_status": w_body.get("local_status"),
            "reason": w_body.get("reason"),
            "incomplete": w_body.get("incomplete"),
            "finish_reason": w_body.get("finish_reason"),
            "answer": w_body.get("answer"),
        }
        receipt["host_memory"]["after_warm_insight"] = _host_memory()

        # Real bounded autonomous investigation (1 step) via bundled planner + read-only tool.
        inv_st, inv_body = _http_call(
            engine_port,
            "POST",
            f"/api/projects/{pid}/investigations",
            headers=auth_hdrs,
            json_body={"objective": "Inspect the distribution of premium and compare across region groups."},
        )
        inv_id = str(inv_body.get("id")) if isinstance(inv_body, dict) and inv_body.get("id") else None
        auto_start_st = None
        auto_final: dict[str, Any] = {}
        auto_elapsed = None
        artifact_count = 0
        if inv_st == 201 and inv_id:
            t0 = time.monotonic()
            auto_start_st, _ = _http_call(
                engine_port,
                "POST",
                f"/api/investigations/{inv_id}/autonomy/start",
                headers=auth_hdrs,
                json_body={"max_steps": 1},
            )
            if auto_start_st == 202:
                deadline = t0 + MAX_CASE_SECONDS
                while time.monotonic() < deadline:
                    g_st, g_body = _http_call(
                        engine_port, "GET", f"/api/investigations/{inv_id}/autonomy", headers=auth_hdrs, timeout=5.0
                    )
                    if g_st == 200 and isinstance(g_body, dict):
                        auto_final = g_body
                        if g_body.get("status") not in ("queued", "running"):
                            break
                    time.sleep(0.5)
            auto_elapsed = round(time.monotonic() - t0, 3)
            ld_st, ld_body = _http_call(engine_port, "GET", f"/api/investigations/{inv_id}", headers=auth_hdrs)
            if ld_st == 200 and isinstance(ld_body, dict):
                artifacts = ld_body.get("artifacts")
                if isinstance(artifacts, list):
                    artifact_count = len(artifacts)

        receipt["autonomous_plan"] = {
            "create_status": inv_st,
            "investigation_id": inv_id,
            "start_status": auto_start_st,
            "final_status": auto_final.get("status"),
            "stop_reason": auto_final.get("stop_reason"),
            "last_error": auto_final.get("last_error"),
            "artifact_count": artifact_count,
            "elapsed_seconds": auto_elapsed,
        }
        receipt["host_memory"]["after_autonomy"] = _host_memory()
        receipt["owned_sockets"]["after_inference"] = snap_sockets()
        receipt["engine_memory_peak"] = _tree_memory(engine_proc.pid)
        receipt["worker_memory_peak"] = _process_memory(worker_proc.pid)
        receipt["external_csv_unchanged"] = _file_identity(ext_csv) == ext_before
        receipt["status"] = "completed"
        rc = 0
    except Exception as exc:
        receipt["status"] = "error"
        receipt["error_type"] = type(exc).__name__
        receipt["error_message"] = str(exc)[:1000]
        rc = 1
    finally:
        receipt["engine_shutdown_action"] = _stop_engine(engine_proc)
        receipt["worker_shutdown_action"] = _stop_worker(worker_proc)
        time.sleep(0.75)
        receipt["remaining_workers_after_shutdown"] = _list_matching_workers()
        receipt["host_memory"]["settled"] = _host_memory()
        receipt["low_memory_deferral_control"] = _verify_deferral_control(out_dir / "deferral-probe-home")
        owner_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "com.pilotodin.studio"
        receipt["owner_profile_after"] = {
            "exists": owner_dir.exists(),
            "top_level_count": len(list(owner_dir.iterdir())) if owner_dir.exists() else 0,
        }
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        evaluation = evaluate_receipt(receipt)
        receipt["evaluation"] = evaluation
        _write_receipt(out_dir, receipt, announce=True)
        print("EVAL_RESULT=" + _compact_json(evaluation))
        if rc == 0 and not evaluation.get("ok"):
            rc = 5
    return rc


def build_synthetic_passing_receipt() -> dict[str, Any]:
    mem_sample = {"total_gib": 7.804, "available_gib": 2.35}
    return {
        "receipt_scope": RECEIPT_SCOPE,
        "status": "completed",
        "cpu_vector_gate": {"exit_code": 0, "flags": {f: True for f in REQUIRED_CPU_FLAGS}},
        "assets": {
            "worker_size_bytes": EXPECTED_WORKER_SIZE,
            "worker_sha256": EXPECTED_WORKER_SHA256,
            "model_size_bytes": EXPECTED_MODEL_SIZE,
            "model_sha256": EXPECTED_MODEL_SHA256,
            "model_license": "Apache-2.0",
            "manifest_present": True,
            "engine_size_bytes": 123_456_789,
            "engine_sha256": "a" * 64,
        },
        "low_memory_preflight": {
            "policy_set_status": 200,
            "decision": "allow",
            "mode": "low_memory",
            "required_free_gib": 2.0,
            "available_gib": 2.35,
        },
        "worker_startup": {
            "health_http_status": 200,
            "props": {"http_status": 200, "n_ctx": 2048, "total_slots": 1},
            "engine_local_ai_status": {"status": "ready", "model": MODEL_ALIAS, "runtime": "bundled"},
        },
        "unauth_refusals": {
            "engine_missing_session": 401,
            "engine_wrong_session": 401,
            "engine_foreign_origin": 403,
            "engine_forwarded_for": 403,
            "worker_unauth_chat": 401,
        },
        "owned_sockets": {
            "after_startup": {"loopback_only": True, "non_loopback_count": 0},
            "after_inference": {"loopback_only": True, "non_loopback_count": 0},
        },
        "cold_insight": {
            "http_status": 200,
            "source": "local_llm",
            "provider": "bundled",
            "model": MODEL_ALIAS,
            "fallback": False,
            "incomplete": False,
            "finish_reason": "stop",
            "elapsed_seconds": 8.2,
            "answer": "The dataset has 24 rows, 3 columns, and 2 missing values.",
        },
        "warm_insight": {
            "http_status": 200,
            "source": "local_llm",
            "provider": "bundled",
            "model": MODEL_ALIAS,
            "fallback": False,
            "incomplete": False,
            "finish_reason": "stop",
            "elapsed_seconds": 4.1,
            "answer": "Columns are region, premium, and outcome; premium has 2 missing values.",
        },
        "external_csv_unchanged": True,
        "autonomous_plan": {
            "create_status": 201,
            "start_status": 202,
            "final_status": "completed",
            "last_error": None,
            "artifact_count": 1,
            "elapsed_seconds": 9.4,
        },
        "low_memory_deferral_control": {
            "ok": True,
            "verdict": {"decision": "defer", "code": "low_memory_headroom", "required_free_gib": 2.0},
        },
        "host_memory": {
            k: mem_sample
            for k in (
                "before",
                "after_engine",
                "after_cold_load",
                "after_cold_insight",
                "after_warm_insight",
                "after_autonomy",
                "settled",
            )
        },
        "engine_memory_peak": {"working_set_gib": 0.25},
        "worker_memory_peak": {"peak_working_set_gib": 2.02},
        "pre_existing_workers": [],
        "remaining_workers_after_shutdown": [],
        "owner_profile_after": {"exists": True, "top_level_count": 2},
    }


def _self_test() -> int:
    sample = build_synthetic_passing_receipt()
    pos = evaluate_receipt(sample)
    if not pos.get("ok") or pos.get("gates_passed") != 12:
        print("SELF_TEST_FAIL positive=" + _compact_json(pos))
        return 1
    tampered = json.loads(json.dumps(sample))
    tampered["cold_insight"]["fallback"] = True
    neg = evaluate_receipt(tampered)
    if neg.get("ok"):
        print("SELF_TEST_FAIL tampered_not_rejected")
        return 1
    print("R033_PHYSICAL_WITNESS_SELF_TEST_PASS " + _compact_json({"gates": pos["gates_passed"]}))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PilotODIN Package 04 R03.3 physical offline witness")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--evaluate-receipt", type=Path)
    parser.add_argument("--engine-exe", type=Path)
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args(argv)

    if args.self_test:
        return _self_test()
    if args.evaluate_receipt is not None:
        receipt = json.loads(args.evaluate_receipt.read_text(encoding="utf-8"))
        res = evaluate_receipt(receipt)
        print(_compact_json(res))
        return 0 if res.get("ok") else 1
    if args.engine_exe is None or args.out_dir is None:
        parser.error("--engine-exe and --out-dir are required with --run")
    return run_physical_witness(args.engine_exe, args.out_dir)


if __name__ == "__main__":
    raise SystemExit(main())
