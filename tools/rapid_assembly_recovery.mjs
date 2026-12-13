// Bridge for the admitted assembly/QA boundary; uses the existing RAPID journal.
import { Recovery, journal, fileStamp } from './rapid_recovery.mjs';
import { createHash } from 'node:crypto';
import { readdirSync, lstatSync, fstatSync, realpathSync, openSync, readSync, closeSync, readFileSync } from 'node:fs';
import { join, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
const check=(ok,code)=>{if(!ok)throw Error(code);};
const hash=x=>createHash('sha256').update(x).digest('hex');
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const equal=(a,b)=>process.platform==='win32'?a.toLowerCase()===b.toLowerCase():a===b;
const sameFile=(a,b)=>a.dev===b.dev&&a.ino===b.ino&&a.size===b.size&&a.mtimeMs===b.mtimeMs&&a.ctimeMs===b.ctimeMs;
// Exact whole kit inventory; bounded streaming, no full binary buffering or transfer.
export function kitStamp(root){
  root=resolve(root);check(equal(realpathSync(root),root)&&!lstatSync(root).isSymbolicLink(),'KIT_ROOT_ALIAS');
  let total=0,count=0,entries=0;const rows=[];const block=Buffer.alloc(1024*1024);
  function visit(dir,rel,depth){
    check(depth<=24&&equal(realpathSync(dir),dir),'KIT_DIRECTORY_SCOPE');
    const names=readdirSync(dir).sort();check(entries+names.length<=8192,'KIT_ENTRY_BOUND');entries+=names.length;
    const seen=new Set();
    for(const name of names){
      const key=name.toLowerCase();check(!seen.has(key)&&name!=='.'&&name!=='..'&&!/[\\/:\x00-\x1f]/.test(name),'KIT_NAME_SCOPE');seen.add(key);
      const p=join(dir,name),r=rel?rel+'/'+name:name;check(r.length<=512,'KIT_PATH_BOUND');
      const before=lstatSync(p);check(!before.isSymbolicLink()&&equal(realpathSync(p),p),'KIT_ALIAS');
      if(before.isDirectory()){rows.push([r,'dir']);visit(p,r,depth+1);continue;}
      check(before.isFile()&&before.nlink===1&&before.size>=0&&total+before.size<=8*1024**3,'KIT_FILE_SCOPE');
      const fd=openSync(p,'r');const h=createHash('sha256');let bytes=0;
      try{check(sameFile(before,fstatSync(fd)),'KIT_OPEN_DRIFT');for(;;){const n=readSync(fd,block,0,block.length,null);if(!n)break;bytes+=n;check(bytes<=before.size,'KIT_READ_BOUND');h.update(block.subarray(0,n));}check(sameFile(before,fstatSync(fd)),'KIT_READ_DRIFT');}finally{closeSync(fd);}
      check(bytes===before.size&&sameFile(before,lstatSync(p))&&equal(realpathSync(p),p),'KIT_PATH_DRIFT');
      total+=bytes;count++;rows.push([r,bytes,h.digest('hex')]);
    }
    check(JSON.stringify(names)===JSON.stringify(readdirSync(dir).sort()),'KIT_INVENTORY_DRIFT');
  }
  visit(root,'',0);check(count>0,'KIT_EMPTY');
  return {path:'kit',bytes:total,sha256:hash(JSON.stringify(rows)),files:count};
}
// Called only by reviewed local assembly binding. No permission grant, cache or network.
export function assemblyRecovery(root,kit,config){
  check(hex(config.kitFingerprint)&&hex(config.qaFingerprint),'ASSEMBLY_FINGERPRINT');
  check(typeof config.syntheticCorrection==='boolean','ASSEMBLY_CORRECTION_SCOPE');
  root=resolve(root);kit=resolve(kit);
  check(equal(realpathSync(root),root)&&!lstatSync(root).isSymbolicLink()&&equal(dirname(kit),root),'ASSEMBLY_SCRATCH_SCOPE');
  check(kit===join(root,'desktop-launch'),'ASSEMBLY_KIT_SCOPE');
  const plan={operation:config.operation,run:config.run,attempt:config.attempt,candidate:config.candidate,tree:config.tree,windowMs:240000,maxCorrections:1,stages:[
    {id:'kit',deps:[],fingerprint:config.kitFingerprint,outputs:['kit'],correctionPaths:[]},
    {id:'qa',deps:['kit'],fingerprint:config.qaFingerprint,outputs:['qa-receipt.json'],correctionPaths:config.syntheticCorrection?['expected.txt']:[]}
  ]};
  // Pin opt-in in the durable plan so changing the config cannot skip evidence.
  if(config.componentCapture===true)plan.componentCapture=true;
  const r=new Recovery(plan,journal(root,'assembly-recovery.json'),p=>p==='kit'?kitStamp(kit):fileStamp(root,p));
  return r;
}

// Fixed same-job evidence only; subordinate events in the existing journal.
// The trusted Python capture independently hashes actual handoff files and
// rechecks them before compilation. This receipt never authorises reuse.
const componentStages=['frontend','engine','runtime','resources'];
const componentKeys=(x,keys)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).sort().join('|')===keys;
export function recordComponent(r,root,config,stage){
  check(config.componentCapture===true&&r.plan.componentCapture===true&&!r.state.terminal&&r.current('kit').status==='running','COMPONENT_CAPTURE_NOT_ADMITTED');
  const prior=r.state.events.filter(e=>e.kind==='component-capture');
  check(prior.length<componentStages.length&&stage===componentStages[prior.length],'COMPONENT_ORDER');
  const name='component-'+stage+'.json',stamp=fileStamp(root,name);
  check(stamp.bytes>0&&stamp.bytes<=1024*1024,'COMPONENT_RECEIPT_BOUND');
  const value=JSON.parse(readFileSync(join(root,name),'utf8'));
  check(componentKeys(value,'bytes|files|inputBinding|manifestSha256|reuseAdmitted|schema|stage')&&value.schema===1&&value.stage===stage&&value.inputBinding===config.kitFingerprint&&value.reuseAdmitted===false,'COMPONENT_RECEIPT_SCOPE');
  check(Array.isArray(value.files)&&value.files.length>0&&value.files.length<=8192,'COMPONENT_ENTRY_BOUND');
  const seen=new Set();let total=0;
  for(const row of value.files){
    check(componentKeys(row,'bytes|path|sha256')&&typeof row.path==='string'&&row.path.length<=512&&row.path.split('/').every(x=>/^[A-Za-z0-9_.@+ -]+$/.test(x)&&x!=='.'&&x!=='..')&&Number.isSafeInteger(row.bytes)&&row.bytes>0&&hex(row.sha256),'COMPONENT_FILE_SCOPE');
    const k=row.path.toLowerCase();check(!seen.has(k),'COMPONENT_DUPLICATE');seen.add(k);total+=row.bytes;
    check(total<=8*1024**3,'COMPONENT_BYTES_BOUND');
  }
  check(value.bytes===total&&value.manifestSha256===hash(JSON.stringify(value.files.map(x=>({bytes:x.bytes,path:x.path,sha256:x.sha256})))),'COMPONENT_MANIFEST_DRIFT');
  check(JSON.stringify(fileStamp(root,name))===JSON.stringify(stamp),'COMPONENT_RECEIPT_DRIFT');
  r.change('component-capture','kit',()=>{},{
    component:stage,inputBinding:value.inputBinding,manifestSha256:value.manifestSha256,
    files:value.files.length,bytes:total,receipt:stamp,reuseAdmitted:false
  });
}
export function verifyComponentReceipts(r,root,config){
  check((config.componentCapture===true)===(r.plan.componentCapture===true),'COMPONENT_CAPTURE_PLAN_DRIFT');
  if(config.componentCapture!==true)return;
  const rows=r.state.events.filter(e=>e.kind==='component-capture');
  check(rows.length===componentStages.length&&rows.every((e,i)=>e.component===componentStages[i]&&e.inputBinding===config.kitFingerprint&&e.reuseAdmitted===false&&JSON.stringify(e.receipt)===JSON.stringify(fileStamp(root,'component-'+e.component+'.json'))),'COMPONENT_RECEIPTS_UNVERIFIED');
}

