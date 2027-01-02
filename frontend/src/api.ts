import {invoke} from '@tauri-apps/api/core';
import {verifyDatasetDownload} from './datasetExportDownload';
import type {DatasetExportRequest,VerifiedDatasetDownload} from './datasetExportDownload';
import type {ProjectCloudRoute} from './cloudConsentSession';

// Every API client must first select an explicit connection. Desktop uses a
// per-launch session; paired development uses its same-origin frontdoor.
export type DesktopConnection = {port:number;token:string;backend_driven_inference?:boolean};
let desktopEndpoint: DesktopConnection|null = null;
let developmentOrigin:string|null = null;
// Called only by the explicit Vite development bootstrap; never receives a secret.
export function configureDevelopmentAPI(origin:string) {
  if(!['http://127.0.0.1:5173','http://127.0.0.1:5174','http://127.0.0.1:5176','http://127.0.0.1:5177','http://127.0.0.1:5178'].includes(origin) || desktopEndpoint || (developmentOrigin!==null&&developmentOrigin!==origin)) {
    throw new Error('Invalid Live Dev API configuration');
  }
  developmentOrigin=origin;
}
// Only the explicit DEV-only intercepted Playwright bootstrap calls this.
// It has no backend destination or private capability.
export function configureInterceptedFixtureAPI(origin:string) {
  if(origin!=='http://127.0.0.1:5187'||desktopEndpoint||(developmentOrigin!==null&&developmentOrigin!==origin)){
    throw new Error('Invalid intercepted browser fixture configuration');
  }
  developmentOrigin=origin;
}
export function configureDesktopAPI(connection:DesktopConnection) {
  if (!connection || !Number.isInteger(connection.port) || connection.port < 1024 || connection.port > 65535 ||
      typeof connection.token!=='string' || !/^[0-9a-f]{64}$/.test(connection.token)) {
    throw new Error('Invalid desktop API connection details');
  }
  if (connection.backend_driven_inference !== undefined && typeof connection.backend_driven_inference !== "boolean") {
    throw new Error("Invalid desktop inference routing mode");
  }
  if(developmentOrigin)throw new Error('Mixed API configuration');
  desktopEndpoint = {...connection};
}
// Only the existing DEV-only intercepted fixture bootstrap can configure this
// origin. Vite refuses every un-intercepted API call there; no real backend.
export function usesInterceptedFixtureAPI():boolean{
 return developmentOrigin==='http://127.0.0.1:5187'&&desktopEndpoint===null;
}
// Other dev origins can also be QA/hosted relays. Do not infer product
// cloud eligibility from those origins. The intercepted fixture has no backend.
export function usesProjectCloudAPI():boolean {
 return desktopEndpoint!==null||usesInterceptedFixtureAPI();
}
export function usesOwnedInference():boolean {return desktopEndpoint?.backend_driven_inference===true;}
export function apiBase():string {
  if(developmentOrigin)return `${developmentOrigin}/api`;
  if(desktopEndpoint)return `http://127.0.0.1:${desktopEndpoint.port}/api`;
  throw new Error('PilotODIN API connection has not been configured.');
}
function authHeaders(): Record<string,string> {
  if(desktopEndpoint)return {'X-PilotODIN-Session':desktopEndpoint.token};
  if(developmentOrigin)return {'X-PilotODIN-Dev-Request':'1'};
  throw new Error('PilotODIN API connection has not been configured.');
}
export type Col = {name:string;kind:'numeric'|'categorical';missing:number;missing_pct:number;unique:number;identifier_risk:boolean;leakage_risk:boolean;sample_values:(string|number|null)[]};
export type Profile = {filename:string;rows:number;columns_count:number;missing_cells:number;duplicate_rows:number;columns:Col[];preview:Record<string,unknown>[];target_candidates:string[];warnings:string[];summary:string;summary_source:string;guidance:string[]};
export type FeatureAudit = {column:string;kind:'numeric'|'categorical';missing:number;missing_pct:number;distinct:number;risk:'high'|'review'|'low';reasons:string[];treatment:string;default_included:boolean;category_examples?:string[]};
export type Prep = {quality_version:number;task:'classification'|'regression';target:string;resource_plan?:{labelled_rows:number;source_features:number;estimated_encoded_columns:number;estimated_dense_training_mb:number;row_limit:number;selected_model_row_limit:number;selected_model_guard:string;model_family_row_limits:Record<string,number>;estimated_dense_mb_limit:number;within_local_budget:boolean;note:string};resource_plan_scope?:string;available_features:string[];recommend_exclude:{column:string;reason:string;requires_review:boolean}[];feature_audit:FeatureAudit[];high_risk_features:string[];missing_targets:number;transformations:string[];warnings:string[]};
export type ModelReport = {key:string;name:string;cv_metric?:number;cv_std?:number;status:'ready'|'failed';error?:string};
export type Field = {name:string;kind:'number'|'select'|'text';min?:number;max?:number;options?:string[];required:boolean;domain?:{min?:number;max?:number;integer?:boolean}|null};
export type Results = {task:string;target:string;features:string[];excluded_features:string[];labelled_rows:number;train_rows:number;test_rows:number;folds:number;primary_metric:string;baseline_cv:number;models:ModelReport[];input_schema:Field[];warning:string;beats_baseline?:boolean;split_strategy?:string;split_column?:string|null;numeric_imputation?:'median'|'mean';categorical_imputation?:'most_frequent'|'constant'};
export type ExperimentProgressEvent = {stage:string;label:string;detail:string;at:string};
export type ExperimentProgress = {stage:string;label:string;detail:string;updated_at:string|null;history:ExperimentProgressEvent[];history_available:boolean};
export type Experiment = {id:string;project_id:string;status:string;config:{target:string;task:string;excluded:string[];models:string[];quality_version?:number;split_strategy?:string;split_column?:string|null;numeric_imputation?:'median'|'mean';categorical_imputation?:'most_frequent'|'constant';max_duration_seconds?:number|null};results:Results|null;error:string|null;selected_model:string|null;final_results:Record<string,unknown>|null;is_stale?:boolean;dataset_version?:number;current_version?:number;progress?:ExperimentProgress;control?:{cancel_requested:boolean;deadline_at:string|null;interruption_is_cooperative:boolean}};
export type Project = {id:string;name:string;filename:string;profile:Profile;experiments:{id:string;status:string;selected_model:string|null;created_at:string}[]};

