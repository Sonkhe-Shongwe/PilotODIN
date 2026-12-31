"""PilotODIN local-first FastAPI application."""
from __future__ import annotations

import io
import asyncio
import hashlib
import logging
from contextlib import asynccontextmanager, closing
import json
import math
import traceback
from fastapi.responses import JSONResponse, Response
from pathlib import Path
from typing import Literal

import joblib
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from pydantic import BaseModel, Field, ConfigDict, StrictBool, StrictStr

try:
    from .request_auth import request_authorized
    from .settings_http import SettingsRequestGuard
except ImportError:
    from request_auth import request_authorized
    from settings_http import SettingsRequestGuard

try:
    from . import dataset_publication, model_artifacts, ai_cache, ai_provider, ai_context, ai_context_manager, ai_memory, ai_orchestrator, ai_tools, ai_verifier, engine, storage, project_lifecycle, quality, quality_investigations, analytics, explore_filters, explore_inspector, column_intelligence, saved_analyses, data_exports, export_transfer, quality_approvals, reports, project_delete_impact, project_deletion, resource_policy, semantic_profile, semantic_review, target_opportunities, verified_answers, operations, heavy_lane, master_workflows
except ImportError:
    import dataset_publication, model_artifacts, ai_cache, ai_provider, ai_context, ai_context_manager, ai_memory, ai_orchestrator, ai_tools, ai_verifier, engine, storage, project_lifecycle, quality, quality_investigations, analytics, explore_filters, explore_inspector, column_intelligence, saved_analyses, data_exports, export_transfer, quality_approvals, reports, project_delete_impact, project_deletion, resource_policy, semantic_profile, semantic_review, target_opportunities, verified_answers, operations, heavy_lane, master_workflows

@asynccontextmanager
async def _lifespan(_app:FastAPI):
    """Recover local durable records without automatic provider requests."""
    # FastAPI BackgroundTasks do not survive a backend restart. Explicitly
    # fail orphaned ML records before admitting new work; never auto-retrain.
    project_deletion.recover()
    interrupted=dataset_publication.recover_pending()
    if interrupted:
        logging.warning("Reconciled %s incomplete dataset publication(s)", interrupted)
    model_receipts=storage.recover_model_publications()
    if model_receipts:
        logging.warning("Reconciled %s unfinished model publication receipt(s)",model_receipts)
    export_receipts=storage.recover_export_publications()
    if export_receipts:
        logging.warning("Reconciled %s unfinished export receipt(s)",export_receipts)
    recovered=storage.recover_interrupted_experiments()
    if recovered:
        logging.warning("Marked %s unfinished ML experiment(s) failed after backend restart",recovered)
    recovered_runs=autonomy.recover_interrupted_runs()
    if recovered_runs:
        logging.warning("Marked %s unfinished autonomous investigation(s) interrupted after backend restart",recovered_runs)
    recovered_master=master_workflows.recover_interrupted_runs()
    if recovered_master:
        logging.warning("Marked %s unfinished Master workflow run(s) interrupted after backend restart",recovered_master)
    ai_orchestrator.init()
    yield

app = FastAPI(title="PilotODIN", version="0.8.0",description="Local-first intelligent analytics workspace",lifespan=_lifespan)
app.add_middleware(SettingsRequestGuard)
app.add_middleware(CORSMiddleware,
                   allow_origin_regex=r"(?:http://(?:localhost|127\.0\.0\.1):517[3-9]|https?://tauri\.localhost|tauri://localhost)",
                   allow_credentials=False,allow_methods=["*"],allow_headers=["*"],
                   expose_headers=["Content-Disposition","Content-Length",
                                   "X-PilotODIN-Dataset-Version","X-PilotODIN-Exported-Rows",
                                   "X-PilotODIN-Export-SHA256","X-PilotODIN-Export-Project",
                                   "X-PilotODIN-Export-Operation","X-PilotODIN-Export-MAC"])
MAX_BYTES = 40 * 1024 * 1024


@app.exception_handler(RequestValidationError)
async def _redact_settings_validation(request: Request, exc: RequestValidationError):
    # FastAPI's default validation response includes input values. Never echo
    # a submitted key (including malformed JSON or unknown field names).
    if request.method == "PUT" and request.url.path in (
        "/api/ai/settings", "/api/ai/key", "/api/resource/policy",
    ):
        return JSONResponse({"detail":"Invalid settings request"},status_code=422,
                            headers={"Cache-Control":"no-store"})
    return await request_validation_exception_handler(request, exc)

# Runtime trust is captured by the outer RequestGuard at serving startup.
# No environment-based or header-only authorization is accepted here.


@app.middleware("http")
async def workspace_scratch_guard(request: Request, call_next):
    # Registered inside the desktop authentication guard. Refuse before
    # multipart parsing or endpoint-level third-party temporary file writes.
    try:
        storage.check_scratch()
    except storage.WorkspaceBoundaryError:
        return JSONResponse({"detail": "Workspace scratch unavailable or unsafe"}, status_code=503)
    return await call_next(request)


@app.middleware("http")
async def desktop_session_guard(request: Request, call_next):
    # The immutable outer RequestGuard must admit every HTTP request first.
    # Its identity-only witness cannot be supplied by a request header.
    # Negotiation is handled exclusively by the outer guard, not business routes.
    if not request_authorized(request.scope) or request.method == "OPTIONS":
        return JSONResponse({"detail": "Local API request refused"}, status_code=401,
                            headers={"Cache-Control": "no-store"})
    archived = project_lifecycle.archived_mutation_project(request.method, request.url.path)
    if archived is not None:
        return JSONResponse({"detail": "Project is archived. Restore it in Manage projects before making changes."},status_code=409)
    return await call_next(request)


app.add_middleware(project_deletion.ExclusiveDeletion)


class ExperimentRequest(BaseModel):
    target: str
    task: str
    excluded_features: list[str] = Field(default_factory=list)
    models: list[str] = Field(min_length=1,max_length=5)
    acknowledge_random_split: bool = False
    acknowledge_feature_risks: bool = False
    # v1 supported numeric alternatives; default preserves old experiment behavior.
    numeric_imputation: Literal['median','mean'] = 'median'
    categorical_imputation: Literal['most_frequent','constant'] = 'most_frequent'
    split_strategy: str = 'random'
    split_column: str | None = None
    expected_quality_version: int | None = Field(default=None, ge=0)
    # An explicit cooperative soft timeout. No implicit deadline; sklearn fit
    # and cross_val_score are not forcibly interrupted mid-call.
    max_duration_seconds: int | None = Field(default=None, ge=60, le=14400)

class SelectionRequest(BaseModel):
    model_key: str

class QualityVersionRequest(BaseModel):
    expected_version: int = Field(ge=0)

class QualityDecisionRequest(QualityVersionRequest):
    issue_id: str = Field(min_length=1, max_length=128)
    decision: str

class QualityUndoRequest(QualityVersionRequest):
    action_id: str = Field(min_length=1, max_length=128)

class QualityRestoreRequest(QualityVersionRequest):
    target_version: int = Field(ge=0)

class PredictRequest(BaseModel):
    values: dict[str, str | float | int | bool | None]


def project_or_404(pid):
    p = storage.get_project(pid)
    if p is None: raise HTTPException(status_code=404,detail="Project not found")
    return p


def experiment_or_404(eid):
    exp=storage.get_experiment(eid)
    if exp is None: raise HTTPException(status_code=404,detail="Experiment not found")
    return exp


def df_for(p, expected_version: int | None = None):
    try:
        df, version = quality.current_data(p["id"])
        if expected_version is not None and expected_version != version:
            raise HTTPException(status_code=409, detail=f"Dataset version changed from {expected_version} to {version}. Refresh before training.")
        return df
    except quality.QualityError as e:
        raise HTTPException(status_code=e.status,detail=str(e)) from e
    except (ValueError, OSError) as e:
        raise HTTPException(status_code=422,detail=str(e)) from e


@app.get("/api/health")
def health():
    if ai_provider.network_policy.local_only():
        return {"status":"ok","mode":"application_local_only","cloud_ai":False,"network_mode":"local-only"}
    result={"status":"ok","mode":"local_with_opt_in_cloud","cloud_ai":ai_provider.config_status()["cloud_enabled"]}
    if ai_provider.network_policy.EXPLICIT_MODE:
        result["network_mode"]="standard"
    return result


@app.get("/api/projects")
def projects(): return storage.list_projects()


@app.post("/api/projects",status_code=201)
async def create_project(file: UploadFile = File(...)):
    filename=Path(file.filename or "dataset").name
    ext=Path(filename).suffix.lower()
    if ext not in (".csv",".xlsx"):
        raise HTTPException(status_code=400,detail="Please upload a CSV or XLSX dataset")
    b=await file.read(MAX_BYTES+1)
    await file.close()
    if len(b)>MAX_BYTES:
        raise HTTPException(status_code=413,detail="File exceeds local 40 MB limit")
    if not b: raise HTTPException(status_code=400,detail="Empty file")
    try:
        pid,prof=dataset_publication.publish(filename,ext,b)
    except dataset_publication.UnconfirmedPublication as e:
        raise HTTPException(status_code=500,
                            detail="Import could not be confirmed. Refresh projects and check local logs before retrying.") from e
    except Exception as e:
        raise HTTPException(status_code=422,detail=f"Could not process dataset: {str(e)[:280]}") from e
    return {"id":pid,"name":Path(filename).stem,"profile":prof}



class ProjectLifecycleRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['rename','archive','restore']
    expected_revision: int = Field(ge=0)
    name: str | None = None


@app.get("/api/projects/manage")
def manage_projects():
    return project_lifecycle.listing()


@app.put("/api/projects/{project_id}/lifecycle")
def change_project_lifecycle(project_id: str, body: ProjectLifecycleRequest):
    try:
        return project_lifecycle.change(project_id, body.action, body.expected_revision, body.name)
    except project_lifecycle.ProjectLifecycleError as error:
        raise HTTPException(status_code=error.status,detail=str(error)) from error


@app.get("/api/projects/{project_id}/deletion-impact")
def get_project_deletion_impact(project_id: str, expected_revision: int = Query(ge=0)):
    """Read-only, revision-bound impact review; separate confirmation is required."""
    try:
        return project_delete_impact.impact(project_id, expected_revision)
    except project_lifecycle.ProjectLifecycleError as error:
        raise HTTPException(status_code=error.status,detail=str(error)) from error


class ProjectDeleteSelection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    name: str = Field(min_length=1,max_length=255)
    expected_revision: int = Field(ge=0)
    linked_sqlite_rows: int = Field(ge=1)


class ProjectDeleteRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    confirmation: Literal['DELETE']
    projects: list[ProjectDeleteSelection] = Field(min_length=1,max_length=100)


@app.get("/api/projects/deletion-capability")
def project_deletion_capability():
    return {"available": project_deletion.enabled()}


@app.post("/api/projects/delete")
def delete_projects(body: ProjectDeleteRequest):
    try:
        return project_deletion.delete_selected([item.model_dump() for item in body.projects])
    except project_lifecycle.ProjectLifecycleError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from error
    except (OSError, RuntimeError, ValueError):
        logging.exception("Managed project deletion did not complete normally")
        raise HTTPException(status_code=409, detail="Deletion could not be confirmed. Refresh the catalogue and restart Live Dev if recovery is required.") from None


@app.get("/api/projects/{project_id}")
def get_project(project_id:str):
    p=project_or_404(project_id)
    p.pop("dataset_path",None)
    return {**p, "experiments":storage.recent_experiments(project_id),"ai":ai_provider.LocalRulesProvider().interpret(p["profile"])}


