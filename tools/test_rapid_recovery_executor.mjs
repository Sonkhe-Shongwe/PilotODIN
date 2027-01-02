import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,copyFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {Recovery,journal,fileStamp,executeRecoveryStages} from './rapid_recovery.mjs';

const hash=x=>createHash('sha256').update(x).digest('hex');
const names=['frontend','engine','runtime','resources','kit','qa'];
function fixture(t){
 const root=mkdtempSync(join(tmpdir(),'rapid-execute-'));t.after(()=>rmSync(root,{recursive:true,force:true}));
 const plan={operation:'fixture',run:'run1',attempt:1,candidate:'1'.repeat(40),tree:'2'.repeat(40),windowMs:240000,maxCorrections:1,
 stages:names.map(id=>({id,deps:id==='kit'?names.slice(0,4):id==='qa'?['kit']:id==='resources'?['runtime']:[],fingerprint:hash(id),outputs:[id+'.out'],correctionPaths:id==='qa'?['expected.txt']:[]}))};
 const open=(p=plan,ledger='recovery.json')=>new Recovery(p,journal(root,ledger),x=>fileStamp(root,x));
 const put=(p,x)=>writeFileSync(join(root,p),x);
 const built=[];
 const build=k=>{built.push(k);if(k==='engine'){
   put('engine.c','#include <stdio.h>\nint main(void){puts("42");return 0;}\n');execFileSync('cc',[join(root,'engine.c'),'-o',join(root,'engine.out')]);
 }else if(k==='qa'){assert.equal(execFileSync(join(root,'engine.out'),{encoding:'utf8'}).trim(),readFileSync(join(root,'expected.txt'),'utf8'));put('qa.out','pass');}
 else put(k+'.out',k+'-fixture');return true;};
 const adapters={build,retained:()=>true,settlement:()=> 'OBSERVED_SETTLED'};
 const seed=r=>{for(const k of names.slice(0,-1)){r.start(k);build(k);r.complete(k);}};
 put('expected.txt','42');
 return {root,plan,open,put,built,build,adapters,seed};
}
test('HOT corrected QA invokes no successful builder again',t=>{
 const f=fixture(t);let r=f.open();f.seed(r);const before=fileStamp(f.root,'engine.out');
 f.put('expected.txt','41');r.start('qa');assert.notEqual(execFileSync(join(f.root,'engine.out'),{encoding:'utf8'}).trim(),'41');r.fail('qa','QA_ASSERTION','OBSERVED_SETTLED');
 r=f.open();f.put('expected.txt','42');
 const c={operation:r.plan.operation,run:r.plan.run,attempt:1,candidate:r.plan.candidate,tree:r.plan.tree,stage:'qa',sequence:r.state.sequence+1,failureSequence:r.current('qa').failure.sequence,previousFingerprint:r.current('qa').fingerprint,nextFingerprint:hash('42'),changes:[{path:'expected.txt',before:hash('41'),after:hash('42')}]};
 r.correct('qa',c,()=>true);
 const out=executeRecoveryStages(r,f.adapters);r.finish();
 assert.deepEqual(out.actions.map(x=>x.action),['REUSE','REUSE','REUSE','REUSE','REUSE','VERIFY']);
 assert.deepEqual(f.built,names);assert.deepEqual(fileStamp(f.root,'engine.out'),before);
 assert.equal(r.state.events.filter(e=>e.kind==='reuse').length,5);
});
test('WARM synthetic local retained components and selective rebuild',t=>{
 const f=fixture(t);const old=f.open();f.seed(old);
 const g=fixture(t);
 const next=JSON.parse(JSON.stringify(f.plan));next.run='run2';next.stages[0].fingerprint=hash('changed frontend');
 const r=g.open(next),restores={};
 for(const k of ['engine','runtime','resources']){
   const x=old.verified(k),receipt={stage:k,key:x.key,producer:x.producer,manifest:x.manifest};
   restores[k]={receipt,materialize:()=>{copyFileSync(join(f.root,k+'.out'),join(g.root,k+'.out'));return true;}};
 }
 const result=executeRecoveryStages(r,{...g.adapters,restore:restores,admitRestore:()=>true});r.finish();
 assert.deepEqual(result.actions.map(x=>x.action),['BUILD','RESTORE','RESTORE','RESTORE','BUILD','VERIFY']);
 assert.deepEqual(g.built,['frontend','kit','qa']);
 assert.deepEqual(f.built,names.slice(0,-1));
 assert.equal(r.state.events.filter(e=>e.kind==='restore').length,3);
});
test('unknown settlement prevents even retained reuse',t=>{
 const f=fixture(t);const r=f.open();f.seed(r);f.built.length=0;
 assert.throws(()=>executeRecoveryStages(r,{...f.adapters,settlement:()=> 'UNKNOWN'}),/UNKNOWN_SETTLEMENT/);
 assert.deepEqual(f.built,[]);assert.equal(r.state.terminal,true);
});
test('retained output drift stops without rebuilding',t=>{
 const f=fixture(t);const r=f.open();f.seed(r);f.built.length=0;f.put('frontend.out','tampered');
 assert.throws(()=>executeRecoveryStages(r,f.adapters),/OUTPUT_DRIFT/);
 assert.deepEqual(f.built,[]);assert.equal(r.state.terminal,true);
});
test('reuse needs fresh explicit admission',t=>{
 const f=fixture(t);const r=f.open();f.seed(r);f.built.length=0;
 assert.throws(()=>executeRecoveryStages(r,{...f.adapters,retained:()=>false}),/RETAINED_NOT_ADMITTED/);
 assert.deepEqual(f.built,[]);assert.equal(r.state.terminal,true);
});
test('restore refusal occurs before materialization',t=>{
 const f=fixture(t);const old=f.open();old.start('frontend');f.build('frontend');old.complete('frontend');
 const next={...f.plan,run:'run2'},r=f.open(next,'new.json'),x=old.verified('frontend');let writes=0;
 const restore={frontend:{receipt:{stage:'frontend',key:x.key,producer:x.producer,manifest:x.manifest},materialize:()=>{writes++;return true;}}};
 assert.throws(()=>executeRecoveryStages(r,{...f.adapters,restore,admitRestore:()=>false}),/RESTORE_NOT_ADMITTED/);
 assert.equal(writes,0);assert.equal(r.state.terminal,true);
});
test('partial restore is terminal, not a fallback build',t=>{
 const f=fixture(t);const old=f.open();old.start('frontend');f.build('frontend');old.complete('frontend');
 const r=f.open({...f.plan,run:'run2'},'new.json'),x=old.verified('frontend');
 const restore={frontend:{receipt:{stage:'frontend',key:x.key,producer:x.producer,manifest:x.manifest},materialize:()=>{f.put('frontend.out','partial');return true;}}};
 f.built.length=0;
 assert.throws(()=>executeRecoveryStages(r,{...f.adapters,restore,admitRestore:()=>true}),/RESTORE_OUTPUT_DRIFT/);
 assert.deepEqual(f.built,[]);assert.equal(r.state.terminal,true);
});
test('first build error preserved and no downstream stage',t=>{
 const f=fixture(t);const r=f.open();assert.throws(()=>executeRecoveryStages(r,{...f.adapters,build:()=>{throw Error('FIRST_FAILURE')}}),/FIRST_FAILURE/);
 assert.equal(r.current('frontend').failure.settlement,'UNKNOWN');assert.equal(r.state.terminal,true);assert.equal(r.current('engine').status,'pending');
});
test('existing failed stage cannot be replayed',t=>{
 const f=fixture(t);const r=f.open();f.seed(r);r.start('qa');r.fail('qa','QA_ASSERTION','OBSERVED_SETTLED');
 assert.throws(()=>executeRecoveryStages(r,f.adapters),/EXECUTOR_STAGE_CONFLICT/);
 assert.equal(r.current('qa').status,'failed');
});
test('QA cannot restore a cached pass',t=>{
 const f=fixture(t);const r=f.open();
 assert.throws(()=>executeRecoveryStages(r,{...f.adapters,restore:{qa:{}}}),/EXECUTOR_STAGE_SCOPE/);
 assert.deepEqual(f.built,[]);
});

test('changed runtime refuses stale resource restoration before materialization',t=>{
 const f=fixture(t);const old=f.open();f.seed(old);
 const g=fixture(t);const next=JSON.parse(JSON.stringify(f.plan));next.run='run2';next.stages[2].fingerprint=hash('changed runtime');
 const r=g.open(next),prior=old.verified('resources');let writes=0;
 const restore={resources:{receipt:{stage:'resources',key:prior.key,producer:prior.producer,manifest:prior.manifest},materialize:()=>{writes++;return true;}}};
 assert.throws(()=>executeRecoveryStages(r,{...g.adapters,restore,admitRestore:()=>true}),/EXECUTOR_RESTORE_SCOPE/);
 assert.equal(writes,0);assert.deepEqual(g.built,['frontend','engine','runtime']);assert.equal(r.state.terminal,true);
});
