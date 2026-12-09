"""Read-only, bounded report projection of journal-linked deterministic receipts.

The original DATA admission proves field types at execution. Reconstruct the
expected grammar without loading data; check all recorded completed steps,
their canonical payload and cross-step counts. A digest is an integrity check,
not a signature against an adversary who can rewrite the entire database.
"""
from dataclasses import asdict
import json
import re

try:
    from . import autonomous_analysis as aa, persistent_analysis as pa
except ImportError:
    import autonomous_analysis as aa, persistent_analysis as pa

TERMINAL = frozenset({'ready_for_review','needs_review','interrupted','failed','cancelled','stale'})
ID = re.compile(r'[a-f0-9]{32}')
LABELS = {
    'rows':'Dataset rows','columns':'Columns','missing_cells':'Missing cells',
    'exact_duplicate_rows':'Exact duplicate rows','missing_rows':'Missing rows',
    'cause':'Cause','value':'Result','matching_rows':'Matching rows',
    'usable_rows':'Usable rows','excluded_rows':'Excluded rows',
    'positives':'Matching positive rows','denominator':'Denominator count','labelled_rows':'Labelled rows',
    'percent':'Percentage (%)','min':'Minimum','q1':'First quartile',
    'median':'Median','q3':'Third quartile','max':'Maximum','mean':'Mean',
    'outliers_by_iqr':'IQR outliers','r':'Correlation coefficient','usable_pairs':'Usable pairs'
}


def _object(pairs):
    out={}
    for key,value in pairs:
        aa.require(key not in out,'DUPLICATE_JSON_KEY')
        out[key]=value
    return out


def _json(raw, limit):
    aa.require(type(raw) is str and len(raw.encode('utf-8'))<=limit,'RECEIPT_LIMIT')
    value=json.loads(raw,object_pairs_hook=_object)
    aa.require(type(value) is dict and len(aa.canonical(value))<=limit,'RECEIPT_SHAPE')
    return value


def _same(left,right):
    return aa.canonical(left)==aa.canonical(right)


def _prefix_counts(plan, completed):
    rows=completed[0]['facts']['rows']
    for n,item in enumerate(completed[1:],1):
        f=item['facts']
        if 'matching_rows' in f:
            aa.require(f['matching_rows']==rows,'ROW_COVERAGE')
        if 'missing_rows' in f:
            aa.require(f['missing_rows']<=rows,'MISSING_COVERAGE')
        if plan.kind=='denominator_comparison' and n>=2:
            missing=completed[1]['facts']['missing_rows']
            aa.require(f['denominator']==(rows if n==2 else rows-missing),'DENOMINATOR_COVERAGE')
    if len(completed)==len(plan.steps):
        aa.coverage(plan,completed)