@app.get("/api/projects/{project_id}/preparation")
def prepare(project_id: str, target: str,
            expected_version: int | None = Query(default=None, ge=0)):
    """Return a revision-bound Prepare plan without changing legacy readers."""
    project_or_404(project_id)
    try:
        frame, version = quality.current_data(project_id)
        if expected_version is not None and version != expected_version:
            raise HTTPException(
                status_code=409,
                detail="Working dataset version changed. Refresh Prepare before continuing.",
            )
        result = engine.preparation(frame, target)
        if expected_version is not None:
            _require_p4_review_version_fresh(project_id, version)
        return {"quality_version": version, **result}
    except quality.QualityError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def train_background(eid:str,pid:str,config:dict,*,lane_lease=None):
    # Compare-and-set: never resurrect a job marked terminal or interrupted.
    try:
        if not storage.claim_queued_experiment(eid):
            return
        if lane_lease is not None:
            heavy_lane.mark_running(lane_lease)
        try:
            storage.check_training_interruption(eid)
            source_sha256=storage.model_training_source(eid,pid,config)
            p=storage.get_project(pid)
            df=df_for(p,config["quality_version"])
            if not storage.advance_running_experiment(
                eid,"training_models","Data loaded; cross-validating and fitting the selected model candidates."
            ):
                return  # A recovery/terminal transition superseded this worker.
            result, pipes, x_test, y_test = engine.run_training(
                df,**{k:config[k] for k in ("target","excluded","models","task","split_strategy","split_column")},
                stop_check=lambda: storage.check_training_interruption(eid),
                numeric_imputation=config.get("numeric_imputation", "median"),
                categorical_imputation=config.get("categorical_imputation", "most_frequent"),
            )
            if not storage.advance_running_experiment(
                eid,"saving_artifacts","Model comparisons finished; saving fitted pipelines and held-out evaluation data."
            ):
                return
            model_artifacts.publish(eid,config,source_sha256,result,pipes,(x_test,y_test))
        except storage.TrainingInterrupted as e:
            storage.finish_interrupted_experiment(eid,e.status)
        except Exception as e:
            # A committed experiment cannot be downgraded by a lost acknowledgement.
            storage.finish_running_experiment(eid,"failed",error=f"{type(e).__name__}: {str(e)[:600]}")
    finally:
        if lane_lease is not None:
            heavy_lane.release(lane_lease)


@app.post("/api/projects/{project_id}/experiments",status_code=202)
def new_experiment(project_id:str,body:ExperimentRequest,background_tasks:BackgroundTasks,request:Request=None):
    # Dormant C1 seam: only the trusted server ASGI wrapper supplies an owner.
    # Existing live and direct-call paths are unchanged until unified activation.
    owner = None
    if request is not None:
        try:
            from .resource_training import optional_training_owner
        except ImportError:
            from resource_training import optional_training_owner
        owner = optional_training_owner(request.scope)
    p=project_or_404(project_id)
    if body.split_strategy not in ('random','group','time'):
        raise HTTPException(status_code=422,detail='Choose random, group, or time validation')
    if body.split_strategy=='random' and not body.acknowledge_random_split:
        raise HTTPException(status_code=422,detail="Confirm that a random split is appropriate (no grouped individuals or time-based leakage).")
    if body.split_strategy!='random' and not body.split_column:
        raise HTTPException(status_code=422,detail='A group or date column is required')
    try:
        df, version = quality.current_data(project_id)
        if body.expected_quality_version is not None and body.expected_quality_version != version:
            raise HTTPException(status_code=409, detail=f"Dataset version changed from {body.expected_quality_version} to {version}. Refresh before training.")
        if body.split_column and body.split_column not in df.columns:raise ValueError('Split column not found')
        if body.split_strategy!='random' and body.split_column==body.target:
            raise ValueError('Target cannot also be a split column')
        # Match the worker's effective predictor set before capacity checks.
        # The split key remains available in the original frame for group/time CV.
        fit_excluded=list(dict.fromkeys([*body.excluded_features,
            *([body.split_column] if body.split_strategy!='random' else [])]))
        effective_X, _, _ = engine.validate_config(
            df,body.target,fit_excluded,body.models,body.task,
            categorical_imputation=body.categorical_imputation)
        engine.check_categorical_missing_marker(effective_X, body.categorical_imputation)
        preparation_audit=engine.preparation(df,body.target)
        included_risks=sorted(set(preparation_audit["high_risk_features"])-set(body.excluded_features)
                              -({body.split_column} if body.split_strategy!="random" else set()))
        if included_risks and not body.acknowledge_feature_risks:
            raise ValueError("Review high-risk predictors ("+", ".join(included_risks[:8])+
                             "). Exclude them or explicitly acknowledge potential leakage before training.")
    except quality.QualityError as e:
        raise HTTPException(status_code=e.status,detail=str(e)) from e
    except ValueError as e: raise HTTPException(status_code=422,detail=str(e))
    # Low-memory additionally screens available RAM. Every policy must still
    # reserve the same atomic workstation-wide ML fitting slot, so switching
    # to Adaptive or Performance cannot queue concurrent expensive training.
    # Existing engine model/row/matrix and leakage caps remain independent.
    lane_lease = None
    if owner is None:
        admission = resource_policy.admit_new_work("training")
        if admission["decision"] == "defer":
            raise HTTPException(status_code=503, detail={
                "code": admission["code"], "operation": "training",
                "message": admission["note"],
                "available_gib": admission["available_gib"],
                "required_free_gib": admission["required_free_gib"],
                "retryable": True,
            })
        lane_lease, active_holder = heavy_lane.try_acquire(
            "ml_training", resource_id="pending", project_id=project_id
        )
        if lane_lease is None:
            if active_holder and active_holder.get("kind") == "ml_training":
                raise HTTPException(status_code=503, detail={
                    "code": "ml_training_slot_busy",
                    "operation": "training",
                    "draining": bool(active_holder.get("draining")),
                    "active_operation": active_holder,
                    "message": "Another ML training operation is queued or running. Retry when that training finishes.",
                    "retryable": True,
                })
            raise HTTPException(status_code=503, detail={
                "code": "heavy_lane_busy",
                "operation": "training",
                "draining": bool(active_holder and active_holder.get("draining")),
                "active_operation": active_holder,
                "message": "Another heavy workload is currently using the workstation heavy lane. Retry once it finishes and releases resources.",
                "retryable": True,
            })
    config={"target":body.target,"task":body.task,"excluded":body.excluded_features,"models":body.models,
            "quality_version":version,"split_strategy":body.split_strategy,"split_column":body.split_column,
            "acknowledge_feature_risks":bool(body.acknowledge_feature_risks),
            "numeric_imputation":body.numeric_imputation,
            "categorical_imputation":body.categorical_imputation,
            "reviewed_high_risk_features":included_risks,
            "max_duration_seconds":body.max_duration_seconds}
    if owner is not None:
        # Load the exact storage witnesses before entering the queue transaction.
        try:
            from . import resource_training_store as durable_training
        except ImportError:
            import resource_training_store as durable_training
        owner.publication_started()
    try:
        eid=storage.new_experiment_with_capacity(
            project_id,config,expected_quality_version=version)
    except project_lifecycle.ProjectLifecycleError as exc:
        if lane_lease is not None:
            heavy_lane.release(lane_lease)
        if owner is not None:
            owner.publication_refused()  # Known pre-insert transaction refusal.
        raise HTTPException(status_code=exc.status,detail=str(exc)) from exc
    except storage.TrainingVersionConflict as exc:
        if lane_lease is not None:
            heavy_lane.release(lane_lease)
        if owner is not None:
            owner.publication_refused()  # Known pre-insert transaction refusal.
        raise HTTPException(status_code=409,detail=str(exc)) from exc
    except storage.TrainingSlotBusy as exc:
        if lane_lease is not None:
            heavy_lane.release(lane_lease)
        if owner is not None:
            owner.publication_refused()  # Known pre-insert transaction refusal.
        raise HTTPException(status_code=503,detail={
            "code": "ml_training_slot_busy", "operation": "training",
            "message": str(exc)+" Retry when that training finishes.",
            "retryable": True,
        }) from exc
    except Exception:
        if lane_lease is not None:
            heavy_lane.release(lane_lease)
        raise
    if owner is None:
        if lane_lease is not None:
            heavy_lane.bind_resource_id(lane_lease, eid)
        background_tasks.add_task(train_background,eid,project_id,config,lane_lease=lane_lease)
    else:
        callback = owner.bind(eid, lambda exact_id: train_background(exact_id,project_id,config),
                              durable_training.settle_unstarted,durable_training.terminal)
        background_tasks.add_task(callback)
    return {"id":eid,"status":"queued"}


@app.get("/api/experiments/{experiment_id}")
def get_experiment(experiment_id:str):
    e=experiment_or_404(experiment_id)
    current_version=quality.current_version(e["project_id"])
    return {"dataset_version":e["config"].get("quality_version",0),"current_version":current_version,"is_stale":e["config"].get("quality_version",0)!=current_version,"id":e["id"],"project_id":e["project_id"],"status":e["status"],"config":e["config"],
            "results":e["results"],"error":e["error"],"selected_model":e["selected_model"],"final_results":e["final_results"],
            "progress":e["progress"],"control":e["control"]}


@app.post("/api/experiments/{experiment_id}/cancel")
def cancel_training(experiment_id:str, request:Request):
    _local_request(request)
    experiment_or_404(experiment_id)
    state=storage.request_training_cancel(experiment_id)
    if state is None:
        raise HTTPException(status_code=404,detail="Experiment not found")
    if state=="cancelled":
        heavy_lane.release_if_reserved("ml_training", experiment_id)
    elif state=="cancellation_requested":
        heavy_lane.mark_draining("ml_training", experiment_id)
    # A running request is NOT yet cancelled; it must reach a worker checkpoint.
    return {
        "status":state,
        "settled":state in ("cancelled","already_finished"),
        "message":(
            "Queued experiment cancelled before execution." if state=="cancelled"
            else "Cancellation requested. A running sklearn CV/fit cannot be forcibly stopped; "
                 "the worker will stop at its next safe checkpoint."
            if state=="cancellation_requested"
            else "This experiment already finished and was not modified."
        ),
    }


def verified_model_load(experiment, model_key, *, holdout=False):
    try:
        return model_artifacts.load_verified(experiment,model_key,holdout=holdout)
    except model_artifacts.LoadDeferred as exc:
        raise HTTPException(status_code=503,detail=str(exc)) from exc
    except model_artifacts.LoadRefused as exc:
        raise HTTPException(status_code=409,detail=str(exc)) from exc
    except project_lifecycle.ProjectLifecycleError as exc:
        raise HTTPException(status_code=exc.status,detail=str(exc)) from exc


