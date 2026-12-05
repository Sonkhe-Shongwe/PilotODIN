"""Disarmed IPD-2 synthetic local Windows browser composition; not production entry."""
from contextlib import asynccontextmanager
import os
from pathlib import Path
import re

EXECUTION_GRANTED = False
RAW = b"Region,Sales,Cost,Outcome\nGauteng,100,10,Yes\nGauteng,200,20,No\nMpumalanga,300,30,Yes\nMpumalanga,400,40,Yes\nLimpopo,10000,1000,\nLimpopo,,60,No\n"

def owned_app():
    if not EXECUTION_GRANTED:
        raise RuntimeError("IPD2_EXECUTION_NOT_AUTHORISED")
    env = os.environ
    if (env.get("IPD2_GRAPHICAL") != "LOCAL_WINDOWS" or os.name != "nt"
            or env.get("GITHUB_ACTIONS") or env.get("CI")
            or env.get("PILOTODIN_SERVER_MODE") != "dev"
            or env.get("PILOTODIN_HOSTED_NATIVE_AUTH") is not None):
        raise RuntimeError("IPD2_LOCAL_SCOPE_REQUIRED")
    from backend.request_auth import RequestGuard, live_dev_trust_from_environ
    from backend.server_entry import admitted_home
    from backend.workspace_boundary import hold_process_workspace, configure_process_scratch
    trust = live_dev_trust_from_environ(env)
    home = admitted_home(env)
    root = Path(__file__).resolve().parents[2]
    stage = Path(env.get("IPD2_STAGE", ""))
    if (not stage.is_absolute() or stage.name != "PilotODIN-IPD-2-Graphical-CFT1-20261205"
            or stage.parent != Path(env["IPD2_ORIGINAL_TEMP"])
            or root != stage / "source" or home != root / ".pilotodin-dev-data"
            or (stage / "attempt.txt").read_text(encoding="utf-8-sig").strip() != "P4-IPD-2-LOCAL-GRAPHICAL-CFT1-20261205"):
        raise RuntimeError("IPD2_EXCLUSIVE_WORKSPACE_REQUIRED")
    if home.exists() or home.is_symlink():
        raise RuntimeError("IPD2_FRESH_WORKSPACE_REQUIRED")
    home = hold_process_workspace(str(home))
    env["PILOTODIN_HOME"] = str(home)
    configure_process_scratch(home)
    # Import only after exact workspace admission and writer lease.
    from backend import main, storage, quality, autonomy, ai_provider, bundled_inference
    from backend.resource_admission import Coordinator, GIB
    from backend.resource_autonomy import AutonomyStages
    from starlette.responses import JSONResponse

    inference_attempts = []
    denied = []
    writes = {"import": 0, "investigation": 0, "start": 0, "report": 0}
    def forbid(*args, **kwargs):
        inference_attempts.append("UNEXPECTED_PROVIDER")
        raise RuntimeError("IPD2_MODEL_TRANSPORT_FORBIDDEN")
    # These are test-only denial adapters, never substitutes for computed evidence.
    autonomy.default_planner = forbid
    ai_provider.respond = forbid
    ai_provider._call_provider = forbid
    ai_provider._call_ollama = forbid
    ai_provider._ollama_request = forbid
    bundled_inference.generate = forbid
    coordinator = Coordinator(lambda: "adaptive", lambda: 3 * GIB)
    owner = autonomy.OwnedAutonomy(AutonomyStages(coordinator, forbid))
    app = main.build_owned_app(coordinator, owner, forbid)
    original = app.router.lifespan_context

    @asynccontextmanager
    async def lifecycle(application):
        async with original(application):
            if storage.list_projects():
                raise RuntimeError("IPD2_NOT_EMPTY")
            yield
        if not owner.drain(5) or coordinator.status()["active"]:
            raise RuntimeError("IPD2_WORKER_SETTLEMENT_UNKNOWN")
        coordinator.begin_shutdown()
        projects = storage.list_projects()
        if len(projects) != 1:
            raise RuntimeError("IPD2_PROJECT_COUNT")
        record = storage.get_project(projects[0]["id"])
        source = Path(record["dataset_path"])
        if (source.is_symlink() or not source.is_file()
                or not source.resolve().is_relative_to(Path(home) / "datasets")
                or source.stat().st_size != len(RAW) or source.read_bytes() != RAW
                or quality.current_version(projects[0]["id"]) != 0):
            raise RuntimeError("IPD2_SOURCE_PRESERVATION")
        if inference_attempts or denied or any(v != 1 for v in writes.values()):
            raise RuntimeError("IPD2_REQUEST_SCOPE_OR_PROVIDER")
        marker = stage / "backend-settlement.txt"
        with marker.open("x", encoding="ascii") as out:
            out.write("IPD2_FIXTURE_SETTLED source=UNCHANGED version=0 writes=4 inference=0\n")
        print("IPD2_FIXTURE_SETTLED source=UNCHANGED version=0 writes=4 inference=0", flush=True)
    app.router.lifespan_context = lifecycle

    ident = r"[a-f0-9]{32}"
    project = rf"/api/projects/{ident}"
    investigation = rf"/api/investigations/{ident}"
    report = rf"/api/reports/{ident}"
    reads = ("/api/health", "/api/projects", "/api/projects/manage", "/api/ai/settings",
             "/api/projects/deletion-capability", "/api/resource/status")
    read_patterns = (
        project + r"(?:/(?:live-profile|explore/overview|explore/recommended|investigations|quality|quality/history|reports|report-evidence))?",
        project + rf"/report-evidence/{ident}/preview",
        investigation + r"(?:/autonomy)?", report + r"(?:/export/(?:html|pdf))?",
    )
    post_patterns = {
        "import": r"/api/projects", "investigation": project + r"/investigations",
        "start": investigation + r"/autonomy/start", "report": project + r"/reports",
    }
    async def limited(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)
        path, method, query = scope["path"], scope["method"], scope.get("query_string", b"")
        if method == "GET" and path == "/api/ai/local/status" and not query:
            # Explicitly excluded model inventory, not a fabricated healthy status.
            return await JSONResponse({"detail":"Model inventory excluded from IPD-2 fixture"},
                                      status_code=403, headers={"Cache-Control":"no-store"})(scope,receive,send)
        if method == "GET" and (not query or (re.fullmatch(report+r"(?:/export/(?:html|pdf))?",path) and query == b"revision=1")):
            if path in reads or any(re.fullmatch(pattern,path) for pattern in read_patterns):
                return await app(scope,receive,send)
        if method == "POST" and not query:
            for kind, pattern in post_patterns.items():
                if re.fullmatch(pattern,path) and writes[kind] == 0:
                    writes[kind] += 1
                    return await app(scope,receive,send)
        denied.append("OUT_OF_SCOPE")
        return await JSONResponse({"detail":"IPD2 fixture scope refused"},status_code=403)(scope,receive,send)
    return RequestGuard(limited,trust)

def serve():
    # Windows subprocess terminate is not a graceful Uvicorn shutdown.
    # Only the owning supervisor's private stdin can request settlement.
    import threading
    import sys
    import uvicorn
    app = owned_app()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000,
        proxy_headers=False, access_log=False, ws="none", lifespan="on"))
    def control():
        line = sys.stdin.readline()
        server.should_exit = True
        if line.strip() != "IPD2_STOP":
            print("IPD2_CONTROL_EOF_OR_INVALID", flush=True)
    threading.Thread(target=control, daemon=True).start()
    server.run()

if __name__ == "__main__":
    serve()
