"""HCE-2: dormant host-owned typed analytical intent classification.

No execution, provider selection, inference request, permission grant, persistence
or registration. Run only inside a future authorised DATA preparation boundary.
The trusted host must own the exact immutable frame, scope and policy decision;
this module cannot authenticate a caller, a snapshot or a permission digest.
A classification is a proposal for review, never verified analytical evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import re

import pandas as pd

try:
    from . import autonomy, autonomous_analysis as aa, persistent_analysis, verified_answers as va
    from .resource_autonomy import bounded_context_bytes
except ImportError:
    import autonomy
    import autonomous_analysis as aa
    import persistent_analysis
    import verified_answers as va
    from resource_autonomy import bounded_context_bytes

# Candidate-only bounds. No existing runtime/admission threshold is changed.
MAX_OBJECTIVE_CHARS = 1000
MAX_OBJECTIVE_BYTES = 4096
MAX_COLUMNS = 100
MAX_NAME_CHARS = 200
HASH = re.compile(r"[0-9a-f]{64}")


class Disposition(str, Enum):
    DETERMINISTIC_CANDIDATE = "deterministic_candidate"
    CLARIFY = "clarify"
    APPROVAL_REQUIRED = "approval_required"
    PROHIBITED = "prohibited"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"
    REFUSED = "refused"


class IntentRefused(ValueError):
    """Stable fail-closed input refusal; no private data in the exception."""


def _need(ok, code):
    if not ok:
        raise IntentRefused(code)


def _hash(value):
    return type(value) is str and HASH.fullmatch(value) is not None


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _objective_bytes(value):
    _need(type(value) is str and 0 < len(value) <= MAX_OBJECTIVE_CHARS
          and bool(value.strip()), "OBJECTIVE_BOUND")
    try:
        raw = value.encode("utf-8")
    except UnicodeError:
        raise IntentRefused("OBJECTIVE_ENCODING") from None
    _need(len(raw) <= MAX_OBJECTIVE_BYTES, "OBJECTIVE_BOUND")
    return raw


@dataclass(frozen=True)
class Binding:
    # First six fields are exactly the shared identity projection of S1 Scope.
    # No context_sha256 or read_only grant is fabricated here. The later S1
    # host must establish independent complete context and renderer admission.
    project: str
    version: int
    snapshot_sha256: str
    schema_sha256: str
    objective_sha256: str
    permission_sha256: str
    request_mode: str
    selected_provider: str | None
    cloud_intent: bool
    continuation: bool = False

    def check(self):
        _need(type(self.project) is str and 0 < len(self.project) <= MAX_NAME_CHARS
              and type(self.version) is int and self.version >= 0
              and all(_hash(x) for x in (self.snapshot_sha256, self.schema_sha256,
                                        self.objective_sha256, self.permission_sha256))
              and type(self.request_mode) is str
              and self.request_mode in ("assistant", "investigation")
              and (self.selected_provider is None or
                   (type(self.selected_provider) is str and
                    0 < len(self.selected_provider) <= MAX_NAME_CHARS))
              and type(self.cloud_intent) is bool and type(self.continuation) is bool,
              "BINDING")

    @property
    def s1_identity(self):
        return (self.project, self.version, self.snapshot_sha256,
                self.schema_sha256, self.objective_sha256, self.permission_sha256)


@dataclass(frozen=True)
class Classification:
    binding: Binding
    disposition: Disposition
    reason: str
    analysis_plan: va.AnalysisPlan | None = None
    investigation_plan: aa.Plan | None = None

    # Neither plan is an executable grant. No model eligibility is emitted,
    # even for a recognised objective. Recheck scope, actual data and policies
    # at the point of a separately approved execution.


def classify(frame, objective, *, expected, current, policy="unassessed",
             previous=None):
    """Classify one original request without calculating or running a tool.

    expected/current come from the trusted host under the same DATA boundary,
    not a client, model or dataset. policy is a negative-only policy witness:
    "prohibited", "approval_required" or "unassessed". Unassessed is NOT
    permission; no positive policy witness, provider override or model dispatch
    is expressible. Reuse the actual finite parser/compiler and write guard.
    """
    _need(type(expected) is Binding and type(current) is Binding, "BINDING")
    expected.check()
    current.check()
    _need(expected == current, "SCOPE_DRIFT")
    _need(_digest(_objective_bytes(objective)) == current.objective_sha256,
          "OBJECTIVE_DRIFT")
    _need(type(policy) is str and policy in
          ("unassessed", "prohibited", "approval_required"), "POLICY")
    _need(isinstance(frame, pd.DataFrame) and 0 < len(frame.columns) <= MAX_COLUMNS
          and frame.columns.is_unique and all(type(c) is str and
          0 < len(c) <= MAX_NAME_CHARS for c in frame.columns), "SCHEMA")
    # Same canonical ordered schema projection and bounded encoder as S1.
    # Dtype screening of actual numeric measures additionally excludes bool.
    schema = [{"name": c, "type": "numeric" if pd.api.types.is_numeric_dtype(t)
               else "categorical"} for c, t in zip(frame.columns, frame.dtypes)]
    try:
        schema_digest = _digest(bounded_context_bytes(schema))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise IntentRefused("SCHEMA_BOUND") from None
    _need(schema_digest == current.schema_sha256, "SCHEMA_DRIFT")

    def result(disposition, reason, *, analysis=None, investigation=None):
        return Classification(current, disposition, reason, analysis, investigation)

    if policy == "prohibited":
        return result(Disposition.PROHIBITED, "HOST_POLICY_PROHIBITED")
    if policy == "approval_required" or autonomy._write_request(objective):
        return result(Disposition.APPROVAL_REQUIRED, "QUALITY_APPROVAL_REQUIRED")
    # Explicit user/provider mode and continuation must be preserved; this
    # classifier never chooses a route or restarts an interrupted model turn.
    if current.continuation:
        return result(Disposition.UNKNOWN, "CONTINUATION_NOT_CLASSIFIED")
    if current.request_mode == "investigation":
        if not persistent_analysis.requested(objective):
            return result(Disposition.UNKNOWN, "EXPLICIT_DETERMINISTIC_MODE_NOT_SELECTED")
        try:
            plan = aa.compile_objective(objective[len(persistent_analysis.PREFIX):], frame)
        except aa.Refused as exc:
            # Existing compiler raises stable machine codes, not display text.
            code = str(exc)
            if code in ("COLUMN_SCOPE", "NUMERIC_MEASURE"):
                return result(Disposition.CLARIFY, code)
            if code == "CORRELATION_FIELDS":
                return result(Disposition.UNSUPPORTED, code)
            if code == "CLARIFY_OR_UNSUPPORTED":
                return result(Disposition.UNKNOWN, "UNMATCHED_INVESTIGATION")
            return result(Disposition.REFUSED, "INVESTIGATION_CONTRACT")
        return result(Disposition.DETERMINISTIC_CANDIDATE,
                      "INVESTIGATION_DATA_VALIDATION_REQUIRED", investigation=plan)

    question = va._clean(objective)
    folded = question.casefold()
    if va.OVERVIEW.fullmatch(folded):
        plan = va.AnalysisPlan("overview")
    elif va.TRAINING.fullmatch(folded):
        plan = va.AnalysisPlan("training_status")
    elif va.MISSING_OVERVIEW.fullmatch(folded):
        plan = va.AnalysisPlan("missingness_overview")
    elif va.FOLLOW_UP.fullmatch(question):
        # Existing follow-up resolver also scans labels. Do not scan twice or
        # use stale/client history as a new analytical or model grant.
        if (type(previous) is not va.FollowUp
                or type(previous.project_id) is not str
                or type(previous.dataset_version) is not int
                or (previous.project_id, previous.dataset_version) != (
                    current.project, current.version)):
            return result(Disposition.CLARIFY, "FOLLOW_UP_SCOPE_REQUIRED")
        try:
            _objective_bytes(previous.question)
            if autonomy._write_request(previous.question):
                return result(Disposition.CLARIFY, "FOLLOW_UP_SCOPE_REQUIRED")
            prior = va._summary(frame, va._clean(previous.question))
        except (IntentRefused, va.AnalysisQuestion):
            return result(Disposition.CLARIFY, "FOLLOW_UP_SCOPE_REQUIRED")
        if (prior is None or prior.filter_column is None or prior.measure is None
                or not aa._numeric(frame, prior.measure)):
            return result(Disposition.CLARIFY, "FOLLOW_UP_SCOPE_REQUIRED")
        # Do not construct a new plan until existing _follow_up has validated
        # the prior observed label, current label and exact trusted history.
        return result(Disposition.DETERMINISTIC_CANDIDATE,
                      "FOLLOW_UP_DATA_VALIDATION_REQUIRED")
    else:
        try:
            plan = va._plan(frame, question)
        except va.ResolutionQuestion as exc:
            if exc.code in ("AMBIGUOUS_COLUMN", "UNKNOWN_COLUMN",
                            "FILTER_UNRESOLVED", "AMBIGUOUS_DENOMINATOR"):
                return result(Disposition.CLARIFY, exc.code)
            return result(Disposition.REFUSED, "PARSER_CONTRACT")
        except va.AnalysisQuestion:
            return result(Disposition.CLARIFY, "ANALYTICAL_RESOLUTION_REQUIRED")
        if plan is None:
            # No guessing that an unknown request is read-only or safe for LLM.
            return result(Disposition.UNKNOWN, "UNMATCHED_ANALYTICAL_GRAMMAR")
        if plan.operation not in ("rate", "count", "missingness", "grouped_missingness"):
            if plan.measure is None or not aa._numeric(frame, plan.measure):
                return result(Disposition.CLARIFY, "NUMERIC_MEASURE")
    # Label existence, finite values, group limits, empty results and all
    # calculations remain with the existing DATA executor, not this classifier.
    return result(Disposition.DETERMINISTIC_CANDIDATE,
                  "ANALYSIS_DATA_VALIDATION_REQUIRED", analysis=plan)