@app.post("/api/experiments/{experiment_id}/select")
def choose_model(experiment_id:str,body:SelectionRequest):
    e=experiment_or_404(experiment_id)
    if e["status"]!="completed": raise HTTPException(status_code=409,detail="Experiment not ready")
    if e["config"].get("quality_version",0)!=quality_response(quality.current_version,e["project_id"]):
        raise HTTPException(status_code=409,detail="Dataset changed since training. Start a new experiment on the current version.")
    if e["selected_model"]:
        if e["selected_model"]==body.model_key:
            return {"selected_model":e["selected_model"],"final_results":e["final_results"]}
        raise HTTPException(status_code=409,detail="This experiment already has a final selected model. Create a new experiment to compare final outcomes.")
    block_reason=master_workflows.external_selection_blocked_reason(experiment_id)
    if block_reason:
        raise HTTPException(status_code=409,detail=block_reason)
    ready={m["key"] for m in e["results"]["models"] if m["status"]=="ready"}
    if body.model_key not in ready: raise HTTPException(status_code=422,detail="Select a successfully trained model")
    model,(x_test,y_test)=verified_model_load(e,body.model_key,holdout=True)
    predictions=model.predict(x_test)
    prob=None
    if e["results"]["task"]=="classification" and hasattr(model,"predict_proba"):
        if len(model.named_steps["model"].classes_)==2:
            prob=model.predict_proba(x_test)[:,1]
    metrics=engine.model_report(e["results"]["task"],y_test,predictions,prob)
    metrics["sample_count"]=len(y_test)
    metrics["target"]=e["config"]["target"]
    metrics["evaluation_rows"]=[{"actual":engine.native(a),"predicted":engine.native(b)} for a,b in list(zip(y_test,predictions))[:120]]
    metrics["baseline_cv"]=e["results"]["baseline_cv"]
    metrics["cv_score"]=next((m.get("cv_metric") for m in e["results"]["models"] if m["key"]==body.model_key),None)
    # Frozen training-only majority class / median. Final test is consulted
    # only *after* the candidate has been selected via development CV.
    if "baseline_reference" in e["results"]:
        baseline_test=engine.heldout_baseline_metric(e["results"]["task"],y_test,e["results"]["baseline_reference"])
        metric_key="f1_macro" if e["results"]["task"]=="classification" else "mae"
        metrics["baseline_test_metric"]=baseline_test
        metrics["baseline_test_label"]="Macro F1" if e["results"]["task"]=="classification" else "MAE"
        metrics["beats_heldout_baseline"]=bool(
            metrics[metric_key]>baseline_test if e["results"]["task"]=="classification"
            else metrics[metric_key]<baseline_test
        )
        metrics["baseline_test_reference"]="Majority class from development training labels" if e["results"]["task"]=="classification" else "Median of development training labels"
    else:
        metrics["baseline_test_note"]="Legacy experiment: no training-derived baseline was persisted. Not comparable."
    metrics["reliability"]=engine.reliability_report(e["results"],metrics,body.model_key)
    # A bounded post-selection analysis of frozen holdout rows. Failure of an
    # optional diagnostic must not erase a valid selected-model evaluation.
    try:
        metrics["feature_sensitivity"]=engine.bounded_feature_sensitivity(
            model,x_test,y_test,e["results"]["task"])
    except Exception:
        # Optional diagnostic failure is logged locally and must not discard a
        # successful one-time held-out evaluation or reveal private row values.
        logging.getLogger(__name__).exception("Optional feature sensitivity calculation failed")
        metrics["feature_sensitivity"]={
            "status":"unavailable",
            "reason":"Bounded sensitivity could not be calculated for this trained model."
        }
    try:
        saved = storage.select_model(experiment_id,body.model_key,metrics)
    except project_lifecycle.ProjectLifecycleError as exc:
        raise HTTPException(status_code=exc.status,detail=str(exc)) from exc
    except storage.ModelSelectionVersionConflict as exc:
        raise HTTPException(status_code=409,detail=str(exc)) from exc
    if not saved:
        raise HTTPException(status_code=409,detail="Model was already selected")
    return {"selected_model":body.model_key,"final_results":metrics}


@app.post("/api/experiments/{experiment_id}/predict")
def predict(experiment_id:str,body:PredictRequest):
    e=experiment_or_404(experiment_id)
    if not e["selected_model"]: raise HTTPException(status_code=409,detail="Select and evaluate a model first")
    if e["config"].get("quality_version",0)!=quality.current_version(e["project_id"]):
        raise HTTPException(status_code=409,detail="This model was trained on an older dataset version. Retrain before new predictions.")
    pipe=verified_model_load(e,e["selected_model"])
    try:
        result=engine.predict_one(pipe,e["results"]["input_schema"],body.values)
        result["target"]=e["config"]["target"]
        result["task"]=e["config"]["task"]
        result["dataset_version"]=e["config"].get("quality_version",0)
        result["experimental_only"]=True
        result["warning"]="Model predictions are estimates, not guaranteed outcomes or professional advice."
        if e.get("final_results") and e["final_results"].get("reliability",{}).get("level") == "warning":
            result["warning"]="CAUTION: This model failed reliability checks. Do not use this prediction for real decisions. " + result["warning"]
        return result
    except ValueError as ex: raise HTTPException(status_code=422,detail=str(ex))


# v0.2B Increment 1. Independent versioned quality engine: existing ML routes
# still use the uploaded dataset until the approved integration increment.
def quality_response(call, *args, **kwargs):
    try:
        return call(*args, **kwargs)
    except quality.QualityError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/quality")
def get_quality(project_id: str):
    return quality_response(quality.snapshot, project_id)


@app.get("/api/projects/{project_id}/quality/investigate")
def investigate_quality_finding(project_id: str,issue_id: str = Query(min_length=1,max_length=128),
                                expected_version: int = Query(ge=0)):
    """Version-pinned read-only investigation with source-bound issue identity."""
    return quality_response(quality_investigations.inspect,project_id,issue_id,expected_version)


@app.get("/api/projects/{project_id}/quality/preview")
def get_quality_preview(project_id: str, issue_id: str | None = None,
                        offset: int = 0, limit: int = 20, expected_version: int | None = None):
    return quality_response(quality.preview, project_id, issue_id, offset, limit, expected_version)


@app.post("/api/projects/{project_id}/quality/export")
def export_cleaned_dataset(project_id: str, body: data_exports.ExportRequest):
    """The response owns preparation, verified streaming and terminal cleanup."""
    return export_transfer.ExportResponse(project_id, body)


@app.get("/api/projects/{project_id}/quality/history")
def get_quality_history(project_id: str):
    return quality_response(quality.history, project_id)


@app.post("/api/projects/{project_id}/quality/proposals")
def preview_quality_change(project_id:str, body: quality_approvals.ProposalRequest):
    return quality_response(quality_approvals.prepare, project_id, body)


@app.post("/api/projects/{project_id}/quality/commit")
def commit_quality_change(project_id:str, body: quality_approvals.ApprovalCommit):
    return quality_response(quality_approvals.commit, project_id, body)


@app.post("/api/projects/{project_id}/quality/autopilot")
def run_quality_autopilot(project_id: str, body: QualityVersionRequest):
    raise HTTPException(status_code=428,detail='First review /quality/proposals, then approve /quality/commit')


@app.post("/api/projects/{project_id}/quality/decisions")
def decide_quality(project_id: str, body: QualityDecisionRequest):
    if body.decision == 'reject':
        return quality_response(quality.decide, project_id, body.issue_id,
                                body.expected_version, body.decision)
    raise HTTPException(status_code=428,detail='Approval requires a reviewed, version-bound /quality/proposals receipt')


@app.post("/api/projects/{project_id}/quality/undo")
def undo_quality(project_id: str, body: QualityUndoRequest):
    raise HTTPException(status_code=428,detail='Undo requires a reviewed /quality/proposals receipt')


@app.post("/api/projects/{project_id}/quality/restore")
def restore_quality(project_id: str, body: QualityRestoreRequest):
    raise HTTPException(status_code=428,detail='Restore requires a reviewed /quality/proposals receipt')


# Integrated macro workspace: read-only analysis from the currently approved
# working version. Responses are intentionally bounded for browser safety.
@app.get("/api/projects/{project_id}/columns/overview")
def column_investigation_overview(project_id: str):
    """Describe each stored dtype and analytical role in the CURRENT approved version."""
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    try:
        return column_intelligence.overview(frame, version)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _require_p4_review_version_fresh(project_id: str, expected_version: int) -> None:
    """Fail closed if a Quality revision commits during read-only target review.

    Check the authoritative committed SQLite version again AFTER the bounded
    scan. No write lock, new Quality state, data mutation or model fitting.
    This narrows a stale-response window; it does not create an atomic snapshot
    or replace the frontend's version-bound explicit target selection.
    """
    with storage.connect() as con:
        row = con.execute(
            "SELECT current_version FROM quality_state WHERE project_id=?",
            (project_id,),
        ).fetchone()
    if row is None or int(row["current_version"]) != expected_version:
        raise HTTPException(
            status_code=409,
            detail="Working dataset version changed during target review. Refresh and retry.",
        )


@app.get("/api/projects/{project_id}/target-opportunities")
def target_opportunity_overview(
    project_id: str, request: Request, expected_version: int = Query(ge=0)
):
    """Read-only structural screening; never selects a target or trains models."""
    _local_request(request)
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    if version != expected_version:
        raise HTTPException(
            status_code=409,
            detail="Working dataset version changed. Refresh target recommendations before selecting a target.",
        )
    try:
        result = target_opportunities.recommend(
            frame, version, storage.target_contexts(project_id, version)
        )
        _require_p4_review_version_fresh(project_id, version)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/target-opportunities/inspect")
def inspect_manual_target_opportunity(
    project_id: str, request: Request,
    expected_version: int = Query(ge=0),
    column: str = Query(min_length=1, max_length=200),
):
    """Exact project and Quality-version read-only, single-column review."""
    _local_request(request)
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    if version != expected_version:
        raise HTTPException(
            status_code=409,
            detail="Working dataset version changed. Refresh selected target evidence.",
        )
    try:
        details = target_opportunities.inspect_manual_target(
            frame, version, column, storage.target_contexts(project_id, version)
        )
        _require_p4_review_version_fresh(project_id, version)
        return {"project_id": project_id, **details}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class TargetBusinessContextRequest(BaseModel):
    expected_version: int = Field(ge=0)
    target_column: str = Field(min_length=1, max_length=200)
    outcome_definition: str = Field(min_length=10, max_length=600)
    decision_action: str = Field(min_length=10, max_length=600)
    prediction_moment: str = Field(min_length=10, max_length=500)
    label_source: str = Field(min_length=10, max_length=500)


@app.post("/api/projects/{project_id}/target-business-context")
def save_target_business_context(
    project_id: str, request: Request, body: TargetBusinessContextRequest
):
    """Persist only explicitly submitted user descriptions, NOT verified facts."""
    _local_request(request)
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    if version != body.expected_version:
        raise HTTPException(
            status_code=409,
            detail="Working dataset version changed. Review current columns before saving context.",
        )
    if body.target_column not in frame.columns:
        raise HTTPException(status_code=422,detail="Target column is not in the approved dataset version")
    fields = (
        body.outcome_definition, body.decision_action,
        body.prediction_moment, body.label_source,
    )
    if any(not value.strip() or len(value.strip()) < 10 for value in fields):
        raise HTTPException(status_code=422,detail="Each context description must contain at least 10 non-space characters")
    if not body.target_column.strip():
        raise HTTPException(status_code=422,detail="Target column cannot be blank")
    try:
        return storage.save_target_context(
            project_id, version, body.target_column, *(value.strip() for value in fields)
        )
    except storage.TargetContextConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except project_lifecycle.ProjectLifecycleError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


class SemanticFieldDescription(BaseModel):
    column: str = Field(min_length=1, max_length=256)
    meaning: str = Field(min_length=10, max_length=300)


class SemanticBusinessContextRequest(BaseModel):
    expected_version: int = Field(ge=0)
    domain_description: str = Field(default="", max_length=300)
    record_grain_description: str = Field(default="", max_length=300)
    field_definitions: list[SemanticFieldDescription] = Field(default_factory=list, max_length=8)


@app.post("/api/projects/{project_id}/semantic-business-context")
def save_semantic_business_context(
    project_id: str, request: Request, body: SemanticBusinessContextRequest
):
    """Explicitly save user descriptions only, never verified business facts."""
    _local_request(request)
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    if version != body.expected_version:
        raise HTTPException(status_code=409,
            detail="Working dataset version changed. Refresh before saving business context.")
    if not frame.columns.is_unique:
        raise HTTPException(status_code=422, detail="Expected distinct dataset column names")
    domain = body.domain_description.strip()
    grain = body.record_grain_description.strip()
    if (domain and len(domain) < 10) or (grain and len(grain) < 10):
        raise HTTPException(status_code=422, detail="Descriptions must contain at least 10 characters")
    definitions = []
    seen = set()
    for item in body.field_definitions:
        col, meaning = item.column.strip(), item.meaning.strip()
        if col not in frame.columns or col in seen or len(meaning) < 10:
            raise HTTPException(status_code=422, detail="Unknown, repeated or invalid field definition")
        seen.add(col)
        definitions.append({"column": col, "meaning": meaning})
    if not (domain or grain or definitions):
        raise HTTPException(status_code=422, detail="Enter at least one business description")
    return storage.save_semantic_context(project_id, version, domain, grain, definitions)


