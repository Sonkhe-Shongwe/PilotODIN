"""Run the real analytical engine as a separate process and validate its loopback API."""
from __future__ import annotations
import http.client
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

def _port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]

def _status(port, path='/api/health', headers=None):
    # Keep intentional invalid Host/forwarded/mixed-header probes, but never
    # let the transport select a proxy, redirect or alternate destination.
    if type(port) is not int or not 1024 <= port <= 65535 or path not in (
            '/api/health', '/api/projects'):
        raise ValueError('Invalid process smoke destination')
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=1.5)
    try:
        connection.request('GET', path, headers=headers or {})
        response = connection.getresponse()
        assert not 300 <= response.status < 400, 'Unexpected process smoke redirect'
        return response.status, response.read(1024)
    finally:
        connection.close()


def _child_environment():
    return {key: value for key, value in os.environ.items()
            if not key.upper().startswith(('PILOTODIN_', 'VITE_PILOTODIN_'))}

def test_desktop_runner_process_local_token_and_isolated_storage(tmp_path):
    root = Path(__file__).resolve().parents[1]
    port = _port()
    token = secrets.token_hex(32)
    home = tmp_path / 'personal-workspace'
    home.mkdir()
    # The real Tauri sidecar now starts with this app-data directory as CWD.
    # Python -m still needs the absolute source location while testing; the
    # packaged PyInstaller executable resolves its own modules internally.
    python_path = str(root) + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
    env = {**_child_environment(), 'PYTHONPATH': python_path,
           'PILOTODIN_DESKTOP_SESSION': token, 'PILOTODIN_HOME': str(home),
           'PILOTODIN_DESKTOP_PORT': str(port), 'PILOTODIN_DESKTOP_ALLOW_DEV': '0'}
    process = subprocess.Popen([sys.executable, '-B', '-m', 'backend.desktop_runner'],
                               cwd=home, env=env, stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 18
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError(f'Engine exited with code {process.returncode}')
            try:
                status, _ = _status(port)
                if status == 401:
                    break
            except (OSError, TimeoutError):
                pass
            time.sleep(0.12)
        else:
            raise AssertionError('Desktop engine failed to listen on loopback')
        assert _status(port)[0] == 401
        assert _status(port, headers={'X-PilotODIN-Session': 'wrong'})[0] == 401
        authorised = {'X-PilotODIN-Session': token, 'Origin': 'http://tauri.localhost'}
        assert _status(port, headers=authorised)[0] == 200
        assert _status(port, headers={**authorised, 'Origin': 'https://untrusted.example'})[0] == 403
        assert _status(port, '/api/projects', authorised)[0] == 200
        assert _status(port, headers={**authorised, 'Origin': 'http://127.0.0.1:5173'})[0] == 403
        assert _status(port, headers={**authorised, 'Host': 'testserver'})[0] == 403
        assert _status(port, headers={**authorised, 'X-Forwarded-For': '127.0.0.1'})[0] == 403
        assert _status(port, headers={**authorised, 'X-PilotODIN-Dev-Capability': 'b'*64})[0] == 401
        # Preserve duplicate raw headers, unlike a header mapping.
        def raw(method, headers, path='/api/health'):
            con = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
            try:
                con.putrequest(method, path, skip_accept_encoding=True)
                for name, value in headers:
                    con.putheader(name, value)
                con.endheaders()
                response = con.getresponse()
                body = response.read()
                return response.status, dict(response.getheaders()), body
            finally:
                con.close()
        session = [('X-PilotODIN-Session', token)]
        assert raw('GET', session+session)[0] == 400
        assert raw('POST', [], '/api/projects')[0] == 401
        cors = [('Origin', 'http://tauri.localhost'),
                ('Access-Control-Request-Method', 'POST'),
                ('Access-Control-Request-Headers', 'content-type,x-pilotodin-session')]
        status, headers, body = raw('OPTIONS', cors, '/api/projects')
        assert status == 204 and not body
        assert headers['access-control-allow-origin'] == 'http://tauri.localhost'
        assert raw('OPTIONS', cors[:-1], '/api/projects')[0] == 403
        assert raw('POST', cors, '/api/projects')[0] == 400
        assert home.joinpath('pilotodin.sqlite3').exists()
        assert home.joinpath('datasets').is_dir()
    finally:
        process.terminate()
        try:
            process.communicate(timeout=7)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate(timeout=7)


def test_desktop_explicit_stop_drains_while_parent_pipe_stays_open(tmp_path):
    from backend.desktop_runner import SHUTDOWN_REQUEST
    from backend.workspace_boundary import engine_workspace
    root = Path(__file__).resolve().parents[1]
    home = tmp_path.resolve() / "stop-workspace"
    home.mkdir()
    port = _port()
    token = secrets.token_hex(32)
    env = {**_child_environment(), "PYTHONPATH": str(root),
           "PILOTODIN_DESKTOP_SESSION": token, "PILOTODIN_HOME": str(home),
           "PILOTODIN_DESKTOP_PORT": str(port), "PILOTODIN_DESKTOP_ALLOW_DEV": "0",
           "PILOTODIN_DESKTOP_WATCH_STDIN": "1"}
    child = subprocess.Popen([sys.executable, "-B", "-m", "backend.desktop_runner"],
        cwd=home, env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise AssertionError("Engine exited before readiness")
            try:
                if _status(port, headers={"X-PilotODIN-Session": token})[0] == 200:
                    break
            except (OSError, TimeoutError):
                pass
            time.sleep(.12)
        else:
            raise AssertionError("Engine readiness failed")
        child.stdin.write(SHUTDOWN_REQUEST)
        child.stdin.flush()
        assert child.wait(timeout=10) == 0
        assert not child.stdin.closed
        with engine_workspace(str(home)):
            assert (home / "pilotodin.sqlite3").is_file()
    finally:
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=7)


def test_desktop_watch_stdin_does_not_block_fd0_or_deadlock_training(tmp_path):
    """WATCH_STDIN=1 must duplicate owner stdin off CRT fd 0 so sklearn finishes."""
    import json
    from backend.desktop_runner import SHUTDOWN_REQUEST, _isolate_owner_stdin

    rd, wr = os.pipe()
    saved_fd = os.dup(rd)
    try:
        owner_fd = _isolate_owner_stdin(rd)
        try:
            assert owner_fd != rd
            assert not os.get_inheritable(owner_fd)
            assert not os.get_inheritable(rd)
            os.write(wr, SHUTDOWN_REQUEST)
            os.close(wr)
            wr = -1
            assert os.read(rd, 16) == b""
            assert os.read(owner_fd, 32) == SHUTDOWN_REQUEST
        finally:
            os.close(owner_fd)
    finally:
        if wr >= 0:
            os.close(wr)
        os.close(rd)
        os.close(saved_fd)

    root = Path(__file__).resolve().parents[1]
    home = tmp_path.resolve() / "stdin-deadlock-workspace"
    home.mkdir()
    port = _port()
    token = secrets.token_hex(32)
    python_path = str(root) + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
    env = {**_child_environment(), "PYTHONPATH": python_path,
           "PILOTODIN_DESKTOP_SESSION": token, "PILOTODIN_HOME": str(home),
           "PILOTODIN_DESKTOP_PORT": str(port), "PILOTODIN_DESKTOP_ALLOW_DEV": "0",
           "PILOTODIN_DESKTOP_WATCH_STDIN": "1",
           "PILOTODIN_ADAPTIVE_ADMISSION": "1"}
    child = subprocess.Popen([sys.executable, "-B", "-m", "backend.desktop_runner"],
        cwd=home, env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE)
    def req(method, path, body=None, ctype=None):
        headers = {"X-PilotODIN-Session": token, "Origin": "http://tauri.localhost"}
        if ctype:
            headers["Content-Type"] = ctype
        con = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
        try:
            con.request(method, path, body, headers)
            resp = con.getresponse()
            return resp.status, json.loads(resp.read())
        finally:
            con.close()
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise AssertionError("Engine exited before readiness")
            try:
                if _status(port, headers={"X-PilotODIN-Session": token})[0] == 200:
                    break
            except (OSError, TimeoutError):
                pass
            time.sleep(.12)
        else:
            raise AssertionError("Engine readiness failed")
        csv_lines = ["x1,x2,outcome"]
        for i in range(120):
            x1 = i % 10
            x2 = (i * 3) % 7
            y = "yes" if (x1 + x2) % 2 == 0 else "no"
            csv_lines.append(f"{x1},{x2},{y}")
        csv_bytes = ("\n".join(csv_lines) + "\n").encode("utf-8")
        boundary = "pilotodin-" + secrets.token_hex(8)
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"t.csv\"\r\n"
                f"Content-Type: text/csv\r\n\r\n").encode() + csv_bytes + f"\r\n--{boundary}--\r\n".encode()
        st, proj = req("POST", "/api/projects", body, f"multipart/form-data; boundary={boundary}")
        assert st == 201
        pid = proj["id"]
        st, exp = req("POST", f"/api/projects/{pid}/experiments", json.dumps({
            "target": "outcome",
            "task": "classification",
            "models": ["decision_tree"],
            "split_strategy": "random",
            "acknowledge_random_split": True,
            "expected_quality_version": 0,
        }).encode("utf-8"), "application/json")
        assert st == 202, f"Unexpected experiment submit status={st} body={exp}"
        exp_id = exp["id"]
        deadline = time.monotonic() + 45
        final = None
        while time.monotonic() < deadline:
            st, cur = req("GET", f"/api/experiments/{exp_id}")
            assert st == 200
            final = cur.get("status")
            if final in ("completed", "failed", "cancelled", "interrupted"):
                break
            time.sleep(0.25)
        assert final == "completed", f"Experiment stalled or failed with status={final} while WATCH_STDIN=1"
        child.stdin.write(SHUTDOWN_REQUEST)
        child.stdin.flush()
        assert child.wait(timeout=10) == 0
    finally:
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=7)

