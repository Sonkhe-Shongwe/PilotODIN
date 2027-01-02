import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,writeFileSync,rmSync,realpathSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {assemblyRecovery,recordNativeJob,recordNativeSettlement} from './rapid_assembly_recovery.mjs';
const hash=x=>createHash('sha256').update(x).digest('hex');
function fixture(t){
  const root=realpathSync(mkdtempSync(join(tmpdir(),'settlement-journal-')));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  const kit=join(root,'desktop-launch');mkdirSync(kit);writeFileSync(join(kit,'kit.txt'),'kit');
  const cfg={operation:'fixture',run:'run1',attempt:1,candidate:'1'.repeat(40),tree:'2'.repeat(40),kitFingerprint:'a'.repeat(64),qaFingerprint:'b'.repeat(64),syntheticCorrection:false,nativeOwnedJob:true,nativeSettlementWitness:true};
  const r=assemblyRecovery(root,kit,cfg);r.start('kit');r.complete('kit');r.start('qa');
  const identity={operation:cfg.operation,run:cfg.run,attempt:1,candidate:cfg.candidate,tree:cfg.tree,startSequence:r.state.sequence,kitManifest:r.current('kit').manifest};
  const job={schema:1,scope:'OWNED_JOB_OBSERVATION_ONLY',identity,session:1,status:'OBSERVED_DRAIN',total:2,retainedHandles:2,exitCode:0,repeatedZero:true,externalRolesQualified:false,endpointsQualified:false,scratchQualified:false,recoverable:false};
  writeFileSync(join(root,'native-job-observation.json'),JSON.stringify(job));recordNativeJob(r,root);
  writeFileSync(join(root,'rapid_synthetic_revenue.csv'),'a,b\n1,2\n');
  const proof={schema:1,scope:'NATIVE_POST_CLOSE_SAMPLED_SETTLEMENT_ONLY',identity,ownedJobDrain:true,newSurvivors:0,profileInventories:[{entries:1,bytes:8,sha256:'c'.repeat(64)}],source:{bytes:8,sha256:hash('a,b\n1,2\n')},fullSettlement:false,recoveryAdmitted:false};
  return {root,kit,cfg,r,proof,put(v){writeFileSync(join(root,'native-post-close-settlement.json'),JSON.stringify(v));}};
}
test('records only scoped evidence bound to actual journal identity',t=>{const f=fixture(t);f.put(f.proof);recordNativeSettlement(f.r,f.root);const e=f.r.state.events.at(-1);assert.equal(e.kind,'native-settlement');assert.equal(e.fullSettlement,false);assert.equal(e.sampledOnly,true);});
test('rejects downgrade and repeated receipt',t=>{const f=fixture(t);assert.throws(()=>assemblyRecovery(f.root,f.kit,{...f.cfg,nativeSettlementWitness:false}),/PLAN_DRIFT/);f.put(f.proof);recordNativeSettlement(f.r,f.root);assert.throws(()=>recordNativeSettlement(f.r,f.root),/NATIVE_SETTLEMENT_ORDER/);});
test('rejects full settlement assertion and wrong identity',t=>{const f=fixture(t);for(const v of [{...f.proof,fullSettlement:true},{...f.proof,recoveryAdmitted:true},{...f.proof,identity:{...f.proof.identity,run:'other'}}]){f.put(v);assert.throws(()=>recordNativeSettlement(f.r,f.root),/NATIVE_SETTLEMENT_RECEIPT_SCOPE/);}});
test('rejects source drift and survivor evidence',t=>{const f=fixture(t);f.put({...f.proof,newSurvivors:1});assert.throws(()=>recordNativeSettlement(f.r,f.root),/NATIVE_SETTLEMENT_RECEIPT_SCOPE/);f.put(f.proof);writeFileSync(join(f.root,'rapid_synthetic_revenue.csv'),'changed');assert.throws(()=>recordNativeSettlement(f.r,f.root),/NATIVE_SETTLEMENT_SOURCE_DRIFT/);});
