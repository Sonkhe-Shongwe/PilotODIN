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
        waitNativeHotReview,applyNativeHotReview,beginNativeHotResume} from './rapid_warm_native_bridge.mjs';
const hash=x=>createHash('sha256').update(x).digest('hex');
const activation='a'.repeat(40), head='b'.repeat(40), ref='refs/heads/qa/standing-hosted-engineering';
function fixture(t,{wrongProducer=false}={}){
  const root=mkdtempSync(join(tmpdir(),'rapid-hot-external-'));
  t.after(()=>rmSync(root,{recursive:true,force:true})); // only fixture-owned temporary directory
  const put=(p,x)=>writeFileSync(join(root,p),typeof x==='string'?x:JSON.stringify(x),{flag:'wx'});
  const stamp=p=>fileStamp(root,p);
  let now=10000;
  const config={nativeHotExternal:activation};
  const plan={operation:'native-fixture',run:'123',attempt:1,candidate:'1'.repeat(40),tree:'2'.repeat(40),
    windowMs:240000,maxCorrections:1,nativeOwnedJob:true,nativeSettlementWitness:true,nativeHotPostClose:true,nativeHotExternal:activation,warmFrontend:{producerRun:'122',producerOperation:'warm-producer'},
    stages:Object.entries(nativeStageGraph).map(([id,deps])=>({id,deps,fingerprint:hash(id),
    outputs:[id+'.txt'],correctionPaths:id==='qa'?['expected.txt']:[]}))};
  const r=new Recovery(plan,journal(root),stamp,()=>now);
  put('expected.txt','23');
  put('frontend.txt','retained frontend fixture');
  const producer={operation:wrongProducer?'other-producer':'warm-producer',run:'122',attempt:1,candidate:plan.candidate,tree:plan.tree};
  const restore={stage:'frontend',key:r.key('frontend'),manifest:[stamp('frontend.txt')],producer};
  r.restore('frontend',restore,()=>true);
  for(const stage of Object.keys(nativeStageGraph).slice(1,-1)){r.start(stage);put(stage+'.txt',stage+' fixture');r.complete(stage);}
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
test('restored frontend retains exact historical producer during native HOT resume',async t=>{
  const f=fixture(t),{r,root,config}=f;
  const before=structuredClone(r.verified('frontend'));
  assert.equal(await waitNativeHotReview(r,root,config,{...quiet,read:f.reader()}),head);
  assert.equal(f.expected(),'23');
  await applyNativeHotReview(r,root,config,{read:f.reader()});
  beginNativeHotResume(r,root,config);
  f.put('qa.txt','24');r.complete('qa');r.finish();
  assert.deepEqual(r.verified('frontend'),before);
  assert.equal(r.verified('frontend').producer.run,'122');
  assert.equal(r.state.events.filter(e=>e.kind==='start'&&e.stage==='frontend').length,0);
  assert.equal(r.state.events.filter(e=>e.kind==='restore'&&e.stage==='frontend').length,1);
  assert.equal(r.state.events.filter(e=>e.kind==='reuse').length,5);
  assert.equal(r.state.events.filter(e=>e.kind==='start'&&e.stage==='qa').length,2);
});
test('wrong historical producer refuses native HOT resume',async t=>{
  const f=fixture(t,{wrongProducer:true});
  await waitNativeHotReview(f.r,f.root,f.config,{...quiet,read:f.reader()});
  await applyNativeHotReview(f.r,f.root,f.config,{read:f.reader()});
  assert.throws(()=>beginNativeHotResume(f.r,f.root,f.config),/NATIVE_HOT_WARM_PRODUCER/);
  assert.equal(f.r.current('qa').status,'invalidated');
  assert.equal(f.r.state.events.filter(e=>e.kind==='reuse').length,0);
});
