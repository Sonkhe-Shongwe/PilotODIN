// Bridge for the admitted assembly/QA boundary; uses the existing RAPID journal.
import { Recovery, journal, fileStamp, nativeStageGraph } from './rapid_recovery.mjs';
import { waitForEnvelope, readCorrection, validateReceipt, applyCorrection, githubRead } from './rapid_recovery_channel.mjs';
import { createHash } from 'node:crypto';
import { readdirSync, lstatSync, fstatSync, realpathSync, openSync, readSync, closeSync, readFileSync, existsSync, writeFileSync, fsyncSync, renameSync } from 'node:fs';
import { join, resolve, dirname, basename } from 'node:path';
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
  check(typeof (config.componentInputBinding??false)==='boolean'&&(!config.componentInputBinding||config.componentCapture===true),'COMPONENT_INPUT_SCOPE');
  if(config.componentInputBinding===true)plan.componentInputBinding=true;
  check(typeof (config.componentStageExecution??false)==='boolean'&&(!config.componentStageExecution||config.componentInputBinding===true&&!config.syntheticCorrection),'COMPONENT_EXECUTION_SCOPE');
  if(config.componentStageExecution===true){
    const {value,stamp}=observedReceipt(root);
    check(value.evidence.control===config.kitFingerprint,'COMPONENT_OBSERVATION_CONTROL');
    plan.componentStageExecution=true;
    plan.componentInputReceipt=stamp;
    plan.stages=Object.entries(nativeStageGraph).map(([id,deps])=>({id,deps:[...deps],
      fingerprint:value.componentFingerprints[id],outputs:[id==='kit'?'kit':id==='qa'?'qa-receipt.json':'component-'+id+'.json'],correctionPaths:[]}));
  }
  check(typeof (config.nativeOwnedJob??false)==='boolean'&&(!config.nativeOwnedJob||!config.syntheticCorrection),'NATIVE_JOB_SCOPE');
  if(config.nativeOwnedJob===true)plan.nativeOwnedJob=true;
  check(typeof (config.nativeSettlementWitness??false)==='boolean'&&(!config.nativeSettlementWitness||config.nativeOwnedJob===true),'NATIVE_SETTLEMENT_SCOPE');
  if(config.nativeSettlementWitness===true)plan.nativeSettlementWitness=true;
  check(typeof (config.nativeHotPostClose??false)==='boolean'&&(!config.nativeHotPostClose||config.nativeSettlementWitness===true&&config.componentStageExecution===true&&!config.syntheticCorrection),'NATIVE_HOT_SCOPE');
  if(config.nativeHotPostClose===true){plan.nativeHotPostClose=true;plan.stages.at(-1).correctionPaths=['expected.txt'];}
  check(config.nativeHotExternal===undefined||config.nativeHotPostClose===true&&
    typeof config.nativeHotExternal==='string'&&/^[a-f0-9]{40}$/.test(config.nativeHotExternal),'NATIVE_HOT_EXTERNAL_SCOPE');
  if(config.nativeHotExternal!==undefined)plan.nativeHotExternal=config.nativeHotExternal;

  check(typeof (config.runtimeProvenance??false)==='boolean'&&(!config.runtimeProvenance||config.componentStageExecution===true),'RUNTIME_PROVENANCE_SCOPE');
  if(config.runtimeProvenance===true)plan.runtimeProvenance=true;
  check(typeof (config.frontendProvenance??false)==='boolean'&&(!config.frontendProvenance||config.componentStageExecution===true),'FRONTEND_PROVENANCE_SCOPE');
  if(config.frontendProvenance===true)plan.frontendProvenance=true;
  check(typeof (config.engineResourceProvenance??false)==='boolean'&&(!config.engineResourceProvenance||config.componentStageExecution===true),'ENGINE_RESOURCE_PROVENANCE_SCOPE');
  if(config.engineResourceProvenance===true)plan.engineResourceProvenance=true;
  if(config.localProjection!==undefined){
    const local=config.localProjection;
    check(config.operation===localOperation&&['producer','consumer'].includes(local.role)&&
      Number.isSafeInteger(local.processPid)&&local.processPid>0&&
      Object.keys(local).sort().join('|')==='processPid|role'&&
      /^\d+$/.test(config.run)&&config.attempt===1&&plan.componentStageExecution===true&&
      plan.engineResourceProvenance===true&&plan.runtimeProvenance===true&&
      basename(root)===localWork(local.role)&&
      (!config.nativeHotPostClose||local.role==='consumer'&&plan.nativeHotExternal!==undefined),'LOCAL_PROJECTION_SCOPE');
    plan.localProjection=local;
    const order=local.role==='producer'?retainedStages:[...retainedStages,'frontend','kit','qa'];
    plan.stages=order.map(name=>plan.stages.find(s=>s.id===name));
  }
  const r=new Recovery(plan,journal(root,'assembly-recovery.json'),p=>p==='kit'?kitStamp(kit):fileStamp(root,p));
  return r;
}

// Fixed same-job evidence only; subordinate events in the existing journal.
// The trusted Python capture independently hashes actual handoff files and
// rechecks them before compilation. This receipt never authorises reuse.
const componentStages=['frontend','engine','runtime','resources'];
const retainedStages=['engine','runtime','resources'];
const localOperation='P4-PDP-06-07-CONDITIONAL-INTEGRATED-01';
const localWork=role=>'P4-D1-STATIC-ASSEMBLY-01-binding'+(role==='producer'?'-producer':'');
const stageOrder=r=>r.plan.localProjection?.role==='producer'?retainedStages:
  r.plan.localProjection?.role==='consumer'?[...retainedStages,'frontend']:componentStages;
const componentKeys=(x,keys)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).sort().join('|')===keys;

