import {useCallback, useEffect, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {AlertCircle, ArrowLeft, ArrowRight, CheckCircle2, ClipboardCheck, History, LoaderCircle, RefreshCw, RotateCcw, ShieldCheck, Sparkles, Download, FileSpreadsheet, X} from 'lucide-react';
import {downloadCleanedData,get,post,saveDatasetNative} from './api';
import {isDesktop} from './desktopBootstrap';
import {resolveQualityFocus} from './qualityHandoff';
import {canReviewCorrection,actionDescription,medianTreatmentHint} from './qualityActionGuide';
import {qualityPreviewLabel} from './qualityPreviewLabel';
import {createQualityReadGuard} from './qualityReadGuard';
import {handleQualityApprovalKeyDown} from './qualityApprovalFocus';
import type {QualityFocus} from './qualityHandoff';
import './quality-investigation.css';

export type QualityIssue={id:string;kind:string;column:string|null;affected_rows:number;title:string;explanation:string;severity:'automatic'|'review'|'information';automatic:boolean;proposal:null|{kind:string;column:string;from?:string;to?:string};evidence:Record<string,unknown>;decision:string};
type Quality={project_id:string;version:number;rows:number;columns:number;summary:{issues:number;automatic_available:number;review_required:number;information:number;applied_actions:number};issues:QualityIssue[]};
type Preview={version:number;total_matching_rows:number;offset:number;limit:number;rows:{row_number:number;original:Record<string,unknown>;working:Record<string,unknown>;proposed:Record<string,unknown>|null}[]};
type QualityProposal={proposal_id:string;proposal_hash:string;operation:string;expected_version:number;changed_cells:number;
 steps:{issue_id?:string;action_id?:string;target_version?:number;proposal?:{kind:string;column:string;from?:string;to?:string;value?:number};affected_rows?:number}[];
 preview:{row_number:number;column:string;before:unknown;after:unknown}[];expires_at:string;warning:string};
type QualityInvestigation={
 project_id:string;version:number;issue_id:string;kind:string;column:string;stored_dtype:string;
 dataset_rows:number;affected_rows:number;affected_row_numbers:number[];shown_row_numbers:number;
 statistical_method:string;statistics:Record<string,unknown>;warning:string;
 recommended_action:string;suggested_reviews:string[];
};
type HistoryData={current_version:number;versions:{version:number;event:string;created_at:string;details:Record<string,unknown>}[];actions:{id:string;kind:string;column:string;affected_rows:number;active:boolean;source:string}[]};

const val=(v:unknown)=>v===null||v===undefined?'—':String(v);
const badge=(s:string)=>s==='automatic'?'Safe correction':s==='information'?'Information':'Needs review';

export function QualityWorkspace({projectId,onChanged,initialFocus}:{projectId:string;onChanged:()=>void;initialFocus?:QualityFocus|null}){
  const [quality,setQuality]=useState<Quality|null>(null);
  const findingsRef=useRef<HTMLDivElement|null>(null);
  const exportRef=useRef<HTMLElement|null>(null);
  const selectedFindingRef=useRef<HTMLDivElement|null>(null);
  const consumedFocus=useRef<QualityFocus|null>(null);
  const [handoffNote,setHandoffNote]=useState('');
  const inspectorRef=useRef<HTMLDivElement|null>(null);
  const [investigation,setInvestigation]=useState<QualityInvestigation|null>(null);
  const [investigating,setInvestigating]=useState(false);
  const investigationRequest=useRef(0);
  const [history,setHistory]=useState<HistoryData|null>(null);
  const [preview,setPreview]=useState<Preview|null>(null);
  const [selected,setSelected]=useState<string>('');
  const [offset,setOffset]=useState(0);
  const [filter,setFilter]=useState<'all'|'corrections'|'pending'|'history'>('all');
  const [view,setView]=useState<'working'|'original'|'proposed'>('working');
  const [pendingApproval,setPendingApproval]=useState<{proposal:QualityProposal;message:string}|null>(null);
  const [exportVersion,setExportVersion]=useState(0);
  const [exportFormat,setExportFormat]=useState<'csv'|'xlsx'>('csv');
  const [exportColumns,setExportColumns]=useState<string[]>([]);
  const [exportFilterColumn,setExportFilterColumn]=useState('');
  const [exportFilterValue,setExportFilterValue]=useState('');
  const [exporting,setExporting]=useState(false);
  const exportRequest=useRef(0);
  const exportProject=useRef(projectId);
  exportProject.current=projectId;
  useEffect(()=>{setExporting(false);return()=>{exportRequest.current++}},[projectId]);
  const [busy,setBusy]=useState(false);
  const approvalDialogRef=useRef<HTMLElement|null>(null);
  // Capture the initiating button before setBusy disables it. Browsers may
  // move focus to <body> when a focused button becomes disabled.
  const approvalOpenerRef=useRef<HTMLElement|null>(null);
  const approvalBusy=useRef(false);
  approvalBusy.current=busy;
  const approvalId=pendingApproval?.proposal.proposal_id;
  useEffect(()=>{
    if(!approvalId)return;
    const dialog=approvalDialogRef.current;
    if(!dialog)return;
    const opener=approvalOpenerRef.current
      ?? (document.activeElement instanceof HTMLElement?document.activeElement:null);
    const cancel=dialog.querySelector<HTMLButtonElement>('[aria-label="Cancel approval"]');
    (cancel?.disabled?dialog:(cancel??dialog)).focus();
    const onApprovalKeyDown=(event:KeyboardEvent)=>{
      handleQualityApprovalKeyDown(event,dialog,document.activeElement,approvalBusy.current,()=>setPendingApproval(null));
    };
    document.addEventListener('keydown',onApprovalKeyDown,true);
    return()=>{
      document.removeEventListener('keydown',onApprovalKeyDown,true);
      if(opener?.isConnected&&!opener.matches(':disabled'))opener.focus();
      else findingsRef.current?.focus();
      approvalOpenerRef.current=null;
    };
  },[approvalId]);
  const [error,setError]=useState('');
  // Re-run only GET reads when the local Quality backend has restarted.
  const [retryReads,setRetryReads]=useState(0);
  const readGuard=useRef(createQualityReadGuard());
  useEffect(()=>()=>readGuard.current.invalidateAll(),[]);
  const [notice,setNotice]=useState('');
  const [diagnostics,setDiagnostics]=useState<{column:string;missing_rows:number;missing_pct:number;row_numbers:number[];
     numeric_comparisons:{column:string;missing_group_median:number;other_group_median:number}[];
     categorical_comparisons:{column:string;groups:{label:string;missing_count:number;total_count:number}[]}[];
     suggested_treatments:{id:string;label:string;value?:number;tradeoff:string}[];caution:string}|null>(null);
  const [diagnosing,setDiagnosing]=useState(false);
  const missingnessRequest=useRef(0);
  const load=useCallback(async()=>{
    const ticket=readGuard.current.beginSnapshot();
    const [q,h]=await Promise.all([get<Quality>(`/projects/${projectId}/quality`),get<HistoryData>(`/projects/${projectId}/quality/history`)]);
    // A previous initial load, manual refresh or mutation read must not
    // overwrite a newer snapshot. Snapshot and history must agree on version.
    if(!readGuard.current.isLatestSnapshot(ticket))return q;
    if(q.project_id!==projectId||!Number.isSafeInteger(q.version)||q.version<0
      ||h.current_version!==q.version)
      throw new Error('Quality snapshot changed while loading. Retry loading Quality.');
    if(!readGuard.current.acceptSnapshot(ticket,q.version))return q;
    setQuality(q);setHistory(h);
    setPreview(current=>current?.version===q.version?current:null);
    setExportVersion(v=>h.versions.some(x=>x.version===v)?v:q.version);return q;
  },[projectId]);
  useEffect(()=>{let live=true;
    // A newer direct load can supersede this effect while the pane stays mounted.
    // Ignore the old GET's error when its snapshot generation is no longer latest.
    const pending=load();
    const ticket=readGuard.current.currentSnapshotTicket();
    pending.catch(e=>{
      if(live&&readGuard.current.isLatestSnapshot(ticket))setError((e as Error).message);
    });
    return()=>{live=false};
  },[load,retryReads]);
  useEffect(()=>{let live=true;
    const ticket=readGuard.current.beginPreview();
    const expectedVersion=quality?.version;
    const query=`/projects/${projectId}/quality/preview?offset=${offset}&limit=12${quality?`&expected_version=${quality.version}`:''}${selected?`&issue_id=${encodeURIComponent(selected)}`:''}`;
    // Never display an earlier page or version while this query is pending.
    setPreview(null);
    get<Preview>(query).then(p=>{
      if(!live||!readGuard.current.isLatestPreview(ticket))return;
      if(expectedVersion!==undefined&&p.version!==expectedVersion){
        setError('Quality preview version changed. Retry loading Quality.');return;
      }
      setPreview(p);
    }).catch(e=>{
      if(live&&readGuard.current.isLatestPreview(ticket)){setPreview(null);setError(e.message)}
    });
    return()=>{live=false};
  },[projectId,selected,offset,quality?.version,retryReads]);
  useEffect(()=>{
    if(!quality||!initialFocus||consumedFocus.current===initialFocus)return;
    consumedFocus.current=initialFocus;
    const result=resolveQualityFocus(initialFocus,projectId,quality.version,quality.issues);
    if(result.status==='matched'){
      setSelected(result.issueId);setFilter('all');setOffset(0);setView('working');
      setDiagnostics(null);
      setHandoffNote('Opened the matching current-version Quality finding for review. No correction has been applied.');
    }else{
      setSelected('');setHandoffNote(result.message);
    }
    const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    findingsRef.current?.scrollIntoView({behavior:reduced?'auto':'smooth',block:'start',inline:'nearest'});
  },[initialFocus,projectId,quality]);
  useEffect(()=>{
    // A different finding or working Quality version invalidates the previous
    // read-only investigation and missingness requests, including their errors.
    investigationRequest.current+=1;
    missingnessRequest.current+=1;
    setInvestigation(null);setInvestigating(false);
    setDiagnostics(null);setDiagnosing(false);
  },[projectId,selected,quality?.version]);
  const issue=quality?.issues.find(x=>x.id===selected);
  async function investigateFinding(selectedIssue:QualityIssue){
    if(!quality||!selectedIssue.column)return;
    const ticket=++investigationRequest.current, expectedVersion=quality.version;
    setInvestigating(true);setInvestigation(null);setError('');
    try{
      const result=await get<QualityInvestigation>(`/projects/${projectId}/quality/investigate?issue_id=${encodeURIComponent(selectedIssue.id)}&expected_version=${expectedVersion}`);
      if(ticket!==investigationRequest.current)return;
      if(result.project_id!==projectId||result.issue_id!==selectedIssue.id||result.version!==expectedVersion){
        setError('Investigation did not match the selected Quality finding. Review the current working version.');
        return;
      }
      setInvestigation(result);
    }catch(e){if(ticket===investigationRequest.current)setError((e as Error).message)}
    finally{if(ticket===investigationRequest.current)setInvestigating(false)}
  }
  function showAffectedRecords(){
    setOffset(0);setView('working');
    const target=inspectorRef.current;
    if(!target)return;
    const reduce=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    target.scrollIntoView({behavior:reduce?'auto':'smooth',block:'start',inline:'nearest'});
  }
  async function finishVersionChange(version:number,message:string){
    const current=await load();
    if(selected&&!current.issues.some(x=>x.id===selected))setSelected('');
    setOffset(0);setExportVersion(version);setNotice(`${message} • Working version ${version}`);onChanged();
  }
  async function mutate(path:string,body:Record<string,unknown>,message:string){
    if(path!=='decisions'||body.decision!=='reject'){
      const active=document.activeElement;
      approvalOpenerRef.current=active instanceof HTMLElement&&active!==document.body?active:null;
    }
    setBusy(true);setError('');setNotice('');
    try{
      if(path==='decisions'&&body.decision==='reject'){
        const result=await post<{version:number}>(`/projects/${projectId}/quality/decisions`,body);
        await finishVersionChange(result.version,message);
      }else{
        const operation=path==='autopilot'?'autopilot':path==='impute'?'impute':path==='undo'?'undo':path==='restore'?'restore':'approve';
        const proposal=await post<QualityProposal>(`/projects/${projectId}/quality/proposals`,{
          operation, expected_version:body.expected_version, issue_id:body.issue_id, column:body.column,
          action_id:body.action_id, target_version:body.target_version, strategy:body.strategy
        });
        setPendingApproval({proposal,message});
      }
    }catch(e){setError((e as Error).message);await load().catch(()=>{})}finally{setBusy(false)}
  }
  async function commitProposal(){
    if(!pendingApproval)return;
    setBusy(true);setError('');
    try{
      const {proposal,message}=pendingApproval;
      const result=await post<{version:number}>(`/projects/${projectId}/quality/commit`,{
        proposal_id:proposal.proposal_id,proposal_hash:proposal.proposal_hash
      });
      setPendingApproval(null);
      await finishVersionChange(result.version,message);
    }catch(e){setError((e as Error).message);setPendingApproval(null);await load().catch(()=>{})}
    finally{setBusy(false)}
  }
  async function exportCleanedData(){
    const ticket=++exportRequest.current;
    const isCurrent=()=>exportRequest.current===ticket&&exportProject.current===projectId;
    setExporting(true);setError('');setNotice('');
    try{
      const filters=exportFilterColumn&&exportFilterValue?[
        {column:exportFilterColumn,operator:'contains',value:exportFilterValue}
      ]:[];
      const download=await downloadCleanedData(`/projects/${projectId}/quality/export`,{
        version:exportVersion,format:exportFormat,columns:exportColumns.length?exportColumns:null,filters
      });
      if(!isCurrent())return;
      const {blob,filename}=download;
      if(isDesktop()){
        const outcome=await saveDatasetNative(download,isCurrent);
        if(isCurrent())setNotice(outcome.status==='cancelled'?'Dataset Save As cancelled. No destination file was written.':
          'Saved '+outcome.filename+'. Your original dataset remains unchanged.');
        return;
      }
      const url=URL.createObjectURL(blob);
      try{const anchor=document.createElement('a');anchor.href=url;anchor.download=filename;
        document.body.appendChild(anchor);anchor.click();anchor.remove();}
      finally{setTimeout(()=>URL.revokeObjectURL(url),60000)}
      setNotice(`Prepared ${filename}. Your original dataset remains unchanged.`);
    }catch(e){
      if(isCurrent())setError(typeof e==='string'&&e.trim()?e:e instanceof Error&&e.message?e.message:'Dataset export could not finish. No successful Save As was confirmed.');
    }finally{if(isCurrent())setExporting(false)}
  }
  async function diagnoseMissing(column:string){
    const ticket=++missingnessRequest.current;
    setDiagnosing(true);setDiagnostics(null);setError('');
    try{
      const result=await get<NonNullable<typeof diagnostics>>(`/projects/${projectId}/quality/missingness?column=${encodeURIComponent(column)}`);
      if(ticket!==missingnessRequest.current)return;
      if(result.column!==column){
        setError('Missingness diagnosis did not match the selected column. Review the current Quality finding.');
        return;
      }
      setDiagnostics(result);
    }catch(e){if(ticket===missingnessRequest.current)setError((e as Error).message)}
    finally{if(ticket===missingnessRequest.current)setDiagnosing(false)}
  }
  async function approveMedian(){if(!quality||!issue||!diagnostics)return;
    await mutate('impute',{expected_version:quality.version,issue_id:issue.id,column:issue.column,strategy:'median'},'Approved median imputation');
    setDiagnostics(null);
  }
  async function applyDecision(decision:'approve'|'reject'){
    if(!quality||!issue)return;
    await mutate('decisions',{expected_version:quality.version,issue_id:issue.id,decision},decision==='approve'?'Correction approved':'Recommendation rejected');
  }
  const corrections=quality?.issues.filter(canReviewCorrection)??[];
  const display=quality?.issues.filter(x=>filter==='all'||(filter==='corrections'&&canReviewCorrection(x))||(filter==='pending'&&x.decision==='pending'))??[];
  function openFinding(id:string,correctionsOnly=false){
    if(correctionsOnly)setFilter('corrections');
    setSelected(id);setOffset(0);setView('proposed');setDiagnostics(null);
    // Keep the selected action in sight for mouse, keyboard and reduced-motion users.
    window.requestAnimationFrame(()=>{
      const detail=selectedFindingRef.current;
      if(!detail)return;
      detail.focus({preventScroll:true});
      detail.scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start',inline:'nearest'});
    });
  }
  // Preview columns and rows must never be rendered for another Quality version.
  const verifiedPreview=quality&&preview?.version===quality.version?preview:null;
  if(!quality)return <section className="panel" aria-label="Quality snapshot">
    {error
      ? <div className="alert-error" role="alert"><AlertCircle size={16}/><span>{error}</span><button type="button" className="btn small" onClick={()=>{setError('');setRetryReads(count=>count+1)}}>Retry loading Quality</button></div>
      : <p role="status">Loading findings for the current working version…</p>}
  </section>;
  return <div className="quality-page">
    <section className="quality-banner">
      <div><h2>Review the working dataset</h2><p>Inspect findings and preview exact changes before approval.</p></div>
      <div className="quality-banner-cta">
        <span className="pill">WORKING VERSION {quality?.version??'—'}</span>
        <button type="button" className="btn" onClick={()=>{exportRef.current?.focus({preventScroll:true});exportRef.current?.scrollIntoView({block:'start'});}}><Download size={16}/> Export options</button>
        <button className="btn primary" disabled={busy||!quality||quality.summary.automatic_available===0} onClick={()=>quality&&void mutate('autopilot',{expected_version:quality.version},'Safe corrections completed')}><Sparkles size={16}/> Review {quality?.summary.automatic_available??0} safe fixes</button>
      </div>
    </section>
    {error&&<div className="alert-error" role="alert"><AlertCircle size={16}/><span>{error}</span><button type="button" className="btn small" onClick={()=>{setError('');setRetryReads(count=>count+1)}}>Retry loading Quality</button></div>}
    {notice&&<div className="quality-notice"><CheckCircle2 size={16}/>{notice}</div>}
    {handoffNote&&<div className="quality-notice" role="status"><ClipboardCheck size={16}/>{handoffNote}</div>}
    <section role="region" aria-label="Quality action guide" className="po-quality-action-guide">
     <div><strong>Choose your next Quality action</strong>
      <p>{corrections.length>0
       ?`${corrections.length} finding${corrections.length===1?' has':'s have'} an available proposed correction. Other findings may only support investigation or source verification.`
       :'No direct corrections are offered in this working version. You can investigate findings, but there is no change available to approve.'}</p>
     </div>
     {corrections.length>0
      ?<button type="button" className="btn primary" disabled={busy} onClick={()=>openFinding(corrections[0].id,true)}>Review {corrections.length} available correction{corrections.length===1?'':'s'} <ArrowRight size={15}/></button>
      :<button type="button" className="btn" onClick={()=>{findingsRef.current?.focus();findingsRef.current?.scrollIntoView({behavior:'auto',block:'start'})}}>Explore findings <ArrowRight size={15}/></button>}
    </section>
    <div className="quality-stats">
      <div><small>ISSUES FOUND</small><strong>{quality?.summary.issues??'—'}</strong></div>
      <div><small>NEED REVIEW</small><strong>{quality?.summary.review_required??'—'}</strong></div>
      <div><small>SAFE FIXES AVAILABLE</small><strong>{quality?.summary.automatic_available??'—'}</strong></div>
      <div><small>ACTIVE CORRECTIONS</small><strong>{quality?.summary.applied_actions??'—'}</strong></div>
    </div>
    {pendingApproval&&createPortal(<div className="quality-approval-backdrop" role="presentation">
      <section className="panel quality-approval-dialog" ref={approvalDialogRef} tabIndex={-1} role="dialog" aria-modal="true" aria-label="Review exact dataset change">
        <div className="panel-title"><ShieldCheck size={18}/><h2>Review before applying</h2>
          <button className="btn small" disabled={busy} onClick={()=>setPendingApproval(null)} aria-label="Cancel approval"><X size={16}/></button></div>
        <p>{pendingApproval.proposal.warning}</p>
        <dl className="po-quality-review-summary"><div><dt>Working version</dt><dd>v{pendingApproval.proposal.expected_version}</dd></div><div><dt>Changed cells</dt><dd>{pendingApproval.proposal.changed_cells}</dd></div></dl>
        <div className="quality-approval-steps">{pendingApproval.proposal.steps.map((step,i)=><p key={i}>
          <strong>{step.proposal?.kind??pendingApproval.proposal.operation}</strong> · {step.proposal?.column??'Dataset'}
          {step.affected_rows!==undefined?` · ${step.affected_rows} rows`:''}
          {step.proposal?.from!==undefined?` · ${step.proposal.from} → ${step.proposal.to}`:''}
          {step.proposal?.value!==undefined?` · value ${step.proposal.value}`:''}
        </p>)}</div>
        <p className="muted-caption">Example changes (up to 12). Values are shown exactly for review: [SPACE], [TAB] and other markers reveal otherwise invisible whitespace. You can inspect the full affected data in the dataset inspector.</p>
        <div className="table-scroll po-quality-preview-register" role="region" aria-label="Proposed before and after values" tabIndex={0}><table><thead><tr><th scope="col">Row</th><th scope="col">Column</th><th scope="col">Before</th><th scope="col">After</th></tr></thead><tbody>
          {pendingApproval.proposal.preview.map((r,i)=><tr key={i}><td>{r.row_number}</td><td>{r.column}</td><td>{qualityPreviewLabel(r.before)}</td><td>{qualityPreviewLabel(r.after)}</td></tr>)}
        </tbody></table></div>
        <div className="quality-action-row" style={{justifyContent:'flex-end',marginTop:16}}>
          <button className="btn" disabled={busy} onClick={()=>setPendingApproval(null)}>Cancel</button>
          <button className="btn primary" disabled={busy} onClick={()=>void commitProposal()}><CheckCircle2 size={15}/>{busy?'Applying…':'Approve these changes'}</button>
        </div>
      </section>
    </div>,document.body)}
    <div className="quality-split">
      <div className="panel quality-table-panel" ref={inspectorRef}>
        <div className="panel-title"><ClipboardCheck size={18}/><h2>Dataset inspector</h2>{verifiedPreview&&<span className="pill muted">{verifiedPreview.total_matching_rows} rows</span>}</div>
        <div className="quality-toolbar"><div className="workspace-tabs" style={{margin:0}}>{(['original','working','proposed'] as const).map(t=><button className={'workspace-tab '+(view===t?'selected':'')} onClick={()=>setView(t)} key={t}>{t==='original'?'Original':t==='working'?'Current':'Proposed'}</button>)}</div><button className="btn small" onClick={()=>{setError('');setOffset(0);setRetryReads(count=>count+1)}}><RefreshCw size={14}/> Refresh</button></div>
        <p className="muted-caption">{issue?`Showing records related to: ${issue.title}`:'Showing a paginated sample of the working dataset.'} Changed cells are highlighted.</p>
        <div className="table-scroll quality-table po-workspace-register" role="region" aria-label="Dataset sample records" tabIndex={verifiedPreview?.rows.length?0:undefined}><table><thead><tr><th scope="col">Row</th>{Object.keys(verifiedPreview?.rows[0]?.working??{}).map(c=><th scope="col" key={c}>{c}</th>)}</tr></thead><tbody>{verifiedPreview?.rows.map(r=>{const data=view==='original'?r.original:view==='proposed'?(r.proposed??r.working):r.working;return <tr key={r.row_number}><td className="cell-strong">{r.row_number}</td>{Object.keys(r.working).map(c=><td key={c} className={val(data[c])!==val(r.original[c])?'changed-cell':''} title={val(data[c])}>{val(data[c]).slice(0,45)}</td>)}</tr>})}</tbody></table></div>
        {!verifiedPreview&&!error&&<p className="body-muted" role="status">Loading matching records…</p>}
        {verifiedPreview?.rows.length===0&&<p className="body-muted">No matching records on this page.</p>}
        <div className="quality-pagination"><button className="btn small" disabled={offset===0} onClick={()=>setOffset(Math.max(0,offset-12))}><ArrowLeft size={14}/> Previous</button><span>{verifiedPreview&&(verifiedPreview.total_matching_rows?`${offset+1}–${Math.min(offset+12,verifiedPreview.total_matching_rows)} of ${verifiedPreview.total_matching_rows}`:'No rows')}</span><button className="btn small" disabled={!verifiedPreview||offset+12>=verifiedPreview.total_matching_rows} onClick={()=>setOffset(offset+12)}>Next <ArrowRight size={14}/></button></div>
      </div>
      <div ref={findingsRef} tabIndex={-1} className="panel quality-findings-panel">
        <div className="panel-title"><Sparkles size={18}/><h2>Intelligent findings</h2><span className="pill muted">LOCAL RULES</span></div>
        <div className="quality-filters">{(['all','corrections','pending','history'] as const).map(t=><button className={filter===t?'selected':''} key={t} onClick={()=>setFilter(t)}>{t==='all'?'All findings':t==='corrections'?`Corrections (${corrections.length})`:t==='pending'?'Pending':'History'}</button>)}</div>
        {filter==='history'?<div className="history-list">
          <p className="muted-caption">Every version is retained, including reversed actions.</p>
          {history?.versions.slice().reverse().map(v=><div className="history-entry" key={v.version}><div><strong>Version {v.version} · {v.event}</strong><small>{new Date(v.created_at).toLocaleString()}</small></div>{quality&&v.version!==quality.version&&<button className="btn small" disabled={busy} onClick={()=>void mutate('restore',{expected_version:quality.version,target_version:v.version},'Version restored')}><RotateCcw size={14}/> Restore</button>}</div>)}
          <h3>Transformation log</h3>{history?.actions.map(a=><div className="history-entry" key={a.id}><div><strong>{a.kind} · {a.column}</strong><small>{a.affected_rows} rows · {a.source} · {a.active?'Active':'Inactive'}</small></div>{a.active&&quality&&<button className="btn small" disabled={busy} onClick={()=>void mutate('undo',{expected_version:quality.version,action_id:a.id},'Action undone')}><RotateCcw size={14}/> Undo</button>}</div>)}</div>:
          <><div className="quality-issue-list">{display.map(it=><button className={'quality-issue '+(selected===it.id?'active':'')} key={it.id} onClick={()=>openFinding(it.id)} aria-expanded={selected===it.id} aria-controls="po-selected-quality-finding"><span className={`quality-priority ${it.severity}`}/><span><b>{it.title}</b><small>{it.column??'Entire dataset'} · {it.affected_rows.toLocaleString()} affected · {actionDescription(it)}</small></span><ArrowRight size={14}/></button>)}</div>
          {issue&&<div id="po-selected-quality-finding" className="quality-detail" ref={selectedFindingRef} role="region" aria-label="Selected Quality finding" tabIndex={-1}><div className="quality-detail-top"><h3>{issue.title}</h3><button className="btn small" onClick={()=>{setSelected('');setOffset(0);setView('working')}}>Clear</button></div><p>{issue.explanation}</p>{issue.proposal&&<div className="quality-proposal"><b>Proposed action</b><span>{issue.proposal.from!==undefined?`${issue.proposal.from} → ${issue.proposal.to}`:'Remove unnecessary surrounding whitespace from eligible category labels'}</span></div>}
           {!issue.proposal&&<p className="po-quality-nonaction-note">No direct correction is offered for this finding. Investigations are read-only and do not create a Quality version. A versioned change requires an explicit proposed treatment and approval.</p>}
          {Object.keys(issue.evidence).length>0&&<div className="quality-evidence">{Object.entries(issue.evidence).map(([k,v])=><span key={k}>{k.replaceAll('_',' ')}: <b>{typeof v==='object'?JSON.stringify(v):String(v)}</b></span>)}</div>}
          {(issue.decision==='pending'||issue.decision==='undone'||issue.decision==='rejected')&&issue.proposal&&<div className="quality-action-row"><button className="btn primary" disabled={busy} onClick={()=>void applyDecision('approve')}><CheckCircle2 size={15}/> {issue.automatic?'Review this correction':'Approve'}</button>{issue.decision==='pending'&&<button className="btn" disabled={busy} onClick={()=>void applyDecision('reject')}>Reject</button>}</div>}
          {issue.kind==='missing'&&issue.column&&<div className="missingness-action"><button className="btn" disabled={busy||diagnosing} onClick={()=>void diagnoseMissing(issue.column!)}>{diagnosing?<LoaderCircle className="spin" size={15}/>:<Sparkles size={15}/>} Investigate missingness</button>
             {diagnostics&&diagnostics.column===issue.column&&<div className="missingness-report" role="region" aria-label="Verified missing data investigation"><b>Local investigation · {diagnostics.missing_rows} missing ({diagnostics.missing_pct}%)</b><p>Rows: {diagnostics.row_numbers.slice(0,30).join(', ')}.</p>
             <h4>Available treatments</h4>
             <p className="po-quality-treatment-hint">{medianTreatmentHint(diagnostics.suggested_treatments.some(t=>t.id==='median'))}</p>
             {diagnostics.suggested_treatments.map(t=><div key={t.id} className="treatment-option"><strong>{t.label}</strong><p>{t.tradeoff}</p>{t.id==='median'&&<button className="btn primary small" disabled={busy} onClick={()=>void approveMedian()}>Review and approve median fill</button>}</div>)}
             <details className="po-quality-diagnostic-details"><summary>View supporting missingness comparisons ({diagnostics.numeric_comparisons.length+diagnostics.categorical_comparisons.length} fields)</summary>
              {diagnostics.numeric_comparisons.map(c=><p key={c.column}><strong>{c.column}</strong> · median of affected rows {c.missing_group_median.toLocaleString()}, other rows {c.other_group_median.toLocaleString()}.</p>)}
              {diagnostics.categorical_comparisons.map(c=><div key={c.column}><strong>{c.column}</strong><ul>{c.groups.map(g=><li key={g.label}>{g.label}: {g.missing_count}/{g.total_count} missing</li>)}</ul></div>)}
             </details>
             <small>{diagnostics.caution}</small></div>}
          </div>}
          {(issue.kind==='outliers'||issue.kind==='identifier')&&issue.column&&<div className="po-quality-investigation">
             <div className="quality-action-row">
               <button className="btn" type="button" disabled={investigating||busy} onClick={()=>void investigateFinding(issue)}>{investigating?<LoaderCircle size={15} className="spin"/>:<Sparkles size={15}/>} Investigate {issue.kind==='outliers'?'unusual values':'identifier characteristics'}</button>
               <button className="btn" type="button" onClick={showAffectedRecords}><FileSpreadsheet size={15}/> Show matching source rows</button>
             </div>
             {investigation?.issue_id===issue.id&&investigation.version===quality?.version&&<div className="po-quality-investigation-result" role="region" aria-label="Read-only finding investigation">
               <div className="po-quality-investigation-heading"><strong>{investigation.statistical_method}</strong><span className="pill muted">VERIFIED · v{investigation.version}</span></div>
               <p><b>{investigation.affected_rows.toLocaleString()}</b> affected of {investigation.dataset_rows.toLocaleString()} records · field <b>{investigation.column}</b> · stored dtype <code>{investigation.stored_dtype}</code>.</p>
               <div className="po-quality-investigation-stats">{Object.entries(investigation.statistics).filter(([,value])=>typeof value==='number'||typeof value==='string').map(([name,value])=><div key={name}><small>{name.replaceAll('_',' ')}</small><strong>{typeof value==='number'?value.toLocaleString(undefined,{maximumFractionDigits:4}):String(value)}</strong></div>)}</div>
               <p className="po-quality-warning">{investigation.warning}</p>
               <h4>Review before taking action</h4>
               <ul>{investigation.suggested_reviews.map((review,i)=><li key={i}>{review}</li>)}</ul>
               <p className="muted-caption">Matching source row numbers (up to 40): {investigation.affected_row_numbers.join(', ')||'None'}. {investigation.recommended_action}</p>
               <button type="button" className="btn" onClick={showAffectedRecords}><ArrowLeft size={14}/> Inspect these records in Dataset inspector</button>
             </div>}
           </div>}
           {issue.severity==='information'&&<p className="muted-caption">Informational finding. No data transformation is proposed.</p>}{issue.decision==='undone'&&<p className="muted-caption">You undid this correction. Smart Autopilot will not silently reapply it.</p>}</div>}</>}
        {busy&&<div className="quality-loading"><LoaderCircle size={15} className="spin"/> Processing validated change…</div>}
      </div>
    </div>
    <section className="panel" ref={exportRef} tabIndex={-1} aria-label="Export cleaned data">
      <div className="panel-title"><Download size={18}/><h2>Export cleaned dataset</h2><span className="pill muted">Original preserved</span></div>
      <p className="muted-caption">Download an approved current or historical version. Optional text filtering affects the export only; it never changes your project.</p>
      <div className="quality-toolbar" style={{display:'flex',flexWrap:'wrap',gap:10,alignItems:'center'}}>
        <label>Version <select disabled={exporting} value={exportVersion} onChange={e=>setExportVersion(Number(e.target.value))}>
          {history?.versions.map(v=><option key={v.version} value={v.version}>v{v.version} · {v.event}</option>)}
        </select></label>
        <label>Format <select disabled={exporting} value={exportFormat} onChange={e=>setExportFormat(e.target.value as 'csv'|'xlsx')}>
          <option value="csv">CSV</option><option value="xlsx">Excel XLSX</option>
        </select></label>
        <label>Optional text filter <select disabled={exporting} value={exportFilterColumn} onChange={e=>setExportFilterColumn(e.target.value)}>
          <option value="">All rows</option>{Object.keys(verifiedPreview?.rows[0]?.working??{}).map(c=><option key={c} value={c}>{c}</option>)}
        </select></label>
        {exportFilterColumn&&<input disabled={exporting} aria-label="Filter contains" placeholder="Contains…" value={exportFilterValue} onChange={e=>setExportFilterValue(e.target.value)} />}
        <button className="btn primary" disabled={!quality||exporting||busy} onClick={()=>void exportCleanedData()}><FileSpreadsheet size={15}/>{exporting?'Exporting…':'Export dataset'}</button>
      </div>
      <details style={{marginTop:8}}><summary>Choose specific columns (optional)</summary>
        <p className="muted-caption">If none are selected, every column will be exported.</p>
        <div style={{display:'flex',flexWrap:'wrap',gap:12,marginTop:8}}>
          {Object.keys(verifiedPreview?.rows[0]?.working??{}).map(column=><label key={column} style={{display:'flex',gap:5,alignItems:'center'}}>
            <input type="checkbox" disabled={exporting} checked={exportColumns.includes(column)} onChange={e=>setExportColumns(cols=>e.target.checked?[...cols,column]:cols.filter(c=>c!==column))}/>{column}
          </label>)}
        </div>
      </details>
    </section>
    <p className="muted-caption"><ShieldCheck size={13} style={{verticalAlign:'middle'}}/> Cleaning only changes a versioned working copy. Training on a new version requires a new experiment.</p>
  </div>;
}
