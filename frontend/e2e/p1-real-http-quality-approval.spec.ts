import {expect} from '@playwright/test';
import {test} from './hosted-http-test';
import type {BrowserContext,Route,APIRequestContext,Page} from '@playwright/test';
import {Buffer} from 'node:buffer';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
import {hostedAuditEnvironment} from './hosted-http-config';
import {startDisposableBackend,stopDisposableBackend} from './p1-real-http-backend';
import type {DisposableBackend} from './p1-real-http-backend';

// One independent, generated project; never the A/B recovery fixtures or owner data.
// The browser is allowed only bounded v0->v1->v2->v3 review/commit traffic.
const API='http://127.0.0.1:5178';
const UI='http://127.0.0.1:5178';
const C_FILENAME='rapid_synthetic_revenue.csv';
const source=[
  'OrderID,Segment,Amount,ReviewGroup',
  ...Array.from({length:24},(_,i)=>
    'C'+String(i+1).padStart(4,'0')+','+
    (i===2?' North ':i%2===0?'North':'South')+','+(i+1)*7+','+
    (i===4?'':i%2===0?'Green':'Blue')),
].join('\n')+'\n';
function assertOriginalBytes(pid:string,version:number){
  const expected=createHash('sha256').update(source).digest('hex');
  const result=JSON.parse(execFileSync('python',[resolve('..','tools','p1_real_http_quality_audit.py'),pid],
    {encoding:'utf8',timeout:10000,env:hostedAuditEnvironment()}));
  expect(result).toEqual({version,sha256:expected});
}
type Proposal={operation:'approve'|'autopilot'|'undo'|'restore';expected_version:number;issue_id?:string;action_id?:string;target_version?:number};
type Receipt={proposal_id:string;proposal_hash:string;project_id:string;expected_version:number;changed_cells:number;operation:string};
type Audit={proposals:Proposal[];commits:{proposal_id:string;proposal_hash:string}[];unexpectedReads:string[];blockedWrites:string[];blockedOrigins:string[]};
function samePayload(a:unknown,b:unknown):boolean{
  if(!a||!b||typeof a!=='object'||typeof b!=='object'||Array.isArray(a)||Array.isArray(b))return false;
  const x=a as Record<string,unknown>,y=b as Record<string,unknown>;
  return Object.keys(x).sort().join('|')===Object.keys(y).sort().join('|')&&
    Object.keys(x).every(k=>x[k]===y[k]);
}
async function limitBrowserToSyntheticConsent(context:BrowserContext,pid:string,allowImport=false){
  const audit:Audit={proposals:[],commits:[],unexpectedReads:[],blockedWrites:[],blockedOrigins:[]};
  let nextProposal:Proposal|null=null;
  let nextReceipt:{proposal_id:string;proposal_hash:string}|null=null;
  await context.route('**/*',async(route:Route)=>{
    const request=route.request(),url=new URL(request.url()),method=request.method();
    if(url.origin===UI&&!url.pathname.startsWith('/api/')){
      if(method==='GET'||method==='HEAD'){await route.continue();return;}
      audit.blockedWrites.push(method+' '+url.pathname+' [UI]');
      await route.fulfill({status:403,json:{detail:'UI writes blocked'}});return;
    }
    const families=url.searchParams.getAll('family');
    if(method==='GET'&&url.origin==='https://fonts.googleapis.com'&&url.pathname==='/css2'
      &&families.length===2
      &&families[0]==='Inter:wght@400;450;500;550;600;650;700;750;800'
      &&families[1]==='Manrope:wght@500;600;650;700;750;800'
      &&url.searchParams.get('display')==='swap'
      &&[...url.searchParams.keys()].length===3){
      await route.fulfill({status:200,contentType:'text/css',body:'/* isolated system fonts */'});return;
    }
    if(url.origin!==API||!url.pathname.startsWith('/api/')){
      audit.blockedOrigins.push(method+' '+url.origin+url.pathname);
      await route.abort('blockedbyclient');return;
    }
    const path=url.pathname.slice(4);
    if(method==='POST'&&path==='/projects'&&allowImport&&!pid&&url.search===''){
      const type=request.headers()['content-type']??'';
      const boundary=type.match(/^multipart\/form-data; boundary=([A-Za-z0-9-]{1,100})$/)?.[1];
      const raw=request.postDataBuffer();
      const expected=boundary?Buffer.from('--'+boundary+'\r\nContent-Disposition: form-data; name="file"; filename="'+C_FILENAME+'"\r\nContent-Type: text/csv\r\n\r\n'+source+'\r\n--'+boundary+'--\r\n'):null;
      if(!raw||!expected||!raw.equals(expected)){audit.blockedWrites.push('IMPORT_BYTES');await route.fulfill({status:403,json:{detail:'Unexpected generated import'}});return;}
      allowImport=false;
      const response=await route.fetch({maxRedirects:0});
      expect(response.status()).toBe(201);
      const project=await response.json();
      expect(project.id).toMatch(/^[a-f0-9]{32}$/);
      pid=project.id;
      await route.fulfill({response});return;
    }
    const read=path==='/projects'||path==='/ai/settings'||new RegExp(
      '^/projects/'+pid+'(?:/(?:live-profile|quality|quality/history|quality/preview|preparation|features|target-opportunities))?$'
    ).test(path);
    const missingDiagnosis=method==='GET'&&path===`/projects/${pid}/quality/missingness`
      &&url.searchParams.get('column')==='ReviewGroup'
      &&[...url.searchParams.keys()].length===1;
    if(method==='GET'&&(read||missingDiagnosis)){
      await route.continue();return;
    }
    if(method==='POST'&&url.search===''&&path===`/projects/${pid}/quality/proposals`
      &&nextProposal){
      let body:unknown;
      try{body=JSON.parse(request.postData()??'')}catch{body=null}
      if(samePayload(body,nextProposal)){
        audit.proposals.push(nextProposal);nextProposal=null;
        await route.continue();return;
      }
    }
    if(method==='POST'&&url.search===''&&path===`/projects/${pid}/quality/commit`
      &&nextReceipt){
      let body:unknown;
      try{body=JSON.parse(request.postData()??'')}catch{body=null}
      if(samePayload(body,nextReceipt)){
        audit.commits.push(nextReceipt);nextReceipt=null;
        await route.continue();return;
      }
    }
    if(method==='GET'){
      audit.unexpectedReads.push(path);
      await route.fulfill({status:404,json:{detail:'Unreviewed GET refused'}});return;
    }
    audit.blockedWrites.push(method+' '+path);
    await route.fulfill({status:403,json:{detail:'Unreviewed write refused'}});
  });
  return {
    audit,
    projectId:()=>pid,
    allowProposal:(proposal:Proposal)=>{if(nextProposal||nextReceipt)throw Error('Previous browser consent capability unused');nextProposal=proposal;},
    allowCommit:(receipt:Receipt)=>{if(nextProposal||nextReceipt)throw Error('Unexpected pending consent capability');
      if(receipt.project_id!==pid||!/^([a-f0-9]{32,64})$/.test(receipt.proposal_id)
        ||!/^[a-f0-9]{64}$/.test(receipt.proposal_hash)||receipt.changed_cells!==1)
        throw Error('Untrusted receipt identity, project or changed-cell count');
      nextReceipt={proposal_id:receipt.proposal_id,proposal_hash:receipt.proposal_hash};
    },
    outstanding:()=>({proposal:nextProposal,receipt:nextReceipt}),
  };
}
async function history(request:APIRequestContext,pid:string){
  const response=await request.get(`${API}/api/projects/${pid}/quality/history`);
  expect(response.status()).toBe(200);
  return response.json();
}
async function preview(request:APIRequestContext,pid:string,version:number){
  const response=await request.get(`${API}/api/projects/${pid}/quality/preview?offset=0&limit=10&expected_version=${version}`);
  expect(response.status()).toBe(200);
  return response.json();
}
async function reviewedProposal(page:Page,pid:string,click:()=>Promise<void>,expected:Proposal){
  const wait=page.waitForResponse(response=>response.request().method()==='POST'
    &&response.url()===`${API}/api/projects/${pid}/quality/proposals`);
  await click();
  const response=await wait;
  expect(response.status()).toBe(200);
  const receipt=await response.json() as Receipt;
  expect(receipt.operation).toBe(expected.operation);
  expect(receipt.expected_version).toBe(expected.expected_version);
  expect(receipt.changed_cells).toBe(1);
  return receipt;
}
let owned:DisposableBackend|null=null;
test.beforeEach(async()=>{owned=await startDisposableBackend()});
test.afterEach(async()=>{if(owned){const old=owned;owned=null;await stopDisposableBackend(old)}});