// The source/tool observation is evidence only. Compute the digest independently
// from canonical, bounded receipt fields; the native binding still owns guards.
const inputStages=[...componentStages,'kit','qa'];
const canonical=value=>Array.isArray(value)?'['+value.map(canonical).join(',')+']':
  value!==null&&typeof value==='object'?'{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}':JSON.stringify(value);
function observedReceipt(root){
  const name='component-inputs.json',stamp=fileStamp(root,name);
  check(stamp.bytes>0&&stamp.bytes<=16384,'COMPONENT_INPUT_RECEIPT_BOUND');
  const v=JSON.parse(readFileSync(join(root,name),'utf8'));
  check(componentKeys(v,'componentFingerprints|componentReuseAdmitted|evidence|runtimeToolchainQualified|schema|scope')&&v.schema===1&&v.scope==='OBSERVED_INPUT_EVIDENCE_ONLY'&&v.runtimeToolchainQualified===false&&v.componentReuseAdmitted===false,'COMPONENT_OBSERVATION_SCOPE');
  const e=v.evidence;
  check(componentKeys(e,'control|host|sourceFingerprints|tools')&&hex(e.control)&&componentKeys(e.sourceFingerprints,'engine|frontend|kit|qa|resources|runtime')&&Object.values(e.sourceFingerprints).every(hex),'COMPONENT_OBSERVATION_SOURCE');
  check(componentKeys(e.tools,'cargo|cl|git|linker|node|pwsh|python|rc|rustc')&&Object.values(e.tools).every(hex),'COMPONENT_OBSERVATION_TOOLS');
  check(componentKeys(e.host,'arch|image|os|pythonVersion')&&e.host.os==='Windows'&&e.host.arch==='X64'&&Object.values(e.host).every(x=>typeof x==='string'&&/^[A-Za-z0-9_.-]{1,96}$/.test(x)),'COMPONENT_OBSERVATION_HOST');
  check(componentKeys(v.componentFingerprints,'engine|frontend|kit|qa|resources|runtime')&&inputStages.every(stage=>v.componentFingerprints[stage]===hash(canonical({stage,source:e.sourceFingerprints[stage],tools:e.tools,host:e.host,control:e.control}))),'COMPONENT_OBSERVATION_FINGERPRINT');
  check(JSON.stringify(fileStamp(root,name))===JSON.stringify(stamp),'COMPONENT_INPUT_RECEIPT_DRIFT');
  return {value:v,stamp};
}
export function recordComponentInputs(r,root,config){
  check(config.componentInputBinding===true&&r.plan.componentInputBinding===true&&!r.state.terminal&&(r.plan.componentStageExecution===true?Object.values(r.state.stages).every(s=>s.status==='pending'):r.current('kit').status==='running')&&!r.state.events.some(e=>e.kind==='component-inputs'||e.kind==='component-capture'),'COMPONENT_INPUT_ORDER');
  const {value,stamp}=observedReceipt(root);
  check(value.evidence.control===config.kitFingerprint,'COMPONENT_OBSERVATION_CONTROL');
  r.change('component-inputs',r.plan.localProjection?.role==='producer'?'engine':'kit',()=>{},{
    receipt:stamp,componentFingerprints:value.componentFingerprints,reuseAdmitted:false
  });
}
function componentBinding(r,root,config,stage){
  check((config.componentInputBinding===true)===(r.plan.componentInputBinding===true),'COMPONENT_INPUT_PLAN_DRIFT');
  if(config.componentInputBinding!==true)return config.kitFingerprint;
  const rows=r.state.events.filter(e=>e.kind==='component-inputs');
  check(rows.length===1&&rows[0].reuseAdmitted===false,'COMPONENT_INPUTS_UNVERIFIED');
  const {value,stamp}=observedReceipt(root);
  check(value.evidence.control===config.kitFingerprint&&JSON.stringify(rows[0].receipt)===JSON.stringify(stamp)&&canonical(rows[0].componentFingerprints)===canonical(value.componentFingerprints),'COMPONENT_INPUT_RECEIPT_DRIFT');
  return value.componentFingerprints[stage];
}