async function check(res:Response){
  if(!res.ok){let detail = `Request failed (${res.status})`;try{const o=await res.json();const d=o?.detail;detail=typeof d==='string'?d:(d&&typeof d==='object'&&!Array.isArray(d)&&typeof d.message==='string'?d.message:JSON.stringify(d))}catch{}throw new Error(detail)}
  return res.json();
}
// Resolve only relative product API paths; do not allow URL normalization to
// escape the admitted /api/ boundary or an invalid path to start native work.
function localTarget(path:string):URL {
 const base=apiBase();
 if(typeof path!=='string'||!path.startsWith('/')||path.startsWith('//')||
    /[\x00-\x1f\x7f\\#]/.test(path))throw new Error('Invalid local API destination');
 const pathname=path.split('?')[0];
 if(/(?:^|\/)(?:\.|%2e){1,2}(?:\/|$)/i.test(pathname)||
    /%2f|%5c/i.test(pathname))throw new Error('Invalid local API destination');
 const target=new URL(base+path);
 if(target.origin!==new URL(base).origin||!target.pathname.startsWith('/api/')||
    target.pathname==='/api/'||target.username||target.password||target.hash)
    throw new Error('Invalid local API destination');
 return target;
}
async function fetchLocal(path:string,options:RequestInit):Promise<Response>{
 const target=localTarget(path);
 let response:Response;
 try {
  // Do not forward session headers or request bodies to a redirect destination.
  response=await fetch(target.href,{...options,redirect:'error'});
 } catch(error){
  if(error instanceof Error&&error.name==='AbortError')throw error;
  throw new Error("Could not connect to PilotODIN's local analytics service at "+target.origin+
    ". Check that the PilotODIN Backend window is running, then try again.");
 }
 // Defend in depth for intercepted or unexpected transport implementations.
 if(response.redirected||(response.status>=300&&response.status<400)){
  try{await response.body?.cancel()}catch{}
  throw new Error('Local API redirect refused');
 }
 return response;
}
// Passive health checks must not allocate 1.5+ GB for a model on an 8 GB machine.
// Only actions explicitly requesting AI reasoning can start the bundled worker.
export function shouldLaunchBundledAI(path:string, method:'GET'|'POST', body?:unknown):boolean {
  // Never start inference for passive probes or explicitly cloud-routed requests.
  if(method!=='POST')return false;
  if(/^\/investigations\/[^/]+\/autonomy\/(start|resume)$/.test(path))return true;
  if(/^\/operations\/autonomy_run\/[^/]+\/resume$/.test(path))return true;
  if(!(/^\/projects\/[^/]+\/ai\/insight$/.test(path)))return false;
  if(body&&typeof body==='object'&&!Array.isArray(body)){
    const provider=(body as {selected_provider?:unknown}).selected_provider;
    if(provider==='gemini'||provider==='groq'||provider==='openrouter'||provider==='local')return false;
  }
  return true;
}
// A desktop launch error must not disappear when the analytical fallback works.
// Only return fixed diagnostic categories, never Tauri exception text or paths.
function bundledStartIssue(error:unknown):string {
 const detail=String(error).toLowerCase();
 if(detail.includes('integrity')||detail.includes('checksum'))return 'model_integrity_failed';
 if(detail.includes('manifest')||detail.includes('model missing'))return 'model_assets_missing';
 if(detail.includes('inference executable')||detail.includes('sidecar'))return 'inference_runtime_missing';
 if(detail.includes('start analytics'))return 'analytics_not_started';
 return 'worker_launch_failed';
}
async function requestLocalAI(path:string,method:'GET'|'POST',body?:unknown):Promise<string|null>{
 if(!desktopEndpoint || desktopEndpoint.backend_driven_inference === true || !shouldLaunchBundledAI(path,method,body))return null;
 // Owned mode posts first. Only the backend may request a native grant
 // after DATA preparation; no preflight/launch IPC or implicit retry here.
 // The Rust command can start a memory-hungry model BEFORE Python receives
 // the AI request. Check offline AI settings and memory admission first.
 let startupQuery = '&investigation_autonomy=true';
 if(path.endsWith('/ai/insight')){
  const insight = body as {context?:unknown;selected_provider?:unknown}|null|undefined;
  const settings = new URLSearchParams({insight_context:typeof insight?.context==='string'?insight.context:'assistant'});
  if(typeof insight?.selected_provider==='string')settings.set('selected_provider',insight.selected_provider);
  startupQuery = `&${settings}`;
 }
 try {
  const preflight=await check(await fetchLocal('/resource/preflight?operation=local_inference'+startupQuery,
   {headers:authHeaders()})) as {decision:string};
  if(preflight.decision==='skip')return null;
  if(preflight.decision!=='allow')return 'resource_limited';
 } catch {return 'resource_preflight_unavailable';}
 try {await invoke('launch_bundled_ai');return null;}
 catch (error) {return bundledStartIssue(error);}
}
export async function get<T>(path:string, options?:{signal?:AbortSignal}):Promise<T>{return check(await fetchLocal(path,{headers:authHeaders(),signal:options?.signal}));}
export async function post<T>(path:string, body:unknown):Promise<T>{
 localTarget(path);
 const startupIssue=await requestLocalAI(path,'POST',body);
 const result=await check(await fetchLocal(path,{method:'POST',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify(body)}));
 // Preserve deterministic answers, but attach the verified desktop startup
 // failure so the UI does not describe a fallback as successful offline AI.
 if(startupIssue&&result&&typeof result==='object'&&result.fallback===true){
  return {...result,local_startup_issue:startupIssue} as T;
 }
 return result as T;
}
type ConfirmedProjectCloudBody=ProjectCloudRoute&{context:string;question:string;target?:string|null;
 experiment_id?:string|null;deep?:boolean;prediction?:null};
// Dedicated local request boundary for confirmed cloud intent. Do not await
// a model preflight or launch IPC before starting this exact authenticated POST.
// Server consent and dataset-version fences still apply.
export async function postConfirmedProjectCloud<T>(projectId:string,body:ConfirmedProjectCloudBody,current:()=>boolean):Promise<T>{
 const allowed=['context','question','target','experiment_id','deep','prediction','selected_provider',
  'cloud_intent','cloud_consent_witness','expected_dataset_version'];
 if(!usesProjectCloudAPI()||typeof projectId!=='string'||!/^[a-zA-Z0-9_-]{1,128}$/.test(projectId)||
    !body||typeof body!=='object'||Array.isArray(body)||Object.keys(body).some(key=>!allowed.includes(key))||
    (body.selected_provider!=='gemini'&&body.selected_provider!=='groq')||body.cloud_intent!==true||
    typeof body.cloud_consent_witness!=='string'||body.cloud_consent_witness.length>80||
    !/^[0-9a-f]{32}:[0-9]+$/.test(body.cloud_consent_witness)||
    !Number.isSafeInteger(body.expected_dataset_version)||body.expected_dataset_version<0||
    typeof body.context!=='string'||!body.context||typeof body.question!=='string'||body.question.length>900||
    (body.prediction!==undefined&&body.prediction!==null)||
    (body.target!==undefined&&body.target!==null&&typeof body.target!=='string')||
    (body.experiment_id!==undefined&&body.experiment_id!==null&&typeof body.experiment_id!=='string')||
    (body.deep!==undefined&&typeof body.deep!=='boolean'))
   throw new Error('Invalid confirmed project cloud request');
 const path='/projects/'+projectId+'/ai/insight';
 const options={method:'POST',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify(body)};
 if(!current())throw new Error('Cloud request is no longer current');
 return check(await fetchLocal(path,options));
}
export async function put<T>(path:string, body:unknown):Promise<T>{return check(await fetchLocal(path,{method:'PUT',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify(body)}));}
export async function upload(file:File):Promise<{id:string;name:string;profile:Profile}>{
 const form=new FormData();form.append('file',file);
 return check(await fetchLocal('/projects',{method:'POST',headers:authHeaders(),body:form}));
}

/** Read-only download: authentication never appears in the URL. */
export async function downloadCleanedData(path:string,body:DatasetExportRequest):Promise<VerifiedDatasetDownload> {
 const project=/^\/projects\/([a-f0-9]{32})\/quality\/export$/.exec(path)?.[1];
 if(!project)throw new Error('Dataset export must identify an exact project.');
 const response=await fetchLocal(path,{method:'POST',headers:{...authHeaders(),'Content-Type':'application/json'},body:JSON.stringify(body)});
 if(!response.ok){await check(response);throw new Error('Dataset export failed')}
 return verifyDatasetDownload(response,body,project);
}
/** Authenticated binary download. Never put desktop session credentials in URLs. */
export async function downloadReportFile(path:string):Promise<{blob:Blob;filename:string}> {
 // A report export filename is a cross-layer integrity contract, never a cosmetic fallback.
 const identity=path.match(/^\/reports\/([a-f0-9]{32})\/export\/(html|pdf)\?revision=([1-9][0-9]*)$/i);
 if(!identity)throw new Error('Report export URL must identify an exact saved report and revision.');
 const [,reportId,format,revision]=identity;
 const expectedFilename=`pilotodin_report_${reportId.slice(0,12).toLowerCase()}_rev${revision}.${format.toLowerCase()}`;
 const response=await fetchLocal(path,{method:'GET',headers:authHeaders()});
 if(!response.ok){await check(response);throw new Error('Report export failed')}
 // Cross-origin WebView2 cannot read this non-safelisted header unless FastAPI
 // explicitly provides Access-Control-Expose-Headers: Content-Disposition.
 const contentDisposition=response.headers.get('content-disposition');
 if(!contentDisposition)throw new Error('Report filename header is unavailable to the desktop webview. Check CORS exposed headers; Save As was not opened.');
 const filename=contentDisposition.match(/filename="?([^";]+)"?/i)?.[1];
 if(filename!==expectedFilename)throw new Error('Report export filename does not match the saved report revision. Save As was not opened.');
 const contentType=response.headers.get('content-type')??'';
 const validMime=format==='pdf'?/^application\/pdf(?:;|$)/i.test(contentType):/^text\/html(?:;|$)/i.test(contentType);
 if(!validMime)throw new Error('Report export returned an unexpected file type. No Save As dialog was opened.');
 const blob=await response.blob();
 const signature=await blob.slice(0,24).text();
 const validSignature=format==='pdf'?signature.startsWith('%PDF-'):signature.toLowerCase().startsWith('<!doctype html>');
 if(!validSignature)throw new Error('Report export is incomplete or invalid. No Save As dialog was opened.');
 return {blob,filename:expectedFilename};
}


/** Native Tauri-only Save As. Browser downloads remain a separate path. */
export type NativeReportSaveStatus = {status:'saved'|'cancelled';filename:string|null};
let nativeSaveActive=false;
export async function saveReportNative(blob:Blob, filename:string, format:'html'|'pdf'):Promise<NativeReportSaveStatus> {
 if(nativeSaveActive)throw new Error('Another native Save As is active.');
 nativeSaveActive=true;
 try {
 if(!('__TAURI_INTERNALS__' in window))throw new Error('Native Save As is only available inside the PilotODIN desktop application.');
 if(!filename.toLowerCase().endsWith('.'+format))throw new Error('Report filename does not match its file type.');
 const maxBytes=12*1024*1024;
 if(blob.size<=0||blob.size>maxBytes)throw new Error('Report is empty or exceeds the native Save As limit.');
 const bytes=await blob.arrayBuffer();
 const result=await invoke<NativeReportSaveStatus>('save_report_as',bytes,{
  headers:{'x-pilotodin-report-format':format,'x-pilotodin-report-filename':encodeURIComponent(filename)},
 });
 if(result.status!=='saved'&&result.status!=='cancelled')throw new Error('Unexpected result from native Save As.');
 return result;
 } finally {nativeSaveActive=false;}
}


/** Verified binary IPC only. The host chooses the destination through Save As. */
export async function saveDatasetNative(download:VerifiedDatasetDownload,isCurrent:()=>boolean):Promise<NativeReportSaveStatus>{
 if(nativeSaveActive)throw new Error('Another native Save As is active.');
 nativeSaveActive=true;
 try {
 if(!('__TAURI_INTERNALS__' in window)||!download.receipt)
   throw new Error('Native dataset receipt unavailable. No Save As dialog was opened.');
 if(!isCurrent())throw new Error('Dataset export is no longer current.');
 if(download.blob.size!==download.expectedBytes||download.blob.size<1||download.blob.size>75*1024*1024)
   throw new Error('Dataset bytes do not match the verified receipt.');
 const bytes=await download.blob.arrayBuffer();
 if(!isCurrent())throw new Error('Dataset export is no longer current.');
 if(bytes.byteLength!==download.expectedBytes)throw new Error('Dataset bytes changed.');
 const result=await invoke<NativeReportSaveStatus>('save_dataset_as',bytes,{headers:{
   'x-pilotodin-export-project':download.receipt.project,
   'x-pilotodin-export-operation':download.receipt.operation,
   'x-pilotodin-export-mac':download.receipt.mac,
   'x-pilotodin-dataset-format':download.format,
   'x-pilotodin-dataset-filename':download.filename,
   'x-pilotodin-dataset-version':String(download.version),
   'x-pilotodin-export-size':String(download.expectedBytes),
   'x-pilotodin-export-sha256':download.sha256,
   'x-pilotodin-exported-rows':String(download.rows)
 }});
 if(result.status==='cancelled'&&result.filename===null)return result;
 if(result.status==='saved'&&typeof result.filename==='string'&&result.filename.length>0)return result;
 throw new Error('Unexpected native dataset Save As result.');
 } finally {nativeSaveActive=false;}
}

export type OperationKind = 'ml_training' | 'autonomy_run' | 'master_analyst' | 'master_scientist';
export type OperationStatus =
  | 'queued'
  | 'running'
  | 'waiting_for_resources'
  | 'waiting_for_approval'
  | 'cancel_requested'
  | 'completed'
  | 'failed'
  | 'cancelled'
  | 'interrupted'
  | 'timed_out'
  | 'unsupported'
  | 'stale';

export type OperationEvent = {
  stage: string | null;
  label: string | null;
  detail: string | null;
  at: string | null;
};

export type HeavyLaneSnapshot = {
  busy: boolean;
  draining?: boolean;
  phase?: 'reserved' | 'running' | 'draining' | null;
  active_operation: {
    operation_id: string;
    kind: OperationKind | 'local_inference';
    id: string;
    run_id?: string;
    project_id: string | null;
    status: string;
  } | null;
  ml_training_active: boolean;
  autonomy_active: boolean;
  local_inference_active?: boolean;
  master_active?: boolean;
  waiting_count: number;
};

export type OperationRecord = {
  operation_id: string;
  id: string;
  run_id: string;
  kind: OperationKind;
  title: string;
  project_id: string;
  project_name: string;
  dataset_version: number;
  current_version: number | null;
  is_stale: boolean;
  status: OperationStatus;
  raw_status: string;
  stage: string;
  stage_label: string;
  detail: string;
  created_at: string | null;
  updated_at: string | null;
  elapsed_seconds: number | null;
  step_count: number;
  max_steps: number | null;
  events: OperationEvent[];
  can_cancel: boolean;
  can_resume: boolean;
  is_terminal: boolean;
  error: string | null;
  control: {
    cancel_requested: boolean;
    deadline_at: string | null;
    interruption_is_cooperative: boolean;
    settled?: boolean;
  } | null;
};

export type OperationsListResponse = {
  operations: OperationRecord[];
  total: number;
  active_count: number;
  running_count?: number;
  counts_by_status: Record<string, number>;
  resource: {
    policy: { mode: 'adaptive' | 'low_memory' | 'performance'; source: string; warning: string | null };
    memory: {
      status: 'observed' | 'unavailable';
      total_gib: number | null;
      available_gib: number | null;
      available_bytes: number | null;
      source: string;
      measured_at_utc: string;
      note: string;
    };
    active_heavy_operation: {
      operation_id: string;
      kind: OperationKind;
      id: string;
      project_id: string;
      status: string;
      title: string;
    } | null;
    heavy_lane?: HeavyLaneSnapshot;
  };
};

export type OperationActionResponse = {
  operation_id: string;
  kind: OperationKind;
  id: string;
  status: string | null;
  settled?: boolean;
  message?: string;
  operation: OperationRecord | null;
};

export const OPERATIONS_CHANGED_EVENT = 'pilotodin:operations-changed';

export function notifyOperationsChanged(): void {
  if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    window.dispatchEvent(new CustomEvent(OPERATIONS_CHANGED_EVENT));
  }
}

