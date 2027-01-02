"""Dormant desktop composition root. No application/OS import side effects.

Only the trusted desktop launcher may construct this session. All factories
are internal, not browser callbacks. They must use the exact coordinator and
must not install legacy admission bypasses. Actual app registration remains
separately gated; this module does not open a socket or launch a native model.
"""
from threading import Lock, Thread
from time import monotonic

try:
    from .resource_admission import Coordinator
    from .resource_host import ControlBootstrap, ProtocolFault
except ImportError:
    from resource_admission import Coordinator
    from resource_host import ControlBootstrap, ProtocolFault


class DesktopResourceSession:
    """Own one control thread and coordinator for the entire server lifetime."""
    def __init__(self, bootstrap, read_mode, read_available_bytes, *,
                 build_autonomy, build_app, build_server, demand=None,
                 floor_resolver=None):
        if not isinstance(bootstrap, ControlBootstrap):
            raise TypeError("Trusted control bootstrap required")
        self.coordinator = Coordinator(read_mode, read_available_bytes,
                                       floor_resolver=floor_resolver)
        self._bootstrap = bootstrap
        self._demand = demand
        self._guard = Lock()
        self._used = False
        self._stopping = False
        self._control_ok = False
        self._thread = None
        try:
            self.autonomy = build_autonomy(self.coordinator)
            if self.autonomy.stages.coordinator is not self.coordinator:
                raise ValueError("Autonomy must share the desktop coordinator")
            self.app = build_app(self.coordinator, self.autonomy)
            self.server = build_server(self.app)
        except BaseException:
            self.coordinator.begin_shutdown()
            bootstrap.discard_unstarted()
            raise

    def _ready(self):
        with self._guard:
            return (not self._stopping and self.server.started is True
                    and not self.coordinator.status()["stopping"])

    def _stop(self):
        # Do not hold a lock across shutdown callbacks, DB work or joins.
        self.coordinator.begin_shutdown()
        if self._demand is not None:
            self._demand.stop()
        with self._guard:
            self._stopping = True
        self.server.should_exit = True
        self.autonomy.stop_admission()

    def _control(self):
        try:
            self._bootstrap.run(self.coordinator, self._stop, ready=self._ready,
                                exit_on_shutdown=True, demand=self._demand)
        except BaseException:
            # Fixed failure state; no raw transport or capability logging.
            try:
                self._stop()
            except BaseException:
                pass
        else:
            with self._guard:
                self._control_ok = True

    def run(self, *, join_timeout=5.0):
        if type(join_timeout) not in (int,float) or not 0 <= join_timeout <= 5:
            raise ValueError("Invalid desktop shutdown wait bound")
        with self._guard:
            if self._used:
                raise ProtocolFault("Desktop resource session already used")
            self._used = True
            self._thread = Thread(target=self._control,
                                  name="pilotodin-owned-control", daemon=False)
        try:
            self._thread.start()
        except BaseException:
            # Unknown start acknowledgement; retain exact thread, no discard
            # of a bootstrap that may already be in use and no new session.
            self._stop()
            raise
        server_returned = False
        try:
            if not self.server.should_exit:
                self.server.run()
                server_returned = True
        finally:
            self._stop()
            deadline = monotonic() + join_timeout
            self._thread.join(max(0.0, deadline - monotonic()))
            # The real supervisor's drain retains the exact worker if busy.
            drained = self.autonomy.drain(max(0.0, deadline - monotonic()))
        with self._guard:
            control_ok = self._control_ok
        return (server_returned and self.server.started is True
                and not self._thread.is_alive() and control_ok
                and drained is True and not self.coordinator.status()["active"])

    def control_alive(self):
        return self._thread is not None and self._thread.is_alive()


class _ProductBinding:
    def __init__(self, coordinator, autonomy, insight):
        self.coordinator = coordinator
        self.autonomy = autonomy
        self.insight = insight

    def scope_app(self, app):
        async def dispatch(scope, receive, send):
            if "pilotodin.owned_session" in scope:
                raise RuntimeError("Duplicate desktop session binding")
            owned = dict(scope)
            owned["pilotodin.owned_session"] = self
            await app(owned,receive,send)
        return dispatch


