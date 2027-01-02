import { assemblyRecovery,kitStamp } from './rapid_assembly_recovery.mjs';
import { createHash } from 'node:crypto';
import { mkdtempSync,mkdirSync,writeFileSync,readFileSync,unlinkSync,symlinkSync,linkSync,rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';
const root=mkdtempSync(join(tmpdir(),'assembly-recovery-')),kit=join(root,'desktop-launch');
let passed=0,builds=0;const test=(name,f)=>{f();passed++;console.log('PASS '+name);};
const hash=x=>createHash('sha256').update(x).digest('hex');
const cfg={operation:'assembly-fixture',run:'run1',attempt:1,candidate:'1'.repeat(40),tree:'2'.repeat(40),kitFingerprint:hash('kit'),qaFingerprint:hash('41'),syntheticCorrection:true};
const open=()=>assemblyRecovery(root,kit,cfg);const put=(p,v)=>writeFileSync(join(root,p),v);
try{
 let r=open();test('QA refused before kit',()=>assert.throws(()=>r.start('qa'),/DEPENDENCY_UNVERIFIED/));
 test('actual compile and whole-kit checkpoint',()=>{r.start('kit');mkdirSync(kit);put('source.c','#include <stdio.h>\nint main(void){puts("42");return 0;}\n');execFileSync('cc',[join(root,'source.c'),'-o',join(kit,'app')]);builds++;mkdirSync(join(kit,'models'));writeFileSync(join(kit,'models','fixture'),'synthetic');r.complete('kit');});
 const stamp=kitStamp(kit);test('reloaded whole-kit identity',()=>{r=open();assert.deepEqual(r.verified('kit').manifest,[stamp]);assert.equal(stamp.files,2);});
 test('extra resource refused',()=>{writeFileSync(join(kit,'extra'),'x');assert.throws(()=>r.verified('kit'),/OUTPUT_DRIFT/);unlinkSync(join(kit,'extra'));});
 test('changed resource refused',()=>{writeFileSync(join(kit,'models','fixture'),'modified');assert.throws(()=>r.verified('kit'),/OUTPUT_DRIFT/);writeFileSync(join(kit,'models','fixture'),'synthetic');});
 test('symlink refused',()=>{symlinkSync(join(kit,'app'),join(kit,'alias'));assert.throws(()=>kitStamp(kit),/KIT_ALIAS/);unlinkSync(join(kit,'alias'));});
 test('hardlink refused',()=>{linkSync(join(kit,'app'),join(kit,'alias'));assert.throws(()=>kitStamp(kit),/KIT_FILE_SCOPE/);unlinkSync(join(kit,'alias'));});
 test('actual QA failure',()=>{put('expected.txt','41');r.start('qa');assert.notEqual(execFileSync(join(kit,'app'),{encoding:'utf8'}).trim(),readFileSync(join(root,'expected.txt'),'utf8'));r.fail('qa','QA_ASSERTION','OBSERVED_SETTLED');});
 test('exact scoped correction and kit reuse',()=>{r=open();put('expected.txt','42');const c={operation:cfg.operation,run:cfg.run,attempt:1,candidate:cfg.candidate,tree:cfg.tree,stage:'qa',sequence:r.state.sequence+1,failureSequence:r.current('qa').failure.sequence,previousFingerprint:hash('41'),nextFingerprint:hash('42'),changes:[{path:'expected.txt',before:hash('41'),after:hash('42')}]};r.correct('qa',c,()=>true);r.start('qa');assert.equal(execFileSync(join(kit,'app'),{encoding:'utf8'}).trim(),'42');put('qa-receipt.json','{"passed":true}');r.complete('qa');r.finish();assert.equal(builds,1);assert.deepEqual(kitStamp(kit),stamp);});
 test('terminal replay refused',()=>assert.throws(()=>r.start('kit'),/TERMINAL/));
 console.log(JSON.stringify({passed,builds,kit:stamp,scope:'LOCAL_SYNTHETIC'}));
}finally{rmSync(root,{recursive:true,force:true});}
