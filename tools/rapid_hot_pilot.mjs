import { Recovery, journal, fileStamp } from './rapid_recovery.mjs';
import { waitForCorrection } from './rapid_recovery_channel.mjs';
import { createHash } from 'node:crypto';
import { mkdirSync, existsSync, writeFileSync, readFileSync, realpathSync, lstatSync } from 'node:fs';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';
const hash=x=>createHash('sha256').update(x).digest('hex');
const operation='P4-RAPID-HOT-PILOT-01';
const candidate='b6a1b54e4860d55dc70a4b7e147c8defa733fc1a', tree='56ba4b95c222690f7dbd9eece4dfead9f3b6f12c';
const source='using System; public class Pilot { public static void Main() { Console.WriteLine("42"); } }';
const mode=process.argv[2], e=process.env;
assert.equal(process.platform,'win32');assert.equal(e.RUNNER_ENVIRONMENT,'github-hosted');
assert.equal(e.GITHUB_RUN_ATTEMPT,'1');assert.match(e.GITHUB_RUN_ID,/^[0-9]+$/);assert.match(e.GITHUB_SHA,/^[a-f0-9]{40}$/);
assert.equal(e.GITHUB_REPOSITORY,'Sonkhe-Shongwe/PilotODIN');assert.equal(e.GITHUB_REF,'refs/heads/qa/standing-hosted-engineering');
assert.ok(Number(process.versions.node.split('.')[0])>=22);
const parent=realpathSync(e.RUNNER_TEMP), base=join(parent,operation), root=join(base,'work');
assert.equal(realpathSync(base).toLowerCase(),base.toLowerCase());assert.ok(!lstatSync(base).isSymbolicLink());
const csc=join(e.SystemRoot,'Microsoft.NET','Framework64','v4.0.30319','csc.exe');
assert.ok(lstatSync(csc).isFile());const compiler=hash(readFileSync(csc));
const exe='rapid-hot-pilot.exe', plan={operation,run:e.GITHUB_RUN_ID,attempt:1,candidate,tree,windowMs:240000,maxCorrections:1,stages:[{id:'build',deps:[],fingerprint:hash(JSON.stringify({source,compiler,platform:process.platform})),outputs:[exe],correctionPaths:[]},{id:'qa',deps:['build'],fingerprint:hash('41'),outputs:['qa.txt'],correctionPaths:['expected.txt']}]};
const stamp=p=>fileStamp(root,p), put=(p,s)=>writeFileSync(join(root,p),s,{flag:'wx'});
const run=()=>execFileSync(join(root,exe),[],{encoding:'utf8',windowsHide:true,timeout:10000}).trim();
async function main(){
 if(mode==='prepare'){
   assert.ok(!existsSync(root));mkdirSync(root);
   put('app.cs',source);put('expected.txt','41');
   const r=new Recovery(plan,journal(root),stamp);
   r.start('build');
   execFileSync(csc,['/nologo','/target:exe','/out:'+join(root,exe),join(root,'app.cs')],{windowsHide:true,timeout:30000});
   r.complete('build');const before=stamp(exe);
   r.start('qa');const actual=run();assert.equal(actual,'42');assert.equal(readFileSync(join(root,'expected.txt'),'utf8'),'41');assert.notEqual(actual,'41');
   r.fail('qa','QA_ASSERTION','OBSERVED_SETTLED');assert.equal(r.state.sequence,4);
   console.log('RAPID_HOT_FIRST_FAILURE '+JSON.stringify({operation,run:e.GITHUB_RUN_ID,sequence:4,nextSequence:5,binary:before,compileCount:1,settlement:'SYNCHRONOUS_CHILD_RETURNED'}));
 }else{
   assert.ok(['wait','verify'].includes(mode));assert.equal(realpathSync(root).toLowerCase(),root.toLowerCase());assert.ok(!lstatSync(root).isSymbolicLink());
   const r=new Recovery(plan,journal(root),stamp);
   if(mode==='wait'){
     assert.equal(r.state.sequence,4);assert.equal(r.current('qa').status,'failed');
     await waitForCorrection(r,root,e.GITHUB_SHA);
     assert.equal(r.state.sequence,5);assert.equal(r.current('qa').status,'invalidated');
   }else{
     assert.equal(r.state.sequence,5);const before=r.verified('build').manifest[0];
     r.start('qa');assert.equal(run(),readFileSync(join(root,'expected.txt'),'utf8'));assert.equal(readFileSync(join(root,'expected.txt'),'utf8'),'42');
     put('qa.txt','42');r.complete('qa');r.finish();
     assert.deepEqual(stamp(exe),before);
     assert.equal(r.state.events.filter(x=>x.kind==='start'&&x.stage==='build').length,1);
     assert.equal(r.state.events.filter(x=>x.kind==='failure').length,1);assert.equal(r.state.corrections,1);
     console.log('RAPID_HOT_RESUME_PASS '+JSON.stringify({operation,run:e.GITHUB_RUN_ID,compileCount:1,rebuildCount:0,binary:before,terminal:r.state.terminal,settlement:'SYNCHRONOUS_CHILD_RETURNED',formalCredit:0}));
   }
 }
}
main().catch(e=>{console.error('RAPID_HOT_PILOT_STOP '+(e.message&&/^[A-Z_]{1,80}$/.test(e.message)?e.message:e.name));process.exitCode=1;});