def bind_product_routes(source, coordinator, autonomy_owner, owned_insight, *,
                        upload_endpoint, lifespan):
    """Bind the actual endpoint ASGI apps after route match, inside existing
    auth/workspace middleware, before FastAPI reads request bodies.

    The clone is separate from the legacy server. Exact inventory mismatch
    fails startup before publishing any route. No native adapter default.
    """
    from copy import copy
    from fastapi import FastAPI, HTTPException
    from fastapi.routing import APIRoute
    from fastapi.encoders import jsonable_encoder
    from starlette.responses import JSONResponse
    try:
        from .resource_routes import ROUTES
        from .resource_http import OwnedHTTP, settlement
        from .resource_upload import bounded_upload, UploadRefusal
        from .resource_training import TrainingHTTP
    except ImportError:
        from resource_routes import ROUTES
        from resource_http import OwnedHTTP, settlement
        from resource_upload import bounded_upload, UploadRefusal
        from resource_training import TrainingHTTP
    if (not isinstance(coordinator,Coordinator)
            or autonomy_owner.stages.coordinator is not coordinator
            or not callable(owned_insight)):
        raise ValueError("Owned product requires one shared coordinator and host insight adapter")
    observed = {}
    for route in source.router.routes:
        if not isinstance(route, APIRoute):
            if route.path.startswith("/api/"):
                raise RuntimeError("Unclassified product ASGI route")
            continue
        for method in route.methods:
            key=(method,route.path)
            plan=ROUTES.get(key)
            if key in observed or plan is None or route.endpoint.__name__ != plan.endpoint:
                raise RuntimeError("Product resource route inventory changed")
            observed[key]=route
    if set(observed)!=set(ROUTES) or len(set(map(id,observed.values())))!=len(observed):
        raise RuntimeError("Incomplete product resource route inventory")
    if observed[("POST","/api/projects")].endpoint is not upload_endpoint:
        raise RuntimeError("Upload publication endpoint identity changed")
    binding=_ProductBinding(coordinator,autonomy_owner,owned_insight)
    target=FastAPI(title=source.title,version=source.version,lifespan=lifespan,
                   docs_url=None,redoc_url=None,openapi_url=None,
                   exception_handlers=dict(source.exception_handlers))
    target.state.owned_resource_session=True
    target.user_middleware=list(source.user_middleware)

    async def upload(scope,receive,send):
        from starlette.requests import Request
        witness=settlement(scope)
        try:
            async with bounded_upload(Request(scope,receive=receive)) as file:
                witness.begin()
                try:
                    result=await upload_endpoint(file)
                except HTTPException as exc:
                    if exc.status_code < 500:
                        witness.confirm()
                    response=JSONResponse({"detail":exc.detail},status_code=exc.status_code)
                else:
                    witness.confirm()
                    response=JSONResponse(jsonable_encoder(result),status_code=201)
        except UploadRefusal as exc:
            response=JSONResponse({"detail":str(exc)},status_code=exc.status)
        await response(scope,receive,send)

    def refuse_live_dev_route(key):
        """Fixed non-mutating response in the owned composition, before body parsing."""
        if key == ("GET", "/api/projects/deletion-capability"):
            payload, status = {"available": False}, 200
        elif key == ("POST", "/api/projects/delete"):
            payload, status = {
                "detail": "Permanent deletion is currently available only in isolated Live Dev."
            }, 409
        else:
            raise RuntimeError("Unclassified Live Dev-only resource route")

        async def refused(scope, receive, send):
            await JSONResponse(payload, status_code=status,
                               headers={"Cache-Control": "no-store"})(scope, receive, send)
        return refused

    for original in source.router.routes:
        if not isinstance(original,APIRoute):
            continue
        route=copy(original)
        plan=ROUTES[(next(iter(route.methods)),route.path)]
        if plan.lifetime in ("request","stream"):
            route.app=OwnedHTTP(original.app,coordinator,plan)
        elif plan.lifetime=="training_handoff":
            route.app=TrainingHTTP(original.app,coordinator)
        elif plan.lifetime=="upload":
            class UploadRoute(OwnedHTTP):
                _lifetimes=("upload",)
            route.app=UploadRoute(upload,coordinator,plan)
        elif plan.lifetime in ("autonomy_handoff","staged_inference","control"):
            route.app=binding.scope_app(original.app)
        elif plan.lifetime == "live_dev_only":
            if plan.operation is not None:
                raise RuntimeError("Live Dev-only refusal cannot acquire a resource lane")
            route.app = refuse_live_dev_route((next(iter(route.methods)), route.path))
        elif plan.lifetime not in ("metadata","integrity_status"):
            raise RuntimeError("Unclassified resource lifetime")
        target.router.routes.append(route)
    return target


