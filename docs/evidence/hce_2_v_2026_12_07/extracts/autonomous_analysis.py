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


