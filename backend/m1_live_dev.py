"""Explicit M1 synthetic composition, separate from ordinary Live Dev and native serving."""
from contextlib import asynccontextmanager
import hashlib
import json
import re
import os
from pathlib import Path
import sys
import threading

from backend.m1_demo_contract import JourneyGuard, RAW, REPORT, layout, report_receipt

EXECUTION_GRANTED = False


def owned_app():
    if not EXECUTION_GRANTED:
        raise RuntimeError("M1_EXECUTION_NOT_BOUND")
    env = os.environ
    if (os.name != "nt" or env.get("PILOTODIN_M1_SCOPE") != "SYNTHETIC_M1_ONLY"
            or env.get("CI") or env.get("GITHUB_ACTIONS")
            or env.get("PILOTODIN_HOSTED_NATIVE_AUTH") is not None):
        raise RuntimeError("M1_LOCAL_SCOPE")
    from backend.request_auth import RequestGuard, live_dev_trust_from_environ
    from backend.workspace_boundary import (existing_fixture_home, existing_fixture_file,
                                             hold_fresh_fixture_workspace, configure_process_scratch)
    trust = live_dev_trust_from_environ(env)
    run_id = env.get("PILOTODIN_M1_RUN_ID")
    paths = layout(env.get("PILOTODIN_M1_BASE", ""), run_id)
    stage = paths["stage"]
    home = paths["home"]
    marker = paths["attempt"]
    if (env.get("PILOTODIN_M1_STAGE") != str(stage) or env.get("PILOTODIN_HOME") != str(home)
            or existing_fixture_home(str(stage)) != stage or existing_fixture_home(str(home)) != home
            or Path(__file__).resolve().parents[1] != stage / "source"
            or existing_fixture_file(marker).st_size != 32 or marker.read_bytes() != run_id.encode("ascii")):
        raise RuntimeError("M1_EXCLUSIVE_WORKSPACE")
    owned = hold_fresh_fixture_workspace(str(home), home)
    env["PILOTODIN_HOME"] = str(owned)
    configure_process_scratch(owned)
    # Import analytics only after the existing writer lease is established.
    from backend import main, storage, quality, autonomy, ai_provider, bundled_inference, resource_policy, reports
    from backend.resource_admission import Coordinator
    from backend.resource_autonomy import AutonomyStages
    from starlette.responses import JSONResponse

    guard = JourneyGuard()
    inference_attempts = []
    report_reads = set()
    exports = {}

    def forbid(*args, **kwargs):
        inference_attempts.append("UNEXPECTED_PROVIDER")
        raise RuntimeError("M1_MODEL_TRANSPORT_FORBIDDEN")

    autonomy.default_planner = forbid
    ai_provider.respond = forbid
    ai_provider._call_provider = forbid
    ai_provider._call_ollama = forbid
    ai_provider._ollama_request = forbid
    bundled_inference.generate = forbid
    coordinator = Coordinator(lambda: resource_policy.read_policy()["mode"],
                              lambda: resource_policy.memory_status()["available_bytes"])
    owner = autonomy.OwnedAutonomy(AutonomyStages(coordinator, forbid))
    app = main.build_owned_app(coordinator, owner, forbid)
    original = app.router.lifespan_context

    @asynccontextmanager
    async def lifecycle(application):
        async with original(application):
            if storage.list_projects():
                raise RuntimeError("M1_NOT_EMPTY")
            yield
        if not owner.drain(5) or coordinator.status()["active"]:
            raise RuntimeError("M1_WORKER_SETTLEMENT_UNKNOWN")
        coordinator.begin_shutdown()
        projects = storage.list_projects()
        if len(projects) != 1:
            raise RuntimeError("M1_PROJECT_COUNT")
        record = storage.get_project(projects[0]["id"])
        source = Path(record["dataset_path"])
        if (not source.is_absolute() or source.parent != owned / "datasets"
                or existing_fixture_file(source).st_size != len(RAW) or source.read_bytes() != RAW
                or existing_fixture_file(paths["fixture"]).st_size != len(RAW)
                or paths["fixture"].read_bytes() != RAW
                or quality.current_version(projects[0]["id"]) != 0):
            raise RuntimeError("M1_SOURCE_PRESERVATION")
        if inference_attempts or not guard.complete():
            raise RuntimeError("M1_REQUEST_SCOPE_OR_PROVIDER")
        listing = reports.listing(projects[0]["id"])
        if len(listing) != 1 or listing[0]["revision"] != 1:
            raise RuntimeError("M1_REPORT_COUNT_OR_REVISION")
        report = reports.load(listing[0]["id"], 1)
        if report["revisions"] != [1] or report["dataset_versions"] != [0]:
            raise RuntimeError("M1_REPORT_PROVENANCE")
        receipt = {"source_version": 0, "source_unchanged": True, "successful_writes": 4,
                   "inference_attempts": 0, "revision": 1, "report_id": report["id"],
                   "content_sha256": report["content_sha256"],
                   "exports": report_receipt(report["id"], report_reads, exports)}
        with paths["settlement"].open("x", encoding="ascii") as out:
            json.dump(receipt, out, sort_keys=True)
        print("M1_FIXTURE_SETTLED source=UNCHANGED version=0 successful_writes=4 inference=0", flush=True)

    app.router.lifespan_context = lifecycle

    async def limited(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)
        result = guard.decide(scope["method"], scope["path"], scope.get("query_string", b""))
        if result == "allow":
            match = re.fullmatch(REPORT + r"(?:/export/(html|pdf))?", scope["path"])
            status = None
            done = False
            count = 0
            digest = hashlib.sha256()

            async def observe(message):
                nonlocal status, done, count
                if message["type"] == "http.response.start":
                    status = message["status"]
                elif message["type"] == "http.response.body":
                    if match and match.group(1) and status == 200:
                        data = message.get("body", b"")
                        count += len(data)
                        if count > 2 * 1024**2:
                            raise RuntimeError("M1_EXPORT_BOUND")
                        digest.update(data)
                    done = not message.get("more_body", False)
                await send(message)

            await app(scope, receive, observe)
            if scope["method"] == "POST":
                guard.confirm_write(status if done else None)
            elif match and status == 200 and done:
                report_id = scope["path"].split("/")[3]
                if match.group(1):
                    key = (report_id, match.group(1))
                    if key in exports:
                        guard.denied += 1
                    else:
                        exports[key] = {"bytes": count, "sha256": digest.hexdigest()}
                else:
                    report_reads.add(report_id)
            return
        message = "Model inventory excluded from M1" if result == "model-excluded" else "M1 fixture scope refused"
        return await JSONResponse({"detail": message}, status_code=403,
                                  headers={"Cache-Control": "no-store"})(scope, receive, send)

    return RequestGuard(limited, trust)


def serve():
    import uvicorn
    app = owned_app()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000,
        proxy_headers=False, access_log=False, ws="none", lifespan="on"))
    valid = []

    def control():
        valid.append(sys.stdin.readline().strip() == "M1_STOP")
        server.should_exit = True

    threading.Thread(target=control, daemon=True).start()
    server.run()
    if valid != [True] or not Path(os.environ["PILOTODIN_M1_STAGE"], "backend-settlement.txt").is_file():
        raise RuntimeError("M1_BACKEND_STOP_UNVERIFIED")


if __name__ == "__main__":
    serve()
