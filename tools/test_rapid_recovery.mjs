import { Recovery, journal, fileStamp } from './rapid_recovery.mjs';
import { mkdtempSync, writeFileSync, readFileSync, copyFileSync, symlinkSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';
const root=mkdtempSync(join(tmpdir(),'rapid-recovery-'));let passed=0,builds=0,clock=1000;
const test=(name,fn)=>{fn();passed++;console.log('PASS '+name);};
const put=(p,s)=>writeFileSync(join(root,p),s), stamp=p=>fileStamp(root,p);
const f='a'.repeat(64),g='b'.repeat(64),h='c'.repeat(64);
const plan={operation:'synthetic',run:'run1',attempt:1,candidate:'1'.repeat(40),tree:'2'.repeat(40),windowMs:1000,maxCorrections:2,stages:[{id:'build',deps:[],fingerprint:f,outputs:['app'],correctionPaths:[]},{id:'qa',deps:['build'],fingerprint:g,outputs:['qa.txt'],correctionPaths:['expected.txt']},{id:'deliver',deps:['qa'],fingerprint:h,outputs:['done.txt'],correctionPaths:[]}]};
const open=(p=plan,name='recovery.json')=>new Recovery(p,journal(root,name),stamp,()=>clock);
try{
  put('app.c','#include <stdio.h>\nint main(void){puts("42");return 0;}\n');put('expected.txt','41');
  let r=open();const qa=()=>{const actual=execFileSync(join(root,'app'),{encoding:'utf8'}).trim();assert.equal(actual,readFileSync(join(root,'expected.txt'),'utf8'));put('qa.txt',actual);};
  test('dependency refusal',()=>assert.throws(()=>r.start('qa'),/DEPENDENCY_UNVERIFIED/));
  test('real compile once',()=>{r.start('build');execFileSync('cc',[join(root,'app.c'),'-o',join(root,'app')]);builds++;r.complete('build');});
  const binary=stamp('app'),buildReceipt=structuredClone(r.current('build'));
  test('actual failed QA retained',()=>{r.start('qa');assert.throws(qa);r.fail('qa','QA_ASSERTION','OBSERVED_SETTLED');assert.equal(r.current('qa').status,'failed');});
  test('reload durable checkpoint',()=>{r=open();assert.equal(r.current('qa').status,'failed');assert.deepEqual(r.verified('build').manifest,[binary]);});
  const before=stamp('expected.txt').sha256;put('expected.txt','42');const after=stamp('expected.txt').sha256;
  const c={operation:plan.operation,run:plan.run,attempt:1,candidate:plan.candidate,tree:plan.tree,stage:'qa',sequence:r.state.sequence+1,failureSequence:r.current('qa').failure.sequence,previousFingerprint:g,nextFingerprint:after,changes:[{path:'expected.txt',before,after}]};
  for(const [name,change,pattern] of [['wrong run',{run:'other'},/CORRECTION_IDENTITY/],['wrong sequence',{sequence:99},/CORRECTION_IDENTITY/],['wrong candidate',{candidate:'0'.repeat(40)},/CORRECTION_IDENTITY/],['wrong path',{changes:[{path:'app',before,after}]},/CORRECTION_PATH_HASH/],['wrong old hash',{changes:[{path:'expected.txt',before:f,after}]},/CORRECTION_PATH_HASH/],['wrong new hash',{changes:[{path:'expected.txt',before,after:f}]},/CORRECTION_PATH_HASH/]])test(name,()=>assert.throws(()=>r.correct('qa',{...c,...change},()=>true),pattern));
  test('unadmitted correction refused',()=>assert.throws(()=>r.correct('qa',c,()=>false),/CORRECTION_NOT_ADMITTED/));
  test('bounded expiry refused',()=>{clock=2001;assert.throws(()=>r.correct('qa',c,()=>true),/RECOVERY_EXPIRED/);clock=1000;});
  test('accepted exact QA correction invalidates only QA and dependents',()=>{r.correct('qa',c,()=>true);assert.equal(r.current('build').status,'verified');assert.equal(r.current('qa').status,'invalidated');assert.equal(r.current('deliver').status,'invalidated');assert.equal(r.state.events.filter(x=>x.kind==='failure').length,1);});
  test('duplicate correction refused',()=>assert.throws(()=>r.correct('qa',c,()=>true),/NOT_RECOVERABLE/));
  test('resume actual QA and downstream without compilation',()=>{r=open();r.start('qa');qa();r.complete('qa');r.start('deliver');put('done.txt','ok');r.complete('deliver');r.finish();assert.equal(builds,1);assert.deepEqual(stamp('app'),binary);assert.equal(r.state.terminal,true);});
  test('terminal replay refused',()=>assert.throws(()=>r.start('build'),/TERMINAL/));
  const p2={...plan,run:'run2'};let warm=open(p2,'warm.json');const receipt={stage:'build',key:buildReceipt.key,manifest:buildReceipt.manifest,producer:buildReceipt.producer};
  test('warm unadmitted producer refused',()=>assert.throws(()=>warm.restore('build',receipt,()=>false),/RESTORE_NOT_ADMITTED/));
  test('warm exact admitted output restored',()=>{warm.restore('build',receipt,()=>true);assert.equal(warm.current('build').status,'restored');assert.equal(builds,1);});
  test('changed stage fingerprint refuses stale cache',()=>{const p3={...plan,run:'run3',stages:[{...plan.stages[0],fingerprint:h},...plan.stages.slice(1)]};const x=open(p3,'changed.json');assert.throws(()=>x.restore('build',receipt,()=>true),/RESTORE_NOT_ADMITTED/);});
  test('unknown settlement terminal',()=>{warm.start('qa');warm.fail('qa','QA_ASSERTION','UNKNOWN');assert.equal(warm.state.terminal,true);assert.throws(()=>warm.correct('qa',c,()=>true),/TERMINAL/);});
  test('unreviewed QA input drift cannot complete',()=>{
    const x=open(p2,'qa-input-drift.json');x.restore('build',receipt,()=>true);x.start('qa');
    const seq=x.state.sequence;put('expected.txt','43');
    try{assert.throws(()=>x.complete('qa'),/QA_INPUT_DRIFT/);assert.equal(x.state.sequence,seq);assert.equal(x.current('qa').status,'running');}
    finally{put('expected.txt','42');}
  });
  test('missing QA correction input cannot complete',()=>{
    const x=open(p2,'qa-input-missing.json');x.restore('build',receipt,()=>true);x.start('qa');
    const seq=x.state.sequence;rmSync(join(root,'expected.txt'));
    try{assert.throws(()=>x.complete('qa'));assert.equal(x.state.sequence,seq);assert.equal(x.current('qa').status,'running');}
    finally{put('expected.txt','42');}
  });
  test('output drift refused',()=>{put('app','tampered');assert.throws(()=>warm.verified('build'),/OUTPUT_DRIFT/);});
  test('path traversal refused',()=>assert.throws(()=>stamp('../outside'),/PATH_SCOPE/));
  test('symlink refused',()=>{symlinkSync(join(root,'expected.txt'),join(root,'alias'));assert.throws(()=>stamp('alias'),/PATH_ALIAS/);});
  test('interrupted journal fail closed',()=>{put('warm.json.next','partial');assert.throws(()=>open(p2,'warm.json'),/JOURNAL_INTERRUPTED/);});
  console.log(JSON.stringify({passed,builds,binary:binary.sha256,actualCompile:true,actualQA:true,scope:'LOCAL_SYNTHETIC_NOT_WINDOWS_OR_HOSTED'}));
}finally{rmSync(root,{recursive:true,force:true});}