@app.get("/api/projects/{project_id}/semantics")
def semantic_overview(
    project_id: str, request: Request, expected_version: int = Query(ge=0)
):
    """Read-only semantic hypotheses for a caller-pinned approved working version."""
    # CORS alone does not reject an external-origin API request. Reuse the
    # existing local-origin/host guard before reading project metadata.
    _local_request(request)
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    if version != expected_version:
        raise HTTPException(
            status_code=409,
            detail="Working dataset changed. Refresh the data dictionary before reviewing semantics."
        )
    try:
        result = semantic_profile.overview(frame, version)
        result["user_context"] = storage.semantic_context(project_id, version)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class HumanSemanticReviewRequest(BaseModel):
    expected_version: int = Field(ge=0)
    column: str = Field(min_length=1,max_length=256)
    role: str = Field(min_length=1,max_length=96)
    hypothesis_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["acceptable","needs_correction","cannot_assess"]
    explanation: str = Field(default="",max_length=300)
    expected_revision: int = Field(ge=0)


def _current_human_review_candidates(project_id: str, expected_version: int):
    project_or_404(project_id)
    frame, version=quality.current_data(project_id)
    if version != expected_version:
        raise HTTPException(status_code=409,
            detail="Working dataset changed. Refresh Your data before reviewing interpretations.")
    if not frame.columns.is_unique:
        raise HTTPException(status_code=422, detail="Expected distinct dataset column names")
    return semantic_review.candidates(frame, version)


@app.get("/api/projects/{project_id}/semantic-reviews")
def list_human_semantic_reviews(
    project_id: str, request: Request, expected_version: int = Query(ge=0)
):
    """Only current, explicitly human-reviewable unverified field hypotheses."""
    _local_request(request)
    candidates=_current_human_review_candidates(project_id,expected_version)
    reviews=storage.human_reviews(project_id,expected_version)
    result=[]
    for item in candidates:
        record=reviews.get((item["column"],item["role"]))
        exact=record is not None and record["hypothesis_hash"] == item["hypothesis_hash"]
        result.append({
            **item,
            "revision":0 if record is None else record["revision"],
            "reassessment_required":record is not None and not exact,
            "review":({
                "decision":record["decision"],"explanation":record["explanation"],
                "revision":record["revision"],"updated_at":record["updated_at"],
                "review_state":"owner_attestation_not_independently_verified",
            } if exact else None),
        })
    return {"version":expected_version,"candidates":result,
            "note":"Human review is an owner assessment, not independently verified truth."}


