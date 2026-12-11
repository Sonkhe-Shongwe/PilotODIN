import {expect} from '@playwright/test';
import {test} from './hosted-http-test';
import {hostedAuditEnvironment} from './hosted-http-config';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {request as httpRequest} from 'node:http';
import {resolve} from 'node:path';
import {startDisposableBackend,stopDisposableBackend} from './p1-real-http-backend';
import type {DisposableBackend} from './p1-real-http-backend';

const API='http://127.0.0.1:5178';
const UI='http://127.0.0.1:5178';
type Receipt={format:string,state:string,size:number,sha256:string,reason:string|null,scratch_exists:boolean};
function audit(pid:string):{receipts:Receipt[],original_matches:boolean,version:number,original_history:boolean}{
  return JSON.parse(execFileSync('python',[resolve('..','tools','p1_real_http_export_audit.py'),pid],
    {encoding:'utf8',timeout:10000,env:hostedAuditEnvironment()}));
}
let owned:DisposableBackend|null=null;
test.beforeEach(async()=>{owned=await startDisposableBackend()});
test.afterEach(async()=>{if(owned){const old=owned;owned=null;await stopDisposableBackend(old)}});

test('real HTTP B5 export browser click produces exact CSV and XLSX receipts',async({page,context,request})=>{
  const source=Buffer.from('OrderID,Note,Amount\nA001,=SUM(1),12\nA002,Normal,3\n');
  const imported=await request.post(API+'/api/projects',{multipart:{
    file:{name:'pilotodin_b5_browser.csv',mimeType:'text/csv',buffer:source}
  }});
  expect(imported.status()).toBe(201);
  const pid=(await imported.json()).id as string;
  expect(pid).toMatch(/^[a-f0-9]{32}$/);
  const exportPath='/api/projects/'+pid+'/quality/export';
  const historyPath='/api/projects/'+pid+'/quality/history';
  const before=await (await request.get(API+historyPath)).json();
  let permitted:string|null=null;
  const writes:string[]=[];
  const blocked:string[]=[];
  await context.route('**/*',async route=>{
    const req=route.request(),url=new URL(req.url()),method=req.method();
    if(url.origin===UI&&!url.pathname.startsWith('/api/')&&(method==='GET'||method==='HEAD')){await route.continue();return;}
    if(url.origin==='https://fonts.googleapis.com'&&url.pathname==='/css2'&&method==='GET'){
      await route.fulfill({status:200,contentType:'text/css',body:'/* isolated fonts */'});return;
    }
    if(url.origin===API){
      if(method==='OPTIONS'&&url.pathname===exportPath){await route.continue();return;}
      if(method==='GET'&&(url.pathname==='/api/projects'||url.pathname==='/api/ai/settings'
        ||new RegExp('^/api/projects/'+pid+'(?:/(?:live-profile|quality|quality/history|quality/preview|preparation|features|target-opportunities))?$').test(url.pathname))){
        await route.continue();return;
      }
      if(method==='POST'&&url.pathname===exportPath&&permitted){
        const body=req.postDataJSON();
        if(body.version===0&&body.format===permitted&&body.columns===null&&Array.isArray(body.filters)&&body.filters.length===0){
          writes.push(permitted);permitted=null;await route.continue();return;
        }
      }
    }
    if(method!=='GET'&&method!=='HEAD')blocked.push(method+' '+url.pathname);
    await route.abort('blockedbyclient');
  });
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','quality']));
  },pid);
  await page.goto('/#/studio/overview');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(pid);
  await page.getByRole('navigation',{name:'Workspace navigation'}).getByRole('button',{name:'Quality'}).click();
  const section=page.getByRole('region',{name:'Export cleaned data'});
  await expect(section.getByRole('button',{name:'Export dataset'})).toBeEnabled();
  expect(audit(pid).receipts).toEqual([]);
  // Implicit wrapping labels can include the select's option text.
  // Identify the unique format control by its exact two offered choices.
  const format=section.getByRole('combobox').filter({has:page.locator('option[value="xlsx"]')});
  await expect(format).toHaveCount(1);
  await expect(format.locator('option')).toHaveText(['CSV','Excel XLSX']);
  for(const fmt of ['csv','xlsx']){
    await format.selectOption(fmt);
    await expect(format).toHaveValue(fmt);
    permitted=fmt;
    const metadata=page.waitForResponse(r=>r.url()===API+exportPath&&r.request().method()==='POST');
    const waiting=page.waitForEvent('download');
    await section.getByRole('button',{name:'Export dataset'}).click();
    const download=await waiting;
    expect(await download.failure()).toBeNull();
    expect(download.suggestedFilename()).toBe('pilotodin_b5_browser_cleaned_v0.'+fmt);
    const bytes=readFileSync(await download.path());
    const headers=(await metadata).headers();
    expect(headers['x-pilotodin-export-sha256']).toBe(createHash('sha256').update(bytes).digest('hex'));
    expect(headers['content-length']).toBe(String(bytes.length));
    expect(headers['x-pilotodin-dataset-version']).toBe('0');
    expect(headers['x-pilotodin-exported-rows']).toBe('2');
    if(fmt==='csv'){
      expect(bytes.subarray(0,3).toString('hex')).toBe('efbbbf');
      expect(bytes.toString('utf8')).toContain("A001,'=SUM(1),12");
    }else{
      expect(bytes.subarray(0,4).toString('hex')).toBe('504b0304');
    }
    await expect.poll(()=>audit(pid).receipts.find(r=>r.format===fmt)?.state).toBe('released');
    const receipt=audit(pid).receipts.find(r=>r.format===fmt)!;
    expect(receipt).toMatchObject({size:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex'),scratch_exists:false});
  }
  expect(writes).toEqual(['csv','xlsx']);
  expect(blocked).toEqual([]);
  expect(audit(pid)).toMatchObject({original_matches:true,version:0,original_history:true});
  expect(await (await request.get(API+historyPath)).json()).toEqual(before);
});

