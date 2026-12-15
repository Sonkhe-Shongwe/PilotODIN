"""Owned server admission and fixed shutdown protocol on generated fixtures."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest

from backend.desktop_runner import SHUTDOWN_REQUEST, _watch_desktop_pipe
from backend.server_entry import ROOT, admitted_home
from backend.workspace_boundary import WorkspaceBoundaryError, engine_workspace


class OwnedServerTests(unittest.TestCase):
    def test_dev_home_is_exact_and_explicit(self):
        env = {"PILOTODIN_SERVER_MODE": "dev",
               "PILOTODIN_HOME": str(ROOT / ".pilotodin-dev-data")}
        self.assertEqual(admitted_home(env), ROOT / ".pilotodin-dev-data")
        for changes in ({"PILOTODIN_HOME": str(ROOT / "data")},
                        {"PILOTODIN_SERVER_MODE": ""},
                        {"PILOTODIN_DESKTOP_SESSION": "secret"}):
            with self.assertRaises(WorkspaceBoundaryError):
                admitted_home({**env, **changes})

    def test_hosted_home_scope_and_competing_writer_before_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "pilotodin-p1-real-http-123"
            env = {**os.environ, "PILOTODIN_SERVER_MODE": "hosted-fixture",
                   "PILOTODIN_HOME": str(home), "PILOTODIN_DESKTOP_SESSION": "",
                   "CI": "true", "GITHUB_ACTIONS": "true", "GITHUB_RUN_ID": "123",
                   "RUNNER_TEMP": str(root), "P1_REAL_HTTP_E2E":"1",
                   "PILOTODIN_DEV_CAPABILITY":"a"*64, "PILOTODIN_DEV_PORT":"8000",
                   "PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5178"}
            self.assertEqual(admitted_home(env), home)
            for invalid in ({"GITHUB_RUN_ID": "456"}, {"CI": "false"},
                            {"PILOTODIN_HOME": str(root / "other")}):
                with self.assertRaises(WorkspaceBoundaryError):
                    admitted_home({**env, **invalid})
            with engine_workspace(str(home)):
                code = ("from backend.server_entry import owned_app; "
                        "owned_app()")
                result = subprocess.run([sys.executable, "-B", "-c", code],
                    cwd=ROOT, env=env, capture_output=True, text=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Workspace already in use", result.stderr)
                self.assertFalse((home / "pilotodin.sqlite3").exists())
                self.assertFalse((home / "datasets").exists())

    def test_local_devqa_seed_to_owned_app_and_competing_writer(self):
        from tools.qa_foundation import create_run
        from backend.server_entry import LOCAL_FIXTURES
        from backend.workspace_boundary import LOCK_NAME
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            phase = "P3-NATIVE-SEMANTIC-CONTEXT"
            run, _ = create_run(base / "PilotODIN" / "DevQA", phase, repo=ROOT)
            home = run / "workspace"
            filename, _, _ = LOCAL_FIXTURES[phase]
            seed = run / "fixtures" / filename
            env = {**os.environ, "LOCALAPPDATA": str(base),
                   "PILOTODIN_SERVER_MODE": "local-devqa",
                   "PILOTODIN_HOME": str(home), "PILOTODIN_DESKTOP_SESSION": ""}
            env.update(PILOTODIN_DEV_CAPABILITY="a"*64, PILOTODIN_DEV_PORT="8000",
                       PILOTODIN_DEV_ORIGIN="http://127.0.0.1:5178")
            # The allocator alone must not admit a server before seeding.
            with self.assertRaises(WorkspaceBoundaryError):
                admitted_home(env)
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "tools" / "Seed_P3_Native_Semantic_Context_Local.py"), str(seed)],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(admitted_home(env), home)
            self.assertTrue((home / LOCK_NAME).is_file())
            for invalid in ({"LOCALAPPDATA": str(base / "other")},
                            {"PILOTODIN_HOME": str(run / "fixtures")},
                            {"PILOTODIN_DESKTOP_SESSION": "secret"}):
                with self.assertRaises(WorkspaceBoundaryError):
                    admitted_home({**env, **invalid})
            code = ("from backend.server_entry import owned_app; "
                    "from fastapi.testclient import TestClient; "
                    "client=TestClient(owned_app(),base_url='http://127.0.0.1:8000',"
                    "client=('127.0.0.1',50000)); "
                    "assert client.get('/api/projects').status_code==401; "
                    "assert client.get('/api/projects',headers={'X-PilotODIN-Dev-Capability':'a'*64,"
                    "'Origin':'http://127.0.0.1:5177'}).status_code==403; "
                    "assert client.get('/api/projects',headers={'X-PilotODIN-Dev-Capability':'a'*64,"
                    "'Origin':'http://127.0.0.1:5178'}).status_code==200; "
                    "from backend import storage; assert len(storage.list_projects()) == 2")
            with engine_workspace(str(home)):
                result = subprocess.run([sys.executable, "-B", "-c", code],
                    cwd=ROOT, env=env, capture_output=True, text=True, timeout=20)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Workspace already in use", result.stderr)
            result = subprocess.run([sys.executable, "-B", "-c", code],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            seed.write_text("{}", encoding="utf-8")
            with self.assertRaises(WorkspaceBoundaryError):
                admitted_home(env)

    def test_local_qa_launchers_use_owned_factory_and_restore_mode(self):
        for name in ("Run_P2_Native_Deliver_Consent_Local.ps1",
                     "Run_P2_Native_Two_Window_Local.ps1",
                     "Run_P3_Native_Semantic_QA_Local.ps1",
                     "Run_P3_Native_Quality_W5_QA_Local.ps1"):
            with self.subTest(name=name):
                source = (ROOT / "tools" / name).read_text(encoding="utf-8")
                self.assertIn("'PILOTODIN_SERVER_MODE'", source)
                self.assertIn("$env:PILOTODIN_SERVER_MODE='local-devqa'", source)
                self.assertIn("'backend.server_entry:owned_app','--factory'", source)
                self.assertNotIn("'backend.main:app'", source)

    def test_managed_report_chain_seed_and_owned_server_handoff(self):
        import json
        from tools.qa_foundation import create_run
        from backend.server_entry import report_chain_seed_home
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            run, _ = create_run(base / "PilotODIN" / "DevQA", "P2-NATIVE-CHAIN", repo=ROOT)
            home = run / "workspace"
            manifest = home / "synthetic-manifest.json"
            env = {**os.environ, "LOCALAPPDATA": str(base),
                   "PILOTODIN_SERVER_MODE": "local-devqa", "RL_invariant": "1",
                   "PILOTODIN_HOME": str(home), "PILOTODIN_DESKTOP_SESSION": ""}
            self.assertEqual(report_chain_seed_home(env), home)
            with self.assertRaises(WorkspaceBoundaryError):
                admitted_home(env)
            for change in ({"PILOTODIN_HOME": str(base)}, {"RL_invariant": ""},
                           {"PILOTODIN_SERVER_MODE": ""}):
                with self.assertRaises(WorkspaceBoundaryError):
                    report_chain_seed_home({**env, **change})
            command = [sys.executable, "-B", str(ROOT / "tools" / "Seed_P2_Native_Live_Chain_Local.py")]
            result = subprocess.run(command + [str(base / "wrong.json")], cwd=ROOT,
                env=env, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(list(home.iterdir()), [])
            result = subprocess.run(command + [str(manifest)], cwd=ROOT,
                env=env, capture_output=True, text=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(admitted_home(env), home)
            record = json.loads(manifest.read_text(encoding="utf-8"))
            env.update(PILOTODIN_DEV_CAPABILITY="a"*64, PILOTODIN_DEV_PORT="18042",
                       PILOTODIN_DEV_ORIGIN="http://127.0.0.1:5176")
            code = ("from backend.server_entry import owned_app; "
                    "from fastapi.testclient import TestClient; "
                    "import sys; client=TestClient(owned_app(), "
                    "base_url='http://127.0.0.1:18042', client=('127.0.0.1', 50000)); "
                    "url='/api/reports/'+sys.argv[1]+'?revision=2'; "
                    "assert client.get(url).status_code == 401; "
                    "assert client.get(url,headers={'X-PilotODIN-Dev-Capability':'a'*64,"
                    "'Origin':'http://127.0.0.1:5177'}).status_code == 403; "
                    "assert client.get(url,headers={'X-PilotODIN-Dev-Capability':'a'*64,"
                    "'Origin':'http://127.0.0.1:5176'}).status_code == 200")
            result = subprocess.run([sys.executable, "-B", "-c", code, record["report_id"]],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            record["run_id"] = "other"
            manifest.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaises(WorkspaceBoundaryError):
                admitted_home(env)

    def test_retired_migration_and_unmanaged_launcher_fail_closed(self):
        from Migrate_From_Old_PilotODIN import migrate
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "retired"):
                migrate(root / "old", root / "new")
            self.assertEqual(list(root.iterdir()), [])
        legacy = (ROOT / "tools" / "Verify_P2_Native_Live_Report_Local.ps1").read_text(encoding="utf-8")
        self.assertNotIn("Start-Process", legacy)
        self.assertNotIn("backend.main:app", legacy)
        self.assertIn("exit 2", legacy)
        managed = (ROOT / "tools" / "Verify_P2_DevQA_Native_Chain_Local.ps1").read_text(encoding="utf-8")
        self.assertIn("'backend.server_entry:owned_app','--factory'", managed)
        self.assertIn("'PILOTODIN_SERVER_MODE'", managed)
        self.assertIn("$env:PILOTODIN_SERVER_MODE='local-devqa'", managed)
        self.assertNotIn("'backend.main:app'", managed)

    def test_legacy_desktop_migration_refuses_before_any_io(self):
        from desktop.Migrate_Existing_Workspace import migrate, main
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "old"
            target = root / "new"
            target.mkdir()
            marker = target / "keep.txt"
            marker.write_bytes(b"preserve")
            # Both entrypoints must refuse even without inspecting the paths.
            with patch.object(Path, "resolve", side_effect=AssertionError("unexpected path inspection")), \
                 patch.object(Path, "exists", side_effect=AssertionError("unexpected path inspection")):
                with self.assertRaisesRegex(ValueError, "suspended"):
                    migrate(source, target)
                with redirect_stderr(StringIO()):
                    self.assertEqual(main(), 2)
            self.assertEqual(marker.read_bytes(), b"preserve")
            self.assertFalse(source.exists())
            self.assertEqual(list(target.iterdir()), [marker])

    def test_owned_pipe_accepts_fragmented_stop_without_eof(self):
        server = SimpleNamespace(should_exit=False)
        rd, wr = os.pipe()
        thread = Thread(target=_watch_desktop_pipe, args=(server, rd), daemon=True)
        try:
            thread.start()
            os.write(wr, SHUTDOWN_REQUEST[:4])
            os.write(wr, SHUTDOWN_REQUEST[4:])
            thread.join(2)
            self.assertFalse(thread.is_alive())
            self.assertTrue(server.should_exit)
        finally:
            os.close(wr)
            thread.join(2)
            os.close(rd)

    def test_eof_or_invalid_pipe_is_fail_closed(self):
        for message in (b"", b"unexpected"):
            server = SimpleNamespace(should_exit=False)
            rd, wr = os.pipe()
            try:
                if message:
                    os.write(wr, message)
                os.close(wr)
                _watch_desktop_pipe(server, rd)
                self.assertTrue(server.should_exit)
            finally:
                os.close(rd)



class C3RequestTrustTests(unittest.TestCase):
    """Pure transport/header fixtures; no actual server, model or owner files."""

    def setUp(self):
        from backend.request_auth import RequestTrust
        self.secret = "a" * 64
        self.desktop = RequestTrust("desktop", 9012, self.secret)
        self.dev = RequestTrust("dev", 8000, "b" * 64, "http://127.0.0.1:5173")

    def scope(self, trust=None, method="GET", origin=None):
        trust = trust or self.desktop
        headers = [(b"host", f"127.0.0.1:{trust.port}".encode()),
                   (trust.header, trust.secret.encode())]
        if origin is not None:
            headers.append((b"origin", origin.encode()))
        return {"type": "http", "scheme": "http", "method": method,
                "client": ("127.0.0.1", 50000), "server": ("127.0.0.1", trust.port),
                "headers": headers}

    def test_c3_contract_is_explicit_immutable_and_secret_not_repr(self):
        from dataclasses import FrozenInstanceError
        from backend.request_auth import RequestTrust, authorize
        self.assertNotIn(self.secret, repr(self.desktop))
        with self.assertRaises(FrozenInstanceError):
            self.desktop.secret = "c" * 64
        for mode, port, secret, origin in (
                ("", 9012, self.secret, None), ("test", 9012, self.secret, None),
                ("desktop", 9012, "", None), ("desktop", 9012, "x" * 64, None),
                ("desktop", 9012, self.secret, "http://127.0.0.1:5173"),
                ("desktop", True, self.secret, None),
                ("dev", 8000, self.secret, None),
                ("dev", 8000, self.secret, "https://evil.example")):
            with self.subTest(mode=mode, port=port, origin=origin):
                with self.assertRaises(ValueError):
                    RequestTrust(mode, port, secret, origin)
        self.assertEqual(authorize(self.scope(), None).status, 503)

    def test_c3_direct_bytecode_diagnostic_contract(self):
        from backend.request_auth import RequestTrust, authorize
        from qa.p4_research import n12_backend_bytecode as diagnostic
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "pilotodin-bytecode-a1b2c3d4" / "observed"
            env = {"CI":"true","GITHUB_ACTIONS":"true","RUNNER_OS":"Windows",
                   "RUNNER_ENVIRONMENT":"github-hosted","GITHUB_EVENT_NAME":"push",
                   "GITHUB_RUN_ATTEMPT":"1","GITHUB_REF_NAME":"feature/live-dev-workspace-20261023",
                   "GITHUB_RUN_ID":"123","RUNNER_TEMP":str(root),
                   "PILOTODIN_SERVER_MODE":"bytecode-control","PYTHONDONTWRITEBYTECODE":"1",
                   "PILOTODIN_HOME":str(home),"PILOTODIN_DEV_PORT":"19482",
                   "PILOTODIN_DEV_CAPABILITY":self.secret}
            trust, admitted = diagnostic.diagnostic_contract(env)
            self.assertEqual(admitted, home)
            self.assertEqual(trust.origins, frozenset())
            self.assertEqual(trust.header, b"x-pilotodin-dev-capability")
            self.assertTrue(authorize(self.scope(trust), trust).allowed)
            self.assertEqual(authorize(self.scope(trust, origin="http://127.0.0.1:5173"), trust).status, 403)
            self.assertEqual(authorize(self.scope(trust, method="OPTIONS"), trust).status, 403)
            missing = self.scope(trust)
            missing["headers"] = missing["headers"][:1]
            self.assertEqual(authorize(missing, trust).status, 401)
            with self.assertRaises(ValueError):
                RequestTrust("diagnostic-direct", 19482, self.secret, "http://127.0.0.1:5173")
            for change in ({"PILOTODIN_DEV_CAPABILITY":""},{"GITHUB_RUN_ATTEMPT":"2"},
                           {"PILOTODIN_HOME":str(root/"owner")},{"PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5173"},
                           {"PILOTODIN_DESKTOP_SESSION":self.secret},{"PILOTODIN_DEV_PORT":"65536"}):
                with self.subTest(changes=tuple(change)):
                    with patch.dict(os.environ,{**env,**change},clear=True), \
                         patch("backend.workspace_boundary.existing_fixture_home",side_effect=AssertionError("Workspace inspected")):
                        with self.assertRaises((ValueError,RuntimeError)):
                            diagnostic.owned_diagnostic_app()
            self.assertFalse(home.exists())
            self.assertEqual(diagnostic.uvicorn_args(19482),
                ["qa.p4_research.n12_backend_bytecode:owned_diagnostic_app","--factory",
                 "--host","127.0.0.1","--port","19482","--no-access-log","--no-proxy-headers"])
            self.assertIsNone(diagnostic._NoRedirect().redirect_request(None,None,302,"",{},"https://example.invalid"))
            with patch.object(diagnostic.HTTP,"open",side_effect=AssertionError("Network accessed")):
                for candidate,path in ((None,"/api/health"), (self.desktop,"/api/health"),
                                       (trust,"/other"), (trust,"/api/health#wrong")):
                    with self.assertRaises(RuntimeError):
                        diagnostic.request(candidate,path)
            # Actual guarded ASGI app in an isolated Python child, no diagnostic
            # capture, native app or network listener.
            home.mkdir(parents=True)
            child_env = {key:value for key,value in os.environ.items()
                         if not key.upper().startswith(("PILOTODIN_","VITE_"))}
            child_env.update(env)
            code = ("from qa.p4_research.n12_backend_bytecode import owned_diagnostic_app; "
                    "from fastapi.testclient import TestClient; "
                    "import os; client=TestClient(owned_diagnostic_app(),"
                    "base_url='http://127.0.0.1:19482',client=('127.0.0.1',50000)); "
                    "assert client.get('/api/health').status_code==401; "
                    "h={'X-PilotODIN-Dev-Capability':os.environ['PILOTODIN_DEV_CAPABILITY']}; "
                    "assert client.get('/api/projects',headers=h).json()==[]; "
                    "assert client.get('/api/health',headers={**h,'Origin':'http://127.0.0.1:5173'}).status_code==403")
            result = subprocess.run([sys.executable,"-B","-c",code], cwd=ROOT, env=child_env,
                                    capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_c3_p2_full_stack_owned_seed_contract(self):
        from backend.request_auth import authorize
        from tools import Verify_P2_Real_API_Integration_Local as integration
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(prefix="pilotodin-p2-full-stack-") as tmp:
            home=Path(tmp).resolve()/"workspace"
            home.mkdir()
            private,trust=integration.service_environment({"PYTHONDONTWRITEBYTECODE":"1"},home,19281,5176)
            self.assertTrue(authorize(self.scope(trust,origin="http://127.0.0.1:5176"),trust).allowed)
            for change in ({"PILOTODIN_HOME":str(home.parent/"data")},{"PILOTODIN_DEV_CAPABILITY":""},
                           {"PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5175"},{"PILOTODIN_DEV_PORT":"5176"},
                           {"VITE_PILOTODIN_P2_FULL_STACK":"0"},
                           {"PILOTODIN_DESKTOP_SESSION":self.secret},{"PILOTODIN_HOSTED_NATIVE_AUTH":"1"}):
                with self.subTest(change=tuple(change)):
                    with patch.dict(os.environ,{**private,**change},clear=True), \
                         patch("backend.workspace_boundary.existing_fixture_home",side_effect=AssertionError("Workspace inspected")):
                        with self.assertRaises(ValueError):
                            integration.owned_full_stack_app()
            request=integration.private_request(trust,"/api/health")
            self.assertEqual(request.full_url,"http://127.0.0.1:19281/api/health")
            self.assertEqual(request.get_header("X-pilotodin-dev-capability"),trust.secret)
            self.assertIsNone(integration.NoRedirect().redirect_request(None,None,302,"",{},"https://example.invalid"))
            env={key:value for key,value in os.environ.items()
                 if not key.upper().startswith(("PILOTODIN_","VITE_"))}
            env.update(private)
            env.pop("RL_invariant",None)
            fixture,items=integration.seed_subprocess(home,env)
            self.assertEqual(len(items),2)
            self.assertEqual(fixture["project_a"],items[0][0])
            self.assertTrue(all(path.is_file() for _,path,_ in items))
            # The seed has exited; a new guarded serving process can acquire the workspace.
            code=("from tools.Verify_P2_Real_API_Integration_Local import owned_full_stack_app; "
                  "from fastapi.testclient import TestClient; import os; "
                  "client=TestClient(owned_full_stack_app(),base_url='http://127.0.0.1:19281',"
                  "client=('127.0.0.1',50000)); "
                  "assert client.get('/api/projects').status_code==401; "
                  "h={'X-PilotODIN-Dev-Capability':os.environ['PILOTODIN_DEV_CAPABILITY']}; "
                  "assert len(client.get('/api/projects',headers=h).json())==2")
            result=subprocess.run([sys.executable,"-B","-c",code],cwd=ROOT,env=env,
                                  capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_c3_historical_owner_r03_approval_cannot_be_replayed(self):
        # The script must refuse before git, Windows checks, sockets, temp
        # allocation or any executable. Neither old CLI mode grants authority.
        from unittest.mock import patch
        script = ROOT / "tools" / "Verify_Local_Analytics_Windows_Native.py"
        for args in (["--run-approved"], ["--relaunch-approved","pilotodin-r03-native-1v829nh2"]):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable,"-B",str(script),*args],
                    cwd=ROOT,capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,2,result.stderr)
                self.assertIn("Historical R03 native approval consumed",result.stderr)
        # Import the same module without running its command entrypoint.
        import importlib.util
        with patch.object(sys,"path",[str(script.parent),*sys.path]):
            spec=importlib.util.spec_from_file_location("retired_r03_native",script)
            retired=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(retired)
        with patch.object(retired,"plain",side_effect=AssertionError("Unexpected git/tool inspection")), \
             patch.object(retired.socket,"socket",side_effect=AssertionError("Unexpected socket allocation")):
            for reuse in (False,True):
                with self.assertRaisesRegex(ValueError,"Historical R03 native approval consumed"):
                    retired.preflight(reuse=reuse)

    def test_c3_explicit_inprocess_fixture_adapter(self):
        from fastapi import FastAPI, Request
        from backend.request_auth import request_authorized, RequestTrust
        from tests.fixture_http import fixture_client
        from unittest.mock import patch

        app = FastAPI()
        calls = []

        @app.get("/api/witness")
        def witness(request: Request):
            calls.append(request_authorized(request.scope))
            return {"authorized": calls[-1], "peer": request.client.host,
                    "server": request.url.hostname, "port": request.url.port}

        before = dict(os.environ)
        with fixture_client(app) as first, fixture_client(app) as second:
            self.assertEqual(first.get("/api/witness").json(),
                {"authorized": True, "peer": "127.0.0.1", "server": "127.0.0.1", "port": 8000})
            self.assertNotEqual(first.headers["x-pilotodin-dev-capability"],
                                second.headers["x-pilotodin-dev-capability"])
            self.assertEqual(second.get("/api/witness",headers={
                "X-PilotODIN-Dev-Capability": first.headers["x-pilotodin-dev-capability"]}).status_code,401)
            self.assertEqual(first.get("/api/witness",headers={"Origin":"https://untrusted.invalid"}).status_code,403)
            self.assertEqual(first.get("/api/witness",headers={"X-Forwarded-For":"127.0.0.1"}).status_code,403)
        self.assertEqual(dict(os.environ),before)
        self.assertEqual(calls,[True])
        trust=RequestTrust("desktop",9012,self.secret)
        with fixture_client(app,trust=trust,authenticated=False) as negative:
            self.assertEqual(negative.get("/api/witness").status_code,401)
            self.assertEqual(negative.get("/api/witness",headers={"X-PilotODIN-Session":self.secret}).json()["port"],9012)
            with patch.dict(os.environ,{"PILOTODIN_DESKTOP_SESSION":"b"*64}):
                self.assertEqual(negative.get("/api/witness",headers={"X-PilotODIN-Session":self.secret}).status_code,200)
                self.assertEqual(negative.get("/api/witness",headers={"X-PilotODIN-Session":"b"*64}).status_code,401)
        self.assertEqual(calls,[True,True,True])
        with self.assertRaises(ValueError):
            fixture_client(app,authenticated=False)

    def test_c3_transport_and_exact_origin(self):
        from backend.request_auth import authorize
        for origin in (None, "http://tauri.localhost", "https://tauri.localhost", "tauri://localhost"):
            self.assertTrue(authorize(self.scope(origin=origin), self.desktop).allowed)
        for changes in ({"client": ("192.0.2.1", 50000)},
                        {"client": ("testclient", 50000)}, {"client": None},
                        {"server": ("0.0.0.0", 9012)}, {"server": ("127.0.0.1", 8000)},
                        {"server": ("testserver", 80)}, {"scheme": "https"},
                        {"type": "websocket"}):
            with self.subTest(changes=changes):
                self.assertEqual(authorize({**self.scope(), **changes}, self.desktop).status, 403)
        for origin in ("null", "https://evil.example", "http://127.0.0.1:5173"):
            self.assertEqual(authorize(self.scope(origin=origin), self.desktop).status, 403)
        self.assertTrue(authorize(self.scope(self.dev, origin=self.dev.dev_origin), self.dev).allowed)
        self.assertEqual(authorize(self.scope(self.dev, origin="http://127.0.0.1:5174"), self.dev).status, 403)
        self.assertEqual(authorize(self.scope(self.dev, origin="http://tauri.localhost"), self.dev).status, 403)

    def test_c3_missing_wrong_duplicate_and_malformed_credentials(self):
        from backend.request_auth import authorize
        original = self.scope()
        host, token = original["headers"]
        for headers, status in (
                ([host], 401), ([host, (token[0], b"b"*64)], 401),
                ([host, (token[0], b"")], 401), ([host, (token[0], b"\xff")], 400),
                ([host, (token[0], b" "+token[1])], 400),
                ([host, (token[0], b"a"*257)], 400), ([host, token, token], 400),
                ([host, token, (b"X-PilotODIN-Session", token[1])], 400),
                ([host, token, (b"x-pilotodin-dev-capability", b"b"*64)], 401),
                ([token], 403), ([host, host, token], 400),
                ([(b"host", b"testserver"), token], 403),
                ([(b"host", b"127.0.0.1:8000"), token], 403),
                ([(b"host", b"localhost.evil:9012"), token], 403),
                ([host, token, (b"origin", b"http://tauri.localhost"),
                  (b"origin", b"http://tauri.localhost")], 400),
                ([host, token, (b"x-forwarded-for", b"127.0.0.1")], 403),
                ([host, token, (b"forwarded", b"for=127.0.0.1")], 403)):
            with self.subTest(status=status):
                self.assertEqual(authorize({**original, "headers": headers}, self.desktop).status, status)

    def test_c3_preflight_is_only_bounded_cors_negotiation(self):
        from backend.request_auth import authorize
        for trust, origin in ((self.desktop, "http://tauri.localhost"),
                              (self.dev, self.dev.dev_origin)):
            raw = self.scope(trust, "OPTIONS", origin)
            raw["headers"] = [pair for pair in raw["headers"] if pair[0] != trust.header]
            raw["headers"] += [(b"access-control-request-method", b"POST"),
                               (b"access-control-request-headers", b"content-type, "+trust.header)]
            decision = authorize(raw, trust)
            self.assertTrue(decision.allowed)
            self.assertTrue(decision.preflight)
            self.assertFalse(authorize({**raw, "method": "POST"}, trust).allowed)
            for headers in (
                    raw["headers"][:-1],
                    raw["headers"][:-1] + [(b"access-control-request-headers", b"content-type")],
                    raw["headers"][:-1] + [(b"access-control-request-headers", trust.header+b", x-extra")],
                    raw["headers"][:-1] + [(b"access-control-request-headers", trust.header+b", "+trust.header)],
                    raw["headers"][:-2] + [(b"access-control-request-method", b"CONNECT"), raw["headers"][-1]],
                    raw["headers"] + [(trust.header, trust.secret.encode())],
                    [pair for pair in raw["headers"] if pair[0] != b"origin"]):
                self.assertFalse(authorize({**raw, "headers": headers}, trust).allowed)

    def test_c3_all_actual_methods_require_capability(self):
        from backend.request_auth import RequestTrust, authorize
        for mode in ("dev", "hosted-fixture", "local-devqa"):
            trust = RequestTrust(mode, 8000, "b"*64, "http://127.0.0.1:5178")
            for method in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"):
                scope = self.scope(trust, method, trust.dev_origin)
                with self.subTest(mode=mode, method=method):
                    self.assertTrue(authorize(scope, trust).allowed)
                    self.assertEqual(authorize({**scope, "headers": [scope["headers"][0], scope["headers"][2]]}, trust).status, 401)


    def test_c3_desktop_launcher_captures_mode_and_rejects_mixed_config(self):
        from backend.request_auth import desktop_trust_from_environ, authorize
        env = {"PILOTODIN_DESKTOP_PORT": "9012", "PILOTODIN_DESKTOP_SESSION": self.secret,
               "PILOTODIN_DESKTOP_ALLOW_DEV": "0"}
        release = desktop_trust_from_environ(env)
        env["PILOTODIN_DESKTOP_SESSION"] = "b"*64
        env["PILOTODIN_DESKTOP_ALLOW_DEV"] = "1"
        debug = desktop_trust_from_environ(env)
        self.assertEqual(release.secret, self.secret)
        self.assertEqual(release.mode, "desktop")
        self.assertEqual(debug.mode, "desktop-debug")
        self.assertTrue(authorize(self.scope(debug, origin="http://127.0.0.1:5173"), debug).allowed)
        self.assertFalse(authorize(self.scope(release, origin="http://127.0.0.1:5173"), release).allowed)
        self.assertFalse(authorize(self.scope(debug, origin="http://127.0.0.1:5187"), debug).allowed)
        for change in ({"PILOTODIN_SERVER_MODE":"dev"}, {"PILOTODIN_DEV_CAPABILITY":"c"*64},
                       {"PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5173"},
                       {"PILOTODIN_DESKTOP_ALLOW_DEV":"true"}, {"PILOTODIN_DESKTOP_PORT":"+9012"},
                       {"PILOTODIN_DESKTOP_PORT":"99999"}, {"PILOTODIN_DESKTOP_SESSION":""}):
            with self.subTest(change=tuple(change)):
                with self.assertRaises(ValueError):
                    desktop_trust_from_environ({**env, **change})

    def test_c3_outer_guard_never_reads_body_or_calls_product_for_refusal_or_preflight(self):
        import asyncio
        from backend.request_auth import RequestGuard, request_authorized
        seen = []
        async def product(scope, receive, send):
            self.assertTrue(request_authorized(scope))
            seen.append(scope["method"])
            await send({"type":"http.response.start","status":200,"headers":[]})
            await send({"type":"http.response.body","body":b"ok"})
        guard = RequestGuard(product, self.desktop)
        async def exchange(scope):
            sent = []
            async def receive():
                self.fail("Denied/preflight request must not read body")
            async def send(event):
                sent.append(event)
            await guard(scope, receive, send)
            return sent
        raw = self.scope(method="POST")
        raw["headers"] = raw["headers"][:1]
        raw["pilotodin.request_authorized"] = True
        self.assertEqual(asyncio.run(exchange(raw))[0]["status"], 401)
        self.assertFalse(request_authorized(raw))
        preflight = self.scope(method="OPTIONS", origin="http://tauri.localhost")
        preflight["headers"] = [pair for pair in preflight["headers"] if pair[0] != self.desktop.header]
        preflight["headers"] += [(b"access-control-request-method",b"POST"),
                                 (b"access-control-request-headers",self.desktop.header)]
        self.assertEqual(asyncio.run(exchange(preflight))[0]["status"], 204)
        self.assertEqual(seen, [])
        self.assertEqual(asyncio.run(exchange(self.scope()))[0]["status"], 200)
        self.assertEqual(seen, ["GET"])
        self.assertEqual(asyncio.run(exchange(self.scope(method="CONNECT")))[0]["status"], 405)

    def test_c3_invalid_desktop_startup_refused_before_workspace(self):
        from backend import desktop_runner, workspace_boundary
        from unittest.mock import patch
        from contextlib import redirect_stderr
        from io import StringIO
        env = {"PILOTODIN_DESKTOP_PORT":"9012","PILOTODIN_DESKTOP_SESSION":self.secret,
               "PILOTODIN_HOME":"fixture"}
        for change in ({"PILOTODIN_DESKTOP_SESSION":""},{"PILOTODIN_SERVER_MODE":"hosted-fixture"},
                       {"PILOTODIN_DESKTOP_PORT":"0"},{"PILOTODIN_DESKTOP_ALLOW_DEV":"bad"}):
            with patch.dict(os.environ,{**env,**change},clear=True), \
                 patch.object(workspace_boundary,"hold_process_workspace",side_effect=AssertionError("Unexpected workspace")), \
                 redirect_stderr(StringIO()) as diagnostic:
                self.assertEqual(desktop_runner.main(),2)
                self.assertNotIn(self.secret, diagnostic.getvalue())

    def test_c3_both_desktop_paths_use_same_guarded_uvicorn_builder(self):
        from unittest.mock import patch
        from backend import desktop_runner, resource_session
        from backend.request_auth import RequestGuard
        app = object()
        with patch("uvicorn.Server", side_effect=lambda config: config):
            config = desktop_runner._desktop_server(app,self.desktop)
            self.assertIsInstance(config.app, RequestGuard)
            self.assertFalse(config.proxy_headers)
            self.assertEqual(config.host,"127.0.0.1")
            self.assertEqual(config.port,self.desktop.port)
            self.assertEqual(config.ws,"none")
        with patch.object(desktop_runner,"_desktop_server",return_value=object()) as build, \
             patch.object(resource_session,"compose_owned_desktop",
                          side_effect=lambda bootstrap, factory: SimpleNamespace(run=lambda: bool(factory(app)))):
            self.assertEqual(desktop_runner._run_owned(object(),self.desktop),0)
            build.assert_called_once_with(app,self.desktop)


    def test_c3_live_dev_contract_is_captured_and_mixed_modes_refused(self):
        from backend.request_auth import live_dev_trust_from_environ, authorize
        env={"PILOTODIN_SERVER_MODE":"dev", "PILOTODIN_DEV_PORT":"8000",
             "PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5173",
             "PILOTODIN_DEV_CAPABILITY":self.secret}
        trust=live_dev_trust_from_environ(env)
        self.assertEqual(trust.mode,"dev")
        scope=self.scope(trust,origin=trust.dev_origin)
        self.assertTrue(authorize(scope,trust).allowed)
        self.assertEqual(authorize({**scope,"headers":scope["headers"][:1]},trust).status,401)
        for change in ({"PILOTODIN_DEV_CAPABILITY":""},{"PILOTODIN_DEV_PORT":"8001"},
                       {"PILOTODIN_DEV_ORIGIN":"http://localhost:5173"},
                       {"PILOTODIN_SERVER_MODE":"hosted-fixture"},
                       {"PILOTODIN_DESKTOP_SESSION":self.secret},
                       {"PILOTODIN_DESKTOP_ALLOW_DEV":"1"},
                       {"PILOTODIN_CONTROL_MODE":"pod1"}):
            with self.subTest(change=tuple(change)):
                with self.assertRaises(ValueError):
                    live_dev_trust_from_environ({**env,**change})

    def test_c3_hosted_browser_contract_requires_private_fixture_capability(self):
        from backend.request_auth import hosted_browser_trust_from_environ, authorize
        env={"PILOTODIN_SERVER_MODE":"hosted-fixture","CI":"true","GITHUB_ACTIONS":"true",
             "P1_REAL_HTTP_E2E":"1","GITHUB_RUN_ID":"123",
             "PILOTODIN_DEV_PORT":"8000","PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5178",
             "PILOTODIN_DEV_CAPABILITY":self.secret}
        trust=hosted_browser_trust_from_environ(env)
        self.assertTrue(authorize(self.scope(trust,origin=trust.dev_origin),trust).allowed)
        for change in ({"P1_REAL_HTTP_E2E":""},{"CI":"false"},{"PILOTODIN_DEV_CAPABILITY":""},
                       {"PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5173"},
                       {"PILOTODIN_DESKTOP_SESSION":self.secret}):
            with self.subTest(change=tuple(change)):
                with self.assertRaises(ValueError):
                    hosted_browser_trust_from_environ({**env,**change})

    def test_c3_hosted_native_contract_before_workspace_admission(self):
        from backend.request_auth import hosted_native_trust_from_environ, authorize
        from backend.server_entry import owned_app
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            runner = Path(tmp).resolve()
            home = runner / "P4-71-only-home-123"
            home.mkdir()
            env = {"PILOTODIN_SERVER_MODE":"hosted-fixture", "PILOTODIN_HOSTED_NATIVE_AUTH":"1",
                   "CI":"true", "GITHUB_ACTIONS":"true", "RUNNER_OS":"Windows",
                   "RUNNER_ENVIRONMENT":"github-hosted", "GITHUB_EVENT_NAME":"push",
                   "GITHUB_RUN_ATTEMPT":"1", "GITHUB_REF_NAME":"feature/live-dev-workspace-20261023",
                   "RUNNER_TEMP":str(runner), "GITHUB_RUN_ID":"123", "PILOTODIN_HOME":str(home),
                   "PILOTODIN_DEV_CAPABILITY":self.secret, "PILOTODIN_DEV_PORT":"8000",
                   "PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5173",
                   "VITE_PILOTODIN_AUTH_DEV":"1", "VITE_PILOTODIN_NATIVE_SMOKE":"1"}
            trust = hosted_native_trust_from_environ(env)
            self.assertEqual(admitted_home(env), home)
            self.assertTrue(authorize(self.scope(trust, origin=trust.dev_origin), trust).allowed)
            nested = runner / "journey" / home.name
            nested.mkdir(parents=True)
            self.assertEqual(admitted_home({**env,"PILOTODIN_HOME":str(nested)}), nested)
            for changes in ({"PILOTODIN_DEV_CAPABILITY":""},{"PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5178"},
                            {"GITHUB_RUN_ATTEMPT":"2"},{"RUNNER_OS":"Linux"},
                            {"PILOTODIN_HOME":str(runner/"wrong")},{"P1_REAL_HTTP_E2E":"1"},
                            {"PILOTODIN_DESKTOP_SESSION":self.secret},{"PILOTODIN_HOSTED_NATIVE_AUTH":"0"}):
                with self.subTest(changes=tuple(changes)):
                    with patch.dict(os.environ,{**env,**changes},clear=True), \
                         patch("backend.server_entry.admitted_home",side_effect=AssertionError("Workspace inspected")):
                        with self.assertRaises(ValueError):
                            owned_app()
            self.assertFalse((home/"pilotodin.sqlite3").exists())
            legacy = {k:v for k,v in env.items() if k not in (
                "PILOTODIN_HOSTED_NATIVE_AUTH", "PILOTODIN_DEV_CAPABILITY",
                "PILOTODIN_DEV_ORIGIN", "PILOTODIN_DEV_PORT")}
            with self.assertRaises(WorkspaceBoundaryError):
                admitted_home({**legacy,"PILOTODIN_HOME":str(nested)})
            with patch.dict(os.environ,legacy,clear=True), \
                 patch("backend.server_entry.admitted_home",side_effect=AssertionError("Workspace inspected")):
                with self.assertRaises(WorkspaceBoundaryError):
                    owned_app()

    def test_c3_fixed_local_qa_phase_contracts(self):
        from backend.request_auth import local_fixed_qa_trust_from_environ, authorize
        from backend.server_entry import LOCAL_FIXTURES, owned_app
        from unittest.mock import patch
        for phase in LOCAL_FIXTURES:
            origin = "http://127.0.0.1:5177" if phase.startswith("P2") else "http://127.0.0.1:5178"
            env = {"PILOTODIN_SERVER_MODE":"local-devqa", "PILOTODIN_DEV_PORT":"8000",
                   "PILOTODIN_DEV_ORIGIN":origin, "PILOTODIN_DEV_CAPABILITY":self.secret,
                   "PILOTODIN_HOME":str(ROOT/(phase+"-20261125T000000Z-1234567890")/"workspace")}
            trust = local_fixed_qa_trust_from_environ(env, phase)
            self.assertTrue(authorize(self.scope(trust, origin=origin), trust).allowed)
            for changes in ({"PILOTODIN_DEV_CAPABILITY":""},{"PILOTODIN_DEV_PORT":"8001"},
                            {"PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5176"},
                            {"PILOTODIN_DESKTOP_SESSION":self.secret}):
                with self.subTest(phase=phase, changes=tuple(changes)):
                    with patch.dict(os.environ,{**env,**changes},clear=True), \
                         patch("backend.server_entry.admitted_home",side_effect=AssertionError("Workspace inspected")):
                        with self.assertRaises(ValueError):
                            owned_app()
        with self.assertRaises(ValueError):
            local_fixed_qa_trust_from_environ(env, "unknown")

    def test_c3_managed_report_chain_contract(self):
        from backend.request_auth import local_report_chain_trust_from_environ, authorize
        env = {"PILOTODIN_SERVER_MODE":"local-devqa", "RL_invariant":"1",
               "PILOTODIN_DEV_PORT":"18042", "PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5176",
               "PILOTODIN_DEV_CAPABILITY":self.secret}
        trust = local_report_chain_trust_from_environ(env)
        self.assertEqual(trust.port, 18042)
        scope = self.scope(trust, origin=trust.dev_origin)
        self.assertTrue(authorize(scope, trust).allowed)
        self.assertEqual(authorize({**scope,"headers":scope["headers"][:1]}, trust).status, 401)
        for changes in ({"RL_invariant":""},{"PILOTODIN_DEV_PORT":"5176"},
                        {"PILOTODIN_DEV_PORT":"08000"},{"PILOTODIN_DEV_PORT":"65536"},
                        {"PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5177"},
                        {"PILOTODIN_DEV_CAPABILITY":""},{"PILOTODIN_SERVER_MODE":"dev"},
                        {"PILOTODIN_DESKTOP_SESSION":self.secret},
                        {"PILOTODIN_CONTROL_MODE":"pod1"}):
            with self.subTest(changes=tuple(changes)):
                with self.assertRaises(ValueError):
                    local_report_chain_trust_from_environ({**env, **changes})

    def test_c3_managed_report_chain_missing_capability_refuses_before_workspace(self):
        from backend import server_entry
        from unittest.mock import patch
        env = {"PILOTODIN_SERVER_MODE":"local-devqa", "RL_invariant":"1",
               "PILOTODIN_HOME":str(ROOT/"P2-NATIVE-CHAIN-20261125T000000Z-1234567890"/"workspace")}
        with patch.dict(os.environ,env,clear=True), \
             patch.object(server_entry,"admitted_home",side_effect=AssertionError("Workspace inspected")):
            with self.assertRaises(ValueError):
                server_entry.owned_app()

    def test_c3_live_dev_missing_capability_refuses_before_workspace(self):
        from backend import server_entry
        from unittest.mock import patch
        with patch.dict(os.environ,{"PILOTODIN_SERVER_MODE":"dev"},clear=True), \
             patch.object(server_entry,"admitted_home",side_effect=AssertionError("Workspace inspected")):
            with self.assertRaises(ValueError):
                server_entry.owned_app()
        with patch.dict(os.environ,{"PILOTODIN_SERVER_MODE":"hosted-fixture",
                                   "PILOTODIN_DEV_CAPABILITY":self.secret},clear=True), \
             patch.object(server_entry,"admitted_home",side_effect=AssertionError("Workspace inspected")):
            with self.assertRaises(WorkspaceBoundaryError):
                server_entry.owned_app()



class M1OrdinaryLiveDevTests(unittest.TestCase):
    def test_real_dev_factory_deterministic_journey_and_reopen(self):
        # Fresh, disposable checkout-shaped source root: use the real factory,
        # actual workspace admission and process lock, no owner workspace.
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp).resolve()
            target = checkout / "backend"
            target.mkdir()
            for path in (ROOT / "backend").glob("*.py"):
                shutil.copy2(path, target / path.name)
            env = {k:v for k,v in os.environ.items()
                   if not k.startswith("PILOTODIN_") and k not in ("PYTHONPATH", "PYTHONHOME")}
            env.update(PILOTODIN_SERVER_MODE="dev",
                       PILOTODIN_HOME=str(checkout / ".pilotodin-dev-data"),
                       PILOTODIN_DEV_CAPABILITY="a"*64, PILOTODIN_DEV_PORT="8000",
                       PILOTODIN_DEV_ORIGIN="http://127.0.0.1:5173")
            common = r'''
import json, threading, time
from pathlib import Path
from fastapi.testclient import TestClient
from backend.server_entry import owned_app
app=owned_app()
from backend import autonomy, main, storage, quality, persistent_analysis as pa
from backend.m1_demo_contract import RAW
from backend.resource_admission import GIB
main.resource_policy.memory_status=lambda: {"available_bytes":3*GIB}
main.ai_provider.offline_inference_enabled=lambda:False
def forbid(*args,**kwargs):
    raise AssertionError("Model transport forbidden")
autonomy.default_planner=forbid
main.ai_provider.respond=forbid
main.ai_provider._call_provider=forbid
main.ai_provider._call_ollama=forbid
autonomy.bundled_inference.generate=forbid
def client():
    return TestClient(app,base_url="http://127.0.0.1:8000",client=("127.0.0.1",50000),
                      headers={"X-PilotODIN-Dev-Capability":"a"*64})
def ok(r,code=200):
    assert r.status_code==code,(r.status_code,r.text[:400])
    return r.json()
def route(inv,suffix=""):
    return "/api/investigations/"+inv+"/autonomy"+suffix
def create(c,pid,objective):
    return ok(c.post("/api/projects/"+pid+"/investigations",json={"objective":objective}),201)["id"]
def terminal(c,inv,expected):
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        run=ok(c.get(route(inv)))
        if run and run["status"]==expected:
            return run
        if run and run["status"] in ("failed","needs_review","stale","ready_for_review","cancelled","interrupted"):
            raise AssertionError(run)
        time.sleep(.03)
    raise AssertionError("run did not settle")
def after_reap(c,path):
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        r=c.get(path)
        if r.status_code!=409:
            return r
        time.sleep(.03)
    raise AssertionError("owner not reaped")
'''
            # Only one lifespan per process, and an explicit missing-token probe.
            first = common + r'''
with client() as c:
    from fastapi.testclient import TestClient
    unauth=TestClient(app,base_url="http://127.0.0.1:8000",client=("127.0.0.1",50001))
    try:
        assert unauth.get("/api/projects").status_code==401
    finally:
        unauth.close()
    assert ok(c.get("/api/projects/deletion-capability"))=={"available":True}
    pid=ok(c.post("/api/projects",files={"file":("retail.csv",RAW,"text/csv")}),201)["id"]
    source=Path(storage.get_project(pid)["dataset_path"])
    assert source.read_bytes()==RAW and quality.current_version(pid)==0
    model=create(c,pid,"Investigate sales")
    assert c.post(route(model,"/start"),json={"max_steps":5}).status_code==409
    assert ok(c.get(route(model))) is None
    objective='Deterministic: Investigate the median of "Sales" across "Region" groups'
    inv=create(c,pid,objective)
    # A real legacy upload request owns its entire ASGI lifetime, not just
    # its response headers. The deterministic handoff must refuse during it.
    from concurrent.futures import ThreadPoolExecutor
    import anyio
    from starlette.datastructures import UploadFile as StarletteUploadFile
    uploading,upload_release=threading.Event(),threading.Event()
    read_upload=StarletteUploadFile.read
    async def hold_upload(self,*args,**kwargs):
        # Pause inside the actual admitted request without blocking its ASGI
        # event loop. A synchronous Event.wait here invalidates concurrency.
        if self.filename=="legacy.csv":
            uploading.set()
            assert await anyio.to_thread.run_sync(upload_release.wait,10), "legacy upload pause timeout"
        return await read_upload(self,*args,**kwargs)
    StarletteUploadFile.read=hold_upload
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(lambda: c.post("/api/projects",files={"file":("legacy.csv",RAW,"text/csv")}))
            try:
                assert uploading.wait(5), "legacy upload never reached admitted read"
                assert not future.done(), "legacy upload settled before overlap"
                conflict=c.post(route(inv,"/start"),json={"max_steps":5})
                assert conflict.status_code==409,(conflict.status_code,conflict.text[:400])
                assert not future.done(), "legacy upload settled before refusal"
                assert ok(c.get(route(inv))) is None
                assert not future.done(), "legacy upload settled before state check"
            finally:
                upload_release.set()
            other=ok(future.result(timeout=15),201)["id"]
    finally:
        StarletteUploadFile.read=read_upload
    entered,release=threading.Event(),threading.Event()
    real=pa.advance
    def pause(*args,**kwargs):
        entered.set()
        assert release.wait(10),"worker pause timeout"
        return real(*args,**kwargs)
    pa.advance=pause
    try:
        ok(c.post(route(inv,"/start"),json={"max_steps":5}),202)
        assert entered.wait(5)
        assert c.post(route(inv,"/start"),json={"max_steps":5}).status_code==409
        assert c.post("/api/projects",files={"file":("blocked.csv",RAW,"text/csv")}).status_code==409
        assert ok(c.get(route(inv)))["status"]=="running"
        assert ok(c.post(route(inv,"/cancel")))["status"]=="cancelled"
        assert ok(c.get("/api/investigations/"+inv))["artifacts"]==[]
    finally:
        release.set()
        pa.advance=real
    after_reap(c,"/api/projects/"+pid+"/deletion-impact?expected_revision=0").raise_for_status()
    good=create(c,pid,objective)
    ident=ok(c.post(route(good,"/start"),json={"max_steps":5}),202)["id"]
    run=terminal(c,good,"ready_for_review")
    assert run["id"]==ident and len(run["steps"])==3
    artifacts=ok(c.get("/api/investigations/"+good))["artifacts"]
    by_id={e["id"]:e for e in artifacts}
    assert len(by_id)==3 and set(by_id)=={s["evidence_id"] for s in run["steps"]}
    assert all(s["status"]=="completed" for s in run["steps"])
    overall=by_id[run["steps"][1]["evidence_id"]]["result"]["facts"]
    assert overall=={"value":300,"matching_rows":6,"usable_rows":5,"excluded_rows":1},overall
    grouped=by_id[run["steps"][2]["evidence_id"]]["result"]["facts"]
    assert {g["group"]:g["value"] for g in grouped["groups"]}=={"Gauteng":150,"Mpumalanga":350,"Limpopo":10000}
    assert next(g for g in grouped["groups"] if g["group"]=="Limpopo")["excluded_rows"]==1
    assert grouped["blank_group"]["value"] is None and grouped["blank_group"]["matching_rows"]==0
    evidence=[s["evidence_id"] for s in run["steps"]]
    after_reap(c,"/api/projects/"+pid+"/report-evidence").raise_for_status()
    report=ok(c.post("/api/projects/"+pid+"/reports",json={"title":"Verified M1","narrative":"","evidence_ids":evidence}),201)
    rid=report["id"]
    assert report["revision"]==1
    reread=ok(c.get("/api/reports/"+rid+"?revision=1"))
    assert reread["content_sha256"]==report["content_sha256"]
    assert reread["evidence"]==report["evidence"]
    assert [e["id"] for e in report["evidence"]]==evidence
    assert report["dataset_versions"]==[0]
    assert report["evidence"][1]["result"]["summary"]["Result"]==300
    rows=report["evidence"][2]["result"]["data"]
    assert {row["Group"]:row["Result"] for row in rows}=={
        "Value: Gauteng":150,"Value: Mpumalanga":350,"Value: Limpopo":10000,
        "(Blank grouping value)":"Unavailable"}
    import re, html
    import pypdfium2
    for kind in ("html","pdf"):
        r=c.get("/api/reports/"+rid+"/export/"+kind+"?revision=1")
        assert r.status_code==200,r.text[:200]
        assert "_rev1."+kind in r.headers["Content-Disposition"]
        assert r.content.startswith(b"%PDF" if kind=="pdf" else b"<!")
        if kind=="html":
            text=html.unescape(re.sub(r"<[^>]*>"," ",r.text))
        else:
            pdf=pypdfium2.PdfDocument(r.content)
            pages=[]
            try:
                for index in range(len(pdf)):
                    page=pdf[index]
                    try:
                        tp=page.get_textpage()
                        try:
                            pages.append(tp.get_text_range())
                        finally:
                            tp.close()
                    finally:
                        page.close()
            finally:
                pdf.close()
            text=" ".join(pages)
        flat=" ".join(text.split())
        assert rid in re.sub(r"\s+","",flat) and report["content_sha256"] in re.sub(r"\s+","",flat)
        assert "Revision 1" in flat and "Verified M1" in flat
        assert re.search(r"\bResult\s+300(?:\.0+)?\b",flat), (kind,"overall result")
        for label, value in (("Value: Gauteng",150),("Value: Mpumalanga",350),("Value: Limpopo",10000)):
            # A grouped result must occur in its own displayed row, not
            # merely anywhere in the document (hashes can contain digits).
            tail=flat.split(label,1)
            assert len(tail)==2,(kind,label)
            row=re.split(r"Value: |\(Blank grouping value\)",tail[1],maxsplit=1)[0]
            assert re.search(r"(?<![\d.])"+str(value)+r"(?:\.0+)?(?![\d.])",row),(kind,label)
        assert re.search(r"\(Blank grouping value\).*?Unavailable",flat),(kind,"blank group")
    # Deletion remains an actual existing isolated Live Dev feature.
    # Delete only the extra generated legacy-upload project.
    impact=ok(c.get("/api/projects/"+other+"/deletion-impact?expected_revision=0"))
    assert impact["deletion_available"],impact
    ok(c.post("/api/projects/delete",json={"confirmation":"DELETE","projects":[{
        "id":other,"name":impact["name"],"expected_revision":impact["revision"],
        "linked_sqlite_rows":impact["linked_sqlite_rows"]}]}))
    assert storage.get_project(other) is None
    assert source.read_bytes()==RAW and quality.current_version(pid)==0
    assert not autonomy._ACTIVE
    # Arrange shutdown during a real DATA advance. The admitted first
    # callback may settle; the stopping coordinator must deny the next.
    from backend.resource_admission import Coordinator
    stopping=threading.Event()
    advancing=threading.Event()
    begin=Coordinator.begin_shutdown
    def signal_shutdown(self):
        begin(self)
        stopping.set()
    def wait_shutdown(*args,**kwargs):
        advancing.set()
        assert stopping.wait(10),"shutdown was not signalled"
        return real(*args,**kwargs)
    Coordinator.begin_shutdown=signal_shutdown
    pa.advance=wait_shutdown
    shutdown_inv=create(c,pid,objective)
    shutdown_run=ok(c.post(route(shutdown_inv,"/start"),json={"max_steps":5}),202)["id"]
    assert advancing.wait(5)
# Genuine lifespan exit, bounded join and durable settlement.
assert not autonomy._ACTIVE
settled=autonomy.for_investigation(shutdown_inv)
assert settled["id"]==shutdown_run and settled["status"]=="interrupted",settled
assert [s["status"] for s in settled["steps"]]==["completed","proposed"]
assert source.read_bytes()==RAW and quality.current_version(pid)==0
Path("reopen-receipt.json").write_text(json.dumps({"pid":pid,"rid":rid,"sha":report["content_sha256"],
    "inv":shutdown_inv,"run":shutdown_run,"first":settled["steps"][0]["evidence_id"]}))
'''
            second = common + r'''
with client() as c:
    receipt=json.loads(Path("reopen-receipt.json").read_text())
    report=ok(c.get("/api/reports/"+receipt["rid"]+"?revision=1"))
    assert report["content_sha256"]==receipt["sha"] and report["revision"]==1
    assert quality.current_version(receipt["pid"])==0
    assert Path(storage.get_project(receipt["pid"])["dataset_path"]).read_bytes()==RAW
    assert not autonomy._ACTIVE
    inv=receipt["inv"]
    interrupted=ok(c.get(route(inv)))
    assert interrupted["id"]==receipt["run"] and interrupted["status"]=="interrupted"
    assert interrupted["steps"][0]["evidence_id"]==receipt["first"]
    resumed=ok(c.post(route(inv,"/resume")),202)
    assert resumed["id"]==receipt["run"]
    final=terminal(c,inv,"ready_for_review")
    assert len(final["steps"])==3 and final["steps"][0]["evidence_id"]==receipt["first"]
    assert len({s["evidence_id"] for s in final["steps"]})==3
    after_reap(c,"/api/projects/"+receipt["pid"]+"/report-evidence").raise_for_status()
    assert not autonomy._ACTIVE
    assert quality.current_version(receipt["pid"])==0
    assert Path(storage.get_project(receipt["pid"])["dataset_path"]).read_bytes()==RAW
'''
            for stage, code in (("connected",first),("reopen",second)):
                result=subprocess.run([sys.executable,"-B","-c",code],cwd=checkout,
                                      env=env,capture_output=True,text=True,timeout=90)
                self.assertEqual(result.returncode,0,stage+": "+result.stderr[-6000:])


if __name__ == "__main__":
    unittest.main()