def project(con, pid, evidence_id):
    """Return one typed immutable projection or raise a known refusal.

    Caller owns a read transaction or the existing report save transaction.
    No writes, DATA access, provider calls or materialisation.
    """
    aa.require(type(evidence_id) is str and ID.fullmatch(evidence_id),'EVIDENCE_ID')
    row=con.execute("""SELECT e.id,e.investigation_id,e.dataset_version,e.status,e.operation,
        e.execution_key,e.tool_version,e.created_at,
        CASE WHEN length(CAST(i.objective AS BLOB))<=4096 THEN i.objective END AS objective,
        i.project_id,i.dataset_version AS inv_version
        FROM evidence_v1 e JOIN investigations_v1 i ON i.id=e.investigation_id
        WHERE e.id=? AND i.project_id=? AND e.operation=?""",(evidence_id,pid,pa.TOOL)).fetchone()
    aa.require(row is not None and row['status']=='completed' and pa.requested(row['objective']),'EVIDENCE_SCOPE')
    version=row['dataset_version']
    aa.require(aa.count(version) and row['inv_version']==version and
               con.execute('SELECT 1 FROM quality_versions WHERE project_id=? AND version=?',(pid,version)).fetchone() is not None,
               'DATASET_VERSION')
    run=con.execute('SELECT * FROM odin_runs WHERE investigation_id=? AND project_id=?',(row['investigation_id'],pid)).fetchone()
    aa.require(run is not None and run['dataset_version']==version and run['status'] in TERMINAL
               and type(run['id']) is str and ID.fullmatch(run['id'])
               and type(run['max_steps']) is int and 1<=run['max_steps']<=aa.MAX_STEPS,'RUN_SCOPE')
    objective=row['objective']
    if pa.adaptive_requested(objective):
        return _adaptive_project(con,pid,row,run,evidence_id)
    # No schema is invented or materialised. The persisted journal was produced
    # by the live compiler; reconstruct syntax and validate against its receipts.
    plan=aa._objective_plan(objective[len(pa.PREFIX):],lambda c: True,lambda c: True)
    aa.require(row['tool_version']==pa.tool_version(plan),'TOOL_VERSION')
    journal=con.execute("""SELECT id,ordinal,intent,status,evidence_id,
        CASE WHEN length(CAST(proposal AS BLOB))<=? THEN proposal END AS proposal
        FROM odin_run_steps WHERE run_id=? ORDER BY ordinal LIMIT 9""",
        (pa.MAX_PLAN_BYTES,run['id'])).fetchall()
    aa.require(0<len(journal)<=min(run['max_steps'],len(plan.steps)),'JOURNAL_LIMIT')
    completed=[]; selected=None; seen=set()
    for n,step in enumerate(journal):
        aa.require(step['id']==f"{run['id']}:{n}" and step['ordinal']==n and step['intent']=='run_tool'
                   and _same(_json(step['proposal'],pa.MAX_PLAN_BYTES),pa.proposal(plan,objective,n)),'JOURNAL_DRIFT')
        if step['status']=='proposed':
            aa.require(n==len(journal)-1 and step['evidence_id'] is None,'PENDING_DRIFT')
            break
        ident=step['evidence_id']
        aa.require(step['status']=='completed' and type(ident) is str and ID.fullmatch(ident) and ident not in seen,'JOURNAL_STATUS')
        seen.add(ident)
        e=con.execute("""SELECT id,investigation_id,operation,dataset_version,tool_version,status,execution_key,
            CASE WHEN length(CAST(params AS BLOB))<=? THEN params END AS params,
            CASE WHEN length(CAST(result AS BLOB))<=? THEN result END AS result
            FROM evidence_v1 WHERE id=?""",(pa.MAX_PLAN_BYTES,aa.MAX_RESULT_BYTES,ident)).fetchone()
        aa.require(e is not None and e['investigation_id']==row['investigation_id'] and e['operation']==pa.TOOL
                   and e['dataset_version']==version and e['tool_version']==pa.tool_version(plan)
                   and e['status']=='completed' and e['execution_key']==step['id'],'RECEIPT_SCOPE')
        params=_json(e['params'],pa.MAX_PLAN_BYTES)
        data=_json(e['result'],aa.MAX_RESULT_BYTES)
        aa.require(_same(params,asdict(plan.steps[n])),'PARAMETERS')
        expected=pa._payload(aa.Scope(pid,version),plan,n,aa.checked(plan.steps[n],data))
        aa.require(_same(data,expected),'RECEIPT_DIGEST')
        completed.append(data)
        if ident==evidence_id:
            aa.require(row['execution_key']==step['id'],'EXECUTION_KEY')
            selected=(n,params,data)
    aa.require(selected is not None and len(aa.canonical(completed))<=aa.MAX_RESULT_BYTES,'EVIDENCE_LIMIT')
    _prefix_counts(plan,completed)
    full=len(completed)==len(plan.steps)
    aa.require((run['status']=='ready_for_review')==full and
               (not full or run['stop_reason']=='OBJECTIVE_COVERAGE_VERIFIED'),'COMPLETION_DRIFT')
    return _render(row,run,objective,version,selected,full,len(completed),len(plan.steps))


