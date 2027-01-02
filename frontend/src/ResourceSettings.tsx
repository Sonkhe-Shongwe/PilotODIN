import {useEffect,useState} from 'react';
import {Gauge,RefreshCw,Save,ShieldCheck} from 'lucide-react';
import {get,put} from './api';

export type ResourceMode='adaptive'|'low_memory'|'performance';
type ResourceStatus={
 policy:{mode:ResourceMode;source:'default'|'saved'|'fallback';warning:string|null};
 memory:{status:'observed'|'unavailable';total_gib:number|null;available_gib:number|null;available_bytes:number|null;source:string;measured_at_utc:string;note:string};
 adaptive_admission_active?:boolean;
 low_memory_training_min_free_gib:number;low_memory_model_load_min_free_gib?:number;low_memory_local_inference_min_free_gib:number;
 adaptive_training_min_free_gib?:number;adaptive_model_load_min_free_gib?:number;adaptive_local_inference_min_free_gib?:number;
 loaded_inference_min_free_gib?:number;
};

const MODE_NAMES:Record<ResourceMode,string>={
 adaptive:'Adaptive',low_memory:'Low-memory',performance:'Performance',
};

function localAIHeadroom(status:ResourceStatus){
 const mode=status.policy.mode;
 const minimum=mode==='low_memory'?status.low_memory_local_inference_min_free_gib
  : mode==='adaptive'&&status.adaptive_admission_active?status.adaptive_local_inference_min_free_gib:undefined;
 if(minimum===undefined)return null;
 const {memory}=status;
 if(memory.status!=='observed'||memory.available_bytes===null)
  return `${MODE_NAMES[mode]} admission defers a new local AI start when available RAM can’t be measured.`;
 const available=memory.available_bytes/(1024**3);
 if(available>=minimum)
  return `Available RAM meets the ${MODE_NAMES[mode]} floor for a new local AI start. Peak memory can be higher.`;
 const missing=minimum-available;
 const shortfall=missing<0.001?'less than 0.001':missing.toFixed(3);
 return `A new local AI start needs ${shortfall} GiB more available RAM under the saved ${MODE_NAMES[mode]} policy. Local analytics remain available.`;
}

