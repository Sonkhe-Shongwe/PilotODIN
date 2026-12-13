import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {assemblyRecovery,recordComponent,verifyComponentReceipts} from './rapid_assembly_recovery.mjs';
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