export function recordComponent(r,root,config,stage){
  check(config.componentCapture===true&&r.plan.componentCapture===true&&!r.state.terminal&&r.current(r.plan.componentStageExecution===true?stage:'kit').status==='running','COMPONENT_CAPTURE_NOT_ADMITTED');
  const prior=r.state.events.filter(e=>['component-capture','component-restore'].includes(e.kind));
  check(stage===stageOrder(r)[prior.length]&&(r.plan.localProjection?.role!=='consumer'||stage==='frontend'),'COMPONENT_ORDER');
  const name='component-'+stage+'.json',stamp=fileStamp(root,name);
  check(stamp.bytes>0&&stamp.bytes<=1024*1024,'COMPONENT_RECEIPT_BOUND');
  const value=JSON.parse(readFileSync(join(root,name),'utf8'));
  check(componentKeys(value,'bytes|files|inputBinding|manifestSha256|reuseAdmitted|schema|stage')&&value.schema===1&&value.stage===stage&&value.inputBinding===componentBinding(r,root,config,stage)&&value.reuseAdmitted===false,'COMPONENT_RECEIPT_SCOPE');
  check(Array.isArray(value.files)&&value.files.length>0&&value.files.length<=8192,'COMPONENT_ENTRY_BOUND');
  const seen=new Set();let total=0;
  for(const row of value.files){
    check(componentKeys(row,'bytes|path|sha256')&&typeof row.path==='string'&&row.path.length<=512&&row.path.split('/').every(x=>/^[A-Za-z0-9_.@+ -]+$/.test(x)&&x!=='.'&&x!=='..')&&Number.isSafeInteger(row.bytes)&&row.bytes>0&&hex(row.sha256),'COMPONENT_FILE_SCOPE');
    const k=row.path.toLowerCase();check(!seen.has(k),'COMPONENT_DUPLICATE');seen.add(k);total+=row.bytes;
    check(total<=8*1024**3,'COMPONENT_BYTES_BOUND');
  }
  if(stage==='frontend'&&r.plan.frontendProvenance===true){
    const prefix=basename(resolve(root))+'/';
    const rows=value.files.filter(x=>x.path===prefix+'frontend-provenance.json');
    check(rows.length===1,'FRONTEND_PROVENANCE_REQUIRED');
    const receipt=fileStamp(root,'frontend-provenance.json');
    check(receipt.bytes>0&&receipt.bytes<=65536&&receipt.bytes===rows[0].bytes&&receipt.sha256===rows[0].sha256,'FRONTEND_PROVENANCE_DRIFT');
    const proof=JSON.parse(readFileSync(join(root,'frontend-provenance.json'),'utf8'));
    check(proof.schema===1&&proof.scope==='FRONTEND_SAME_JOB_PROVENANCE_ONLY'&&proof.candidate===r.plan.candidate&&proof.componentReuseAdmitted===false&&proof.frontendToolchainQualified===false,'FRONTEND_PROVENANCE_RECEIPT_SCOPE');
    check(Object.keys(proof.archives??{}).length===31&&Object.keys(proof.tools??{}).sort().join('|')==='node.exe|node_modules/npm/bin/npm-cli.js'&&proof.evidence?.inputCount===31&&proof.evidence?.noticeCount===30,'FRONTEND_PROVENANCE_EVIDENCE');
    const log=proof.commandLog;
    check(componentKeys(log,'bytes|path|sha256')&&typeof log.path==='string'&&log.path.startsWith(prefix)&&/^command-[0-9]+\.log$/.test(log.path.slice(prefix.length))&&Number.isSafeInteger(log.bytes)&&log.bytes>0&&log.bytes<=64*1024**2&&hex(log.sha256),'FRONTEND_PROVENANCE_LOG_SCOPE');
    check(value.files.some(x=>canonical(x)===canonical(log))&&canonical({...fileStamp(root,log.path.slice(prefix.length)),path:log.path})===canonical(log),'FRONTEND_PROVENANCE_LOG_DRIFT');
    check(canonical(fileStamp(root,'frontend-provenance.json'))===canonical(receipt),'FRONTEND_PROVENANCE_DRIFT');
  }
  if((stage==='engine'||stage==='resources')&&r.plan.engineResourceProvenance===true){
    const prefix=basename(resolve(root))+'/', name=stage+'-provenance.json';
    const rows=value.files.filter(x=>x.path===prefix+name);
    check(rows.length===1,'ENGINE_RESOURCE_PROVENANCE_REQUIRED');
    const receipt=fileStamp(root,name);
    check(receipt.bytes>0&&receipt.bytes<=65536&&receipt.bytes===rows[0].bytes&&receipt.sha256===rows[0].sha256,'ENGINE_RESOURCE_PROVENANCE_DRIFT');
    const proof=JSON.parse(readFileSync(join(root,name),'utf8'));
    check(componentKeys(proof,'componentReuseAdmitted|evidence|files|fullQualification|schema|scope')&&proof.schema===1&&proof.scope===stage.toUpperCase()+'_SAME_JOB_PROVENANCE_ONLY'&&proof.fullQualification===false&&proof.componentReuseAdmitted===false,'ENGINE_RESOURCE_PROVENANCE_SCOPE');
    check(Array.isArray(proof.files)&&proof.files.length===(stage==='engine'?52:10)&&new Set(proof.files.map(x=>x.path.toLowerCase())).size===proof.files.length&&proof.files.every(x=>value.files.some(y=>canonical(x)===canonical(y))),'ENGINE_RESOURCE_PROVENANCE_FILES');
    if(stage==='engine'){
      check(proof.evidence?.archiveCount===45&&proof.evidence?.publisherCount===42&&proof.evidence?.fullSettlement===false&&proof.evidence?.smokePassed===true,'ENGINE_PROVENANCE_EVIDENCE');
      const logs=proof.files.filter(x=>x.path.startsWith(prefix)&&/^command-[0-9]+\.log$/.test(x.path.slice(prefix.length)));
      check(logs.length===1&&canonical({...fileStamp(root,logs[0].path.slice(prefix.length)),path:logs[0].path})===canonical(logs[0]),'ENGINE_PROVENANCE_LOG_DRIFT');
    }else{
      check(proof.evidence?.derivedNoticeCount===9&&proof.evidence?.inference===false&&proof.evidence?.publisherRevision==='daeb8e2d528a760970442092f6bf1e55c3b659eb','RESOURCE_PROVENANCE_EVIDENCE');
    }
    check(canonical(fileStamp(root,name))===canonical(receipt),'ENGINE_RESOURCE_PROVENANCE_DRIFT');
  }
  if(stage==='runtime'&&r.plan.runtimeProvenance===true){
    const prefix=basename(resolve(root))+'/';
    const provenance=value.files.filter(x=>x.path===prefix+'runtime-provenance.json');
    check(provenance.length===1,'RUNTIME_PROVENANCE_REQUIRED');
    const receipt=fileStamp(root,'runtime-provenance.json');
    check(receipt.bytes>0&&receipt.bytes<=65536&&receipt.bytes===provenance[0].bytes&&receipt.sha256===provenance[0].sha256,'RUNTIME_PROVENANCE_DRIFT');
    const proof=JSON.parse(readFileSync(join(root,'runtime-provenance.json'),'utf8'));
    check(componentKeys(proof,'commandLog|componentReuseAdmitted|evidence|runtimeToolchainQualified|schema|scope')&&proof.schema===1&&proof.scope==='STATIC_RUNTIME_SAME_JOB_PROVENANCE_ONLY'&&proof.componentReuseAdmitted===false&&proof.runtimeToolchainQualified===false,'RUNTIME_PROVENANCE_RECEIPT_SCOPE');
    const log=proof.commandLog;
    check(componentKeys(log,'bytes|path|sha256')&&typeof log.path==='string'&&log.path.startsWith(prefix)&&/^command-[0-9]+\.log$/.test(log.path.slice(prefix.length))&&Number.isSafeInteger(log.bytes)&&log.bytes>0&&log.bytes<=64*1024**2&&hex(log.sha256),'RUNTIME_PROVENANCE_LOG_SCOPE');
    check(value.files.some(x=>canonical(x)===canonical(log))&&canonical({...fileStamp(root,log.path.slice(prefix.length)),path:log.path})===canonical(log),'RUNTIME_PROVENANCE_LOG_DRIFT');
    check(canonical(fileStamp(root,'runtime-provenance.json'))===canonical(receipt),'RUNTIME_PROVENANCE_DRIFT');
  }
  check(value.bytes===total&&value.manifestSha256===hash(JSON.stringify(value.files.map(x=>({bytes:x.bytes,path:x.path,sha256:x.sha256})))),'COMPONENT_MANIFEST_DRIFT');
  check(JSON.stringify(fileStamp(root,name))===JSON.stringify(stamp),'COMPONENT_RECEIPT_DRIFT');
  r.change('component-capture',r.plan.componentStageExecution===true?stage:'kit',()=>{},{
    component:stage,inputBinding:value.inputBinding,manifestSha256:value.manifestSha256,
    files:value.files.length,bytes:total,receipt:stamp,reuseAdmitted:false
  });
  if(r.plan.componentStageExecution===true)r.complete(stage);
}
export function verifyComponentReceipts(r,root,config){
  check((config.componentCapture===true)===(r.plan.componentCapture===true),'COMPONENT_CAPTURE_PLAN_DRIFT');
  if(config.componentCapture!==true)return;
  const rows=r.state.events.filter(e=>['component-capture','component-restore'].includes(e.kind));
  const order=stageOrder(r),consumer=r.plan.localProjection?.role==='consumer';
  check(rows.length===order.length&&rows.every((e,i)=>e.component===order[i]&&
    e.kind===(consumer&&retainedStages.includes(e.component)?'component-restore':'component-capture')&&
    e.inputBinding===componentBinding(r,root,config,e.component)&&e.reuseAdmitted===(e.kind==='component-restore')&&
    canonical(e.receipt)===canonical(fileStamp(root,'component-'+e.component+'.json'))),'COMPONENT_RECEIPTS_UNVERIFIED');
}