@app.post("/api/projects/{project_id}/semantic-reviews")
def save_human_semantic_review(
    project_id: str, request: Request, body: HumanSemanticReviewRequest
):
    """One explicitly chosen owner review; no automatic approvals or ML reuse."""
    _local_request(request)
    candidates=_current_human_review_candidates(project_id,body.expected_version)
    column=body.column
    role=body.role
    matched=semantic_review.selected_candidate(
        candidates,column,role,body.hypothesis_hash
    )
    if matched is None:
        raise HTTPException(status_code=422,
            detail="Field hypothesis changed or is unavailable. Refresh before reviewing.")
    explanation=body.explanation.strip()
    if body.decision == "needs_correction" and len(explanation) < 10:
        raise HTTPException(status_code=422,
            detail="Explain the needed correction in at least 10 characters.")
    try:
        return storage.save_human_review(
            project_id,body.expected_version,column,role,body.hypothesis_hash,
            body.decision,explanation,body.expected_revision,
        )
    except storage.HumanReviewConflict as exc:
        raise HTTPException(status_code=409,detail=str(exc)) from exc
    except project_lifecycle.ProjectLifecycleError as exc:
        raise HTTPException(status_code=exc.status,detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/columns/detail")
def column_investigation_detail(
    project_id: str, name: str = Query(min_length=1, max_length=256),
    expected_version: int = Query(ge=0)
):
    """Bounded on-demand examination; never silently cross a quality-version change."""
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    if version != expected_version:
        raise HTTPException(status_code=409, detail="Working dataset changed. Refresh Your data before inspecting a column.")
    try:
        return column_intelligence.detail(frame, version, name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/explore/bootstrap")
def explore_bootstrap(project_id: str, expected_version: int = Query(ge=0)):
    """Build all initial Explore summaries from one verified working snapshot."""
    project_or_404(project_id)
    frame, version = quality_response(quality.current_data, project_id)
    if version != expected_version:
        raise HTTPException(status_code=409, detail="Working dataset version changed. Refresh the project before opening Explore.")
    return {"project_id": project_id, "version": version,
            "overview": analytics.describe(frame, version),
            "insights": analytics.insights(frame, version),
            "recommended": analytics.recommended_charts(frame, version),
            "filter_catalog": explore_filters.catalog(frame, version)}


@app.get("/api/projects/{project_id}/explore/overview")
def explore_overview(project_id: str):
    project_or_404(project_id)
    return analytics.describe(*quality.current_data(project_id))


@app.get("/api/projects/{project_id}/explore/chart")
def explore_chart(project_id: str, x: str, y: str | None = None,
                  kind: str = 'auto', aggregation: str = 'mean', bins: int = Query(16, ge=4, le=40)):
    project_or_404(project_id)
    try:
        df, version = quality.current_data(project_id)
        return analytics.chart(df,version,x,y,kind,aggregation,bins)
    except ValueError as e:
        raise HTTPException(status_code=422,detail=str(e)) from e


@app.get("/api/projects/{project_id}/explore/correlation")
def explore_correlation(project_id: str, method: str = "pearson"):
    project_or_404(project_id)
    try:
        df, version=quality.current_data(project_id)
        return analytics.correlation(df,version,method)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


class ExploreFilterClause(BaseModel):
    column: str = Field(min_length=1, max_length=256)
    op: str
    value: str | None = Field(default=None, max_length=256)
    min: float | None = None
    max: float | None = None


class ExploreWorkbenchRequest(BaseModel):
    expected_version: int = Field(ge=0)
    filters: list[ExploreFilterClause] = Field(default_factory=list, max_length=4)
    x: str = Field(min_length=1, max_length=256)
    y: str | None = Field(default=None, max_length=256)
    kind: str = "auto"
    aggregation: str = "mean"
    bins: int = Field(default=16, ge=4, le=40)
    correlation_method: str = "pearson"
    color_by: str | None = Field(default=None,max_length=256)


@app.get("/api/projects/{project_id}/explore/filter-options")
def explore_filter_options(project_id: str):
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    return explore_filters.catalog(frame, version)


@app.post("/api/projects/{project_id}/explore/workbench")
def explore_workbench(project_id: str, body: ExploreWorkbenchRequest):
    """Calculate linked plots and counts on one immutable-version read snapshot."""
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    if version != body.expected_version:
        raise HTTPException(status_code=409, detail="Working dataset version changed. Refresh Explore and review filters.")
    try:
        subset = explore_filters.apply(frame, [item.model_dump() for item in body.filters])
        summary = analytics.describe(subset, version)
        graph = None
        chart_message = ""
        if len(subset):
            try:
                graph = analytics.chart(subset, version, body.x, body.y, body.kind,
                                        body.aggregation, body.bins, body.color_by)
            except ValueError as exc:
                # An otherwise valid selection may have no eligible numeric values.
                if "requires numeric" not in str(exc).lower() and not any(
                    text in str(exc).lower() for text in ("no numeric", "needs numeric",
                      "must be numeric", "numeric values", "two numeric columns",
                      "no chartable", "requires two", "empty")
                ):
                    raise
                chart_message = str(exc)
        else:
            chart_message = "No rows match these filters. Adjust or clear them."
        matrix = analytics.correlation(subset, version, body.correlation_method)
        return {"version": version, "total_rows": int(len(frame)),
                "filtered_rows": int(len(subset)), "filter_count": len(body.filters),
                "overview": summary, "chart": graph, "chart_message": chart_message,
                "correlation": matrix,
                "note": "All displayed results use the same approved dataset version and active filters."}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc



class ExploreInspectSelection(BaseModel):
    kind: str
    label: str | None = Field(default=None, max_length=2048)
    bin_index: int | None = Field(default=None, ge=0)
    row_ref: int | None = Field(default=None, ge=0)
    value: float | None = Field(default=None, allow_inf_nan=False)


class ExploreInspectRequest(ExploreWorkbenchRequest):
    selection: ExploreInspectSelection
    offset: int = Field(default=0, ge=0, le=1_000_000)
    limit: int = Field(default=12, ge=1, le=25)


@app.post("/api/projects/{project_id}/explore/inspect")
def explore_inspect(project_id: str, body: ExploreInspectRequest):
    """Inspect only a visible chart selection under the same filters and version."""
    project_or_404(project_id)
    frame, version = quality.current_data(project_id)
    if version != body.expected_version:
        raise HTTPException(status_code=409, detail="Working dataset changed. Refresh Explore before inspecting records.")
    try:
        subset = explore_filters.apply(frame, [item.model_dump() for item in body.filters])
        response = explore_inspector.inspect(
            subset, version, x=body.x, y=body.y, kind=body.kind,
            aggregation=body.aggregation, bins=body.bins,
            selection=body.selection.model_dump(exclude_none=True),
            offset=body.offset, limit=body.limit
        )
        return {**response, "total_filtered_rows": int(len(subset))}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class SaveExploreAnalysisRequest(ExploreWorkbenchRequest):
    title: str = Field(min_length=4, max_length=120)


def _saved_analysis_call(fn):
    try:
        return fn()
    except saved_analyses.SavedAnalysisError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/projects/{project_id}/explore/saved")
def list_saved_explore_analyses(project_id: str):
    project_or_404(project_id)
    return _saved_analysis_call(lambda: saved_analyses.listing(project_id))


@app.get("/api/projects/{project_id}/explore/saved/{snapshot_id}")
def read_saved_explore_analysis(project_id: str, snapshot_id: str):
    project_or_404(project_id)
    return _saved_analysis_call(lambda: saved_analyses.load(project_id, snapshot_id))


@app.post("/api/projects/{project_id}/explore/saved", status_code=201)
def save_explore_analysis(project_id: str, body: SaveExploreAnalysisRequest):
    project_or_404(project_id)
    return _saved_analysis_call(lambda: saved_analyses.save(
        project_id, title=body.title, expected_version=body.expected_version,
        x=body.x, y=body.y, kind=body.kind, aggregation=body.aggregation,
        bins=body.bins, correlation_method=body.correlation_method,
        color_by=body.color_by, filters=[item.model_dump(exclude_none=True) for item in body.filters]
    ))


@app.get("/api/projects/{project_id}/explore/insights")
def explore_insights(project_id: str):
    project_or_404(project_id)
    return analytics.insights(*quality.current_data(project_id))


@app.get("/api/projects/{project_id}/features")
def feature_recommendations(project_id: str, target: str,
                            expected_version: int | None = Query(default=None, ge=0)):
    """Reject stale advice when the displayed Quality revision differs."""
    project_or_404(project_id)
    try:
        frame, version = quality.current_data(project_id)
        if expected_version is not None and version != expected_version:
            raise HTTPException(
                status_code=409,
                detail="Working dataset version changed. Refresh feature advice.",
            )
        result = analytics.recommend_features(frame, target, version)
        if expected_version is not None:
            _require_p4_review_version_fresh(project_id, version)
        return result
    except quality.QualityError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class AskRequest(BaseModel):
    question: str = Field(min_length=1,max_length=350)


@app.post("/api/projects/{project_id}/assistant")
def ask_assistant(project_id: str, body: AskRequest):
    project_or_404(project_id)
    try:
        df,version=quality.current_data(project_id)
        return analytics.answer(df,version,body.question)
    except ValueError as e:
        raise HTTPException(status_code=422,detail=str(e)) from e


# v0.4: opt-in multi-provider intelligence. Keys never returned by API.
# These routes are exclusively for the localhost user interface.
class AISettingsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    cloud_enabled: bool = False
    share_aggregates: bool = False
    auto_insights: bool = False
    provider_order: list[str] = Field(default_factory=lambda: list(ai_provider.PROVIDERS))
    timeout_seconds: int = Field(default=20, ge=3, le=45)
    preferred_provider: str = 'auto'
    workspace_preferences: dict[str,str] = Field(default_factory=dict)
    intelligence_mode: str = 'hybrid'
    local_model: str = 'qwen3:1.7b'
    local_model_enabled: bool = True
    local_timeout_seconds: int = Field(default=60,ge=5,le=180)

class AIKeyRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    provider: str
    key: str | None = Field(default=None, max_length=512)
    remove: bool = False

class LocalAnalysisFollowUp(BaseModel):
    model_config = ConfigDict(extra='forbid')
    project_id: str = Field(max_length=128)
    dataset_version: int = Field(ge=0)
    question: str = Field(min_length=1, max_length=900)


class AIInsightRequest(BaseModel):
    context: str = 'assistant'
    question: str = Field(default='', max_length=900)
    target: str | None = Field(default=None, max_length=200)
    experiment_id: str | None = Field(default=None, max_length=128)
    prediction: dict | None = None
    deep: bool = False
    selected_provider: str | None = None
    cloud_intent: StrictBool = False
    cloud_consent_witness: StrictStr | None = Field(default=None, max_length=80)
    expected_dataset_version: int | None = Field(default=None, ge=0, strict=True)
    continuation_text: str | None = Field(default=None, max_length=16000)
    local_follow_up: LocalAnalysisFollowUp | None = None


class AIConnectionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    cloud_intent: StrictBool = False
    cloud_consent_witness: StrictStr | None = Field(default=None, max_length=80)


def _local_request(request:Request):
    # Keep defense in depth for settings, resource and other local controls.
    # Only the authenticated ASGI scope is authoritative, never Host or Origin alone.
    if not request_authorized(getattr(request, "scope", {})):
        raise HTTPException(status_code=401, detail="Local API request refused",
                            headers={"Cache-Control": "no-store"})


class ResourcePolicyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mode: Literal["adaptive", "low_memory", "performance"]


@app.get('/api/resource/status')
def resource_status(request: Request):
    # Protect preference metadata with the same local-only trust boundary
    # as the existing settings controls, including session-auth desktop.
    _local_request(request)
    owned = request.scope.get('pilotodin.owned_session')
    status = resource_policy.status()
    status["heavy_lane"] = operations.heavy_lane_status()
    if owned is not None:
        status["workload"] = owned.coordinator.status()
    return status


@app.get('/api/resource/preflight')
def resource_preflight(request: Request,
                       operation: Literal["training", "local_inference"] = "local_inference",
                       insight_context: str | None = None,
                       selected_provider: str | None = None,
                       investigation_autonomy: bool = False):
    _local_request(request)
    if operation == 'local_inference' and insight_context is not None:
        skip = ai_provider.insight_bundled_launch_skip(insight_context, selected_provider)
        if skip:
            return {'decision': 'skip', 'code': skip}
    if operation == 'local_inference' and investigation_autonomy and not ai_provider.offline_inference_enabled():
        return {'decision': 'skip', 'code': 'local_model_disabled'}
    # Read-only status. The decision is re-checked server-side before new
    # training/model generation; a client report is never authorization.
    admission = resource_policy.admit_new_work(operation)
    if admission["decision"] == "allow":
        lane = operations.heavy_lane_status()
        if operation == "training" and lane["busy"]:
            admission = {
                **admission,
                "decision": "defer",
                "code": "heavy_lane_busy",
                "draining": lane["draining"],
                "active_operation": lane["active_operation"],
                "note": "Another heavy workload is currently active on the workstation heavy lane; retry once it finishes.",
            }
        elif operation == "local_inference" and lane["busy"]:
            admission = {
                **admission,
                "decision": "defer",
                "code": "heavy_lane_busy",
                "draining": lane["draining"],
                "active_operation": lane["active_operation"],
                "note": "Another heavy workload is currently active on the workstation heavy lane; verified deterministic analysis remains available.",
            }
    if operation == 'local_inference' and insight_context == 'assistant' and selected_provider == 'ollama':
        resource_policy.record_r03_event('desktop_preflight', **admission)
    return admission


@app.put('/api/resource/policy')
def update_resource_policy(body: ResourcePolicyRequest, request: Request):
    _local_request(request)
    try:
        resource_policy.save_policy(body.mode)
    except resource_policy.settings_storage.SettingsWriteError as exc:
        # An acknowledged replace may have occurred before readback failed.
        # Do not promise rollback or invite an automatic retry.
        if exc.code == "settings_commit_uncertain":
            message = "Resource settings save outcome is uncertain. Refresh status before any further save."
        elif exc.code == "settings_not_committed_stage_retained":
            message = "Resource settings were not committed. A temporary file requires recovery."
        else:
            message = "Resource settings were not committed."
        raise HTTPException(status_code=503, detail={"code": exc.code, "message": message}) from None
    except OSError:
        raise HTTPException(status_code=503, detail={
            "code": "settings_unavailable",
            "message": "Resource settings unavailable or unsafe. Existing preferences require review."
        }) from None
    return resource_policy.status()


@app.get('/api/ai/settings')
def ai_settings(request:Request,response:Response):
    _local_request(request)
    response.headers["Cache-Control"]="no-store"
    return ai_provider.config_status()


def _settings_mutation_error(exc):
    code=exc.code if isinstance(exc,ai_provider.settings_storage.SettingsWriteError) else "settings_unavailable"
    message={
        "settings_commit_uncertain":"Save outcome uncertain. Cloud is inhibited for this session. Review status before further changes.",
        "settings_not_committed":"Settings were not committed. Cloud is inhibited for this session.",
        "settings_not_committed_stage_retained":"Settings were not committed. Temporary file requires recovery. Cloud is inhibited for this session.",
        "settings_unavailable":"Settings or credential storage unavailable or unsafe. Review existing settings."
    }.get(code,"Settings unavailable")
    return HTTPException(status_code=503,detail={"code":code,"message":message},
                         headers={"Cache-Control":"no-store"})


@app.put('/api/ai/settings')
def save_ai_settings(body:AISettingsRequest,request:Request):
    _local_request(request)
    if ai_provider.network_policy.local_only():
        raise HTTPException(status_code=403,detail=ai_provider.network_policy.LOCAL_ONLY_REASON,
                            headers={"Cache-Control":"no-store"})
    try:return ai_provider.update_settings(**body.model_dump())
    except ValueError:raise HTTPException(status_code=422,detail='Invalid AI settings') from None
    except OSError as exc:raise _settings_mutation_error(exc) from None


@app.put('/api/ai/key')
def save_ai_key(body:AIKeyRequest,request:Request):
    _local_request(request)
    if ai_provider.network_policy.local_only():
        raise HTTPException(status_code=403,detail=ai_provider.network_policy.LOCAL_ONLY_REASON,
                            headers={"Cache-Control":"no-store"})
    try:return ai_provider.set_key(body.provider,body.key,body.remove)
    except ValueError:raise HTTPException(status_code=422,detail='Invalid credential operation') from None
    except OSError as exc:raise _settings_mutation_error(exc) from None


def _insight_context_current(project_id, version):
    # current_version rejects archived/deleted projects; uncertain reads fail closed.
    try:
        return quality.current_version(project_id)==version
    except Exception:
        return False


def _require_reviewed_cloud_version(project_id, body, snapshot_version=None):
    """Fence explicit named cloud requests to the reviewed working version.

    Legacy no-witness callers retain compatibility; a supplied version is
    always enforced for explicit named cloud. Never use client data as the
    authoritative snapshot. Call within the existing DATA boundary.
    """
    expected = body.expected_dataset_version
    if (body.cloud_intent is not True or body.selected_provider not in ai_provider.PROVIDERS
            or expected is None):
        return
    if ((snapshot_version is not None and snapshot_version != expected)
            or not _insight_context_current(project_id, expected)):
        raise HTTPException(status_code=409, detail='Dataset version changed; review and confirm a new cloud request',
                            headers={"Cache-Control":"no-store"})


def _require_local_insight_version(project_id, body, snapshot_version=None):
    """Bind an explicitly versioned local request to the observed snapshot.

    Existing unversioned callers retain their compatibility. Explicit named
    cloud requests retain their independent consent and version fence.
    """
    expected = body.expected_dataset_version
    if expected is None or (body.cloud_intent is True and body.selected_provider in ai_provider.PROVIDERS):
        return
    if ((snapshot_version is not None and snapshot_version != expected)
            or not _insight_context_current(project_id, expected)):
        raise HTTPException(status_code=409, detail='Dataset version changed; refresh the workspace before requesting analysis',
                            headers={"Cache-Control":"no-store"})


@app.post('/api/projects/{project_id}/ai/insight')
def ai_insight(project_id:str,body:AIInsightRequest,request:Request):
    _local_request(request)
    if ai_provider.network_policy.local_only() and body.selected_provider in ai_provider.PROVIDERS:
        raise HTTPException(status_code=403,detail=ai_provider.network_policy.LOCAL_ONLY_REASON,
                            headers={"Cache-Control":"no-store"})
    # Bind observed saved consent before either composition prepares project
    # data. Compare under the settings lock; never accept a client revision as
    # authoritative. Older explicit API clients may omit the witness.
    consent_revision=None
    if body.cloud_intent is True and body.selected_provider in ai_provider.PROVIDERS:
        consent_revision=ai_provider.resolve_cloud_consent_revision(body.cloud_consent_witness)
        if consent_revision is None:
            raise HTTPException(status_code=409,detail='Cloud permission changed; review saved settings and confirm a new request',
                                headers={"Cache-Control":"no-store"})
        if body.cloud_consent_witness is not None and body.expected_dataset_version is None:
            raise HTTPException(status_code=422,detail='Reviewed dataset version required for witnessed cloud request',
                                headers={"Cache-Control":"no-store"})
    owned = request.scope.get('pilotodin.owned_session')
    if owned is not None:
        return _owned_ai_insight(project_id, body, owned, consent_revision)
    project_or_404(project_id)
    if body.context not in ai_context.TASKS:
        raise HTTPException(status_code=422,detail='Unsupported workspace context')
    try:
        question=body.question.strip() or ai_context.TASKS[body.context]
        _require_local_insight_version(project_id, body)
        if body.context == 'assistant' and body.selected_provider == 'local':
            df,version=quality.current_data(project_id)
            _require_local_insight_version(project_id, body, version)
            result = ai_orchestrator.run_insight(
                project_id=project_id,
                task=body.context,
                question=question,
                working_data=(df, version, []),
                selected_provider='local',
                continuation_text=body.continuation_text,
                local_follow_up=body.local_follow_up.model_dump() if body.local_follow_up else None,
                still_current=lambda:_insight_context_current(project_id,version),
            )
            _require_local_insight_version(project_id, body, version)
            return result
        _require_reviewed_cloud_version(project_id, body)
        working_data = quality.current_data_with_findings(project_id)
        df, version, _ = working_data
        _require_reviewed_cloud_version(project_id, body, version)
        _require_local_insight_version(project_id, body, version)
        result = ai_orchestrator.run_insight(
            project_id=project_id,
            task=body.context,
            question=question,
            working_data=working_data,
            target=body.target,
            experiment_id=body.experiment_id,
            prediction=body.prediction,
            deep=body.deep,
            selected_provider=body.selected_provider,
            continuation_text=body.continuation_text,
            cloud_intent=body.cloud_intent,
            consent_revision=consent_revision,
            still_current=lambda:_insight_context_current(project_id,version),
        )
        if result.get('source')=='cloud_llm' and (
                not _insight_context_current(project_id,version)
                or not ai_provider.cloud_consent_current(consent_revision)):
            raise HTTPException(status_code=409,detail='Insight became stale; request a new result')
        _require_local_insight_version(project_id, body, version)
        return result
    except (ValueError,quality.QualityError,ai_context_manager.ContextBudgetExceeded,ai_context_manager.RawRowLeakError) as e:
        raise HTTPException(status_code=422,detail=str(e)) from e


@app.get('/api/ai/local/status')
def local_ai_status(request:Request):
    _local_request(request)
    return ai_provider.test_local_connection()


@app.post('/api/ai/verify-connected')
def verify_ai_providers(request:Request):
    """Passive cached status, never an external request."""
    _local_request(request)
    return ai_provider.owned_provider_status()


@app.post('/api/ai/test/{provider}')
def test_ai_provider(provider:str,request:Request,body:AIConnectionRequest|None=None):
    _local_request(request)
    if provider not in ai_provider.PROVIDERS:
        raise HTTPException(status_code=422,detail='Unknown AI provider')
    if ai_provider.network_policy.local_only():
        return {'provider':provider,'status':'policy_blocked','reason':ai_provider.network_policy.LOCAL_ONLY_REASON}
    if body is None or body.cloud_intent is not True:
        return {'provider':provider,'status':'explicit_intent_required'}
    revision=ai_provider.resolve_cloud_consent_revision(body.cloud_consent_witness)
    if revision is None:
        raise HTTPException(status_code=409,detail='Cloud permission changed; review saved settings and confirm a new request',
                            headers={"Cache-Control":"no-store"})
    return ai_provider.owned_test_connection(provider,expected_revision=revision)

@app.get('/api/projects/{project_id}/live-profile')
def live_profile(project_id:str):
    """Profile the CURRENT approved working version, not stale upload metadata."""
    p=project_or_404(project_id)
    # Preserve the original source and versioned approvals on a broken path.
    # QualityError carries a safe 409 message rather than an unhandled 500.
    df,version=quality_response(quality.current_data,project_id)
    return {'version':version,'profile':engine.profile(df,p['filename'])}

# Persistent investigation objects are a v1 design spike, separate from the
# older, narrow /investigate helper. Endpoints below are read-only against data.
try:
    from . import investigations
except ImportError:
    import investigations

class NewCanvasInvestigationRequest(BaseModel):
    objective: str = Field(min_length=8, max_length=400)

class CanvasToolRunRequest(BaseModel):
    operation: str
    params: dict = Field(default_factory=dict)
    expected_version: int = Field(ge=0)

@app.get('/api/projects/{project_id}/investigations')
def list_canvas_investigations(project_id: str):
    project_or_404(project_id)
    return investigations.listing(project_id)

@app.post('/api/projects/{project_id}/investigations',status_code=201)
def create_canvas_investigation(project_id: str,body:NewCanvasInvestigationRequest):
    project_or_404(project_id)
    objective = body.objective.strip()
    if len(objective) < 8:
        raise HTTPException(status_code=422,detail='Provide a meaningful investigation objective')
    try:
        return investigations.create(project_id,objective)
    except project_lifecycle.ProjectLifecycleError as exc:
        raise HTTPException(status_code=exc.status,detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409,detail=str(exc)) from exc

@app.get('/api/investigations/{investigation_id}')
def get_canvas_investigation(investigation_id: str):
    result=investigations.load(investigation_id)
    if not result:raise HTTPException(status_code=404,detail='Investigation not found')
    return result

@app.post('/api/investigations/{investigation_id}/runs')
def run_canvas_tool(investigation_id: str,body:CanvasToolRunRequest):
    try:
        return investigations.run(investigation_id,body.operation,body.params,body.expected_version)
    except ai_tools.GovernedToolError as e:
        raise HTTPException(status_code=e.status,detail=str(e)) from e
    except KeyError as e:
        raise HTTPException(status_code=404,detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=409,detail=str(e)) from e
    except project_lifecycle.ProjectLifecycleError as e:
        raise HTTPException(status_code=e.status,detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=422,detail=str(e)) from e


# Build E: durable, bounded, local-model investigation controller. All tools
# execute through the existing read-only investigation engine.
try:
    from . import autonomy
except ImportError:
    import autonomy

class AutonomousStartRequest(BaseModel):
    max_steps: int = Field(default=5,ge=1,le=8)

@app.get('/api/investigations/{investigation_id}/autonomy')
def get_autonomous_run(investigation_id: str):
    if investigations.load(investigation_id) is None:
        raise HTTPException(status_code=404,detail='Investigation not found')
    return autonomy.for_investigation(investigation_id)

@app.post('/api/investigations/{investigation_id}/autonomy/start',status_code=202)
def start_autonomous_run(investigation_id: str,body:AutonomousStartRequest,request:Request=None):
    owned = request.scope.get('pilotodin.owned_session') if request is not None else None
    if owned is not None:
        if not owned.autonomy.deterministic_only and not ai_provider.offline_inference_enabled():
            raise HTTPException(status_code=403,detail='Enable local inference before starting autonomy')
        try:
            return owned.autonomy.start(investigation_id,max_steps=body.max_steps)
        except RuntimeError as exc:
            raise HTTPException(status_code=409,detail=str(exc)) from exc
    try:return autonomy.start(investigation_id,max_steps=body.max_steps)
    except KeyError as exc:raise HTTPException(status_code=404,detail=str(exc)) from exc
    except PermissionError as exc:raise HTTPException(status_code=403,detail=str(exc)) from exc
    except RuntimeError as exc:raise HTTPException(status_code=409,detail=str(exc)) from exc
    except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from exc

@app.post('/api/investigations/{investigation_id}/autonomy/resume',status_code=202)
def resume_autonomous_run(investigation_id: str,request:Request=None):
    owned = request.scope.get('pilotodin.owned_session') if request is not None else None
    if owned is not None:
        if not owned.autonomy.deterministic_only and not ai_provider.offline_inference_enabled():
            raise HTTPException(status_code=403,detail='Enable local inference before resuming autonomy')
        try:
            return owned.autonomy.resume(investigation_id)
        except RuntimeError as exc:
            raise HTTPException(status_code=409,detail=str(exc)) from exc
    try:return autonomy.resume(investigation_id)
    except KeyError as exc:raise HTTPException(status_code=404,detail=str(exc)) from exc
    except RuntimeError as exc:raise HTTPException(status_code=409,detail=str(exc)) from exc

@app.post('/api/investigations/{investigation_id}/autonomy/cancel')
def cancel_autonomous_run(investigation_id: str):
    try:return autonomy.cancel(investigation_id)
    except KeyError as exc:raise HTTPException(status_code=404,detail=str(exc)) from exc


@app.get('/api/operations')
def list_operations(
    project_id: str | None = None,
    status: str | None = None,
    kind: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        return operations.list_operations(
            project_id=project_id,
            status=status,
            kind=kind,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get('/api/operations/{kind}/{operation_id}')
def get_operation(kind: str, operation_id: str):
    try:
        item = operations.get_operation(kind, operation_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail='Operation not found')
    return item


@app.post('/api/operations/{kind}/{operation_id}/cancel')
def cancel_operation(kind: str, operation_id: str, request: Request):
    _local_request(request)
    if kind not in operations.OPERATION_KINDS:
        raise HTTPException(status_code=422, detail=f'Unsupported operation kind: {kind!r}')
    if kind == 'ml_training':
        res = cancel_training(operation_id, request)
        updated = operations.get_operation('ml_training', operation_id)
        return {
            'operation_id': f'ml_training:{operation_id}',
            'kind': 'ml_training',
            'id': operation_id,
            'status': res['status'],
            'settled': bool(res.get('settled')),
            'message': res['message'],
            'operation': updated,
        }
    if kind in ('master_analyst', 'master_scientist'):
        try:
            res = master_workflows.cancel_run(operation_id)
        except master_workflows.MasterWorkflowError as exc:
            raise HTTPException(status_code=exc.status, detail=exc.detail) from exc
        updated = operations.get_operation(kind, operation_id)
        return {
            'operation_id': f'{kind}:{operation_id}',
            'kind': kind,
            'id': operation_id,
            'status': res['status'],
            'settled': bool(res.get('settled')),
            'message': res['message'],
            'operation': updated,
        }
    inv_id = operations.resolve_autonomy_investigation_id(operation_id)
    if inv_id is None:
        raise HTTPException(status_code=404, detail='Operation not found')
    res = cancel_autonomous_run(inv_id)
    updated = operations.get_operation('autonomy_run', inv_id)
    if updated and updated.get('status') == 'cancel_requested':
        return {
            'operation_id': f'autonomy_run:{inv_id}',
            'kind': 'autonomy_run',
            'id': inv_id,
            'status': 'cancellation_requested',
            'settled': False,
            'message': 'Cancellation requested. The active investigation step will stop at its next safe checkpoint and release resources.',
            'operation': updated,
        }
    return {
        'operation_id': f'autonomy_run:{inv_id}',
        'kind': 'autonomy_run',
        'id': inv_id,
        'status': (updated or {}).get('status') or (res or {}).get('status'),
        'settled': True,
        'message': 'Autonomous investigation cancelled.',
        'operation': updated,
    }


@app.post('/api/operations/{kind}/{operation_id}/resume', status_code=202)
def resume_operation(kind: str, operation_id: str, request: Request = None):
    if kind not in operations.OPERATION_KINDS:
        raise HTTPException(status_code=422, detail=f'Unsupported operation kind: {kind!r}')
    if kind == 'ml_training':
        raise HTTPException(
            status_code=409,
            detail='ML training runs cannot be resumed in-place; start a new experiment on the current dataset version.',
        )
    if kind in ('master_analyst', 'master_scientist'):
        try:
            res = master_workflows.resume_run(operation_id)
        except master_workflows.MasterWorkflowError as exc:
            raise HTTPException(status_code=exc.status, detail=exc.detail) from exc
        updated = operations.get_operation(kind, operation_id)
        return {
            'operation_id': f'{kind}:{operation_id}',
            'kind': kind,
            'id': operation_id,
            'status': res.get('status'),
            'operation': updated,
        }
    inv_id = operations.resolve_autonomy_investigation_id(operation_id)
    if inv_id is None:
        raise HTTPException(status_code=404, detail='Operation not found')
    res = resume_autonomous_run(inv_id, request=request)
    updated = operations.get_operation('autonomy_run', inv_id)
    return {
        'operation_id': f'autonomy_run:{inv_id}',
        'kind': 'autonomy_run',
        'id': inv_id,
        'status': (res or {}).get('status'),
        'operation': updated,
    }

class MasterStartRequest(BaseModel):
    mode: Literal['master_analyst', 'master_scientist']
    objective: str | None = Field(default=None, max_length=350)
    auto_apply_safe_whitespace: bool = False


def _master_call(operation):
    try:
        return operation()
    except master_workflows.MasterWorkflowError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from exc


@app.get('/api/projects/{project_id}/master/runs')
def list_master_runs(project_id: str, limit: int = Query(default=25, ge=1, le=100)):
    project_or_404(project_id)
    return {'runs': master_workflows.list_runs(project_id, limit=limit)}


@app.post('/api/projects/{project_id}/master/start', status_code=202)
def start_master_run(project_id: str, body: MasterStartRequest):
    project_or_404(project_id)
    return _master_call(lambda: master_workflows.start_run(
        project_id,
        body.mode,
        objective=body.objective,
        auto_apply_safe_whitespace=body.auto_apply_safe_whitespace,
    ))


@app.get('/api/master/runs/{run_id}')
def get_master_run(run_id: str):
    run = master_workflows.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail='Master workflow run not found')
    return run


@app.post('/api/master/runs/{run_id}/respond', status_code=202)
def respond_master_gate(run_id: str, body: dict):
    return _master_call(lambda: master_workflows.respond_gate(run_id, body))


@app.post('/api/master/runs/{run_id}/resume', status_code=202)
def resume_master_run(run_id: str):
    return _master_call(lambda: master_workflows.resume_run(run_id))


@app.post('/api/master/runs/{run_id}/cancel')
def cancel_master_run(run_id: str):
    return _master_call(lambda: master_workflows.cancel_run(run_id))


@app.post('/api/master/runs/{run_id}/explain-gate')
def explain_master_gate(run_id: str):
    return _master_call(lambda: ai_orchestrator.explain_master_gate(run_id))


@app.get('/api/projects/{project_id}/ai/memory')
def get_ai_memory(project_id: str):
    project_or_404(project_id)
    return ai_memory.build_digest(project_id)


class InvestigationRequest(BaseModel):
    operation: str
    column: str | None = None

@app.post('/api/projects/{project_id}/investigate')
def investigate_project(project_id:str,body:InvestigationRequest):
    project_or_404(project_id)
    try:
        df,version=quality.current_data(project_id)
        return analytics.investigate(df,version,body.operation,body.column)
    except ValueError as e:
        raise HTTPException(status_code=422,detail=str(e)) from e

@app.get('/api/projects/{project_id}/quality/missingness')
def quality_missingness(project_id:str,column:str):
    project_or_404(project_id)
    try:return analytics.missingness_diagnostics(*quality.current_data(project_id),column)
    except ValueError as e:raise HTTPException(status_code=422,detail=str(e)) from e


class ImputationRequest(QualityVersionRequest):
    issue_id: str = Field(min_length=1,max_length=128)
    column: str = Field(min_length=1,max_length=200)
    strategy: str = 'median'


@app.post('/api/projects/{project_id}/quality/impute')
def quality_impute(project_id:str,body:ImputationRequest,request:Request):
    _local_request(request)
    raise HTTPException(status_code=428,detail='Median imputation requires a reviewed /quality/proposals receipt')


@app.get('/api/projects/{project_id}/explore/recommended')
def recommended_exploration(project_id:str):
    project_or_404(project_id)
    return analytics.recommended_charts(*quality.current_data(project_id))


# Build E: durable evidence-backed report revision API.
class ReportSaveRequest(BaseModel):
    title: str = Field(min_length=5,max_length=180)
    narrative: str = Field(default='',max_length=6000)
    evidence_ids: list[str] = Field(min_length=1,max_length=15)


def _report_call(operation):
    try:return operation()
    except reports.ReportError as exc:
        raise HTTPException(status_code=exc.status,detail=str(exc)) from exc

@app.get('/api/projects/{project_id}/report-evidence')
def list_available_report_evidence(project_id: str):
    return _report_call(lambda: reports.evidence_options(project_id))


@app.get('/api/projects/{project_id}/report-evidence/{evidence_id}/preview')
def preview_verified_report_evidence(project_id: str,evidence_id: str):
    """Read-only bounded aggregates; never write a report or return raw rows."""
    return _report_call(lambda: reports.evidence_preview(project_id,evidence_id))


@app.post('/api/projects/{project_id}/report-quality',status_code=201)
def capture_quality_report_evidence(project_id: str,body: QualityVersionRequest):
    """Explicit, read-only capture; does not approve or apply any correction."""
    return _report_call(lambda: reports.capture_quality(project_id,body.expected_version))

@app.get('/api/projects/{project_id}/reports')
def list_saved_reports(project_id: str):
    return _report_call(lambda: reports.listing(project_id))

@app.post('/api/projects/{project_id}/reports',status_code=201)
def create_saved_report(project_id: str,body:ReportSaveRequest):
    return _report_call(lambda: reports.save(project_id,body.title,body.narrative,body.evidence_ids))

@app.get('/api/reports/{report_id}')
def read_saved_report(report_id: str,revision: int | None = Query(default=None,ge=1)):
    return _report_call(lambda: reports.load(report_id,revision))

@app.post('/api/reports/{report_id}/revisions',status_code=201)
def revise_saved_report(report_id: str,body:ReportSaveRequest,response:Response):
    current=_report_call(lambda: reports.load(report_id))
    saved=_report_call(lambda: reports.save(current['project_id'],body.title,body.narrative,body.evidence_ids,report_id))
    if saved.get('unchanged'):
        response.status_code=200  # No new immutable revision was created.
    return saved

@app.get('/api/reports/{report_id}/export/{format}')
def export_saved_report(report_id: str,format: str,revision: int | None = Query(default=None,ge=1)):
    if format not in ('html','pdf'):
        raise HTTPException(status_code=404,detail='Choose html or pdf')
    current=_report_call(lambda: reports.load(report_id,revision))
    content=(reports.render_html(current) if format=='html' else
             _report_call(lambda: reports.render_pdf_for_export(current)))
    mime='text/html; charset=utf-8' if format=='html' else 'application/pdf'
    fname=f"pilotodin_report_{report_id[:12]}_rev{current['revision']}.{format}"
    return Response(content=content,media_type=mime,headers={
        'Content-Disposition':f'attachment; filename="{fname}"',
        'X-Content-Type-Options':'nosniff',
        'Cache-Control':'no-store'
    })


def _owned_ai_insight(project_id, body, owned, consent_revision):
    """Actual direct insight path: DATA preparation (Tier 0 routing, memory digest,
    context assembly, cache lookup), bounded host stage (Operation.DATA released
    before owned.insight), post-inference verification, cache write and version
    validation. No dataframe retained across inference."""
    try:
        from .resource_autonomy import ResourceDeferred, ContextLimit, bounded_context_bytes
    except ImportError:
        from resource_autonomy import ResourceDeferred, ContextLimit, bounded_context_bytes
    stages = owned.autonomy.stages
    prompt_version = ai_orchestrator.PROMPT_VERSION

    def prepare():
        try:
            project_or_404(project_id)
            if body.context not in ai_context.TASKS:
                raise HTTPException(status_code=422,detail='Unsupported workspace context')
            question = body.question.strip() or ai_context.TASKS[body.context]
            _require_local_insight_version(project_id, body)
            if body.context == 'assistant' and body.selected_provider == 'local':
                df, version = quality.current_data(project_id)
                _require_local_insight_version(project_id, body, version)
                previous = (verified_answers.FollowUp(**body.local_follow_up.model_dump())
                            if body.local_follow_up and not body.continuation_text else None)
                ctx_sha = ai_cache.canonical_sha256({
                    "task": body.context,
                    "question": question,
                    "dataset_version": int(version),
                    "mode": "verified_answers",
                })
                can_cache = bool(previous is None and not body.continuation_text)
                if can_cache:
                    cached = ai_cache.get(
                        project_id=project_id,
                        dataset_version=version,
                        context_sha256=ctx_sha,
                        task=body.context,
                        model_id="tier0:verified_answers",
                        prompt_version=prompt_version,
                        consent_revision=0,
                    )
                    if cached is not None:
                        return {"direct": {
                            **cached,
                            "tier": 0,
                            "verified": True,
                            "verification_rejected_llm": False,
                            "context_sha256": ctx_sha,
                            "prompt_version": prompt_version,
                            "estimated_tokens": ai_context_manager.estimate_tokens(question),
                            "context_compacted": False,
                            "omitted_context_items": {},
                        }}, None
                verified = verified_answers.answer(df,version,project_id,question,previous)
                _require_local_insight_version(project_id, body, version)
                if verified.get("analysis") is None and previous is None and not body.continuation_text:
                    tool_match = ai_orchestrator._match_governed_tool_question(project_id, df, version, question)
                    if tool_match is not None:
                        tool_out, tool_answer = tool_match
                        tool_ctx_sha = ai_cache.canonical_sha256({
                            "task": body.context,
                            "question": question,
                            "dataset_version": int(version),
                            "mode": f"governed_tool:{tool_out['tool']}",
                            "params": tool_out["params"],
                        })
                        cached_t = ai_cache.get(
                            project_id=project_id,
                            dataset_version=version,
                            context_sha256=tool_ctx_sha,
                            task=body.context,
                            model_id=f"tier0:tool:{tool_out['tool']}",
                            prompt_version=prompt_version,
                            consent_revision=0,
                        )
                        if cached_t is not None:
                            return {"direct": {
                                **cached_t,
                                "tier": 0,
                                "verified": True,
                                "verification_rejected_llm": False,
                                "context_sha256": tool_ctx_sha,
                                "prompt_version": prompt_version,
                                "estimated_tokens": ai_context_manager.estimate_tokens(question),
                                "context_compacted": False,
                                "omitted_context_items": {},
                            }}, None
                        direct_t = ai_orchestrator._tier0_tool_response(
                            project_id=project_id,
                            task=body.context,
                            question=question,
                            version=version,
                            tool_out=tool_out,
                            answer_text=tool_answer,
                            can_cache=True,
                            ctx_sha=tool_ctx_sha,
                            prompt_version=prompt_version,
                            still_current=lambda: _insight_context_current(project_id, version),
                            reason=f"Governed read-only tool '{tool_out['tool']}' executed at Tier 0 (0 LLM calls)",
                            fallback=False,
                        )
                        return {"direct": direct_t}, None
                direct = ai_orchestrator._tier0_verified_response(
                    project_id=project_id,
                    task=body.context,
                    question=question,
                    df=df,
                    version=version,
                    verified=verified,
                    can_cache=can_cache,
                    ctx_sha=ctx_sha,
                    prompt_version=prompt_version,
                    still_current=lambda: _insight_context_current(project_id, version),
                    reason='Verified local analytics selected',
                    fallback=True,
                )
                return {"direct": direct}, None

            _require_reviewed_cloud_version(project_id, body)
            working = quality.current_data_with_findings(project_id)
            df,version,_ = working
            _require_reviewed_cloud_version(project_id, body, version)
            _require_local_insight_version(project_id, body, version)

            # Automatic Tier 0 routing for supported exact math & governed read-only tools under auto/default.
            if body.context == 'assistant' and body.selected_provider in (None, 'auto') and not body.continuation_text:
                previous = (verified_answers.FollowUp(**body.local_follow_up.model_dump())
                            if body.local_follow_up else None)
                verified = verified_answers.answer(df, version, project_id, question, previous)
                if verified.get("analysis") is not None:
                    ctx_sha = ai_cache.canonical_sha256({
                        "task": body.context,
                        "question": question,
                        "dataset_version": int(version),
                        "mode": "verified_answers",
                    })
                    can_cache = bool(previous is None)
                    if can_cache:
                        cached = ai_cache.get(
                            project_id=project_id,
                            dataset_version=version,
                            context_sha256=ctx_sha,
                            task=body.context,
                            model_id="tier0:verified_answers",
                            prompt_version=prompt_version,
                            consent_revision=0,
                        )
                        if cached is not None:
                            return {"direct": {
                                **cached,
                                "tier": 0,
                                "verified": True,
                                "verification_rejected_llm": False,
                                "context_sha256": ctx_sha,
                                "prompt_version": prompt_version,
                                "estimated_tokens": ai_context_manager.estimate_tokens(question),
                                "context_compacted": False,
                                "omitted_context_items": {},
                            }}, None
                    direct = ai_orchestrator._tier0_verified_response(
                        project_id=project_id,
                        task=body.context,
                        question=question,
                        df=df,
                        version=version,
                        verified=verified,
                        can_cache=can_cache,
                        ctx_sha=ctx_sha,
                        prompt_version=prompt_version,
                        still_current=lambda: _insight_context_current(project_id, version),
                        reason='Exact calculation routed to Tier 0 deterministic engine (0 LLM calls)',
                        fallback=False,
                    )
                    return {"direct": direct}, None
                if previous is None:
                    tool_match = ai_orchestrator._match_governed_tool_question(project_id, df, version, question)
                    if tool_match is not None:
                        tool_out, tool_answer = tool_match
                        tool_ctx_sha = ai_cache.canonical_sha256({
                            "task": body.context,
                            "question": question,
                            "dataset_version": int(version),
                            "mode": f"governed_tool:{tool_out['tool']}",
                            "params": tool_out["params"],
                        })
                        cached_t = ai_cache.get(
                            project_id=project_id,
                            dataset_version=version,
                            context_sha256=tool_ctx_sha,
                            task=body.context,
                            model_id=f"tier0:tool:{tool_out['tool']}",
                            prompt_version=prompt_version,
                            consent_revision=0,
                        )
                        if cached_t is not None:
                            return {"direct": {
                                **cached_t,
                                "tier": 0,
                                "verified": True,
                                "verification_rejected_llm": False,
                                "context_sha256": tool_ctx_sha,
                                "prompt_version": prompt_version,
                                "estimated_tokens": ai_context_manager.estimate_tokens(question),
                                "context_compacted": False,
                                "omitted_context_items": {},
                            }}, None
                        direct_t = ai_orchestrator._tier0_tool_response(
                            project_id=project_id,
                            task=body.context,
                            question=question,
                            version=version,
                            tool_out=tool_out,
                            answer_text=tool_answer,
                            can_cache=True,
                            ctx_sha=tool_ctx_sha,
                            prompt_version=prompt_version,
                            still_current=lambda: _insight_context_current(project_id, version),
                            reason=f"Governed read-only tool '{tool_out['tool']}' executed at Tier 0 (0 LLM calls)",
                            fallback=False,
                        )
                        return {"direct": direct_t}, None

            base_context = ai_context.build(project_id,body.context,question,body.target,
                        body.experiment_id,body.prediction,working_data=working)
            local = (analytics.answer(df,version,question[:350])['answer']
                     if body.context == 'assistant' else ai_context.local_advice(base_context,body.context))
            plan = None if body.continuation_text else analytics.plan_investigation(df,version,question,body.context)
            if plan:
                base_context['verified_investigation'] = plan['safe_context']
                local = (f"Inspected {plan['local_report']['missing_rows']} missing values in {plan['column']}. "
                         "Compared available groups; no treatment applied. Associations do not prove mechanism.")
            fallback = None
            if body.context == 'assistant' and plan is None and not body.continuation_text:
                verified = verified_answers.answer(df,version,project_id,question)
                if verified['analysis'] is not None:
                    fallback = {k:verified[k] for k in ('answer','facts','analysis')}

            cfg = ai_provider._read_config()
            model_id, profile, is_cloud, route_tier = ai_orchestrator._effective_route(
                cfg,
                task=body.context,
                selected_provider=body.selected_provider,
                deep=bool(body.deep),
                cloud_intent=bool(body.cloud_intent),
            )
            try:
                mem_digest = ai_memory.compact_for_context(
                    ai_memory.build_digest(project_id, version, issues=working[2] if len(working) > 2 else None)
                )
            except Exception:
                mem_digest = None
            managed = ai_context_manager.assemble(
                base_context,
                task=body.context,
                question=question,
                target_profile=profile,
                cloud=is_cloud,
                continuation_text=body.continuation_text,
                memory_digest=mem_digest,
            )
            cache_context_sha = ai_cache.canonical_sha256({
                "context_sha256": managed.context_sha256,
                "task": body.context,
                "question": question,
                "deep": bool(body.deep),
                "selected_provider": body.selected_provider,
                "cloud_intent": bool(body.cloud_intent),
                "plan_present": bool(plan),
            })
            effective_consent_rev = int(consent_revision or 0)
            cache_consent_rev = effective_consent_rev if is_cloud else 0
            can_cache = bool(
                not body.continuation_text
                and (not is_cloud or ai_provider.cloud_consent_current(consent_revision))
            )
            if can_cache:
                cached = ai_cache.get(
                    project_id=project_id,
                    dataset_version=version,
                    context_sha256=cache_context_sha,
                    task=body.context,
                    model_id=model_id,
                    prompt_version=prompt_version,
                    consent_revision=cache_consent_rev,
                )
                if cached is not None:
                    return {"direct": {
                        **cached,
                        "context_sha256": managed.context_sha256,
                        "prompt_version": prompt_version,
                        "estimated_tokens": managed.estimated_tokens,
                        "context_compacted": managed.compacted,
                        "omitted_context_items": managed.omitted_items,
                    }}, None

            # Encode only verified structural context, not dataframe/rows.
            payload = bounded_context_bytes({
                "project_id":project_id,"dataset_version":version,"context":managed.context,
                "task":body.context,"question":question,"local":local,"deep":body.deep,
                "selected_provider":body.selected_provider,"cloud_intent":body.cloud_intent,
                "consent_revision":consent_revision,
                "continuation_text":body.continuation_text})
            # Roundtrip caps the retained evidence as well as the host context.
            tail = json.loads(bounded_context_bytes({
                "fallback":fallback,"investigation":plan['local_report'] if plan else None,
                "investigation_steps":plan['steps'] if plan else []}))
            cache_meta = {
                "cache_context_sha": cache_context_sha,
                "context_sha256": managed.context_sha256,
                "model_id": model_id,
                "is_cloud": is_cloud,
                "route_tier": route_tier,
                "cache_consent_rev": cache_consent_rev,
                "can_cache": can_cache,
                "estimated_tokens": managed.estimated_tokens,
                "context_compacted": managed.compacted,
                "omitted_context_items": managed.omitted_items,
                "local": local,
            }
            return {"payload":payload,"version":version,"tail":tail,"cache_meta":cache_meta},None
        except HTTPException as exc:
            return None,(exc.status_code,exc.detail)
        except (ValueError,quality.QualityError,ContextLimit) as exc:
            return None,(422,str(exc))

    try:
        try:
            prepared, refusal = stages.data(prepare)
        except ResourceDeferred as first_defer:
            if str(first_defer) != "low_memory_headroom":
                raise
            import os as _os
            try:
                from . import bundled_inference as _bi
            except ImportError:
                import bundled_inference as _bi
            if not (_os.environ.get("PILOTODIN_DESKTOP_SESSION") and _bi.status().get("status") == "ready"):
                raise
            settle = resource_policy.admit_loaded_inference_with_settle(
                cancel_check=lambda: bool(owned.coordinator.status()["stopping"])
            )
            if settle.get("decision") != "allow":
                raise
            prepared, refusal = stages.data(prepare)
        if refusal is not None:
            raise HTTPException(status_code=refusal[0],detail=refusal[1])
        if "direct" in prepared:
            return prepared["direct"]
        version = prepared["version"]
        cache_meta = prepared["cache_meta"]
        payload_ctx = json.loads(prepared["payload"])["context"]
        if not _insight_context_current(project_id,version):
            raise HTTPException(status_code=409,detail='Dataset version changed before inference')
        if owned.coordinator.status()["stopping"]:
            raise ResourceDeferred("shutting_down")
        # Trusted, required adapter; never invoke legacy respond as fallback.
        if consent_revision is not None and not ai_provider.cloud_consent_current(consent_revision):
            result = ai_provider.local_rules_result(cache_meta["local"],
                reason="Cloud consent changed; verified deterministic analysis used")
        else:
            result = owned.insight(prepared["payload"])
        if type(result) is not dict:
            raise RuntimeError("Owned insight returned an invalid result")
        result = json.loads(bounded_context_bytes(result))
        if owned.coordinator.status()["stopping"] or not _insight_context_current(project_id,version):
            raise HTTPException(status_code=409,detail='Insight became stale; request a new result')
        if result.get("source")=="cloud_llm" and not ai_provider.cloud_consent_current(consent_revision):
            raise HTTPException(status_code=409,detail='Insight became stale; request a new result')

        verification_rejected = False
        verification_info = {
            "verified": True,
            "checked_numbers": 0,
            "checked_bindings": 0,
            "unsupported_numbers": [],
            "unsupported_entities": [],
            "mismatched_bindings": [],
            "contradictions": [],
        }
        response_tier = cache_meta["route_tier"] if not result.get("fallback") else 0

        if result.get("source") in ("local_llm", "cloud_llm") and not result.get("fallback"):
            vr = ai_verifier.verify_response(str(result.get("answer") or ""), payload_ctx)
            if vr.verified:
                verification_info = {
                    "verified": True,
                    "checked_numbers": vr.checked_numbers,
                    "checked_bindings": vr.checked_bindings,
                    "unsupported_numbers": [],
                    "unsupported_entities": [],
                    "mismatched_bindings": [],
                    "contradictions": [],
                }
            else:
                verification_rejected = True
                response_tier = 0
                verification_info = {
                    "verified": False,
                    "checked_numbers": vr.checked_numbers,
                    "checked_bindings": vr.checked_bindings,
                    "unsupported_numbers": vr.unsupported_numbers,
                    "unsupported_entities": vr.unsupported_entities,
                    "mismatched_bindings": vr.mismatched_bindings,
                    "contradictions": vr.contradictions,
                    "reason": vr.reason,
                }
                result = {
                    **ai_provider.local_rules_result(
                        cache_meta["local"],
                        mode=str(result.get("intelligence_mode") or "hybrid"),
                        reason=(
                            f"Generated answer failed evidence verification ({vr.reason}); "
                            "verified deterministic summary used"
                        ),
                    ),
                    "local_status": result.get("local_status", "ready"),
                }

        tail=prepared["tail"]
        if result.get("fallback") and tail["fallback"] is not None:
            result={**result,**tail["fallback"]}
        response_obj = {
            **result,
            'dataset_version':version,
            'privacy':'summary_only_no_rows',
            'scope':body.context,
            'investigation':tail["investigation"],
            'investigation_steps':tail["investigation_steps"],
            'limitations':'AI suggestions are advisory; verified local engines perform calculations and modifications.',
            'tier': response_tier,
            'verified': True,
            'verification_rejected_llm': verification_rejected,
            'verification': verification_info,
            'cache_hit': False,
            'context_sha256': cache_meta["context_sha256"],
            'prompt_version': prompt_version,
            'estimated_tokens': cache_meta["estimated_tokens"],
            'context_compacted': cache_meta["context_compacted"],
            'omitted_context_items': cache_meta["omitted_context_items"],
        }
        if (
            cache_meta["can_cache"]
            and not verification_rejected
            and _insight_context_current(project_id, version)
            and (not cache_meta["is_cloud"] or ai_provider.cloud_consent_current(consent_revision))
        ):
            ai_cache.put(
                project_id=project_id,
                dataset_version=version,
                context_sha256=cache_meta["cache_context_sha"],
                task=body.context,
                model_id=cache_meta["model_id"],
                payload=response_obj,
                source=str(response_obj.get("source") or ""),
                verified=True,
                prompt_version=prompt_version,
                consent_revision=cache_meta["cache_consent_rev"],
            )
        return response_obj
    except ResourceDeferred as exc:
        raise HTTPException(status_code=503,detail={"code":str(exc),"operation":"local_inference",
                             "retryable":True}) from exc
    except ContextLimit as exc:
        raise HTTPException(status_code=422,detail='Insight exceeds bounded context limit') from exc


def build_owned_app(coordinator, autonomy_owner, owned_insight):
    """Desktop composition target. Original app remains unchanged until
    the native launch/control path is reviewed and activated together."""
    try:
        from .resource_session import bind_product_routes
    except ImportError:
        from resource_session import bind_product_routes
    return bind_product_routes(app, coordinator, autonomy_owner, owned_insight,
                               upload_endpoint=create_project, lifespan=_lifespan)
