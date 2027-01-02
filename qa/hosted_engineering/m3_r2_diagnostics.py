"""Pure M3 QA diagnostic projection. No product imports or activation."""
import hashlib
import re

TASKS = {"classification", "regression", "chronology_boundary_negative"}
STAGES = {"queued", "loading_data", "training_models", "saving_artifacts", "completed", "failed", "cancelled", "timed_out", "running_legacy"}
STATUSES = {"queued", "running", "completed", "failed", "cancelled", "timed_out"}
ERROR_CLASSES = {"ValueError", "TypeError", "RuntimeError", "ImportError", "ModuleNotFoundError", "OSError", "MemoryError", "AttributeError", "KeyError", "OverflowError", "OperationalError", "IntegrityError", "PublicationError", "ArtifactBudgetExceeded", "WorkspaceBoundaryError", "TrainingVersionConflict", "TrainingInterrupted", "Error", "HTTPException", "LoadRefused", "LoadDeferred", "InterruptedError"}
# Output fixed category codes only, never raw exception messages or paths.
PATTERNS = (
    ("ALL_MODELS_FAILED", "Every model failed; review data type, validation strategy and feature configuration"),
    ("EQUAL_TIME_BOUNDARY", "Time split boundary crosses identical timestamps"),
    ("GROUP_CLASS_REMOVED", "Group split removed a target class"),
    ("METADATA_ROUTING", "metadata routing"),
    ("GROUPS_ARGUMENT", "unexpected keyword argument 'groups'"),
    ("NUMPY_ABI", "numpy.dtype size changed"),
    ("IMPORT_FAILURE", "No module named"),
    ("SHARED_LIBRARY", "cannot open shared object file"),
    ("MISSING_VALUES", "Input X contains NaN"),
    ("ONE_CLASS", "at least 2 classes"),
    ("FEATURE_TYPE", "could not convert string to float"),
    ("SOURCE_VERSION", "Dataset version changed"),
    ("SOURCE_PROVENANCE", "Model training provenance changed"),
    ("MODEL_PUBLICATION_UNKNOWN", "Model publication outcome unconfirmed"),
    ("MODEL_INVENTORY", "Fitted model inventory disagrees"),
    ("MODEL_RECEIPT", "Model publication receipt changed"),
    ("MODEL_RUNTIME", "Model artifact runtime incompatible"),
    ("ARTIFACT_BUDGET", "artifact byte budget exceeded"),
    ("MODEL_WRITE", "Incomplete model artifact write"),
    ("MEMORY", "Insufficient available memory"),
    ("DISK_SPACE", "No space left on device"),
    ("PERMISSION", "Permission denied"),
)


def error_projection(error):
    if error is None:
        return {"error_class": "NONE", "error_category": "NONE", "error_sha256": None, "error_bounded": True}
    if not isinstance(error, str) or len(error) > 4096:
        return {"error_class": "UNKNOWN", "error_category": "INVALID_OR_OVERSIZE", "error_sha256": None, "error_bounded": False}
    match = re.match(r"^([A-Za-z][A-Za-z0-9_]{0,63}):", error)
    cls = match.group(1) if match and match.group(1) in ERROR_CLASSES else "UNKNOWN"
    category = next((code for code, phrase in PATTERNS if phrase.casefold() in error.casefold()), "UNCLASSIFIED")
    return {"error_class": cls, "error_category": category, "error_sha256": hashlib.sha256(error.encode("utf-8", errors="surrogatepass")).hexdigest(), "error_bounded": True}


def training_projection(task, row):
    if task not in TASKS or not isinstance(row, dict):
        raise ValueError("M3_DIAGNOSTIC_INPUT")
    status = row.get("status")
    if not isinstance(status, str) or status not in STATUSES:
        status = "UNKNOWN"
    progress = row.get("progress")
    history = progress.get("history") if isinstance(progress, dict) else None
    history_valid = isinstance(history, list) and len(history) <= 32
    stages = []
    if history_valid:
        for item in history:
            stage = item.get("stage") if isinstance(item, dict) else None
            if not isinstance(stage, str) or stage not in STAGES:
                history_valid = False
                break
            stages.append(stage)
    control = row.get("control")
    cooperative = isinstance(control, dict) and control.get("interruption_is_cooperative") is True
    cancel_requested = isinstance(control, dict) and control.get("cancel_requested") is True
    return {"task": task, "training_status": status, "terminal": status in {"completed", "failed", "cancelled", "timed_out"}, "stages": stages if history_valid else [], "history_valid": history_valid, "cooperative": cooperative, "cancel_requested": cancel_requested, **error_projection(row.get("error"))}