test('real HTTP B5 export disconnect interrupts a backpressured response',async({request})=>{
  // Generated ~16 MiB CSV, comfortably under the existing source admission cap.
  const rows=['RecordID,Note',...Array.from({length:16000},(_,i)=>'R'+String(i).padStart(5,'0')+','+'x'.repeat(1000))];
  const imported=await request.post(API+'/api/projects',{multipart:{
    file:{name:'pilotodin_b5_disconnect.csv',mimeType:'text/csv',buffer:Buffer.from(rows.join('\n')+'\n')}
  }});
  expect(imported.status()).toBe(201);
  const pid=(await imported.json()).id as string;
  expect(pid).toMatch(/^[a-f0-9]{32}$/);
  const body=JSON.stringify({version:0,format:'csv'});
  await new Promise<void>((done,fail)=>{
    const capability=process.env.PILOTODIN_DEV_CAPABILITY;
    if(!capability||!/^[0-9a-f]{64}$/.test(capability))return fail(Error('Missing private fixture capability'));
    // Preserve the direct socket-abort witness, outside Playwright trace.
    const req=httpRequest('http://127.0.0.1:8000/api/projects/'+pid+'/quality/export',{
      method:'POST',headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(body),'X-PilotODIN-Dev-Capability':capability}
    },res=>{
      if(res.statusCode!==200){res.resume();fail(Error('Unexpected export status '+res.statusCode));return;}
      res.once('data',(chunk:Buffer)=>{
        expect(chunk.length).toBeGreaterThan(0);
        expect(Number(res.headers['content-length'])).toBeGreaterThan(15*1024*1024);
        // Abort after first bytes, without reading the rest of the large body.
        res.destroy();req.destroy();done();
      });
      res.on('error',()=>{});
    });
    req.setTimeout(30000,()=>{req.destroy();fail(Error('Export timed out'))});
    req.on('error',fail);
    req.end(body);
  });
  await expect.poll(()=>audit(pid).receipts[0]?.state,{timeout:15000}).toBe('interrupted');
  expect(audit(pid)).toMatchObject({original_matches:true,version:0,original_history:true,
    receipts:[{format:'csv',state:'interrupted',reason:'cancelled',scratch_exists:false}]});
});

