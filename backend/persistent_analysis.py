"""Explicit deterministic mode for the existing owned investigation journal.

Trusted backend composition only. No new public tool, model, worker, table or
schema migration. One DATA lease per advance, one atomic evidence/step commit.
"""
from dataclasses import asdict
import hashlib
import json
import time

try:
    from . import autonomous_analysis as aa, verified_answers
except ImportError:
    import autonomous_analysis as aa, verified_answers

PREFIX = 'Deterministic: '
ADAPTIVE_PREFIX = 'Adaptive: '
ADAPTIVE_TOOL_VERSION = 'verified-analysis.v4-adaptive'
TOOL = 'verified_analysis'
TOOL_VERSION = 'verified-analysis.v1'
EXPANDED_TOOL_VERSION = 'verified-analysis.v2'
MAX_PLAN_BYTES = 16384
MAX_SECONDS = 60


def requested(objective):
    return isinstance(objective, str) and objective.startswith((PREFIX,ADAPTIVE_PREFIX))

def adaptive_requested(objective):
    return isinstance(objective,str) and objective.startswith(ADAPTIVE_PREFIX)

def mode_matches(objective, marker):
    return (marker.get('tool')==TOOL and requested(objective) and
            (marker.get('tool_version')==ADAPTIVE_TOOL_VERSION if adaptive_requested(objective)
             else marker.get('tool_version') in (None,TOOL_VERSION,EXPANDED_TOOL_VERSION)))

def _adaptive(objective, frame, scope):
    try:
        from . import adaptive_journal
    except ImportError:
        import adaptive_journal
    return adaptive_journal.Session(objective,frame,scope)


def tool_version(plan):
    return EXPANDED_TOOL_VERSION if plan.kind in aa.EXPANDED_KINDS else TOOL_VERSION


def proposal(plan, objective, ordinal):
    step = plan.steps[ordinal]
    p = {'intent':'run_tool','tool':TOOL,
            'columns':[c for c in (step.measure,step.group_by) if c is not None],
            'reason':'Execute a verified deterministic analytical step.',
            'objective':objective,'plan':json.loads(aa.canonical(asdict(plan))), 'ordinal':ordinal}
    # v1 journal proposals must remain byte/shape compatible. Only new kinds
    # bind the expanded receipt version in their persisted plan.
    if plan.kind in aa.EXPANDED_KINDS:
        p['tool_version'] = EXPANDED_TOOL_VERSION
    return p


def prepare(objective, frame, scope=None):
    aa.require(requested(objective), 'MODE')
    if adaptive_requested(objective):return _adaptive(objective,frame,scope).proposal({})
    plan = aa.compile_objective(objective[len(PREFIX):],frame)
    p = proposal(plan,objective,0)
    aa.require(len(aa.canonical(p)) <= MAX_PLAN_BYTES,'PLAN_LIMIT')
    return p


def selected(state):
    steps = state.get('steps',[])
    return bool(steps and steps[0]['proposal'].get('tool') == TOOL)


def _run(con, run_id):
    return con.execute('''SELECT r.*, i.objective, i.project_id AS inv_project,
        i.dataset_version AS inv_version, q.current_version
        FROM odin_runs r JOIN investigations_v1 i ON i.id=r.investigation_id
        JOIN quality_state q ON q.project_id=r.project_id WHERE r.id=?''',(run_id,)).fetchone()


def _journal(con, run_id):
    return [dict(r) for r in con.execute('SELECT * FROM odin_run_steps WHERE run_id=? ORDER BY ordinal LIMIT 9',(run_id,))]


def _fresh(row):
    return (row is not None and row['project_id']==row['inv_project'] and
            row['dataset_version']==row['inv_version']==row['current_version'])


def _finish(con, storage, run_id, status, reason):
    con.execute("UPDATE odin_runs SET status=?,stop_reason=?,last_error=NULL,updated_at=? WHERE id=? AND status='running'",
                (status,reason,storage.now(),run_id))


def _stop(storage, run_id, reason):
    with storage.connect() as con:
        con.execute('BEGIN IMMEDIATE')
        row = _run(con,run_id)
        if row is not None and row['status']=='running':
            _finish(con,storage,run_id,'needs_review' if _fresh(row) else 'stale',reason if _fresh(row) else 'STALE_SCOPE')
    return False


def _payload(scope, plan, ordinal, receipt):
    body={'scope':asdict(scope),'objective_kind':plan.kind,'ordinal':ordinal,**receipt}
    return {**body,'evidence_id':hashlib.sha256(aa.canonical(body)).hexdigest()}


def _prior(con, row, plan, journal, scope):
    aa.require(0<len(journal)<=min(row['max_steps'],len(plan.steps)),'JOURNAL_LIMIT')
    completed=[]
    for n,s in enumerate(journal):
        expected=proposal(plan,row['objective'],n)
        aa.require(s['id']==f"{row['id']}:{n}" and s['ordinal']==n and s['intent']=='run_tool' and
                   len(s['proposal'].encode())<=MAX_PLAN_BYTES and json.loads(s['proposal'])==expected,'JOURNAL_DRIFT')
        if s['status']=='proposed':
            aa.require(n==len(journal)-1 and s['evidence_id'] is None,'PENDING_DRIFT')
            return completed
        aa.require(s['status']=='completed' and isinstance(s['evidence_id'],str),'JOURNAL_STATUS')
        e=con.execute('SELECT * FROM evidence_v1 WHERE id=?',(s['evidence_id'],)).fetchone()
        aa.require(e is not None and e['investigation_id']==row['investigation_id'] and
                   e['operation']==TOOL and e['tool_version']==tool_version(plan) and e['status']=='completed' and
                   e['dataset_version']==scope.version and e['execution_key']==s['id'] and
                   len(e['params'].encode())<=MAX_PLAN_BYTES and json.loads(e['params'])==asdict(plan.steps[n]) and
                   len(e['result'].encode())<=aa.MAX_RESULT_BYTES,'RECEIPT_SCOPE')
        data=json.loads(e['result'])
        receipt=aa.checked(plan.steps[n],data)
        aa.require(data==_payload(scope,plan,n,receipt),'RECEIPT_DIGEST')
        completed.append(data)
    raise aa.Refused('NO_PENDING_STEP')


