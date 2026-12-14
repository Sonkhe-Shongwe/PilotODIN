// Narrow pilot adapter: public GitHub READS only; fixed numeric QA fixture, never code.
import { createHash } from 'node:crypto';
import { openSync, writeFileSync, fsyncSync, closeSync, renameSync, realpathSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { fileStamp } from './rapid_recovery.mjs';
const repo='Sonkhe-Shongwe/PilotODIN', branch='qa/standing-hosted-engineering';
export const correctionPath='qa/hosted-engineering/recovery-correction.json';
export const waitStep='RAPID recovery waiting for reviewed QA correction';
const base=`https://api.github.com/repos/${repo}/`;
const check=(ok,code)=>{if(!ok)throw Error(code);};
const sha=x=>typeof x==='string'&&/^[0-9a-f]{40}$/.test(x);
const hex=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const hash=x=>createHash('sha256').update(x).digest('hex');
const keys=(x,k)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).sort().join('|')===k.split('|').sort().join('|');
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
// No token, external URL, redirect or arbitrary endpoint supplied by a correction.
export async function githubRead(path,fetcher=fetch){
  check(path===`git/ref/heads/${branch}`||/^commits\/[a-f0-9]{40}$/.test(path)||new RegExp('^contents/'+correctionPath.replaceAll('.','\\.')+'\\?ref=[a-f0-9]{40}$').test(path),'CHANNEL_ENDPOINT');
  const r=await fetcher(base+path,{method:'GET',redirect:'error',cache:'no-store',headers:{Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'},signal:AbortSignal.timeout(8000)});
  check(r.status===200&&r.body,'CHANNEL_HTTP');const reader=r.body.getReader();let chunks=[],size=0;
  try{for(;;){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;check(size<=131072,'CHANNEL_RESPONSE_BOUND');chunks.push(value);}}finally{await reader.cancel().catch(()=>{});}
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}
// One non-force direct child of the admitted activation, one exact changed file.
export async function readCorrection(read,activation){
  check(sha(activation),'ACTIVATION_IDENTITY');
  const ref=await read(`git/ref/heads/${branch}`);
  check(ref.ref===`refs/heads/${branch}`&&ref.object?.type==='commit'&&sha(ref.object.sha),'CONTROL_REF');
  const head=ref.object.sha;if(head===activation)return null;
  const c=await read('commits/'+head);
  check(c.sha===head&&c.parents?.length===1&&c.parents[0].sha===activation&&c.files?.length===1&&c.files[0].filename===correctionPath&&['added','modified'].includes(c.files[0].status)&&sha(c.files[0].sha),'CONTROL_COMMIT_SCOPE');
  const file=await read(`contents/${correctionPath}?ref=${head}`);
  check(file.type==='file'&&file.path===correctionPath&&file.sha===c.files[0].sha&&file.encoding==='base64'&&Number.isSafeInteger(file.size)&&file.size>0&&file.size<=4096&&typeof file.content==='string'&&file.content.length<=6000,'CONTROL_FILE_SCOPE');
  const raw=Buffer.from(file.content,'base64');check(raw.length===file.size&&raw.toString('base64')===file.content.replace(/\s/g,''),'CONTROL_ENCODING');
  const gitBlob=createHash('sha1').update(`blob ${raw.length}\0`).update(raw).digest('hex');check(gitBlob===file.sha,'CONTROL_BLOB_HASH');
  // Ref stability is rechecked after reading immutable commit content.
  const final=await read(`git/ref/heads/${branch}`);check(final.ref===ref.ref&&final.object?.sha===head&&final.object?.type==='commit','CONTROL_REF_DRIFT');
  return {head,receipt:JSON.parse(raw.toString('utf8'))};
}
export function validateReceipt(recovery,activation,envelope){
  const {head,receipt:r}=envelope,p=recovery.plan,s=recovery.current('qa'),f=s.failure;
  check(sha(activation)&&sha(head)&&head!==activation&&keys(r,'schema|activation|operation|run|attempt|candidate|tree|stage|sequence|failureSequence|previousFingerprint|before|after|expected'),'RECEIPT_SCHEMA');
  check(r.schema===1&&r.activation===activation&&r.operation===p.operation&&r.run===p.run&&r.attempt===p.attempt&&r.candidate===p.candidate&&r.tree===p.tree&&r.stage==='qa'&&r.sequence===recovery.state.sequence+1&&r.failureSequence===f?.sequence,'RECEIPT_IDENTITY');
  check(!recovery.state.terminal&&s.status==='failed'&&f.code==='QA_ASSERTION'&&f.settlement==='OBSERVED_SETTLED'&&recovery.now()<=f.deadline&&recovery.state.corrections<p.maxCorrections,'RECEIPT_STATE');
  check(same(recovery.spec('qa').correctionPaths,['expected.txt'])&&s.inputs?.length===1&&s.inputs[0].path==='expected.txt'&&hex(r.before)&&hex(r.after)&&r.before===s.inputs[0].sha256&&r.previousFingerprint===s.fingerprint&&r.before!==r.after,'RECEIPT_INPUT');
  check(typeof r.expected==='string'&&/^(0|[1-9][0-9]{0,5})$/.test(r.expected)&&hash(r.expected)===r.after&&r.after!==s.fingerprint,'RECEIPT_VALUE');
  for(const d of recovery.spec('qa').deps)recovery.verified(d);
  return {operation:r.operation,run:r.run,attempt:r.attempt,candidate:r.candidate,tree:r.tree,stage:'qa',sequence:r.sequence,failureSequence:r.failureSequence,previousFingerprint:r.previousFingerprint,nextFingerprint:r.after,changes:[{path:'expected.txt',before:r.before,after:r.after}]};
}
// Only trusted exclusive scratch; no path from network used for filesystem writes.
export function applyCorrection(recovery,root,activation,envelope){
  const c=validateReceipt(recovery,activation,envelope);root=realpathSync(root);
  check(fileStamp(root,'expected.txt').sha256===c.changes[0].before,'PRE_APPLY_DRIFT');
  const tmp=join(root,'expected.txt.next');check(!existsSync(tmp),'CORRECTION_INTERRUPTED');
  const fd=openSync(tmp,'wx',0o600);try{writeFileSync(fd,envelope.receipt.expected);fsyncSync(fd);}finally{closeSync(fd);}
  renameSync(tmp,join(root,'expected.txt'));
  // Any exception after write stops this run; no automatic replay of a partial correction.
  return recovery.correct('qa',c,actual=>same(actual,c));
}
// Monotonic bounded polling; no runner writes to GitHub, no status token.
export async function waitForEnvelope(recovery,activation,{read=githubRead,sleep=ms=>new Promise(r=>setTimeout(r,ms)),monotonic=()=>performance.now(),emit=console.log,review=()=>true}={}){
  const s=recovery.current('qa');check(!recovery.state.terminal&&s.status==='failed'&&s.failure.code==='QA_ASSERTION'&&s.failure.settlement==='OBSERVED_SETTLED','WAIT_STATE');
  const remaining=Math.min(240000,s.failure.deadline-recovery.now());check(remaining>0,'WAIT_EXPIRED');const end=monotonic()+remaining;
  emit(JSON.stringify({kind:'RAPID_RECOVERY_WAIT',operation:recovery.plan.operation,run:recovery.plan.run,attempt:recovery.plan.attempt,stage:'qa',failureSequence:s.failure.sequence,sequence:recovery.state.sequence+1}));
  try{for(let polls=0;polls<16&&monotonic()<end&&recovery.now()<=s.failure.deadline;polls++){
    const envelope=await readCorrection(read,activation);check(monotonic()<end&&recovery.now()<=s.failure.deadline,'WAIT_EXPIRED');
    if(envelope){validateReceipt(recovery,activation,envelope);check(review(envelope)===true,'RECEIPT_REVIEW_SCOPE');return envelope;}
    await sleep(Math.min(15000,Math.max(0,end-monotonic())));
  }throw Error('WAIT_EXPIRED');}catch(e){if(!recovery.state.terminal)recovery.abort();throw e;}
}

// Existing pilot API: preserve one bounded correction and terminal refusal.
export async function waitForCorrection(recovery,root,activation,options={}){
  try{const envelope=await waitForEnvelope(recovery,activation,options);applyCorrection(recovery,root,activation,envelope);(options.emit??console.log)(JSON.stringify({kind:'RAPID_RECOVERY_ACCEPTED',commit:envelope.head,sequence:recovery.state.sequence}));return envelope.head;}catch(e){if(!recovery.state.terminal)recovery.abort();throw e;}
}
