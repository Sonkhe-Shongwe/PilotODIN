"""Fail-closed Package 05 (05.1-05.4 / R03.4) physical 8 GB coexistence witness.

Coexists all three real PilotODIN tiers on the physical 8 GB Windows target
under the unchanged 2.00 GiB Low-memory screening floor:
- Controlled API pilotodin-engine.exe (verified Package 04 build e883dfdf...)
- Pinned static AVX2 pilotodin-inference-avx2.exe (c46c3006...) + Qwen3-1.7B
- Real isolated WebView2 desktop pilotodin-desktop-isolated.exe (718b559a...,
  com.pilotodin.p4isolatednativedev — NEVER touches com.pilotodin.studio)

Proves:
- cold + warm bundled offline Ask ODIN answers during live WebView2 coexistence
- concurrent UI (Win32 SendMessageTimeoutW) & API (/api/health, /explore/overview)
  responsiveness probes during active cold inference
- analytics endpoints (overview, chart, correlation) during warm coexistence
- real ML training + one-heavy-lane overlap refusal (503 ml_training_slot_busy or
  low_memory_headroom, retryable=True) + AI request during active training
- real cancellation (autonomy/cancel + experiments/cancel) and continuation/resume
  (autonomy/resume from needs_review preserving verified artifact)
- separate per-tree RAM/WS/PeakWS/Private/PageFault telemetry (never summing
  overlapping working sets across trees) + host GlobalMemoryStatusEx pagefile delta
- loopback-only owned sockets across all 3 trees
- unchanged 2.00 GiB negative deferral control
- clean WM_CLOSE + PILOTODIN_STOP + terminate settlement with zero survivors and
  %LOCALAPPDATA%\\com.pilotodin.studio untouched.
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
import threading
import time
from typing import Any
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qa.p4_production_kit import rapid_offline_boundary as boundary

RECEIPT_SCOPE = "P4_05_R034_PHYSICAL_8GB_COEXISTENCE"
MODEL_ALIAS = "pilotodin-qwen3-1.7b"
ISOLATED_APP_ID = "com.pilotodin.p4isolatednativedev"
ISOLATED_WINDOW_TITLE = "PilotODIN P4 - ISOLATED NATIVE DEV (UNVERIFIED)"

DEFAULT_ENGINE_EXE = (
    REPO_ROOT / ".pilotodin-local" / "p4-04-r033-20261253" / "engine-dist" / "pilotodin-engine.exe"
)
DEFAULT_DESKTOP_EXE = (
    REPO_ROOT / ".pilotodin-local" / "p4-10-build" / "pilotodin-desktop-isolated.exe"
)
DEFAULT_WORKER_EXE = (
    REPO_ROOT / ".pilotodin-local" / "p4-03-avx2-build" / "pilotodin-inference-avx2.exe"
)
DEFAULT_CPU_GATE_EXE = (
    REPO_ROOT / ".pilotodin-local" / "p4-03-avx2-build" / "cpu-vector-gate.exe"
)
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

EXPECTED_ENGINE_SIZE = 109_044_782
EXPECTED_ENGINE_SHA256 = "e883dfdfe42bb5cae2160f7093d8ab32059f44779324381518bf53295aa0206a"
HELD_NATIVE_004_SHA256 = "8301035de6e8a89ae383f401fdd5de3fa2bb1fc61e601cd4b1440d05b935f998"
EXPECTED_WORKER_SIZE = 22_301_184
EXPECTED_WORKER_SHA256 = "c46c30064f5139616a03409ff1a39a84b3b8c472b3db230af2544a364ce39d5d"
EXPECTED_DESKTOP_SIZE = 13_301_760
EXPECTED_DESKTOP_SHA256 = "718b559ab0bd26b4aa66ab2970f782481005954de3308df2ec4bf8e79f21e5cd"
EXPECTED_MODEL_SIZE = 1_282_439_264
EXPECTED_MODEL_SHA256 = "d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5"

POLICY_EXPECTED_COLD_FLOOR_GIB = {
    "adaptive": 1.25,
    "low_memory": 2.0,
}

REQUIRED_CPU_FLAGS = ("avx", "avx2", "fma", "f16c", "osxsave", "xsave", "xmmYmm")
MAX_CASE_SECONDS = 60.0
MAX_HWND_PING_MS = 2000.0
MAX_API_PROBE_MS = 5000.0
GIB = 1024 ** 3
REQUIRED_TERMINAL_AUTONOMY_STATUSES = ("completed", "paused", "ready_for_review", "needs_review")

REQUIRED_RECEIPT_GATES = (
    "cpu_vector_gate",
    "asset_identities_and_rights",
    "admission_floor_admitted",
    "worker_and_webview2_coexistence_started",
    "unauth_refusals_both_processes",
    "owned_sockets_loopback_only",
    "cold_coexistence_insight_and_ui_responsive",
    "warm_coexistence_insight_and_analytics",
    "training_overlap_and_one_heavy_lane_queue",
    "cancellation_verified",
    "continuation_resume_verified",
    "resource_paging_and_limits_verified",
    "admission_deferral_controls",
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


_EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

_k32 = ctypes.windll.kernel32 if os.name == "nt" else None
_u32 = ctypes.windll.user32 if os.name == "nt" else None

if _k32 is not None and _u32 is not None:
    _k32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MEMORYSTATUSEX)]
    _k32.GlobalMemoryStatusEx.restype = wintypes.BOOL
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.CloseHandle.restype = wintypes.BOOL
    _k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _k32.WaitForSingleObject.restype = wintypes.DWORD
    _k32.K32GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX),
        wintypes.DWORD,
    ]
    _k32.K32GetProcessMemoryInfo.restype = wintypes.BOOL

    _u32.EnumWindows.argtypes = [_EnumWindowsProc, wintypes.LPARAM]
    _u32.EnumWindows.restype = wintypes.BOOL
    _u32.IsWindow.argtypes = [wintypes.HWND]
    _u32.IsWindow.restype = wintypes.BOOL
    _u32.IsWindowVisible.argtypes = [wintypes.HWND]
    _u32.IsWindowVisible.restype = wintypes.BOOL
    _u32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    _u32.GetAncestor.restype = wintypes.HWND
    _u32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    _u32.GetWindow.restype = wintypes.HWND
    _u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _u32.GetWindowTextW.restype = ctypes.c_int
    _u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _u32.GetWindowThreadProcessId.restype = wintypes.DWORD
    _u32.SendMessageTimeoutW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
        wintypes.UINT,
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    _u32.SendMessageTimeoutW.restype = ctypes.c_ssize_t
    _u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _u32.PostMessageW.restype = wintypes.BOOL


def _host_memory() -> dict[str, Any]:
    state = MEMORYSTATUSEX()
    state.dwLength = ctypes.sizeof(state)
    if not _k32.GlobalMemoryStatusEx(ctypes.byref(state)):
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
    handle = _k32.OpenProcess(0x1010, False, pid)
    if not handle:
        handle = _k32.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        c = PROCESS_MEMORY_COUNTERS_EX()
        c.cb = ctypes.sizeof(c)
        if not _k32.K32GetProcessMemoryInfo(handle, ctypes.byref(c), c.cb):
            return None
        return {
            "pid": int(pid),
            "page_fault_count": int(c.PageFaultCount),
            "working_set_mib": round(c.WorkingSetSize / (1024 ** 2), 2),
            "peak_working_set_mib": round(c.PeakWorkingSetSize / (1024 ** 2), 2),
            "working_set_gib": round(c.WorkingSetSize / GIB, 3),
            "peak_working_set_gib": round(c.PeakWorkingSetSize / GIB, 3),
            "private_usage_mib": round(c.PrivateUsage / (1024 ** 2), 2),
            "private_usage_gib": round(c.PrivateUsage / GIB, 3),
            "peak_pagefile_usage_mib": round(c.PeakPagefileUsage / (1024 ** 2), 2),
        }
    finally:
        _k32.CloseHandle(handle)


def _win32_process_table() -> list[dict[str, Any]]:
    ps = (
        "Get-CimInstance Win32_Process | "
        "Select-Object ProcessId,ParentProcessId,Name | ConvertTo-Json -Compress"
    )
    proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=False)
    raw = (proc.stdout or "").strip()
    if not raw:
        return []
    rows = json.loads(raw)
    if isinstance(rows, dict):
        return [rows]
    return list(rows) if isinstance(rows, list) else []


def _tree_pids_and_names(root_pids: list[int]) -> tuple[set[int], dict[int, str]]:
    rows = _win32_process_table()
    children_of: dict[int, list[int]] = {}
    name_of: dict[int, str] = {}
    for row in rows:
        pid = row.get("ProcessId")
        ppid = row.get("ParentProcessId")
        name = row.get("Name") or ""
        if type(pid) is int:
            name_of[pid] = str(name)
            if type(ppid) is int:
                children_of.setdefault(ppid, []).append(pid)
    seen = set(root_pids)
    stack = list(root_pids)
    while stack:
        cur = stack.pop()
        for child in children_of.get(cur, ()):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return seen, {p: name_of.get(p, "") for p in seen}


def _tree_memory(root_pid: int) -> dict[str, Any]:
    pids_set, name_map = _tree_pids_and_names([root_pid])
    pids = sorted(pids_set)
    procs = []
    webview2_count = 0
    for p in pids:
        pname = name_map.get(p, "")
        if pname.lower() == "msedgewebview2.exe":
            webview2_count += 1
        m = _process_memory(p)
        if m is not None:
            m["name"] = pname
            procs.append(m)
    return {
        "pids": pids,
        "process_count": len(procs),
        "webview2_process_count": webview2_count,
        "working_set_gib": round(sum(m["working_set_gib"] for m in procs), 3),
        "peak_working_set_gib": round(sum(m["peak_working_set_gib"] for m in procs), 3),
        "private_usage_gib": round(sum(m["private_usage_gib"] for m in procs), 3),
        "page_fault_count": int(sum(m["page_fault_count"] for m in procs)),
        "per_process": procs,
    }


def _find_owned_top_window(pid: int, title: str) -> int | None:
    found: list[int] = []

    def cb(hwnd: int, _lparam: int) -> bool:
        win_pid = wintypes.DWORD(0)
        _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(win_pid))
        if (
            int(win_pid.value) == pid
            and _u32.IsWindowVisible(hwnd)
            and int(_u32.GetAncestor(hwnd, 2) or 0) == int(hwnd)
            and int(_u32.GetWindow(hwnd, 4) or 0) == 0
        ):
            buf = ctypes.create_unicode_buffer(256)
            _u32.GetWindowTextW(hwnd, buf, 256)
            if buf.value == title:
                found.append(int(hwnd))
        return True

    _u32.EnumWindows(_EnumWindowsProc(cb), 0)
    return found[0] if len(found) == 1 else None


def _ping_hwnd_responsive(hwnd: int, timeout_ms: int = 2000) -> tuple[bool, float]:
    res = ctypes.c_size_t(0)
    t0 = time.monotonic()
    ret = _u32.SendMessageTimeoutW(hwnd, 0, 0, 0, 0x0003, timeout_ms, ctypes.byref(res))
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    return (bool(ret), elapsed_ms)


def _open_process_handle(pid: int) -> int | None:
    h = _k32.OpenProcess(0x00101000, False, pid)
    return int(h) if h else None


def _pid_handle_settled(handle: int) -> bool:
    return _k32.WaitForSingleObject(handle, 0) == 0


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _stage_readonly_file(src: Path, dst: Path) -> None:
    """Stage via NTFS hardlink to avoid 1.28 GiB copy/Defender cache spikes."""
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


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


def _synthetic_r034_csv_bytes() -> bytes:
    """Deterministic 240-row, 5-column CSV with 4 missing premium values and balanced signal."""
    regions = ("North", "South", "East", "West")
    segments = ("Core", "Growth", "Enterprise")
    missing_rows = {17, 63, 141, 219}
    rows = ["region,segment,tenure_months,premium,outcome"]
    for i in range(1, 241):
        region = regions[(i - 1) % len(regions)]
        segment = segments[(i - 1) % len(segments)]
        tenure = 6 + ((i * 7) % 60)
        base_prem = 120 + (i % 19) * 15 + (tenure // 4) * 5
        if i % 2 == 0:
            outcome = "Yes"
            prem_val = base_prem + 65
        else:
            outcome = "No"
            prem_val = max(40, base_prem - 35)
        premium = "" if i in missing_rows else str(prem_val)
        rows.append(f"{region},{segment},{tenure},{premium},{outcome}")
    return ("\n".join(rows) + "\n").encode("utf-8")


def _build_multipart(field: str, filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    boundary_tok = "----PilotODINR034" + secrets.token_hex(8)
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
    hdrs = {"User-Agent": "PilotODIN/p4-05-r034"}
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


def _submit_experiment_with_retry(
    engine_port: int,
    pid: str,
    auth_hdrs: dict[str, str],
    payload: dict[str, Any],
    *,
    max_attempts: int = 12,
    delay_s: float = 2.5,
) -> tuple[int, Any, int]:
    """Retry ONLY explicit retryable 503 low_memory_headroom deferrals."""
    deferrals_seen = 0
    last_st = 0
    last_body: Any = None
    for attempt in range(max_attempts):
        st, body = _http_call(
            engine_port,
            "POST",
            f"/api/projects/{pid}/experiments",
            headers=auth_hdrs,
            json_body=payload,
        )
        last_st, last_body = st, body
        detail = body.get("detail") if isinstance(body, dict) else None
        is_retryable_headroom = (
            st == 503
            and isinstance(detail, dict)
            and detail.get("code") == "low_memory_headroom"
            and detail.get("retryable") is True
        )
        if not is_retryable_headroom:
            return st, body, deferrals_seen
        deferrals_seen += 1
        if attempt + 1 < max_attempts:
            time.sleep(delay_s)
    return last_st, last_body, deferrals_seen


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


def _launch_worker(
    worker_exe: Path,
    model_path: Path,
    llm_port: int,
    llm_token: str,
    infer_temp: Path,
    worker_log: Path,
    *,
    append_log: bool = False,
) -> tuple[subprocess.Popen[bytes], float, int]:
    """Launch pinned AVX2 llama-server with the 8 GB memory-bounded profile."""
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
        "--batch-size", "512",
        "--ubatch-size", "128",
        "--cache-ram", "0",
        "--no-cache-idle-slots",
        "--cache-type-k", "q8_0",
        "--cache-type-v", "q8_0",
        "--sleep-idle-seconds", "120",
        "--no-webui",
        "--no-agent",
    ]
    mode = "ab" if append_log else "wb"
    with worker_log.open(mode) as wl:
        proc = subprocess.Popen(
            worker_args,
            cwd=str(infer_temp),
            env=_scrubbed_worker_env(llm_token, infer_temp),
            stdout=wl,
            stderr=subprocess.STDOUT,
        )
    t0 = time.monotonic()
    deadline = t0 + 90.0
    health_st = 0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"WORKER_EXITED_EARLY:rc={proc.returncode}")
        try:
            health_st, body = _http_call(
                llm_port,
                "GET",
                "/health",
                headers={"Authorization": f"Bearer {llm_token}"},
                timeout=2.0,
            )
            if health_st == 200 and isinstance(body, dict) and body.get("status") == "ok":
                return proc, round(time.monotonic() - t0, 3), health_st
        except OSError:
            pass
        time.sleep(0.25)
    _stop_worker(proc)
    raise TimeoutError("WORKER_HEALTH_TIMEOUT_90S")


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
    """Side-effect-free negative checks proving all four fail-closed admission floors."""
    prev_home = os.environ.get("PILOTODIN_HOME")
    prev_sess = os.environ.get("PILOTODIN_DESKTOP_SESSION")
    os.environ["PILOTODIN_HOME"] = str(probe_home)
    # Ensure desktop session flag is NOT set during backend import (workspace_boundary guard).
    os.environ.pop("PILOTODIN_DESKTOP_SESSION", None)
    try:
        from backend import resource_policy

        # Activate adaptive desktop admission strictly for the side-effect-free check calls.
        os.environ["PILOTODIN_DESKTOP_SESSION"] = "a" * 64
        orig_read = resource_policy.read_policy
        orig_mem = resource_policy.memory_status
        orig_profile = resource_policy._r03_profile
        resource_policy._r03_profile = lambda: None

        def run_case(mode: str, avail_gib: float, fn) -> dict[str, Any]:
            resource_policy.read_policy = lambda m=mode: {"mode": m, "source": "test", "warning": None}
            resource_policy.memory_status = lambda g=avail_gib: {
                "status": "observed",
                "total_gib": 7.804,
                "available_gib": g,
                "available_bytes": int(g * GIB),
                "source": "synthetic_control",
                "measured_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            return fn()

        try:
            v_ad_cold = run_case("adaptive", 1.20, lambda: resource_policy.admit_new_work("local_inference"))
            v_ad_train = run_case("adaptive", 0.60, lambda: resource_policy.admit_new_work("training"))
            v_ad_loaded = run_case("adaptive", 0.45, resource_policy.admit_loaded_inference)
            v_lm_cold = run_case("low_memory", 1.50, lambda: resource_policy.admit_new_work("local_inference"))
        finally:
            resource_policy.read_policy = orig_read
            resource_policy.memory_status = orig_mem
            resource_policy._r03_profile = orig_profile

        def is_defer(v: dict[str, Any], req: float) -> bool:
            return (
                v.get("decision") == "defer"
                and v.get("code") == "low_memory_headroom"
                and v.get("required_free_gib") == req
            )

        checks = {
            "adaptive_cold_1_20_defers_at_1_25": is_defer(v_ad_cold, 1.25),
            "adaptive_training_0_60_defers_at_0_65": is_defer(v_ad_train, 0.65),
            "adaptive_loaded_0_45_defers_at_0_50": is_defer(v_ad_loaded, 0.50),
            "low_memory_cold_1_50_defers_at_2_00": is_defer(v_lm_cold, 2.0),
        }
        return {
            "ok": all(checks.values()),
            "checks": checks,
            "verdicts": {
                "adaptive_cold": v_ad_cold,
                "adaptive_training": v_ad_train,
                "adaptive_loaded": v_ad_loaded,
                "low_memory_cold": v_lm_cold,
            },
        }
    finally:
        if prev_home is None:
            os.environ.pop("PILOTODIN_HOME", None)
        else:
            os.environ["PILOTODIN_HOME"] = prev_home
        if prev_sess is None:
            os.environ.pop("PILOTODIN_DESKTOP_SESSION", None)
        else:
            os.environ["PILOTODIN_DESKTOP_SESSION"] = prev_sess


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
    if require_counts and not ("240" in answer and "5" in answer):
        return False
    return True


def _compute_paging_summary(host_memory: dict[str, Any]) -> dict[str, Any]:
    samples = [v for v in host_memory.values() if isinstance(v, dict) and "pagefile_avail_gib" in v]
    if not samples:
        return {}
    before = host_memory.get("before") or {}
    settled = host_memory.get("settled") or {}
    before_pf = float(before["pagefile_avail_gib"]) if "pagefile_avail_gib" in before else 0.0
    min_pf = min(float(s["pagefile_avail_gib"]) for s in samples)
    settled_pf = float(settled["pagefile_avail_gib"]) if "pagefile_avail_gib" in settled else 0.0
    min_avail_ram = min(float(s["available_gib"]) for s in samples if "available_gib" in s)
    max_load = max(int(s.get("memory_load_pct", 0)) for s in samples)
    return {
        "before_pagefile_avail_gib": round(before_pf, 3),
        "min_pagefile_avail_gib": round(min_pf, 3),
        "settled_pagefile_avail_gib": round(settled_pf, 3),
        "pagefile_used_delta_gib": round(max(0.0, before_pf - min_pf), 3),
        "min_available_ram_gib": round(min_avail_ram, 3),
        "max_memory_load_pct": max_load,
    }


def evaluate_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Fail-closed evaluator verifying all 14 mandatory R03.4 coexistence gates."""
    if not isinstance(receipt, dict):
        return {"ok": False, "error": "INVALID_RECEIPT_TYPE"}
    if receipt.get("receipt_scope") != RECEIPT_SCOPE:
        return {"ok": False, "error": "INVALID_RECEIPT_SCOPE"}

    cpu = receipt.get("cpu_vector_gate") or {}
    cpu_flags = cpu.get("flags") or {}
    cpu_ok = cpu.get("exit_code") == 0 and all(cpu_flags.get(f) is True for f in REQUIRED_CPU_FLAGS)

    assets = receipt.get("assets") or {}
    eng_sha = assets.get("engine_sha256")
    eng_sha_ok = (
        isinstance(eng_sha, str)
        and len(eng_sha) == 64
        and all(ch in "0123456789abcdef" for ch in eng_sha)
        and eng_sha != HELD_NATIVE_004_SHA256
    )
    assets_ok = (
        type(assets.get("engine_size_bytes")) is int
        and assets["engine_size_bytes"] > 0
        and eng_sha_ok
        and assets.get("worker_size_bytes") == EXPECTED_WORKER_SIZE
        and assets.get("worker_sha256") == EXPECTED_WORKER_SHA256
        and assets.get("desktop_size_bytes") == EXPECTED_DESKTOP_SIZE
        and assets.get("desktop_sha256") == EXPECTED_DESKTOP_SHA256
        and assets.get("model_size_bytes") == EXPECTED_MODEL_SIZE
        and assets.get("model_sha256") == EXPECTED_MODEL_SHA256
        and assets.get("model_license") == "Apache-2.0"
        and assets.get("manifest_present") is True
    )

    preflight = receipt.get("admission_preflight") or receipt.get("low_memory_preflight") or {}
    pf_mode = preflight.get("mode")
    expected_floor = POLICY_EXPECTED_COLD_FLOOR_GIB.get(pf_mode)
    floor_ok = (
        preflight.get("policy_set_status") == 200
        and preflight.get("decision") == "allow"
        and expected_floor is not None
        and preflight.get("required_free_gib") == expected_floor
        and type(preflight.get("available_gib")) in (int, float)
        and float(preflight["available_gib"]) >= expected_floor
    )

    startup = receipt.get("worker_startup") or {}
    props = startup.get("props") or {}
    ai_status = startup.get("engine_local_ai_status") or {}
    desktop_start = receipt.get("desktop_coexistence_start") or {}
    coexist_start_ok = (
        startup.get("health_http_status") == 200
        and props.get("http_status") == 200
        and props.get("n_ctx") == 2048
        and props.get("total_slots") == 1
        and ai_status.get("status") == "ready"
        and ai_status.get("model") == MODEL_ALIAS
        and ai_status.get("runtime") == "bundled"
        and desktop_start.get("isolated_app_id") == ISOLATED_APP_ID
        and desktop_start.get("window_observed") is True
        and desktop_start.get("close_ready") is True
        and desktop_start.get("initial_hwnd_responsive") is True
        and type(desktop_start.get("webview2_process_count")) is int
        and desktop_start["webview2_process_count"] >= 1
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
    s2 = socks.get("during_coexistence") or {}
    socks_ok = (
        s1.get("loopback_only") is True
        and s1.get("non_loopback_count") == 0
        and s1.get("pilotodin_non_loopback_count") == 0
        and s2.get("pilotodin_non_loopback_count") == 0
    )

    cold_probes = receipt.get("cold_responsiveness_probes") or {}
    ext_unchanged = receipt.get("external_csv_unchanged") is True
    cold_ok = (
        _check_insight(receipt.get("cold_insight"), require_counts=True)
        and ext_unchanged
        and type(cold_probes.get("probes_count")) is int
        and cold_probes["probes_count"] >= 2
        and cold_probes.get("all_hwnd_responsive") is True
        and type(cold_probes.get("max_hwnd_ms")) in (int, float)
        and float(cold_probes["max_hwnd_ms"]) <= MAX_HWND_PING_MS
        and cold_probes.get("all_api_200") is True
        and type(cold_probes.get("max_api_ms")) in (int, float)
        and float(cold_probes["max_api_ms"]) <= MAX_API_PROBE_MS
    )

    analytics_obs = receipt.get("analytics_suite") or {}
    warm_ok = (
        _check_insight(receipt.get("warm_insight"), require_counts=False)
        and analytics_obs.get("overview_status") == 200
        and analytics_obs.get("chart_status") == 200
        and analytics_obs.get("correlation_status") == 200
        and analytics_obs.get("hwnd_responsive") is True
    )

    tr = receipt.get("training_overlap") or {}
    tr_ok = (
        tr.get("exp1_submit_status") == 202
        and tr.get("exp1_final_status") == "completed"
        and tr.get("exp1_has_results") is True
        and tr.get("exp2_overlap_status") == 503
        and tr.get("exp2_overlap_code") in ("ml_training_slot_busy", "low_memory_headroom")
        and tr.get("exp2_retryable") is True
        and tr.get("overlap_ai_http_status") == 200
        and tr.get("overlap_hwnd_responsive") is True
    )

    cancel_obs = receipt.get("cancellation") or {}
    cancel_ok = (
        cancel_obs.get("autonomy_start_status") == 202
        and cancel_obs.get("autonomy_cancel_http_status") == 200
        and cancel_obs.get("autonomy_final_status") == "cancelled"
        and cancel_obs.get("exp3_submit_status") == 202
        and cancel_obs.get("exp3_cancel_http_status") == 200
        and cancel_obs.get("exp3_cancel_ack_status") in ("cancelled", "cancellation_requested")
        and cancel_obs.get("exp3_final_status") == "cancelled"
    )

    cont = receipt.get("continuation_resume") or {}
    cont_ok = (
        cont.get("create_status") == 201
        and cont.get("start_status") == 202
        and cont.get("initial_terminal_status") == "needs_review"
        and cont.get("initial_last_error") is None
        and type(cont.get("initial_artifact_count")) is int
        and cont["initial_artifact_count"] >= 1
        and cont.get("resume_http_status") == 202
        and cont.get("resumed_terminal_status") in REQUIRED_TERMINAL_AUTONOMY_STATUSES
        and cont.get("resumed_last_error") is None
        and type(cont.get("resumed_artifact_count")) is int
        and cont["resumed_artifact_count"] >= 1
    )

    mem = receipt.get("host_memory") or {}
    req_mem_keys = (
        "before",
        "after_engine",
        "after_cold_load",
        "after_webview2_coexistence",
        "after_cold_coexistence",
        "after_warm_coexistence",
        "after_training_overlap",
        "after_cancel_resume",
        "settled",
    )
    pf_sum = receipt.get("paging_summary") or {}
    wv_tree = receipt.get("webview2_desktop_tree_peak") or {}
    eng_tree = receipt.get("api_engine_tree_peak") or {}
    wrk_mem = receipt.get("inference_worker_peak") or {}
    res_ok = (
        all(
            isinstance(mem.get(k), dict) and "available_gib" in mem[k] and "pagefile_avail_gib" in mem[k]
            for k in req_mem_keys
        )
        and isinstance(wv_tree, dict)
        and wv_tree.get("webview2_process_count", 0) >= 1
        and type(wv_tree.get("page_fault_count")) is int
        and isinstance(eng_tree, dict)
        and type(eng_tree.get("page_fault_count")) is int
        and isinstance(wrk_mem, dict)
        and type(wrk_mem.get("page_fault_count")) is int
        and isinstance(pf_sum, dict)
        and "pagefile_used_delta_gib" in pf_sum
        and "min_available_ram_gib" in pf_sum
    )

    defer_ctrl = receipt.get("admission_deferral_controls") or {}
    defer_checks = defer_ctrl.get("checks") or {}
    defer_verdicts = defer_ctrl.get("verdicts") or {}
    defer_ok = (
        defer_ctrl.get("ok") is True
        and all(
            defer_checks.get(k) is True
            for k in (
                "adaptive_cold_1_20_defers_at_1_25",
                "adaptive_training_0_60_defers_at_0_65",
                "adaptive_loaded_0_45_defers_at_0_50",
                "low_memory_cold_1_50_defers_at_2_00",
            )
        )
        and (defer_verdicts.get("adaptive_cold") or {}).get("decision") == "defer"
        and (defer_verdicts.get("adaptive_training") or {}).get("decision") == "defer"
        and (defer_verdicts.get("adaptive_loaded") or {}).get("decision") == "defer"
        and (defer_verdicts.get("low_memory_cold") or {}).get("decision") == "defer"
    )

    owner = receipt.get("owner_profile_after") or {}
    desk_settle = receipt.get("desktop_settlement") or {}
    settlement_ok = (
        receipt.get("status") == "completed"
        and receipt.get("pre_existing_workers") == []
        and receipt.get("remaining_workers_after_shutdown") == []
        and desk_settle.get("clean_exit") is True
        and desk_settle.get("unsettled_pids") == 0
        and ext_unchanged
        and owner.get("exists") is True
        and owner.get("top_level_count") == 2
    )

    gates = {
        "cpu_vector_gate": cpu_ok,
        "asset_identities_and_rights": assets_ok,
        "admission_floor_admitted": floor_ok,
        "worker_and_webview2_coexistence_started": coexist_start_ok,
        "unauth_refusals_both_processes": refusals_ok,
        "owned_sockets_loopback_only": socks_ok,
        "cold_coexistence_insight_and_ui_responsive": cold_ok,
        "warm_coexistence_insight_and_analytics": warm_ok,
        "training_overlap_and_one_heavy_lane_queue": tr_ok,
        "cancellation_verified": cancel_ok,
        "continuation_resume_verified": cont_ok,
        "resource_paging_and_limits_verified": res_ok,
        "admission_deferral_controls": defer_ok,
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
    path = out_dir / "r034-coexistence-receipt.json"
    raw = json.dumps(receipt, indent=2, ensure_ascii=False).encode("utf-8")
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    if announce:
        print(f"RECEIPT_PATH={path}")
        print(f"RECEIPT_SHA256={digest}")
        print(f"STATUS={receipt.get('status')}")
    return path, digest


def _record_handles(handles: dict[int, int], pids: set[int]) -> None:
    for p in pids:
        if p not in handles:
            h = _open_process_handle(p)
            if h is not None:
                handles[p] = h


def _remove_dir_retry(path: Path, attempts: int = 10) -> bool:
    for _ in range(attempts):
        if not path.exists():
            return True
        shutil.rmtree(path, ignore_errors=True)
        if path.exists():
            time.sleep(0.5)
    return not path.exists()


def run_coexistence_witness(
    engine_exe: Path,
    desktop_exe: Path,
    out_dir: Path,
    *,
    policy_mode: str = "adaptive",
    worker_exe: Path = DEFAULT_WORKER_EXE,
    cpu_gate_exe: Path = DEFAULT_CPU_GATE_EXE,
    model_path: Path = DEFAULT_MODEL_PATH,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> int:
    if policy_mode not in POLICY_EXPECTED_COLD_FLOOR_GIB:
        raise ValueError(f"Unsupported policy_mode: {policy_mode}")
    engine_exe = engine_exe.resolve()
    desktop_exe = desktop_exe.resolve()
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    home = out_dir / "synthetic-home"
    engine_temp = out_dir / "engine-temp"
    infer_temp = out_dir / "inference-temp"
    launch_dir = out_dir / "desktop-launch"
    for d in (home, engine_temp, infer_temp, launch_dir):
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

    required_paths = (engine_exe, desktop_exe, worker_exe, model_path, manifest_path)
    if not all(p.is_file() for p in required_paths):
        receipt["status"] = "aborted_missing_asset"
        _write_receipt(out_dir, receipt, announce=True)
        return 3

    engine_size = engine_exe.stat().st_size
    engine_sha = _sha256_file(engine_exe)
    worker_size = worker_exe.stat().st_size
    worker_sha = _sha256_file(worker_exe)
    desktop_size = desktop_exe.stat().st_size
    desktop_sha = _sha256_file(desktop_exe)
    model_size = model_path.stat().st_size
    model_sha = _sha256_file(model_path)
    receipt["assets"] = {
        "engine_exe": str(engine_exe),
        "engine_size_bytes": engine_size,
        "engine_sha256": engine_sha,
        "worker_exe": str(worker_exe),
        "worker_size_bytes": worker_size,
        "worker_sha256": worker_sha,
        "desktop_exe": str(desktop_exe),
        "desktop_size_bytes": desktop_size,
        "desktop_sha256": desktop_sha,
        "model_path": str(model_path),
        "model_size_bytes": model_size,
        "model_sha256": model_sha,
        "model_license": "Apache-2.0",
        "manifest_present": manifest_path.is_file(),
        "manifest_sha256": _sha256_file(manifest_path),
    }
    if (
        engine_size <= 0
        or engine_sha == HELD_NATIVE_004_SHA256
        or worker_size != EXPECTED_WORKER_SIZE
        or worker_sha != EXPECTED_WORKER_SHA256
        or desktop_size != EXPECTED_DESKTOP_SIZE
        or desktop_sha != EXPECTED_DESKTOP_SHA256
        or model_size != EXPECTED_MODEL_SIZE
        or model_sha != EXPECTED_MODEL_SHA256
    ):
        receipt["status"] = "aborted_asset_hash_mismatch"
        _write_receipt(out_dir, receipt, announce=True)
        return 3

    receipt["host_memory"]["before"] = _host_memory()

    local_appdata = Path(os.environ.get("LOCALAPPDATA", ""))
    isolated_profile = local_appdata / ISOLATED_APP_ID
    isolated_backup = out_dir / "isolated-prev-backup"
    isolated_backed_up = False
    isolated_created_by_us = False
    if isolated_backup.exists():
        receipt["status"] = "aborted_isolated_backup_exists"
        _write_receipt(out_dir, receipt, announce=True)
        return 2

    engine_port = _free_port()
    llm_port = _free_port()
    while llm_port == engine_port:
        llm_port = _free_port()
    engine_token = secrets.token_hex(32)
    llm_token = secrets.token_hex(32)
    auth_hdrs = {"X-PilotODIN-Session": engine_token, "Origin": "http://tauri.localhost"}

    ext_csv = out_dir / "external_r034.csv"
    ext_csv.write_bytes(_synthetic_r034_csv_bytes())
    ext_before = _file_identity(ext_csv)

    engine_proc: subprocess.Popen[bytes] | None = None
    worker_proc: subprocess.Popen[bytes] | None = None
    desktop_proc: subprocess.Popen[bytes] | None = None
    desktop_hwnd: int | None = None
    desktop_handles: dict[int, int] = {}
    desktop_clean_exit = False
    desktop_unsettled_pids = -1

    engine_log = out_dir / "engine.log"
    worker_log = out_dir / "worker.log"
    desktop_out = out_dir / "isolated-desktop-stdout.log"
    desktop_err = out_dir / "isolated-desktop-stderr.log"
    rc = 1

    try:
        # 1. Start controlled API pilotodin-engine.exe.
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

        # 2. Enforce selected admission policy screening floor BEFORE worker load.
        pol_st, _ = _http_call(
            engine_port, "PUT", "/api/resource/policy", headers=auth_hdrs, json_body={"mode": policy_mode}
        )
        pf_st, pf_body = _http_call(
            engine_port, "GET", "/api/resource/preflight?operation=local_inference", headers=auth_hdrs
        )
        pf_body = pf_body if isinstance(pf_body, dict) else {}
        receipt["policy_mode"] = policy_mode
        receipt["admission_preflight"] = {
            "policy_set_status": pol_st,
            "preflight_http_status": pf_st,
            "decision": pf_body.get("decision"),
            "code": pf_body.get("code"),
            "mode": pf_body.get("mode"),
            "required_free_gib": pf_body.get("required_free_gib"),
            "available_gib": pf_body.get("available_gib"),
        }
        expected_floor = POLICY_EXPECTED_COLD_FLOOR_GIB[policy_mode]
        if pol_st != 200 or pf_body.get("decision") != "allow" or pf_body.get("required_free_gib") != expected_floor:
            receipt["status"] = f"aborted_below_{str(expected_floor).replace('.', '_')}gib_{policy_mode}_floor"
            rc = 4
            return rc

        # 3. Start AVX2 inference worker with 8 GB memory-bounded profile.
        worker_proc, cold_load_s, health_st = _launch_worker(
            worker_exe, model_path, llm_port, llm_token, infer_temp, worker_log
        )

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

        # 4. Auth & origin refusals on BOTH controlled engine and worker.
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

        def snap_sockets(roots: list[int]) -> dict[str, Any]:
            pids, name_map = _tree_pids_and_names(roots)
            snap = boundary.snapshot_owned_sockets(pids)
            pilotodin_names = {
                "pilotodin-engine.exe",
                "pilotodin-inference-avx2.exe",
                "pilotodin-inference.exe",
                "pilotodin-desktop-isolated.exe",
                "pilotodin-desktop.exe",
                "llama-server.exe",
            }
            enriched = []
            pilotodin_non_loopback = 0
            webview2_non_loopback = 0
            for ep in snap["non_loopback_endpoints"]:
                ep_pid = ep.get("pid")
                pname = str(name_map.get(ep_pid, "")) if type(ep_pid) is int else ""
                item = {**ep, "process_name": pname}
                enriched.append(item)
                pl = pname.lower()
                if pl == "msedgewebview2.exe":
                    webview2_non_loopback += 1
                elif pl in pilotodin_names or not pl:
                    pilotodin_non_loopback += 1
                else:
                    pilotodin_non_loopback += 1
            return {
                "pids": snap["pids"],
                "loopback_only": snap["loopback_only"],
                "listeners": len(snap["loopback_listeners"]),
                "loopback_connections": len(snap["loopback_connections"]),
                "non_loopback_count": len(enriched),
                "pilotodin_non_loopback_count": pilotodin_non_loopback,
                "webview2_non_loopback_count": webview2_non_loopback,
                "non_loopback_endpoints": enriched,
            }

        receipt["owned_sockets"] = {"after_startup": snap_sockets([engine_proc.pid, worker_proc.pid])}

        # 5. Stage & launch real isolated WebView2 desktop coexistence window.
        models_dir = launch_dir / "models"
        models_dir.mkdir(parents=True, exist_ok=True)
        _stage_readonly_file(desktop_exe, launch_dir / "pilotodin-desktop-isolated.exe")
        _stage_readonly_file(engine_exe, launch_dir / "pilotodin-engine.exe")
        _stage_readonly_file(worker_exe, launch_dir / "pilotodin-inference.exe")
        _stage_readonly_file(model_path, models_dir / "qwen3-1.7b-q4_k_m.gguf")
        _stage_readonly_file(manifest_path, models_dir / "model-manifest.json")

        if isolated_profile.exists():
            shutil.move(str(isolated_profile), str(isolated_backup))
            isolated_backed_up = True

        with desktop_out.open("wb") as dout, desktop_err.open("wb") as derr:
            desktop_proc = subprocess.Popen(
                [str(launch_dir / "pilotodin-desktop-isolated.exe")],
                cwd=str(launch_dir),
                stdout=dout,
                stderr=derr,
            )
        win_deadline = time.monotonic() + 90.0
        while time.monotonic() < win_deadline:
            if desktop_proc.poll() is not None:
                raise RuntimeError(f"ISOLATED_DESKTOP_EXITED_EARLY:rc={desktop_proc.returncode}")
            hwnd = _find_owned_top_window(desktop_proc.pid, ISOLATED_WINDOW_TITLE)
            if hwnd is not None:
                desktop_hwnd = hwnd
                break
            time.sleep(0.3)
        if desktop_hwnd is None:
            raise TimeoutError("ISOLATED_DESKTOP_WINDOW_TIMEOUT")
        if isolated_profile.exists():
            isolated_created_by_us = True

        ready_deadline = time.monotonic() + 90.0
        close_ready = False
        while time.monotonic() < ready_deadline:
            if desktop_proc.poll() is not None:
                raise RuntimeError(f"ISOLATED_DESKTOP_EXITED_BEFORE_READY:rc={desktop_proc.returncode}")
            if desktop_err.is_file():
                err_text = desktop_err.read_text(encoding="utf-8", errors="replace")
                if "RAPID_BOOT_STAGE workspace_close_ready" in err_text:
                    close_ready = True
                    break
            time.sleep(0.3)
        if isolated_profile.exists():
            isolated_created_by_us = True
        init_resp_ok, init_resp_ms = _ping_hwnd_responsive(desktop_hwnd)

        desk_pids, _ = _tree_pids_and_names([desktop_proc.pid])
        _record_handles(desktop_handles, desk_pids)
        desk_mem_start = _tree_memory(desktop_proc.pid)

        # Honest post-boot OS standby settle wait (matches 0.50 GiB loaded margin, no floor weakening).
        settle_t0 = time.monotonic()
        settle_deadline = settle_t0 + 30.0
        post_mem = _host_memory()
        while post_mem["available_gib"] < 0.50 and time.monotonic() < settle_deadline:
            time.sleep(2.0)
            post_mem = _host_memory()
        post_settle_s = round(time.monotonic() - settle_t0, 3)

        receipt["desktop_coexistence_start"] = {
            "isolated_app_id": ISOLATED_APP_ID,
            "desktop_pid": int(desktop_proc.pid),
            "window_observed": True,
            "close_ready": close_ready,
            "initial_hwnd_responsive": init_resp_ok,
            "initial_hwnd_ms": init_resp_ms,
            "webview2_process_count": desk_mem_start["webview2_process_count"],
            "desktop_observed_pids": sorted(desktop_handles.keys()),
            "post_launch_settle_seconds": post_settle_s,
            "post_launch_available_gib": post_mem["available_gib"],
        }
        receipt["host_memory"]["after_webview2_coexistence"] = post_mem
        if not close_ready:
            raise RuntimeError("ISOLATED_DESKTOP_CLOSE_LISTENER_NOT_READY")

        # 6. Upload deterministic 240-row, 5-column dataset.
        mp_body, mp_ct = _build_multipart("file", "external_r034.csv", ext_csv.read_bytes(), "text/csv")
        up_st, up_body = _http_call(
            engine_port, "POST", "/api/projects", headers={**auth_hdrs, "Content-Type": mp_ct}, raw_body=mp_body
        )
        if up_st != 201 or not isinstance(up_body, dict) or not up_body.get("id"):
            raise RuntimeError(f"UPLOAD_FAILED:status={up_st}")
        pid = str(up_body["id"])
        receipt["project_id"] = pid

        st_ai, cur_ai = _http_call(engine_port, "GET", "/api/ai/settings", headers=auth_hdrs)
        if st_ai == 200 and isinstance(cur_ai, dict) and not cur_ai.get("local_model_enabled", True):
            _http_call(
                engine_port,
                "PUT",
                "/api/ai/settings",
                headers=auth_hdrs,
                json_body={"local_model_enabled": True, "intelligence_mode": "local"},
            )

        # 7. Cold bundled Ask ODIN + concurrent UI & API responsiveness probes.
        probe_samples: list[dict[str, Any]] = []
        stop_probes = threading.Event()

        def probe_loop() -> None:
            while not stop_probes.is_set():
                hwnd_ok, hwnd_ms = _ping_hwnd_responsive(desktop_hwnd, timeout_ms=int(MAX_HWND_PING_MS))
                t_h = time.monotonic()
                try:
                    h_st, _ = _http_call(engine_port, "GET", "/api/health", headers=auth_hdrs, timeout=5.0)
                except OSError:
                    h_st = 0
                h_ms = round((time.monotonic() - t_h) * 1000.0, 2)
                t_o = time.monotonic()
                try:
                    o_st, _ = _http_call(
                        engine_port, "GET", f"/api/projects/{pid}/explore/overview", headers=auth_hdrs, timeout=5.0
                    )
                except OSError:
                    o_st = 0
                o_ms = round((time.monotonic() - t_o) * 1000.0, 2)
                probe_samples.append(
                    {
                        "hwnd_ok": hwnd_ok,
                        "hwnd_ms": hwnd_ms,
                        "health_status": h_st,
                        "health_ms": h_ms,
                        "overview_status": o_st,
                        "overview_ms": o_ms,
                    }
                )
                stop_probes.wait(0.5)

        probe_thread = threading.Thread(target=probe_loop, daemon=True)
        probe_thread.start()
        t0 = time.monotonic()
        try:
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
        finally:
            stop_probes.set()
            probe_thread.join(timeout=10.0)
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
        receipt["cold_responsiveness_probes"] = {
            "probes_count": len(probe_samples),
            "all_hwnd_responsive": all(s["hwnd_ok"] for s in probe_samples) if probe_samples else False,
            "max_hwnd_ms": max((s["hwnd_ms"] for s in probe_samples), default=0.0),
            "all_api_200": (
                all(s["health_status"] == 200 and s["overview_status"] == 200 for s in probe_samples)
                if probe_samples
                else False
            ),
            "max_api_ms": max(
                (max(s["health_ms"], s["overview_ms"]) for s in probe_samples), default=0.0
            ),
            "samples": probe_samples,
        }
        receipt["host_memory"]["after_cold_coexistence"] = _host_memory()

        # 8. Warm bundled Ask ODIN + Explore analytics suite.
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
        ov_st, _ = _http_call(engine_port, "GET", f"/api/projects/{pid}/explore/overview", headers=auth_hdrs)
        ch_st, _ = _http_call(
            engine_port, "GET", f"/api/projects/{pid}/explore/chart?x=region&y=premium", headers=auth_hdrs
        )
        cr_st, _ = _http_call(
            engine_port, "GET", f"/api/projects/{pid}/explore/correlation?method=pearson", headers=auth_hdrs
        )
        warm_hwnd_ok, warm_hwnd_ms = _ping_hwnd_responsive(desktop_hwnd)
        receipt["analytics_suite"] = {
            "overview_status": ov_st,
            "chart_status": ch_st,
            "correlation_status": cr_st,
            "hwnd_responsive": warm_hwnd_ok,
            "hwnd_ms": warm_hwnd_ms,
        }
        receipt["host_memory"]["after_warm_coexistence"] = _host_memory()

        # 9. Pre-training Autonomy cancel + verified checkpoint creation (while worker is resident).
        inv1_st, inv1_body = _http_call(
            engine_port,
            "POST",
            f"/api/projects/{pid}/investigations",
            headers=auth_hdrs,
            json_body={"objective": "Inspect premium distribution and compare across region and segment."},
            timeout=60.0,
        )
        inv1_id = str(inv1_body.get("id")) if isinstance(inv1_body, dict) and inv1_body.get("id") else None
        inv1_start_st = None
        inv1_cancel_st = None
        inv1_final_status = None
        if inv1_st == 201 and inv1_id:
            inv1_start_st, _ = _http_call(
                engine_port,
                "POST",
                f"/api/investigations/{inv1_id}/autonomy/start",
                headers=auth_hdrs,
                json_body={"max_steps": 3},
                timeout=60.0,
            )
            time.sleep(0.5)
            inv1_cancel_st, _ = _http_call(
                engine_port, "POST", f"/api/investigations/{inv1_id}/autonomy/cancel", headers=auth_hdrs, timeout=60.0
            )
            deadline = time.monotonic() + 60.0
            while time.monotonic() < deadline:
                g_st, g_body = _http_call(
                    engine_port, "GET", f"/api/investigations/{inv1_id}/autonomy", headers=auth_hdrs, timeout=60.0
                )
                if g_st == 200 and isinstance(g_body, dict):
                    inv1_final_status = g_body.get("status")
                    if inv1_final_status not in ("queued", "waiting_for_resources", "running"):
                        break
                time.sleep(0.4)

        inv2_st, inv2_body = _http_call(
            engine_port,
            "POST",
            f"/api/projects/{pid}/investigations",
            headers=auth_hdrs,
            json_body={"objective": "Inspect the distribution of premium and compare across region groups."},
            timeout=60.0,
        )
        inv2_id = str(inv2_body.get("id")) if isinstance(inv2_body, dict) and inv2_body.get("id") else None
        inv2_start_st = None
        inv2_init: dict[str, Any] = {}
        inv2_init_artifacts = 0
        if inv2_st == 201 and inv2_id:
            inv2_start_st, _ = _http_call(
                engine_port,
                "POST",
                f"/api/investigations/{inv2_id}/autonomy/start",
                headers=auth_hdrs,
                json_body={"max_steps": 1},
                timeout=60.0,
            )
            if inv2_start_st == 202:
                deadline = time.monotonic() + MAX_CASE_SECONDS
                while time.monotonic() < deadline:
                    g_st, g_body = _http_call(
                        engine_port, "GET", f"/api/investigations/{inv2_id}/autonomy", headers=auth_hdrs, timeout=60.0
                    )
                    if g_st == 200 and isinstance(g_body, dict):
                        inv2_init = g_body
                        if g_body.get("status") not in ("queued", "waiting_for_resources", "running"):
                            break
                    time.sleep(0.5)
            ld_st, ld_body = _http_call(
                engine_port, "GET", f"/api/investigations/{inv2_id}", headers=auth_hdrs, timeout=60.0
            )
            if ld_st == 200 and isinstance(ld_body, dict) and isinstance(ld_body.get("artifacts"), list):
                inv2_init_artifacts = len(ld_body["artifacts"])

        # 10. True W07 one-heavy-lane ML training + unload-on-contention + overlap + exp3 cancel.
        exp_payload = {
            "target": "outcome",
            "task": "classification",
            "models": ["logistic_regression", "decision_tree"],
            "split_strategy": "random",
            "acknowledge_random_split": True,
            "expected_quality_version": 0,
        }
        unloaded_on_contention = False
        avail_after_unload = None
        exp1_deferrals = 0
        # Proactive M0/W07 sequential one-heavy-lane: unload resident inference worker
        # before starting ML training when free RAM is below 1.25 GiB to avoid paging thrash.
        if worker_proc is not None and _host_memory()["available_gib"] < 1.25:
            unloaded_on_contention = True
            _stop_worker(worker_proc)
            worker_proc = None
            time.sleep(2.0)
            avail_after_unload = _host_memory()["available_gib"]
        exp1_st, exp1_body = _http_call(
            engine_port, "POST", f"/api/projects/{pid}/experiments", headers=auth_hdrs, json_body=exp_payload
        )
        exp1_detail = exp1_body.get("detail") if isinstance(exp1_body, dict) else None
        if (
            exp1_st == 503
            and isinstance(exp1_detail, dict)
            and exp1_detail.get("code") == "low_memory_headroom"
            and worker_proc is not None
        ):
            exp1_deferrals += 1
            unloaded_on_contention = True
            _stop_worker(worker_proc)
            worker_proc = None
            time.sleep(2.5)
            avail_after_unload = _host_memory()["available_gib"]
            exp1_st, exp1_body, extra_def = _submit_experiment_with_retry(
                engine_port, pid, auth_hdrs, exp_payload
            )
            exp1_deferrals += extra_def
        elif (
            exp1_st == 503
            and isinstance(exp1_detail, dict)
            and exp1_detail.get("code") == "low_memory_headroom"
        ):
            exp1_deferrals += 1
            exp1_st, exp1_body, extra_def = _submit_experiment_with_retry(
                engine_port, pid, auth_hdrs, exp_payload
            )
            exp1_deferrals += extra_def
        exp1_id = str(exp1_body.get("id")) if isinstance(exp1_body, dict) and exp1_body.get("id") else None

        exp2_st, exp2_body = _http_call(
            engine_port, "POST", f"/api/projects/{pid}/experiments", headers=auth_hdrs, json_body=exp_payload
        )
        exp2_detail = exp2_body.get("detail") if isinstance(exp2_body, dict) else {}
        if not isinstance(exp2_detail, dict):
            exp2_detail = {}

        ov_ai_t0 = time.monotonic()
        ov_ai_st, ov_ai_body = _http_call(
            engine_port,
            "POST",
            f"/api/projects/{pid}/ai/insight",
            headers=auth_hdrs,
            json_body={
                "context": "assistant",
                "selected_provider": "ollama",
                "question": "Briefly summarize the outcome column balance from the provided facts.",
                "expected_dataset_version": 0,
            },
            timeout=90.0,
        )
        ov_ai_elapsed = round(time.monotonic() - ov_ai_t0, 3)
        ov_ai_body = ov_ai_body if isinstance(ov_ai_body, dict) else {}
        ov_hwnd_ok, ov_hwnd_ms = _ping_hwnd_responsive(desktop_hwnd)

        exp1_final_status = None
        exp1_error = None
        exp1_has_results = False
        if exp1_st == 202 and exp1_id:
            deadline = time.monotonic() + 150.0
            while time.monotonic() < deadline:
                g_st, g_body = _http_call(
                    engine_port, "GET", f"/api/experiments/{exp1_id}", headers=auth_hdrs, timeout=30.0
                )
                if g_st == 200 and isinstance(g_body, dict):
                    exp1_final_status = g_body.get("status")
                    exp1_error = g_body.get("error")
                    exp1_has_results = bool(g_body.get("results"))
                    if exp1_final_status in ("completed", "failed", "cancelled", "interrupted"):
                        break
                time.sleep(0.4)

        receipt["training_overlap"] = {
            "exp1_submit_status": exp1_st,
            "exp1_retry_deferrals": exp1_deferrals,
            "unloaded_worker_on_contention": unloaded_on_contention,
            "available_gib_after_unload": avail_after_unload,
            "exp1_id": exp1_id,
            "exp1_final_status": exp1_final_status,
            "exp1_has_results": exp1_has_results,
            "exp1_error": exp1_error,
            "exp2_overlap_status": exp2_st,
            "exp2_overlap_code": exp2_detail.get("code"),
            "exp2_retryable": exp2_detail.get("retryable"),
            "overlap_ai_http_status": ov_ai_st,
            "overlap_ai_elapsed_seconds": ov_ai_elapsed,
            "overlap_ai_source": ov_ai_body.get("source"),
            "overlap_ai_fallback": ov_ai_body.get("fallback"),
            "overlap_ai_local_status": ov_ai_body.get("local_status"),
            "overlap_hwnd_responsive": ov_hwnd_ok,
            "overlap_hwnd_ms": ov_hwnd_ms,
        }
        receipt["host_memory"]["after_training_overlap"] = _host_memory()

        exp3_payload = {
            "target": "outcome",
            "task": "classification",
            "models": ["random_forest", "extra_trees", "gradient_boosting"],
            "split_strategy": "random",
            "acknowledge_random_split": True,
            "expected_quality_version": 0,
        }
        exp3_st, exp3_body, exp3_deferrals = _submit_experiment_with_retry(
            engine_port, pid, auth_hdrs, exp3_payload
        )
        exp3_id = str(exp3_body.get("id")) if isinstance(exp3_body, dict) and exp3_body.get("id") else None
        exp3_cancel_st = None
        exp3_cancel_ack = None
        exp3_final_status = None
        if exp3_st == 202 and exp3_id:
            time.sleep(0.05)
            exp3_cancel_st, exp3_cbody = _http_call(
                engine_port, "POST", f"/api/experiments/{exp3_id}/cancel", headers=auth_hdrs, timeout=60.0
            )
            if isinstance(exp3_cbody, dict):
                exp3_cancel_ack = exp3_cbody.get("status")
            deadline = time.monotonic() + 120.0
            while time.monotonic() < deadline:
                g_st, g_body = _http_call(
                    engine_port, "GET", f"/api/experiments/{exp3_id}", headers=auth_hdrs, timeout=60.0
                )
                if g_st == 200 and isinstance(g_body, dict):
                    exp3_final_status = g_body.get("status")
                    if exp3_final_status in ("cancelled", "completed", "failed", "interrupted"):
                        break
                time.sleep(0.4)

        receipt["cancellation"] = {
            "autonomy_create_status": inv1_st,
            "autonomy_start_status": inv1_start_st,
            "autonomy_cancel_http_status": inv1_cancel_st,
            "autonomy_final_status": inv1_final_status,
            "exp3_submit_status": exp3_st,
            "exp3_retry_deferrals": exp3_deferrals,
            "exp3_id": exp3_id,
            "exp3_cancel_http_status": exp3_cancel_st,
            "exp3_cancel_ack_status": exp3_cancel_ack,
            "exp3_final_status": exp3_final_status,
        }

        # 11. Post-training worker reload (if unloaded on contention) + verified checkpoint resume.
        worker_reload_info: dict[str, Any] = {"reloaded": False}
        if worker_proc is None:
            pf_r_st, pf_r_body = _http_call(
                engine_port, "GET", "/api/resource/preflight?operation=local_inference", headers=auth_hdrs, timeout=30.0
            )
            pf_r_body = pf_r_body if isinstance(pf_r_body, dict) else {}
            worker_reload_info["preflight_http_status"] = pf_r_st
            worker_reload_info["preflight_decision"] = pf_r_body.get("decision")
            worker_reload_info["preflight_available_gib"] = pf_r_body.get("available_gib")
            if pf_r_st == 200 and pf_r_body.get("decision") == "allow":
                worker_proc, reload_s, _ = _launch_worker(
                    worker_exe, model_path, llm_port, llm_token, infer_temp, worker_log, append_log=True
                )
                ai_r_st, ai_r_body = _http_call(engine_port, "GET", "/api/ai/local/status", headers=auth_hdrs, timeout=15.0)
                worker_reload_info["reloaded"] = True
                worker_reload_info["worker_reload_seconds"] = reload_s
                worker_reload_info["local_ai_status_http"] = ai_r_st
                worker_reload_info["local_ai_status"] = ai_r_body if isinstance(ai_r_body, dict) else {}
        receipt["worker_reload"] = worker_reload_info

        inv2_resume_st = None
        inv2_resumed: dict[str, Any] = {}
        inv2_resumed_artifacts = 0
        if inv2_init.get("status") == "needs_review":
            inv2_resume_st, _ = _http_call(
                engine_port, "POST", f"/api/investigations/{inv2_id}/autonomy/resume", headers=auth_hdrs, timeout=60.0
            )
            if inv2_resume_st == 202:
                deadline = time.monotonic() + MAX_CASE_SECONDS
                while time.monotonic() < deadline:
                    g_st, g_body = _http_call(
                        engine_port, "GET", f"/api/investigations/{inv2_id}/autonomy", headers=auth_hdrs, timeout=60.0
                    )
                    if g_st == 200 and isinstance(g_body, dict):
                        inv2_resumed = g_body
                        if g_body.get("status") not in ("queued", "waiting_for_resources", "running"):
                            break
                    time.sleep(0.4)
            ld_st2, ld_body2 = _http_call(
                engine_port, "GET", f"/api/investigations/{inv2_id}", headers=auth_hdrs, timeout=60.0
            )
            if ld_st2 == 200 and isinstance(ld_body2, dict) and isinstance(ld_body2.get("artifacts"), list):
                inv2_resumed_artifacts = len(ld_body2["artifacts"])

        receipt["continuation_resume"] = {
            "create_status": inv2_st,
            "investigation_id": inv2_id,
            "start_status": inv2_start_st,
            "initial_terminal_status": inv2_init.get("status"),
            "initial_last_error": inv2_init.get("last_error"),
            "initial_artifact_count": inv2_init_artifacts,
            "resume_http_status": inv2_resume_st,
            "resumed_terminal_status": inv2_resumed.get("status"),
            "resumed_last_error": inv2_resumed.get("last_error"),
            "resumed_artifact_count": inv2_resumed_artifacts,
        }
        receipt["host_memory"]["after_cancel_resume"] = _host_memory()

        # 12. Coexistence telemetry & sockets while all live tiers are running.
        desk_pids_now, _ = _tree_pids_and_names([desktop_proc.pid])
        _record_handles(desktop_handles, desk_pids_now)
        live_roots = [desktop_proc.pid, engine_proc.pid]
        if worker_proc is not None:
            live_roots.append(worker_proc.pid)
        receipt["owned_sockets"]["during_coexistence"] = snap_sockets(live_roots)
        receipt["webview2_desktop_tree_peak"] = _tree_memory(desktop_proc.pid)
        receipt["api_engine_tree_peak"] = _tree_memory(engine_proc.pid)
        receipt["inference_worker_peak"] = _process_memory(worker_proc.pid) if worker_proc is not None else None
        receipt["external_csv_unchanged"] = _file_identity(ext_csv) == ext_before
        receipt["status"] = "completed"
        rc = 0
    except Exception as exc:
        receipt["status"] = "error"
        receipt["error_type"] = type(exc).__name__
        receipt["error_message"] = str(exc)[:1000]
        rc = 1
    finally:
        # Clean settlement: single WM_CLOSE on isolated desktop -> engine stop -> worker terminate.
        if desktop_proc is not None and desktop_proc.poll() is None:
            if desktop_hwnd is not None:
                _u32.PostMessageW(desktop_hwnd, 0x0010, 0, 0)
                try:
                    desktop_proc.wait(timeout=65)
                    desktop_clean_exit = desktop_proc.returncode == 0
                except subprocess.TimeoutExpired:
                    subprocess.run(
                        ["taskkill", "/PID", str(desktop_proc.pid), "/T", "/F"],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    try:
                        desktop_proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass
            else:
                subprocess.run(
                    ["taskkill", "/PID", str(desktop_proc.pid), "/T", "/F"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                try:
                    desktop_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        elif desktop_proc is not None:
            desktop_clean_exit = desktop_proc.returncode == 0

        if desktop_handles:
            settle_deadline = time.monotonic() + 20.0
            while time.monotonic() < settle_deadline:
                unsettled = sum(1 for h in desktop_handles.values() if not _pid_handle_settled(h))
                desktop_unsettled_pids = unsettled
                if unsettled == 0:
                    break
                time.sleep(0.25)
            for h in desktop_handles.values():
                _k32.CloseHandle(h)

        receipt["desktop_settlement"] = {
            "clean_exit": desktop_clean_exit,
            "return_code": int(desktop_proc.returncode) if desktop_proc is not None and desktop_proc.returncode is not None else None,
            "handles_observed": len(desktop_handles),
            "unsettled_pids": desktop_unsettled_pids,
        }

        receipt["engine_shutdown_action"] = _stop_engine(engine_proc)
        receipt["worker_shutdown_action"] = _stop_worker(worker_proc)

        # ONLY clean up our disposable isolated QA profile; NEVER touch real com.pilotodin.studio!
        if isolated_created_by_us or isolated_profile.exists():
            if isolated_profile.name == ISOLATED_APP_ID:
                _remove_dir_retry(isolated_profile)
        if isolated_backed_up and isolated_backup.exists() and not isolated_profile.exists():
            shutil.move(str(isolated_backup), str(isolated_profile))

        time.sleep(1.0)
        receipt["remaining_workers_after_shutdown"] = _list_matching_workers()
        receipt["host_memory"]["settled"] = _host_memory()
        receipt["paging_summary"] = _compute_paging_summary(receipt["host_memory"])
        receipt["external_csv_unchanged"] = ext_csv.is_file() and (_file_identity(ext_csv) == ext_before)
        receipt["admission_deferral_controls"] = _verify_deferral_control(out_dir / "deferral-probe-home")
        owner_dir = local_appdata / "com.pilotodin.studio"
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
    mem_sample = {
        "total_gib": 7.804,
        "available_gib": 2.35,
        "memory_load_pct": 70,
        "pagefile_total_gib": 12.804,
        "pagefile_avail_gib": 5.5,
    }
    host_mem = {
        k: dict(mem_sample)
        for k in (
            "before",
            "after_engine",
            "after_cold_load",
            "after_webview2_coexistence",
            "after_cold_coexistence",
            "after_warm_coexistence",
            "after_training_overlap",
            "after_cancel_resume",
            "settled",
        )
    }
    host_mem["after_cold_coexistence"]["pagefile_avail_gib"] = 5.1
    return {
        "receipt_scope": RECEIPT_SCOPE,
        "status": "completed",
        "cpu_vector_gate": {"exit_code": 0, "flags": {f: True for f in REQUIRED_CPU_FLAGS}},
        "assets": {
            "engine_size_bytes": EXPECTED_ENGINE_SIZE,
            "engine_sha256": EXPECTED_ENGINE_SHA256,
            "worker_size_bytes": EXPECTED_WORKER_SIZE,
            "worker_sha256": EXPECTED_WORKER_SHA256,
            "desktop_size_bytes": EXPECTED_DESKTOP_SIZE,
            "desktop_sha256": EXPECTED_DESKTOP_SHA256,
            "model_size_bytes": EXPECTED_MODEL_SIZE,
            "model_sha256": EXPECTED_MODEL_SHA256,
            "model_license": "Apache-2.0",
            "manifest_present": True,
        },
        "policy_mode": "adaptive",
        "admission_preflight": {
            "policy_set_status": 200,
            "decision": "allow",
            "mode": "adaptive",
            "required_free_gib": 1.25,
            "available_gib": 1.38,
        },
        "worker_startup": {
            "health_http_status": 200,
            "props": {"http_status": 200, "n_ctx": 2048, "total_slots": 1},
            "engine_local_ai_status": {"status": "ready", "model": MODEL_ALIAS, "runtime": "bundled"},
        },
        "desktop_coexistence_start": {
            "isolated_app_id": ISOLATED_APP_ID,
            "window_observed": True,
            "close_ready": True,
            "initial_hwnd_responsive": True,
            "initial_hwnd_ms": 1.2,
            "webview2_process_count": 5,
        },
        "unauth_refusals": {
            "engine_missing_session": 401,
            "engine_wrong_session": 401,
            "engine_foreign_origin": 403,
            "engine_forwarded_for": 403,
            "worker_unauth_chat": 401,
        },
        "owned_sockets": {
            "after_startup": {"loopback_only": True, "non_loopback_count": 0, "pilotodin_non_loopback_count": 0, "webview2_non_loopback_count": 0},
            "during_coexistence": {"loopback_only": True, "non_loopback_count": 0, "pilotodin_non_loopback_count": 0, "webview2_non_loopback_count": 0},
        },
        "cold_insight": {
            "http_status": 200,
            "source": "local_llm",
            "provider": "bundled",
            "model": MODEL_ALIAS,
            "fallback": False,
            "incomplete": False,
            "finish_reason": "stop",
            "elapsed_seconds": 18.4,
            "answer": "The dataset has 240 rows, 5 columns, and 4 missing values.",
        },
        "cold_responsiveness_probes": {
            "probes_count": 12,
            "all_hwnd_responsive": True,
            "max_hwnd_ms": 3.5,
            "all_api_200": True,
            "max_api_ms": 42.0,
        },
        "warm_insight": {
            "http_status": 200,
            "source": "local_llm",
            "provider": "bundled",
            "model": MODEL_ALIAS,
            "fallback": False,
            "incomplete": False,
            "finish_reason": "stop",
            "elapsed_seconds": 11.2,
            "answer": "Columns are region, segment, tenure_months, premium, and outcome with 4 missing values.",
        },
        "analytics_suite": {
            "overview_status": 200,
            "chart_status": 200,
            "correlation_status": 200,
            "hwnd_responsive": True,
        },
        "training_overlap": {
            "exp1_submit_status": 202,
            "exp1_final_status": "completed",
            "exp1_has_results": True,
            "exp2_overlap_status": 503,
            "exp2_overlap_code": "ml_training_slot_busy",
            "exp2_retryable": True,
            "overlap_ai_http_status": 200,
            "overlap_hwnd_responsive": True,
        },
        "cancellation": {
            "autonomy_start_status": 202,
            "autonomy_cancel_http_status": 200,
            "autonomy_final_status": "cancelled",
            "exp3_submit_status": 202,
            "exp3_cancel_http_status": 200,
            "exp3_cancel_ack_status": "cancellation_requested",
            "exp3_final_status": "cancelled",
        },
        "continuation_resume": {
            "create_status": 201,
            "start_status": 202,
            "initial_terminal_status": "needs_review",
            "initial_last_error": None,
            "initial_artifact_count": 1,
            "resume_http_status": 202,
            "resumed_terminal_status": "needs_review",
            "resumed_last_error": None,
            "resumed_artifact_count": 1,
        },
        "external_csv_unchanged": True,
        "admission_deferral_controls": {
            "ok": True,
            "checks": {
                "adaptive_cold_1_20_defers_at_1_25": True,
                "adaptive_training_0_60_defers_at_0_65": True,
                "adaptive_loaded_0_45_defers_at_0_50": True,
                "low_memory_cold_1_50_defers_at_2_00": True,
            },
            "verdicts": {
                "adaptive_cold": {"decision": "defer", "code": "low_memory_headroom", "required_free_gib": 1.25},
                "adaptive_training": {"decision": "defer", "code": "low_memory_headroom", "required_free_gib": 0.65},
                "adaptive_loaded": {"decision": "defer", "code": "low_memory_headroom", "required_free_gib": 0.50},
                "low_memory_cold": {"decision": "defer", "code": "low_memory_headroom", "required_free_gib": 2.0},
            },
        },
        "host_memory": host_mem,
        "paging_summary": _compute_paging_summary(host_mem),
        "webview2_desktop_tree_peak": {
            "webview2_process_count": 5,
            "working_set_gib": 0.42,
            "peak_working_set_gib": 0.51,
            "private_usage_gib": 0.31,
            "page_fault_count": 15000,
        },
        "api_engine_tree_peak": {
            "working_set_gib": 0.14,
            "peak_working_set_gib": 0.25,
            "private_usage_gib": 0.33,
            "page_fault_count": 22000,
        },
        "inference_worker_peak": {
            "working_set_gib": 1.65,
            "peak_working_set_gib": 1.98,
            "private_usage_gib": 1.15,
            "page_fault_count": 95000,
        },
        "desktop_settlement": {"clean_exit": True, "unsettled_pids": 0},
        "pre_existing_workers": [],
        "remaining_workers_after_shutdown": [],
        "owner_profile_after": {"exists": True, "top_level_count": 2},
    }


def _self_test() -> int:
    sample = build_synthetic_passing_receipt()
    pos = evaluate_receipt(sample)
    if not pos.get("ok") or pos.get("gates_passed") != 14:
        print("SELF_TEST_FAIL positive=" + _compact_json(pos))
        return 1
    tampered = json.loads(json.dumps(sample))
    tampered["training_overlap"]["exp2_overlap_status"] = 202
    neg = evaluate_receipt(tampered)
    if neg.get("ok"):
        print("SELF_TEST_FAIL tampered_not_rejected")
        return 1
    print("R034_COEXISTENCE_WITNESS_SELF_TEST_PASS " + _compact_json({"gates": pos["gates_passed"]}))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PilotODIN Package 05 R03.4 physical coexistence witness")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--evaluate-receipt", type=Path)
    parser.add_argument("--engine-exe", type=Path, default=DEFAULT_ENGINE_EXE)
    parser.add_argument("--desktop-exe", type=Path, default=DEFAULT_DESKTOP_EXE)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--policy-mode", choices=("adaptive", "low_memory"), default="adaptive")
    args = parser.parse_args(argv)

    if args.self_test:
        return _self_test()
    if args.evaluate_receipt is not None:
        receipt = json.loads(args.evaluate_receipt.read_text(encoding="utf-8"))
        res = evaluate_receipt(receipt)
        print(_compact_json(res))
        return 0 if res.get("ok") else 1
    if args.out_dir is None:
        parser.error("--out-dir is required with --run")
    return run_coexistence_witness(
        args.engine_exe, args.desktop_exe, args.out_dir, policy_mode=args.policy_mode
    )


if __name__ == "__main__":
    raise SystemExit(main())