def _render(row,run,objective,version,selected,full,completed_count,planned_count):
    n,params,data=selected
    f=data['facts'];a=data['analysis'];op=a['operation']
    summary={'Analytical operation':op,'Investigation coverage':'Complete plan' if full else 'Partial investigation',
             'Completed steps':completed_count,'Planned steps':planned_count,'Step number':n+1,
             'Run status':run['status'],'Receipt SHA-256':data['evidence_id'],'Investigation ID':row['investigation_id'],
             'Run ID':run['id']}
    for key,label in (('measure','Measure'),('group_by','Other field'),('method','Method'),
                      ('denominator','Denominator choice'),('filter_value','Matching label')):
        if a.get(key) is not None:summary[label]=a[key]
    if op=='grouped_rate':summary['Matching label']=a['label']
    records=[]
    if 'groups' in f:
        for group in [*f['groups'],f['blank_group']]:
            # Refuse rather than truncate a category that cannot fit a bounded exhibit.
            aa.require(group['group'] is None or len(group['group'])<=200,'REPORT_GROUP_LABEL_LIMIT')
            records.append({'Group':('Value: '+group['group']) if group['group'] is not None else '(Blank grouping value)',
                            **{LABELS[k]:v if v is not None else 'Unavailable' for k,v in group.items() if k!='group'}})
        summary['Saved groups']=len(f['groups'])
        summary['Blank group included']='Yes'
    else:
        for k,v in f.items():
            summary[LABELS[k]] = ('Unknown from dataset alone' if k=='cause' else 'Unavailable') if v is None else v
    note='Verified descriptive step; '+('all planned steps were verified.' if full else 'the investigation is partial; do not infer completion.')
    if op=='pairwise_correlation':note+=' Pairwise complete observations only; unavailable is not zero. Correlation is not causation or prediction.'
    elif op=='numeric_distribution':note+=' Missing/non-finite observations excluded; IQR outliers are not necessarily errors and were not removed.'
    elif op in ('missingness','grouped_missingness'):note+=' Missingness alone cannot identify its cause.'
    result={'summary':summary,'data':records,'note':note}
    return {'id':row['id'],'investigation_id':row['investigation_id'],'objective':objective,
            'dataset_version':version,'operation':pa.TOOL,'params':params,'result':result,
            'tool_version':row['tool_version'],'computed_at':row['created_at'],
            'source_receipt_sha256':data['evidence_id']}


def _adaptive_project(con,pid,row,run,evidence_id):
    """Full bounded journal validation; no data reload or numerical recomputation."""
    try:
        from . import adaptive_journal as aj
    except ImportError:
        import adaptive_journal as aj
    objective=row['objective'];version=row['dataset_version']
    aa.require(row['tool_version']==aj.VERSION,'TOOL_VERSION')
    journal=con.execute("""SELECT id,ordinal,intent,status,evidence_id,
        CASE WHEN length(CAST(proposal AS BLOB))<=? THEN proposal END AS proposal
        FROM odin_run_steps WHERE run_id=? ORDER BY ordinal LIMIT 9""",
        (pa.MAX_PLAN_BYTES,run['id'])).fetchall()
    aa.require(0<len(journal)<=run['max_steps'],'JOURNAL_LIMIT')
    session=aj.Session.from_saved(objective,aa.Scope(pid,version),_json(journal[0]['proposal'],pa.MAX_PLAN_BYTES))
    done={};selected=None;seen=set()
    for n,s in enumerate(journal):
        aa.require(s['id']==f"{run['id']}:{n}" and s['ordinal']==n and s['intent']=='run_tool'
                   and _same(_json(s['proposal'],pa.MAX_PLAN_BYTES),session.proposal(done)),'JOURNAL_DRIFT')
        if s['status']=='proposed':
            aa.require(n==len(journal)-1 and s['evidence_id'] is None,'PENDING_DRIFT')
            break
        ident=s['evidence_id']
        aa.require(s['status']=='completed' and type(ident) is str and ID.fullmatch(ident) and ident not in seen,'JOURNAL_STATUS')
        seen.add(ident)
        e=con.execute("""SELECT id,investigation_id,operation,dataset_version,tool_version,status,execution_key,
            CASE WHEN length(CAST(params AS BLOB))<=? THEN params END AS params,
            CASE WHEN length(CAST(result AS BLOB))<=? THEN result END AS result
            FROM evidence_v1 WHERE id=?""",(pa.MAX_PLAN_BYTES,aa.MAX_RESULT_BYTES,ident)).fetchone()
        key,step=session.step(done)
        aa.require(e is not None and e['investigation_id']==row['investigation_id'] and e['operation']==pa.TOOL
                   and e['dataset_version']==version and e['tool_version']==aj.VERSION
                   and e['status']=='completed' and e['execution_key']==s['id'],'RECEIPT_SCOPE')
        params=_json(e['params'],pa.MAX_PLAN_BYTES);data=_json(e['result'],aa.MAX_RESULT_BYTES)
        aa.require(_same(params,asdict(step)),'PARAMETERS')
        item=session.receipt(done,step,data)
        aa.require(_same(data,item),'RECEIPT_DIGEST')
        done=session.stage(done,key,item)
        if ident==evidence_id:
            aa.require(row['execution_key']==s['id'],'EXECUTION_KEY')
            selected=(n,params,data)
    aa.require(selected is not None,'EVIDENCE_SCOPE')
    full=session.complete(done)
    aa.require((run['status']=='ready_for_review')==full and
               (not full or run['stop_reason']==session.reason(done)),'COMPLETION_DRIFT')
    planned=len(aj.policy.obligations(session.steps,done,session.explicit))
    return _render(row,run,objective,version,selected,full,len(done),planned)