function restoreLocalComponent(r,root,config,stage){
  check(r.plan.localProjection?.role==='consumer'&&retainedStages.includes(stage),'LOCAL_RESTORE_SCOPE');
  const index=retainedStages.indexOf(stage);
  check(r.current('frontend').status==='pending'&&
    retainedStages.slice(0,index).every(k=>r.current(k).status==='restored'),'LOCAL_RESTORE_ORDER');
  const parent=dirname(root),from=join(parent,localWork('producer'));
  const exitName='p4-local-producer-exit.json',exitStamp=fileStamp(parent,exitName);
  check(exitStamp.bytes<=4096,'LOCAL_PRODUCER_EXIT_BOUND');
  const exit=JSON.parse(readFileSync(join(parent,exitName),'utf8'));
  check(componentKeys(exit,'attempt|candidate|config|exitCode|journal|operation|processPid|run|schema|tree')&&exit.schema===1&&exit.exitCode===0&&
    exit.operation===r.plan.operation&&exit.run===r.plan.run&&exit.attempt===r.plan.attempt&&
    exit.processPid!==r.plan.localProjection.processPid&&Number.isSafeInteger(exit.processPid)&&
    exit.candidate!==r.plan.candidate&&exit.tree!==r.plan.tree,'LOCAL_PRODUCER_EXIT_IDENTITY');
  check(canonical(exitStamp)===canonical(fileStamp(parent,exitName))&&
    canonical(exit.journal)===canonical(fileStamp(from,'assembly-recovery.json'))&&
    canonical(exit.config)===canonical(fileStamp(from,'assembly-recovery-config.json')),'LOCAL_PRODUCER_DRIFT');
  const prior=journal(from,'assembly-recovery.json').load();
  check(prior?.terminal===true&&prior.events.at(-1)?.kind==='finish'&&
    prior.plan.localProjection?.role==='producer'&&prior.plan.localProjection.processPid===exit.processPid&&
    ['operation','run','attempt','candidate','tree'].every(k=>prior.plan[k]===exit[k])&&
    canonical(exit.journal)===canonical(fileStamp(from,'assembly-recovery.json')),'LOCAL_PRODUCER_UNVERIFIED');
  const before=observedReceipt(from).value,after=observedReceipt(root).value;
  check(canonical(before.evidence.tools)===canonical(after.evidence.tools)&&
    canonical(before.evidence.host)===canonical(after.evidence.host)&&before.evidence.control===after.evidence.control&&
    inputStages.every(k=>(before.componentFingerprints[k]===after.componentFingerprints[k])===retainedStages.includes(k)),
    'LOCAL_SELECTIVITY_DRIFT');
  const saved=prior.stages[stage],name='component-'+stage+'.json',receipt=fileStamp(root,name);
  const events=prior.events.filter(e=>e.kind==='component-capture'&&e.component===stage);
  const binding=componentBinding(r,root,config,stage);
  check(saved?.status==='verified'&&events.length===1&&events[0].inputBinding===binding&&
    canonical(saved.manifest)===canonical([receipt])&&canonical(events[0].receipt)===canonical(receipt)&&
    canonical(fileStamp(from,name))===canonical(receipt),'LOCAL_RESTORE_RECEIPT_DRIFT');
  r.restore(stage,{stage,key:saved.key,manifest:saved.manifest,producer:{...saved.producer,processPid:exit.processPid}},
    item=>['operation','run','attempt','candidate','tree','processPid'].every(k=>item.producer[k]===exit[k]));
  r.change('component-restore',stage,()=>{},{component:stage,inputBinding:binding,manifestSha256:events[0].manifestSha256,
    files:events[0].files,bytes:events[0].bytes,receipt,reuseAdmitted:true});
}