test('real HTTP Quality approval, keyboard consent, undo, restore and restart preserve synthetic original',async({page,context,request})=>{
  if(process.env.CI!=='true'||process.env.P1_REAL_HTTP_E2E!=='1')
    throw Error('Refuse non-isolated Quality write acceptance');
  await page.setViewportSize({width:1028,height:749});
  const gate=await limitBrowserToSyntheticConsent(context,'',true);
  await page.goto('/#/studio/overview');
  await page.locator('#po-current-workspace input[type="file"]').setInputFiles({name:C_FILENAME,mimeType:'text/csv',buffer:Buffer.from(source)});
  await page.getByRole('button',{name:'Analyse dataset'}).click();
  await expect(page.locator('#po-current-workspace .studio-feature-project p')).toHaveText('24 records · 4 fields · rapid_synthetic_revenue.csv');
  const pid=gate.projectId();
  expect(pid).toMatch(/^[a-f0-9]{32}$/);
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(pid);
  console.log('RAPID_QUALITY_UI_IMPORT_PASS');
  const observe=()=>page.evaluate(async()=>{
    const path='/src/UnifiedShell.tsx';
    const mod=await import(path);
    return mod.observeNativeQuality() as {stage:string;route:boolean;selected:boolean;pane:boolean;filename:boolean;error:boolean;version:string|null;targets:Record<string,{x:number;y:number}>};
  });
  const clickObserved=async(target:string,wheel=0)=>{
    for(let attempt=0;attempt<13;attempt++){
      const sample=await observe();
      const point=sample.targets[target];
      if(point){await page.mouse.click(point.x,point.y);console.log('RAPID_QUALITY_OBSERVED_CLICK '+target);return;}
      if(wheel&&sample.targets.q_scroll){const p=sample.targets.q_scroll;await page.mouse.move(p.x,p.y);await page.mouse.wheel(0,wheel);}
      await page.waitForTimeout(400);
    }
    const last=await observe();
    console.log('RAPID_QUALITY_OBSERVER_STOP '+JSON.stringify({...last,targets:Object.keys(last.targets)}));
    throw Error('OBSERVED_TARGET_MISSING_'+target);
  };
  const versionObserved=async(version:number)=>{
    let sample=await observe();
    for(let i=0;i<25&&sample.stage!=='quality_v'+version;i++){await page.waitForTimeout(400);sample=await observe();}
    console.log('RAPID_QUALITY_OBSERVER '+JSON.stringify({...sample,targets:Object.keys(sample.targets)}));
    expect(sample.stage).toBe('quality_v'+version);
  };
  const c=await request.get(API+'/api/projects/'+pid+'/quality');
  expect(c.status()).toBe(200);
  const q0=await c.json() as {project_id:string;version:number;issues:{id:string;kind:string;column:string|null}[]};
  expect(q0.project_id).toBe(pid);expect(q0.version).toBe(0);
  const candidate=q0.issues.find(x=>x.kind==='whitespace'&&x.column==='Segment');
  expect(candidate).toBeDefined();
  const issueId=candidate!.id;
  const baseline=await preview(request,pid,0);
  expect(baseline.rows[2].original.Segment).toBe(' North ');
  expect(baseline.rows[2].working.Segment).toBe(' North ');
  expect((await history(request,pid)).actions).toEqual([]);
  assertOriginalBytes(pid,0);
  // The real API must refuse legacy direct mutation even when authenticated.
  for(const [endpoint,data] of [
    ['autopilot',{expected_version:0}],
    ['decisions',{expected_version:0,issue_id:issueId,decision:'approve'}],
    ['restore',{expected_version:0,target_version:0}],
  ] as const){
    expect((await request.post(`${API}/api/projects/${pid}/quality/${endpoint}`,{data})).status()).toBe(428);
  }
  expect((await history(request,pid)).current_version).toBe(0);
  expect((await history(request,pid)).actions).toEqual([]);
  assertOriginalBytes(pid,0);

  await page.evaluate(()=>{
    document.addEventListener('click',event=>{
      if(event.isTrusted&&event.target instanceof Element&&event.target.closest('nav[aria-label="Workspace navigation"] button[aria-label="Quality"]'))document.documentElement.dataset.rapidQualityTrusted='1';
    },true);
  });
  await clickObserved('q_nav');
  await expect(page.locator('html')).toHaveAttribute('data-rapid-quality-trusted','1');
  await versionObserved(0);
  const primary=page.locator('.po-primary-pane');
  await expect(primary.getByText('WORKING VERSION 0',{exact:true})).toBeVisible();
  const review=primary.getByRole('button',{name:'Review 1 safe fixes'});
  const dialog=page.getByRole('dialog',{name:'Review exact dataset change'});
  const toApprove:Proposal={operation:'autopilot',expected_version:0};
  gate.allowProposal(toApprove);
  await reviewedProposal(page,pid,()=>clickObserved('q_review'),toApprove);
  await expect(dialog).toBeVisible();
  const cancel=dialog.getByRole('button',{name:'Cancel approval'});
  const approve=dialog.getByRole('button',{name:'Approve these changes'});
  // The review must be actionable on open, without scrolling the workspace.
  await expect(dialog).toBeInViewport({ratio:1});
  await expect(approve).toBeInViewport({ratio:1});
  await expect(cancel).toBeFocused();
  await approve.focus();
  await page.keyboard.press('Tab');
  await expect(cancel).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(approve).toBeFocused();
  await clickObserved('q_cancel');
  await expect(dialog).toHaveCount(0);
  await expect(review).toBeFocused();
  expect((await history(request,pid)).current_version).toBe(0);
  expect(gate.audit.commits).toHaveLength(0);
  assertOriginalBytes(pid,0);

  // Reopen explicit consent. Only this second verified receipt can mutate v0.
  gate.allowProposal(toApprove);
  const approvedReceipt=await reviewedProposal(page,pid,()=>clickObserved('q_review'),toApprove);
  gate.allowCommit(approvedReceipt);
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText('Working version: v0');
  const committed=page.waitForResponse(response=>response.request().method()==='POST'
    &&response.url()===`${API}/api/projects/${pid}/quality/commit`);
  await clickObserved('q_approve0');
  expect((await committed).status()).toBe(200);
  await expect(primary.getByText('WORKING VERSION 1',{exact:true})).toBeVisible();
  await versionObserved(1);
  const v1=await preview(request,pid,1);
  expect(v1.rows[2].original.Segment).toBe(' North ');
  expect(v1.rows[2].working.Segment).toBe('North');
  const h1=await history(request,pid);
  expect(h1.current_version).toBe(1);
  expect(h1.actions).toHaveLength(1);
  expect(h1.actions[0]).toMatchObject({kind:'trim_whitespace',active:true,affected_rows:1});
  const actionId=h1.actions[0].id as string;
  assertOriginalBytes(pid,1);

  // Replay is always refused by the real backend; no second version is created.
  const replay=await request.post(`${API}/api/projects/${pid}/quality/commit`,{
    data:{proposal_id:approvedReceipt.proposal_id,proposal_hash:approvedReceipt.proposal_hash}
  });
  expect(replay.status()).toBe(409);
  expect((await history(request,pid)).current_version).toBe(1);

  // Undo and restore through the mounted Quality UI, never a direct blind write.
  await clickObserved('q_history',120);
  const undo:Proposal={operation:'undo',expected_version:1,action_id:actionId};
  gate.allowProposal(undo);
  const undoReceipt=await reviewedProposal(page,pid,
    ()=>clickObserved('q_undo',120),undo);
  gate.allowCommit(undoReceipt);
  await expect(dialog).toContainText('Working version: v1');
  const undoCommit=page.waitForResponse(r=>r.request().method()==='POST'
    &&r.url()===`${API}/api/projects/${pid}/quality/commit`);
  await clickObserved('q_approve1');
  expect((await undoCommit).status()).toBe(200);
  await expect(primary.getByText('WORKING VERSION 2',{exact:true})).toBeVisible();
  await versionObserved(2);
  const v2=await preview(request,pid,2);
  expect(v2.rows[2].working.Segment).toBe(' North ');
  const h2=await history(request,pid);
  expect(h2.current_version).toBe(2);
  expect(h2.actions[0].active).toBe(false);
  assertOriginalBytes(pid,2);

  const restore:Proposal={operation:'restore',expected_version:2,target_version:1};
  gate.allowProposal(restore);
  const restoredReceipt=await reviewedProposal(page,pid,
    ()=>clickObserved('q_restore1',-120),restore);
  gate.allowCommit(restoredReceipt);
  await expect(dialog).toContainText('Working version: v2');
  const restoreCommit=page.waitForResponse(r=>r.request().method()==='POST'
    &&r.url()===`${API}/api/projects/${pid}/quality/commit`);
  await clickObserved('q_approve2');
  expect((await restoreCommit).status()).toBe(200);
  await expect(primary.getByText('WORKING VERSION 3',{exact:true})).toBeVisible();
  await versionObserved(3);
  const v3=await preview(request,pid,3);
  expect(v3.rows[2].original.Segment).toBe(' North ');
  expect(v3.rows[2].working.Segment).toBe('North');
  const h3=await history(request,pid);
  expect(h3.current_version).toBe(3);
  expect(h3.versions.map((x:{version:number;event:string})=>[x.version,x.event])).toEqual([
    [0,'original'],[1,'apply'],[2,'undo'],[3,'restore']
  ]);
  expect(h3.actions).toHaveLength(1);
  expect(h3.actions[0].active).toBe(true);
  assertOriginalBytes(pid,3);
  // Export is above history. Use the exact shared observer and trusted wheel
  // rather than Playwright auto-scroll, DOM mutation or a synthetic export.
  const exportSection=primary.getByRole('region',{name:'Export cleaned data'});
  const beforeExport=await exportSection.evaluate(e=>({top:e.getBoundingClientRect().top,bottom:e.getBoundingClientRect().bottom}));
  const observeExport=async(target:string)=>{
    for(let attempt=0;attempt<13;attempt++){
      const sample=await observe();
      if(sample.targets[target])return sample.targets[target];
      if(sample.targets.q_scroll){const p=sample.targets.q_scroll;await page.mouse.move(p.x,p.y);await page.mouse.wheel(0,-120);}
      await page.waitForTimeout(400);
    }
    throw Error('EXPORT_TARGET_MISSING_'+target);
  };
  await observeExport('q_export_csv3');
  const selectors=exportSection.getByRole('combobox');
  await expect(selectors.nth(0)).toHaveValue('3');
  await expect(selectors.nth(1)).toHaveValue('csv');
  await expect(selectors.nth(2)).toHaveValue('');
  await clickObserved('q_export_version3',-120);
  await page.keyboard.press('Home');await page.keyboard.press('Enter');
  await expect(selectors.nth(0)).toHaveValue('0');
  await clickObserved('q_export_format_csv',-120);
  await page.keyboard.press('End');await page.keyboard.press('Enter');
  await expect(selectors.nth(1)).toHaveValue('xlsx');
  await observeExport('q_export_xlsx0');
  console.log('RAPID_EXPORT_TARGETS_PASS current_csv=true historical_xlsx=true trusted_wheel_up=true initial_section_top='+Math.round(beforeExport.top)+' initial_section_bottom='+Math.round(beforeExport.bottom));
  expect(gate.audit.proposals.map(p=>p.operation)).toEqual(['autopilot','autopilot','undo','restore']);
  expect(gate.audit.commits).toHaveLength(3);
  expect(gate.audit.blockedWrites).toEqual([]);
  expect(gate.audit.unexpectedReads).toEqual([]);
  expect(gate.audit.blockedOrigins).toEqual([]);
  expect(gate.outstanding()).toEqual({proposal:null,receipt:null});

  // A new actual backend process must recover the approval log and each immutable
  // version. Restart only the child owned by this disposable test.
  if(!owned)throw Error('Missing owned backend process');
  const prior=owned;await stopDisposableBackend(prior);owned=null;
  owned=await startDisposableBackend();
  expect(owned.pid).not.toBe(prior.pid);
  const h4=await history(request,pid);
  expect(h4).toEqual(h3);
  const after=await preview(request,pid,3);
  expect(after.rows[2].original.Segment).toBe(' North ');
  expect(after.rows[2].working.Segment).toBe('North');
  const v0=await request.get(`${API}/api/projects/${pid}/quality/preview?offset=0&limit=10&expected_version=0`);
  expect(v0.status()).toBe(409); // Preview protects the active working version.
  const qRestart=await request.get(`${API}/api/projects/${pid}/quality`);
  expect(qRestart.status()).toBe(200);
  expect((await qRestart.json()).version).toBe(3);
  assertOriginalBytes(pid,3);
  console.log('RAPID_QUALITY_HTTP_PASS ui_import=true shared_observer=true cancel=true direct_refusal=true replay_refusal=true approve=true undo=true restore=true restart=true original_bytes_unchanged=true');
});
