"""Host-owned adaptive typed semantic composition; no storage/model."""
from dataclasses import asdict,dataclass
import re,json,math
import pandas as pd
try:
    from . import adaptive_policy as old, autonomous_analysis as aa, verified_answers as va, analytics, explore_filters, column_intelligence, semantic_profile, target_timing_review
except ImportError:
    import adaptive_policy as old, autonomous_analysis as aa, verified_answers as va, analytics, explore_filters, column_intelligence, semantic_profile, target_timing_review

VERSION='verified-analysis.v4-adaptive'
FIELD=aa.FIELD
RATE=re.compile(rf'Investigate the rate of {FIELD} = {FIELD} by {FIELD} using (all|labelled) rows',re.I)
SENTINEL=re.compile(rf'Investigate whether ("[^"\r\n]{{1,200}}"|-?\d{{1,12}}(?:\.\d{{1,8}})?) in {FIELD} is a special code associated with {FIELD} = {FIELD}',re.I)
TIMING=re.compile(rf'Review prediction timing for {FIELD}(?: ((?:before|after|at|unknown) [^;\r\n]{{1,200}}); label source: ([^;\r\n]{{1,200}}))?',re.I)
NEW={'grouped_rate','sentinel_review','prediction_timing_review'}
@dataclass(frozen=True)
class SentinelStep(aa.Step):
    token: str|int|float=None
@dataclass(frozen=True)
class TimingStep(aa.Step):
    moment:str|None=None
    label_source:str|None=None

def context(s): return None if s.moment is None else {'prediction_moment':s.moment,'label_source':s.label_source}
def analysis(s):
    a={'operation':s.operation,'measure':s.measure}
    if s.operation=='grouped_rate': a.update(group_by=s.group_by,label=s.label,denominator=s.denominator)
    elif s.operation=='sentinel_review': a.update(group_by=s.group_by,token=s.token,label=s.label)
    else: a['context']=context(s)
    return a

def ground(frame,q):
    aa.require(isinstance(frame,pd.DataFrame) and len(frame)>0 and 0<len(frame.columns)<=100 and frame.columns.is_unique and all(type(c) is str and 0<len(c)<=200 for c in frame.columns),'EMPTY_OR_SCHEMA')
    return _ground(frame,q)

def syntax(q):
    """Pure report-time syntax reconstruction; never authorises live fields."""
    return _ground(None,q)

def _ground(frame,q):
    aa.require(type(q) is str and 0<len(q)<=900,'OBJECTIVE_LIMIT')
    q=q.strip().rstrip('?.').strip(); ov=aa.Step('overview','What is the dataset overview?')
    x=RATE.fullmatch(q)
    if x:
        m,label,g,d=x.groups(); d='all_rows' if d.lower()=='all' else 'labelled'; aa.require(m!=g and (frame is None or (m in frame and g in frame and frame[g].nunique(dropna=True)<=explore_filters.MAX_CATEGORIES)),'COLUMN_SCOPE')
        rateq=f'Percentage of all rows with "{m}" = "{label}"' if d=='all_rows' else f'Percentage of labelled "{m}" equal "{label}"'
        return 'grouped_rate',{'overview':ov,'rate':aa.Step('rate',rateq,m,label=label,denominator=d),'group_rate':aa.Step('grouped_rate',q,m,g,label,d)},True
    x=SENTINEL.fullmatch(q)
    if x:
        raw,m,g,label=x.groups(); token=raw[1:-1] if raw.startswith('"') else float(raw) if '.' in raw else int(raw)
        aa.require(m!=g and (frame is None or (m in frame and g in frame and (type(token) is str or aa._numeric(frame,m)))),'SENTINEL_SCOPE')
        return 'sentinel_review',{'overview':ov,'sentinel':SentinelStep('sentinel_review',q,m,g,label,token=token)},True
    x=TIMING.fullmatch(q)
    if x:
        m,moment,source=x.groups(); aa.require(frame is None or m in frame,'COLUMN_SCOPE')
        return 'prediction_timing_review',{'overview':ov,'timing':TimingStep('prediction_timing_review',q,m,moment=moment,label_source=source)},True
    if aa.DISTRIBUTION.fullmatch(q) or aa.RELATIONSHIP.fullmatch(q):
        p=aa.compile_objective(q,frame) if frame is not None else aa._objective_plan(q,lambda c:True,lambda c:True)
        return p.kind,{'overview':p.steps[0],'expanded':p.steps[1]},True
    return old.ground(frame,q) if frame is not None else old.syntax(q)