// Record a scoped actual observer result, never a correction admission.
export function recordNativeJob(r,root){
  check(r.plan.nativeOwnedJob===true&&!r.state.terminal&&r.current('qa').status==='running'&&!r.state.events.some(e=>e.kind==='native-job'),'NATIVE_JOB_ORDER');
  const stamp=fileStamp(root,'native-job-observation.json');
  check(stamp.bytes>0&&stamp.bytes<=8192,'NATIVE_JOB_RECEIPT_BOUND');
  const v=JSON.parse(readFileSync(join(root,stamp.path),'utf8'));
  check(componentKeys(v,'endpointsQualified|exitCode|externalRolesQualified|identity|recoverable|repeatedZero|retainedHandles|schema|scope|scratchQualified|session|status|total')&&v.schema===1&&v.scope==='OWNED_JOB_OBSERVATION_ONLY'&&v.session===1&&v.externalRolesQualified===false&&v.endpointsQualified===false&&v.scratchQualified===false&&v.recoverable===false,'NATIVE_JOB_RECEIPT_SCOPE');
  const i=v.identity,p=r.plan,k=r.verified('kit');
  check(componentKeys(i,'attempt|candidate|kitManifest|operation|run|startSequence|tree')&&['operation','run','attempt','candidate','tree'].every(x=>i[x]===p[x])&&i.startSequence===r.state.sequence&&r.state.events.at(-1)?.kind==='start'&&r.state.events.at(-1)?.stage==='qa'&&canonical(i.kitManifest)===canonical(k.manifest),'NATIVE_JOB_RECEIPT_IDENTITY');
  check(Number.isSafeInteger(v.retainedHandles)&&v.retainedHandles>=0&&v.retainedHandles<=64&&
    (v.total===null||Number.isSafeInteger(v.total)&&v.total>=0&&v.total<=64)&&
    (v.exitCode===null||Number.isSafeInteger(v.exitCode)&&v.exitCode>=0&&v.exitCode<=0xffffffff)&&
    (v.status==='UNKNOWN'&&v.repeatedZero===false||v.status==='OBSERVED_DRAIN'&&v.repeatedZero===true&&v.total>=1&&v.retainedHandles>=1&&v.retainedHandles<=v.total&&v.exitCode!==null),'NATIVE_JOB_OBSERVATION');
  check(canonical(fileStamp(root,stamp.path))===canonical(stamp),'NATIVE_JOB_RECEIPT_DRIFT');
  r.change('native-job','qa',()=>{},{receipt:stamp,observation:v.status,exitCode:v.exitCode,total:v.total,retainedHandles:v.retainedHandles,fullSettlement:false});
}
function verifyNativeJob(r,root){
  if(r.plan.nativeOwnedJob!==true)return;
  const events=r.state.events.filter(e=>e.kind==='native-job');
  check(events.length===1&&events[0].observation==='OBSERVED_DRAIN'&&events[0].exitCode===0&&events[0].fullSettlement===false&&canonical(events[0].receipt)===canonical(fileStamp(root,'native-job-observation.json')),'NATIVE_JOB_SUCCESS_UNVERIFIED');
}

// Independent sampled post-close evidence. No full settlement or recovery grant.
export function recordNativeSettlement(r,root){
  check(r.plan.nativeSettlementWitness===true&&!r.state.terminal&&r.current('qa').status==='running'&&!r.state.events.some(e=>e.kind==='native-settlement'),'NATIVE_SETTLEMENT_ORDER');
  verifyNativeJob(r,root);
  const job=JSON.parse(readFileSync(join(root,'native-job-observation.json'),'utf8'));
  const receipt=fileStamp(root,'native-post-close-settlement.json');
  check(receipt.bytes>0&&receipt.bytes<=8192,'NATIVE_SETTLEMENT_RECEIPT_BOUND');
  const v=JSON.parse(readFileSync(join(root,receipt.path),'utf8'));
  check(componentKeys(v,'fullSettlement|identity|newSurvivors|ownedJobDrain|profileInventories|recoveryAdmitted|schema|scope|source')&&v.schema===1&&v.scope==='NATIVE_POST_CLOSE_SAMPLED_SETTLEMENT_ONLY'&&v.ownedJobDrain===true&&v.newSurvivors===0&&v.fullSettlement===false&&v.recoveryAdmitted===false&&canonical(v.identity)===canonical(job.identity),'NATIVE_SETTLEMENT_RECEIPT_SCOPE');
  const profiles=v.profileInventories;
  check(Array.isArray(profiles)&&profiles.length>=1&&profiles.length<=2&&profiles[0]!==null&&profiles[0]?.entries>0&&profiles.every(x=>x===null||componentKeys(x,'bytes|entries|sha256')&&Number.isSafeInteger(x.bytes)&&x.bytes>=0&&x.bytes<=512*1024**2&&Number.isSafeInteger(x.entries)&&x.entries>=0&&x.entries<=8192&&hex(x.sha256)),'NATIVE_SETTLEMENT_PROFILE_SCOPE');
  const source=fileStamp(root,'rapid_synthetic_revenue.csv');
  check(componentKeys(v.source,'bytes|sha256')&&source.bytes>0&&v.source.bytes===source.bytes&&v.source.sha256===source.sha256,'NATIVE_SETTLEMENT_SOURCE_DRIFT');
  check(canonical(fileStamp(root,receipt.path))===canonical(receipt),'NATIVE_SETTLEMENT_RECEIPT_DRIFT');
  r.change('native-settlement','qa',()=>{},{receipt,source,sampledOnly:true,fullSettlement:false});
}
function verifyNativeSettlement(r,root){
  if(r.plan.nativeSettlementWitness!==true)return;
  const events=r.state.events.filter(e=>e.kind==='native-settlement');
  check(events.length===1&&events[0].sampledOnly===true&&events[0].fullSettlement===false&&canonical(events[0].receipt)===canonical(fileStamp(root,'native-post-close-settlement.json'))&&canonical(events[0].source)===canonical(fileStamp(root,'rapid_synthetic_revenue.csv')),'NATIVE_SETTLEMENT_WITNESS_UNVERIFIED');
}

