// RAPID stage recovery. Subordinate to CONTINUATION_STATE; no dispatch or authority grant.
import { createHash } from 'node:crypto';
import { existsSync, lstatSync, readFileSync, realpathSync, openSync, writeFileSync, fsyncSync, closeSync, renameSync } from 'node:fs';
import { resolve, relative, isAbsolute, dirname } from 'node:path';
const digest = b => createHash('sha256').update(b).digest('hex');
const hash = x => typeof x === 'string' && /^[a-f0-9]{64}$/.test(x);
const id = x => typeof x === 'string' && /^[a-zA-Z0-9_-]{1,96}$/.test(x);
const check = (condition, code) => { if (!condition) throw Error(code); };
const clone = x => JSON.parse(JSON.stringify(x));
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const safe = p => typeof p === 'string' && p.length <= 240 && p.split('/').every(x => /^[a-zA-Z0-9_.-]+$/.test(x) && x !== '.' && x !== '..');
const scoped = (root,p) => {
  check(safe(p),'PATH_SCOPE');
  let q = root;
  for (const part of p.split('/')) { q = resolve(q,part); if (existsSync(q)) check(!lstatSync(q).isSymbolicLink(),'PATH_ALIAS'); }
  const rel = relative(root,q);
  check(rel && !rel.startsWith('..') && !isAbsolute(rel),'PATH_SCOPE');
  return q;
};
export function fileStamp(root,p) {
  const q = scoped(realpathSync(root),p), st = lstatSync(q);
  check(st.isFile() && st.nlink === 1 && st.size <= 512*1024*1024,'FILE_SCOPE');
  const bytes = readFileSync(q), after = lstatSync(q);
  check(st.dev === after.dev && st.ino === after.ino && st.size === after.size && st.mtimeMs === after.mtimeMs && bytes.length === st.size,'FILE_DRIFT');
  return {path:p,bytes:bytes.length,sha256:digest(bytes)};
}
// Exclusive trusted runner owns this scratch root and is the only writer.
// A leftover .next is never overwritten: stop and reconcile after interruption.
export function journal(root,name='recovery.json') {
  root=realpathSync(root); const path=scoped(root,name), temp=scoped(root,name+'.next');
  const load=()=>{
    check(!existsSync(temp),'JOURNAL_INTERRUPTED');
    if (!existsSync(path)) return null;
    scoped(root,name);
    check(lstatSync(path).isFile() && lstatSync(path).nlink===1 && lstatSync(path).size <= 1024*1024,'JOURNAL_SCOPE');
    return JSON.parse(readFileSync(path,'utf8'));
  };
  return {load, save(expected,next){
    check(same(load(),expected),'JOURNAL_CONFLICT');
    const body=JSON.stringify(next); check(Buffer.byteLength(body)<=1024*1024,'JOURNAL_BOUND');
    const fd=openSync(temp,'wx',0o600);
    try {writeFileSync(fd,body);fsyncSync(fd);} finally {closeSync(fd);}
    renameSync(temp,path);
    // Directory flush is available on POSIX; Windows provider qualification remains separate.
    if(process.platform!=='win32'){const d=openSync(dirname(path),'r');try{fsyncSync(d);}finally{closeSync(d);}}
  }};
}
function validatePlan(p) {
  check(id(p.operation)&&id(p.run)&&Number.isSafeInteger(p.attempt)&&p.attempt>0&&/^[a-f0-9]{40}$/.test(p.candidate)&&/^[a-f0-9]{40}$/.test(p.tree),'PLAN_IDENTITY');
  check(Number.isSafeInteger(p.windowMs)&&p.windowMs>0&&p.windowMs<=300000&&Number.isSafeInteger(p.maxCorrections)&&p.maxCorrections>0&&p.maxCorrections<=3,'RECOVERY_BOUND');
  check(Array.isArray(p.stages)&&p.stages.length>0&&p.stages.length<=32,'PLAN_STAGES');
  const seen=new Set(), outputs=new Set();
  for(const s of p.stages){
    check(id(s.id)&&!seen.has(s.id)&&hash(s.fingerprint)&&Array.isArray(s.deps)&&new Set(s.deps).size===s.deps.length&&s.deps.every(x=>seen.has(x)),'PLAN_GRAPH');
    check(Array.isArray(s.outputs)&&s.outputs.length>0&&s.outputs.length<=64&&s.outputs.every(x=>safe(x)&&!outputs.has(x))&&new Set(s.outputs).size===s.outputs.length,'PLAN_OUTPUTS');
    check(Array.isArray(s.correctionPaths)&&s.correctionPaths.length<=16&&s.correctionPaths.every(safe)&&new Set(s.correctionPaths).size===s.correctionPaths.length,'PLAN_CORRECTION_SCOPE');
    seen.add(s.id);s.outputs.forEach(x=>outputs.add(x));
  }
  check(p.stages.every(s=>s.correctionPaths.every(x=>!outputs.has(x))),'PLAN_OUTPUT_CORRECTION_ALIAS');
}
// Adapters are trusted caller code, not model/job-supplied commands. No shell or network here.
export class Recovery {
  constructor(plan,store,stamp,now=Date.now){
    validatePlan(plan);this.plan=clone(plan);this.store=store;this.stamp=stamp;this.now=now;
    const prior=store.load();
    if(prior){check(same(prior.plan,plan),'PLAN_DRIFT');this.state=prior;this.validate();}
    else {this.state={plan:clone(plan),sequence:0,corrections:0,terminal:false,stages:Object.fromEntries(plan.stages.map(s=>[s.id,{status:'pending',fingerprint:s.fingerprint,manifest:null,producer:null}])),events:[]};store.save(null,this.state);}
  }
  validate(){const s=this.state;
    check(Number.isSafeInteger(s.sequence)&&s.sequence>=0&&Number.isSafeInteger(s.corrections)&&s.corrections>=0&&s.corrections<=this.plan.maxCorrections&&typeof s.terminal==='boolean'&&Array.isArray(s.events)&&s.events.length===s.sequence&&s.events.every((e,i)=>e.sequence===i+1),'JOURNAL_SEQUENCE');
    check(Object.keys(s.stages).length===this.plan.stages.length&&this.plan.stages.every(p=>{const a=s.stages[p.id];return a&&hash(a.fingerprint)&&['pending','running','verified','restored','failed','invalidated'].includes(a.status);}), 'JOURNAL_STAGES');
    check(Object.values(s.stages).filter(x=>x.status==='running').length<=1,'JOURNAL_RUNNING');
  }
  spec(k){const s=this.plan.stages.find(x=>x.id===k);check(s,'UNKNOWN_STAGE');return s;}
  change(kind,k,fn,detail={}){const prior=this.state,n=clone(prior);fn(n);n.events.push({sequence:++n.sequence,kind,stage:k,time:this.now(),...clone(detail)});this.store.save(prior,n);this.state=n;return clone(n);}
  open(){check(!this.state.terminal,'TERMINAL');}
  current(k){return this.state.stages[this.spec(k).id];}
  verified(k){const s=this.current(k),p=this.spec(k);check(['verified','restored'].includes(s.status)&&s.manifest&&s.producer,'DEPENDENCY_UNVERIFIED');check(same(s.manifest,p.outputs.map(x=>this.stamp(x))),'OUTPUT_DRIFT');for(const d of p.deps)this.verified(d);return s;}
  key(k){const p=this.spec(k),s=this.current(k);return digest(JSON.stringify({stage:k,fingerprint:s.fingerprint,dependencies:p.deps.map(d=>{const a=this.verified(d);return [d,a.key,a.manifest];})}));}
  ready(k){this.open();const s=this.current(k);check(['pending','invalidated'].includes(s.status),'STAGE_NOT_READY');check(!Object.values(this.state.stages).some(x=>['running','failed'].includes(x.status)),'STAGE_CONFLICT');return this.key(k);}
  start(k){const key=this.ready(k),inputs=this.spec(k).correctionPaths.map(x=>this.stamp(x));return this.change('start',k,n=>{n.stages[k].status='running';n.stages[k].key=key;n.stages[k].inputs=inputs;});}
  complete(k){this.open();const s=this.current(k);check(s.status==='running'&&s.key===this.key(k),'STAGE_NOT_RUNNING');check(same(s.inputs,this.spec(k).correctionPaths.map(x=>this.stamp(x))),'QA_INPUT_DRIFT');const manifest=this.spec(k).outputs.map(x=>this.stamp(x));return this.change('complete',k,n=>Object.assign(n.stages[k],{status:'verified',manifest,producer:{operation:this.plan.operation,run:this.plan.run,attempt:this.plan.attempt,candidate:this.plan.candidate,tree:this.plan.tree}}));}
  fail(k,code,settlement){this.open();check(this.current(k).status==='running','STAGE_NOT_RUNNING');check(id(code),'FAILURE_CODE');const recoverable=code==='QA_ASSERTION'&&settlement==='OBSERVED_SETTLED'&&this.spec(k).correctionPaths.length>0&&this.state.corrections<this.plan.maxCorrections;
    return this.change('failure',k,n=>{n.stages[k].status='failed';n.stages[k].failure={code,settlement,sequence:n.sequence+1,deadline:this.now()+this.plan.windowMs};if(!recoverable)n.terminal=true;},{code,settlement});}
  expire(k){this.open();const s=this.current(k);check(s.status==='failed'&&this.now()>s.failure.deadline,'RECOVERY_NOT_EXPIRED');return this.change('expired',k,n=>{n.terminal=true;});}
  abort(){this.open();return this.change('abort',null,n=>{n.terminal=true;});}
  // A caller must verify an exact reviewed correction against its trusted control channel.
  // Review function returns true only for an admitted receipt; no command is applied here.
  correct(k,c,review){this.open();const s=this.current(k),p=this.spec(k),f=s.failure;
    check(s.status==='failed'&&f.code==='QA_ASSERTION'&&f.settlement==='OBSERVED_SETTLED','NOT_RECOVERABLE');
    check(this.now()<=f.deadline&&this.state.corrections<this.plan.maxCorrections,'RECOVERY_EXPIRED');
    check(c.operation===this.plan.operation&&c.run===this.plan.run&&c.attempt===this.plan.attempt&&c.candidate===this.plan.candidate&&c.tree===this.plan.tree&&c.stage===k&&c.sequence===this.state.sequence+1&&c.failureSequence===f.sequence,'CORRECTION_IDENTITY');
    check(c.previousFingerprint===s.fingerprint&&hash(c.nextFingerprint)&&c.nextFingerprint!==s.fingerprint&&Array.isArray(c.changes)&&c.changes.length>0&&c.changes.length<=p.correctionPaths.length,'CORRECTION_FINGERPRINT');
    check(new Set(c.changes.map(x=>x.path)).size===c.changes.length&&c.changes.every(x=>p.correctionPaths.includes(x.path)&&hash(x.before)&&hash(x.after)&&x.before!==x.after&&s.inputs.some(y=>y.path===x.path&&y.sha256===x.before)&&this.stamp(x.path).sha256===x.after),'CORRECTION_PATH_HASH');
    check(s.inputs.every(x=>c.changes.some(y=>y.path===x.path)||same(x,this.stamp(x.path))),'UNREVIEWED_INPUT_DRIFT');
    check(typeof review==='function'&&review(clone(c))===true,'CORRECTION_NOT_ADMITTED');
    for(const d of p.deps)this.verified(d);
    const invalid=new Set([k]);for(const a of this.plan.stages)if(a.deps.some(d=>invalid.has(d)))invalid.add(a.id);
    return this.change('correction',k,n=>{n.corrections++;for(const a of invalid){const old=n.stages[a];n.stages[a]={status:'invalidated',fingerprint:a===k?c.nextFingerprint:old.fingerprint,manifest:null,producer:null};}},{correction:c});}
  // Caller must already have admitted storage/sharing, producer and exact restore.
  restore(k,receipt,admit){const key=this.ready(k),p=this.spec(k),producer=receipt.producer;
    const freshInvocation=this.plan.localProjection?.role==='consumer'&&
      this.plan.operation==='P4-PDP-06-07-CONDITIONAL-INTEGRATED-01'&&
      producer?.operation===this.plan.operation&&producer.run===this.plan.run&&producer.attempt===this.plan.attempt&&
      Number.isSafeInteger(producer.processPid)&&producer.processPid>0&&producer.processPid!==this.plan.localProjection.processPid;
    check(receipt.key===key&&receipt.stage===k&&producer&&(producer.run!==this.plan.run||freshInvocation)&&typeof admit==='function'&&admit(clone(receipt))===true,'RESTORE_NOT_ADMITTED');
    const manifest=p.outputs.map(x=>this.stamp(x));check(same(manifest,receipt.manifest),'RESTORE_OUTPUT_DRIFT');
    return this.change('restore',k,n=>Object.assign(n.stages[k],{status:'restored',key,manifest,producer:clone(receipt.producer)}));}
  finish(){this.open();for(const s of this.plan.stages)this.verified(s.id);return this.change('finish',null,n=>{n.terminal=true;});}
}