def grouped_rate(frame,s):
    series=frame[s.measure]; label,positive=va._label_mask(series,'"'+s.label+'"'); aa.require(label==s.label,'LABEL_SCOPE')
    named=frame[s.group_by].notna(); group=analytics.category_labels(frame.loc[named,s.group_by]); labelled=series.notna()
    def row(key,mask):
        n=int(mask.sum()); l=int((labelled&mask).sum()); p=int((positive&mask).sum()); d=n if s.denominator=='all_rows' else l
        return {'group':key,'matching_rows':n,'labelled_rows':l,'positives':p,'denominator':d,'percent':round(100*p/d,4) if d else None}
    labels=sorted(group.unique(),key=lambda x:(x.casefold(),x)); groups=[]
    for key in labels:
        mask=pd.Series(False,index=frame.index); mask.loc[named]=group.eq(key).to_numpy(); groups.append(row(key,mask))
    return {'groups':groups,'blank_group':row(None,~named)}

def execute(frame,scope,s):
    if s.operation not in NEW: return aa.execute_step(frame,scope,s)
    if s.operation=='grouped_rate': f=grouped_rate(frame,s)
    elif s.operation=='sentinel_review':
        series=frame[s.measure]; token_mask=series.notna() & series.eq(s.token); _,other=va._label_mask(frame[s.group_by],'"'+s.label+'"'); n=len(frame); a=int(token_mask.sum()); b=int(other.sum()); c=int((token_mask&other).sum())
        meta=next(x for x in column_intelligence.overview(frame,scope.version)['columns'] if x['name']==s.measure); profile=semantic_profile.overview(frame,scope.version)
        f={'rows':n,'literal_missing':int(series.isna().sum()),'token_count':a,'other_count':b,'cooccurrence':c,'token_only':a-c,'other_only':b-c,'neither':n-a-b+c,'state':'hypothesis','meaning_confirmed':False,'data_changed':False,'metadata':{k:meta[k] for k in ('dtype','role','missing','unique','rows')},'domain':profile['domain'],'grain':profile['grain']}
    else: f=target_timing_review.review_prediction_context(frame.columns,s.measure,context(s))
    return {'analysis':analysis(s),'facts':f}

def checked(s,result):
    if s.operation not in NEW: return aa.checked(s,result)
    a,f=result['analysis'],result['facts']; aa.require(a==analysis(s) and type(f) is dict,'PLAN_DRIFT')
    if s.operation=='grouped_rate':
        aa.require(set(f)=={'groups','blank_group'} and type(f['groups']) is list and len(f['groups'])<=24,'GROUP_FACTS'); seen=set()
        for i,r in enumerate([*f['groups'],f['blank_group']]):
            aa.require(set(r)=={'group','matching_rows','labelled_rows','positives','denominator','percent'} and all(aa.count(r[k]) for k in ('matching_rows','labelled_rows','positives','denominator')),'GROUP_RATE_SHAPE')
            g=r['group']; aa.require((type(g) is str if i<len(f['groups']) else g is None) and g not in seen,'GROUP_IDENTITY'); seen.add(g)
            aa.require(r['positives']<=r['labelled_rows']<=r['matching_rows'] and r['denominator']==r['matching_rows' if s.denominator=='all_rows' else 'labelled_rows'] and aa.percentage(r['percent'],r['positives'],r['denominator']),'GROUP_RATE_COUNTS')
    elif s.operation=='sentinel_review':
        nums=('rows','literal_missing','token_count','other_count','cooccurrence','token_only','other_only','neither'); aa.require(set(f)==set(nums)|{'state','meaning_confirmed','data_changed','metadata','domain','grain'} and all(aa.count(f[k]) for k in nums),'SENTINEL_FACTS')
        aa.require(f['state']=='hypothesis' and f['meaning_confirmed'] is False and f['data_changed'] is False and f['literal_missing']+f['token_count']<=f['rows'] and f['cooccurrence']+f['token_only']==f['token_count'] and f['cooccurrence']+f['other_only']==f['other_count'] and sum(f[k] for k in ('cooccurrence','token_only','other_only','neither'))==f['rows'] and f['metadata']['missing']==f['literal_missing'] and f['metadata']['rows']==f['rows'] and f['domain']['state'] in ('hypothesis','unknown') and f['grain']['state'] in ('hypothesis','unknown'),'SENTINEL_COVERAGE')
    else:
        aa.require(set(f)=={'status','verification','timing_cue','label_cue','header_flags','header_review_incomplete','questions','note','safe_to_train_automatically'} and f['safe_to_train_automatically'] is False and f['verification']=='unverified_user_text_and_header_clues' and f['status']==('context_missing' if context(s) is None else 'needs_human_review') and type(f['header_flags']) is list and len(f['header_flags'])<=5 and all(x['basis']=='header_name_only' for x in f['header_flags']) and len(f['questions'])==3,'TIMING_ADVICE_ONLY')
    return {'analysis':a,'facts':f}

