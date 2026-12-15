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
    from . import analytics, verified_answers
except ImportError:
    import analytics, verified_answers

MAX_STEPS = 8
MAX_RESULT_BYTES = 65536
FIELD = r'"([^"\r\n]{1,200})"'
MISSING = re.compile(rf'investigate (?:whether|if) missing {FIELD} values are associated with {FIELD}', re.I)
COMPARE = re.compile(rf'investigate (?:the )?(median|mean|average|sum|total|min|minimum|max|maximum) of {FIELD} across {FIELD} groups', re.I)
RATE = re.compile(rf'investigate (?:the )?(?:rate|percentage) of {FIELD} = {FIELD} using both all and labelled rows', re.I)
ALIASES = {'average':'mean','total':'sum','minimum':'min','maximum':'max'}
DISTRIBUTION = re.compile(rf'investigate (?:the )?numeric distribution of {FIELD}', re.I)
RELATIONSHIP = re.compile(rf'investigate (pearson|spearman) correlation between {FIELD} and {FIELD}', re.I)
EXPANDED_KINDS = frozenset({'numeric_distribution', 'pairwise_relationship'})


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
class RelationshipStep(Step):
    # New plan type only. Do not add fields to v1 Step/asdict receipts.
    method: str = ''


@dataclass(frozen=True)
class Plan:
    kind: str
    steps: tuple[Step, ...]


def compile_objective(objective, frame):
    require(type(objective) is str and 0 < len(objective) <= 900, 'OBJECTIVE_LIMIT')
    require(isinstance(frame, pd.DataFrame) and 0 < len(frame.columns) <= 100 and
            frame.columns.is_unique and all(type(c) is str and 0 < len(c) <= 200 for c in frame.columns), 'SCHEMA')
    return _objective_plan(objective, lambda c: c in frame, lambda c: _numeric(frame,c))


def _objective_plan(objective, has_column, numeric):
    """Shared grammar; only compile_objective admits live dataset types."""
    require(type(objective) is str and 0 < len(objective) <= 900, 'OBJECTIVE_LIMIT')
    q = objective.strip().rstrip('?.').strip()
    overview = Step('overview','What is the dataset overview?')
    match = MISSING.fullmatch(q)
    if match:
        measure, group = match.groups()
        require(has_column(measure) and has_column(group) and measure != group, 'COLUMN_SCOPE')
        return Plan('missingness_association', (overview,
            Step('missingness',f'Why are values missing in "{measure}"?',measure),
            Step('grouped_missingness',f'Compare missing values for "{measure}" by "{group}"',measure,group)))
    match = COMPARE.fullmatch(q)
    if match:
        op, measure, group = match.groups()
        op = ALIASES.get(op.lower(),op.lower())
        require(has_column(measure) and has_column(group) and measure != group, 'COLUMN_SCOPE')
        require(numeric(measure), 'NUMERIC_MEASURE')
        return Plan('group_comparison',(overview,
            Step(op,f'{op} of "{measure}"',measure),
            Step(op,f'{op} of "{measure}" by "{group}"',measure,group)))
    match = RATE.fullmatch(q)
    if match:
        measure,label=match.groups()
        require(has_column(measure),'COLUMN_SCOPE')
        return Plan('denominator_comparison',(overview,
            Step('missingness',f'Why are values missing in "{measure}"?',measure),
            Step('rate',f'Percentage of all rows with "{measure}" = "{label}"',measure,label=label,denominator='all_rows'),
            Step('rate',f'Percentage of labelled "{measure}" equal "{label}"',measure,label=label,denominator='labelled')))
    match = DISTRIBUTION.fullmatch(q)
    if match:
        measure = match[1]
        require(has_column(measure) and numeric(measure), 'NUMERIC_MEASURE')
        return Plan('numeric_distribution', (overview,
            Step('numeric_distribution', q, measure)))
    match = RELATIONSHIP.fullmatch(q)
    if match:
        method, measure, other = match.groups()
        require(has_column(measure) and has_column(other) and measure != other, 'COLUMN_SCOPE')
        require(all(numeric(c) and not c.lower().endswith(('id','key','code','number'))
                    for c in (measure, other)), 'CORRELATION_FIELDS')
        return Plan('pairwise_relationship', (overview,
            RelationshipStep('pairwise_correlation', q, measure, other, method=method.lower())))
    raise Refused('CLARIFY_OR_UNSUPPORTED')