// Native recovery admission planning. This does not restore, dispatch or grant
// authority; the existing Recovery.restore/verified and binding own actual use.
// Input fingerprints must be computed independently for the complete component
// recipe/toolchain/locks/source/resources, not inferred merely from a path diff.
export const nativeStageGraph = Object.freeze({
  frontend: [], engine: [], runtime: [], resources: ['runtime'],
  kit: ['frontend','engine','runtime','resources'], qa: ['kit']
});
export function planNativeResume(input) {
  const names=Object.keys(nativeStageGraph);
  const {current,previous,retained,mode,run,settlement}=input??{};
  check(['HOT','WARM','COLD'].includes(mode)&&id(run),'NATIVE_RESUME_SCOPE');
  check(['OBSERVED_SETTLED','NO_SESSION_STARTED','UNKNOWN'].includes(settlement),'NATIVE_RESUME_SETTLEMENT');
  check(current&&previous&&retained&&typeof retained==='object'&&!Array.isArray(retained),'NATIVE_RESUME_INPUT');
  check(Object.keys(current).length===names.length&&names.every(k=>hash(current[k])),'NATIVE_RESUME_FINGERPRINT');
  check(Object.keys(previous).every(k=>names.includes(k)&&hash(previous[k]))&&Object.keys(retained).every(k=>names.includes(k)),'NATIVE_RESUME_INPUT');
  const rows={}, blocked=settlement==='UNKNOWN'&&mode!=='COLD';
  for(const k of names){
    const deps=nativeStageGraph[k];
    const changed=previous[k]!==current[k];
    const dependencyChanged=deps.some(d=>rows[d].invalidated);
    const invalidated=changed||dependencyChanged;
    const receipt=retained[k];
    let action='BUILD',reason=changed?'INPUT_CHANGED':dependencyChanged?'DEPENDENCY_INVALIDATED':'NO_ADMITTED_OUTPUT';
    if(k==='qa'){action='VERIFY';reason=invalidated?'AFFECTED_VERIFICATION':'FRESH_VERIFICATION_REQUIRED';}
    else if(blocked){action='BLOCKED';reason='UNKNOWN_SETTLEMENT';}
    else if(!invalidated&&mode!=='COLD'&&receipt){
      // A downstream output is eligible only if every dependency has a
      // verified retained output; a dependency build cannot be assumed identical.
      const depsRetained=deps.every(d=>['REUSE','RESTORE'].includes(rows[d].action));
      const identity=receipt.fingerprint===current[k]&&id(receipt.producerRun)&&
        hash(receipt.manifestSha256)&&Number.isSafeInteger(receipt.bytes)&&receipt.bytes>0&&
        receipt.bytes<=8*1024**3&&receipt.integrityVerified===true&&receipt.provenanceVerified===true&&
        receipt.rightsVerified===true&&receipt.settlementVerified===true;
      if(!depsRetained){reason='DEPENDENCY_OUTPUT_NOT_RETAINED';}
      else if(!identity){reason='OUTPUT_ADMISSION_INCOMPLETE';}
      else if(mode==='HOT'&&receipt.producerRun===run&&receipt.sameJobVerified===true){
        action='REUSE';reason='COMPATIBLE_SAME_JOB_OUTPUT';
      }else if(mode==='WARM'&&receipt.producerRun!==run&&receipt.storageAdmitted===true&&
        receipt.sharingAdmitted===true&&receipt.capacityVerified===true&&receipt.exactKeyVerified===true){
        action='RESTORE';reason='COMPATIBLE_CROSS_RUN_OUTPUT';
      }else{reason='RETENTION_SCOPE_NOT_ADMITTED';}
    }
    if(blocked&&k==='qa'){action='BLOCKED';reason='UNKNOWN_SETTLEMENT';}
    rows[k]={action,reason,invalidated};
  }
  // Aggregate retained bytes are an additional planning bound, not a live
  // provider capacity observation. Do not suggest partial restore on overflow.
  const restoreBytes=names.filter(k=>rows[k].action==='RESTORE').reduce((n,k)=>n+retained[k].bytes,0);
  check(restoreBytes<=8*1024**3,'NATIVE_RESUME_AGGREGATE_BOUND');
  return {scope:'NATIVE_RESUME_PLAN_ONLY',mode,stages:rows,
    earliest:names.find(k=>['BUILD','VERIFY','BLOCKED'].includes(rows[k].action))??null,
    restoreBytes,executionAuthorized:false,formalCredit:0};
}