test('RAPID versioned export current historical filtered CSV XLSX',async({page,context,request})=>{
  const rows=Array.from({length:24},(_,i)=>[
    'C'+String(i+1).padStart(4,'0'),i===2?' North ':i%2===0?'North':'South',String((i+1)*7),i===0?'=SUM(1)':'Normal'
  ]);
  const source=Buffer.from(['OrderID,Segment,Amount,Note',...rows.map(r=>r.join(','))].join('\n')+'\n');
  const imported=await request.post(API+'/api/projects',{multipart:{
    file:{name:'pilotodin_b5_versioned.csv',mimeType:'text/csv',buffer:source}
  }});
  expect(imported.status()).toBe(201);
  const pid=(await imported.json()).id as string;
  expect(pid).toMatch(/^[a-f0-9]{32}$/);
  const root=API+'/api/projects/'+pid+'/quality';
  const q=await (await request.get(root)).json();
  expect(q.version).toBe(0);
  const issue=q.issues.find((x:{kind:string;column:string})=>x.kind==='whitespace'&&x.column==='Segment');
  expect(issue).toBeDefined();
  // Exact synthetic setup via version-bound approval, not a legacy direct write.
  const proposed=await request.post(root+'/proposals',{data:{operation:'approve',expected_version:0,issue_id:issue.id}});
  expect(proposed.status()).toBe(200);
  const receipt=await proposed.json();
  expect(receipt).toMatchObject({project_id:pid,expected_version:0,changed_cells:1});
  const committed=await request.post(root+'/commit',{data:{proposal_id:receipt.proposal_id,proposal_hash:receipt.proposal_hash}});
  expect(committed.status()).toBe(200);
  const before=await (await request.get(root+'/history')).json();
  expect(before.current_version).toBe(1);
  const exportPath='/api/projects/'+pid+'/quality/export';
  type Plan={version:number;format:string;columns:string[]|null;filters:{column:string;operator:string;value:string}[]};
  let permitted:Plan|null=null;
  const blocked:string[]=[];
  const delivered:string[]=[];
  await context.route('**/*',async route=>{
    const req=route.request(),url=new URL(req.url()),method=req.method();
    if(url.origin===UI&&!url.pathname.startsWith('/api/')&&(method==='GET'||method==='HEAD')){await route.continue();return;}
    if(url.origin==='https://fonts.googleapis.com'&&url.pathname==='/css2'&&method==='GET'){
      await route.fulfill({status:200,contentType:'text/css',body:'/* isolated system fonts */'});return;
    }
    if(url.origin===API){
      if(method==='GET'&&(url.pathname==='/api/projects'||url.pathname==='/api/ai/settings'
        ||new RegExp('^/api/projects/'+pid+'(?:/(?:live-profile|quality|quality/history|quality/preview|preparation|features|target-opportunities))?$').test(url.pathname))){
        await route.continue();return;
      }
      if(method==='POST'&&url.pathname===exportPath&&permitted){
        const b=req.postDataJSON();
        if(b.version===permitted.version&&b.format===permitted.format&&JSON.stringify(b.columns)===JSON.stringify(permitted.columns)
          &&JSON.stringify(b.filters)===JSON.stringify(permitted.filters)){
          delivered.push(b.format+':'+b.version);permitted=null;await route.continue();return;
        }
      }
    }
    blocked.push(method+' '+url.pathname);await route.abort('blockedbyclient');
  });
  await page.addInitScript((id:string)=>{
    localStorage.setItem('pilotodin-current',id);
    localStorage.setItem('pilotodin-workspace-tabs-v1-'+id,JSON.stringify(['overview','quality']));
  },pid);
  await page.setViewportSize({width:1028,height:749});
  await page.goto('/#/studio/overview');
  await expect(page.getByRole('combobox',{name:'Switch project'})).toHaveValue(pid);
  await page.getByRole('navigation',{name:'Workspace navigation'}).getByRole('button',{name:'Quality'}).click();
  await expect(page.getByText('WORKING VERSION 1',{exact:true})).toBeVisible();
  const section=page.getByRole('region',{name:'Export cleaned data'});
  const version=section.locator('select').filter({has:page.locator('option[value="1"]')});
  const format=section.locator('select').filter({has:page.locator('option[value="xlsx"]')});
  const filter=section.locator('select').filter({has:page.locator('option[value="Segment"]')});
  await expect(version).toHaveCount(1);
  await expect(filter).toHaveCount(1);
  expect(audit(pid).receipts).toEqual([]);
  const plans:Plan[]=[
    {version:0,format:'csv',columns:null,filters:[]},
    {version:1,format:'csv',columns:null,filters:[]},
    {version:1,format:'xlsx',columns:['OrderID','Segment','Note'],filters:[{column:'Segment',operator:'contains',value:'North'}]}
  ];
  for(const plan of plans){
    await version.selectOption(String(plan.version));
    await format.selectOption(plan.format);
    if(plan.filters.length){
      await filter.selectOption('Segment');
      await section.getByRole('textbox',{name:'Filter contains'}).fill('North');
      await section.locator('summary').click();
      for(const column of plan.columns!)await section.getByRole('checkbox',{name:column,exact:true}).check();
    }
    permitted=plan;
    const metadata=page.waitForResponse(r=>r.url()===API+exportPath&&r.request().method()==='POST');
    const waiting=page.waitForEvent('download');
    await section.getByRole('button',{name:'Export dataset'}).click();
    const download=await waiting;
    expect(await download.failure()).toBeNull();
    // The reviewed export contract explicitly labels filtered downloads.
    expect(download.suggestedFilename()).toBe('pilotodin_b5_versioned_cleaned_v'+plan.version+(plan.filters.length?'_filtered':'')+'.'+plan.format);
    const bytes=readFileSync(await download.path());
    const headers=(await metadata).headers();
    const digest=createHash('sha256').update(bytes).digest('hex');
    expect(headers['x-pilotodin-export-sha256']).toBe(digest);
    expect(headers['content-length']).toBe(String(bytes.length));
    expect(headers['x-pilotodin-dataset-version']).toBe(String(plan.version));
    const selected=rows.map((r,i)=>r.map((v,j)=>j===1&&plan.version===1&&i===2?'North':j===3&&i===0?"'=SUM(1)":v));
    const expected=plan.format==='xlsx'?
      [['OrderID','Segment','Note'],...selected.filter(r=>r[1]==='North').map(r=>[r[0],r[1],r[3]])]:
      [['OrderID','Segment','Amount','Note'],...selected];
    const parsed=JSON.parse(execFileSync('python',['-I','-B','-c',`
import csv,io,json,sys
raw=sys.stdin.buffer.read(65537)
assert 0<len(raw)<=65536
if sys.argv[1]=='csv':
 assert raw.startswith(bytes.fromhex('efbbbf'))
 result=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline='')))
else:
 from openpyxl import load_workbook
 book=load_workbook(io.BytesIO(raw),read_only=True,data_only=False)
 try:
  assert len(book.worksheets)==1
  cells=list(book.worksheets[0].iter_rows())
  assert all(c.data_type!='f' for row in cells for c in row)
  result=[['' if c.value is None else str(c.value) for c in row] for row in cells]
 finally: book.close()
print(json.dumps(result))
`,plan.format],{input:bytes,encoding:'utf8',timeout:10000,env:hostedAuditEnvironment()}));
    expect(parsed).toEqual(expected);
    expect(headers['x-pilotodin-exported-rows']).toBe(String(expected.length-1));
    await expect.poll(()=>audit(pid).receipts.find(r=>r.sha256===digest)?.state).toBe('released');
    expect(audit(pid).receipts.find(r=>r.sha256===digest)).toMatchObject({format:plan.format,size:bytes.length,sha256:digest,scratch_exists:false});
    console.log('RAPID_VERSIONED_EXPORT_PASS '+plan.format+' v'+plan.version+' rows='+(expected.length-1)+' sha256='+digest);
  }
  expect(delivered).toEqual(['csv:0','csv:1','xlsx:1']);
  expect(blocked).toEqual([]);
  expect(await (await request.get(root+'/history')).json()).toEqual(before);
  const result=audit(pid);
  expect(result).toMatchObject({original_matches:true,version:1,original_history:false});
  expect(result.receipts).toHaveLength(3);
  console.log('RAPID_EXPORT_COMPLETE historical=true current=true filtered=true projected=true formula_safe=true original_unchanged=true history_unchanged=true released=3');
});