def _numeric(frame, column):
    return pd.api.types.is_numeric_dtype(frame[column]) and not pd.api.types.is_bool_dtype(frame[column])


def execute_step(frame, scope, step):
    """Reuse existing registry/calculators on the caller-owned DATA frame."""
    if step.operation == 'numeric_distribution':
        require(step.measure in frame and _numeric(frame, step.measure), 'NUMERIC_MEASURE')
        raw = analytics.investigate(frame, scope.version, 'numeric_distribution', step.measure)
        require(raw.get('operation') == step.operation and raw.get('version') == scope.version
                and raw.get('column') == step.measure, 'DISTRIBUTION_SCOPE')
        n = raw['count']
        require(count(n) and 0 < n <= len(frame), 'DISTRIBUTION_COUNT')
        return {'analysis': {'operation': step.operation, 'measure': step.measure},
                'facts': {**{k: raw[k] for k in ('min','q1','median','q3','max','mean','outliers_by_iqr')},
                          'matching_rows': len(frame), 'usable_rows': n, 'excluded_rows': len(frame)-n}}
    if step.operation == 'pairwise_correlation':
        require(isinstance(step, RelationshipStep) and step.method in ('pearson','spearman')
                and step.measure != step.group_by and all(c in frame and _numeric(frame, c)
                and not c.lower().endswith(('id','key','code','number'))
                for c in (step.measure,step.group_by)), 'CORRELATION_FIELDS')
        columns = [step.measure, step.group_by]
        raw = analytics.correlation(frame[columns], scope.version, step.method)
        require(raw.get('version') == scope.version and raw.get('method') == step.method
                and raw.get('columns') == columns, 'CORRELATION_SCOPE')
        cells = [c for c in raw['cells'] if c['x'] == columns[0] and c['y'] == columns[1]]
        require(len(cells) == 1, 'CORRELATION_CELL')
        n, r = cells[0]['n'], cells[0]['r']
        require(count(n) and n <= len(frame), 'CORRELATION_COUNT')
        return {'analysis': {'operation': step.operation, 'measure': step.measure,
                             'group_by': step.group_by, 'method': step.method},
                'facts': {'r': r, 'matching_rows': len(frame), 'usable_pairs': n,
                          'excluded_rows': len(frame)-n}}
    return verified_answers.answer(frame, scope.version, scope.project_id, step.question)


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
    elif step.operation == 'numeric_distribution':
        require(a=={'operation':step.operation,'measure':step.measure}
                and set(f)=={'min','q1','median','q3','max','mean','outliers_by_iqr',
                             'matching_rows','usable_rows','excluded_rows'}, 'DISTRIBUTION_FACTS')
        require(all(count(f[k]) for k in ('matching_rows','usable_rows','excluded_rows','outliers_by_iqr'))
                and 0<f['usable_rows']<=f['matching_rows']
                and f['usable_rows']+f['excluded_rows']==f['matching_rows']
                and f['outliers_by_iqr']<=f['usable_rows']
                and all(number(f[k]) for k in ('min','q1','median','q3','max','mean'))
                and f['min']<=f['q1']<=f['median']<=f['q3']<=f['max']
                and f['min']<=f['mean']<=f['max'], 'DISTRIBUTION_VALUES')
    elif step.operation == 'pairwise_correlation':
        require(isinstance(step, RelationshipStep) and a=={'operation':step.operation,
                'measure':step.measure,'group_by':step.group_by,'method':step.method}
                and step.method in ('pearson','spearman')
                and set(f)=={'r','matching_rows','usable_pairs','excluded_rows'}
                and all(count(f[k]) for k in ('matching_rows','usable_pairs','excluded_rows'))
                and f['usable_pairs']+f['excluded_rows']==f['matching_rows']
                and (f['r'] is None or (f['usable_pairs']>=3 and number(f['r']) and -1<=f['r']<=1)),
                'CORRELATION_FACTS')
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
    if plan.kind in EXPANDED_KINDS:
        require(len(facts)==2 and facts[1]['matching_rows']==rows, 'ROW_COVERAGE')
    elif plan.kind=='denominator_comparison':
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
            receipt=checked(step,execute_step(frame,scope,step))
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
