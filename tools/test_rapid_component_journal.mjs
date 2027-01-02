import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,copyFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {assemblyRecovery,recordComponent,verifyComponentReceipts} from './rapid_assembly_recovery.mjs';
import {fileStamp} from './rapid_recovery.mjs';
const sha=x=>createHash('sha256').update(x).digest('hex');
const stages=['frontend','engine','runtime','resources'];
function fixture(t){
 const root=mkdtempSync(join(tmpdir(),'rapid-components-'));t.after(()=>rmSync(root,{recursive:true,force:true}));
 const kit=join(root,'desktop-launch');mkdirSync(kit);writeFileSync(join(kit,'app'),'kit');
 const config={operation:'fixture',run:'123',attempt:1,candidate:'1'.repeat(40),tree:'2'.repeat(40),
   kitFingerprint:'a'.repeat(64),qaFingerprint:'b'.repeat(64),syntheticCorrection:false,componentCapture:true};
 const r=assemblyRecovery(root,kit,config);r.start('kit');
 function put(stage,override={}){
   const files=[{bytes:7,path:stage+'/file',sha256:sha('payload')}];
   writeFileSync(join(root,'component-'+stage+'.json'),JSON.stringify({schema:1,stage,inputBinding:config.kitFingerprint,files,
      bytes:7,manifestSha256:sha(JSON.stringify(files)),reuseAdmitted:false,...override}));
 }
 function all(){for(const s of stages){put(s);recordComponent(r,root,config,s);}}
 return {root,kit,config,r,put,all};
}
test('all component events survive journal reopen before fresh QA',t=>{
 const {root,kit,config,r,all}=fixture(t);all();verifyComponentReceipts(r,root,config);r.complete('kit');
 const loaded=assemblyRecovery(root,kit,config);verifyComponentReceipts(loaded,root,config);
 assert.equal(loaded.state.events.filter(e=>e.kind==='component-capture').length,4);
 assert.equal(loaded.state.events.filter(e=>e.kind==='start'&&e.stage==='kit').length,1);
 loaded.start('qa');writeFileSync(join(root,'qa-receipt.json'),'verified');loaded.complete('qa');loaded.finish();
 assert.equal(loaded.state.terminal,true);
});
test('wrong order and duplicate event refused',t=>{
 const {root,config,r,put}=fixture(t);put('engine');assert.throws(()=>recordComponent(r,root,config,'engine'),/COMPONENT_ORDER/);
 put('frontend');recordComponent(r,root,config,'frontend');assert.throws(()=>recordComponent(r,root,config,'frontend'),/COMPONENT_ORDER/);
});
test('incomplete capture and changed receipt refused',t=>{
 const {root,config,r,all,put}=fixture(t);assert.throws(()=>verifyComponentReceipts(r,root,config),/UNVERIFIED/);
 all();put('engine',{bytes:8});assert.throws(()=>verifyComponentReceipts(r,root,config),/UNVERIFIED/);
});
test('wrong input or manifest refused before journal event',t=>{
 const {root,config,r,put}=fixture(t);put('frontend',{inputBinding:'c'.repeat(64)});
 assert.throws(()=>recordComponent(r,root,config,'frontend'),/RECEIPT_SCOPE/);
 put('frontend',{manifestSha256:'c'.repeat(64)});
 assert.throws(()=>recordComponent(r,root,config,'frontend'),/MANIFEST_DRIFT/);
 assert.equal(r.state.events.length,1);
});
test('config cannot disable recorded opt-in',t=>{
 const {root,kit,config,r}=fixture(t);const altered={...config,componentCapture:false};
 assert.throws(()=>assemblyRecovery(root,kit,altered),/PLAN_DRIFT/);
 assert.throws(()=>verifyComponentReceipts(r,root,altered),/PLAN_DRIFT/);
});
test('terminal recovery state refuses component event',t=>{
 const {root,config,r,put}=fixture(t);r.fail('kit','UNCLASSIFIED_BUILD_FAILURE','UNKNOWN');put('frontend');
 assert.throws(()=>recordComponent(r,root,config,'frontend'),/NOT_ADMITTED/);
});

