import {expect,test} from '@playwright/test';
import type {BrowserContext,Route} from '@playwright/test';
import {dragWorkspaceTab,prepareWorkspaceTabDrag} from './p4-drag-workspace-tab.mjs';

const UI_ORIGIN='http://127.0.0.1:5187';
const API_ORIGIN=UI_ORIGIN;
const TEST_PROJECT='playwright-synthetic-project';
const TEST_PROJECT_B='playwright-synthetic-second-project';

// All data in this test are invented. No CSV file or real PilotODIN project
// is read. The browser is given an empty, temporary storage context.
const profile={
  filename:'synthetic_browser_fixture.csv',
  rows:2,
  columns_count:2,
  missing_cells:0,
  duplicate_rows:0,
  columns:[
    {name:'fraud_reported',kind:'categorical',missing:0,missing_pct:0,unique:2,
     identifier_risk:false,leakage_risk:false,sample_values:['N','Y']},
    {name:'amount',kind:'numeric',missing:0,missing_pct:0,unique:2,
     identifier_risk:false,leakage_risk:false,sample_values:[10,20]},
  ],
  preview:[{fraud_reported:'N',amount:10},{fraud_reported:'Y',amount:20}],
  target_candidates:['fraud_reported'],
  warnings:[],
  summary:'Synthetic browser regression fixture. No real dataset was loaded.',
  summary_source:'test fixture',
  guidance:[],
};
const syntheticProject={
  id:TEST_PROJECT,
  name:'synthetic_browser_fixture',
  filename:profile.filename,
  profile,
  experiments:[],
};
const secondProfile={...profile,filename:'synthetic_second_fixture.csv'};
const IMPORT_FILENAME='pilotodin_e2e_import.csv';
const IMPORT_CONTENT='fraud_reported,amount\nN,10\nY,20\n';
const importedProfile={...secondProfile,filename:IMPORT_FILENAME};
const importedProject={
  id:TEST_PROJECT_B,name:'pilotodin_e2e_import',
  filename:IMPORT_FILENAME,profile:importedProfile,experiments:[],
};
const syntheticSecondProject={
  id:TEST_PROJECT_B,
  name:'synthetic_second_fixture',
  filename:secondProfile.filename,
  profile:secondProfile,
  experiments:[],
};

type NetworkAudit={writes:string[]; unexpectedReads:string[]; blockedOrigins:string[]; stubbedFontStylesheets:string[]; readOnlyCalculations:string[]; syntheticImports:string[]};

/** Fail closed: only the dedicated Vite origin is allowed onto the network.
 * Every API response comes from this handler, never a real backend.
 * Unrecognised requests return a synthetic 404 and are recorded.
 */