// Exact pre-reviewed synthetic assertion, never a correction to real product QA.
// No new native session, no remote command or general correction admission.
function hotProof(r,root){
  check(r.plan.nativeHotPostClose===true&&!r.state.terminal,'NATIVE_HOT_SCOPE');
  verifyNativeJob(r,root);verifyNativeSettlement(r,root);
  const source=fileStamp(root,'rapid_synthetic_revenue.csv');
  check(source.bytes===533&&source.sha256==='c3dc6ef24f791c1ce1dea7f2de2de8e4f6d05d64f18aea5519475d27608043d2','NATIVE_HOT_EXACT_SYNTHETIC_SOURCE');
  const stamp=fileStamp(root,'native-hot-observation.json');
  check(stamp.bytes>0&&stamp.bytes<=8192,'NATIVE_HOT_OBSERVATION_BOUND');
  const p=JSON.parse(readFileSync(join(root,stamp.path),'utf8'));
  const job=JSON.parse(readFileSync(join(root,'native-job-observation.json'),'utf8'));
  check(componentKeys(p,'columns|external|identity|managed|rows|schema|scope')&&p.schema===1&&p.scope==='ACTUAL_POST_CLOSE_ENDPOINT_ASSERTION_ONLY'&&p.rows===24&&p.columns===4&&canonical(p.identity)===canonical(job.identity),'NATIVE_HOT_OBSERVATION_SCOPE');
  for(const v of [p.external,p.managed])check(componentKeys(v,'bytes|endpoint_sha256|sha256')&&v.bytes===source.bytes&&v.sha256===source.sha256&&hex(v.endpoint_sha256),'NATIVE_HOT_ENDPOINT_SCOPE');
  check(p.external.endpoint_sha256!==p.managed.endpoint_sha256,'NATIVE_HOT_ENDPOINT_ALIAS');
  check(canonical(stamp)===canonical(fileStamp(root,stamp.path)),'NATIVE_HOT_OBSERVATION_DRIFT');
  r.verified('kit');
  return {stamp,source};
}
export function failNativeHotAssertion(r,root){
  check(r.plan.nativeHotPostClose===true&&r.current('qa').status==='running'&&r.state.corrections===0&&!r.state.events.some(e=>e.kind==='native-hot-observation'),'NATIVE_HOT_FIRST_ASSERTION_ORDER');
  const proof=hotProof(r,root),expected=fileStamp(root,'expected.txt');
  check(expected.bytes===2&&expected.sha256===hash('23')&&canonical(r.current('qa').inputs)==canonical([expected]),'NATIVE_HOT_EXPECTED_INPUT');
  r.change('native-hot-observation','qa',()=>{},{...proof,scope:'POST_CLOSE_READ_ONLY_ASSERTION',fullSettlement:false});
  // Native command, independently checked endpoints and scoped settlement all
  // succeeded. Only this supplementary assertion fails; no unknown native
  // failure is recoverable, and the correction never launches a process.
  r.fail('qa','QA_ASSERTION','OBSERVED_SETTLED');
}
export function applyNativeHotCorrection(r,root){
  check(r.plan.nativeHotExternal===undefined&&r.plan.nativeHotPostClose===true&&r.current('qa').status==='failed'&&r.state.corrections===0,'NATIVE_HOT_CORRECTION_ORDER');
  const proof=hotProof(r,root),event=r.state.events.find(e=>e.kind==='native-hot-observation');
  check(event&&canonical(event.stamp)===canonical(proof.stamp)&&canonical(event.source)===canonical(proof.source),'NATIVE_HOT_OBSERVATION_DRIFT');
  const s=r.current('qa'),p=r.plan,f=s.failure,expected=fileStamp(root,'expected.txt');
  check(f?.code==='QA_ASSERTION'&&f.settlement==='OBSERVED_SETTLED'&&r.now()<=f.deadline&&expected.sha256===hash('23')&&canonical(s.inputs)===canonical([expected]),'NATIVE_HOT_NOT_RECOVERABLE');
  const receipt={operation:p.operation,run:p.run,attempt:p.attempt,candidate:p.candidate,tree:p.tree,stage:'qa',sequence:r.state.sequence+1,failureSequence:f.sequence,previousFingerprint:s.fingerprint,nextFingerprint:hash('24'),changes:[{path:'expected.txt',before:hash('23'),after:hash('24')}]};
  // The immutable plan admits only the predetermined 23 -> 24 fixture value.
  // This is not a live external review, and no arbitrary value/code is accepted.
  const tmp=join(root,'expected.txt.next');check(!existsSync(tmp),'NATIVE_HOT_INTERRUPTED');
  const fd=openSync(tmp,'wx',0o600);try{writeFileSync(fd,'24');fsyncSync(fd);}finally{closeSync(fd);}
  renameSync(tmp,join(root,'expected.txt'));
  r.correct('qa',receipt,c=>canonical(c)===canonical(receipt));
}
// External review is a separate, immutable one-use mode. Only the existing
// 23 -> 24 supplementary assertion can be corrected; no arbitrary value/code.
// Waiting never writes expected.txt. The Python adapter independently rechecks
// the actual endpoints, process/scratch witness and manifests before applying.
function reviewNativeEnvelope(r,root,envelope){
  const activation=r.plan.nativeHotExternal;
  check(typeof activation==='string'&&r.plan.nativeHotPostClose===true,'NATIVE_HOT_EXTERNAL_SCOPE');
  const proof=hotProof(r,root),event=r.state.events.find(e=>e.kind==='native-hot-observation');
  check(event&&canonical(event.stamp)===canonical(proof.stamp)&&canonical(event.source)===canonical(proof.source),'NATIVE_HOT_OBSERVATION_DRIFT');
  const change=validateReceipt(r,activation,envelope);
  check(envelope.receipt.expected==='24'&&envelope.receipt.before===hash('23')&&envelope.receipt.after===hash('24')&&fileStamp(root,'expected.txt').sha256===hash('23'),'NATIVE_HOT_EXTERNAL_VALUE');
  return change;
}
export async function waitNativeHotReview(r,root,config,options={}){
  try{
    check(r.plan.nativeHotExternal!==undefined&&r.plan.nativeHotExternal===config.nativeHotExternal,'NATIVE_HOT_EXTERNAL_SCOPE');
    const path=join(root,'native-hot-review.json');
    check(!existsSync(path),'NATIVE_HOT_REVIEW_ALREADY_PRESENT');
    verifyComponentReceipts(r,root,config);
    const envelope=await waitForEnvelope(r,r.plan.nativeHotExternal,{...options,review:value=>{
      verifyComponentReceipts(r,root,config);reviewNativeEnvelope(r,root,value);return true;
    }});
    reviewNativeEnvelope(r,root,envelope);
    const fd=openSync(path,'wx',0o600);try{writeFileSync(fd,JSON.stringify(envelope));fsyncSync(fd);}finally{closeSync(fd);}
    check(fileStamp(root,'expected.txt').sha256===hash('23')&&r.current('qa').status==='failed','NATIVE_HOT_WAIT_MUTATED');
    return envelope.head;
  }catch(e){if(!r.state.terminal)r.abort();throw e;}
}
export async function applyNativeHotReview(r,root,config,{read=githubRead}={}){
  try{
    check(r.plan.nativeHotExternal!==undefined&&r.plan.nativeHotExternal===config.nativeHotExternal,'NATIVE_HOT_EXTERNAL_SCOPE');
    verifyComponentReceipts(r,root,config);
    const name='native-hot-review.json',stamp=fileStamp(root,name);
    check(stamp.bytes>0&&stamp.bytes<=8192,'NATIVE_HOT_REVIEW_BOUND');
    const envelope=JSON.parse(readFileSync(join(root,name),'utf8'));
    const current=await readCorrection(read,r.plan.nativeHotExternal);
    check(current&&canonical(current)===canonical(envelope)&&canonical(fileStamp(root,name))===canonical(stamp),'NATIVE_HOT_REVIEW_DRIFT');
    verifyComponentReceipts(r,root,config);reviewNativeEnvelope(r,root,envelope);
    applyCorrection(r,root,r.plan.nativeHotExternal,envelope);
    r.change('native-hot-external-review','qa',()=>{},{commit:envelope.head,receipt:stamp,correctionSequence:r.state.sequence});
    return envelope.head;
  }catch(e){if(!r.state.terminal)r.abort();throw e;}
}
function verifyExternalReview(r,root){
  if(r.plan.nativeHotExternal===undefined)return;
  const rows=r.state.events.filter(e=>e.kind==='native-hot-external-review');
  const correction=r.state.events.filter(e=>e.kind==='correction');
  check(rows.length===1&&correction.length===1&&rows[0].correctionSequence===correction[0].sequence&&rows[0].sequence===correction[0].sequence+1&&canonical(rows[0].receipt)===canonical(fileStamp(root,'native-hot-review.json')),'NATIVE_HOT_EXTERNAL_REVIEW_UNVERIFIED');
}