export function ResourceSettings(){
 const [status,setStatus]=useState<ResourceStatus|null>(null);
 const [draft,setDraft]=useState<ResourceMode>('adaptive');
 const [busy,setBusy]=useState<'load'|'refresh'|'save'|''>('load');
 const [error,setError]=useState('');
 const [notice,setNotice]=useState('');
 useEffect(()=>{
  let active=true;
  get<ResourceStatus>('/resource/status').then(result=>{
   if(!active)return;setStatus(result);setDraft(result.policy.mode);setBusy('');
  }).catch(e=>{if(active){setError((e as Error).message);setBusy('')}});
  return()=>{active=false};
 },[]);
 async function refresh(){
  if(busy)return;
  setBusy('refresh');setError('');setNotice('');
  try{
   const current=await get<ResourceStatus>('/resource/status');
   setStatus(current);
   // Preserve unsaved selection when refreshing the hardware reading.
  }catch(e){setError((e as Error).message)}
  finally{setBusy('')}
 }
 async function save(){
  if(busy||!status)return;
  setBusy('save');setError('');setNotice('');
  try{
   const current=await put<ResourceStatus>('/resource/policy',{mode:draft});
   setStatus(current);setDraft(current.policy.mode);
   setNotice(`Resource preference saved as ${MODE_NAMES[current.policy.mode]}.`);
  }catch(e){setError((e as Error).message)}
  finally{setBusy('')}
 }
 const memory=status?.memory;
 const observed=memory?.status==='observed'&&memory.total_gib!==null&&memory.total_gib>0&&memory.available_gib!==null
  ? {free:memory.available_gib,total:memory.total_gib}:null;
 const headroom=status&&!busy&&!error?localAIHeadroom(status):null;
 const screening=draft==='adaptive'&&status?.adaptive_admission_active===true||draft==='low_memory';
 const modeCopy=draft==='adaptive'
  ? status?.adaptive_admission_active===true
   ? 'Adaptive RAM admission is active for this session. It screens new training, model loads, and local AI starts.'
   : 'Adaptive adds RAM admission in desktop sessions and in development sessions with Adaptive admission enabled. It is inactive in this session.'
  : draft==='low_memory'
   ? 'Low-memory screens new training, model loads, and local AI starts. Changing the policy leaves work already running in place.'
   : 'Performance adds no policy-specific RAM screen. The shared heavy-work limit and each operation’s existing safeguards still apply.';
 const floors=status&&screening?(draft==='low_memory'?[
  ['New training',status.low_memory_training_min_free_gib],
  ['Model load',status.low_memory_model_load_min_free_gib],
  ['Cold local AI start',status.low_memory_local_inference_min_free_gib],
 ] as const:[
  ['New training',status.adaptive_training_min_free_gib],
  ['Model load',status.adaptive_model_load_min_free_gib],
  ['Cold local AI start',status.adaptive_local_inference_min_free_gib],
 ] as const):[];
 return <section className="panel ai-settings-panel" aria-labelledby="resource-settings-heading">
  <div className="panel-title"><Gauge size={19}/><h2 id="resource-settings-heading">Resource-Aware Mode</h2></div>
  <p className="body-muted">Review available system RAM and choose how PilotODIN screens new workloads on this device.</p>
  {error&&<div className="alert-error" role="alert">{error}</div>}
  {notice&&<div className="ai-notice" role="status"><ShieldCheck size={16}/>{notice}</div>}
  {status?.policy.warning&&<div className="alert-error" role="alert">{status.policy.warning} Select a mode and save to replace invalid settings.</div>}
  <div className="ai-settings-actions">
   <label>Resource policy
    <select className="input" aria-label="Resource policy" value={draft} disabled={!status||Boolean(busy)}
     onChange={e=>setDraft(e.target.value as ResourceMode)}>
     <option value="adaptive">Adaptive (recommended)</option>
     <option value="low_memory">Low-memory</option>
     <option value="performance">Performance</option>
    </select>
   </label>
   <button className="btn primary" type="button" disabled={!status||Boolean(busy)||status.policy.mode===draft}
    onClick={()=>void save()}><Save size={14}/> {busy==='save'?'Saving…':'Save resource preference'}</button>
  </div>
  {status&&<div className="po-resource-policy-note">
   <strong>Saved policy: {MODE_NAMES[status.policy.mode]}{status.policy.mode!==draft?' · Unsaved preview':''}</strong>
   <p>{modeCopy}</p>
   {floors.length>0&&<><dl className="po-resource-floors">{floors.map(([label,value])=>value===undefined?null:<div key={label}><dt>{label}</dt><dd>{value.toFixed(2)} GiB</dd></div>)}
    {status.loaded_inference_min_free_gib!==undefined&&<div><dt>Bundled worker already loaded</dt><dd>{status.loaded_inference_min_free_gib.toFixed(2)} GiB</dd></div>}
   </dl><p>Starting floors screen available RAM. Peak usage depends on the workload.</p></>}
  </div>}
  <div className="ai-settings-actions po-resource-observation">
   <div role="status" className="body-muted">
    {busy==='load'?'Measuring local memory…':observed
      ?<><strong>Available RAM: {observed.free.toFixed(3)} GiB</strong> of {observed.total.toFixed(2)} GiB physical RAM.</>
      :'RAM reading unavailable. No capacity is assumed.'}
    {observed&&<meter min={0} max={observed.total} value={observed.free} aria-label="Available system RAM" aria-valuetext={`${observed.free.toFixed(3)} GiB out of ${observed.total.toFixed(2)} GiB`}/>}
    {headroom&&<p>{headroom}</p>}
   </div>
   <button type="button" className="btn" disabled={Boolean(busy)} onClick={()=>void refresh()}>
    <RefreshCw size={14}/> {busy==='refresh'?'Refreshing…':'Refresh memory'}
   </button>
  </div>
  <p className="muted-caption">{memory?.note??'Status uses local read-only measurements.'} No processes are inspected or stopped.</p>
 </section>;
}