// Fixed verbs for a trusted Python caller; native mode cannot apply corrections.
function main(){
  const [root,verb,...rest]=process.argv.slice(2);check(root&&rest.length===0,'ASSEMBLY_ARGUMENTS');
  const cfgPath=join(resolve(root),'assembly-recovery-config.json');fileStamp(root,'assembly-recovery-config.json');
  check(lstatSync(cfgPath).size<=8192,'ASSEMBLY_CONFIG_BOUND');const config=JSON.parse(readFileSync(cfgPath,'utf8'));
  check(config.syntheticCorrection===false,'NATIVE_CORRECTION_NOT_ADMITTED');
  check(typeof (config.componentCapture??false)==='boolean','COMPONENT_CAPTURE_SCOPE');
  const r=assemblyRecovery(root,join(resolve(root),'desktop-launch'),config);
  if(verb==='begin-kit')r.start('kit');
  else if(verb==='complete-kit'){verifyComponentReceipts(r,resolve(root),config);r.complete('kit');}
  else if(/^record-component-(frontend|engine|runtime|resources)$/.test(verb))recordComponent(r,resolve(root),config,verb.slice('record-component-'.length));
  else if(verb==='fail-kit')r.fail('kit','UNCLASSIFIED_BUILD_FAILURE','UNKNOWN');
  else if(verb==='begin-qa'){verifyComponentReceipts(r,resolve(root),config);r.start('qa');}
  else if(verb==='fail-qa')r.fail('qa','UNCLASSIFIED_NATIVE_FAILURE','UNKNOWN');
  else if(verb==='complete-qa'){r.complete('qa');r.finish();}
  else if(verb==='verify-kit')r.verified('kit');
  else throw Error('ASSEMBLY_VERB');
  console.log(JSON.stringify({verb,sequence:r.state.sequence,terminal:r.state.terminal,kit:r.current('kit').status,qa:r.current('qa').status}));
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){try{main();}catch(e){console.error('ASSEMBLY_RECOVERY_STOP '+e.message);process.exitCode=1;}}