export function listOperations(
  params?: { project_id?: string; status?: OperationStatus; kind?: OperationKind; limit?: number },
  options?: { signal?: AbortSignal },
): Promise<OperationsListResponse> {
  const qs = new URLSearchParams();
  if (params?.project_id) qs.set('project_id', params.project_id);
  if (params?.status) qs.set('status', params.status);
  if (params?.kind) qs.set('kind', params.kind);
  if (typeof params?.limit === 'number') qs.set('limit', String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return get<OperationsListResponse>(`/operations${suffix}`, options);
}

export function getOperation(kind: OperationKind, id: string): Promise<OperationRecord> {
  return get<OperationRecord>(`/operations/${kind}/${encodeURIComponent(id)}`);
}

export function cancelOperation(kind: OperationKind, id: string): Promise<OperationActionResponse> {
  return post<OperationActionResponse>(`/operations/${kind}/${encodeURIComponent(id)}/cancel`, {});
}

export function resumeOperation(kind: OperationKind, id: string): Promise<OperationActionResponse> {
  return post<OperationActionResponse>(`/operations/${kind}/${encodeURIComponent(id)}/resume`, {});
}

export type MasterMode = 'master_analyst' | 'master_scientist';

export type MasterStep = {
  id: string;
  ordinal: number;
  step_key: string;
  title: string;
  status: string;
  summary: Record<string, unknown>;
  artifact_id: string | null;
  dataset_version: number;
  created_at: string;
};

export type MasterGateCleaning = {
  gate_type: 'cleaning_approval';
  dataset_version: number;
  policy: string;
  safe_fixes: {
    count: number;
    changed_cells: number;
    examples: { row_number: number; column: string; before: unknown; after: unknown }[];
    columns: string[];
  } | null;
  safe_issues: { id: string; kind: string; column: string | null; title: string; affected_rows: number; explanation: string }[];
  material_issues: {
    id: string;
    kind: string;
    column: string | null;
    title: string;
    affected_rows: number;
    explanation: string;
    can_approve_proposal: boolean;
    can_impute_median: boolean;
    proposal: Record<string, unknown> | null;
  }[];
  already_applied: Record<string, unknown>[];
  options: string[];
};

export type MasterTargetCandidate = {
  column: string;
  task_hypothesis: string | null;
  question?: string;
  business_relevance?: string;
  evidence?: string[];
  review_warnings?: string[];
  blockers?: string[];
};

export type MasterGateTargetSelection = {
  gate_type: 'target_selection';
  dataset_version: number;
  automatic_target_selection: false;
  abstained: boolean;
  abstention_reason: string | null;
  suggestions: MasterTargetCandidate[];
  other_reviewable: MasterTargetCandidate[];
  blocked_examples: MasterTargetCandidate[];
  all_columns: string[];
  options: string[];
};

export type MasterGatePreflight = {
  gate_type: 'preflight_plan';
  dataset_version: number;
  policy: string;
  target: string;
  task: 'classification' | 'regression';
  split_ambiguity: {
    ambiguous: boolean;
    temporal_columns: string[];
    group_columns: string[];
  };
  suggested_split_strategy: string;
  suggested_split_column: string | null;
  auto_excluded: { column: string; reason: string }[];
  active_features: string[];
  requested_high_risk: string[];
  candidate_models: string[];
  options: string[];
};

export type MasterGateModelSelection = {
  gate_type: 'model_selection';
  dataset_version: number;
  policy: string;
  experiment_id: string;
  task: 'classification' | 'regression';
  metric_label: string;
  baseline_cv: number | null;
  recommended_model: string | null;
  beats_dev_baseline: boolean;
  models: { key: string; label: string; status: string; cv_metric: number | null; error?: string | null }[];
  holdout_evaluated: boolean;
  warning: string | null;
  options: string[];
};

export type MasterGate =
  | MasterGateCleaning
  | MasterGateTargetSelection
  | MasterGatePreflight
  | MasterGateModelSelection;

export type MasterRun = {
  id: string;
  project_id: string;
  mode: MasterMode;
  dataset_version: number;
  current_version: number | null;
  is_stale: boolean;
  worker_alive: boolean;
  draining: boolean;
  status: OperationStatus;
  stage_label: string;
  objective: string | null;
  policy: Record<string, unknown>;
  pending_gate: MasterGate | null;
  result: Record<string, unknown> | null;
  report_id: string | null;
  experiment_id: string | null;
  last_error: string | null;
  stop_reason: string | null;
  cancel_requested: boolean;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  steps: MasterStep[];
};

export function listMasterRuns(projectId: string, limit = 25): Promise<{ runs: MasterRun[] }> {
  return get<{ runs: MasterRun[] }>(`/projects/${encodeURIComponent(projectId)}/master/runs?limit=${limit}`);
}

export function startMasterRun(
  projectId: string,
  body: { mode: MasterMode; objective?: string; auto_apply_safe_whitespace?: boolean },
): Promise<MasterRun> {
  return post<MasterRun>(`/projects/${encodeURIComponent(projectId)}/master/start`, body);
}

export function getMasterRun(runId: string): Promise<MasterRun> {
  return get<MasterRun>(`/master/runs/${encodeURIComponent(runId)}`);
}

export function respondMasterGate(runId: string, body: Record<string, unknown>): Promise<MasterRun> {
  return post<MasterRun>(`/master/runs/${encodeURIComponent(runId)}/respond`, body);
}

export function resumeMasterRun(runId: string): Promise<MasterRun> {
  return post<MasterRun>(`/master/runs/${encodeURIComponent(runId)}/resume`, {});
}

export function cancelMasterRun(runId: string): Promise<{ status: string; settled: boolean; message: string; run: MasterRun }> {
  return post<{ status: string; settled: boolean; message: string; run: MasterRun }>(
    `/master/runs/${encodeURIComponent(runId)}/cancel`,
    {},
  );
}

export type MasterGateExplanation = {
  run_id: string;
  gate_type: string;
  dataset_version: number;
  explanation: string;
  source: string;
  tier: number;
  verified: boolean;
  cache_hit: boolean;
  verification_rejected_llm: boolean;
  evidence_sha256: string;
};

export function explainMasterGate(runId: string): Promise<MasterGateExplanation> {
  return post<MasterGateExplanation>(
    `/master/runs/${encodeURIComponent(runId)}/explain-gate`,
    {},
  );
}