def plan_execute(frame,scope,step):
    try:
        from . import adaptive_reasoning
    except ImportError:
        import adaptive_reasoning
    return adaptive_reasoning.execute(frame,scope,step)


def advance(run_id, *, storage, quality, lifecycle, deadline, clock=time.monotonic):
    """Trusted synchronous DATA callback. False means stop; True means next step.

    Existing supervisor owns the lease and worker identity. Read-only computation
    occurs outside the SQLite writer transaction; the final version/status and
    exact journal comparison fence publication. Cancellation is cooperative.
    """
    try:
        if clock()>=deadline:return _stop(storage,run_id,'DEADLINE')
        with storage.connect() as con:
            con.execute('BEGIN')
            row=_run(con,run_id)
            if row is None or row['status']!='running':return False
            row=dict(row)
            journal=_journal(con,run_id)
        if not _fresh(row):return _stop(storage,run_id,'STALE_SCOPE')
        scope=aa.Scope(row['project_id'],row['dataset_version'])
        frame,version=quality.current_data(scope.project_id)
        if version!=scope.version:return _stop(storage,run_id,'STALE_SCOPE')
        aa.require(requested(row['objective']),'MODE')
        adaptive=adaptive_requested(row['objective'])
        plan=_adaptive(row['objective'],frame,scope) if adaptive else aa.compile_objective(row['objective'][len(PREFIX):],frame)
        prior_for=lambda con:plan.prior(con,row,journal) if adaptive else _prior(con,row,plan,journal,scope)
        with storage.connect() as con:
            con.execute('BEGIN')
            current=_run(con,run_id)
            if current is None or current['status']!='running':return False
            aa.require(_fresh(current),'STALE_SCOPE')
            aa.require(dict(current)==row and _journal(con,run_id)==journal,'RUN_DRIFT')
            prior=prior_for(con)
        n=len(prior)
        aa.require(n<len(plan.steps) and n<row['max_steps'],'STEP_BUDGET')
        if clock()>=deadline:return _stop(storage,run_id,'DEADLINE')
        if adaptive:
            key,step=plan.step(prior)
            item=plan.receipt(prior,step,plan_execute(frame,scope,step))
            staged=plan.stage(prior,key,item)
            complete=plan.complete(staged)
            version_id=ADAPTIVE_TOOL_VERSION
            reason=plan.reason(staged)
        else:
            step=plan.steps[n]
            result=aa.checked(step,aa.execute_step(frame,scope,step))
            item=_payload(scope,plan,n,result)
            all_evidence=[*prior,item]
            aa.require(len(aa.canonical(all_evidence))<=aa.MAX_RESULT_BYTES,'EVIDENCE_LIMIT')
            complete=n+1==len(plan.steps)
            if complete:aa.coverage(plan,all_evidence)
            version_id=tool_version(plan)
            reason='OBJECTIVE_COVERAGE_VERIFIED'
        with storage.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            current=_run(con,run_id)
            if current is None or current['status']!='running':return False
            if not _fresh(current):
                _finish(con,storage,run_id,'stale','STALE_SCOPE');return False
            if clock()>=deadline:
                _finish(con,storage,run_id,'needs_review','DEADLINE');return False
            lifecycle.require_active_for_write(con,scope.project_id)
            aa.require(dict(current)==row and _journal(con,run_id)==journal and
                       prior_for(con)==prior,'PUBLICATION_DRIFT')
            sid=journal[-1]['id'];eid=storage.uid();now=storage.now()
            con.execute('''INSERT INTO evidence_v1
                (id,investigation_id,operation,params,result,dataset_version,tool_version,status,created_at,execution_key)
                VALUES (?,?,?,?,?,?,?,?,?,?)''',(eid,row['investigation_id'],TOOL,aa.canonical(asdict(step)).decode(),
                aa.canonical(item).decode(),scope.version,version_id,'completed',now,sid))
            changed=con.execute("UPDATE odin_run_steps SET status='completed',evidence_id=? WHERE id=? AND status='proposed'",(eid,sid))
            aa.require(changed.rowcount==1,'STEP_OWNERSHIP')
            con.execute("UPDATE investigations_v1 SET status='needs_review',updated_at=? WHERE id=?",(now,row['investigation_id']))
            if complete:
                _finish(con,storage,run_id,'ready_for_review',reason);return False
            if n+1>=row['max_steps']:
                _finish(con,storage,run_id,'needs_review','STEP_BUDGET');return False
            next_proposal=plan.proposal(staged) if adaptive else proposal(plan,row['objective'],n+1)
            con.execute('INSERT INTO odin_run_steps VALUES (?,?,?,?,?,?,?,?)',
                        (f'{run_id}:{n+1}',run_id,n+1,'run_tool',aa.canonical(next_proposal).decode(),'proposed',None,now))
            return True
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        # Known refusal only; transaction context rolls back before this point.
        # Unexpected database/host failures escape and block the DATA lease.
        return _stop(storage,run_id,str(exc)[:120] if isinstance(exc,aa.Refused) else 'REGISTRY_OR_EVIDENCE_REFUSED')