export function beginNativeHotResume(r,root,config){
  check(r.plan.nativeHotPostClose===true&&r.current('qa').status==='invalidated'&&r.state.corrections===1,'NATIVE_HOT_RESUME_ORDER');
  const proof=hotProof(r,root),event=r.state.events.find(e=>e.kind==='native-hot-observation');
  check(event&&canonical(event.stamp)===canonical(proof.stamp)&&canonical(event.source)===canonical(proof.source)&&fileStamp(root,'expected.txt').sha256===hash('24'),'NATIVE_HOT_RESUME_DRIFT');
  verifyComponentReceipts(r,root,config);
  verifyExternalReview(r,root);
  const stages=['frontend','engine','runtime','resources','kit'];
  for(const stage of stages){
    const v=r.verified(stage);
    const retained=r.plan.localProjection?.role==='consumer'&&retainedStages.includes(stage);
    const count=kind=>r.state.events.filter(e=>e.kind===kind&&e.stage===stage).length;
    check(count('start')===(retained?0:1)&&count('restore')===(retained?1:0)&&
      v.status===(retained?'restored':'verified')&&v.producer.run===r.plan.run&&
      v.producer.operation===r.plan.operation,'NATIVE_HOT_REUSE_PRODUCER');
  }
  for(const stage of stages){const v=r.verified(stage);r.change('reuse',stage,()=>{},{key:v.key,producer:v.producer});}
  r.start('qa');
}
function verifyNativeHotComplete(r,root){
  if(r.plan.nativeHotPostClose!==true)return;
  verifyExternalReview(r,root);
  const proof=hotProof(r,root),event=r.state.events.find(e=>e.kind==='native-hot-observation');
  check(event&&canonical(event.stamp)===canonical(proof.stamp)&&canonical(event.source)===canonical(proof.source)&&r.state.corrections===1&&r.state.events.filter(e=>e.kind==='start'&&e.stage==='qa').length===2&&r.state.events.filter(e=>e.kind==='reuse').length===5&&fileStamp(root,'expected.txt').sha256===hash('24'),'NATIVE_HOT_COMPLETION_UNVERIFIED');
}

