import { Recovery,journal,fileStamp } from './rapid_recovery.mjs';
import { correctionPath, githubRead, readCorrection, applyCorrection, waitForCorrection } from './rapid_recovery_channel.mjs';
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';
const activation='a'.repeat(40), head='b'.repeat(40), ref='refs/heads/qa/standing-hosted-engineering', hash=x=>createHash('sha256').update(x).digest('hex');
const root=mkdtempSync(join(tmpdir(),'rapid-channel-'));let passed=0,builds=0,clock=1000,visible=false,override=null,requests=0;
const test=async(name,f)=>{await f();passed++;console.log('PASS '+name);};
const put=(p,s)=>writeFileSync(join(root,p),s),stamp=p=>fileStamp(root,p),plan={operation:'channel-pilot',run:'run1',attempt:1,candidate:'1'.repeat(40),tree:'2'.repeat(40),windowMs:60000,maxCorrections:1,stages:[{id:'build',deps:[],fingerprint:hash('build'),outputs:['app'],correctionPaths:[]},{id:'qa',deps:['build'],fingerprint:hash('41'),outputs:['qa.txt'],correctionPaths:['expected.txt']}]};
const open=()=>new Recovery(plan,journal(root),stamp,()=>clock);
const result=()=>execFileSync(join(root,'app'),{encoding:'utf8'}).trim();
let r,receipt,blob;
const server=createServer((req,res)=>{requests++;let body;
  if(req.url===`/git/ref/heads/qa/standing-hosted-engineering`)body={ref,object:{type:'commit',sha:visible?head:activation}};
  else if(req.url===`/commits/${head}`)body={sha:head,parents:[{sha:activation}],files:[{filename:correctionPath,status:'added',sha:blob.sha}]};
  else if(req.url===`/contents/${correctionPath}?ref=${head}`)body={type:'file',path:correctionPath,sha:blob.sha,encoding:'base64',size:blob.raw.length,content:blob.raw.toString('base64')};
  else{res.writeHead(404).end();return;}
  if(override)body=override(req.url,body);res.setHeader('Content-Type','application/json');res.end(JSON.stringify(body));
});
function setReceipt(next){const raw=Buffer.from(JSON.stringify(next));blob={raw,sha:createHash('sha1').update(`blob ${raw.length}\0`).update(raw).digest('hex')};}
try{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const origin=`http://127.0.0.1:${server.address().port}/`;
 const read=p=>githubRead(p,(url,options)=>{assert.equal(new URL(url).origin,'https://api.github.com');assert.equal(options.method,'GET');assert.equal(options.redirect,'error');assert.equal(options.headers.Authorization,undefined);return fetch(origin+url.split('/repos/Sonkhe-Shongwe/PilotODIN/')[1],options);});
 put('app.c','#include <stdio.h>\nint main(void){puts("42");return 0;}\n');put('expected.txt','41');r=open();
 await test('actual compile and failure',()=>{r.start('build');execFileSync('cc',[join(root,'app.c'),'-o',join(root,'app')]);builds++;r.complete('build');r.start('qa');assert.notEqual(result(),readFileSync(join(root,'expected.txt'),'utf8'));r.fail('qa','QA_ASSERTION','OBSERVED_SETTLED');});
 const binary=stamp('app');receipt={schema:1,activation,operation:plan.operation,run:plan.run,attempt:1,candidate:plan.candidate,tree:plan.tree,stage:'qa',sequence:r.state.sequence+1,failureSequence:r.current('qa').failure.sequence,previousFingerprint:hash('41'),before:hash('41'),after:hash('42'),expected:'42'};setReceipt(receipt);
 await test('unchanged control returns pending over HTTP',async()=>assert.equal(await readCorrection(read,activation),null));visible=true;
 for(const [name,transform,error] of [
 ['wrong commit parent',(p,b)=>p.startsWith('/commits/')?{...b,parents:[{sha:'c'.repeat(40)}]}:b,/CONTROL_COMMIT_SCOPE/],
 ['extra changed file',(p,b)=>p.startsWith('/commits/')?{...b,files:[...b.files,{filename:'extra'}]}:b,/CONTROL_COMMIT_SCOPE/],
 ['wrong blob SHA',(p,b)=>p.startsWith('/contents/')?{...b,sha:'c'.repeat(40)}:b,/CONTROL_FILE_SCOPE/],
 ['corrupt bytes',(p,b)=>p.startsWith('/contents/')?{...b,content:Buffer.from('x'.repeat(b.size)).toString('base64')}:b,/CONTROL_BLOB_HASH/],
 ['oversized receipt',(p,b)=>p.startsWith('/contents/')?{...b,size:5000}:b,/CONTROL_FILE_SCOPE/],
 ])await test(name,async()=>{override=transform;try{await assert.rejects(readCorrection(read,activation),error);}finally{override=null;}});
 await test('ref drift refused',async()=>{let count=0;override=(p,b)=>p.startsWith('/git/ref/')&&++count===2?{...b,object:{type:'commit',sha:activation}}:b;try{await assert.rejects(readCorrection(read,activation),/CONTROL_REF_DRIFT/);}finally{override=null;}});
 await test('unexpected endpoint refused',async()=>assert.rejects(githubRead('issues',()=>{throw Error('FETCHED');}),/CHANNEL_ENDPOINT/));
 for(const [name,patch,error] of [['wrong run',{run:'another'},/RECEIPT_IDENTITY/],['wrong activation',{activation:head},/RECEIPT_IDENTITY/],['wrong sequence',{sequence:100},/RECEIPT_IDENTITY/],['wrong hash',{before:hash('other')},/RECEIPT_INPUT/],['arbitrary command',{expected:'rm -rf /',after:hash('rm -rf /')},/RECEIPT_VALUE/],['unknown field',{command:'arbitrary'},/RECEIPT_SCHEMA/]])await test(name,async()=>{setReceipt({...receipt,...patch});const env=await readCorrection(read,activation);assert.throws(()=>applyCorrection(r,root,activation,env),error);assert.equal(readFileSync(join(root,'expected.txt'),'utf8'),'41');});setReceipt(receipt);
 await test('timeout terminal and unchanged input',async()=>{const p={...plan,run:'expired'};const expired=new Recovery(p,journal(root,'expired.json'),stamp,()=>clock);expired.start('build');expired.complete('build');expired.start('qa');expired.fail('qa','QA_ASSERTION','OBSERVED_SETTLED');let elapsed=0;visible=false;await assert.rejects(waitForCorrection(expired,root,activation,{read,sleep:async ms=>{elapsed+=ms;},monotonic:()=>elapsed,emit:()=>{}}),/WAIT_EXPIRED/);assert.equal(expired.state.terminal,true);assert.equal(readFileSync(join(root,'expected.txt'),'utf8'),'41');});
 await test('live local wait and reviewed HTTP correction',async()=>{r=open();let elapsed=0,signals=[];visible=false;const found=await waitForCorrection(r,root,activation,{read,sleep:async ms=>{elapsed+=ms;visible=true;},monotonic:()=>elapsed,emit:s=>signals.push(JSON.parse(s))});assert.equal(found,head);assert.deepEqual(signals.map(s=>s.kind),['RAPID_RECOVERY_WAIT','RAPID_RECOVERY_ACCEPTED']);assert.equal(r.current('qa').status,'invalidated');assert.equal(readFileSync(join(root,'expected.txt'),'utf8'),'42');});
 await test('actual resumed executable and no rebuild',()=>{r=open();r.start('qa');assert.equal(result(),readFileSync(join(root,'expected.txt'),'utf8'));put('qa.txt','42');r.complete('qa');r.finish();assert.deepEqual(stamp('app'),binary);assert.equal(builds,1);});
 await test('terminal duplicate refused',async()=>assert.throws(()=>applyCorrection(r,root,activation,{head,receipt}),/RECEIPT_IDENTITY|RECEIPT_STATE/));
 console.log(JSON.stringify({passed,builds,requests,binary:binary.sha256,scope:'LOCAL_LOOPBACK_HTTP_NOT_GITHUB_LIVE'}));
}finally{await new Promise(resolve=>server.close(resolve));rmSync(root,{recursive:true,force:true});}
