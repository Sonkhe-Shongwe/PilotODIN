"""Host-owned deterministic adaptive policy; read-only calculations."""
from dataclasses import asdict
import hashlib,json,re
import pandas as pd
try:
    from . import autonomous_analysis as aa
except ImportError:
    import autonomous_analysis as aa

FIELD=aa.FIELD
REVERSE=re.compile(rf'For each {FIELD}, report the (median|mean|sum|min|max) of {FIELD}',re.I)
EXPLICIT=re.compile(rf'Compare missing values for {FIELD} by {FIELD}',re.I)
COMBINED=re.compile(r'(.+ groups) and assess missingness',re.I)
REASONS={'COVERAGE','QUALITY','COST','ABSTAIN'}

def digest(v): return hashlib.sha256(aa.canonical(v)).hexdigest()
def frame_key(frame):
    h=hashlib.sha256(aa.canonical({'columns':list(frame.columns),'dtypes':[str(x) for x in frame.dtypes],'rows':len(frame)}))
    h.update(pd.util.hash_pandas_object(frame,index=True).values.tobytes()); return h.hexdigest()

def ground(frame,objective):
    aa.require(isinstance(frame,pd.DataFrame) and len(frame)>0,'EMPTY_FRAME')
    return _ground(frame,objective)

def syntax(objective):
    return _ground(None,objective)

def _ground(frame,objective):
    aa.require(type(objective) is str and 0<len(objective)<=900,'OBJECTIVE_LIMIT')
    q=objective.strip().rstrip('?.').strip(); explicit=False; combined=False
    x=EXPLICIT.fullmatch(q)
    if x: explicit=True; q=f'Investigate if missing "{x[1]}" values are associated with "{x[2]}"'
    x=REVERSE.fullmatch(q)
    if x: q=f'Investigate the {x[2]} of "{x[3]}" across "{x[1]}" groups'
    x=COMBINED.fullmatch(q)
    if x: combined=True; q=x[1]
    p=aa.compile_objective(q,frame) if frame is not None else aa._objective_plan(q,lambda c:True,lambda c:True)
    aa.require(p.kind in ('group_comparison','missingness_association','denominator_comparison'),'EXTRACT_METHOD_SCOPE')
    steps={'overview':p.steps[0]}; kind=p.kind
    if p.kind=='group_comparison':
        a,b=p.steps[1:]; m,g=a.measure,b.group_by
        if frame is not None: aa.require(frame[m].notna().any() and frame[g].nunique(dropna=False)>1,'UNASSESSABLE_COMPARISON')
        steps.update(overall=a,grouped=b)
        if combined:
            kind='combined'; steps.update(missing=aa.Step('missingness',f'Why are values missing in "{m}"?',m),group_missing=aa.Step('grouped_missingness',f'Compare missing values for "{m}" by "{g}"',m,g))
    elif p.kind=='missingness_association':
        aa.require(not combined,'COMBINED_SCOPE')
        a,b=p.steps[1:]; m,g=a.measure,b.group_by
        if not explicit and frame is not None: aa.require(frame[m].notna().any() and frame[g].nunique(dropna=False)>1,'UNASSESSABLE_ASSOCIATION')
        steps.update(missing=a,group_missing=b)
    else:
        aa.require(not combined,'COMBINED_SCOPE'); a,b,c=p.steps[1:]; steps.update(missing=a,rate_all=b,rate_labelled=c)
    return kind,steps,explicit

def obligations(steps,done,explicit):
    want=set(steps)
    if 'group_missing' in want and not explicit and 'missing' in done and done['missing']['facts']['missing_rows']==0:
        want.remove('group_missing')
    return want

def eligible(steps,done,explicit):
    if 'overview' not in done: return ['overview']
    out=obligations(steps,done,explicit)-set(done)
    if 'missing' not in done: out.discard('group_missing')
    return sorted(out)

def symbolic(eligible_ids,done):
    # Prioritize the requested grouped result, then investigate measured exclusions.
    # Mandatory obligations are never discarded because another action ranks higher.
    priority={'overview':0,'grouped':1,'overall':2,'missing':3,'group_missing':4,'rate_all':5,'rate_labelled':6}
    if 'grouped' in done:
        f=done['grouped']['facts']; excluded=sum(x['excluded_rows'] for x in [*f['groups'],f['blank_group']])
        if excluded: priority.update(missing=0,group_missing=1,overall=2)
    return min(eligible_ids,key=lambda k:(priority[k],k))

def crosscheck(frame,steps,done):
    if 'overview' not in done: return
    f={k:v['facts'] for k,v in done.items()}; n=len(frame) if frame is not None else f['overview']['rows']
    aa.require(f['overview']['rows']==n and n>0 and 0<f['overview']['columns']<=100 and (frame is None or f['overview']['columns']==len(frame.columns)),'ROW_COVERAGE')
    if 'missing' in f:
        aa.require(0<=f['missing']['missing_rows']<=n and (frame is None or f['missing']['missing_rows']==int(frame[steps['missing'].measure].isna().sum())),'MISSING_COVERAGE')
    for k in ('grouped','group_missing'):
        if k in f:
            rows=[*f[k]['groups'],f[k]['blank_group']]
            aa.require(sum(x['matching_rows'] for x in rows)==n,'GROUP_COVERAGE')
            if k=='group_missing': aa.require('missing' in f and sum(x['missing_rows'] for x in rows)==f['missing']['missing_rows'],'GROUP_MISSING_COVERAGE')
    if 'overall' in f: aa.require(f['overall']['matching_rows']==n and f['overall']['usable_rows']>0,'UNASSESSABLE_SUMMARY')
    if 'overall' in f and 'grouped' in f:
        rows=[*f['grouped']['groups'],f['grouped']['blank_group']]
        aa.require(all(sum(x[k] for x in rows)==f['overall'][k] for k in ('matching_rows','usable_rows','excluded_rows')),'SUMMARY_COVERAGE')
    if 'grouped' in f and 'group_missing' in f:
        a={x['group']:x for x in [*f['grouped']['groups'],f['grouped']['blank_group']]}; b={x['group']:x for x in [*f['group_missing']['groups'],f['group_missing']['blank_group']]}
        aa.require(a.keys()==b.keys() and all(a[k]['matching_rows']==b[k]['matching_rows'] and a[k]['excluded_rows']>=b[k]['missing_rows'] for k in a),'CROSS_GROUP_COVERAGE')
    if 'rate_all' in f: aa.require(f['rate_all']['denominator']==n,'ALL_DENOMINATOR')
    if 'rate_labelled' in f and 'missing' in f: aa.require(f['rate_labelled']['denominator']==n-f['missing']['missing_rows'],'LABELLED_DENOMINATOR')
    if 'rate_all' in f and 'rate_labelled' in f: aa.require(f['rate_all']['positives']==f['rate_labelled']['positives'],'RATE_COVERAGE')

