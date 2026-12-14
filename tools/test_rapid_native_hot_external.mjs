// Real Recovery journal and native bridge, synthetic receipts and mocked public read transport.
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtempSync,rmSync,writeFileSync,readFileSync,existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Recovery,journal,fileStamp,nativeStageGraph} from './rapid_recovery.mjs';
import {correctionPath,waitForCorrection} from './rapid_recovery_channel.mjs';
import {recordNativeJob,recordNativeSettlement,failNativeHotAssertion,applyNativeHotCorrection,
        waitNativeHotReview,applyNativeHotReview,beginNativeHotResume} from './rapid_assembly_recovery.mjs';
const hash=x=>createHash('sha256').update(x).digest('hex');
const activation='a'.repeat(40), head='b'.repeat(40), ref='refs/heads/qa/standing-hosted-engineering';
function fixture(t){
  const root=mkdtempSync(join(tmpdir(),'rapid-hot-external-'));
  t.after(()=>rmSync(root,{recursive:true,force:true})); // only fixture-owned temporary directory
  const put=(p,x)=>writeFileSync(join(root,p),typeof x==='string'?x:JSON.stringify(x),{flag:'wx'});
  const stamp=p=>fileStamp(root,p);
  let now=10000;
  const config={nativeHotExternal:activation};
  const plan={operation:'native-fixture',run:'123',attempt:1,candidate:'1'.repeat(40),tree:'2'.repeat(40),
    windowMs:240000,maxCorrections:1,nativeOwnedJob:true,nativeSettlementWitness:true,nativeHotPostClose:true,nativeHotExternal:activation,
    stages:Object.entries(nativeStageGraph).map(([id,deps])=>({id,deps,fingerprint:hash(id),
    outputs:[id+'.txt'],correctionPaths:id==='qa'?['expected.txt']:[]}))};
  const r=new Recovery(plan,journal(root),stamp,()=>now);
  put('expected.txt','23');
  for(const stage of Object.keys(nativeStageGraph).slice(0,-1)){r.start(stage);put(stage+'.txt',stage+' fixture');r.complete(stage);}
  r.start('qa');
  const identity={operation:plan.operation,run:plan.run,attempt:plan.attempt,candidate:plan.candidate,tree:plan.tree,
    startSequence:r.state.sequence,kitManifest:r.current('kit').manifest};
  put('native-job-observation.json',{schema:1,scope:'OWNED_JOB_OBSERVATION_ONLY',identity,session:1,status:'OBSERVED_DRAIN',
    total:2,retainedHandles:2,exitCode:0,repeatedZero:true,externalRolesQualified:false,endpointsQualified:false,scratchQualified:false,recoverable:false});
  recordNativeJob(r,root);
  const rows=['OrderID,Segment,Amount,ReviewGroup'];
  for(let i=0;i<24;i++){const seg=i===2?' North ':i%2===0?'North':'South';const group=i===4?'':i%2===0?'Green':'Blue';rows.push('C'+String(i+1).padStart(4,'0')+','+seg+','+((i+1)*7)+','+group);}
  const raw=rows.join('\n')+'\n';
  put('rapid_synthetic_revenue.csv',raw);
  assert.equal(stamp('rapid_synthetic_revenue.csv').sha256,'c3dc6ef24f791c1ce1dea7f2de2de8e4f6d05d64f18aea5519475d27608043d2');
  const data={bytes:Buffer.byteLength(raw),sha256:hash(raw)};
  put('native-post-close-settlement.json',{schema:1,scope:'NATIVE_POST_CLOSE_SAMPLED_SETTLEMENT_ONLY',identity,ownedJobDrain:true,
    newSurvivors:0,profileInventories:[{entries:1,...data}],source:data,fullSettlement:false,recoveryAdmitted:false});
  recordNativeSettlement(r,root);
  put('native-hot-observation.json',{schema:1,scope:'ACTUAL_POST_CLOSE_ENDPOINT_ASSERTION_ONLY',identity,rows:24,columns:4,
    external:{...data,endpoint_sha256:'a'.repeat(64)},managed:{...data,endpoint_sha256:'b'.repeat(64)}});
  failNativeHotAssertion(r,root);
  const receipt={schema:1,activation,operation:plan.operation,run:plan.run,attempt:1,candidate:plan.candidate,tree:plan.tree,stage:'qa',
    sequence:r.state.sequence+1,failureSequence:r.current('qa').failure.sequence,previousFingerprint:r.current('qa').fingerprint,
    before:hash('23'),after:hash('24'),expected:'24'};
  function reader(changes={},options={}){
    const raw=Buffer.from(JSON.stringify({...receipt,...changes}));const sha=createHash('sha1').update('blob '+raw.length+'\0').update(raw).digest('hex');
    let calls=0;
    return async path=>{
      if(path==='git/ref/heads/qa/standing-hosted-engineering'){calls++;return {ref,object:{type:'commit',sha:options.noCommit?activation:options.refDrift&&calls>1?'c'.repeat(40):head}};}
      if(path==='commits/'+head)return {sha:head,parents:[{sha:options.wrongParent?'d'.repeat(40):activation}],files:[{filename:correctionPath,status:'modified',sha}]};
      if(path==='contents/'+correctionPath+'?ref='+head)return {type:'file',path:correctionPath,sha,encoding:'base64',size:raw.length,content:raw.toString('base64')};
      throw Error('UNEXPECTED_READ');
    };
  }
  return {root,r,config,put,stamp,receipt,reader,advance:ms=>now+=ms,expected:()=>readFileSync(join(root,'expected.txt'),'utf8')};
}
const quiet={emit:()=>{}};
test('review wait is read-only; fresh apply resumes QA and retains five exact stages',async t=>{
  const f=fixture(t), {r,root,config}=f;
  const before=Object.fromEntries(Object.keys(nativeStageGraph).slice(0,-1).map(k=>[k,structuredClone(r.verified(k))]));
  const seq=r.state.sequence;
  assert.equal(await waitNativeHotReview(r,root,config,{...quiet,read:f.reader()}),head);
  assert.equal(f.expected(),'23');assert.equal(r.state.sequence,seq);assert.equal(r.state.corrections,0);
  // Re-open durable journal, as the real Python adapter does between commands.
  const resumed=new Recovery(r.plan,journal(root),f.stamp,r.now);
  assert.equal(await applyNativeHotReview(resumed,root,config,{read:f.reader()}),head);
  assert.equal(f.expected(),'24');assert.equal(resumed.current('qa').status,'invalidated');
  beginNativeHotResume(resumed,root,config);
  f.put('qa.txt','24');resumed.complete('qa');resumed.finish();
  assert.equal(resumed.state.corrections,1);assert.equal(resumed.state.terminal,true);
  assert.deepEqual(resumed.state.events.filter(e=>e.kind==='reuse').map(e=>e.stage),Object.keys(before));
  for(const [k,v] of Object.entries(before))assert.deepEqual(resumed.verified(k),v);
  assert.equal(resumed.state.events.filter(e=>e.kind==='start'&&e.stage==='qa').length,2);
  assert.equal(resumed.state.events.filter(e=>e.kind==='native-hot-external-review')[0].commit,head);
});
test('fixed local correction cannot bypass external review',t=>{const f=fixture(t);assert.throws(()=>applyNativeHotCorrection(f.r,f.root),/NATIVE_HOT_CORRECTION_ORDER/);assert.equal(f.expected(),'23');});
test('wrong value is refused before scratch write',async t=>{const f=fixture(t);await assert.rejects(waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader({expected:'25',after:hash('25')})}),/NATIVE_HOT_EXTERNAL_VALUE/);assert.equal(f.expected(),'23');assert.equal(f.r.state.terminal,true);});
test('wrong run identity refused',async t=>{const f=fixture(t);await assert.rejects(waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader({run:'999'})}),/RECEIPT_IDENTITY/);assert.equal(f.expected(),'23');});
test('wrong sequence refused',async t=>{const f=fixture(t);await assert.rejects(waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader({sequence:1})}),/RECEIPT_IDENTITY/);assert.equal(f.expected(),'23');});
test('wrong direct parent refused',async t=>{const f=fixture(t);await assert.rejects(waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader({},{wrongParent:true})}),/CONTROL_COMMIT_SCOPE/);assert.equal(f.expected(),'23');});
test('moving control ref refused',async t=>{const f=fixture(t);await assert.rejects(waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader({},{refDrift:true})}),/CONTROL_REF_DRIFT/);assert.equal(f.expected(),'23');});
test('review changed between read and apply refused',async t=>{const f=fixture(t);await waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader()});await assert.rejects(applyNativeHotReview(f.r,f.root,f.config,{read:f.reader({sequence:1})}),/NATIVE_HOT_REVIEW_DRIFT/);assert.equal(f.expected(),'23');});
test('deadline expires before application',async t=>{const f=fixture(t);await waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader()});f.advance(240001);await assert.rejects(applyNativeHotReview(f.r,f.root,f.config,{read:f.reader()}),/RECEIPT_STATE/);assert.equal(f.expected(),'23');});
test('component output drift before application refuses correction',async t=>{const f=fixture(t);await waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader()});writeFileSync(join(f.root,'engine.txt'),'drift');await assert.rejects(applyNativeHotReview(f.r,f.root,f.config,{read:f.reader()}),/OUTPUT_DRIFT/);assert.equal(f.expected(),'23');});
test('settlement witness drift before apply refused',async t=>{const f=fixture(t);await waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader()});writeFileSync(join(f.root,'native-post-close-settlement.json'),'{}');await assert.rejects(applyNativeHotReview(f.r,f.root,f.config,{read:f.reader()}),/NATIVE_SETTLEMENT_WITNESS_UNVERIFIED/);assert.equal(f.expected(),'23');});
test('review receipt drift after application blocks resumption',async t=>{const f=fixture(t);await waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader()});await applyNativeHotReview(f.r,f.root,f.config,{read:f.reader()});writeFileSync(join(f.root,'native-hot-review.json'),'{}');assert.throws(()=>beginNativeHotResume(f.r,f.root,f.config),/NATIVE_HOT_EXTERNAL_REVIEW_UNVERIFIED/);});
test('bounded wait without correction is terminal',async t=>{const f=fixture(t);let elapsed=0;await assert.rejects(waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader({},{noCommit:true}),monotonic:()=>elapsed,sleep:async ms=>{elapsed+=ms;f.advance(ms)}}),/WAIT_EXPIRED/);assert.equal(f.r.state.terminal,true);assert.equal(f.expected(),'23');assert.equal(existsSync(join(f.root,'native-hot-review.json')),false);});
test('existing pilot wrapper still applies one reviewed correction',async t=>{const f=fixture(t);assert.equal(await waitForCorrection(f.r,f.root,activation,{...quiet,read:f.reader()}),head);assert.equal(f.expected(),'24');assert.equal(f.r.state.corrections,1);});