def compose_owned_desktop(bootstrap, build_server):
    """Actual app/autonomy callbacks for the private demand bridge.

    Not selected by the current launcher. Local inference requires the exact
    host grant; cloud reasoning requires a separately selected provider and consent.
    """
    try:
        from . import main, autonomy, ai_provider, bundled_inference, resource_policy
        from .resource_host import InferenceDemand
        from .resource_autonomy import AutonomyStages, ResourceDeferred, bounded_context_bytes
    except ImportError:
        import main, autonomy, ai_provider, bundled_inference, resource_policy
        from resource_host import InferenceDemand
        from resource_autonomy import AutonomyStages, ResourceDeferred, bounded_context_bytes
    import json
    demand = InferenceDemand()

    def generate(system, prompt, timeout):
        if not ai_provider.offline_inference_enabled():
            raise ResourceDeferred("policy_unavailable")
        def invoke():
            if not ai_provider.offline_inference_enabled():
                raise ResourceDeferred("policy_unavailable")
            return bundled_inference.generate(system,prompt,timeout)
        return demand.run(invoke)

    def planner(payload):
        prompt = payload.decode("utf-8")
        if len(prompt) > bundled_inference.USER_PROMPT_LIMIT:
            raise ResourceDeferred("context_limit")
        text,incomplete,_ = generate(autonomy.SYSTEM_PROMPT,prompt,75)
        if incomplete:
            raise ValueError("Local AI response was incomplete")
        return bounded_context_bytes(json.loads(text))

    def insight(payload):
        value = json.loads(payload)
        fallback = ai_provider.local_rules_result(value["local"])
        cfg = ai_provider._read_config()
        selected = ai_provider._resolve_provider(cfg,value["task"],value["selected_provider"])
        if selected in ai_provider.PROVIDERS:
            if value.get("cloud_intent") is not True:
                fallback["reason"]="Explicit cloud request required; verified deterministic analysis used"
                return fallback
            revision=value.get("consent_revision")
            if not ai_provider.cloud_consent_current(revision):
                fallback["reason"]="Cloud consent changed; verified deterministic analysis used"
                return fallback
            return ai_provider.owned_cloud_insight(
                value["context"],value["task"],value["question"],value["local"],
                value["deep"],value["selected_provider"],value["continuation_text"],
                still_current=lambda: (
                    not session.coordinator.status()["stopping"]
                    and main._insight_context_current(value["project_id"],value["dataset_version"])),
                expected_revision=revision)
        if selected == "local":
            fallback["reason"] = "Deterministic local analysis selected"
            return fallback
        prompt = ai_provider._encode_insight_prompt(value["context"],value["task"],
                    value["question"],value["continuation_text"],
                    limit=bundled_inference.USER_PROMPT_LIMIT)
        if prompt is None:
            fallback["reason"] = "Verified context exceeds local prompt limit"
            return fallback
        # Auto is local-only. Cloud-only without an explicit destination defers.
        if selected!="ollama" and cfg.get("intelligence_mode")=="cloud":
            fallback["reason"]="Select a cloud provider explicitly or choose local intelligence"
            return fallback
        if not cfg.get("local_model_enabled", True):
            fallback["local_status"]="disabled"
            return fallback
        if bundled_inference.status().get("status") == "ready":
            admission = resource_policy.admit_loaded_inference_with_settle()
            if admission.get("decision") == "defer":
                fallback["local_status"] = "resource_limited"
                fallback["reason"] = (
                    "Available RAM remained below the 8 GB safety floor after bounded settling; "
                    "verified deterministic analysis used"
                )
                return fallback
        try:
            text,incomplete,reason = generate(ai_provider.SYSTEM,prompt,cfg["local_timeout_seconds"])
        except ResourceDeferred as exc:
            fallback["local_status"] = str(exc)
            fallback["reason"] = "Local inference deferred; verified deterministic analysis used"
            return fallback
        except Exception:
            fallback["local_status"] = "generation_failed"
            fallback["reason"] = "Local generation failed; verified deterministic analysis used"
            return fallback
        try:
            try:
                from . import ai_orchestrator
            except ImportError:
                import ai_orchestrator
            ai_orchestrator._IDLE_UNLOAD.mark_used()
        except Exception:
            pass
        return {"answer":text,"source":"local_llm","provider":"bundled",
                "model":bundled_inference.MODEL_ALIAS,"fallback":False,"reason":None,
                "attempts":[],"intelligence_mode":cfg["intelligence_mode"],
                "local_status":"ready","incomplete":incomplete,"finish_reason":reason}

    session = DesktopResourceSession(bootstrap,
        lambda:resource_policy.read_policy()["mode"],
        lambda:resource_policy.memory_status()["available_bytes"],
        build_autonomy=lambda c:autonomy.OwnedAutonomy(AutonomyStages(c,planner)),
        build_app=lambda c,a:main.build_owned_app(c,a,insight),
        build_server=build_server,demand=demand,
        floor_resolver=resource_policy.unified_floor_resolver())
    return session


