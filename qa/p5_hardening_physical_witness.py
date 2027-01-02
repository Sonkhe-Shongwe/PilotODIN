"""Automated physical 8 GB Windows hardening witness for Phase P5.

Runs an isolated real ``backend.desktop_runner`` subprocess using real
``GlobalMemoryStatusEx`` under Adaptive admission (``1.25 / 0.65 / 0.50 GiB``).
Never touches ``%LOCALAPPDATA%\\com.pilotodin.studio`` or real user datasets.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / ".pilotodin-local" / "p5-hardening-20261231"
RECEIPT_PATH = OUT_DIR / "p5-hardening-receipt.json"
sys.path.insert(0, str(ROOT))

import ctypes

from backend.desktop_runner import SHUTDOWN_REQUEST


def _measure_memory() -> dict[str, object]:
    observed_at = datetime.now(timezone.utc).isoformat()
    if sys.platform != "win32":
        return {"status": "unavailable", "total_gib": None, "available_gib": None, "measured_at_utc": observed_at}

    class MEMORYSTATUSEX(ctypes.Structure):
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

    state = MEMORYSTATUSEX()
    state.dwLength = ctypes.sizeof(state)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
        return {"status": "unavailable", "total_gib": None, "available_gib": None, "measured_at_utc": observed_at}
    gib = 1024 ** 3
    return {
        "status": "observed",
        "total_gib": round(int(state.ullTotalPhys) / gib, 3),
        "available_gib": round(int(state.ullAvailPhys) / gib, 3),
        "pagefile_total_gib": round(int(state.ullTotalPageFile) / gib, 3),
        "pagefile_avail_gib": round(int(state.ullAvailPageFile) / gib, 3),
        "source": "windows_global_memory_status",
        "measured_at_utc": observed_at,
    }


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _clean_env() -> dict[str, str]:
    return {
        k: v for k, v in os.environ.items()
        if not k.upper().startswith(("PILOTODIN_", "VITE_PILOTODIN_"))
    }


def _http(port: int, token: str, method: str, path: str, payload=None, *, raw_body: bytes | None = None, content_type: str | None = None, timeout: float = 20.0):
    headers = {"X-PilotODIN-Session": token, "Origin": "http://tauri.localhost"}
    body = raw_body
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif content_type:
        headers["Content-Type"] = content_type
    con = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        con.request(method, path, body=body, headers=headers)
        resp = con.getresponse()
        raw = resp.read()
        return resp.status, json.loads(raw.decode("utf-8")) if raw else None
    finally:
        con.close()


def _multipart_csv(filename: str, csv_bytes: bytes) -> tuple[bytes, str]:
    boundary = "----PilotODINP5HW" + secrets.token_hex(8)
    body = b"".join([
        f"--{boundary}\r\n".encode("ascii"),
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode("utf-8"),
        b"Content-Type: text/csv\r\n\r\n",
        csv_bytes,
        f"\r\n--{boundary}--\r\n".encode("ascii"),
    ])
    return body, f"multipart/form-data; boundary={boundary}"


def _csv_bytes(rows: int = 900) -> bytes:
    lines = ["Region,F1,F2,F3,F4,Outcome"]
    for i in range(rows):
        reg = ("North", "South", "East", "West")[i % 4]
        f1 = round((i * 1.37) % 100, 3)
        f2 = round((i * 2.91) % 50, 3)
        f3 = round(((i % 19) - 9) * 1.4, 3)
        f4 = round((i * 0.77) % 25, 3)
        out = "Y" if (f1 + f2 + (10 if reg in ("North", "East") else -8)) > 70 else "N"
        lines.append(f"{reg},{f1},{f2},{f3},{f4},{out}")
    return ("\n".join(lines) + "\n").encode("utf-8")


@contextmanager
def _loopback_mock_llm(handler_fn):
    token = secrets.token_hex(24)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _send(self, code: int, obj: dict):
            raw = json.dumps(obj).encode("utf-8")
            try:
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            except OSError:
                return

        def do_GET(self):
            if self.headers.get("Authorization") != f"Bearer {token}":
                self._send(401, {"error": "unauthorized"})
                return
            if self.path == "/health":
                self._send(200, {"status": "ok"})
            elif self.path == "/v1/models":
                self._send(200, {"data": [{"id": "pilotodin-qwen3-1.7b"}]})
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):
            if self.headers.get("Authorization") != f"Bearer {token}":
                self._send(401, {"error": "unauthorized"})
                return
            raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            ctx = json.loads(json.loads(raw.decode("utf-8"))["messages"][-1]["content"])
            reply = handler_fn(ctx)
            if reply is None:
                return
            self._send(200, {"choices": [{"message": {"content": json.dumps(reply)}, "finish_reason": "stop"}]})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        yield server.server_address[1], token
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=3)


def _start_runner(home: Path, llm_port: int, llm_token: str):
    port = _free_port()
    token = secrets.token_hex(32)
    env = {
        **_clean_env(),
        "PYTHONPATH": str(ROOT),
        "PILOTODIN_HOME": str(home),
        "PILOTODIN_DESKTOP_SESSION": token,
        "PILOTODIN_DESKTOP_PORT": str(port),
        "PILOTODIN_DESKTOP_ALLOW_DEV": "0",
        "PILOTODIN_DESKTOP_WATCH_STDIN": "1",
        "PILOTODIN_ADAPTIVE_ADMISSION": "1",
        "PILOTODIN_BUNDLED_LLM_PORT": str(llm_port),
        "PILOTODIN_BUNDLED_LLM_TOKEN": llm_token,
    }
    proc = subprocess.Popen(
        [sys.executable, "-B", "-m", "backend.desktop_runner"],
        cwd=home,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"desktop_runner exited early ({proc.returncode})")
        try:
            st, _ = _http(port, token, "GET", "/api/health", timeout=2.0)
            if st == 200:
                return proc, port, token
        except (OSError, TimeoutError):
            pass
        time.sleep(0.12)
    proc.kill()
    proc.wait(timeout=5)
    raise RuntimeError("desktop_runner did not become ready")


def _stop_clean(proc: subprocess.Popen) -> int:
    if proc.poll() is None:
        assert proc.stdin is not None
        proc.stdin.write(SHUTDOWN_REQUEST)
        proc.stdin.flush()
        rc = proc.wait(timeout=12)
    else:
        rc = proc.returncode or 0
    if proc.stdin:
        proc.stdin.close()
    if proc.stderr:
        proc.stderr.close()
    return rc


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mem_before = _measure_memory()
    studio_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "com.pilotodin.studio"
    studio_before = {
        "exists": studio_dir.exists(),
        "top_level_count": len(list(studio_dir.iterdir())) if studio_dir.exists() else -1,
    }
    gates: dict[str, bool] = {}
    measurements: dict[str, object] = {
        "memory_before": mem_before,
        "studio_before": studio_before,
    }

    home = Path(tempfile.mkdtemp(prefix="pilotodin-p5-hardening-"))
    in_planner = threading.Event()
    release_planner = threading.Event()

    def planner(ctx):
        in_planner.set()
        release_planner.wait(timeout=12.0)
        return {"intent": "suggest_finish", "tool": "none", "columns": [], "reason": "Delayed physical test reply"}

    try:
        with _loopback_mock_llm(planner) as (llm_port, llm_token):
            proc, port, token = _start_runner(home, llm_port, llm_token)
            try:
                st, res_status = _http(port, token, "GET", "/api/resource/status")
                assert st == 200
                gates["adaptive_mode_real_memory_observed"] = (
                    res_status["policy"]["mode"] == "adaptive"
                    and res_status["adaptive_admission_active"] is True
                    and res_status["memory"]["status"] == "observed"
                    and res_status["adaptive_training_min_free_gib"] == 0.65
                    and res_status["adaptive_local_inference_min_free_gib"] == 1.25
                )
                measurements["resource_status_start"] = res_status

                raw, ctype = _multipart_csv("p5_h6.csv", _csv_bytes(900))
                st, proj = _http(port, token, "POST", "/api/projects", raw_body=raw, content_type=ctype)
                assert st == 201
                pid = proj["id"]

                # 1. Start autonomy run (blocked in planner) and verify delayed cancel settlement under real Adaptive RAM.
                st, inv = _http(port, token, "POST", f"/api/projects/{pid}/investigations", {"objective": "Inspect dataset shape"})
                assert st == 201
                inv_id = inv["id"]
                st, auto_start = _http(port, token, "POST", f"/api/investigations/{inv_id}/autonomy/start", {"max_steps": 2})
                if st == 202 and in_planner.wait(timeout=8.0):
                    t0 = time.monotonic()
                    st, cancel_ack = _http(port, token, "POST", f"/api/operations/autonomy_run/{inv_id}/cancel")
                    ack_ms = round((time.monotonic() - t0) * 1000, 1)
                    measurements["autonomy_cancel_ack_ms"] = ack_ms
                    measurements["autonomy_cancel_ack"] = {"status": cancel_ack.get("status"), "settled": cancel_ack.get("settled")}
                    gates["autonomy_cancel_ack_fast_and_unsettled"] = (
                        st == 200
                        and ack_ms <= 1000
                        and cancel_ack.get("status") == "cancellation_requested"
                        and cancel_ack.get("settled") is False
                    )

                    st, lane_draining = _http(port, token, "GET", "/api/resource/status")
                    gates["lane_retained_while_draining"] = (
                        st == 200
                        and lane_draining["heavy_lane"]["busy"] is True
                        and lane_draining["heavy_lane"]["draining"] is True
                    )

                    st_ml, ml_refused = _http(
                        port, token, "POST", f"/api/projects/{pid}/experiments",
                        {
                            "target": "Outcome", "task": "classification", "excluded_features": [],
                            "models": ["logistic_regression"], "acknowledge_random_split": True,
                            "acknowledge_feature_risks": True, "split_strategy": "random",
                        },
                    )
                    gates["ml_blocked_while_autonomy_draining"] = (
                        st_ml == 503 and ml_refused["detail"]["code"] == "heavy_lane_busy"
                    )

                    release_planner.set()
                    deadline = time.monotonic() + 8.0
                    settled_ok = False
                    while time.monotonic() < deadline:
                        _, op = _http(port, token, "GET", f"/api/operations/autonomy_run/{inv_id}")
                        if op["status"] == "cancelled" and op["control"]["settled"] is True:
                            settled_ok = True
                            break
                        time.sleep(0.1)
                    gates["autonomy_cancel_settled_cleanly"] = settled_ok
                else:
                    # Honest tight-RAM reporting if free RAM was below adaptive floor (1.25 GiB)
                    measurements["autonomy_start_response"] = {"http_status": st, "body": auto_start}
                    gates["autonomy_cancel_ack_fast_and_unsettled"] = False
                    gates["lane_retained_while_draining"] = False
                    gates["ml_blocked_while_autonomy_draining"] = False
                    gates["autonomy_cancel_settled_cleanly"] = False

                # 2. Verify live ML training completes cleanly (or truthfully defers if free RAM < 0.65 GiB).
                st, ml_resp = _http(
                    port, token, "POST", f"/api/projects/{pid}/experiments",
                    {
                        "target": "Outcome", "task": "classification", "excluded_features": [],
                        "models": ["logistic_regression"], "acknowledge_random_split": True,
                        "acknowledge_feature_risks": True, "split_strategy": "random",
                    },
                )
                assert st == 202, ml_resp
                eid = ml_resp["id"]
                deadline = time.monotonic() + 25.0
                ml_done = None
                while time.monotonic() < deadline:
                    _, op = _http(port, token, "GET", f"/api/operations/ml_training/{eid}")
                    if op["is_terminal"]:
                        ml_done = op
                        break
                    time.sleep(0.1)
                gates["ml_training_completed_cleanly"] = bool(ml_done and ml_done["status"] == "completed")
                measurements["ml_final_status"] = ml_done["status"] if ml_done else None

                # 3. Verify operations list exposes running_count & heavy_lane idle after settlement.
                st, ops_list = _http(port, token, "GET", "/api/operations")
                gates["operations_settled_idle"] = (
                    st == 200
                    and ops_list["running_count"] == 0
                    and ops_list["resource"]["heavy_lane"]["busy"] is False
                )

                rc = _stop_clean(proc)
                gates["clean_exit_zero"] = rc == 0
            finally:
                release_planner.set()
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
    finally:
        shutil.rmtree(home, ignore_errors=True)

    mem_after = _measure_memory()
    studio_after = {
        "exists": studio_dir.exists(),
        "top_level_count": len(list(studio_dir.iterdir())) if studio_dir.exists() else -1,
    }
    gates["studio_profile_untouched"] = studio_before == studio_after
    measurements["memory_after"] = mem_after
    measurements["studio_after"] = studio_after

    receipt = {
        "schema": "P5_HARDENING_PHYSICAL_8GB_V1",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "ok": all(gates.values()),
        "gates_passed": sum(1 for v in gates.values() if v),
        "gates_total": len(gates),
        "gates": gates,
        "measurements": measurements,
    }
    encoded = json.dumps(receipt, indent=2) + "\n"
    RECEIPT_PATH.write_text(encoded, encoding="utf-8")
    digest = hashlib.sha256(RECEIPT_PATH.read_bytes()).hexdigest()
    print(f"RECEIPT_PATH={RECEIPT_PATH}")
    print(f"RECEIPT_SHA256={digest}")
    print(f"EVAL_RESULT={json.dumps({'ok': receipt['ok'], 'gates_passed': receipt['gates_passed'], 'gates_total': receipt['gates_total'], 'gates': gates})}")
    return 0 if receipt["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