test('a fresh process restores exactly three retained stages from a finished producer',t=>{
 const runner=mkdtempSync(join(tmpdir(),'rapid-local-'));t.after(()=>rmSync(runner,{recursive:true,force:true}));
 const bridge=fileURLToPath(new URL('./rapid_assembly_recovery.mjs',import.meta.url));
 const retained=['engine','runtime','resources'],prefix='P4-D1-STATIC-ASSEMBLY-01-binding';
 const worker=`
 import {execFileSync} from 'node:child_process';
 import {readFileSync,writeFileSync} from 'node:fs';
 import {join} from 'node:path';
 const [root,bridge,role,...verbs]=process.argv.slice(1);
 const path=join(root,'assembly-recovery-config.json');
 const config=JSON.parse(readFileSync(path,'utf8'));
 config.localProjection={role,processPid:process.pid};
 writeFileSync(path,JSON.stringify(config));
 for(const verb of verbs)execFileSync(process.execPath,[bridge,root,verb]);
 `;
 function setup(role){
   const root=join(runner,prefix+(role==='producer'?'-producer':''));
   mkdirSync(root);
   const config={operation:'P4-PDP-06-07-CONDITIONAL-INTEGRATED-01',run:'123',attempt:1,
     candidate:(role==='producer'?'1':'3').repeat(40),tree:(role==='producer'?'2':'4').repeat(40),
     kitFingerprint:sha('control'),qaFingerprint:sha('qa'),syntheticCorrection:false,
     componentCapture:true,componentInputBinding:true,componentStageExecution:true,
     runtimeProvenance:true,engineResourceProvenance:true};
   const all=[...stages,'kit','qa'];
   const ordered=o=>Object.fromEntries(Object.entries(o).sort(([a],[b])=>a.localeCompare(b)));
   const tools=Object.fromEntries(['cargo','cl','git','linker','node','pwsh','python','rc','rustc'].map(k=>[k,sha(k)]));
   const host={arch:'X64',image:'fixture',os:'Windows',pythonVersion:'3.11.9'};
   const sourceFingerprints=Object.fromEntries(all.map(k=>[k,sha(retained.includes(k)?k:k+role)]));
   const componentFingerprints=Object.fromEntries(all.map(stage=>[stage,sha(JSON.stringify(ordered({
     stage,source:sourceFingerprints[stage],tools,host,control:config.kitFingerprint})))]));
   writeFileSync(join(root,'component-inputs.json'),JSON.stringify({
     schema:1,scope:'OBSERVED_INPUT_EVIDENCE_ONLY',runtimeToolchainQualified:false,componentReuseAdmitted:false,
     evidence:{control:config.kitFingerprint,host,sourceFingerprints,tools},componentFingerprints}));
   writeFileSync(join(root,'assembly-recovery-config.json'),JSON.stringify(config));
   return {root,config,componentFingerprints};
 }
 const producer=setup('producer'),consumer=setup('consumer');
 function run(fixture,role,...verbs){
   execFileSync(process.execPath,['--input-type=module','-e',worker,fixture.root,bridge,role,...verbs]);
 }
 const write=(name,value)=>writeFileSync(join(producer.root,name),JSON.stringify(value));
 const row=name=>{const {bytes,sha256}=fileStamp(producer.root,name);return {bytes,path:prefix+'-producer/'+name,sha256};};
 for(const stage of retained){
   const file=stage+'-provenance.json';
   const logName=stage==='engine'?'command-001.log':'command-002.log';
   writeFileSync(join(producer.root,logName),'fixture log');
   const log=row(logName);
   const files=[];
   if(stage==='runtime'){
     files.push(log);
     write(file,{schema:1,scope:'STATIC_RUNTIME_SAME_JOB_PROVENANCE_ONLY',componentReuseAdmitted:false,
       runtimeToolchainQualified:false,commandLog:log,evidence:{}});
   }else{
     if(stage==='engine')files.push(log);
     const count=stage==='engine'?52:10;
     while(files.length<count)files.push({bytes:7,path:stage+'/file-'+files.length,sha256:sha('fixture')});
     const evidence=stage==='engine'?{archiveCount:45,publisherCount:42,fullSettlement:false,smokePassed:true}:
       {derivedNoticeCount:9,inference:false,publisherRevision:'daeb8e2d528a760970442092f6bf1e55c3b659eb'};
     write(file,{schema:1,scope:stage.toUpperCase()+'_SAME_JOB_PROVENANCE_ONLY',componentReuseAdmitted:false,
       fullQualification:false,evidence,files});
   }
   const manifest=[...files,row(file)];
   write('component-'+stage+'.json',{schema:1,stage,inputBinding:producer.componentFingerprints[stage],
     files:manifest,bytes:manifest.reduce((n,x)=>n+x.bytes,0),manifestSha256:sha(JSON.stringify(manifest)),reuseAdmitted:false});
 }
 run(producer,'producer','record-component-inputs',
   ...retained.flatMap(k=>['begin-component-'+k,'record-component-'+k]),'finish-local-producer');
 const read=(root,file)=>JSON.parse(readFileSync(join(root,file),'utf8'));
 const plan=read(producer.root,'assembly-recovery.json').plan;
 writeFileSync(join(runner,'p4-local-producer-exit.json'),JSON.stringify({
   ...Object.fromEntries(['operation','run','attempt','candidate','tree'].map(k=>[k,plan[k]])),
   schema:1,processPid:plan.localProjection.processPid,exitCode:0,
   journal:fileStamp(producer.root,'assembly-recovery.json'),config:fileStamp(producer.root,'assembly-recovery-config.json')}));
 for(const stage of retained){
   const n='component-'+stage+'.json';
   copyFileSync(join(producer.root,n),join(consumer.root,n));
 }
 run(consumer,'consumer','record-component-inputs',...retained.map(k=>'record-component-restore-'+k),'begin-component-frontend');
 const settled=read(consumer.root,'assembly-recovery.json');
 assert.notEqual(settled.plan.localProjection.processPid,plan.localProjection.processPid);
 assert.deepEqual(settled.events.filter(e=>e.kind==='restore').map(e=>e.stage),retained);
 assert.deepEqual(settled.events.filter(e=>e.kind==='start').map(e=>e.stage),['frontend']);
 assert.equal(settled.stages.kit.status,'pending');
 assert.equal(settled.stages.qa.status,'pending');
});