# Ordinary browser Live Dev only. Retain the legacy routes and their existing
# controls; exclude legacy heavy work for the complete owned worker lifetime.
# No native/model adapter, new runtime or client-provided mode is introduced.
class _LiveDevBinding:
    _PASSIVE = frozenset({
        ("GET", "/api/health"),
        ("GET", "/api/projects"),
        ("GET", "/api/projects/{project_id}/investigations"),
        ("GET", "/api/investigations/{investigation_id}"),
        ("GET", "/api/investigations/{investigation_id}/autonomy"),
        ("POST", "/api/investigations/{investigation_id}/autonomy/cancel"),
        ("GET", "/api/resource/status"),
        ("GET", "/api/ai/settings"),
        ("GET", "/api/projects/deletion-capability"),
        ("GET", "/api/projects/{project_id}/master/runs"),
        ("GET", "/api/master/runs/{run_id}"),
        ("POST", "/api/master/runs/{run_id}/cancel"),
    })
    _HANDOFF = frozenset({
        ("POST", "/api/investigations/{investigation_id}/autonomy/start"),
        ("POST", "/api/investigations/{investigation_id}/autonomy/resume"),
    })

    def __init__(self, coordinator, owner, autonomy_module, storage):
        import anyio
        self.coordinator = coordinator
        self.autonomy = owner
        self._module = autonomy_module
        self._storage = storage
        self._lock = anyio.Lock()
        self._legacy = 0
        self._handoff = False
        self._stopping = False

    def _legacy_worker_busy(self):
        # No new legacy handoff can enter during the async admission lock.
        # Never hold the worker lock across database I/O.
        with self._module._LOCK:
            if self._module._ACTIVE:
                return True
        with self._storage.connect() as con:
            return bool(con.execute("SELECT 1 FROM experiments WHERE status IN ('queued','running') LIMIT 1").fetchone()
                        or con.execute("SELECT 1 FROM odin_runs WHERE status IN ('queued','waiting_for_resources','running') LIMIT 1").fetchone())

    def route(self, key, original):
        import anyio
        from starlette.responses import JSONResponse
        from .resource_autonomy import LaunchRefused

        async def refuse(scope, receive, send, message):
            await JSONResponse({"detail": message}, status_code=409,
                               headers={"Cache-Control": "no-store"})(scope, receive, send)

        async def dispatch(scope, receive, send):
            if "pilotodin.owned_session" in scope:
                raise RuntimeError("Duplicate Live Dev ownership")
            if key in self._PASSIVE:
                return await original(scope, receive, send)
            mode = None
            refusal = None
            # Reaping may wait on the SQLite settlement witness. Do not hold
            # the event loop in it or abandon it on client cancellation.
            async with self._lock:
                with anyio.CancelScope(shield=True):
                    if self._stopping or self._handoff:
                        refusal = "Investigation supervisor is busy or stopping"
                    elif not await anyio.to_thread.run_sync(self.autonomy.reap) or self.coordinator.status()["active"]:
                        refusal = "Finish or cancel the deterministic investigation before other work"
                    else:
                        deterministic = False
                        if key in self._HANDOFF:
                            try:
                                deterministic = await anyio.to_thread.run_sync(
                                    lambda: self._module.live_dev_deterministic(
                                        scope["path_params"]["investigation_id"], resume=key[1].endswith("/resume")))
                            except LaunchRefused as exc:
                                refusal = str(exc)
                        if refusal is None:
                            if deterministic:
                                if self._legacy or await anyio.to_thread.run_sync(self._legacy_worker_busy):
                                    refusal = "Finish active workspace work before starting a deterministic investigation"
                                else:
                                    self._handoff = True
                                    mode = "owned"
                            else:
                                self._legacy += 1
                                mode = "legacy"
            if refusal is not None:
                return await refuse(scope, receive, send, refusal)
            # Original full ASGI call includes background work and streaming
            # finalizers. The owner remains active after a 202 until reaped.
            try:
                if mode == "owned":
                    scope = dict(scope)
                    scope["pilotodin.owned_session"] = self
                await original(scope, receive, send)
            finally:
                with anyio.CancelScope(shield=True):
                    async with self._lock:
                        if mode == "owned":
                            self._handoff = False
                        else:
                            self._legacy -= 1

        return dispatch

    async def shutdown(self):
        import anyio
        with anyio.CancelScope(shield=True):
            async with self._lock:
                self._stopping = True
                self.autonomy.stop_admission()
                self.coordinator.begin_shutdown()
                if self._handoff or self._legacy:
                    raise RuntimeError("Live Dev request settlement unknown")
            if (not await anyio.to_thread.run_sync(lambda: self.autonomy.drain(5))
                    or self.coordinator.status()["active"]):
                raise RuntimeError("Live Dev deterministic worker settlement unknown")