// Execute the already admitted stage graph with trusted, synchronous adapters.
// This deliberately does not make an advisory plan or a receipt into authority.
// Caller owns actual host, rights, storage and settlement observations, including
// each materializer's confinement to fresh owned scratch and failure cleanup.
export function executeRecoveryStages(recovery,{build,retained,restore={},admitRestore,settlement}={}){
  const r=recovery;
  r.open();
  check(typeof build==='function'&&typeof retained==='function'&&typeof settlement==='function'&&
    restore&&typeof restore==='object'&&!Array.isArray(restore),'EXECUTOR_ADAPTER_SCOPE');
  const stages=r.plan.stages;
  check(stages.every((s,i)=>s.id!=='qa'||i===stages.length-1)&&
    Object.keys(restore).every(k=>k!=='qa'&&stages.some(s=>s.id===k)),'EXECUTOR_STAGE_SCOPE');
  const settled=stage=>{
    const value=settlement(stage);
    check(value==='OBSERVED_SETTLED'||value==='NO_SESSION_STARTED','EXECUTOR_UNKNOWN_SETTLEMENT');
    return value;
  };
  const actions=[];
  // No inferred recovery from a failed/running stage. An exact correction or
  // independent terminal reconciliation must already have occurred.
  check(!Object.values(r.state.stages).some(s=>['running','failed'].includes(s.status)),'EXECUTOR_STAGE_CONFLICT');
  try{
    for(const spec of stages){
      const k=spec.id;
      settled(k);
      const current=r.current(k);
      if(['verified','restored'].includes(current.status)){
        // QA always executes on a new/resumed verification path.
        check(k!=='qa','EXECUTOR_FRESH_QA_REQUIRED');
        const verified=clone(r.verified(k));
        check(typeof verified.producer.run==='string'&&
          (current.status==='restored'||(verified.producer.run===r.plan.run&&
           verified.producer.operation===r.plan.operation&&verified.producer.attempt===r.plan.attempt&&
           verified.producer.candidate===r.plan.candidate&&verified.producer.tree===r.plan.tree)),'EXECUTOR_RETAINED_PRODUCER');
        check(retained(k,clone(verified))===true,'EXECUTOR_RETAINED_NOT_ADMITTED');
        settled(k);
        check(same(clone(r.verified(k)),verified),'EXECUTOR_RETAINED_STATE_DRIFT');
        r.change('reuse',k,()=>{},{key:verified.key,producer:verified.producer});
        actions.push({stage:k,action:'REUSE'});
        continue;
      }
      const entry=Object.hasOwn(restore,k)?restore[k]:undefined;
      if(entry!==undefined){
        const key=r.ready(k);
        check(entry&&typeof entry.materialize==='function'&&entry.receipt&&
          entry.receipt.stage===k&&entry.receipt.key===key&&entry.receipt.producer&&
          id(entry.receipt.producer.run)&&entry.receipt.producer.run!==r.plan.run&&
          typeof admitRestore==='function','EXECUTOR_RESTORE_SCOPE');
        const receipt=clone(entry.receipt);
        // Admission must precede any output writes; no implicit fallback build.
        check(admitRestore(k,clone(receipt))===true,'EXECUTOR_RESTORE_NOT_ADMITTED');
        settled(k);
        check(entry.materialize(clone(receipt))===true,'EXECUTOR_RESTORE_NOT_MATERIALIZED');
        settled(k);
        r.restore(k,receipt,c=>same(c,receipt)&&admitRestore(k,clone(c))===true);
        r.verified(k);
        actions.push({stage:k,action:'RESTORE'});
        continue;
      }
      r.start(k);
      try{
        check(build(k)===true,'EXECUTOR_BUILD_NOT_VERIFIED');
        settled(k);
        r.complete(k);
        r.verified(k);
      }catch(error){
        // Keep the first exception. Never retry an unknown or partial build.
        if(!r.state.terminal&&r.current(k).status==='running'){
          try{r.fail(k,'UNCLASSIFIED_STAGE_FAILURE','UNKNOWN');}catch{}
        }
        throw error;
      }
      actions.push({stage:k,action:k==='qa'?'VERIFY':'BUILD'});
    }
    return {actions,formalCredit:0};
  }catch(error){
    // A refused retained output/partial restore is terminal for this run.
    if(!r.state.terminal){try{r.abort();}catch{}}
    throw error;
  }
}