async function installIsolatedAPI(context:BrowserContext,withProject:boolean,withSecondProject=false,withImport=false,withColumnInvestigation=false):Promise<NetworkAudit>{
  const audit:NetworkAudit={writes:[],unexpectedReads:[],blockedOrigins:[],stubbedFontStylesheets:[],readOnlyCalculations:[],syntheticImports:[]};
  // A real upload is impossible in this isolated browser. The opt-in import
  // adds only an in-memory B fixture after a strict multipart payload check.
  let imported=false;
  await context.route('**/*',async(route:Route)=>{
    const req=route.request();
    const url=new URL(req.url());
    if(url.origin===UI_ORIGIN&&url.pathname!=='/api'&&!url.pathname.startsWith('/api/')){
      // Vite only serves assets: refuse and audit accidental UI-origin writes.
      if(req.method()!=='GET'&&req.method()!=='HEAD'){
        audit.writes.push(req.method()+' '+url.pathname+' [frontend-origin]');
        await route.fulfill({status:403,json:{detail:'E2E fixture blocks frontend-origin writes'}});
        return;
      }
      await route.continue();
      return;
    }
    // The production stylesheet currently imports Inter/Manrope from Google.
    // Offline E2E never contacts that host: serve an empty, test-owned CSS
    // response only for the exact known font request. Browser falls back to
    // installed system fonts; other external requests remain blocked/audited.
    const families=url.searchParams.getAll('family');
    if(req.method()==='GET'
      &&url.origin==='https://fonts.googleapis.com'
      &&url.pathname==='/css2'
      &&families.length===2
      &&families[0]==='Inter:wght@400;450;500;550;600;650;700;750;800'
      &&families[1]==='Manrope:wght@500;600;650;700;750;800'
      &&url.searchParams.get('display')==='swap'
      &&[...url.searchParams.keys()].length===3){
      audit.stubbedFontStylesheets.push('GET '+url.origin+url.pathname);
      await route.fulfill({status:200,contentType:'text/css; charset=utf-8',
        body:'/* Isolated PilotODIN E2E: use system font fallback; no external request. */'});
      return;
    }
    if(url.origin!==API_ORIGIN||!url.pathname.startsWith('/api/')){
      // Block AND record unexpected origins/paths, including cloud requests.
      audit.blockedOrigins.push(req.method()+' '+url.origin+url.pathname);
      await route.abort('blockedbyclient');
      return;
    }
    const pathname=url.pathname.slice('/api'.length);
    if(req.method()!=='OPTIONS'&&req.headers()['x-pilotodin-dev-request']!=='1'){
      audit.blockedOrigins.push(req.method()+' '+url.origin+url.pathname+' [fixture marker]');
      await route.fulfill({status:403,json:{detail:'Explicit synthetic API marker required'}});
      return;
    }
    // This opt-in route simulates the frontend's actual multipart upload to a
    // SECOND fake project. No request is ever forwarded to a real backend. No local
    // CSV is created, and even the test's synthetic import bytes are bounded.
    if(req.method()==='POST'&&pathname==='/projects'&&withProject&&withImport){
      const contentType=req.headers()['content-type']??'';
      const boundary=contentType.match(/^multipart\/form-data; boundary=([A-Za-z0-9_-]{8,100})$/)?.[1];
      const expected=boundary
        ?'--'+boundary+'\r\nContent-Disposition: form-data; name="file"; filename="'+IMPORT_FILENAME
          +'"\r\nContent-Type: text/csv\r\n\r\n'+IMPORT_CONTENT+'\r\n--'+boundary+'--\r\n'
        :'';
      if(!imported&&expected&&req.postData()===expected&&url.search===''){
        imported=true;
        audit.syntheticImports.push('POST /projects [exact synthetic multipart only]');
        await route.fulfill({status:200,headers:{'access-control-allow-origin':UI_ORIGIN},
          json:{id:TEST_PROJECT_B,name:importedProject.name,profile:importedProfile}});
        return;
      }
      // Unexpected extra fields, repeated uploads and changed bytes fail
      // closed through the existing POST rejection/audit below.
    }
    // Retain the historical narrow synthetic preflight contract as a direct
    // negative/positive handler check. Same-origin browser requests need no
    // CORS preflight and neither OPTIONS nor POST reaches a real backend.
    if(req.method()==='OPTIONS'&&withProject
      &&pathname===`/projects/${TEST_PROJECT}/explore/workbench`
      &&url.search===''){
      const headers=req.headers();
      const asked=(headers['access-control-request-headers']??'').toLowerCase()
        .split(',').map(value=>value.trim()).filter(Boolean);
      if(headers.origin===UI_ORIGIN
        &&headers['access-control-request-method']==='POST'
        &&asked.length===1&&asked[0]==='content-type'){
        await route.fulfill({status:204,headers:{
          'access-control-allow-origin':UI_ORIGIN,
          'access-control-allow-methods':'POST',
          'access-control-allow-headers':'content-type',
        }});
        return;
      }
    }
    // Explore's workbench is a POST transport for read-only calculations.
    // Whitelist one exact, synthetic, schema-validated request only. Nothing
    // reaches the backend: even permitted calculations are locally fulfilled.
    if(req.method()==='POST'&&withProject
      &&pathname===`/projects/${TEST_PROJECT}/explore/workbench`
      &&url.search===''){
      let input:unknown=null;
      try{input=req.postDataJSON()}catch{/* reject malformed JSON below */}
      const body=input&&typeof input==='object'&&!Array.isArray(input)
        ?input as Record<string,unknown>:null;
      const keys=['expected_version','filters','x','y','kind',
        'aggregation','bins','correlation_method','color_by'];
      const valid=!!body&&Object.keys(body).length===keys.length
        &&keys.every(key=>Object.hasOwn(body,key))
        &&body.expected_version===0
        &&Array.isArray(body.filters)&&body.filters.length===0
        &&(body.x==='fraud_reported'||body.x==='amount')
        &&(body.y===null||body.y==='amount')
        &&body.kind==='auto'&&body.aggregation==='mean'
        &&body.bins===16&&body.correlation_method==='pearson'
        &&body.color_by===null;
      if(valid){
        audit.readOnlyCalculations.push('POST '+pathname);
        await route.fulfill({status:200,headers:{'access-control-allow-origin':UI_ORIGIN},
          json:{version:0,total_rows:2,filtered_rows:2,filter_count:0,
            overview:{version:0,rows:2,missing_cells:0,exact_duplicates:0,
              columns:[{name:'fraud_reported',kind:'categorical',unique:2,missing:0,missing_pct:0},
                {name:'amount',kind:'numeric',unique:2,missing:0,missing_pct:0,min:10,max:20,mean:15,median:15}]},
            chart:{version:0,type:'bar',x:body!.x,y:body!.y,aggregation:'mean',
              data:[{label:'N',value:10},{label:'Y',value:20}],
              sampled:false,note:'Synthetic chart: no real data analysed.'},
            chart_message:'',
            correlation:{version:0,method:'pearson',columns:[],cells:[],
              note:'Synthetic dataset has fewer than three records.'},
            note:'Synthetic read-only workbench response; no real backend contacted.'}});
        return;
      }
    }
    if(req.method()!=='GET'){
      audit.writes.push(req.method()+' '+pathname);
      await route.fulfill({status:403,json:{detail:'E2E fixture blocks all unapproved writes'}});
      return;
    }
    let result:unknown;
    if(pathname==='/projects'){
      result=withProject?[{id:TEST_PROJECT,name:syntheticProject.name,filename:syntheticProject.filename},
        ...((withSecondProject||imported)?[{
          id:TEST_PROJECT_B,
          name:imported?importedProject.name:syntheticSecondProject.name,
          filename:imported?importedProject.filename:syntheticSecondProject.filename,
        }]:[])]:[];
    }else if(pathname==='/ai/settings'){
      result={cloud_enabled:false,share_aggregates:false,auto_insights:false,providers:[]};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}`){
      result=syntheticProject;
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/live-profile`){
      result={version:0,profile};
    // The second fixture exists only when the new P1 project-switch test
    // explicitly opts into it. It is never a real owner dataset.
    }else if(withProject&&(withSecondProject||imported)&&pathname===`/projects/${TEST_PROJECT_B}`){
      result=imported?importedProject:syntheticSecondProject;
    }else if(withProject&&(withSecondProject||imported)&&pathname===`/projects/${TEST_PROJECT_B}/live-profile`){
      result={version:0,profile:imported?importedProfile:secondProfile};
    // Opt-in only for the actual drag Your Data into Prepare browser scenario.
    // Column dictionary reads are synthetic, version-0, and never leave this
    // isolated browser. No other project's columns or semantic endpoints pass.
    }else if(withProject&&withColumnInvestigation&&
      pathname===`/projects/${TEST_PROJECT}/columns/overview`&&url.search===''){
      result={version:0,rows:2,column_count:2,note:'Synthetic field summary, no real dataset',
        role_counts:{candidate_target:1,numeric_feature:1},
        columns:[
         {name:'fraud_reported',dtype:'object',role:'candidate_target',
          role_explanation:'Synthetic label; not business approved',rows:2,non_null:2,
          missing:0,missing_pct:0,unique:2,unique_pct:100,
          identifier_candidate:false,warnings:[]},
         {name:'amount',dtype:'int64',role:'numeric_feature',
          role_explanation:'Synthetic numeric observation',rows:2,non_null:2,
          missing:0,missing_pct:0,unique:2,unique_pct:100,
          identifier_candidate:false,warnings:[]},
        ]};
    }else if(withProject&&withColumnInvestigation&&
      pathname===`/projects/${TEST_PROJECT}/columns/detail`&&
      url.search==='?name=fraud_reported&expected_version=0'){
      result={version:0,name:'fraud_reported',dtype:'object',role:'candidate_target',
        role_explanation:'Synthetic label; not business approved',rows:2,non_null:2,
        missing:0,missing_pct:0,unique:2,unique_pct:100,
        identifier_candidate:false,warnings:[],examples:['N','Y'],
        sample_rows:[{row_number:1,value:'N',missing:false},
          {row_number:2,value:'Y',missing:false}],statistics:null,
        distribution:[{value:'N',count:1,pct:50},{value:'Y',count:1,pct:50}],
        invalid_or_nonfinite:0,sample_note:'Synthetic sample',distribution_note:'Synthetic counts'};
    }else if(withProject&&withColumnInvestigation&&
      pathname===`/projects/${TEST_PROJECT}/semantics`&&url.search==='?expected_version=0'){
      result={version:0,rows:2,columns_examined:2,columns_total:2,
        domain:{state:'unknown',label:null,evidence_columns:[],reason:'Not verified'},
        grain:{state:'unknown',identifier_column:null,reason:'Not verified'},
        fields:[],observed:'Synthetic summary',inferred:'Unverified',
        unknown:'Owner decision required.',note:'Isolated local fixture',user_context:null};
    }else if(withProject&&withColumnInvestigation&&
      pathname===`/projects/${TEST_PROJECT}/semantic-reviews`&&url.search==='?expected_version=0'){
      result={version:0,candidates:[],note:'Synthetic, no saved reviews'};
    }else if(withProject&&withImport&&imported&&pathname===`/projects/${TEST_PROJECT_B}/quality`){
      result={project_id:TEST_PROJECT_B,version:0,rows:2,columns:2,
        summary:{issues:0,automatic_available:0,review_required:0,information:0,applied_actions:0},issues:[]};
    }else if(withProject&&withImport&&imported&&pathname===`/projects/${TEST_PROJECT_B}/quality/history`){
      result={current_version:0,
        versions:[{version:0,event:'initial',created_at:'2026-11-03T00:00:00',details:{}}],
        actions:[]};
    }else if(withProject&&withImport&&imported&&pathname===`/projects/${TEST_PROJECT_B}/quality/preview`){
      result={version:0,total_matching_rows:2,offset:0,limit:12,rows:[]};
    }else if(withProject&&withImport&&imported
      &&pathname===`/projects/${TEST_PROJECT_B}/preparation`&&url.search==='?target=fraud_reported&expected_version=0'){
      result={quality_version:0,task:'classification',target:'fraud_reported',available_features:['amount'],
        recommend_exclude:[],feature_audit:[],high_risk_features:[],
        missing_targets:0,transformations:[],warnings:[]};
    }else if(withProject&&withImport&&imported
      &&pathname===`/projects/${TEST_PROJECT_B}/features`&&url.search==='?target=fraud_reported&expected_version=0'){
      result={version:0,features:[]};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/quality`){
      result={project_id:TEST_PROJECT,version:0,rows:2,columns:2,
        summary:{issues:0,automatic_available:0,review_required:0,information:0,applied_actions:0},
        issues:[]};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/quality/history`){
      result={current_version:0,
        versions:[{version:0,event:'initial',created_at:'2026-10-28T00:00:00',details:{}}],
        actions:[]};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/quality/preview`){
      result={version:0,total_matching_rows:2,offset:0,limit:12,rows:[]};
    // P4-12: synthetic selected columns are absent from these intentionally
    // empty lists. Allow only exact version-pinned GETs for the test field.
    }else if(withProject&&(
       pathname===`/projects/${TEST_PROJECT}/target-opportunities/inspect`||
       ((withSecondProject||imported)&&
        pathname===`/projects/${TEST_PROJECT_B}/target-opportunities/inspect`)
      )&&url.search==='?expected_version=0&column=fraud_reported'){
      const id=pathname.startsWith(`/projects/${TEST_PROJECT_B}/`)
        ?TEST_PROJECT_B:TEST_PROJECT;
      result={project_id:id,version:0,column:'fraud_reported',
       inspection_scope:'single_manual_column_not_ranked_or_approved',
       name_hint:'supported_outcome_name',training_authorised:false,
       resource_review:{
        scope:'bounded_single_column_structural_observations',
        rows_examined:2,total_rows:2,columns_examined:2,total_columns:2,
        predictor_columns_examined:1,total_predictor_columns:1,
        row_limit:5000,predictor_column_limit:32,truncated:false,
        interpretation:'Full test-only structural scan; no training approval.',
       },
       note:'Synthetic test response, not actual label verification',
       candidate:{column:'fraud_reported',quality_version:0,
        technical_status:'blocked',task_hypothesis:null,
        labelled_rows:2,missing_labels:0,
        blockers:['Local modelling requires at least 30 labelled rows.'],
        safe_to_train_automatically:false}};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/target-opportunities`){
      result={version:0,ranking_basis:'Synthetic test, no real target ranking',
        suggestions:[],blocked_examples:[],eligible_count:0,blocked_count:0,
        abstained:true,abstention_reason:'No business objective verified for test-only data',
        business_context_state:'unverified',note:'Synthetic browser fixture',privacy:'No user data'};
    // Prepare mounts TargetOpportunities as soon as verified B is displayed.
    // Only this exact second-project read at the expected dataset version is
    // part of the approved A-to-B switch. All other B routes stay fail-closed.
    }else if(withProject&&(withSecondProject||imported)
      &&pathname===`/projects/${TEST_PROJECT_B}/target-opportunities`
      &&url.search==='?expected_version=0'){
      result={version:0,ranking_basis:'Synthetic second-project label screening, not target approval',
        suggestions:[],blocked_examples:[],eligible_count:0,blocked_count:0,
        abstained:true,abstention_reason:'No business objective verified for synthetic B',
        business_context_state:'unverified',note:'Synthetic second-project fixture only',privacy:'No user data'};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/features`
      &&url.search==='?target=fraud_reported&expected_version=0'){
      result={version:0,features:[]};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/preparation`
      &&url.search==='?target=fraud_reported&expected_version=0'){
      result={quality_version:0,task:'classification',target:'fraud_reported',available_features:['amount'],
        recommend_exclude:[],feature_audit:[],high_risk_features:[],
        missing_targets:0,transformations:[],warnings:[]};
    // The Explore UI mounts multiple read-only panels, even for history-only
    // navigation. Match the local backend's response shapes and data version.
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/explore/bootstrap`
      &&url.search==='?expected_version=0'){
      result={project_id:TEST_PROJECT,version:0,
        overview:{version:0,rows:2,missing_cells:0,exact_duplicates:0,source:'synthetic_test_fixture',
          columns:[{name:'fraud_reported',kind:'categorical',unique:2,missing:0,missing_pct:0},
            {name:'amount',kind:'numeric',unique:2,missing:0,missing_pct:0,min:10,max:20,mean:15,median:15}]},
        insights:{version:0,findings:[],method:'deterministic_descriptive_rules'},
        recommended:{version:0,recommendations:[]},
        filter_catalog:{version:0,max_filters:4,
          columns:[{name:'fraud_reported',kind:'categorical',options:['N','Y'],missing:0},
            {name:'amount',kind:'numeric',min:10,max:20,missing:0}],
          note:'Test-owned filter catalogue; no data changes.'}};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/explore/overview`){
      result={version:0,rows:2,missing_cells:0,exact_duplicates:0,source:'synthetic_test_fixture',
        columns:[{name:'fraud_reported',kind:'categorical',unique:2,missing:0,missing_pct:0},
          {name:'amount',kind:'numeric',unique:2,missing:0,missing_pct:0,
            min:10,max:20,mean:15,median:15}]};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/explore/insights`){
      result={version:0,findings:[],method:'deterministic_descriptive_rules'};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/explore/recommended`){
      result={version:0,recommendations:[]};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/explore/filter-options`){
      result={version:0,max_filters:4,
        columns:[{name:'fraud_reported',kind:'categorical',options:['N','Y'],missing:0},
          {name:'amount',kind:'numeric',min:10,max:20,missing:0}],
        note:'Test-owned filter catalogue; no data changes.'};
    }else if(withProject&&pathname===`/projects/${TEST_PROJECT}/explore/saved`){
      result=[];
    }else{
      // Preserve the query string in diagnostics: a wrong version/target is
      // not the same request as the explicitly accepted read-only endpoint.
      audit.unexpectedReads.push(pathname+url.search);
      await route.fulfill({status:404,headers:{'access-control-allow-origin':UI_ORIGIN},
        json:{detail:'Unmocked read in isolated E2E fixture'}});
      return;
    }
    await route.fulfill({
      status:200,
      headers:{'access-control-allow-origin':UI_ORIGIN},
      json:result,
    });
  });
  return audit;
}

test('empty project catalogue displays safe onboarding and disables import without a file',async({page,context})=>{
  const audit=await installIsolatedAPI(context,false);
  await page.goto('/#/studio/overview');

  await expect(page.getByRole('heading',{name:/Turn raw data into/i})).toBeVisible();
  await expect(page.getByRole('button',{name:'Analyse dataset'})).toBeDisabled();
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue('');
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('edited Prepare dock rejects a new import before any backend POST',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['quality','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
    localStorage.setItem('pilotodin-dock-layout-v2-'+id,
      JSON.stringify({schema:2,secondary:'prepare',side:'right',fraction:0.39}));
  },TEST_PROJECT);
  await page.goto('/#/studio/quality');

  await expect(page.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  const target=page.locator('.po-secondary-pane').getByRole('combobox',{name:/target variable/i});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');

  await page.getByRole('button',{name:'New project: import dataset'}).click();
  await expect(page.getByRole('tab',{name:'Home'})).toHaveAttribute('aria-selected','true');

  // In-memory file; never writes a CSV to disk or calls the real Python API.
  await page.locator('.po-primary-pane input[type="file"]').setInputFiles({
    name:'synthetic_upload.csv',mimeType:'text/csv',
    buffer:Buffer.from('amount,fraud_reported\n10,N\n20,Y\n'),
  });
  await expect(page.getByText('synthetic_upload.csv',{exact:true})).toBeVisible();

  const dialogs:string[]=[];
  page.once('dialog',async dialog=>{
    dialogs.push(dialog.message());
    await dialog.dismiss(); // Cancel; never approve an import.
  });
  await page.getByRole('button',{name:'Analyse dataset'}).click();

  expect(dialogs).toHaveLength(1);
  expect(dialogs[0]).toContain('You changed fields in the docked workspace');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  await expect(target).toHaveValue('fraud_reported');
  await expect(page.getByText('synthetic_upload.csv',{exact:true})).toBeVisible();
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('edited Prepare dock pauses when narrow and restores its unsaved target on widening',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  // Identical synthetic, project-scoped layout used by the accepted Cancel test.
  // No owner profile, CSV or backend is accessed.
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['quality','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
    localStorage.setItem('pilotodin-dock-layout-v2-'+id,
      JSON.stringify({schema:2,secondary:'prepare',side:'right',fraction:0.39}));
  },TEST_PROJECT);
  await page.goto('/#/studio/quality');

  const dock=page.locator('.po-secondary-pane');
  const target=dock.getByRole('combobox',{name:/target variable/i});
  await expect(page.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(dock).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');

  // At this width the split cannot fit two 300px analytical panes.
  // Hidden is intentional: it must keep the edited React form mounted,
  // exclude its inputs from focus, and not erase any draft content.
  await page.setViewportSize({width:680,height:900});
  await expect(page.getByText(/Edited docked fields are kept in memory while this view is narrow/)).toBeVisible();
  await expect(dock).toHaveCount(1);
  await expect(dock).toBeHidden();
  await expect(page.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();

  await page.setViewportSize({width:1440,height:900});
  await expect(dock).toBeVisible();
  await expect(dock.getByRole('combobox',{name:/target variable/i})).toHaveValue('fraud_reported');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  await expect(page.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('browser Back and Forward preserve an edited dock across unrelated routes',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  // All project and preference data are synthetic and scoped to the :5187 context.
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['quality','explore','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
    localStorage.setItem('pilotodin-dock-layout-v2-'+id,
      JSON.stringify({schema:2,secondary:'prepare',side:'right',fraction:0.39}));
  },TEST_PROJECT);
  await page.goto('/#/studio/quality');

  const primary=page.locator('.po-primary-pane');
  const dock=page.locator('.po-secondary-pane');
  const target=dock.getByRole('combobox',{name:/target variable/i});
  await expect(primary.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(dock).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');

  // An unrelated route must not promote/destroy the edited secondary pane.
  // This uses real browser hash history, not synthetic popstate dispatches.
  await page.evaluate(()=>{window.location.hash='#/studio/explore';});
  await expect(page).toHaveURL(/#\/studio\/explore$/);
  await expect(primary.getByRole('heading',{name:'Explore',exact:true})).toBeVisible();
  // Prove the Explore workbench finished its synthetic read-only calculation
  // before changing the hash again. A heading alone can render before data.
  await expect(primary.getByText('2 of 2 records',{exact:true})).toBeVisible();
  await expect(target).toHaveValue('fraud_reported');

  await page.goBack();
  await expect(page).toHaveURL(/#\/studio\/quality$/);
  await expect(primary.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(target).toHaveValue('fraud_reported');

  await page.goForward();
  await expect(page).toHaveURL(/#\/studio\/explore$/);
  await expect(primary.getByRole('heading',{name:'Explore',exact:true})).toBeVisible();
  await expect(target).toHaveValue('fraud_reported');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  // Explore calculated from the same synthetic version via an explicit
  // read-only endpoint. All other attempted POSTs remain blocked and audited.
  expect(audit.readOnlyCalculations.length).toBeGreaterThan(0);
  expect(audit.readOnlyCalculations.every(path=>path===
    `POST /projects/${TEST_PROJECT}/explore/workbench`)).toBe(true);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('cancelled dock promotion leaves no duplicate browser Back Forward history',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  // Synthetic project and split only; this test never reads a user dataset.
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,
      JSON.stringify(['quality','explore','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
    localStorage.setItem('pilotodin-dock-layout-v2-'+id,
      JSON.stringify({schema:2,secondary:'prepare',side:'right',fraction:0.39}));
  },TEST_PROJECT);
  await page.goto('/#/studio/quality');

  const primary=page.locator('.po-primary-pane');
  const dock=page.locator('.po-secondary-pane');
  const target=dock.getByRole('combobox',{name:/target variable/i});
  await expect(primary.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');

  // Establish one earlier accepted history entry that Back must reach.
  await page.evaluate(()=>{window.location.hash='#/studio/explore';});
  await expect(page).toHaveURL(/#\/studio\/explore$/);
  await expect(primary.getByRole('heading',{name:'Explore',exact:true})).toBeVisible();
  await expect(primary.getByText('2 of 2 records',{exact:true})).toBeVisible();

  const prompts:string[]=[];
  page.on('dialog',async dialog=>{
    prompts.push(dialog.message());
    await dialog.dismiss(); // Always Cancel: never permit destructive promotion.
  });
  // Direct URL changes, including browser history actions, must consult the
  // same memory-only edited-dock guard used by Studio and navigation tabs.
  await page.evaluate(()=>{window.location.hash='#/studio/prepare';});
  await expect.poll(()=>prompts.length).toBe(1);
  expect(prompts[0]).toContain('You changed fields in the docked workspace');
  await expect(page).toHaveURL(/#\/studio\/explore$/);
  await expect(primary.getByRole('heading',{name:'Explore',exact:true})).toBeVisible();
  await expect(dock).toBeVisible();
  await expect(target).toHaveValue('fraud_reported');

  // Cancel must not leave a phantom Prepare route OR an extra Explore history
  // entry requiring the user to press Back twice to reach prior Quality.
  await page.goBack();
  await expect(page,'Back after Cancel must reach the prior accepted Quality entry')
    .toHaveURL(/#\/studio\/quality$/);
  await expect(primary.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(target).toHaveValue('fraud_reported');

  await page.goForward();
  await expect(page).toHaveURL(/#\/studio\/explore$/);
  await expect(primary.getByRole('heading',{name:'Explore',exact:true})).toBeVisible();
  await expect(target).toHaveValue('fraud_reported');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  expect(prompts).toHaveLength(1);
  expect(audit.readOnlyCalculations.length).toBeGreaterThan(0);
  expect(audit.readOnlyCalculations.every(path=>path===
    `POST /projects/${TEST_PROJECT}/explore/workbench`)).toBe(true);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});
test('primary Prepare unsaved target requires Cancel protection before project switching',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true,true);
  // Two invented projects, an empty browser storage context, and only mocked API.
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');

  const primary=page.locator('.po-primary-pane');
  const target=primary.getByRole('combobox',{name:/target variable/i});
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  await expect(target).toBeVisible();
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');

  const prompts:string[]=[];
  page.on('dialog',async dialog=>{
    prompts.push(dialog.message());
    await dialog.dismiss(); // Always Cancel: no permission to discard primary edits.
  });
  await switcher.selectOption(TEST_PROJECT_B);
  await expect.poll(()=>prompts.length,{
    message:'An edited primary Prepare target needs consent BEFORE switching projects',
  }).toBe(1);
  expect(prompts[0]).toMatch(/changed|unsaved|discard/i);
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await expect(primary.getByRole('combobox',{name:/target variable/i}))
    .toHaveValue('fraud_reported');
  await expect(page).toHaveURL(/#\/studio\/prepare$/);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});
test('cross-tab project selection Cancel preserves an edited primary Prepare draft',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  const target=page.locator('.po-primary-pane').getByRole('combobox',{name:/target variable/i});
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await expect(switcher).toHaveValue(TEST_PROJECT);

  // Same isolated browser context and origin: only B writes the shared key.
  // A should reject the storage event without writing B's choice back to A.
  const other=await context.newPage();
  let reportRequestSeen:()=>void=()=>{};
  const requestStarted=new Promise<void>(resolve=>{reportRequestSeen=resolve;});
  let releaseOldProfile:()=>void=()=>{};
  const oldProfileGate=new Promise<void>(resolve=>{releaseOldProfile=resolve;});
  await other.route('**/api/projects/playwright-synthetic-project/live-profile',async route=>{
    if(route.request().method()!=='GET')throw new Error('Only the test-owned profile GET may be delayed');
    reportRequestSeen();
    await oldProfileGate;
    await route.fulfill({status:200,
      headers:{'access-control-allow-origin':UI_ORIGIN},
      json:{version:0,profile}});
  });
  await other.goto('/#/studio/quality');
  await requestStarted; // A's older project load is now deliberately in flight.
  const prompts:string[]=[];
  page.on('dialog',async dialog=>{
    prompts.push(dialog.message());
    await dialog.dismiss();
  });
  await other.evaluate((id:string)=>localStorage.setItem('pilotodin-current',id),TEST_PROJECT_B);
  await expect.poll(()=>prompts.length,{
    message:'Cross-tab selection must warn before losing an edited primary draft',
  }).toBe(1);
  expect(prompts[0]).toMatch(/primary workspace.*Switching projects may discard/i);
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  await expect(target).toHaveValue('fraud_reported');
  await expect(page).toHaveURL(/#\/studio\/prepare$/);
  await expect(page.getByText(/Another tab selected a different project/)).toBeVisible();
  // Complete B-tab's stale A profile read only after the cross-tab B selection.
  // Its delayed success must not steal the shared selection back from project B.
  const delayedResponse=other.waitForResponse(response=>
    response.url().endsWith(`/api/projects/${TEST_PROJECT}/live-profile`)
      &&response.status()===200);
  releaseOldProfile();
  await delayedResponse; // An actual stale GET response, not just a queued release.
  await expect.poll(async()=>other.evaluate(()=>localStorage.getItem('pilotodin-current')))
    .toBe(TEST_PROJECT_B);
  // Let the browser process the completed mock response and related state effects.
  await other.evaluate(()=>new Promise<void>(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
  expect(await other.evaluate(()=>localStorage.getItem('pilotodin-current'))).toBe(TEST_PROJECT_B);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('approved cross-tab project read failure preserves primary Prepare without stealing storage',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  const primary=page.locator('.po-primary-pane');
  const target=primary.getByRole('combobox',{name:/target variable/i});
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await expect(switcher).toHaveValue(TEST_PROJECT);

  // Only A's requested B profile read fails. The synthetic project catalogue
  // and B's other-tab reads still work. There is no real HTTP backend.
  await page.route('**/api/projects/playwright-synthetic-second-project/live-profile',async route=>{
    if(route.request().method()!=='GET')throw new Error('Only synthetic profile GET failure is allowed');
    await route.fulfill({status:503,
      headers:{'access-control-allow-origin':UI_ORIGIN},
      json:{detail:'Synthetic project profile temporarily unavailable'}});
  });
  const other=await context.newPage();
  // Both tabs share project A's persisted active Prepare stage. Matching the
  // restored stage avoids requiring an unrelated Quality navigation before
  // this test exercises the approved B read failure.
  await other.goto('/#/studio/prepare');
  await expect(other.getByRole('combobox',{name:'Switch project'}))
    .toHaveValue(TEST_PROJECT);
  await expect(other.locator('.po-primary-pane')
    .getByRole('combobox',{name:/target variable/i})).toBeVisible();

  const prompts:string[]=[];
  page.on('dialog',async dialog=>{
    prompts.push(dialog.message());
    await dialog.accept(); // Approved attempt, not an approval for any API write.
  });
  await other.evaluate((id:string)=>localStorage.setItem('pilotodin-current',id),TEST_PROJECT_B);
  await expect.poll(()=>prompts.length).toBe(1);
  expect(prompts[0]).toMatch(/primary workspace.*Switching projects may discard/i);
  // Approval authorises a read; failure must NOT unmount the edited A workspace.
  await expect(page.getByText(/The other tab selected a project that could not be opened here/))
    .toBeVisible();
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await expect(target).toHaveValue('fraud_reported');
  await expect(page).toHaveURL(/#\/studio\/prepare$/);
  expect(await other.evaluate(()=>localStorage.getItem('pilotodin-current'))).toBe(TEST_PROJECT_B);
  expect(prompts).toHaveLength(1);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('approved cross-tab successful project load avoids duplicate failing profile request',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  const primary=page.locator('.po-primary-pane');
  const target=primary.getByRole('combobox',{name:/target variable/i});
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await expect(switcher).toHaveValue(TEST_PROJECT);

  // The first B profile request succeeds using the isolated response contract.
  // Any subsequent B profile GET gets a synthetic 503. No actual API is reached.
  let profileReads=0;
  await page.route('**/api/projects/playwright-synthetic-second-project/live-profile',async route=>{
    if(route.request().method()!=='GET')
      throw new Error('Only synthetic second-project profile reads are permitted');
    profileReads++;
    if(profileReads===1){await route.fallback();return;}
    await route.fulfill({status:503,headers:{'access-control-allow-origin':UI_ORIGIN},
      json:{detail:'Synthetic duplicate profile GET refused'}});
  });
  const other=await context.newPage();
  // Both tabs share the saved active stage for synthetic project A. The first
  // tab persisted Prepare, so do not demand Quality before switching B.
  // Confirm B's selecting tab is actually mounted on the same fake A project.
  await other.goto('/#/studio/prepare');
  await expect(other.getByRole('combobox',{name:'Switch project'}))
    .toHaveValue(TEST_PROJECT);
  await expect(other.locator('.po-primary-pane')
    .getByRole('combobox',{name:/target variable/i})).toBeVisible();

  const prompts:string[]=[];
  page.on('dialog',async dialog=>{
    prompts.push(dialog.message());
    await dialog.accept(); // Approve only the read-only project selection.
  });
  const firstBProfile=page.waitForResponse(response=>
    response.url().endsWith(`/api/projects/${TEST_PROJECT_B}/live-profile`)
      &&response.status()===200);
  // A valid B Prepare mount also performs a scoped target-opportunities GET.
  // Confirm the B fixture actually serves it with 200, not an audited 404.
  const bOpportunities=page.waitForResponse(response=>{
    const url=new URL(response.url());
    return url.origin===API_ORIGIN
      &&url.pathname===`/api/projects/${TEST_PROJECT_B}/target-opportunities`
      &&url.search==='?expected_version=0';
  });
  await other.evaluate((id:string)=>localStorage.setItem('pilotodin-current',id),TEST_PROJECT_B);
  await firstBProfile;
  expect((await bOpportunities).status()).toBe(200);
  await expect.poll(()=>prompts.length).toBe(1);
  await expect(switcher).toHaveValue(TEST_PROJECT_B);
  // Allow App/shell state changes and mount effects to settle after first success.
  await page.evaluate(()=>new Promise<void>(resolve=>
    requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
  expect(profileReads).toBe(1);
  // UnifiedShell deliberately hides the legacy Studio sidebar and its
  // 'Choose project' control. Verify project B in the VISIBLE primary content,
  // rather than querying a hidden control excluded by accessibility roles.
  await expect(primary.locator('.heading .eyebrow'))
    .toHaveText('PROJECT / '+syntheticSecondProject.name.toUpperCase());
  await expect(primary.getByRole('combobox',{name:/target variable/i})).toHaveValue('');
  await expect(page).toHaveURL(/#\/studio\/prepare$/);
  expect(await other.evaluate(()=>localStorage.getItem('pilotodin-current'))).toBe(TEST_PROJECT_B);
  expect(prompts).toHaveLength(1);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('approved same-tab global project read failure preserves edited primary Prepare',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');

  const primary=page.locator('.po-primary-pane');
  const target=primary.getByRole('combobox',{name:/target variable/i});
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await expect(switcher).toHaveValue(TEST_PROJECT);
  const prompts:string[]=[];
  page.on('dialog',async dialog=>{
    prompts.push(dialog.message());
    await dialog.accept(); // Explicitly approve the read attempt only.
  });
  // Never reach a real backend. Project B is in the synthetic catalogue, but
  // opening B cannot succeed because the synthetic profile GET returns 503.
  let failedBProfileReads=0;
  await page.route('**/api/projects/playwright-synthetic-second-project/live-profile',async route=>{
    if(route.request().method()!=='GET')throw new Error('Read-only B profile failure only');
    failedBProfileReads++;
    await route.fulfill({status:503,headers:{'access-control-allow-origin':UI_ORIGIN},
      json:{detail:'Synthetic direct chooser B profile read failed'}});
  });
  const failedB=page.waitForResponse(response=>
    response.url().endsWith(`/api/projects/${TEST_PROJECT_B}/live-profile`)
      &&response.status()===503);
  await switcher.selectOption(TEST_PROJECT_B);
  await failedB;
  await expect.poll(()=>prompts.length).toBe(1);
  // Permission to attempt loading B is not consent to discard A if B fails.
  // No provisional B identity may replace the still-edited A workspace.
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await expect(primary.locator('.heading .eyebrow'))
    .toHaveText('PROJECT / '+syntheticProject.name.toUpperCase());
  await expect(target).toHaveValue('fraud_reported');
  await expect(page).toHaveURL(/#\/studio\/prepare$/);
  expect(await page.evaluate(()=>localStorage.getItem('pilotodin-current')))
    .toBe(TEST_PROJECT);
  expect(failedBProfileReads).toBe(1);
  expect(prompts).toHaveLength(1);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('approved same-tab global project load commits B only after verified GETs',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  const primary=page.locator('.po-primary-pane');
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  const target=primary.getByRole('combobox',{name:/target variable/i});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await expect(switcher).toHaveValue(TEST_PROJECT);

  let bProfileReads=0;
  await page.route('**/api/projects/playwright-synthetic-second-project/live-profile',async route=>{
    if(route.request().method()!=='GET')throw new Error('Read-only synthetic B profile only');
    bProfileReads++;
    if(bProfileReads===1){await route.fallback();return;}
    await route.fulfill({status:503,headers:{'access-control-allow-origin':UI_ORIGIN},
      json:{detail:'Synthetic unexpected second B profile GET'}});
  });
  const prompts:string[]=[];
  page.on('dialog',async dialog=>{
    prompts.push(dialog.message());
    await dialog.accept();
  });
  const bRead=page.waitForResponse(response=>
    response.url().endsWith(`/api/projects/${TEST_PROJECT_B}/live-profile`)
      &&response.status()===200);
  const bOpportunities=page.waitForResponse(response=>{
    const url=new URL(response.url());
    return url.origin===API_ORIGIN&&
      url.pathname===`/api/projects/${TEST_PROJECT_B}/target-opportunities`&&
      url.search==='?expected_version=0';
  });
  await switcher.selectOption(TEST_PROJECT_B);
  await bRead;
  expect((await bOpportunities).status()).toBe(200);
  await expect(switcher).toHaveValue(TEST_PROJECT_B);
  await expect(primary.locator('.heading .eyebrow'))
    .toHaveText('PROJECT / '+syntheticSecondProject.name.toUpperCase());
  await expect(target).toHaveValue('');
  await expect(page).toHaveURL(/#\/studio\/prepare$/);
  expect(await page.evaluate(()=>localStorage.getItem('pilotodin-current'))).toBe(TEST_PROJECT_B);
  expect(prompts).toHaveLength(1);
  expect(bProfileReads).toBe(1);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});


test('edited primary Prepare requests an unload warning but untouched workspace does not',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  const target=page.locator('.po-primary-pane').getByRole('combobox',{name:/target variable/i});
  await expect(target).toBeVisible();
  const needsWarning=()=>page.evaluate(()=>{
    const event=new Event('beforeunload',{cancelable:true});
    window.dispatchEvent(event);
    return event.defaultPrevented;
  });
  expect(await needsWarning()).toBe(false);
  await target.selectOption('fraud_reported');
  expect(await needsWarning()).toBe(true);
  await expect(target).toHaveValue('fraud_reported');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('edited docked Prepare requests unload warning even while narrowed and paused',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['quality','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
    localStorage.setItem('pilotodin-dock-layout-v2-'+id,
      JSON.stringify({schema:2,secondary:'prepare',side:'right',fraction:0.39}));
  },TEST_PROJECT);
  await page.goto('/#/studio/quality');
  const dock=page.locator('.po-secondary-pane');
  const target=dock.getByRole('combobox',{name:/target variable/i});
  await expect(dock).toBeVisible();
  const needsWarning=()=>page.evaluate(()=>{
    const event=new Event('beforeunload',{cancelable:true});
    window.dispatchEvent(event);
    return event.defaultPrevented;
  });
  expect(await needsWarning()).toBe(false);
  await target.selectOption('fraud_reported');
  expect(await needsWarning()).toBe(true);
  await page.setViewportSize({width:680,height:900});
  await expect(dock).toBeHidden();
  await expect(page.getByText(/Edited docked fields are kept in memory while this view is narrow/)).toBeVisible();
  expect(await needsWarning()).toBe(true);
  await page.setViewportSize({width:1440,height:900});
  await expect(target).toHaveValue('fraud_reported');
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});


test('genuine primary Prepare reload Stay preserves draft and Leave discards only in-memory edit',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  const target=page.locator('.po-primary-pane').getByRole('combobox',{name:/target variable/i});
  await expect(target).toBeVisible();
  await target.click(); // Trusted user activation for genuine Chromium beforeunload.
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await page.evaluate(()=>document.documentElement.setAttribute('data-p1-document','original'));
  const trigger=async()=>{
    const prompt=page.waitForEvent('dialog');
    await page.evaluate(()=>{setTimeout(()=>window.location.reload(),0)});
    const dialog=await prompt;
    expect(dialog.type()).toBe('beforeunload');
    return dialog;
  };
  let dialog=await trigger();
  await dialog.dismiss(); // Stay: no navigation, no draft loss.
  await expect(target).toHaveValue('fraud_reported');
  expect(await page.evaluate(()=>
    document.documentElement.getAttribute('data-p1-document'))).toBe('original');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);

  dialog=await trigger();
  const navigated=page.waitForEvent('framenavigated',{
    predicate:frame=>frame===page.mainFrame()&&frame.url().includes('#/studio/prepare'),
  });
  await dialog.accept(); // Explicit Leave authorises a genuine document reload.
  await navigated;
  await expect(target).toBeVisible();
  await expect(target).toHaveValue('');
  expect(await page.evaluate(()=>
    document.documentElement.getAttribute('data-p1-document'))).toBeNull();
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  expect(await page.evaluate(()=>localStorage.getItem('pilotodin-current'))).toBe(TEST_PROJECT);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('genuine paused dock Prepare reload Stay retains edited values and project',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['quality','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
    localStorage.setItem('pilotodin-dock-layout-v2-'+id,
      JSON.stringify({schema:2,secondary:'prepare',side:'right',fraction:0.39}));
  },TEST_PROJECT);
  await page.goto('/#/studio/quality');
  const dock=page.locator('.po-secondary-pane');
  const target=dock.getByRole('combobox',{name:/target variable/i});
  await expect(dock).toBeVisible();
  await target.click();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await page.evaluate(()=>document.documentElement.setAttribute('data-p1-document','edited-dock'));
  await page.setViewportSize({width:680,height:900});
  await expect(dock).toBeHidden();
  await expect(page.getByText(/Edited docked fields are kept in memory while this view is narrow/)).toBeVisible();
  const pending=page.waitForEvent('dialog');
  await page.evaluate(()=>{setTimeout(()=>window.location.reload(),0)});
  const dialog=await pending;
  expect(dialog.type()).toBe('beforeunload');
  await dialog.dismiss();
  expect(await page.evaluate(()=>
    document.documentElement.getAttribute('data-p1-document'))).toBe('edited-dock');
  await expect(dock).toBeHidden();
  await page.setViewportSize({width:1440,height:900});
  await expect(dock).toBeVisible();
  await expect(target).toHaveValue('fraud_reported');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});


test('genuine cross-tab reload Stay keeps A draft and Leave adopts shared B selection',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true,true);
  // Seed invented A only on first navigation. A reload must NOT overwrite
  // another tab's accepted B selection through test setup code.
  await page.addInitScript((id:string)=>{
    if(sessionStorage.getItem('pilotodin-p1-e2e-seeded')==='yes')return;
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
    sessionStorage.setItem('pilotodin-p1-e2e-seeded','yes');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  const primary=page.locator('.po-primary-pane');
  const target=primary.getByRole('combobox',{name:/target variable/i});
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  await expect(target).toBeVisible();
  await target.click(); // Trusted activation for actual Chromium beforeunload.
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await page.evaluate(()=>document.documentElement.setAttribute('data-p1-document','edited-A'));

  const other=await context.newPage();
  await other.goto('/#/studio/prepare');
  await expect(other.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  // A declines the external B selection, retaining its mounted draft.
  // Reject only this one confirm, not the subsequent reload confirmation.
  const externalPrompts:string[]=[];
  page.once('dialog',async dialog=>{
    expect(dialog.type()).toBe('confirm');
    externalPrompts.push(dialog.message());
    await dialog.dismiss();
  });
  await other.evaluate(id=>localStorage.setItem('pilotodin-current',id),TEST_PROJECT_B);
  await expect.poll(()=>externalPrompts.length).toBe(1);
  expect(externalPrompts[0]).toMatch(/primary workspace.*Switching projects may discard/);
  await expect(page.getByText(/Another tab selected a different project/)).toBeVisible();
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await expect(target).toHaveValue('fraud_reported');
  expect(await page.evaluate(()=>localStorage.getItem('pilotodin-current'))).toBe(TEST_PROJECT_B);

  const requestReload=async()=>{
    const pending=page.waitForEvent('dialog');
    await page.evaluate(()=>{setTimeout(()=>window.location.reload(),0)});
    const dialog=await pending;
    expect(dialog.type()).toBe('beforeunload');
    return dialog;
  };
  let dialog=await requestReload();
  await dialog.dismiss(); // Stay: don't unmount the unsaved A draft.
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await expect(target).toHaveValue('fraud_reported');
  expect(await page.evaluate(()=>
    document.documentElement.getAttribute('data-p1-document'))).toBe('edited-A');
  expect(await page.evaluate(()=>localStorage.getItem('pilotodin-current'))).toBe(TEST_PROJECT_B);
  expect(externalPrompts).toHaveLength(1);

  dialog=await requestReload();
  const navigated=page.waitForEvent('framenavigated',{
    predicate:frame=>frame===page.mainFrame()&&frame.url().includes('#/studio/prepare'),
  });
  await dialog.accept(); // Leave: explicitly adopt shared B, no A rewrite.
  await navigated;
  await expect(switcher).toHaveValue(TEST_PROJECT_B);
  await expect(primary.locator('.heading .eyebrow'))
    .toHaveText('PROJECT / '+syntheticSecondProject.name.toUpperCase());
  await expect(target).toHaveValue('');
  expect(await page.evaluate(()=>
    document.documentElement.getAttribute('data-p1-document'))).toBeNull();
  await expect(page).toHaveURL(/#\/studio\/prepare$/);
  expect(await page.evaluate(()=>localStorage.getItem('pilotodin-current'))).toBe(TEST_PROJECT_B);
  expect(externalPrompts).toHaveLength(1);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});


test('keyboard Tab Shift-Tab sidebar toggle and arrow navigation retain synthetic project',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  // APIRequestContext is not subject to the browser's page.route interceptor.
  // The dedicated Vite fixture must reject rather than forward this request.
  const escaped=await context.request.get(UI_ORIGIN+'/api/health');
  expect(escaped.status()).toBe(403);
  expect(await escaped.json()).toEqual({detail:'Unintercepted synthetic API request refused'});
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['quality','explore']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
  },TEST_PROJECT);
  await page.goto('/#/studio/quality');
  const nav=page.getByRole('navigation',{name:'Workspace navigation'});
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  await expect(page.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await switcher.focus();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button',{name:'New project: import dataset'})).toBeFocused();
  await page.keyboard.press('Tab');
  const manage=page.getByRole('button',{name:'Manage projects'});
  await expect(manage).toBeFocused();
  await page.keyboard.press('Tab');
  const tasks=page.getByRole('button',{name:'Task Centre',exact:true});
  await expect(tasks).toBeFocused();
  await page.keyboard.press('Tab');
  const collapse=nav.getByRole('button',{name:'Collapse navigation sidebar'});
  await expect(collapse).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(tasks).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(collapse).toBeFocused();
  await page.keyboard.press('Enter');
  const expand=nav.getByRole('button',{name:'Expand navigation sidebar'});
  await expect(expand).toBeFocused();
  await expect(expand).toHaveAttribute('aria-expanded','false');
  await expect(nav).toHaveClass(/po-rail-compact/);
  await page.keyboard.press('Enter');
  await expect(collapse).toHaveAttribute('aria-expanded','true');
  await expect(nav).toHaveClass(/po-rail-expanded/);
  await page.keyboard.press('Tab');
  await expect(nav.getByRole('button',{name:'Home',exact:true})).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(collapse).toBeFocused();
  const quality=nav.getByRole('button',{name:'Quality',exact:true});
  const explore=nav.getByRole('button',{name:'Explore',exact:true});
  await quality.focus();
  await page.keyboard.press('ArrowDown');
  await expect(explore).toBeFocused();
  await expect(explore).toHaveAttribute('aria-current','page');
  await expect(page).toHaveURL(/#\/studio\/explore$/);
  await expect(page.locator('.po-primary-pane').getByRole('heading',{name:'Explore',exact:true})).toBeVisible();
  await page.keyboard.press('ArrowUp');
  await expect(quality).toBeFocused();
  await expect(quality).toHaveAttribute('aria-current','page');
  await expect(page).toHaveURL(/#\/studio\/quality$/);
  await expect(switcher).toHaveValue(TEST_PROJECT);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('keyboard dock resize preserves edited target and excludes paused controls from tab order',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['quality','prepare']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
    localStorage.setItem('pilotodin-dock-layout-v2-'+id,
      JSON.stringify({schema:2,secondary:'prepare',side:'right',fraction:0.39}));
  },TEST_PROJECT);
  await page.goto('/#/studio/quality');
  const dock=page.locator('.po-secondary-pane');
  const target=dock.getByRole('combobox',{name:/target variable/i});
  const separator=page.getByRole('separator',{name:'Resize secondary analytical pane'});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  await separator.focus();
  await page.keyboard.press('End');
  await expect(separator).toHaveAttribute('aria-valuenow','58');
  await page.keyboard.press('Home');
  await expect(separator).toHaveAttribute('aria-valuenow','28');
  await page.keyboard.press('ArrowLeft');
  await expect(separator).toHaveAttribute('aria-valuenow','31');
  await expect(target).toHaveValue('fraud_reported');
  await page.keyboard.press('Tab');
  await expect(dock.getByRole('combobox',{name:'Docked analytical component'})).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(separator).toBeFocused();
  await page.setViewportSize({width:680,height:900});
  await expect(dock).toBeHidden();
  await expect(separator).toBeHidden();
  await expect(page.getByText(/Edited docked fields are kept in memory while this view is narrow/)).toBeVisible();
  await page.keyboard.press('Tab');
  expect(await page.evaluate(()=>{
    const active=document.activeElement;
    const hiddenPane=document.querySelector('.po-secondary-pane');
    const resizer=document.querySelector('.po-pane-resizer');
    return !!active&&!(hiddenPane?.contains(active))&&active!==resizer;
  })).toBe(true);
  await page.setViewportSize({width:1440,height:900});
  await expect(target).toBeVisible();
  await expect(target).toHaveValue('fraud_reported');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('simulated 150 percent device scale and reduced motion keep dock controls accessible',async({browser})=>{
  // Browser DPR emulation does not certify Windows scaling, native WebView2,
  // title-bar focus, actual screen reader output or physical half-screen snap.
  const context=await browser.newContext({
    baseURL:UI_ORIGIN,viewport:{width:1280,height:820},
    deviceScaleFactor:1.5,reducedMotion:'reduce',serviceWorkers:'block',
  });
  const audit=await installIsolatedAPI(context,true);
  try {
    const page=await context.newPage();
    await page.addInitScript((id:string)=>{
      localStorage.setItem('pilotodin-current',id);
      localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['quality','prepare']));
      localStorage.setItem('pilotodin-workspace-active-v1-'+id,'quality');
      localStorage.setItem('pilotodin-dock-layout-v2-'+id,
        JSON.stringify({schema:2,secondary:'prepare',side:'right',fraction:0.39}));
    },TEST_PROJECT);
    await page.goto('/#/studio/quality');
    const dock=page.locator('.po-secondary-pane');
    const target=dock.getByRole('combobox',{name:/target variable/i});
    await expect(page.locator('.po-motion-reduced')).toBeVisible();
    await expect(dock).toBeVisible();
    await expect(target).toBeVisible();
    expect(await page.evaluate(()=>window.devicePixelRatio)).toBe(1.5);
    const duration=await page.locator('.po-global-rail')
      .evaluate(element=>getComputedStyle(element).transitionDuration);
    expect(duration.split(',').every(value=>parseFloat(value)===0)).toBe(true);
    await expect(page.getByRole('button',{name:'New project: import dataset'})).toBeInViewport();
    await expect(page.getByRole('combobox',{name:'Switch project'})).toBeInViewport();
    await target.selectOption('fraud_reported');
    await page.setViewportSize({width:680,height:820});
    await expect(dock).toBeHidden();
    await expect(page.getByText(/Edited docked fields are kept in memory while this view is narrow/)).toBeVisible();
    await page.setViewportSize({width:1280,height:820});
    await expect(dock).toBeVisible();
    await expect(target).toHaveValue('fraud_reported');
  } finally {
    await context.close();
  }
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});


test('primary Studio dirty Prepare cannot enter Investigation without consent',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['prepare','investigate']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
  },TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  const target=page.locator('.po-primary-pane').getByRole('combobox',{name:/target variable/i});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  const prompts:string[]=[];
  page.on('dialog',async dialog=>{
    prompts.push(dialog.message());
    await dialog.dismiss();
  });
  await page.getByRole('navigation',{name:'Workspace navigation'})
    .getByRole('button',{name:'Investigate'}).click();
  await expect.poll(()=>prompts.length).toBe(1);
  expect(prompts[0]).toMatch(/primary workspace.*discard/i);
  await expect(page).toHaveURL(/#\/studio\/prepare$/);
  await expect(target).toHaveValue('fraud_reported');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});


test('isolated import Quality and failed project switch preserve the synthetic unsaved draft',async({page,context})=>{
  // One synthetic A already exists; B is absent until the exact in-memory CSV
  // multipart POST is intercepted. Never reach the owner's backend or files.
  const audit=await installIsolatedAPI(context,true,false,true);
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','quality']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'overview');
  },TEST_PROJECT);
  await page.goto('/#/studio/overview');
  const switcher=page.getByRole('combobox',{name:'Switch project'});
  await expect(switcher).toHaveValue(TEST_PROJECT);
  await page.getByRole('button',{name:'New project: import dataset'}).click();
  const uploadedFile=page.locator('.po-primary-pane input[type="file"]');
  await uploadedFile.setInputFiles({
    name:IMPORT_FILENAME,mimeType:'text/csv',buffer:Buffer.from(IMPORT_CONTENT,'utf8'),
  });
  await expect(page.getByText(IMPORT_FILENAME,{exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Analyse dataset'}).click();
  await expect(switcher).toHaveValue(TEST_PROJECT_B);
  expect(audit.syntheticImports).toEqual(['POST /projects [exact synthetic multipart only]']);
  await page.getByRole('navigation',{name:'Workspace navigation'})
    .getByRole('button',{name:'Quality'}).click();
  const primary=page.locator('.po-primary-pane');
  await expect(primary.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(primary.getByText('WORKING VERSION 0')).toBeVisible();

  // Visit Prepare and edit only the fake in-memory target. Selecting A attempts
  // two GETs. A's live-profile is deliberately made to return HTTP 503.
  await page.getByRole('navigation',{name:'Workspace navigation'})
    .getByRole('button',{name:'Prepare'}).click();
  const target=primary.getByRole('combobox',{name:/target variable/i});
  await expect(target).toBeVisible();
  await target.selectOption('fraud_reported');
  await expect(target).toHaveValue('fraud_reported');
  let failedReads=0;
  await page.route('**/api/projects/playwright-synthetic-project/live-profile',async route=>{
    if(route.request().method()!=='GET')throw new Error('Only synthetic profile GET failure expected');
    failedReads++;
    await route.fulfill({status:503,headers:{'access-control-allow-origin':UI_ORIGIN},
      json:{detail:'Synthetic temporary project read failure'}});
  });
  const messages:string[]=[];
  page.on('dialog',async dialog=>{
    messages.push(dialog.message());
    await dialog.accept(); // Explicitly approve this read attempt, not a data write.
  });
  await switcher.selectOption(TEST_PROJECT);
  await expect(page.getByText(/selected project could not be opened|Could not open project/i).first())
    .toBeVisible();
  await expect(switcher).toHaveValue(TEST_PROJECT_B);
  await expect(target).toHaveValue('fraud_reported');
  expect(failedReads).toBe(1);
  expect(messages).toHaveLength(1);
  expect(messages[0]).toMatch(/primary workspace.*discard/i);
  await page.getByRole('navigation',{name:'Workspace navigation'})
    .getByRole('button',{name:'Quality'}).click();
  await expect(primary.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await expect(primary.getByText('WORKING VERSION 0')).toBeVisible();
  await expect(switcher).toHaveValue(TEST_PROJECT_B);
  expect(audit.syntheticImports).toHaveLength(1);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});


test('Home shows working data completeness and opens Explore without backend writes',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript(id=>localStorage.setItem('pilotodin-current',id),TEST_PROJECT);
  await page.emulateMedia({colorScheme:'dark',reducedMotion:'reduce'});
  await page.setViewportSize({width:1093,height:614});
  await page.goto('/#/studio/overview');
  await expect(page.getByRole('heading',{name:'Analysis command centre'})).toBeVisible();
  await expect(page.getByRole('heading',{name:'synthetic browser fixture'})).toBeVisible();
  await expect(page.getByRole('meter',{name:'Filled cells'})).toHaveAttribute('aria-valuetext','4 of 4 cells filled');
  await expect(page.getByText('Working v0',{exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:/^Open ODIN Use this project's dataset context$/})).toBeInViewport();
  await expect(page.getByRole('status').filter({hasText:'Animations reduced by system'})).toBeVisible();
  const explore=page.getByRole('button',{name:'Explore current data'});
  await explore.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading',{name:'Explore',exact:true})).toBeVisible();
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('Task Centre announces lane changes while showing polling memory values quietly',async({page,context})=>{
  const audit=await installIsolatedAPI(context,false);
  let availableGiB=1.25;
  let busy=false;
  await page.route(UI_ORIGIN+'/api/operations?limit=50',async route=>{
    expect(route.request().method()).toBe('GET');
    expect(route.request().headers()['x-pilotodin-dev-request']).toBe('1');
    await route.fulfill({json:{
      operations:[],total:0,active_count:0,running_count:0,counts_by_status:{},
      resource:{
        policy:{mode:'adaptive',source:'default',warning:null},
        memory:{status:'observed',total_gib:7.8,available_gib:availableGiB},
        active_heavy_operation:null,
        heavy_lane:{busy,local_inference_active:busy,waiting_count:0},
      },
    }});
  });
  await page.goto('/#/studio/overview');
  await page.getByRole('button',{name:'Task Centre',exact:true}).click();
  const drawer=page.getByRole('dialog',{name:'Task Centre',exact:true});
  const announcement=drawer.getByRole('status').filter({hasText:'Heavy lane'});
  await expect(announcement).toHaveText('Heavy lane idle · Resource policy adaptive');
  await expect(drawer.getByText(/1\.25 GiB free/)).toBeVisible();
  availableGiB=1.50;
  const refresh=drawer.getByRole('button',{name:'Refresh tasks'});
  await refresh.click();
  await expect(drawer.getByText(/1\.50 GiB free/)).toBeVisible();
  await expect(announcement).toHaveText('Heavy lane idle · Resource policy adaptive');
  busy=true;
  await refresh.click();
  await expect(announcement).toHaveText('Heavy lane busy · Local AI · Resource policy adaptive');
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('Odin Eye adapts to compact and high-contrast chrome and reveals once',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript(id=>localStorage.setItem('pilotodin-current',id),TEST_PROJECT);
  await page.addInitScript(()=>{
    document.addEventListener('animationstart',event=>{
      if(event.animationName!=='pilotodin-brand-reveal' || !(event.target instanceof HTMLElement))return;
      event.target.dataset.reveals=String(Number(event.target.dataset.reveals??0)+1);
    });
  });
  await page.emulateMedia({colorScheme:'light',reducedMotion:'no-preference',forcedColors:'none'});
  await page.setViewportSize({width:1366,height:768});
  await page.goto('/#/studio/overview');
  const brand=page.getByRole('img',{name:'PilotODIN',exact:true});
  const assertMaster=async(name:string)=>expect(brand).toHaveCSS('background-image',`url("${UI_ORIGIN}/brand/${name}.svg")`);
  await expect(brand).toBeVisible();
  await expect(brand).toHaveCSS('height','32px');
  await assertMaster('pilotodin-lockup-dark');
  await expect(brand).toHaveAttribute('data-reveals','1');
  await expect(brand).toHaveCSS('animation-duration','0.22s');
  await page.getByRole('navigation',{name:'Workspace navigation'}).getByRole('button',{name:'Quality',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Data Quality',exact:true})).toBeVisible();
  await page.emulateMedia({colorScheme:'dark'});
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await assertMaster('pilotodin-lockup-dark');
  await page.setViewportSize({width:550,height:768});
  await assertMaster('odin-eye-dark');
  await expect(brand).toHaveCSS('width','28px');
  await expect(brand).toHaveAttribute('data-reveals','1');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toBeInViewport();
  await expect(page.getByRole('button',{name:'Task Centre',exact:true})).toBeInViewport();
  await page.emulateMedia({forcedColors:'active',colorScheme:'dark'});
  await assertMaster('odin-eye-white');
  await expect(brand).toHaveCSS('animation-name','none');
  await page.setViewportSize({width:1366,height:768});
  await assertMaster('pilotodin-lockup-white');
  await page.emulateMedia({colorScheme:'light'});
  await assertMaster('pilotodin-lockup-black');
  await page.setViewportSize({width:550,height:768});
  await assertMaster('odin-eye-black');
  await page.emulateMedia({forcedColors:'none',reducedMotion:'reduce'});
  await page.reload();
  await assertMaster('odin-eye-dark');
  await expect(brand).toHaveCSS('animation-name','none');
  await expect(brand).not.toHaveAttribute('data-reveals',/.+/);
  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('South African shell clock and date remain visible beside global controls',async({page,context})=>{
  const audit=await installIsolatedAPI(context,false);
  // The fixed, entirely synthetic timestamp makes visual review reproducible;
  // no production/system clock is modified by this isolated Chromium context.
  await page.clock.setFixedTime(new Date('2026-11-10T08:41:00.000Z'));
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/#/studio/overview');
  const clock=page.locator('.po-shell-title .po-shell-clock');
  const time=clock.locator('.po-shell-clock-time');
  const date=clock.locator('.po-shell-clock-date');
  const selector=page.getByRole('combobox',{name:'Switch project'});
  await expect(clock).toBeVisible();
  await expect(time).toHaveText('10:41SAST');
  await expect(date).toHaveText('TUE · 10 NOV 2026');
  await expect(clock).toHaveAttribute('aria-label',/South Africa Standard Time/);
  await expect(selector).toHaveCSS('background-color','rgba(0, 0, 0, 0)');
  const largeClock=await clock.boundingBox();
  const largeProject=await selector.boundingBox();
  expect(largeClock&&largeProject&&largeClock.x+largeClock.width<=largeProject.x).toBeTruthy();
  // Export ONLY the synthetic global header, never projects or page content.
  await page.locator('.po-shell-title').screenshot({
    path:'test-results/gate-b-sast-clock-wide-1440.png',animations:'disabled'
  });

  await page.setViewportSize({width:1093,height:614});
  await expect(clock).toBeVisible();
  await expect(date).toBeVisible();
  await expect(selector).toBeInViewport();
  await expect(page.getByRole('button',{name:'Manage projects'})).toBeInViewport();
  await page.locator('.po-shell-title').screenshot({
    path:'test-results/gate-b-sast-clock-compact-1093.png',animations:'disabled'
  });

  await page.setViewportSize({width:550,height:650});
  await expect(clock).toBeVisible();
  await expect(date).toBeVisible();
  await expect(selector).toBeInViewport();
  await expect(page.getByRole('button',{name:'Manage projects'})).toBeInViewport();
  await page.locator('.po-shell-title').screenshot({
    path:'test-results/gate-b-sast-clock-narrow-550.png',animations:'disabled'
  });

  expect(audit.writes).toEqual([]);
  expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('configured Model Lab explains the next prerequisite and focuses validation by keyboard',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript(id=>localStorage.setItem('pilotodin-current',id),TEST_PROJECT);
  await page.goto('/#/studio/prepare');
  await page.getByRole('combobox',{name:'Target variable',exact:true}).selectOption('fraud_reported');
  await page.getByRole('button',{name:'Open Model Lab'}).click();
  await expect(page.getByRole('status').filter({hasText:'Confirm a validation split.'})).toBeVisible();
  const jump=page.getByRole('button',{name:'Review validation'});
  await jump.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading',{name:'Validation safeguards'})).toBeFocused();
  await expect(page.getByRole('button',{name:'Train models'})).toBeDisabled();
  expect(audit.writes).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('signed Explore aggregates use a common zero and preserve signed values',async({page,context})=>{
  const audit=await installIsolatedAPI(context,true);
  await page.addInitScript(id=>localStorage.setItem('pilotodin-current',id),TEST_PROJECT);
  await page.route(UI_ORIGIN+'/api/projects/'+TEST_PROJECT+'/explore/workbench',async route=>{
    const request=route.request();
    if(request.method()!=='POST'||request.headers()['x-pilotodin-dev-request']!=='1'||new URL(request.url()).search){
      await route.fallback();return;
    }
    const input=request.postDataJSON();
    if(input?.expected_version!==0||input.kind!=='auto'||input.filters?.length!==0){
      await route.fallback();return;
    }
    const overview={version:0,rows:2,missing_cells:0,exact_duplicates:0,columns:profile.columns};
    await route.fulfill({json:{version:0,total_rows:2,filtered_rows:2,overview,
      chart:{type:'bar',version:0,x:'fraud_reported',y:'amount',aggregation:'mean',sampled:false,
        data:[{label:' N',value:-20},{label:'Y',value:20}],note:'Synthetic signed groups.'},
      chart_message:'',correlation:{version:0,method:'pearson',columns:[],cells:[],note:''}}});
  });
  await page.goto('/#/studio/explore');
  await expect(page.getByText('Negative values extend left of zero.')).toBeVisible();
  const rows=page.locator('.po-inspect-bar');
  await expect(rows.first()).toHaveText('␠N-20');
  await expect(rows.first()).toHaveAccessibleName('Inspect "[SPACE]N", value -20');
  await expect(rows.last()).toHaveText('Y20');
  await expect(rows.first().locator('.po-chart-zero')).toHaveAttribute('style',/50%/);
  await expect(rows.first().locator('.chart-fill')).toHaveAttribute('style',/inset-inline-start: 0%/);
  await expect(rows.last().locator('.chart-fill')).toHaveAttribute('style',/inset-inline-start: 50%/);
  expect(audit.writes).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

test('drag Your data onto Prepare page docks side by side without backend writes',async({page,context})=>{
 const audit=await installIsolatedAPI(context,true,false,false,true);
 await page.setViewportSize({width:1440,height:900});
 await page.addInitScript((id:string)=>{
  localStorage.setItem('pilotodin-current',id);
  localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,
   JSON.stringify(['overview','prepare']));
  localStorage.setItem('pilotodin-workspace-active-v1-'+id,'prepare');
 },TEST_PROJECT);
 await page.goto('/#/studio/prepare');
 await prepareWorkspaceTabDrag(page);
 const primary=page.locator('.po-primary-pane');
 await expect(primary.getByRole('heading',{name:'Prepare',exact:true})).toBeVisible();
 const dataTab=page.locator('.po-tab').filter({has:page.locator('#po-workspace-tab-understand')});
 await expect(dataTab).toBeVisible();
 const externalDropsPrevented=await primary.evaluate(pane=>['file','url'].map(kind=>{
  const dataTransfer=new DataTransfer();
  if(kind==='file')dataTransfer.items.add(new File(['x\n1\n'],'synthetic.csv',{type:'text/csv'}));
  else dataTransfer.setData('text/uri-list','https://example.invalid/dropped-link');
  return ['dragover','drop'].every(type=>{
   const event=new DragEvent(type,{bubbles:true,cancelable:true,dataTransfer});
   return !pane.dispatchEvent(event);
  });
 }));
 expect(externalDropsPrevented).toEqual([true,true]);
 await expect(page.locator('.po-secondary-pane')).toBeHidden();
 // Real Chromium drag gesture, not synthetic dispatchEvent or a preseeded dock.
 await dragWorkspaceTab(page,dataTab,primary);
 const dock=page.locator('.po-secondary-pane');
 await expect(dock).toBeVisible();
 await expect(dock.getByRole('combobox',{name:'Docked analytical component'})).toHaveValue('understand');
 await expect(primary.getByRole('heading',{name:'Prepare',exact:true})).toBeVisible();
 await expect(dock.getByRole('heading',{name:'Understand',exact:true})).toBeVisible();
 await expect(dock.getByRole('region',{name:'Data dictionary and field investigation'})).toContainText('2 fields');
 await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(TEST_PROJECT);
 // The existing explicit icon must continue to work independently.
 await dock.getByRole('button',{name:'Close docked pane'}).click();
 await expect(dock).toBeHidden();
 await page.getByRole('button',{name:'Dock Your data beside current view'}).click();
 await expect(dock).toBeVisible();
 await expect(dock.getByRole('combobox',{name:'Docked analytical component'})).toHaveValue('understand');
 expect(audit.writes).toEqual([]);
 expect(audit.unexpectedReads).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

/** Exact synthetic consent fixtures. All requests are intercepted, never sent
 * to a backend or provider. The original route audit still blocks every other
 * write and foreign origin. */
async function installC4ConsentAPI(context:BrowserContext){
  const audit=await installIsolatedAPI(context,true);
  const epoch='a'.repeat(32);
  const saved={
    intelligence_mode:'hybrid',local_model:'synthetic-local',local_model_enabled:false,local_timeout_seconds:60,
    cloud_enabled:true,share_aggregates:true,auto_insights:false,provider_order:['gemini','groq','openrouter'],
    timeout_seconds:15,preferred_provider:'gemini',workspace_preferences:{},
    providers:['gemini','groq','openrouter'].map(id=>({id,connected:true,verified:false,routine_model:'synthetic-routine',deep_model:'synthetic-deep'})),
    secret_storage:'memory',privacy_note:'Synthetic fixture only',cloud_consent_witness:epoch+':1',
  };
  const posted:Record<string,unknown>[]=[];
  let nextResponse:Promise<void>|null=null;
  let nextAnswer='Synthetic cloud explanation only.';
  let nextResponseMismatch:'provider'|'version'|'scope'|null=null;
  const valid=(route:Route)=>route.request().headers()['x-pilotodin-dev-request']==='1';
  await context.route(UI_ORIGIN+'/api/ai/settings',async route=>{
    if(!valid(route)){await route.fallback();return}
    const request=route.request();
    if(request.method()==='GET'){
      await route.fulfill({status:200,headers:{'cache-control':'no-store'},json:saved});return;
    }
    if(request.method()==='PUT'){
      const body=request.postDataJSON();
      const {providers,secret_storage,privacy_note,cloud_consent_witness,...settings}=saved;
      const expected={...settings,cloud_enabled:false};
      if(JSON.stringify(Object.keys(body).sort())===JSON.stringify(Object.keys(expected).sort())&&
         Object.entries(expected).every(([key,value])=>JSON.stringify(body[key])===JSON.stringify(value))){
        saved.cloud_enabled=false;saved.cloud_consent_witness=epoch+':2';
        await route.fulfill({status:200,headers:{'cache-control':'no-store'},json:saved});return;
      }
    }
    await route.fallback();
  });
  await context.route(UI_ORIGIN+'/api/resource/status',async route=>{
    if(!valid(route)||route.request().method()!=='GET'){await route.fallback();return}
    await route.fulfill({status:200,json:{policy:{mode:'adaptive',source:'default',warning:null},
      memory:{status:'unavailable',total_gib:null,available_gib:null,available_bytes:null,source:'fixture',measured_at_utc:'2026-11-25T00:00:00Z',note:'Synthetic'},
      policy_effect:'Synthetic',offline_8gb_ai_feasibility:'Not measured',low_memory_training_min_free_gib:1,low_memory_local_inference_min_free_gib:1}});
  });
  await context.route(UI_ORIGIN+'/api/projects/'+TEST_PROJECT+'/ai/insight',async route=>{
    if(!valid(route)||route.request().method()!=='POST'){await route.fallback();return}
    const body=route.request().postDataJSON() as Record<string,unknown>;
    const base=['context','question','selected_provider','cloud_intent','cloud_consent_witness','expected_dataset_version'];
    const keys=body.context==='overview'?[...base,'target','experiment_id','deep','prediction']:base;
    if(Object.keys(body).length!==keys.length||!keys.every(key=>Object.hasOwn(body,key))||
       !['assistant','overview'].includes(String(body.context))||typeof body.question!=='string'||
       !['Synthetic project question','Synthetic late question','What should I investigate first in this dataset and why?'].includes(body.question)||
       (body.selected_provider!=='gemini'&&body.selected_provider!=='groq')||body.cloud_intent!==true||
       body.cloud_consent_witness!==saved.cloud_consent_witness||body.expected_dataset_version!==0||!saved.cloud_enabled||
       (body.context==='overview'&&(body.target!==null||body.experiment_id!==null||body.prediction!==null||body.deep!==false))){
      await route.fallback();return;
    }
    posted.push(body);
    const delay=nextResponse;const answer=nextAnswer;const mismatch=nextResponseMismatch;nextResponse=null;nextResponseMismatch=null;
    if(delay)await delay;
    await route.fulfill({status:200,json:{source:'cloud_llm',provider:mismatch==='provider'?(body.selected_provider==='gemini'?'groq':'gemini'):body.selected_provider,model:'synthetic-routine',
      answer,fallback:false,reason:'Synthetic',attempts:[],dataset_version:mismatch==='version'?1:0,scope:mismatch==='scope'?(body.context==='assistant'?'overview':'assistant'):body.context,incomplete:true}});
  });
  await context.addInitScript(id=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','assistant']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'assistant');
    localStorage.setItem('pilotodin-ai-provider-assistant','groq');
  },TEST_PROJECT);
  return {audit,posted,saved,hold(response:Promise<void>,answer:string){nextResponse=response;nextAnswer=answer},mismatch(field:'provider'|'version'|'scope'){nextResponseMismatch=field}};
}
test('C4 mounted consent requires explicit confirmation and a reviewed witness in both panels',async({page,context})=>{
  const {audit,posted,saved}=await installC4ConsentAPI(context);
  await page.goto('/#/studio/assistant');
  const select=page.getByLabel('Choose intelligence');
  const question=page.getByRole('textbox',{name:'Dataset question'});
  await expect(select).toHaveValue('auto'); // Saved cloud preference is not intent.
  await select.selectOption('gemini');
  await question.fill('Synthetic project question');
  const send=page.getByRole('button',{name:'Send to Google Gemini',exact:true});
  await expect(send).toBeEnabled();
  page.once('dialog',async dialog=>{expect(dialog.message()).toContain('Google Gemini');expect(dialog.message()).toContain('Synthetic project question');await dialog.dismiss()});
  await send.click();
  await expect(send).toBeEnabled();
  expect(posted).toEqual([]);
  page.once('dialog',async dialog=>{expect(dialog.message()).toContain('Confirm only this request');await dialog.accept()});
  await send.click();
  await expect(page.getByText('Synthetic cloud explanation only.',{exact:true})).toBeVisible();
  expect(posted).toHaveLength(1);expect(posted[0].cloud_consent_witness).toBe(saved.cloud_consent_witness);expect(posted[0].expected_dataset_version).toBe(0);
  await expect(page.getByRole('button',{name:'Continue answer →'})).toHaveCount(0);
  await select.selectOption('openrouter');await question.fill('Synthetic project question');
  await expect(page.getByRole('button',{name:'Send to OpenRouter',exact:true})).toBeDisabled();
  await page.getByRole('button',{name:'Home',exact:true}).click();
  await page.getByRole('button',{name:'Investigate with ODIN',exact:true}).click();
  const drawer=page.getByRole('complementary',{name:'ODIN intelligence panel'});
  await drawer.getByLabel('Intelligence',{exact:true}).selectOption('groq');
  const deepSend=drawer.getByRole('button',{name:'Send to GroqCloud',exact:true});
  await expect(deepSend).toBeEnabled();
  page.once('dialog',async dialog=>{expect(dialog.message()).toContain('GroqCloud');expect(dialog.message()).toContain('Workspace: overview');await dialog.accept()});
  await deepSend.click();
  await expect(drawer.getByText('Synthetic cloud explanation only.',{exact:true})).toBeVisible();
  expect(posted).toHaveLength(2);expect(posted[1].selected_provider).toBe('groq');
  expect(posted[1].prediction).toBeNull();expect(posted[1].expected_dataset_version).toBe(0);
  expect(audit.writes).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});
test('C4 mounted consent revocation in a second renderer suppresses an in-flight response',async({page,context})=>{
  const {audit,posted,hold}=await installC4ConsentAPI(context);
  let release!:()=>void;
  const delayed=new Promise<void>(resolve=>{release=resolve});
  hold(delayed,'Synthetic stale response must never render.');
  try{
    await page.goto('/#/studio/assistant');
    await page.getByLabel('Choose intelligence').selectOption('gemini');
    await page.getByRole('textbox',{name:'Dataset question'}).fill('Synthetic late question');
    const send=page.getByRole('button',{name:'Send to Google Gemini',exact:true});
    await expect(send).toBeEnabled();
    page.once('dialog',async dialog=>{expect(dialog.message()).toContain('Google Gemini');expect(dialog.message()).toContain('Synthetic late question');expect(dialog.message()).toContain('Confirm only this request');await dialog.accept()});await send.click();
    await expect.poll(()=>posted.length).toBe(1);
    const other=await context.newPage();
    await other.goto('/#/studio/assistant');
    await expect(other.getByLabel('Choose intelligence')).toBeVisible();
    await other.getByRole('button',{name:'Settings',exact:true}).click();
    const enable=other.getByRole('checkbox',{name:/Enable cloud reasoning/});
    await expect(enable).toBeChecked();
    await expect(enable).toBeEnabled();
    await enable.uncheck();
    await other.getByRole('button',{name:'Save AI preferences',exact:true}).click();
    await expect(other.getByText('AI preferences saved. Cloud permission disabled.',{exact:true})).toBeVisible();
    release();
    await expect(page.getByText('Waiting for the selected cloud request…',{exact:true})).toHaveCount(0);
    await expect(page.getByRole('button',{name:'Send to Google Gemini',exact:true})).toBeDisabled();
    await expect(page.getByText('Synthetic stale response must never render.',{exact:true})).toHaveCount(0);
    expect(posted).toHaveLength(1);
    expect(audit.writes).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
  }finally{release()}
});

test('C4 mounted consent keeps a newer assistant draft after a delayed successful response',async({page,context})=>{
  const {audit,posted,hold}=await installC4ConsentAPI(context);
  let release!:()=>void;
  hold(new Promise<void>(resolve=>{release=resolve}),'Synthetic delayed successful answer.');
  try{
    await page.goto('/#/studio/assistant');
    await page.getByLabel('Choose intelligence').selectOption('gemini');
    const question=page.getByRole('textbox',{name:'Dataset question'});
    await question.fill('Synthetic project question');
    const send=page.getByRole('button',{name:'Send to Google Gemini',exact:true});
    await expect(send).toBeEnabled();
    page.once('dialog',async dialog=>{expect(dialog.message()).toContain('Working dataset v0');expect(dialog.message()).toContain('Synthetic project question');await dialog.accept()});
    await send.click();await expect.poll(()=>posted.length).toBe(1);
    await question.fill('A different unsent draft');
    release();
    await expect(page.getByText('Synthetic delayed successful answer.',{exact:true})).toBeVisible();
    await expect(question).toHaveValue('A different unsent draft');
    expect(posted[0].question).toBe('Synthetic project question');
    expect(posted[0].expected_dataset_version).toBe(0);
    expect(posted).toHaveLength(1);
  }finally{release()}
  expect(audit.writes).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});
test('C4 mounted consent catches missed witness changes and mismatched cloud responses',async({page,context})=>{
  const {audit,posted,saved,hold,mismatch}=await installC4ConsentAPI(context);
  await page.goto('/#/studio/assistant');
  const select=page.getByLabel('Choose intelligence');
  const question=page.getByRole('textbox',{name:'Dataset question'});
  const send=page.getByRole('button',{name:'Send to Google Gemini',exact:true});
  async function review(){
    await select.selectOption('local');
    await select.selectOption('gemini');
    await question.fill('Synthetic project question');
    await expect(send).toBeEnabled();
  }
  await review();
  page.once('dialog',async dialog=>{
    expect(dialog.message()).toContain('Working dataset v0');
    // Backend state changes without any renderer notification.
    saved.cloud_consent_witness='b'.repeat(32)+':1';
    await dialog.accept();
  });
  await send.click();
  await expect(page.getByText('Cloud permission or context changed. Result not shown; review saved settings before a new request.',{exact:true})).toBeVisible();
  await expect(send).toBeDisabled();
  expect(posted).toEqual([]);
  await review();
  let release!:()=>void;
  hold(new Promise<void>(resolve=>{release=resolve}),'Synthetic missed-notification answer must never render.');
  try{
    page.once('dialog',async dialog=>{expect(dialog.message()).toContain('Confirm only this request');await dialog.accept()});
    await send.click();await expect.poll(()=>posted.length).toBe(1);
    saved.cloud_consent_witness='b'.repeat(32)+':2';release();
    await expect(page.getByText('Waiting for the selected cloud request…',{exact:true})).toHaveCount(0);
    await expect(send).toBeDisabled();
    await expect(page.getByText('Synthetic missed-notification answer must never render.',{exact:true})).toHaveCount(0);
    await expect(question).toHaveValue('Synthetic project question');
  }finally{release()}
  for(const field of ['provider','version','scope'] as const){
    await review();
    mismatch(field);
    const count=posted.length;
    page.once('dialog',async dialog=>{expect(dialog.message()).toContain('Working dataset v0');await dialog.accept()});
    await send.click();await expect.poll(()=>posted.length).toBe(count+1);
    await expect(page.getByText('Waiting for the selected cloud request…',{exact:true})).toHaveCount(0);
    await expect(send).toBeDisabled();
    await expect(page.getByText('Synthetic missed-notification answer must never render.',{exact:true})).toHaveCount(0);
    await expect(question).toHaveValue('Synthetic project question');
  }
  expect(posted).toHaveLength(4);
  expect(audit.writes).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

/** DEV-VM-01: mounted local insight version binding. Every response below is
 * synthetic, never an actual model call. Keep the existing deny-by-default
 * API route for all other traffic. */
async function installLocalVersionAPI(context:BrowserContext){
  const audit=await installIsolatedAPI(context,true);
  const posted:Record<string,unknown>[]=[];
  type Reply={answer:string;version?:number;scope?:string;incomplete?:boolean;wait?:Promise<void>};
  const replies:Reply[]=[];
  let workingVersion=0;
  const profileReads:number[]=[];
  await context.route(UI_ORIGIN+'/api/projects/'+TEST_PROJECT+'/live-profile',async route=>{
    const req=route.request();
    if(req.method()!=='GET'||req.headers()['x-pilotodin-dev-request']!=='1'||new URL(req.url()).search!==''){
      await route.fallback();return;
    }
    profileReads.push(workingVersion);
    await route.fulfill({status:200,json:{version:workingVersion,profile}});
  });
  await context.addInitScript(id=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','assistant']));
    localStorage.setItem('pilotodin-workspace-active-v1-'+id,'assistant');
    localStorage.setItem('pilotodin-ai-provider-assistant','ollama');
    localStorage.setItem('pilotodin-ai-provider-overview','ollama');
  },TEST_PROJECT);
  await context.route(UI_ORIGIN+'/api/projects/'+TEST_PROJECT+'/ai/insight',async route=>{
    const req=route.request();
    if(req.method()!=='POST'||req.headers()['x-pilotodin-dev-request']!=='1'||new URL(req.url()).search!==''){
      await route.fallback();return;
    }
    const body=req.postDataJSON() as Record<string,unknown>;
    const continuation=body.continuation_text;
    const isContinue=typeof continuation==='string';
    const base=['context','question','selected_provider','cloud_intent','expected_dataset_version'];
    const keys=body.context==='assistant'?[...base,'continuation_text']:[...base,'target','experiment_id','deep',isContinue?'continuation_text':'prediction'];
    if(!['assistant','overview'].includes(String(body.context))||body.expected_dataset_version!==workingVersion||
      body.selected_provider!=='ollama'||body.cloud_intent!==false||Object.keys(body).length!==keys.length||
      !keys.every(key=>Object.hasOwn(body,key))||
      (isContinue?body.question!=='Continue the previous explanation.':
        body.question!==(body.context==='assistant'?'Synthetic local version question':'What should I investigate first in this dataset and why?'))||
      (body.context==='assistant'&&!isContinue&&continuation!==null)||
      (body.context==='overview'&&(body.target!==null||body.experiment_id!==null||
        body.deep!==isContinue||(!isContinue&&body.prediction!==null)))||!replies.length){
      await route.fallback();return;
    }
    const reply=replies.shift()!;
    posted.push(body);
    if(reply.wait)await reply.wait;
    await route.fulfill({status:200,json:{source:'local_llm',provider:'ollama',model:'synthetic-fixture',
      answer:reply.answer,fallback:false,reason:'Intercepted fixture only',attempts:[],
      dataset_version:reply.version??body.expected_dataset_version,scope:reply.scope??body.context,incomplete:reply.incomplete??false}});
  });
  return {audit,posted,replies,profileReads,advanceVersion(){workingVersion+=1;}};
}

for(const scope of ['assistant','overview'] as const){
  test('C5 mounted local '+scope+' rejects mismatched scope/version and binds continuation',async({page,context})=>{
    const {audit,posted,replies}=await installLocalVersionAPI(context);
    await page.goto('/#/studio/assistant');
    let panel=page.locator('.assistant-page');
    if(scope==='overview'){
      await page.getByRole('button',{name:'Home',exact:true}).click();
      await page.getByRole('button',{name:'Investigate with ODIN',exact:true}).click();
      panel=page.getByRole('complementary',{name:'ODIN intelligence panel'});
    }
    await panel.getByLabel(scope==='assistant'?'Choose intelligence':'Intelligence',{exact:true}).selectOption('ollama');
    async function submit(){
      if(scope==='assistant'){
        await panel.getByRole('textbox',{name:'Dataset question'}).fill('Synthetic local version question');
        await panel.getByRole('button',{name:'Ask',exact:true}).click();
      }else{
        await panel.getByRole('button',{name:/^(Investigate with ODIN|Refresh analysis)$/}).click();
      }
    }
    const rejected='Dataset version or workspace changed. Result not shown; refresh the workspace.';
    for(const [field,reply] of [
      ['version',{answer:'Wrong version must not render.',version:1}],
      ['scope',{answer:'Wrong scope must not render.',scope:scope==='assistant'?'overview':'assistant'}],
    ] as const){
      replies.push(reply);const count=posted.length;await submit();
      await expect.poll(()=>posted.length).toBe(count+1);
      await expect(panel.getByText(rejected,{exact:true})).toHaveCount(scope==='assistant'?count+1:1);
      await expect(panel.getByText(reply.answer,{exact:true})).toHaveCount(0);
      expect(posted[count].context,field).toBe(scope);
    }
    const first='Synthetic accepted local explanation.';
    replies.push({answer:first,incomplete:true});await submit();
    await expect(panel.getByText(first,{exact:true})).toBeVisible();
    const next=panel.getByRole('button',{name:'Continue answer →'});
    replies.push({answer:'Synthetic continuation must not render.',version:1});
    await next.click();
    if(scope==='assistant')await expect(panel.getByText(rejected,{exact:true})).toHaveCount(3);
    else await expect(panel.getByText('Dataset version or workspace changed. Continuation not shown; refresh the workspace.',{exact:true})).toBeVisible();
    await expect(panel.getByText('Synthetic continuation must not render.',{exact:true})).toHaveCount(0);
    expect(posted[3].continuation_text).toBe(first);
    // Assistant appends an error after a refused continuation, so start a new
    // explicit request rather than silently reusing the earlier answer.
    const fresh='Synthetic fresh local explanation.';
    replies.push({answer:fresh,incomplete:true});await submit();
    await expect(panel.getByText(fresh,{exact:true})).toBeVisible();
    replies.push({answer:'Synthetic accepted continuation.'});await next.click();
    await expect(panel.getByText('Synthetic accepted continuation.',{exact:false})).toBeVisible();
    expect(posted[5].continuation_text).toBe(fresh);
    expect(posted).toHaveLength(6);
    expect(posted.every(body=>body.expected_dataset_version===0&&body.cloud_intent===false&&body.context===scope)).toBe(true);
    expect(replies).toEqual([]);
    expect(audit.writes).toEqual([]);
    expect(audit.blockedOrigins).toEqual([]);
  });
}

test('C5 mounted local assistant discards delayed response after leaving and reopening its view',async({page,context})=>{
  const {audit,posted,replies}=await installLocalVersionAPI(context);
  let release!:()=>void;
  const wait=new Promise<void>(resolve=>{release=resolve});
  replies.push({answer:'Synthetic late answer must not render.',wait});
  try{
    await page.goto('/#/studio/assistant');
    const panel=page.locator('.assistant-page');
    await panel.getByLabel('Choose intelligence').selectOption('ollama');
    await panel.getByRole('textbox',{name:'Dataset question'}).fill('Synthetic local version question');
    await panel.getByRole('button',{name:'Ask',exact:true}).click();
    await expect.poll(()=>posted.length).toBe(1);
    await page.getByRole('button',{name:'Home',exact:true}).click();
    await expect(panel).toHaveCount(0);
    release();
    await page.goto('/#/studio/assistant');
    await expect(panel.getByLabel('Choose intelligence')).toBeVisible();
    await expect(panel.getByText('Synthetic late answer must not render.',{exact:true})).toHaveCount(0);
    replies.push({answer:'Synthetic reopened answer.'});
    await panel.getByRole('textbox',{name:'Dataset question'}).fill('Synthetic local version question');
    await panel.getByRole('button',{name:'Ask',exact:true}).click();
    await expect(panel.getByText('Synthetic reopened answer.',{exact:true})).toBeVisible();
    expect(posted).toHaveLength(2);
  }finally{release()}
  expect(audit.writes).toEqual([]);
  expect(audit.blockedOrigins).toEqual([]);
});

/** Exercise the real renderer's dataset-changed event and live-profile GET
 * while a v0 continuation is still pending. No navigation/reload, no data
 * mutation and no real inference. Observe v1 context before releasing v0. */
for(const scope of ['assistant','overview'] as const){
  test('C5 mounted local '+scope+' discards a delayed continuation across dataset versions',async({page,context})=>{
    const {audit,posted,replies,profileReads,advanceVersion}=await installLocalVersionAPI(context);
    let release!:()=>void;
    const gate=new Promise<void>(resolve=>{release=resolve});
    const first='Synthetic v0 partial answer.';
    const stale='Synthetic stale v0 continuation must never render.';
    const fresh='Synthetic v1 fresh answer.';
    try{
      await page.goto('/#/studio/assistant');
      let panel=page.locator('.assistant-page');
      if(scope==='overview'){
        await page.getByRole('button',{name:'Home',exact:true}).click();
        await page.getByRole('button',{name:'Investigate with ODIN',exact:true}).click();
        panel=page.getByRole('complementary',{name:'ODIN intelligence panel'});
      }
      const provider=panel.getByLabel(scope==='assistant'?'Choose intelligence':'Intelligence',{exact:true});
      await provider.selectOption('ollama');
      async function submit(){
        if(scope==='assistant'){
          await panel.getByRole('textbox',{name:'Dataset question'}).fill('Synthetic local version question');
          await panel.getByRole('button',{name:'Ask',exact:true}).click();
        }else{
          await panel.getByRole('button',{name:/^(Investigate with ODIN|Refresh analysis)$/}).click();
        }
      }
      replies.push({answer:first,incomplete:true});
      await submit();
      await expect(panel.getByText(first,{exact:true})).toBeVisible();
      const continuation=panel.getByRole('button',{name:'Continue answer →'});
      replies.push({answer:stale,wait:gate});
      await continuation.click();
      await expect.poll(()=>posted.length).toBe(2);
      expect(posted[1].continuation_text).toBe(first);
      expect(posted[1].expected_dataset_version).toBe(0);
      const originalURL=page.url();
      advanceVersion();
      const refreshed=page.waitForResponse(response=>response.url()===UI_ORIGIN+'/api/projects/'+TEST_PROJECT+'/live-profile'&&response.status()===200);
      await page.evaluate(id=>window.dispatchEvent(new CustomEvent('pilotodin:dataset-changed',{detail:{projectId:id}})),TEST_PROJECT);
      const refreshedResponse=await refreshed;
      expect((await refreshedResponse.json()).version).toBe(1);
      await expect.poll(()=>profileReads.includes(1)).toBe(true);
      // The old answer and continuation affordance must disappear before the
      // original request returns. The same page and drawer remain visible.
      await expect(panel).toBeVisible();
      await expect(panel.getByText(first,{exact:true})).toHaveCount(0);
      await expect(continuation).toHaveCount(0);
      expect(page.url()).toBe(originalURL);
      const delayed=page.waitForResponse(response=>response.url()===UI_ORIGIN+'/api/projects/'+TEST_PROJECT+'/ai/insight'&&response.status()===200);
      release();
      const delayedResponse=await delayed;
      const delayedBody=await delayedResponse.json();
      expect(delayedBody.dataset_version).toBe(0);
      expect(delayedBody.answer).toBe(stale);
      await expect(provider).toBeEnabled();
      await page.evaluate(()=>new Promise<void>(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
      await expect(panel.getByText(stale,{exact:false})).toHaveCount(0);
      await expect(panel.getByText(first,{exact:false})).toHaveCount(0);
      await expect(continuation).toHaveCount(0);
      replies.push({answer:fresh});
      await submit();
      await expect(panel.getByText(fresh,{exact:true})).toBeVisible();
      expect(posted.map(body=>body.expected_dataset_version)).toEqual([0,0,1]);
      expect(posted.every(body=>body.context===scope&&body.cloud_intent===false&&body.selected_provider==='ollama')).toBe(true);
      expect(scope==='assistant'?posted[2].continuation_text===null:!Object.hasOwn(posted[2],'continuation_text')).toBe(true);
      expect(replies).toEqual([]);
      expect(audit.writes).toEqual([]);
      expect(audit.blockedOrigins).toEqual([]);
    }finally{release()}
  });
}
