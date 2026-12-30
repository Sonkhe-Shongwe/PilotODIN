"""P5.3 real-subprocess crash, force-kill, and restart reconciliation tests (E-12, W04, W08)."""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from backend import model_publication
from backend.desktop_runner import SHUTDOWN_REQUEST


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _child_environment() -> dict[str, str]:
    return {
        k: v for k, v in os.environ.items()
        if not k.upper().startswith(("PILOTODIN_", "VITE_PILOTODIN_"))
    }


def _http_json(port: int, token: str, method: str, path: str, payload=None, *, raw_body: bytes | None = None, content_type: str | None = None, timeout: float = 20.0):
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
        data = json.loads(raw.decode("utf-8")) if raw else None
        return resp.status, data
    finally:
        con.close()


def _multipart_csv(filename: str, csv_bytes: bytes) -> tuple[bytes, str]:
    boundary = "----PilotODINP53" + secrets.token_hex(8)
    parts = [
        f"--{boundary}\r\n".encode("ascii"),
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode("utf-8"),
        b"Content-Type: text/csv\r\n\r\n",
        csv_bytes,
        f"\r\n--{boundary}--\r\n".encode("ascii"),
    ]
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _launch_runner(home: Path, *, extra_env: dict[str, str] | None = None):
    root = Path(__file__).resolve().parents[1]
    port = _free_port()
    token = secrets.token_hex(32)
    python_path = str(root) + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
    env = {
        **_child_environment(),
        "PYTHONPATH": python_path,
        "PILOTODIN_HOME": str(home),
        "PILOTODIN_DESKTOP_SESSION": token,
        "PILOTODIN_DESKTOP_PORT": str(port),
        "PILOTODIN_DESKTOP_ALLOW_DEV": "0",
        "PILOTODIN_DESKTOP_WATCH_STDIN": "1",
        "PILOTODIN_ADAPTIVE_ADMISSION": "1",
    }
    if extra_env:
        env.update(extra_env)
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
            stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            raise AssertionError(f"desktop_runner exited early ({proc.returncode}): {stderr}")
        try:
            code, _ = _http_json(port, token, "GET", "/api/health", timeout=2.0)
            if code == 200:
                return proc, port, token
        except (OSError, TimeoutError):
            pass
        time.sleep(0.12)
    proc.kill()
    proc.communicate(timeout=5)
    raise AssertionError("desktop_runner did not become ready in time")


def _stop_cleanly(proc: subprocess.Popen):
    if proc.poll() is None:
        assert proc.stdin is not None
        proc.stdin.write(SHUTDOWN_REQUEST)
        proc.stdin.flush()
        rc = proc.wait(timeout=12)
        assert rc == 0, f"Expected clean exit 0, got {rc}"
    if proc.stderr:
        proc.stderr.close()
    if proc.stdin:
        proc.stdin.close()


def _force_kill(proc: subprocess.Popen):
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=10)
    if proc.stderr:
        proc.stderr.close()
    if proc.stdin:
        proc.stdin.close()


def _wait_until(predicate, timeout: float = 20.0, interval: float = 0.08):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        val = predicate()
        if val:
            return val
        time.sleep(interval)
    return None