// Fixed verbs; ordinary native failures cannot apply corrections.
async function main(){
  const [root,verb,...rest]=process.argv.slice(2);check(root&&rest.length===0,'ASSEMBLY_ARGUMENTS');
  const cfgPath=join(resolve(root),'assembly-recovery-config.json');fileStamp(root,'assembly-recovery-config.json');
  check(lstatSync(cfgPath).size<=8192,'ASSEMBLY_CONFIG_BOUND');const config=JSON.parse(readFileSync(cfgPath,'utf8'));
  check(config.syntheticCorrection===false,'NATIVE_CORRECTION_NOT_ADMITTED');
  check(typeof (config.componentCapture??false)==='boolean','COMPONENT_CAPTURE_SCOPE');
  if(config.localProjection)check(config.localProjection.processPid===process.ppid,'LOCAL_PROJECTION_PROCESS');
  const r=assemblyRecovery(root,join(resolve(root),'desktop-launch'),config);
  if(verb==='begin-kit'){
    if(r.plan.componentStageExecution===true)verifyComponentReceipts(r,resolve(root),config);
    r.start('kit');
  }
  else if(/^begin-component-(frontend|engine|runtime|resources)$/.test(verb)){
    check(r.plan.componentStageExecution===true,'COMPONENT_EXECUTION_NOT_ADMITTED');
    const stage=verb.slice('begin-component-'.length);
    componentBinding(r,resolve(root),config,stage);
    const order=stageOrder(r),i=order.indexOf(stage),consumer=r.plan.localProjection?.role==='consumer';
    check(i>=0&&(!consumer||stage==='frontend')&&
      order.slice(0,i).every(k=>r.current(k).status===(consumer?'restored':'verified'))&&
      order.slice(i+1).every(k=>r.current(k).status==='pending'),'COMPONENT_EXECUTION_ORDER');
    r.start(stage);
  }
  else if(verb==='assert-kit-running'){
    check(r.plan.componentStageExecution===true&&!r.state.terminal&&r.current('kit').status==='running','KIT_STAGE_NOT_RUNNING');
    verifyComponentReceipts(r,resolve(root),config);
    check(r.current('kit').key===r.key('kit'),'KIT_STAGE_INPUT_DRIFT');
  }
  else if(verb==='fail-assembly'){
    check(r.plan.componentStageExecution===true,'COMPONENT_EXECUTION_NOT_ADMITTED');
    const running=r.plan.stages.find(s=>r.current(s.id).status==='running');
    if(running)r.fail(running.id,'UNCLASSIFIED_BUILD_FAILURE','UNKNOWN');
    else r.abort();
  }
  else if(verb==='complete-kit'){verifyComponentReceipts(r,resolve(root),config);r.complete('kit');}
  else if(verb==='record-component-inputs')recordComponentInputs(r,resolve(root),config);
  else if(/^record-component-restore-(engine|runtime|resources)$/.test(verb))
    restoreLocalComponent(r,resolve(root),config,verb.slice('record-component-restore-'.length));
  else if(verb==='finish-local-producer'){
    check(r.plan.localProjection?.role==='producer','LOCAL_PRODUCER_SCOPE');
    verifyComponentReceipts(r,resolve(root),config);
    r.finish();
  }
  else if(/^record-component-(frontend|engine|runtime|resources)$/.test(verb))recordComponent(r,resolve(root),config,verb.slice('record-component-'.length));
  else if(verb==='fail-kit')r.fail('kit','UNCLASSIFIED_BUILD_FAILURE','UNKNOWN');
  else if(verb==='begin-qa'){verifyComponentReceipts(r,resolve(root),config);r.start('qa');}
  else if(verb==='fail-qa'){if(r.current('qa').status==='running')r.fail('qa','UNCLASSIFIED_NATIVE_FAILURE','UNKNOWN');else if(r.plan.nativeHotPostClose===true&&!r.state.terminal)r.abort();else throw Error('STAGE_NOT_RUNNING');}
  else if(verb==='fail-native-hot-assertion')failNativeHotAssertion(r,resolve(root));
  else if(verb==='wait-native-hot-review')await waitNativeHotReview(r,resolve(root),config);
  else if(verb==='apply-native-hot-review')await applyNativeHotReview(r,resolve(root),config);
  else if(verb==='apply-native-hot-correction')applyNativeHotCorrection(r,resolve(root));
  else if(verb==='begin-native-hot-resume')beginNativeHotResume(r,resolve(root),config);
  else if(verb==='record-native-job')recordNativeJob(r,resolve(root));
  else if(verb==='record-native-settlement')recordNativeSettlement(r,resolve(root));
  else if(verb==='complete-qa'){verifyNativeJob(r,resolve(root));verifyNativeSettlement(r,resolve(root));verifyNativeHotComplete(r,resolve(root));r.complete('qa');r.finish();}
  else if(verb==='verify-kit')r.verified('kit');
  else throw Error('ASSEMBLY_VERB');
  console.log(JSON.stringify({verb,sequence:r.state.sequence,terminal:r.state.terminal,kit:r.state.stages.kit?.status,qa:r.state.stages.qa?.status}));
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){try{await main();}catch(e){console.error('ASSEMBLY_RECOVERY_STOP '+e.message);process.exitCode=1;}}