def test_owned_pod1_close_reopen_original_preservation(tmp_path):
    """Actual source-mode owned backend, independent endpoint/observed process bookends."""
    import ctypes
    from ctypes import wintypes
    import hashlib
    import json
    import queue
    import threading
    from contextlib import ExitStack
    from backend.workspace_boundary import engine_workspace
    import pytest

    if os.name != "nt":
        pytest.skip("Windows owned-process witness")
    root = Path(__file__).resolve().parents[1]
    home = tmp_path.resolve() / "owned-workspace"
    home.mkdir()
    external = tmp_path / "external.csv"
    raw = ("OrderID,Region,Revenue\n" + "".join(
        f"{i:04d},{' North ' if i<=3 else 'North'},{i}\n" for i in range(1,37)
    )).encode()
    external.write_bytes(raw)
    def stamp(path):
        st=path.stat()
        return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,hashlib.sha256(path.read_bytes()).hexdigest()
    original=stamp(external)
    assert original[1]!=0

    # Existing Windows process-lifetime technique: retain exact process
    # handles, compare birth/exit times and independently observe parent links.
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.OpenProcess.argtypes=(wintypes.DWORD,wintypes.BOOL,wintypes.DWORD)
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=(wintypes.HANDLE,)
    kernel.CloseHandle.restype=wintypes.BOOL
    kernel.GetProcessTimes.argtypes=(wintypes.HANDLE,)+(ctypes.POINTER(wintypes.FILETIME),)*4
    kernel.GetProcessTimes.restype=wintypes.BOOL
    kernel.WaitForSingleObject.argtypes=(wintypes.HANDLE,wintypes.DWORD)
    kernel.WaitForSingleObject.restype=wintypes.DWORD
    def times(handle):
        fields=[wintypes.FILETIME() for _ in range(4)]
        assert kernel.GetProcessTimes(handle,*(ctypes.byref(f) for f in fields))
        return tuple((f.dwHighDateTime<<32)|f.dwLowDateTime for f in fields[:2])
    def process_rows():
        cmd="Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress"
        result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",cmd],
                              capture_output=True,text=True,timeout=15,check=True)
        rows=json.loads(result.stdout)
        assert isinstance(rows,list) and rows
        return {int(x["ProcessId"]):int(x["ParentProcessId"]) for x in rows}
    def descendants(rows,pid):
        found={pid}
        while True:
            new=found|{p for p,pp in rows.items() if pp in found}
            if new==found:return found-{pid}
            found=new
    def request(port,token,method,path,body=None,ctype=None):
        headers={"X-PilotODIN-Session":token,"Origin":"http://tauri.localhost"}
        if ctype:headers["Content-Type"]=ctype
        con=http.client.HTTPConnection("127.0.0.1",port,timeout=10)
        try:
            con.request(method,path,body,headers)
            response=con.getresponse()
            payload=response.read(2*1024*1024+1)
            assert len(payload)<=2*1024*1024 and not 300<=response.status<400
            return response.status,json.loads(payload)
        finally:con.close()

    managed=None
    managed_stamp=None
    pid=None
    first_birth=None
    for cycle in (1,2):
        port=_port()
        token=secrets.token_hex(32); generation=secrets.token_hex(16); capability=secrets.token_hex(32)
        env={**_child_environment(),"PYTHONPATH":str(root),"PILOTODIN_HOME":str(home),
             "PILOTODIN_DESKTOP_PORT":str(port),"PILOTODIN_DESKTOP_SESSION":token,
             "PILOTODIN_DESKTOP_ALLOW_DEV":"0","PILOTODIN_DESKTOP_WATCH_STDIN":"1",
             "PILOTODIN_CONTROL_MODE":"pod1","PILOTODIN_CONTROL_GENERATION":generation,
             "PILOTODIN_CONTROL_CAPABILITY":capability}
        baseline=process_rows()
        with ExitStack() as stack:
            child=subprocess.Popen([sys.executable,"-B","-m","backend.desktop_runner"],
                cwd=home,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            handles={}
            def observe():
                rows=process_rows()
                assert child.pid in rows
                for p in descendants(rows,child.pid)|{child.pid}:
                    if p in handles:continue
                    assert p not in baseline,"process identity ambiguity"
                    handle=kernel.OpenProcess(0x00101000,False,p)
                    assert handle,"owned process handle unavailable"
                    stack.callback(kernel.CloseHandle,handle)
                    birth,end=times(handle)
                    assert birth and end==0
                    handles[p]=(handle,birth)
                return rows
            seq=0
            def command(value,expected):
                nonlocal seq
                seq+=1
                child.stdin.write(f"POD1 {generation} {capability} {seq} {value}\n".encode("ascii"))
                child.stdin.flush()
                replies=queue.Queue(maxsize=1)
                reader=threading.Thread(target=lambda:replies.put(child.stdout.readline(4097)),daemon=True)
                reader.start()
                reply=replies.get(timeout=10)
                reader.join(1)
                assert reply==f"POD1 {generation} {seq} {expected}\n".encode("ascii"),"unexpected control response"
            try:
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    assert child.poll() is None,"owned engine exited before readiness"
                    try:
                        if _status(port,headers={"X-PilotODIN-Session":token})[0]==200:break
                    except (OSError,TimeoutError):pass
                    time.sleep(.15)
                else:raise AssertionError("owned engine readiness failed")
                command("READY","READY")
                observe()
                birth=handles[child.pid][1]
                if cycle==1:first_birth=birth
                else:assert birth>first_birth
                assert _status(port)[0]==401
                if cycle==1:
                    boundary="pilotodin-"+secrets.token_hex(12)
                    body=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"fixture.csv\"\r\nContent-Type: text/csv\r\n\r\n".encode()
                          +external.read_bytes()+f"\r\n--{boundary}--\r\n".encode())
                    status,data=request(port,token,"POST","/api/projects",body,"multipart/form-data; boundary="+boundary)
                    assert status==201
                    pid=data["id"]
                    candidates=[p for p in (home/"datasets").rglob("*.csv") if p.read_bytes()==raw]
                    assert len(candidates)==1
                    managed=candidates[0];managed_stamp=stamp(managed)
                    assert managed_stamp[1]!=0 and not os.path.samefile(external,managed)
                    status,q=request(port,token,"GET",f"/api/projects/{pid}/quality")
                    assert status==200 and q["version"]==0 and q["rows"]==36
                    issue=next(i for i in q["issues"] if i["kind"]=="whitespace" and i["column"]=="Region")
                    status,proposal=request(port,token,"POST",f"/api/projects/{pid}/quality/proposals",
                        json.dumps({"operation":"approve","expected_version":0,"issue_id":issue["id"]}).encode(),"application/json")
                    assert status==200
                    status,committed=request(port,token,"POST",f"/api/projects/{pid}/quality/commit",
                        json.dumps({"proposal_id":proposal["proposal_id"],"proposal_hash":proposal["proposal_hash"]}).encode(),"application/json")
                    assert status==200 and committed["version"]==1
                status,q=request(port,token,"GET",f"/api/projects/{pid}/quality")
                assert status==200 and q["version"]==1 and q["rows"]==36
                assert all(row["Region"]=="North" for row in q["preview"])
                assert stamp(external)==original and stamp(managed)==managed_stamp
                observe()
                command("STOP","ADMISSION_STOPPED")
                assert child.wait(timeout=15)==0 and not child.stdin.closed
                for handle,birth in handles.values():
                    assert kernel.WaitForSingleObject(handle,5000)==0
                    confirmed,end=times(handle)
                    assert confirmed==birth and end>=birth
                after=process_rows()
                assert not descendants(after,child.pid)
                assert all(p not in after for p in handles),"observed process still present or PID reused"
                with socket.socket() as sock:
                    sock.settimeout(1)
                    assert sock.connect_ex(("127.0.0.1",port))!=0
                with engine_workspace(str(home)):
                    assert (home/"pilotodin.sqlite3").is_file()
                assert stamp(external)==original and stamp(managed)==managed_stamp
                print(f"PDP_OWNED_CYCLE_{cycle}_PASS observed_processes={len(handles)}",flush=True)
            finally:
                if child.poll() is None:
                    child.stdin.close()
                    try:child.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(timeout=7)
                child.stdin.close()
                child.stdout.close()
    print("PDP_OWNED_REOPEN_VERSION_AND_ORIGINALS_PASS",flush=True)

