"""Bounded deterministic objective decomposition (source candidate, not a live route).

Only the trusted host may supply a pinned read-only frame, project/version scope,
DATA admission, cancellation and deadline witnesses. This module does not acquire
leases, persist evidence, launch workers, invoke models or expose an API.
"""
from dataclasses import dataclass, asdict
import hashlib
import json
import math
import re

import pandas as pd
try:
    from . import verified_answers
except ImportError:
    import verified_answers

MAX_STEPS = 8
MAX_RESULT_BYTES = 65536
FIELD = r'"([^"\r\n]{1,200})"'
MISSING = re.compile(rf'investigate (?:whether|if) missing {FIELD} values are associated with {FIELD}', re.I)
COMPARE = re.compile(rf'investigate (?:the )?(median|mean|average|sum|total|min|minimum|max|maximum) of {FIELD} across {FIELD} groups', re.I)
RATE = re.compile(rf'investigate (?:the )?(?:rate|percentage) of {FIELD} = {FIELD} using both all and labelled rows', re.I)
ALIASES = {'average':'mean','total':'sum','minimum':'min','maximum':'max'}


class Refused(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Refused(reason)


@dataclass(frozen=True)
class Scope:
    project_id: str
    version: int


@dataclass(frozen=True)
class Step:
    operation: str
    question: str
    measure: str | None = None
    group_by: str | None = None
    label: str | None = None
    denominator: str | None = None


@dataclass(frozen=True)
class Plan:
    kind: str
    steps: tuple[Step, ...]


def compile_objective(objective, frame):
    require(type(objective) is str and 0 < len(objective) <= 900, 'OBJECTIVE_LIMIT')
    require(isinstance(frame, pd.DataFrame) and 0 < len(frame.columns) <= 100 and
            frame.columns.is_unique and all(type(c) is str and 0 < len(c) <= 200 for c in frame.columns), 'SCHEMA')
    q = objective.strip().rstrip('?.').strip()
    overview = Step('overview','What is the dataset overview?')
    match = MISSING.fullmatch(q)
    if match:
        measure, group = match.groups()
        require(measure in frame and group in frame and measure != group, 'COLUMN_SCOPE')
        return Plan('missingness_association', (overview,
            Step('missingness',f'Why are values missing in "{measure}"?',measure),
            Step('grouped_missingness',f'Compare missing values for "{measure}" by "{group}"',measure,group)))
    match = COMPARE.fullmatch(q)
    if match:
        op, measure, group = match.groups()
        op = ALIASES.get(op.lower(),op.lower())
        require(measure in frame and group in frame and measure != group, 'COLUMN_SCOPE')
        require(pd.api.types.is_numeric_dtype(frame[measure]) and not pd.api.types.is_bool_dtype(frame[measure]), 'NUMERIC_MEASURE')
        return Plan('group_comparison',(overview,
            Step(op,f'{op} of "{measure}"',measure),
            Step(op,f'{op} of "{measure}" by "{group}"',measure,group)))
    match = RATE.fullmatch(q)
    if match:
        measure,label=match.groups()
        require(measure in frame,'COLUMN_SCOPE')
        return Plan('denominator_comparison',(overview,
            Step('missingness',f'Why are values missing in "{measure}"?',measure),
            Step('rate',f'Percentage of all rows with "{measure}" = "{label}"',measure,label=label,denominator='all_rows'),
            Step('rate',f'Percentage of labelled "{measure}" equal "{label}"',measure,label=label,denominator='labelled')))
    raise Refused('CLARIFY_OR_UNSUPPORTED')


def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')


def count(n):
    return type(n) is int and n >= 0


def number(n):
    return type(n) in (int,float) and math.isfinite(n)


def percentage(p,n,d):
    return (p is None if d == 0 else number(p) and p == round(100*n/d,4))


def summary(f):
    require(set(f)=={'value','matching_rows','usable_rows','excluded_rows'} and
            all(count(f[k]) for k in ('matching_rows','usable_rows','excluded_rows')) and
            f['usable_rows']+f['excluded_rows']==f['matching_rows'] and
            (f['value'] is None if f['usable_rows']==0 else number(f['value'])), 'SUMMARY_FACTS')


def checked(step, result):
    require(type(result) is dict and type(result.get('analysis')) is dict and type(result.get('facts')) is dict, 'REGISTRY_REFUSAL')
    a,f = result['analysis'],result['facts']
    require(a.get('operation')==step.operation,'OPERATION_DRIFT')
    if step.operation == 'overview':
        require(a=={'operation':'overview'} and set(f)=={'rows','columns','missing_cells','exact_duplicate_rows'} and
                all(count(v) for v in f.values()) and f['exact_duplicate_rows']<=f['rows'] and f['missing_cells']<=f['rows']*f['columns'], 'OVERVIEW_FACTS')
    else:
        expected={'operation':step.operation,'measure':step.measure,'group_by':step.group_by,
                  'filter_column':step.measure if step.operation=='rate' else None,
                  'filter_value':step.label,'denominator':step.denominator}
        require(a==expected,'PLAN_DRIFT')
        if step.operation=='missingness':
            require(set(f)=={'missing_rows','cause'} and count(f['missing_rows']) and f['cause'] is None,'MISSING_FACTS')
        elif step.operation=='rate':
            require(set(f)=={'positives','denominator','percent'} and count(f['positives']) and count(f['denominator']) and
                    0<f['denominator'] and f['positives']<=f['denominator'] and percentage(f['percent'],f['positives'],f['denominator']), 'RATE_FACTS')
        elif step.group_by is not None:
            require(set(f)=={'groups','blank_group'} and type(f['groups']) is list and len(f['groups'])<=24, 'GROUP_FACTS')
            seen=set()
            for i,row in enumerate([*f['groups'],f['blank_group']]):
                require(type(row) is dict and 'group' in row,'GROUP_ROW')
                g=row['group']
                require((type(g) is str if i<len(f['groups']) else g is None) and g not in seen,'GROUP_IDENTITY')
                seen.add(g)
                values={k:v for k,v in row.items() if k!='group'}
                if step.operation=='grouped_missingness':
                    require(set(values)=={'matching_rows','missing_rows','percent'} and count(row['matching_rows']) and count(row['missing_rows']) and
                            row['missing_rows']<=row['matching_rows'] and percentage(row['percent'],row['missing_rows'],row['matching_rows']), 'GROUP_MISSING_FACTS')
                else:
                    summary(values)
        else:
            summary(f)
    return {'analysis':a,'facts':f}


def coverage(plan, evidence):
    require(len(evidence)==len(plan.steps),'INCOMPLETE')
    facts=[e['facts'] for e in evidence]
    rows=facts[0]['rows']
    if plan.kind=='denominator_comparison':
        missing,all_rows,labelled=facts[1:]
        require(missing['missing_rows']<=rows and all_rows['denominator']==rows and
                labelled['denominator']==rows-missing['missing_rows'] and all_rows['positives']==labelled['positives'], 'DENOMINATOR_COVERAGE')
    else:
        overall,grouped=facts[1:]
        groups=[*grouped['groups'],grouped['blank_group']]
        require(sum(g['matching_rows'] for g in groups)==rows,'ROW_COVERAGE')
        if plan.kind=='missingness_association':
            require(sum(g['missing_rows'] for g in groups)==overall['missing_rows'],'MISSING_COVERAGE')
        else:
            require(overall['matching_rows']==rows and all(sum(g[k] for g in groups)==overall[k]
                    for k in ('usable_rows','excluded_rows')),'SUMMARY_COVERAGE')


def investigate(frame, scope, objective, *, current, admitted, cancelled, before_deadline, max_steps=MAX_STEPS):
    """Run a bounded plan; return review-ready or explicitly incomplete local evidence.

    Caller must keep frame custody and the DATA lease throughout this call. The
    scope witness is not a cryptographic snapshot or independent authorisation.
    No computation is restarted here. Partial receipts are not completion.
    """
    require(type(scope) is Scope and type(scope.project_id) is str and 0<len(scope.project_id)<=128 and
            type(scope.version) is int and scope.version>=0,'SCOPE')
    require(type(max_steps) is int and 1<=max_steps<=MAX_STEPS,'STEP_BUDGET')
    evidence=[]
    kind=None
    def result(status, reason, fresh):
        return {'scope':asdict(scope),'kind':kind,'status':status,'reason':reason,'current':fresh,
                'evidence':evidence,'limitations':'Descriptive observations only; no causal or missingness-mechanism inference. No changes applied.'}
    def gate():
        if current()!=scope: return 'STALE_SCOPE'
        if cancelled() is not False: return 'CANCELLED'
        if admitted() is not True: return 'RESOURCE_REFUSED'
        if before_deadline() is not True: return 'DEADLINE'
        return None
    def stopped(reason):
        return result('stale' if reason=='STALE_SCOPE' else 'cancelled' if reason=='CANCELLED' else 'needs_review',reason,reason!='STALE_SCOPE')
    stop=gate()
    if stop: return stopped(stop)
    try:
        plan=compile_objective(objective,frame)
    except Refused as exc:
        return result('needs_clarification',str(exc),True)
    kind=plan.kind
    for ordinal,step in enumerate(plan.steps):
        stop=gate()
        if stop: return stopped(stop)
        if ordinal>=max_steps: return stopped('STEP_BUDGET')
        try:
            receipt=checked(step,verified_answers.answer(frame,scope.version,scope.project_id,step.question))
            payload={'scope':asdict(scope),'objective_kind':kind,'ordinal':ordinal,**receipt}
            raw=canonical(payload)
            item={**payload,'evidence_id':hashlib.sha256(raw).hexdigest()}
            require(len(canonical([*evidence,item]))<=MAX_RESULT_BYTES,'EVIDENCE_LIMIT')
        except (ValueError, TypeError, KeyError, OverflowError):
            stop=gate()
            return stopped(stop or 'REGISTRY_OR_EVIDENCE_REFUSED')
        stop=gate()
        if stop: return stopped(stop)
        evidence.append(item)
    try:
        coverage(plan,evidence)
    except Refused as exc:
        return stopped(str(exc))
    stop=gate()
    if stop: return stopped(stop)
    return result('ready_for_review','OBJECTIVE_COVERAGE_VERIFIED',True)
