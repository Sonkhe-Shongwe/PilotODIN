"""Pure adapter for the existing owned DATA journal. No new storage or worker."""
from dataclasses import asdict
import json
try:
    from . import adaptive_reasoning as core, adaptive_policy as policy, autonomous_analysis as aa
except ImportError:
    import adaptive_reasoning as core, adaptive_policy as policy, autonomous_analysis as aa

PREFIX='Adaptive: '
VERSION=core.VERSION
TOOL='verified_analysis'
MAX_PLAN_BYTES=16384

def _unique(pairs):
    out={}
    for k,v in pairs:
        aa.require(k not in out,'DUPLICATE_JSON_KEY');out[k]=v
    return out

def _json(raw):
    value=json.loads(raw,object_pairs_hook=_unique)
    aa.require(type(value) is dict,'JOURNAL_SHAPE');return value

class Session:
    def __init__(self, objective, frame, scope):
        aa.require(type(objective) is str and objective.startswith(PREFIX),'MODE')
        aa.require(type(scope) is aa.Scope and type(scope.project_id) is str and 0<len(scope.project_id)<=128 and type(scope.version) is int and scope.version>=0,'SCOPE')
        self.objective=objective; self.frame=frame; self.scope=scope
        q=objective[len(PREFIX):]
        self.kind,self.steps,self.explicit=core.ground(frame,q)
        self.binding=core.bound(frame,scope,q,self.kind,self.steps,self.explicit)

    @classmethod
    def from_saved(cls,objective,scope,first):
        """Reconstruct report syntax without a frame or calculator invocation.
        The frame digest is a historical host binding, not fresh data verification.
        """
        aa.require(type(objective) is str and objective.startswith(PREFIX),'MODE')
        q=objective[len(PREFIX):]
        self=cls.__new__(cls)
        self.objective=objective;self.scope=scope;self.frame=None
        self.kind,self.steps,self.explicit=core.syntax(q)
        aa.require(not any(s.operation in ('sentinel_review','prediction_timing_review') for s in self.steps.values()),'ADVISORY_NOT_REPORT_EVIDENCE')
        self.binding=core.binding_for(first['adaptive']['binding']['frame'],scope,q,self.kind,self.steps,self.explicit)
        aa.require(aa.canonical(first)==aa.canonical(self.proposal({})),'INITIAL_PROPOSAL_DRIFT')
        return self

    def proposal(self, done):
        p=core.proposal(self.binding,self.steps,done,self.explicit)
        out={'intent':'run_tool','tool':TOOL,'tool_version':VERSION,'objective':self.objective,'ordinal':len(done),'adaptive':p,'manifest':{'kind':self.kind,'steps':{k:asdict(v) for k,v in self.steps.items()},'explicit':self.explicit},'columns':[c for c in (self.steps[p['action_id']].measure,self.steps[p['action_id']].group_by) if c is not None],'reason':'Execute a verified adaptive read-only analytical step.'}
        aa.require(len(aa.canonical(out))<=MAX_PLAN_BYTES,'PLAN_LIMIT')
        return out

    def step(self, done):
        p=self.proposal(done)['adaptive']
        return p['action_id'],core.verify_proposal(p,self.binding,self.steps,done,self.explicit)

    def receipt(self, done, step, data):
        body={'scope':asdict(self.scope),'objective_kind':self.kind,'ordinal':len(done),**core.checked(step,data)}
        return {**body,'evidence_id':policy.digest(body)}

    def stage(self, done, key, item):
        staged={**done,key:item}
        aa.require(len(aa.canonical(list(staged.values())))<=aa.MAX_RESULT_BYTES,'EVIDENCE_LIMIT')
        core.coverage(self.frame,self.steps,staged)
        return staged

    def complete(self, done):
        return policy.obligations(self.steps,done,self.explicit)==set(done)

    def reason(self, done):
        return 'NO_ASSOCIATION_ASSESSABLE' if self.kind=='missingness_association' and 'group_missing' not in done else 'OBJECTIVE_COVERAGE_VERIFIED'

    def prior(self, con, row, journal):
        aa.require(type(row['max_steps']) is int and 0<len(journal)<=row['max_steps']<=aa.MAX_STEPS,'JOURNAL_LIMIT')
        aa.require(policy.frame_key(self.frame)==self.binding['frame'],'STALE_FRAME')
        done={}
        for n,s in enumerate(journal):
            expected=self.proposal(done)
            aa.require(s['id']==f"{row['id']}:{n}" and s['ordinal']==n and s['intent']=='run_tool' and len(s['proposal'].encode())<=MAX_PLAN_BYTES and aa.canonical(_json(s['proposal']))==aa.canonical(expected),'JOURNAL_DRIFT')
            if s['status']=='proposed':
                aa.require(n==len(journal)-1 and s['evidence_id'] is None,'PENDING_DRIFT'); return done
            aa.require(s['status']=='completed' and isinstance(s['evidence_id'],str),'JOURNAL_STATUS')
            e=con.execute('SELECT * FROM evidence_v1 WHERE id=?',(s['evidence_id'],)).fetchone()
            key,step=self.step(done)
            aa.require(e is not None and e['investigation_id']==row['investigation_id'] and e['operation']==TOOL and e['tool_version']==VERSION and e['status']=='completed' and e['dataset_version']==self.scope.version and e['execution_key']==s['id'] and len(e['params'].encode())<=MAX_PLAN_BYTES and aa.canonical(_json(e['params']))==aa.canonical(asdict(step)) and len(e['result'].encode())<=aa.MAX_RESULT_BYTES,'RECEIPT_SCOPE')
            data=_json(e['result']); item=self.receipt(done,step,data)
            aa.require(aa.canonical(data)==aa.canonical(item),'RECEIPT_DIGEST')
            done=self.stage(done,key,item)
        raise aa.Refused('NO_PENDING_STEP')