def bind_live_dev_routes(source, autonomy_module, storage, resource_policy):
    """One deterministic supervisor per admitted ordinary serving lifetime."""
    from contextlib import asynccontextmanager
    from copy import copy
    from fastapi import FastAPI
    from fastapi.routing import APIRoute
    from .resource_routes import ROUTES
    from .resource_autonomy import AutonomyStages

    def no_model(_):
        raise RuntimeError("Live Dev deterministic supervisor cannot invoke a planner")

    coordinator = Coordinator(lambda: resource_policy.read_policy()["mode"],
                              lambda: resource_policy.memory_status()["available_bytes"])
    owner = autonomy_module.OwnedAutonomy(AutonomyStages(coordinator, no_model), deterministic_only=True)
    binding = _LiveDevBinding(coordinator, owner, autonomy_module, storage)
    original_lifespan = source.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application):
        async with original_lifespan(application):
            try:
                yield
            finally:
                await binding.shutdown()

    target = FastAPI(title=source.title, version=source.version, description=source.description,
                     docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan,
                     exception_handlers=dict(source.exception_handlers))
    target.user_middleware = list(source.user_middleware)
    observed = set()
    for original in source.router.routes:
        if not isinstance(original, APIRoute):
            if original.path.startswith("/api/"):
                raise RuntimeError("Unclassified Live Dev ASGI route")
            target.router.routes.append(original)
            continue
        if len(original.methods) != 1:
            raise RuntimeError("Unexpected Live Dev route methods")
        key = (next(iter(original.methods)), original.path)
        if key in observed or key not in ROUTES or original.endpoint.__name__ != ROUTES[key].endpoint:
            raise RuntimeError("Live Dev route inventory changed")
        observed.add(key)
        route = copy(original)
        route.app = binding.route(key, original.app)
        target.router.routes.append(route)
    if observed != set(ROUTES):
        raise RuntimeError("Incomplete Live Dev route inventory")
    return target
