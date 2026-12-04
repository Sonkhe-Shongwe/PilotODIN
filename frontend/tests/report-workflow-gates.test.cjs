async function assertReportContract(ts,assert,source){
 const sf=ts.createSourceFile('api.ts',source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TS);
 assert.equal(sf.parseDiagnostics.length,0);
 const defs=sf.statements.filter(n=>ts.isFunctionDeclaration(n)&&n.name?.text==='downloadReportFile');
 assert.equal(defs.length,1);
 const code=ts.transpileModule(defs[0].getText(sf),{compilerOptions:{target:ts.ScriptTarget.ES2021,module:ts.ModuleKind.CommonJS},reportDiagnostics:true});
 assert.equal(code.diagnostics.filter(d=>d.category===ts.DiagnosticCategory.Error).length,0);
 const id='0123456789abcdef0123456789abcdef',prefix='pilotodin_report_0123456789ab_rev7.';
 const route=f=>'/reports/'+id+'/export/'+f+'?revision=7';
 const cases=[
  ['valid HTML','html',prefix+'html','text/html; charset=utf-8','<!doctype html><html>',200,null],
  ['valid PDF','pdf',prefix+'pdf','application/pdf','%PDF-1.7',200,null],
  ['HTML named PDF','html',prefix+'pdf','text/html','<!doctype html>',200,/filename does not match/],
  ['PDF returns HTML','pdf',prefix+'pdf','text/html','<!doctype html>',200,/unexpected file type/],
  ['missing filename','html',null,'text/html','<!doctype html>',200,/filename header is unavailable/],
  ['wrong revision','html',prefix.replace('rev7','rev8')+'html','text/html','<!doctype html>',200,/filename does not match/],
  ['bad HTML signature','html',prefix+'html','text/html','%PDF-1.7',200,/incomplete or invalid/],
  ['bad PDF signature','pdf',prefix+'pdf','application/pdf','<!doctype html>',200,/incomplete or invalid/],
  ['HTTP error','html',prefix+'html','text/html','<!doctype html>',500,/synthetic HTTP failure/],
 ];
 for(const [label,format,filename,mime,content,status,error] of cases){
  let calls=0,checked=0;const headers={'content-type':mime};if(filename!==null)headers['content-disposition']='attachment; filename="'+filename+'"';
  const response=new Response(content,{status,headers});const exports={};
  const fetchLocal=async(p,options)=>{calls++;assert.equal(p,route(format));assert.equal(options.method,'GET');assert.deepEqual(options.headers,{'x-test':'synthetic'});return response;};
  const check=async(r)=>{checked++;assert.equal(r,response);throw Error('synthetic HTTP failure');};
  new Function('exports','fetchLocal','authHeaders','check',code.outputText)(exports,fetchLocal,()=>({'x-test':'synthetic'}),check);
  assert.equal(typeof exports.downloadReportFile,'function');
  if(error)await assert.rejects(()=>exports.downloadReportFile(route(format)),error,label);
  else {const result=await exports.downloadReportFile(route(format));assert.equal(result.filename,prefix+format,label);assert.equal(await result.blob.text(),content,label);}
  assert.equal(calls,1,label);assert.equal(checked,status===500?1:0,label);
 }
 const exports={};let calls=0;
 new Function('exports','fetchLocal','authHeaders','check',code.outputText)(exports,async()=>{calls++;throw Error('unexpected fetch');},()=>({}),async()=>{throw Error('unexpected check');});
 await assert.rejects(()=>exports.downloadReportFile('/reports/'+id+'/export/html?revision=0'),/exact saved report and revision/);
 assert.equal(calls,0,'malformed route must not fetch');
}
const{test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');const read=n=>fs.readFileSync(path.join(__dirname,'../src',n),'utf8');
test('Report composer distinguishes saved revisions, drafts and explicit exports',()=>{const s=read('ReportWorkspace.tsx');assert.match(s,/hasDraftChanges/);assert.match(s,/Save a frozen report revision/);assert.match(s,/Preview report contents/);assert.match(s,/Export HTML/);assert.match(s,/userStartedDraft/);});
test('Saved report download verifies HTML and PDF filename, revision, MIME and signature',async()=>{await assertReportContract(require('typescript'),assert,read('api.ts'));});
