// PilotODIN continuation validator. Read-only; no network, subprocess, writes or permission grant.
import {readFileSync, realpathSync, statSync} from "node:fs";
import {dirname, resolve, relative, isAbsolute} from "node:path";
import {fileURLToPath} from "node:url";

// Exact live Git fingerprints are checked only when the caller supplies a
// trusted, complete tree at the observed HEAD. Historical refs are intentionally
// excluded; their pinned bytes must be recovered at their historical identity.
function validateLiveReferences(s,blobForPath){
  const errors=[];
  const refs=[
    ...(s.task?.read??[]),
    s.context?.protocol,
    s.context?.phase_accountability?.policy,
    s.phase?.official_score_projection?.owner,
    s.task?.delivery_reform?.directive,
    s.task?.delivery_reform?.roadmap,
    s.task?.documentation_audit
  ];
  for(const ref of refs){
    if(!ref||typeof ref.path!=="string"||!(/^[0-9a-f]{40}$/).test(ref.blob_sha??"")){
      errors.push("Missing or malformed live reference");continue;
    }
    if(blobForPath(ref.path)!==ref.blob_sha)errors.push("Live fingerprint mismatch: "+ref.path);
  }
  return errors;
}

function validateState(s,scoreText,hasPath,blobForPath){
  const errors=[];
  const need=(ok,msg)=>{if(!ok)errors.push(msg)};
  const sha=x=>typeof x==="string"&&/^[0-9a-f]{40}$/.test(x);
  const text=x=>typeof x==="string"&&x.trim().length>0;
  const pair=x=>Array.isArray(x)&&x.length===2&&x.every(Number.isSafeInteger)&&x[0]>=0&&x[1]>0&&x[0]<=x[1];
  const taskStates=["READY","PREPARED","IN_PROGRESS","PUBLISHED","VERIFYING","BLOCKED","CLOSED"];
  const opStates=["NONE","PREPARED","ISSUED","UNKNOWN","RECONCILED"];
  const uncertain=x=>["ISSUED","UNKNOWN"].includes(x);
  const object=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
  if(!object(s))return ["State must be an object"];
  try {
    need(s.schema_version===2,"Unsupported schema version");
    need(s.repository.name==="Sonkhe-Shongwe/PilotODIN"&&s.repository.branch==="feature/live-dev-workspace-20261023","Repository or branch mismatch");
    need(sha(s.checkpoint.parent_sha)&&sha(s.checkpoint.previous_snapshot_sha)&&text(s.checkpoint.operation_id)&&text(s.checkpoint.scope)&&opStates.includes(s.checkpoint.state),"Invalid checkpoint");
    need(sha(s.product.sha)&&text(s.product.scope)&&Array.isArray(s.product.verification),"Invalid product baseline");
    const runIds=new Set();
    for(const run of s.product.verification){
      need(Number.isSafeInteger(run.run_id)&&run.run_id>0&&!runIds.has(run.run_id)&&run.sha===s.product.sha&&["SUCCESS","FAILURE","CANCELLED","SKIPPED"].includes(run.status)&&text(run.scope),"Invalid/duplicate baseline run or mismatched source");
      runIds.add(run.run_id);
    }
    need(/^P[0-8]$/.test(s.phase.active)&&typeof s.phase.next_phase_authorized==="boolean"&&typeof s.phase.installer_frozen==="boolean"&&typeof s.phase.release_certified==="boolean","Invalid phase state");
    const accountability=s.context?.phase_accountability;
    need(object(accountability)&&accountability.phase===s.phase.active&&object(accountability.policy)&&
      text(accountability.policy.path)&&sha(accountability.policy.blob_sha),"Missing or mismatched phase accountability reference");
    const p=s.phase.source_progress;
    need(["A","B","C","D","total"].every(k=>pair(p[k])),"Invalid source progress");
    need(p.total[0]===p.A[0]+p.B[0]+p.C[0]+p.D[0]&&p.total[1]===p.A[1]+p.B[1]+p.C[1]+p.D[1],"Source progress total mismatch");
    need(pair(s.phase.c5_checklist),"Invalid C5 checklist");
    const proj=s.phase.official_score_projection;
    need(pair([proj.earned,proj.total])&&Array.isArray(proj.open)&&object(proj.owner),"Invalid official projection");
    const match=scoreText.match(/^## P4 engineering scorecard\s*$([\s\S]*?)(?=^## |\s*$)/m);
    // Section extraction uses line slicing rather than the permissive regex end.
    const lines=scoreText.split(/\r?\n/);
    const start=lines.findIndex(x=>x==="## P4 engineering scorecard");
    const end=lines.findIndex((x,i)=>i>start&&/^## /.test(x));
    const rows=lines.slice(start+1,end<0?lines.length:end).map(l=>l.split("|").map(x=>x.trim())).filter(c=>c.length>=6&&/^(Core \d+|R\d+\.\d+)$/.test(c[1])&&/^(0|5)$/.test(c[c.length-2]));
    need(start>=0&&rows.length===proj.total&&new Set(rows.map(c=>c[1])).size===rows.length,"Official scorecard rows missing or duplicate");
    need(rows.filter(c=>c[c.length-2]==="5").length===proj.earned,"Official score projection disagrees with scorecard");
    const open=rows.filter(c=>c[c.length-2]==="0").map(c=>c[1]).sort();
    need(JSON.stringify(open)===JSON.stringify([...proj.open].sort()),"Open official checks disagree with scorecard");
    need(taskStates.includes(s.task.status)&&text(s.task.id)&&text(s.task.scope)&&text(s.task.next_action)&&Array.isArray(s.task.read)&&s.task.read.length>0,"Invalid active task");
    // Optional for historical snapshots; current NEXT forecast is advisory, not authority.
    const forecast=s.task.next_transparency;
    if(forecast!==undefined){
      const positive=x=>Number.isSafeInteger(x)&&x>0;
      const range=x=>Array.isArray(x)&&x.length===2&&x.every(positive)&&x[0]<=x[1];
      need(object(forecast)&&forecast.status==="PLANNING_ONLY"&&sha(forecast.baseline_head)&&text(forecast.reason)&&text(forecast.next_checkpoint)&&text(forecast.official_target),"Invalid NEXT planning record");
      need(forecast.official_nexts===null||positive(forecast.official_nexts),"Invalid official NEXT estimate");
      need(forecast.package_nexts===null||range(forecast.package_nexts),"Invalid package NEXT estimate");
      need(Number.isSafeInteger(forecast.max_immediate_official_points)&&forecast.max_immediate_official_points>=0&&forecast.max_immediate_official_points%5===0&&forecast.max_immediate_official_points<=(proj.total-proj.earned)*5,"Invalid immediate official credit forecast");
      need(forecast.from_earned===proj.earned&&forecast.target_earned===proj.earned+1&&proj.open.includes(forecast.official_target),"Stale NEXT official target; rebase planning after actual credit or remove at closure");
      need(["BASELINE","REDUCED","UNCHANGED","INCREASED","UNFORECASTABLE","REBASED"].includes(forecast.movement),"Invalid NEXT forecast movement");
    }
    if(s.task.status==="BLOCKED")need(text(s.task.blocker)&&["OWNER_DECISION","MISSING_EVIDENCE","MISSING_ACCESS","RECONCILE"].includes(s.task.next_action_kind),"Blocked task must name a decision/evidence/access/reconciliation");
    const ids=new Set();
    for(const op of [s.operation,...s.pending_operations]){
      need(text(op.id)&&!ids.has(op.id)&&opStates.includes(op.state)&&sha(op.starting_sha)&&typeof op.reconcile_before_retry==="boolean","Invalid or duplicate operation");
      ids.add(op.id);
      if(uncertain(op.state))need(op.reconcile_before_retry===true,"Uncertain operation must reconcile before retry");
      if(["PREPARED","ISSUED","UNKNOWN"].includes(op.state)){
        need(text(op.scope)&&text(op.recovery)&&text(op.expected_evidence)&&Array.isArray(op.intended_paths)&&op.intended_paths.length>0&&object(op.authority_ref),"In-flight operation missing write-ahead fields");
      }
      if(op.state==="RECONCILED")need(text(op.outcome)&&object(op.receipt),"Reconciled operation missing outcome/receipt");
    }
    need(Array.isArray(s.pending_runs),"Pending runs not an array");
    for(const run of s.pending_runs){need(Number.isSafeInteger(run.run_id)&&run.run_id>0&&!runIds.has(run.run_id)&&sha(run.sha)&&["QUEUED","IN_PROGRESS","UNKNOWN"].includes(run.status)&&text(run.scope),"Invalid/duplicate pending run");runIds.add(run.run_id)}
    need(Number.isSafeInteger(s.authority.consumed_disarmed_count)&&s.authority.consumed_disarmed_count>=0&&Array.isArray(s.authority.restricted_active)&&Array.isArray(s.authority.forbidden)&&s.authority.forbidden.length>0,"Invalid permission record");
    const approvalIds=new Set();
    for(const a of s.authority.restricted_active){need(text(a.id)&&!approvalIds.has(a.id)&&["APPROVED","ISSUED","UNKNOWN"].includes(a.state)&&sha(a.source_sha)&&text(a.scope)&&object(a.owner_authority_ref)&&typeof a.reconcile_before_retry==="boolean","Invalid/consumed/duplicate active approval");approvalIds.add(a.id);if(uncertain(a.state))need(a.reconcile_before_retry===true,"Uncertain approval must reconcile before retry")}
    need(text(s.unpublished.owner_local)&&Array.isArray(s.unpublished.detached)&&s.unpublished.detached.every(x=>sha(x.sha)&&text(x.scope)),"Invalid unpublished-work record");
    need(sha(s.context.archive.commit)&&Array.isArray(s.context.archive.paths)&&s.context.archive.paths.length>0,"Missing historical snapshot");
    const safePath=p=>text(p)&&p.length<=512&&!p.startsWith("/")&&!p.includes("\\")&&!p.includes(":")&&!p.split("/").some(x=>x===".."||x==="."||!x);
    function walk(x){
      if(Array.isArray(x)){x.forEach(walk);return}
      if(!object(x))return;
      if("path" in x){need(safePath(x.path),"Unsafe reference path");if(safePath(x.path))need(hasPath(x.path),"Missing reference: "+x.path);if("anchor" in x)need(text(x.anchor),"Empty reference anchor")}
      Object.values(x).forEach(walk);
    }
    walk(s);
    // Active detached NI-A paths are not expected in the integrated tree.
    // Exact remote tree verification remains the caller's responsibility.
    if(s.task.ni_a_candidate){
      const ni=s.task.ni_a_candidate;
      need(sha(ni.sha)&&sha(ni.tree)&&Array.isArray(ni.source_assets),"Invalid detached NI-A identity");
      for(const r of ni.source_assets??[])need(!('path' in r)&&safePath(r.upstream_path)&&r.repository===s.repository.name&&r.revision===ni.sha&&sha(r.blob_sha),"Invalid detached NI-A source reference");
    }
    for(const path of s.context.archive.paths)need(safePath(path)&&hasPath(path),"Missing compatibility path: "+path);
    // Owner-adopted 12 December documentation reform: protect the recorded
    // pause and immutable archive navigation; actual Git history verification
    // remains the caller's responsibility. No additional execution grant.
    if(s.context.documentation_reform){
      const reform=s.context.documentation_reform;
      const refs=reform.archived_documents;
      need(Array.isArray(refs)&&refs.length>0&&new Set(refs.map(x=>x.path)).size===refs.length&&
        refs.every(x=>safePath(x.path)&&sha(x.commit)&&sha(x.blob_sha)), "Malformed or duplicate document archive reference");
      const prior=reform.original_state;
      need(object(prior)&&prior.path==="CONTINUATION_STATE.json"&&sha(prior.commit)&&sha(prior.blob_sha),"Missing reform original state identity");
      if(s.task.owner_directed_halt?.status==="OWNER_STOP_DOCUMENTATION_REVIEW"){
        need(s.task.status==="BLOCKED"&&s.task.next_action_kind==="OWNER_DECISION","Owner documentation pause requires blocked task and explicit resumption");
        const p=s.task.fail_fast_preparation;
        if(p)need(p.state==="DETACHED_NOT_EXECUTED"&&sha(p.candidate)&&sha(p.tree)&&!p.activation_sha&&!p.run_id&&
          s.unpublished.detached.some(x=>x.sha===p.candidate),"Paused fail-fast preparation cannot be activated or lose custody");
      }
    }
    if(typeof blobForPath==="function")errors.push(...validateLiveReferences(s,blobForPath));
  }catch(e){errors.push("Malformed state structure: "+String(e.message))}
  return errors;
}

// Compact read-only startup view. Never use this as a substitute for exact
// authority, historical source/evidence or unpublished-work inspection.
function startupProjection(s){
  const t=s.task,h=t.owner_directed_halt,a=s.authority,p=s.product;
  const archive=s.context.latest_compaction;
  return {
    projection:"STARTUP_ONLY_NOT_EXECUTION_AUTHORITY",
    schema_version:s.schema_version,repository:s.repository,checkpoint:s.checkpoint,
    product:{sha:p.sha,scope:p.scope,verification:p.verification,source_candidate:p.source_candidate,
      accepted_evidence:p.accepted_evidence,scoped_verification:p.scoped_verification},
    phase:s.phase,
    task:{id:t.id,status:t.status,scope:t.scope,blocker:t.blocker,
      next_action_kind:t.next_action_kind,next_action:t.next_action,after:t.after,read:t.read,
      agme:t.p4_macro_execution?.execution_method??null,
      fail_fast_preparation:t.fail_fast_preparation??null,next_transparency:t.next_transparency??null,
      owner_directed_halt:h?{status:h.status,current_scope:h.current_scope,current_disposition:h.current_disposition}:null},
    operation:s.operation,pending_operations:s.pending_operations,pending_runs:s.pending_runs,
    authority:{rapid_development:a.rapid_development??null,restricted_active:a.restricted_active,ordinary:a.ordinary,preparation_only:a.preparation_only,
      forbidden:a.forbidden,guards:a.guards,consumed_disarmed_count:a.consumed_disarmed_count,
      engineering_sandbox:a.engineering_sandbox??null,standing_hosted_engineering:a.standing_hosted_engineering??null},
    remaining_risks:s.remaining_risks,
    unpublished:{owner_local:s.unpublished.owner_local,detached_count:s.unpublished.detached.length},
    context:{protocol:s.context.protocol,phase_accountability:s.context.phase_accountability??null,latest_compaction:archive?{commit:archive.commit,path:archive.path,blob_sha:archive.blob_sha}:null}
  };
}

// Historical lookup is read-only. The caller must fetch the exact Git
// commit/path and supply its observed blob identity, not copy the expected
// identity into an unverified response. No historical value is live authority.

// First-stage projection: preserve actual uncertain operations verbatim. A terminal
// operation's full recipe and historical receipts remain in the exact fetched state.
// This is a routing view, not a capability, permission or independent observation.
function compactStartupProjection(s){
  const t=s.task,h=t.owner_directed_halt,a=s.authority,o=s.operation,r=a.rapid_development;
  const pick=(x,keys)=>Object.fromEntries(keys.filter(k=>x&&Object.prototype.hasOwnProperty.call(x,k)).map(k=>[k,x[k]]));
  const terminal=o.state==="RECONCILED";
  return {
    projection:"COMPACT_STARTUP_NOT_EXECUTION_AUTHORITY",schema_version:s.schema_version,
    repository:s.repository,checkpoint:s.checkpoint,
    product:pick(s.product,["sha","scope","source_candidate","accepted_evidence"]),
    phase:s.phase,
    task:{...pick(t,["id","status","scope","blocker","next_action_kind","next_action","read","fail_fast_preparation","next_transparency"]),
      owner_directed_halt:h?pick(h,["status","current_scope","current_disposition","latest_stop"]):null},
    operation:terminal?pick(o,["id","state","source_sha","candidate_tree","activation_sha","run_id","job_id","conclusion","outcome","receipt","recovery","actual","no_replay"]):o,
    pending_operations:s.pending_operations,pending_runs:s.pending_runs,
    authority:{...pick(a,["ordinary","preparation_only","restricted_active","forbidden","guards","consumed_disarmed_count"]),
      rapid_development:r?pick(r,["state","active_phase","scope","scope_ref","separate_authority","candidate_sha","candidate_tree","control_branch","control_head","activation","r0","formal_acceptance_unchanged"]):null},
    custody:{owner_local:s.unpublished.owner_local,detached_count:s.unpublished.detached.length,
      risk_count:s.remaining_risks.length,detail_required_before_consequential_work:true},
    context:{protocol:s.context.protocol,phase_accountability:s.context.phase_accountability,
      latest_compaction:s.context.latest_compaction?pick(s.context.latest_compaction,["commit","path","blob_sha"]):null,
      detail_pointers:["/authority","/operation","/task/p4_closure_register","/remaining_risks","/unpublished","/context"]}
  };
}

// A fail-closed recommendation for an independently reviewed, ordered set of
// existing requirement routes. Missing facts are not evidence. No dispatch.
function selectContinuationRoute(s,f,routes=[]){
  const out=(decision,reason,route=null)=>({decision,reason,route,authority_granted:false});
  if(!s||!f||f.gitVerified!==true||f.stateValidated!==true||
      !/^[0-9a-f]{40}$/.test(f.observedHead??"")||f.observedHead!==f.expectedHead)
    return out("RECONCILE_UNVERIFIED","Live HEAD or state validation not established");
  const uncertain=x=>["PREPARED","ISSUED","UNKNOWN"].includes(x?.state);
  if(!Array.isArray(s.pending_runs)||!Array.isArray(s.pending_operations)||!Array.isArray(s.authority?.restricted_active))
    return out("RECONCILE_UNVERIFIED","Missing live operation or permission lists");
  if(s.pending_runs.length||s.pending_operations.some(uncertain)||["ISSUED","UNKNOWN"].includes(s.operation?.state)||
      s.authority.restricted_active.some(x=>["ISSUED","UNKNOWN"].includes(x.state)))
    return out("RECONCILE_PENDING","An outstanding operation or restricted authority requires reconciliation");
  if(!s.task||!s.phase||!s.operation||f.haltScopeReviewed!==true)
    return out("RECONCILE_UNVERIFIED","Exact halt and task scope must be reviewed");
  const halt=s.task.owner_directed_halt;
  // Historical/nonstandard halt states must be reviewed explicitly; an active
  // recorded halt can never be overridden by a caller-supplied boolean.
  if(String(halt?.status??"").startsWith("OWNER_STOP")||f.halted!==false)
    return out("HOLD_OWNER_HALT","Recorded owner pause or unresolved halt scope");
  if(f.authorityReviewed!==true||f.custodyReviewed!==true||f.risksReviewed!==true)
    return out("RESOLVE_SCOPE","Review exact live authority, unpublished work and risks");
  if(s.operation.state==="PREPARED")
    return out("REVIEW_PREPARED_OPERATION","Resolve the exact prepared operation through existing recovery rules before selecting a different route");
  if(!["NONE","RECONCILED"].includes(s.operation.state))
    return out("RECONCILE_UNVERIFIED","Unrecognised current operation state");
  if(!Array.isArray(routes)||routes.length===0)return out("REVIEW_ROUTES","No reviewed requirement routes supplied");
  const ids=new Set();
  for(const r of routes){
    if(!r||typeof r.id!=="string"||!r.id||ids.has(r.id)||r.phase!==s.phase.active||
       typeof r.requirement!=="string"||!r.requirement||!Number.isSafeInteger(r.priority)||r.priority<0)
      return out("REVIEW_ROUTES","Malformed, duplicate or wrong-phase route");
    ids.add(r.id);
  }
  const sorted=[...routes].sort((a,b)=>a.priority-b.priority);
  const selected=sorted.find(r=>r.existingRequirement===true&&r.requirementOpen===true&&
    r.prerequisitesVerified===true&&r.authorityApplicable===true&&r.routeAdmitted===true&&
    r.conflictsWithUnresolvedWork===false&&r.repeatOfConsumedOperation===false&&r.independentOfBlockedRoute===true);
  return selected?out("SELECT_REVIEWED_ROUTE","Highest-priority reviewed feasible route; verify exact operation before execution",selected.id):
    out("PARK_BLOCKED_ROUTES","No independently feasible authorised route evidenced");
}

// Machine-checkable ordering contract for a proposed consequential integration.
// The executor must still observe authentic guard results and recheck them at use.
// A passing plan is NOT evidence that a real host, licence or binary was admitted.
function validateIntegrationPlan(plan){
  const errors=[],need=(ok,msg)=>{if(!ok)errors.push(msg)};
  const sha=x=>typeof x==="string"&&/^[0-9a-f]{40}$/.test(x);
  if(!plan||typeof plan!=="object")return ["Missing plan"];
  need(sha(plan.head)&&sha(plan.candidate)&&sha(plan.recipe),"Plan must bind HEAD, candidate and recipe");
  need(typeof plan.operation_id==="string"&&plan.operation_id.trim().length>0,"Missing operation identity");
  need(plan.r0===true&&plan.authority_reviewed===true&&plan.no_replay===true,"R0, reviewed authority and no-replay required");
  if(!Array.isArray(plan.steps))return [...errors,"Missing ordered steps"];
  const steps=plan.steps,ids=new Set(),kinds=new Set(["guard","reuse","focused_test","acquire","build","integrate","verify","reconcile"]);
  for(const step of steps){
    need(step&&typeof step.id==="string"&&step.id.length>0&&!ids.has(step.id)&&kinds.has(step.kind),"Invalid or duplicate step");
    if(step)ids.add(step.id);
  }
  if(errors.length)return errors;
  const cheap=["head","authority","source","lock","host","licence","image","rights","resource"];
  const firstCost=steps.findIndex(x=>["reuse","acquire","build","integrate"].includes(x.kind));
  const index=(id,kind)=>steps.findIndex(x=>x.id===id&&x.kind===kind);
  need(firstCost>=0,"No consequential integration step");
  for(const id of cheap){
    const i=index(id,"guard");
    need(i>=0&&i<firstCost,"Missing early prerequisite: "+id);
    if(i>=0)need(["RECHECK_AT_USE","APPLICABLE"].includes(steps[i].policy),"Guard needs explicit applicable/recheck policy: "+id);
  }
  const reuse=steps.findIndex(x=>x.kind==="reuse");
  if(reuse>=0)need(index("reuse_identity","guard")>=0&&index("reuse_identity","guard")<reuse,"Reuse needs prior identity/producer/rights/capacity guard");
  const focus=steps.findIndex(x=>x.kind==="focused_test"),build=steps.findIndex(x=>x.kind==="build"),integration=steps.findIndex(x=>x.kind==="integrate");
  const lastPreparation=steps.reduce((last,x,i)=>["reuse","acquire","build","focused_test"].includes(x.kind)?i:last,-1);
  const count=kind=>steps.filter(x=>x.kind===kind).length;
  need(focus>=0&&(build<0||focus<build)&&(integration<0||focus<integration),"Focused checks must precede build/integration");
  need(count("integrate")===1&&lastPreparation<integration,"All preparation must precede the single named integration milestone");
  if(integration>=0){
    for(const id of ["host_at_use","rights_at_use","resource_at_use"]){
      const i=index(id,"guard");need(i>lastPreparation&&i<integration&&steps[i].policy==="RECHECK_AT_USE","Missing or stale at-use recheck: "+id);
    }
  }
  const verify=steps.findIndex(x=>x.kind==="verify"),settle=steps.findIndex(x=>x.kind==="reconcile");
  need(count("verify")===1&&count("reconcile")===1&&verify>integration&&settle===verify+1&&settle===steps.length-1,"Single final verification immediately followed by reconciliation required");
  return errors;
}

function historicalState(ref,observed){
  const sha=x=>typeof x==="string"&&/^[0-9a-f]{40}$/.test(x);
  if(!ref||!sha(ref.commit)||!sha(ref.blob_sha)||ref.path!=="CONTINUATION_STATE.json")
    throw Error("Invalid historical state reference");
  if(!observed||observed.commit!==ref.commit||observed.path!==ref.path||observed.blob_sha!==ref.blob_sha||
      typeof observed.content!=="string"||observed.content.length>1048576)
    throw Error("Historical snapshot identity or input bound mismatch");
  const snapshot=JSON.parse(observed.content);
  if(!snapshot||snapshot.schema_version!==2||snapshot.repository?.name!=="Sonkhe-Shongwe/PilotODIN"||
      snapshot.repository?.branch!=="feature/live-dev-workspace-20261023")
    throw Error("Historical state repository/schema mismatch");
  return snapshot;
}
function readHistoricalPointer(snapshot,pointer){
  if(typeof pointer!=="string"||!pointer.startsWith("/")||pointer.length>2048||/~(?![01])/u.test(pointer))
    throw Error("Invalid JSON pointer");
  const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
  let value=snapshot;
  for(const part of pointer.slice(1).split("/")){
    const k=part.replace(/~1/g,"/").replace(/~0/g,"~");
    if(value===null||typeof value!=="object"||!own(value,k)||
      (Array.isArray(value)&&(!/^(0|[1-9][0-9]*)$/.test(k)||Number(k)>=value.length)))
      throw Error("Missing historical JSON pointer: "+pointer);
    value=value[k];
  }
  return value;
}
function inspectCompactionSnapshot(ref,observed){
  const snapshot=historicalState(ref,observed);
  const declared=Object.prototype.hasOwnProperty.call(ref,"archived_fields");
  const fields=declared?ref.archived_fields:[];
  if(!Array.isArray(fields)||new Set(fields).size!==fields.length)throw Error("Invalid archive manifest");
  for(const pointer of fields)readHistoricalPointer(snapshot,pointer);
  return {status:"HISTORICAL_ONLY_NOT_EXECUTION_AUTHORITY",manifest_declared:declared,
    verified_fields:fields.length,next:snapshot.context?.latest_compaction??null};
}
function recoverHistoricalField(ref,observed,pointer){
  const bound=ref?.json_pointer===pointer||(Array.isArray(ref?.archived_fields)&&ref.archived_fields.includes(pointer));
  if(!bound)throw Error("Pointer is not declared by this exact historical reference");
  const value=readHistoricalPointer(historicalState(ref,observed),pointer);
  return {status:"HISTORICAL_ONLY_NOT_EXECUTION_AUTHORITY",commit:ref.commit,blob_sha:ref.blob_sha,pointer,value};
}

// Advisory comparison for ordinary non-compacting documentation checkpoints.
// This does not replace the scope/authority review or apply to approved
// history compaction, engineering changes or acceptance decisions.
function validateRoutineDocumentationTransition(before,after){
  const errors=[];
  const sorted=x=>Array.isArray(x)?x.map(sorted):x&&typeof x==="object"?
    Object.fromEntries(Object.keys(x).sort().map(k=>[k,sorted(x[k])])):x;
  const same=(a,b)=>JSON.stringify(sorted(a))===JSON.stringify(sorted(b));
  const omitted=(o,keys)=>Object.fromEntries(Object.entries(o??{}).filter(([k])=>!keys.includes(k)));
  const protectedTop=o=>omitted(o,["checkpoint","task","context"]);
  if(!same(protectedTop(before),protectedTop(after)))errors.push("Protected top-level records changed");
  if(!same(omitted(before.task,["read","documentation_audit"]),omitted(after.task,["read","documentation_audit"])))
    errors.push("Substantive task or halt changed");
  if(!same(omitted(before.context,["protocol","evidence","knowledge"]),omitted(after.context,["protocol","evidence","knowledge"])))
    errors.push("Historical custody or governance changed");
  if(before.checkpoint.operation_id!==after.checkpoint.operation_id||before.checkpoint.state!==after.checkpoint.state)
    errors.push("Checkpoint operation or state changed");
  return errors;
}

// Verify explicitly selected references at one independently observed Git
// snapshot. Historical references can intentionally differ at live HEAD;
// callers must supply the tree of the intended historical commit instead.
// Matching bytes is not evidence that a recorded test ran or passed.
function inspectPinnedEvidence(refs,blobForPath){
  if(!Array.isArray(refs)||refs.length===0||typeof blobForPath!=="function")
    throw Error("Explicit nonempty evidence references and trusted tree required");
  const errors=[],verified=[],unique=new Set();
  for(const ref of refs){
    const path=ref?.path;
    if(typeof path!=="string"||!path||path.length>512||path.startsWith("/")||
      path.includes("\\")||path.includes(":")||path.split("/").some(p=>!p||p==="."||p==="..")||
      !/^[0-9a-f]{40}$/.test(ref?.blob_sha??"")){
      errors.push({path:typeof path==="string"?path:null,status:"MALFORMED_REFERENCE"});continue;
    }
    unique.add(path);
    const actual=blobForPath(path);
    if(actual===undefined||actual===null){errors.push({path,status:"MISSING_PATH"});continue}
    if(actual!==ref.blob_sha){errors.push({path,status:"BLOB_MISMATCH"});continue}
    verified.push(path);
  }
  return {status:errors.length?"PIN_CHECK_FAILED":"PIN_IDENTITY_ONLY_NOT_RUNTIME_ACCEPTANCE",
    occurrences:refs.length,unique_paths:unique.size,verified:verified.length,errors};
}

function recoveryDecision(o){
  if(!o.gitAvailable)return "STOP_UNVERIFIED";
  if(o.concurrentHead)return "INSPECT_CONFLICT";
  if(o.restrictedUncertain)return "PROTECT_AND_RECONCILE";
  if(o.matchingCommit)return "RECONCILE_EXISTING";
  if(o.operation==="UNKNOWN"||o.operation==="ISSUED")return "INSPECT_BEFORE_RETRY";
  if(o.pendingRun)return "RECONCILE_PENDING";
  if(o.failedRun)return "RECORD_FAILURE";
  if(o.localUnknown)return "PRESERVE_LOCAL_UNKNOWN";
  // Reconciliation and custody remain possible during a hold; selection,
  // preparation and execution do not. Caller resolves the exact live scope.
  if(o.halted)return "HOLD_OWNER_HALT";
  if(o.requiresApproval&&!o.approved)return "AWAIT_APPROVAL";
  if(o.sourcePass&&!o.nativeAcceptanceRequiredComplete)return "KEEP_SCOPE_OPEN";
  if(o.task==="CLOSED")return "SELECT_NEXT";
  if(o.operation==="PREPARED"&&o.expectedParentMatches)return "RESUME_PREPARED";
  return "MANUAL_REVIEW";
}

// Advisory only: caller supplies verified facts; no dispatch, authority or credit.
function diagnosticDecision(f){
  if(!f||typeof f!=="object"||Array.isArray(f))return "REVIEW_MISSING_FACTS";
  if(f.gitAvailable!==true)return "RECONCILE_UNVERIFIED";
  if(f.concurrentHead===true||f.pendingRun===true||f.restrictedUncertain===true||
     ["PREPARED","ISSUED","UNKNOWN"].includes(f.operationState))return "RECONCILE_OPERATION";
  if(f.operationState!=="RECONCILED"||f.terminalObserved!==true||f.settlementKnown!==true)return "RECONCILE_EVIDENCE";
  if(f.authorityApplicable!==true)return "RESOLVE_AUTHORITY";
  if(f.materialConstraint===true)return "PARK_MATERIAL_CONSTRAINT";
  if(f.ownerDecisionRequired===true)return "OWNER_DECISION";
  if(!["IMPLEMENTATION","CONTROL","DEPENDENCY","ENVIRONMENT","UNKNOWN"].includes(f.failureClass)||
     !Number.isSafeInteger(f.corrections)||f.corrections<0||typeof f.diagnosticAttempted!=="boolean")return "REVIEW_MISSING_FACTS";
  const distinct=f.materialNewEvidence===true&&f.distinctCorrectionJustified===true;
  if(f.corrections>=2&&!distinct)return "PARK_RETRY_BUDGET";
  if(f.causeSupported===true&&f.boundedCorrection===true)return "CORRECT_SCOPED";
  if(f.alternativeFeasible===true&&distinct)return "TRY_DISTINCT_ROUTE";
  if(f.diagnosticAttempted===false||distinct)return "DIAGNOSE_BOUNDED";
  return "PARK_UNRESOLVED";
}

function selfTests(s,scoreText,hasPath,blobForPath){
  const results=[];
  const clone=x=>JSON.parse(JSON.stringify(x));
  const check=(label,ok)=>results.push({label,pass:!!ok});
  check("migrated state validates",validateState(s,scoreText,hasPath,blobForPath).length===0);
  // The integrated baseline can have no qualifying CI records. Seed an
  // independent, valid synthetic record only for negative run-ID tests.
  const runFixture=clone(s);
  const occupied=new Set([...runFixture.product.verification,...runFixture.pending_runs].map(r=>r.run_id));
  let fixtureId=1;while(occupied.has(fixtureId))fixtureId++;
  runFixture.product.verification.push({run_id:fixtureId,sha:runFixture.product.sha,status:"SUCCESS",scope:"synthetic validator self-test only"});
  check("synthetic run fixture validates",validateState(runFixture,scoreText,hasPath).length===0);
  const mutations=[
    ["unsupported schema",x=>x.schema_version=999],
    ["incorrect branch",x=>x.repository.branch="main"],
    ["missing phase accountability",x=>delete x.context.phase_accountability],
    ["accountability wrong phase",x=>x.context.phase_accountability.phase=x.phase.active==="P8"?"P0":"P8"],
    ["accountability malformed pin",x=>x.context.phase_accountability.policy.blob_sha="invalid"],
    ["malformed SHA",x=>x.product.sha="fake"],
    ["CI wrong source",x=>x.product.verification.at(-1).sha="0".repeat(40),true],
    ["duplicate CI run",x=>x.product.verification.push(x.product.verification.at(-1)),true],
    ["inflated source total",x=>x.phase.source_progress.total[0]++],
    ["inflated official projection",x=>x.phase.official_score_projection.earned++],
    ["omitted open check",x=>x.phase.official_score_projection.open.length?x.phase.official_score_projection.open.pop():x.phase.official_score_projection.open.push("R06.1")],
    ["blocked task without blocker",x=>{x.task.status="BLOCKED";x.task.blocker=""}],
    ["blocked task invalid next-action kind",x=>{x.task.status="BLOCKED";x.task.blocker="fixture";x.task.next_action_kind="HOLD"}],
    ["unknown operation without reconciliation",x=>{x.operation.state="UNKNOWN";x.operation.reconcile_before_retry=false}],
    ["consumed approval active",x=>x.authority.restricted_active.push({id:"consumed",state:"CONSUMED"})],
    ["missing reference",x=>x.task.read.push({path:"docs/nonexistent-continued-test.md"})],
    ["unsafe reference",x=>x.task.read.push({path:"../private"})],
    ["missing detached SHA",x=>x.unpublished.detached.push({sha:"wrong",scope:"unknown"})],
    ["missing archive",x=>x.context.archive.commit=""],
    ["terminal CI listed pending",x=>x.pending_runs.push({run_id:123,sha:x.product.sha,status:"SUCCESS",scope:"fixture"})]
  ];
  for(const [label,mutate,useRunFixture] of mutations){const v=clone(useRunFixture?runFixture:s);mutate(v);check(label,validateState(v,scoreText,hasPath).length>0)}
  if(s.task.next_transparency){
    check("compact startup preserves NEXT planning record",JSON.stringify(compactStartupProjection(s).task.next_transparency)===JSON.stringify(s.task.next_transparency));
    check("detailed startup preserves NEXT planning record",JSON.stringify(startupProjection(s).task.next_transparency)===JSON.stringify(s.task.next_transparency));
    for(const [label,mutate] of [
      ["negative countdown refused",x=>x.official_nexts=-1],
      ["reversed package range refused",x=>x.package_nexts=[3,1]],
      ["stale official target refused",x=>x.from_earned--],
      ["closed official target refused",x=>x.official_target="Core 1"],
      ["invalid immediate points refused",x=>x.max_immediate_official_points=3]
    ]){const fixture=clone(s);mutate(fixture.task.next_transparency);check(label,validateState(fixture,scoreText,hasPath).length>0)}
    const unknown=clone(s);unknown.task.next_transparency.official_nexts=null;unknown.task.next_transparency.package_nexts=null;unknown.task.next_transparency.movement="UNFORECASTABLE";
    check("unknown estimate accepted without invented count",validateState(unknown,scoreText,hasPath).length===0);
  }
  // Connector/tree-backed checks are separate from filesystem-only CLI checks.
  if(typeof blobForPath==="function"){
    const stale=x=>{x.blob_sha="0".repeat(40)};
    const checks=[
      ["stale active task pin",x=>stale(x.task.read[0])],
      ["stale live protocol pin",x=>stale(x.context.protocol)],
      ["stale accountability policy pin",x=>stale(x.context.phase_accountability.policy)],
      ["stale scorecard fingerprint",x=>stale(x.phase.official_score_projection.owner)],
      ["stale current directive pin",x=>stale(x.task.delivery_reform.directive)],
      ["stale current roadmap pin",x=>stale(x.task.delivery_reform.roadmap)],
      ["stale current audit pin",x=>stale(x.task.documentation_audit)]
    ];
    check("exact live references validate",validateLiveReferences(s,blobForPath).length===0);
    for(const [label,mutate] of checks){
      const fixture=clone(s);mutate(fixture);
      check(label,validateLiveReferences(fixture,blobForPath).length>0);
    }
  }
  if(s.context.documentation_reform){
    for(const [label,mutate] of [
      ["reform malformed archive identity refused",x=>x.context.documentation_reform.archived_documents[0].commit="fake"],
      ["reform duplicate archive path refused",x=>x.context.documentation_reform.archived_documents.push(x.context.documentation_reform.archived_documents[0])],
      ["reform missing original state refused",x=>delete x.context.documentation_reform.original_state]
    ]){const fixture=clone(s);mutate(fixture);check(label,validateState(fixture,scoreText,hasPath).length>0)}
    if(s.task.owner_directed_halt?.status==="OWNER_STOP_DOCUMENTATION_REVIEW"){
      const resumed=clone(s);resumed.task.status="READY";check("owner pause cannot silently become ready",validateState(resumed,scoreText,hasPath).some(x=>x.includes("Owner documentation pause")));
      if(s.task.fail_fast_preparation){
        const issued=clone(s);issued.task.fail_fast_preparation.activation_sha="1".repeat(40);check("paused preparation cannot be activated",validateState(issued,scoreText,hasPath).some(x=>x.includes("Paused fail-fast preparation")));
        const lost=clone(s);lost.unpublished.detached=lost.unpublished.detached.filter(x=>x.sha!==s.task.fail_fast_preparation.candidate);check("paused preparation custody cannot disappear",validateState(lost,scoreText,hasPath).some(x=>x.includes("Paused fail-fast preparation")));
        check("startup exposes exact fail-fast preparation",JSON.stringify(startupProjection(s).task.fail_fast_preparation)===JSON.stringify(s.task.fail_fast_preparation));
      }
    }
  }
  const startup=startupProjection(s);
  check("startup preserves phase accountability reference",
    JSON.stringify(startup.context.phase_accountability)===JSON.stringify(s.context.phase_accountability));
  const futureTask=clone(s);futureTask.task.read=futureTask.task.read.filter(r=>r.path!==s.context.phase_accountability.policy.path);
  check("accountability survives task reading-list turnover",
    JSON.stringify(startupProjection(futureTask).context.phase_accountability)===JSON.stringify(s.context.phase_accountability));
  check("startup preserves current task, halt, phase and custody",
    JSON.stringify(startup.phase)===JSON.stringify(s.phase)&&
    startup.task.status===s.task.status&&startup.task.next_action===s.task.next_action&&
    startup.task.owner_directed_halt?.current_scope===s.task.owner_directed_halt?.current_scope&&
    startup.unpublished.owner_local===s.unpublished.owner_local&&startup.unpublished.detached_count===s.unpublished.detached.length);
  check("startup preserves exact active authority and operation",
    JSON.stringify(startup.authority.restricted_active)===JSON.stringify(s.authority.restricted_active)&&
    JSON.stringify(startup.authority.forbidden)===JSON.stringify(s.authority.forbidden)&&
    JSON.stringify(startup.operation)===JSON.stringify(s.operation)&&
    JSON.stringify(startup.task.read)===JSON.stringify(s.task.read));
  check("startup preserves standing sandbox and hosted authority",
    JSON.stringify(startup.authority.rapid_development)===JSON.stringify(s.authority.rapid_development??null)&&
    JSON.stringify(startup.authority.engineering_sandbox)===JSON.stringify(s.authority.engineering_sandbox??null)&&
    JSON.stringify(startup.authority.standing_hosted_engineering)===JSON.stringify(s.authority.standing_hosted_engineering??null));
  if(s.task.ni_a_candidate?.source_assets?.length){
    const wrong=clone(s);wrong.task.ni_a_candidate.source_assets[0].revision="0".repeat(40);
    check("detached NI-A wrong revision refused",validateState(wrong,scoreText,hasPath).some(x=>x.includes("Invalid detached NI-A source reference")));
    const mixed=clone(s);mixed.task.ni_a_candidate.source_assets[0].path=mixed.task.ni_a_candidate.source_assets[0].upstream_path;
    check("detached NI-A live-path masquerade refused",validateState(mixed,scoreText,hasPath).some(x=>x.includes("Invalid detached NI-A source reference")));
  }
  check("startup excludes recursive baseline and detached detail",
    !("previous_integrated_baseline" in startup.product)&&!("detached" in startup.unpublished)&&
    !("consumed_history" in startup.authority)&&startup.projection==="STARTUP_ONLY_NOT_EXECUTION_AUTHORITY");
  const uncertainFixture=clone(s);
  uncertainFixture.operation.state="UNKNOWN";
  uncertainFixture.operation.reconcile_before_retry=true;
  uncertainFixture.pending_operations.push({id:"synthetic-pending",state:"UNKNOWN",reconcile_before_retry:true});
  uncertainFixture.pending_runs.push({run_id:987654,status:"UNKNOWN"});
  const uncertainView=startupProjection(uncertainFixture);
  check("startup does not hide uncertain or pending work",
    JSON.stringify(uncertainView.operation)===JSON.stringify(uncertainFixture.operation)&&
    JSON.stringify(uncertainView.pending_operations)===JSON.stringify(uncertainFixture.pending_operations)&&
    JSON.stringify(uncertainView.pending_runs)===JSON.stringify(uncertainFixture.pending_runs));
  const historicalFixture=clone(s);
  historicalFixture.fixture={"slash/key":{"tilde~key":[null,false,0]}};
  const historicalRef={commit:"1".repeat(40),blob_sha:"2".repeat(40),path:"CONTINUATION_STATE.json",
    archived_fields:["/fixture/slash~1key/tilde~0key/0","/fixture/slash~1key/tilde~0key/1","/fixture/slash~1key/tilde~0key/2"]};
  const historicalObserved={commit:historicalRef.commit,blob_sha:historicalRef.blob_sha,path:historicalRef.path,content:JSON.stringify(historicalFixture)};
  const rejects=f=>{try{f();return false}catch{return true}};
  check("historical manifest and null/false/zero resolve",
    inspectCompactionSnapshot(historicalRef,historicalObserved).verified_fields===3&&
    historicalRef.archived_fields.every((p,i)=>Object.is(recoverHistoricalField(historicalRef,historicalObserved,p).value,[null,false,0][i])));
  check("historical output explicitly non-authoritative",
    recoverHistoricalField(historicalRef,historicalObserved,historicalRef.archived_fields[0]).status==="HISTORICAL_ONLY_NOT_EXECUTION_AUTHORITY");
  check("historical exact standalone pointer",recoverHistoricalField({...historicalRef,archived_fields:undefined,json_pointer:"/task/id"},historicalObserved,"/task/id").value===s.task.id);
  check("historical wrong commit refused",rejects(()=>inspectCompactionSnapshot(historicalRef,{...historicalObserved,commit:"3".repeat(40)})));
  check("historical wrong blob refused",rejects(()=>inspectCompactionSnapshot(historicalRef,{...historicalObserved,blob_sha:"3".repeat(40)})));
  check("historical wrong path refused",rejects(()=>inspectCompactionSnapshot(historicalRef,{...historicalObserved,path:"other.json"})));
  check("historical undeclared pointer refused",rejects(()=>recoverHistoricalField(historicalRef,historicalObserved,"/task/id")));
  check("historical invalid pointer escape refused",rejects(()=>inspectCompactionSnapshot({...historicalRef,archived_fields:["/fixture/~2"]},historicalObserved)));
  check("historical inherited property refused",rejects(()=>inspectCompactionSnapshot({...historicalRef,archived_fields:["/fixture/toString"]},historicalObserved)));
  check("historical noncanonical array index refused",rejects(()=>inspectCompactionSnapshot({...historicalRef,archived_fields:["/fixture/slash~1key/tilde~0key/01"]},historicalObserved)));
  check("historical missing pointer refused",rejects(()=>inspectCompactionSnapshot({...historicalRef,archived_fields:["/not-present"]},historicalObserved)));
  check("historical duplicate manifest refused",rejects(()=>inspectCompactionSnapshot({...historicalRef,archived_fields:["/task/id","/task/id"]},historicalObserved)));
  check("historical missing manifest distinguished",inspectCompactionSnapshot({commit:historicalRef.commit,blob_sha:historicalRef.blob_sha,path:historicalRef.path},historicalObserved).manifest_declared===false);
  check("historical malformed JSON refused",rejects(()=>inspectCompactionSnapshot(historicalRef,{...historicalObserved,content:"{"})));
  const docEdit=clone(s);docEdit.checkpoint.scope="synthetic documentation-only change";
  check("routine documentation edit preserves protected records",validateRoutineDocumentationTransition(s,docEdit).length===0);
  for(const [label,change] of [
    ["routine docs cannot change score",x=>x.phase.official_score_projection.earned++],
    ["routine docs cannot clear halt",x=>x.task.owner_directed_halt.status="READY"],
    ["routine docs cannot delete detached work",x=>x.unpublished.detached.push({sha:"0".repeat(40)})],
    ["routine docs cannot alter authority",x=>x.authority.forbidden=[]],
    ["routine docs cannot remove pending operations",x=>x.pending_operations.push({id:"synthetic"})],
    ["routine docs cannot change historical custody",x=>x.context.latest_compaction=null],
    ["routine docs cannot change operation",x=>x.operation.state=x.operation.state==="ISSUED"?"UNKNOWN":"ISSUED"],
    ["routine docs cannot change phase accountability",x=>delete x.context.phase_accountability]
  ]){const changed=clone(s);change(changed);check(label,validateRoutineDocumentationTransition(s,changed).length>0)}
  const pinA={path:"docs/evidence-a.md",blob_sha:"a".repeat(40)};
  const pinB={path:"docs/evidence-b.md",blob_sha:"b".repeat(40)};
  const pinTree=p=>({"docs/evidence-a.md":pinA.blob_sha,"docs/evidence-b.md":pinB.blob_sha})[p];
  const pinResult=inspectPinnedEvidence([pinA,pinB,pinA],pinTree);
  check("selected evidence identity and duplicate occurrences",pinResult.verified===3&&pinResult.unique_paths===2&&pinResult.occurrences===3&&pinResult.status==="PIN_IDENTITY_ONLY_NOT_RUNTIME_ACCEPTANCE");
  check("selected evidence missing path classified",inspectPinnedEvidence([pinA],()=>undefined).errors[0].status==="MISSING_PATH");
  check("selected evidence mismatch classified",inspectPinnedEvidence([pinA],()=>pinB.blob_sha).errors[0].status==="BLOB_MISMATCH");
  check("selected evidence unsafe path refused",inspectPinnedEvidence([{...pinA,path:"../private"}],pinTree).errors[0].status==="MALFORMED_REFERENCE");
  check("selected evidence malformed hash refused",inspectPinnedEvidence([{...pinA,blob_sha:"fake"}],pinTree).errors[0].status==="MALFORMED_REFERENCE");
  check("selected evidence empty manifest refused",rejects(()=>inspectPinnedEvidence([],pinTree)));
  check("selected evidence no trusted lookup refused",rejects(()=>inspectPinnedEvidence([pinA])));
  check("selected evidence historical mismatch cannot pass",inspectPinnedEvidence([pinA,pinB],p=>p===pinA.path?pinA.blob_sha:"0".repeat(40)).verified===1);
  const scenarios=[
    [{operation:"PREPARED",expectedParentMatches:true},"RESUME_PREPARED"],
    [{matchingCommit:true,operation:"ISSUED"},"RECONCILE_EXISTING"],
    [{operation:"UNKNOWN"},"INSPECT_BEFORE_RETRY"],
    [{pendingRun:true},"RECONCILE_PENDING"],
    [{failedRun:true},"RECORD_FAILURE"],
    [{requiresApproval:true,approved:false},"AWAIT_APPROVAL"],
    [{restrictedUncertain:true,matchingCommit:true},"PROTECT_AND_RECONCILE"],
    [{concurrentHead:true,operation:"PREPARED"},"INSPECT_CONFLICT"],
    [{localUnknown:true},"PRESERVE_LOCAL_UNKNOWN"],
    [{task:"CLOSED"},"SELECT_NEXT"],
    [{sourcePass:true,nativeAcceptanceRequiredComplete:false},"KEEP_SCOPE_OPEN"],
    [{gitAvailable:false},"STOP_UNVERIFIED"],
    [{halted:true,task:"CLOSED"},"HOLD_OWNER_HALT"],
    [{halted:true,operation:"PREPARED",expectedParentMatches:true},"HOLD_OWNER_HALT"],
    [{halted:true,pendingRun:true},"RECONCILE_PENDING"],
    [{halted:true,operation:"UNKNOWN"},"INSPECT_BEFORE_RETRY"],
    [{halted:true,matchingCommit:true,operation:"ISSUED"},"RECONCILE_EXISTING"]
  ];
  for(const [o,expected] of scenarios)check(expected,recoveryDecision({gitAvailable:true,...o})===expected);
  const d={gitAvailable:true,operationState:"RECONCILED",terminalObserved:true,
    settlementKnown:true,authorityApplicable:true,failureClass:"UNKNOWN",corrections:0,diagnosticAttempted:false};
  const diagnostics=[
    ["unknown first failure",{},"DIAGNOSE_BOUNDED"],
    ["unknown repeated",{diagnosticAttempted:true},"PARK_UNRESOLVED"],
    ["implementation defect",{failureClass:"IMPLEMENTATION",causeSupported:true,boundedCorrection:true},"CORRECT_SCOPED"],
    ["control defect",{failureClass:"CONTROL",causeSupported:true,boundedCorrection:true},"CORRECT_SCOPED"],
    ["distinct alternative",{failureClass:"ENVIRONMENT",materialNewEvidence:true,distinctCorrectionJustified:true,alternativeFeasible:true},"TRY_DISTINCT_ROUTE"],
    ["retry cap",{corrections:2,causeSupported:true,boundedCorrection:true},"PARK_RETRY_BUDGET"],
    ["new evidence beyond cap",{corrections:2,causeSupported:true,boundedCorrection:true,materialNewEvidence:true,distinctCorrectionJustified:true},"CORRECT_SCOPED"],
    ["unsupported alternative",{diagnosticAttempted:true,alternativeFeasible:true},"PARK_UNRESOLVED"],
    ["uncertain execution",{operationState:"UNKNOWN",causeSupported:true,boundedCorrection:true},"RECONCILE_OPERATION"],
    ["pending job",{pendingRun:true},"RECONCILE_OPERATION"],
    ["concurrent HEAD",{concurrentHead:true},"RECONCILE_OPERATION"],
    ["uncertain authority",{restrictedUncertain:true},"RECONCILE_OPERATION"],
    ["unknown settlement",{settlementKnown:false},"RECONCILE_EVIDENCE"],
    ["unobserved terminal",{terminalObserved:false},"RECONCILE_EVIDENCE"],
    ["unrecognized operation",{operationState:"OTHER"},"RECONCILE_EVIDENCE"],
    ["missing scope",{authorityApplicable:false},"RESOLVE_AUTHORITY"],
    ["material constraint",{materialConstraint:true},"PARK_MATERIAL_CONSTRAINT"],
    ["owner decision",{ownerDecisionRequired:true},"OWNER_DECISION"],
    ["Git unavailable",{gitAvailable:false},"RECONCILE_UNVERIFIED"],
    ["invalid correction count",{corrections:-1},"REVIEW_MISSING_FACTS"]
  ];
  for(const [label,facts,expected] of diagnostics)check("AGME "+label,diagnosticDecision({...d,...facts})===expected);
  check("AGME no fabricated facts",diagnosticDecision(null)==="REVIEW_MISSING_FACTS");
  if(s.task.p4_macro_execution?.execution_method?.last_failure?.facts){
    const f=s.task.p4_macro_execution.execution_method.last_failure;
    check("AGME live diagnostic routing",diagnosticDecision(f.facts)===f.advisory);
    check("AGME startup exposes diagnostic routing",startupProjection(s).task.agme?.last_failure?.advisory===f.advisory);
  }

  const compact=compactStartupProjection(s);
  check("compact startup strictly smaller on live baseline",JSON.stringify(compact).length<JSON.stringify(startup).length);
  check("compact startup retains exact pending, restricted authority and phase",
    JSON.stringify(compact.pending_operations)===JSON.stringify(s.pending_operations)&&
    JSON.stringify(compact.pending_runs)===JSON.stringify(s.pending_runs)&&
    JSON.stringify(compact.authority.restricted_active)===JSON.stringify(s.authority.restricted_active)&&
    JSON.stringify(compact.phase)===JSON.stringify(s.phase));
  check("compact startup retains owner halt and detached count",compact.task.owner_directed_halt?.status===s.task.owner_directed_halt?.status&&compact.custody.detached_count===s.unpublished.detached.length);
  check("compact startup keeps exact unknown operation",JSON.stringify(compactStartupProjection(uncertainFixture).operation)===JSON.stringify(uncertainFixture.operation));
  check("compact startup requires detail before execution",compact.custody.detail_required_before_consequential_work===true&&compact.projection==="COMPACT_STARTUP_NOT_EXECUTION_AUTHORITY");
  check("compact startup excludes large archives and risks",!("unpublished" in compact)&&!("remaining_risks" in compact)&&compact.context.detail_pointers.includes("/remaining_risks"));
  const facts={gitVerified:true,stateValidated:true,observedHead:s.checkpoint.parent_sha,expectedHead:s.checkpoint.parent_sha,haltScopeReviewed:true,halted:false,authorityReviewed:true,custodyReviewed:true,risksReviewed:true};
  const route={id:"fixture-a",phase:s.phase.active,requirement:"fixture requirement",priority:0,existingRequirement:true,requirementOpen:true,prerequisitesVerified:true,authorityApplicable:true,routeAdmitted:true,conflictsWithUnresolvedWork:false,repeatOfConsumedOperation:false,independentOfBlockedRoute:true};
  const openState=clone(s);delete openState.task.owner_directed_halt;openState.pending_operations=[];openState.pending_runs=[];openState.operation.state="RECONCILED";openState.authority.restricted_active=[];
  const routeDecision=(state,overrides={},rs=[route])=>selectContinuationRoute(state,{...facts,...overrides},rs);
  check("route selection requires verified live head",routeDecision(openState,{observedHead:"0".repeat(40)}).decision==="RECONCILE_UNVERIFIED");
  check("recorded halt overrides optimistic caller",routeDecision({...openState,task:{...openState.task,owner_directed_halt:{status:"OWNER_STOP_DOCUMENTATION_REVIEW"}}}).decision==="HOLD_OWNER_HALT");
  check("pending work reconciled before halt",routeDecision({...openState,pending_runs:[{run_id:123}],task:{...openState.task,owner_directed_halt:{status:"OWNER_STOP_DOCUMENTATION_REVIEW"}}}).decision==="RECONCILE_PENDING");
  check("missing exact authority stops route",routeDecision(openState,{authorityReviewed:false}).decision==="RESOLVE_SCOPE");
  check("missing custody stops route",routeDecision(openState,{custodyReviewed:false}).decision==="RESOLVE_SCOPE");
  check("missing risk review stops route",routeDecision(openState,{risksReviewed:false}).decision==="RESOLVE_SCOPE");
  check("nearest feasible existing route selected",routeDecision(openState,{},[{...route,id:"fixture-b",priority:2},route]).route==="fixture-a");
  check("blocked route permits independently feasible alternative",routeDecision(openState,{},[{...route,prerequisitesVerified:false},{...route,id:"fixture-b",priority:2}]).route==="fixture-b");
  check("closed requirement not repeated",routeDecision(openState,{},[{...route,requirementOpen:false}]).decision==="PARK_BLOCKED_ROUTES");
  check("consumed operation not repeated",routeDecision(openState,{},[{...route,repeatOfConsumedOperation:true}]).decision==="PARK_BLOCKED_ROUTES");
  check("conflicting unpublished work blocks route",routeDecision(openState,{},[{...route,conflictsWithUnresolvedWork:true}]).decision==="PARK_BLOCKED_ROUTES");
  check("unproved independence blocks alternative",routeDecision(openState,{},[{...route,independentOfBlockedRoute:undefined}]).decision==="PARK_BLOCKED_ROUTES");
  check("wrong phase route rejected",routeDecision(openState,{},[{...route,phase:"P9"}]).decision==="REVIEW_ROUTES");
  check("route never grants authority",routeDecision(openState).authority_granted===false);
  const preparedState=clone(openState);preparedState.operation.state="PREPARED";
  check("prepared operation not displaced by another route",routeDecision(preparedState).decision==="REVIEW_PREPARED_OPERATION");
  check("owner halt still supersedes prepared operation",routeDecision({...preparedState,task:{...preparedState.task,owner_directed_halt:{status:"OWNER_STOP_DOCUMENTATION_REVIEW"}}}).decision==="HOLD_OWNER_HALT");
  check("unknown operation state cannot select route",routeDecision({...openState,operation:{...openState.operation,state:"UNRECOGNISED"}}).decision==="RECONCILE_UNVERIFIED");
  const guard=id=>({id,kind:"guard",policy:"RECHECK_AT_USE"});
  const plan={head:s.checkpoint.parent_sha,candidate:s.product.sha,recipe:s.product.sha,operation_id:"synthetic-plan",r0:true,authority_reviewed:true,no_replay:true,steps:[
    ...["head","authority","source","lock","host","licence","image","rights","resource","reuse_identity"].map(guard),
    {id:"focused",kind:"focused_test"},{id:"reuse",kind:"reuse"},{id:"build",kind:"build"},
    ...["host_at_use","rights_at_use","resource_at_use"].map(guard),{id:"integrate",kind:"integrate"},{id:"verify",kind:"verify"},{id:"settle",kind:"reconcile"}]};
  check("ordered integration plan admitted structurally",validateIntegrationPlan(plan).length===0);
  for(const [label,mutate] of [
    ["late licence guard",x=>x.steps.push(x.steps.splice(x.steps.findIndex(v=>v.id==="licence"),1)[0])],
    ["missing host guard",x=>x.steps=x.steps.filter(v=>v.id!=="host")],
    ["missing rights guard",x=>x.steps=x.steps.filter(v=>v.id!=="rights")],
    ["missing reuse identity",x=>x.steps=x.steps.filter(v=>v.id!=="reuse_identity")],
    ["missing at-use check",x=>x.steps=x.steps.filter(v=>v.id!=="host_at_use")],
    ["missing focused tests",x=>x.steps=x.steps.filter(v=>v.kind!=="focused_test")],
    ["missing reconciliation",x=>x.steps.pop()],
    ["missing operation identity",x=>x.operation_id=""],
    ["unsafe replay",x=>x.no_replay=false],
    ["not R0",x=>x.r0=false],
    ["wrong candidate format",x=>x.candidate="unknown"],
    ["late build after verification",x=>x.steps.splice(x.steps.length-1,0,{id:"late-build",kind:"build"})],
    ["late acquisition after integration",x=>x.steps.splice(x.steps.length-2,0,{id:"late-acquire",kind:"acquire"})],
    ["late reuse after integration",x=>x.steps.splice(x.steps.length-2,0,{id:"late-reuse",kind:"reuse"})],
    ["second integration",x=>x.steps.splice(x.steps.length-2,0,{id:"second-integration",kind:"integrate"})],
    ["second verification",x=>x.steps.splice(x.steps.length-1,0,{id:"second-verify",kind:"verify"})],
    ["early reconciliation",x=>x.steps.splice(x.steps.length-2,0,{id:"early-settle",kind:"reconcile"})],
    ["stale at-use guard before preparation",x=>{const i=x.steps.findIndex(v=>v.id==="host_at_use");x.steps.splice(x.steps.findIndex(v=>v.id==="build"),0,x.steps.splice(i,1)[0])}],
    ["at-use guard not rechecked",x=>x.steps.find(v=>v.id==="rights_at_use").policy="APPLICABLE"]
  ]){const bad=clone(plan);mutate(bad);check("integration plan rejects "+label,validateIntegrationPlan(bad).length>0)}

  return results;
}

export {compactStartupProjection, selectContinuationRoute, validateIntegrationPlan, diagnosticDecision, validateState, validateLiveReferences, recoveryDecision, selfTests, startupProjection, inspectCompactionSnapshot, recoverHistoricalField, validateRoutineDocumentationTransition, inspectPinnedEvidence};

function main(){
  const root=realpathSync(resolve(dirname(fileURLToPath(import.meta.url)),"../.."));
  const local=p=>{const f=realpathSync(resolve(root,p));const rel=relative(root,f);if(rel===".."||rel.startsWith("../")||rel.startsWith("..\\")||isAbsolute(rel)||!statSync(f).isFile())throw Error("outside repository or not a regular file");return f};
  const read=(p,cap)=>{const f=local(p);if(statSync(f).size>cap)throw Error("file bound exceeded");return readFileSync(f,"utf8")};
  const exists=p=>{try{local(p);return true}catch{return false}};
  const args=process.argv.slice(2);if(!(args.length===0||(args.length===1&&["--self-test","--startup","--startup-detail"].includes(args[0]))||(args.length===2&&args[0]==="--check-plan")))throw Error("usage: node docs/continuation/validate_state.mjs [--self-test|--startup|--startup-detail|--check-plan repository-relative.json]");
  const s=JSON.parse(read("CONTINUATION_STATE.json",262144));
  const score=read("docs/PROJECT_STATUS_CURRENT.md",2097152);
  const errors=validateState(s,score,exists);
  if(errors.length){console.error(errors.join("\n"));process.exitCode=1;return}
  if(args[0]==="--startup"){console.log(JSON.stringify(compactStartupProjection(s)));return}
  if(args[0]==="--startup-detail"){console.log(JSON.stringify(startupProjection(s)));return}
  if(args[0]==="--check-plan"){const problems=validateIntegrationPlan(JSON.parse(read(args[1],65536)));if(problems.length){console.error(problems.join("\n"));process.exitCode=1;return}console.log("PLAN_ORDER_OK (structural only; actual admission, live authority and runtime evidence separate)");return}
  console.log("STATE_STRUCTURE_OK (filesystem-only; exact Git fingerprints require a trusted HEAD tree; not CI, approval or acceptance proof)");
  if(args[0]==="--self-test"){const results=selfTests(s,score,exists);for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+r.label);console.log(results.filter(r=>r.pass).length+"/"+results.length+" pure checks");if(results.some(r=>!r.pass))process.exitCode=1}
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){try{main()}catch(e){console.error("CONTINUATION_VALIDATION_FAILED: "+e.message);process.exitCode=1}}