def coverage(frame,steps,done):
    old.crosscheck(frame,steps,done); f={k:v['facts'] for k,v in done.items()}; n=len(frame) if frame is not None else f['overview']['rows']
    if 'expanded' in f:
        aa.require(f['expanded']['matching_rows']==n,'EXPANDED_POPULATION')
        if steps['expanded'].operation=='pairwise_correlation': aa.require(f['expanded']['r'] is not None,'UNASSESSABLE_CORRELATION')
    if 'rate' in f:
        s=steps['rate']; d=f['rate']['denominator']
        aa.require(d==n if s.denominator=='all_rows' else 0<d<=n,'RATE_POPULATION')
        if frame is not None and s.denominator=='labelled': aa.require(d==int(frame[s.measure].notna().sum()),'LABELLED_DENOMINATOR')
    if 'group_rate' in f:
        rows=[*f['group_rate']['groups'],f['group_rate']['blank_group']]; s=steps['group_rate']; aa.require(sum(x['matching_rows'] for x in rows)==n and (frame is None or sum(x['labelled_rows'] for x in rows)==int(frame[s.measure].notna().sum())),'GROUP_RATE_POPULATION')
        if 'rate' in f: aa.require(all(sum(x[k] for x in rows)==f['rate'][k] for k in ('positives','denominator')),'GROUP_RATE_RECONCILIATION')
    if 'sentinel' in f: aa.require(f['sentinel']['rows']==n,'SENTINEL_POPULATION')
    if 'timing' in f: aa.require(frame is not None and all(x['column'] in frame and x['column']!=steps['timing'].measure for x in f['timing']['header_flags']),'TIMING_SCOPE')

def bound(frame,scope,objective,kind,steps,explicit):
    return binding_for(old.frame_key(frame),scope,objective,kind,steps,explicit)

def binding_for(frame_digest,scope,objective,kind,steps,explicit):
    aa.require(type(frame_digest) is str and re.fullmatch(r'[a-f0-9]{64}',frame_digest),'FRAME_DIGEST')
    return {'scope':asdict(scope),'frame':frame_digest,'goal':old.digest({'objective':objective,'kind':kind,'steps':{k:asdict(v) for k,v in steps.items()},'explicit':explicit}),'version':VERSION}

def proposal(binding,steps,done,explicit):
    ids=old.eligible(steps,done,explicit); aa.require(bool(ids),'NO_PROGRESS')
    ids=sorted(ids); new=any(s.operation in NEW or s.operation in ('pairwise_correlation','numeric_distribution') for s in steps.values())
    k=min(ids,key=lambda x:({'overview':0,'rate':1,'group_rate':2,'expanded':1,'sentinel':1,'timing':1}.get(x,99),x)) if new else old.symbolic(ids,done)
    candidates=[{'id':i,'step':asdict(steps[i])} for i in ids]
    p={'version':VERSION,'binding':binding,'revision':len(done),'prior_digest':old.digest(list(done.values())),'candidate_digest':old.digest(candidates),'action_id':k,'step':asdict(steps[k])}
    aa.require(len(aa.canonical(p))<=16384,'PLAN_LIMIT'); return p

def verify_proposal(p,binding,steps,done,explicit):
    aa.require(aa.canonical(p)==aa.canonical(proposal(binding,steps,done,explicit)),'PROPOSAL_DRIFT'); return steps[p['action_id']]