@contextmanager
def _mock_bundled_llm(handler_fn):
    token = secrets.token_hex(24)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _send_json(self, code: int, obj: dict):
            raw = json.dumps(obj).encode("utf-8")
            try:
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError, OSError):
                return

        def _authorized(self) -> bool:
            return self.headers.get("Authorization") == f"Bearer {token}"

        def do_GET(self):
            if not self._authorized():
                self._send_json(401, {"error": "unauthorized"})
                return
            if self.path == "/health":
                self._send_json(200, {"status": "ok"})
            elif self.path == "/v1/models":
                self._send_json(200, {"data": [{"id": "pilotodin-qwen3-1.7b"}]})
            else:
                self._send_json(404, {"error": "not_found"})

        def do_POST(self):
            if not self._authorized():
                self._send_json(401, {"error": "unauthorized"})
                return
            if self.path != "/v1/chat/completions":
                self._send_json(404, {"error": "not_found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            body = json.loads(raw.decode("utf-8"))
            user_text = body["messages"][-1]["content"]
            ctx = json.loads(user_text)
            reply = handler_fn(ctx)
            if reply is None:
                return
            self._send_json(
                200,
                {
                    "choices": [
                        {
                            "message": {"content": json.dumps(reply)},
                            "finish_reason": "stop",
                        }
                    ]
                },
            )

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield port, token
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def _ml_csv_bytes(rows: int = 1200) -> bytes:
    lines = ["Region,F1,F2,F3,F4,F5,Outcome"]
    for i in range(rows):
        reg = ("North", "South", "East", "West")[i % 4]
        f1 = round((i * 1.37) % 100, 3)
        f2 = round((i * 3.11) % 50, 3)
        f3 = round(((i % 17) - 8) * 1.5, 3)
        f4 = round((i * 0.73) % 25, 3)
        f5 = round((i % 29) * 2.1, 3)
        out = "Y" if (f1 + f2 + (12 if reg in ("North", "East") else -8)) > 72 else "N"
        lines.append(f"{reg},{f1},{f2},{f3},{f4},{f5},{out}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _quality_csv_bytes() -> bytes:
    lines = ["Region,Score,Outcome"]
    for i in range(48):
        reg = "North" if i % 2 == 0 else "South"
        # Include missing values so Quality proposes an imputable revision (v0 -> v1).
        score = "" if i in (3, 11, 19, 27) else str(10 + (i % 12) * 5)
        out = "Y" if i % 3 != 0 else "N"
        lines.append(f"{reg},{score},{out}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def test_p5_3a_force_kill_during_ml_training_reconciles_cleanly_on_restart(tmp_path):
    home = tmp_path.resolve() / "ml-crash"
    home.mkdir()
    csv_bytes = _ml_csv_bytes(rows=1200)
    raw, ctype = _multipart_csv("crash_train.csv", csv_bytes)

    proc1, port1, token1 = _launch_runner(home)
    try:
        # Use performance policy in this isolated test workspace so transient laptop RAM
        # changes do not obscure crash-recovery verification.
        st, _ = _http_json(port1, token1, "PUT", "/api/resource/policy", {"mode": "performance"})
        assert st == 200
        st, proj = _http_json(port1, token1, "POST", "/api/projects", raw_body=raw, content_type=ctype)
        assert st == 201, proj
        pid = proj["id"]

        con = sqlite3.connect(home / "pilotodin.sqlite3")
        try:
            dataset_path = Path(con.execute("SELECT dataset_path FROM projects WHERE id=?", (pid,)).fetchone()[0])
        finally:
            con.close()
        original_sha = hashlib.sha256(dataset_path.read_bytes()).hexdigest()

        st, exp_resp = _http_json(
            port1, token1, "POST", f"/api/projects/{pid}/experiments",
            {
                "target": "Outcome",
                "task": "classification",
                "excluded_features": [],
                "models": ["random_forest", "extra_trees", "gradient_boosting"],
                "acknowledge_random_split": True,
                "acknowledge_feature_risks": True,
                "split_strategy": "random",
            },
        )
        assert st == 202, exp_resp
        eid = exp_resp["id"]

        # Wait until worker is actively running (or queued right before kill).
        seen = _wait_until(
            lambda: (
                lambda r: r[1] if r[0] == 200 and r[1]["status"] == "running" else None
            )(_http_json(port1, token1, "GET", f"/api/operations/ml_training/{eid}")),
            timeout=10.0,
            interval=0.05,
        )
        assert seen is not None, "Expected experiment to enter running state before hard kill"
        _force_kill(proc1)
    finally:
        if proc1.poll() is None:
            _force_kill(proc1)

    # Original imported dataset bytes must remain intact after hard kill.
    assert hashlib.sha256(dataset_path.read_bytes()).hexdigest() == original_sha

    proc2, port2, token2 = _launch_runner(home)
    try:
        st, projects = _http_json(port2, token2, "GET", "/api/projects")
        assert st == 200
        assert any(p["id"] == pid for p in projects)

        st, op = _http_json(port2, token2, "GET", f"/api/operations/ml_training/{eid}")
        assert st == 200
        assert op["status"] == "failed"
        assert op["is_terminal"] is True
        assert op["can_cancel"] is False

        st, exp = _http_json(port2, token2, "GET", f"/api/experiments/{eid}")
        assert st == 200
        assert exp["status"] == "failed"
        assert exp["results"] is None
        assert "restart" in (exp["error"] or "").lower()

        st, res = _http_json(port2, token2, "GET", "/api/resource/status")
        assert st == 200
        assert res["heavy_lane"]["busy"] is False
        assert res["heavy_lane"]["ml_training_active"] is False

        # Heavy lane is free: a new ML training job succeeds cleanly end-to-end.
        st, ok_resp = _http_json(
            port2, token2, "POST", f"/api/projects/{pid}/experiments",
            {
                "target": "Outcome",
                "task": "classification",
                "excluded_features": [],
                "models": ["logistic_regression"],
                "acknowledge_random_split": True,
                "acknowledge_feature_risks": True,
                "split_strategy": "random",
            },
        )
        assert st == 202, ok_resp
        new_eid = ok_resp["id"]
        done = _wait_until(
            lambda: (
                lambda r: r[1] if r[0] == 200 and r[1]["status"] in ("completed", "failed") else None
            )(_http_json(port2, token2, "GET", f"/api/experiments/{new_eid}")),
            timeout=25.0,
            interval=0.1,
        )
        assert done is not None and done["status"] == "completed", done
        assert done["results"] is not None

        con = sqlite3.connect(home / "pilotodin.sqlite3")
        try:
            row = con.execute(
                "SELECT state FROM model_publications_v1 WHERE experiment_id=?", (new_eid,)
            ).fetchone()
            assert row is not None and row[0] == "committed"
        finally:
            con.close()

        assert hashlib.sha256(dataset_path.read_bytes()).hexdigest() == original_sha
        _stop_cleanly(proc2)
    finally:
        if proc2.poll() is None:
            _force_kill(proc2)


def test_p5_3a_pending_model_publication_receipt_reconciles_on_restart(tmp_path):
    home = tmp_path.resolve() / "receipt-crash"
    home.mkdir()
    raw, ctype = _multipart_csv("receipt_train.csv", _ml_csv_bytes(rows=120))

    proc1, port1, token1 = _launch_runner(home)
    try:
        assert _http_json(port1, token1, "PUT", "/api/resource/policy", {"mode": "performance"})[0] == 200
        st, proj = _http_json(port1, token1, "POST", "/api/projects", raw_body=raw, content_type=ctype)
        assert st == 201, proj
        pid = proj["id"]
        _stop_cleanly(proc1)
    finally:
        if proc1.poll() is None:
            _force_kill(proc1)

    # Seed an abandoned running experiment + pending intent receipt directly (simulating
    # a hard kill mid-saving_artifacts before commit).
    eid = uuid.uuid4().hex
    config = {
        "target": "Outcome",
        "excluded": [],
        "models": ["logistic_regression"],
        "task": "classification",
        "quality_version": 0,
        "split_strategy": "random",
        "split_column": None,
    }
    con = sqlite3.connect(home / "pilotodin.sqlite3")
    try:
        source_sha = con.execute(
            "SELECT original_sha256 FROM quality_state WHERE project_id=?", (pid,)
        ).fetchone()[0]
        con.execute(
            "INSERT INTO experiments (id,project_id,status,config,created_at) VALUES (?,?,?,?,?)",
            (eid, pid, "running", json.dumps(config), datetime.now(timezone.utc).isoformat()),
        )
        runtime_json = json.dumps(model_publication.runtime_versions(), sort_keys=True, separators=(",", ":"))
        con.execute(
            "INSERT INTO model_publications_v1 "
            "(experiment_id,project_id,schema_version,quality_version,source_sha256,"
            "config_sha256,runtime_json,manifest_json,state,reason_code) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                eid, pid, 1, 0, source_sha,
                model_publication.config_digest(config),
                runtime_json, None, "intent", None,
            ),
        )
        con.commit()
    finally:
        con.close()
    (home / "models" / f"{eid}.publishing").mkdir(parents=True, exist_ok=True)

    proc2, port2, token2 = _launch_runner(home)
    try:
        st, exp = _http_json(port2, token2, "GET", f"/api/experiments/{eid}")
        assert st == 200
        assert exp["status"] == "failed"
        assert exp["results"] is None

        con = sqlite3.connect(home / "pilotodin.sqlite3")
        try:
            state, reason = con.execute(
                "SELECT state, reason_code FROM model_publications_v1 WHERE experiment_id=?", (eid,)
            ).fetchone()
            assert state == "interrupted"
            assert reason == "interrupted_before_commit"
        finally:
            con.close()

        st, res = _http_json(port2, token2, "GET", "/api/resource/status")
        assert st == 200
        assert res["heavy_lane"]["busy"] is False

        st, ok_resp = _http_json(
            port2, token2, "POST", f"/api/projects/{pid}/experiments",
            {
                "target": "Outcome",
                "task": "classification",
                "excluded_features": [],
                "models": ["logistic_regression"],
                "acknowledge_random_split": True,
                "acknowledge_feature_risks": True,
                "split_strategy": "random",
            },
        )
        assert st == 202, ok_resp
        done = _wait_until(
            lambda: (
                lambda r: r[1] if r[0] == 200 and r[1]["status"] in ("completed", "failed") else None
            )(_http_json(port2, token2, "GET", f"/api/experiments/{ok_resp['id']}")),
            timeout=25.0,
            interval=0.1,
        )
        assert done is not None and done["status"] == "completed", done
        _stop_cleanly(proc2)
    finally:
        if proc2.poll() is None:
            _force_kill(proc2)


def test_p5_3b_autonomy_force_kill_reconciles_resumes_from_checkpoint_and_refuses_stale(tmp_path):
    home = tmp_path.resolve() / "autonomy-crash"
    home.mkdir()
    raw, ctype = _multipart_csv("quality_auto.csv", _quality_csv_bytes())

    state = {
        "block_on_step": 1,
        "step2_started": threading.Event(),
        "release_step2": threading.Event(),
        "mode": "block_step2",
    }

    def planner_handler(ctx):
        completed = len(ctx.get("already_completed_steps") or [])
        if completed == 0:
            return {"intent": "run_tool", "tool": "overview", "columns": [], "reason": "Inspect overview"}
        if state["mode"] == "block_step2" and completed == 1:
            state["step2_started"].set()
            state["release_step2"].wait(timeout=15.0)
            return None
        if completed == 1:
            return {"intent": "run_tool", "tool": "missingness", "columns": ["Score"], "reason": "Check missing Score"}
        return {"intent": "suggest_finish", "tool": "none", "columns": [], "reason": "Evidence collected"}

    with _mock_bundled_llm(planner_handler) as (llm_port, llm_token):
        llm_env = {
            "PILOTODIN_BUNDLED_LLM_PORT": str(llm_port),
            "PILOTODIN_BUNDLED_LLM_TOKEN": llm_token,
        }
        proc1, port1, token1 = _launch_runner(home, extra_env=llm_env)
        try:
            assert _http_json(port1, token1, "PUT", "/api/resource/policy", {"mode": "performance"})[0] == 200
            st, proj = _http_json(port1, token1, "POST", "/api/projects", raw_body=raw, content_type=ctype)
            assert st == 201, proj
            pid = proj["id"]

            st, inv1 = _http_json(
                port1, token1, "POST", f"/api/projects/{pid}/investigations",
                {"objective": "Inspect missing values and summarize dataset shape"},
            )
            assert st == 201, inv1
            inv1_id = inv1["id"]

            st, started = _http_json(
                port1, token1, "POST", f"/api/investigations/{inv1_id}/autonomy/start",
                {"max_steps": 4},
            )
            assert st == 202, started
            assert state["step2_started"].wait(timeout=15.0), "Mock planner never reached step 2"

            # Step 1 artifact must already be persisted before hard kill.
            st, inv1_live = _http_json(port1, token1, "GET", f"/api/investigations/{inv1_id}")
            assert st == 200
            assert len(inv1_live["artifacts"]) == 1
            assert inv1_live["artifacts"][0]["operation"] == "overview"
            _force_kill(proc1)
        finally:
            state["release_step2"].set()
            if proc1.poll() is None:
                _force_kill(proc1)

        # Restart subprocess #2 and verify immediate startup reconciliation + resume from step 2.
        state["mode"] = "complete"
        proc2, port2, token2 = _launch_runner(home, extra_env=llm_env)
        try:
            st, op1 = _http_json(port2, token2, "GET", f"/api/operations/autonomy_run/{inv1_id}")
            assert st == 200, op1
            assert op1["status"] == "interrupted"
            assert op1["step_count"] == 1
            assert op1["can_resume"] is True
            assert op1["is_stale"] is False

            st, inv1_after = _http_json(port2, token2, "GET", f"/api/investigations/{inv1_id}")
            assert st == 200
            assert len(inv1_after["artifacts"]) == 1
            assert inv1_after["artifacts"][0]["operation"] == "overview"

            st, res_resp = _http_json(port2, token2, "POST", f"/api/operations/autonomy_run/{inv1_id}/resume")
            assert st == 202, res_resp

            finished = _wait_until(
                lambda: (
                    lambda r: r[1] if r[0] == 200 and r[1]["status"] == "waiting_for_approval" else None
                )(_http_json(port2, token2, "GET", f"/api/operations/autonomy_run/{inv1_id}")),
                timeout=15.0,
                interval=0.1,
            )
            assert finished is not None, "Resumed autonomy run did not reach waiting_for_approval"
            assert finished["raw_status"] == "ready_for_review"
            assert finished["step_count"] == 3

            st, inv1_final = _http_json(port2, token2, "GET", f"/api/investigations/{inv1_id}")
            assert st == 200
            ops_done = [a["operation"] for a in inv1_final["artifacts"]]
            assert ops_done == ["overview", "missingness"], ops_done

            # Now force-kill a second investigation mid-run and verify stale-version refusal on resume.
            state["mode"] = "block_step2"
            state["step2_started"] = threading.Event()
            state["release_step2"] = threading.Event()

            st, inv2 = _http_json(
                port2, token2, "POST", f"/api/projects/{pid}/investigations",
                {"objective": "Inspect score missingness before data cleaning"},
            )
            assert st == 201, inv2
            inv2_id = inv2["id"]
            st, _ = _http_json(
                port2, token2, "POST", f"/api/investigations/{inv2_id}/autonomy/start",
                {"max_steps": 4},
            )
            assert st == 202
            assert state["step2_started"].wait(timeout=15.0)
            _force_kill(proc2)
        finally:
            state["release_step2"].set()
            if proc2.poll() is None:
                _force_kill(proc2)

        # Restart subprocess #3, bump Quality version 0 -> 1, confirm stale resume is refused (409).
        state["mode"] = "complete"
        proc3, port3, token3 = _launch_runner(home, extra_env=llm_env)
        try:
            st, op2 = _http_json(port3, token3, "GET", f"/api/operations/autonomy_run/{inv2_id}")
            assert st == 200
            assert op2["status"] == "interrupted"
            assert op2["can_resume"] is True

            st, qsnap = _http_json(port3, token3, "GET", f"/api/projects/{pid}/quality")
            assert st == 200, qsnap
            missing_issue = next(
                (i for i in qsnap["issues"] if i.get("column") == "Score" and i.get("kind") == "missing"),
                None,
            )
            assert missing_issue is not None, qsnap["issues"]

            st, prop = _http_json(
                port3, token3, "POST", f"/api/projects/{pid}/quality/proposals",
                {
                    "operation": "impute",
                    "expected_version": 0,
                    "issue_id": missing_issue["id"],
                    "column": "Score",
                    "strategy": "median",
                },
            )
            assert st == 200, prop
            st, committed = _http_json(
                port3, token3, "POST", f"/api/projects/{pid}/quality/commit",
                {"proposal_id": prop["proposal_id"], "proposal_hash": prop["proposal_hash"]},
            )
            assert st == 200, committed
            assert committed["version"] == 1

            st, op2_stale = _http_json(port3, token3, "GET", f"/api/operations/autonomy_run/{inv2_id}")
            assert st == 200
            assert op2_stale["is_stale"] is True
            assert op2_stale["can_resume"] is False

            st, refused = _http_json(port3, token3, "POST", f"/api/operations/autonomy_run/{inv2_id}/resume")
            assert st == 409, refused

            _stop_cleanly(proc3)
        finally:
            if proc3.poll() is None:
                _force_kill(proc3)
