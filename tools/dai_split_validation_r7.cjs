// Bound one-use synthetic DAI runner. No package manager, native desktop, model or CI.
"use strict";
const fs=require("node:fs"),path=require("node:path"),os=require("node:os"),crypto=require("node:crypto");
const {spawnSync}=require("node:child_process");
const C="5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5",T="612c58301e77cfc792a39e08a27946867a473435",P="cfdeb69fb1b29cad2e543deb03a7e4a086b808ad";
const BR="feature/live-dev-workspace-20261023",OP="P4-DAI-SPLIT-VALIDATION-R7-20261204";
const ROOT=path.resolve(__dirname,".."),CAP=2*1024**2;
const R4_RECEIPT="OPERATION=P4-DAI-SPLIT-VALIDATION-R4-20261203\nWINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c\nCANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5\nCANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435\nWINDOWS_NODE=v24.22.0 x64\nR2_R3_TERMINAL_MARKERS=PRESERVED_VERIFIED_NO_TEST_ARTIFACTS\nWINDOWS_ATTEMPT_RESERVED=YES\nRAW_TRANSPORT=PASS blobs=2018 bytes=29210425\nSTAGE=WSL_BACKEND_RUNNING\nR3_WSL_MARKER=PRESERVED_VERIFIED_EMPTY_PRETEST\nWSL_ATTEMPT_RESERVED=YES\nSOURCE_BLOBS=2018\nWSL_METADATA_ADMISSION=PASS_50_PACKAGES\nBACKEND_GROUP=test_p4_dai_expansion.py tests=19 passed=19 failed=0 errors=0 skipped=0\nBACKEND_GROUP=test_p4_autonomous_analysis.py tests=38 passed=38 failed=0 errors=0 skipped=0\nBACKEND_GROUP=test_p4_persistent_analysis.py tests=12 passed=12 failed=0 errors=0 skipped=0\nBACKEND_GROUP=test_p4_persistent_owned_http.py tests=6 passed=6 failed=0 errors=0 skipped=0\nBACKEND_GROUP=test_p4_r03_verified_answers.py tests=42 passed=42 failed=0 errors=0 skipped=0\nBACKEND_GROUP=test_c1_resource_admission.py tests=31 passed=31 failed=0 errors=0 skipped=0\nBACKEND_GROUP=test_c1_resource_autonomy.py tests=29 passed=29 failed=0 errors=0 skipped=0\nBACKEND_GROUP=test_dai_r1_owned_http_generated.py tests=2 passed=2 failed=0 errors=0 skipped=0\nWSL_RETAINED_METADATA=UNCHANGED\nR3_WSL_PRESERVATION=UNCHANGED\nBACKEND_TOTAL_PASSED=179\nWSL_STATUS=PASS\nBACKEND_DISPOSITION=PASS\nWINDOWS_SCOPED_NODE_METADATA=PASS installed=27 optional_absent=60 excluded=3 copied_files=4193 bytes=110129942\nPLAYWRIGHT_QUALIFICATION=NOT_RUN_EXCLUDED\nSTAGE=WINDOWS_FRONTEND_RUNNING\nFRONTEND_GROUP=immutable_lock_structure exit=0\nFRONTEND_GROUP=scoped_compilation_closure exit=1\nBACKEND_DISPOSITION=PASS\nFRONTEND_DISPOSITION=NOT_PASSED\nWINDOWS_RETAINED_METADATA=UNCHANGED\nR2_R3_PRESERVATION=UNCHANGED\nSTOP_STAGE=frontend\nSTOP_REASON=FRONTEND_TYPECHECK_OR_ADMISSION_FAILURE\nSTATUS=STOP_NO_REPLAY\n";
const R5_RECEIPT="OPERATION=P4-DAI-SPLIT-VALIDATION-R5-20261203\nWINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c\nCANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5\nCANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435\nWINDOWS_NODE=v24.22.0 x64\nR2_R3_R4_TERMINAL_MARKERS=VERIFIED_PRESERVED\nBACKEND_PRIOR_EVIDENCE=R4_179_PASS_NOT_RERUN\nWINDOWS_ATTEMPT_RESERVED=YES\nFRONTEND_SOURCE_BLOBS=306\nRAW_TRANSPORT=PASS bytes=2511957\nWINDOWS_SCOPED_NODE_METADATA=PASS installed=27 optional_absent=60 excluded=3 copied_files=4193 bytes=110129942\nPLAYWRIGHT_QUALIFICATION=NOT_RUN_EXCLUDED\nSTAGE=WINDOWS_FRONTEND_RUNNING\nFRONTEND_GROUP=immutable_lock_structure exit=0\nFRONTEND_GROUP=scoped_compilation_closure exit=0\nSCOPED_COMPILATION_FILES=147\nFRONTEND_GROUP=typecheck exit=0\nFRONTEND_GROUP=c5-npm-lock tests=14 passed=14 failed=0 cancelled=0 skipped=0 todo=0\nFRONTEND_GROUP=p1-primary-canvas-exit tests=4 passed=4 failed=0 cancelled=0 skipped=0 todo=0\nFRONTEND_GROUP=column-investigation tests=4 passed=3 failed=1 cancelled=0 skipped=0 todo=0\nFIRST_NODE_FAILURE=Your data includes the dedicated full column investigator in place of shallow table\nBACKEND_PRIOR_EVIDENCE=R4_179_PASS_NOT_RERUN\nFRONTEND_DISPOSITION=NOT_PASSED\nWINDOWS_RETAINED_METADATA=UNCHANGED\nR2_R3_R4_PRESERVATION=UNCHANGED\nSTOP_STAGE=frontend\nSTOP_REASON=FRONTEND_TEST_FAILURE\nSTATUS=STOP_NO_REPLAY\n";
const columnQA="function assertColumnMount(ts,assert,source){\n  const sf=ts.createSourceFile('App.tsx',source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);\n  assert.equal(sf.parseDiagnostics.length,0,'App JSX parses');\n  const text=n=>n.getText(sf);\n  const eq=(n,name)=>ts.isIdentifier(n)&&n.text===name;\n  const binary=(n,op)=>ts.isBinaryExpression(n)&&n.operatorToken.kind===op;\n  const route=n=>binary(n,ts.SyntaxKind.AmpersandAmpersandToken)&&eq(n.right,'profile')&&binary(n.left,ts.SyntaxKind.EqualsEqualsEqualsToken)&&eq(n.left.left,'page')&&ts.isStringLiteral(n.left.right)&&n.left.right.text==='understand';\n  const imports=sf.statements.filter(n=>ts.isImportDeclaration(n)&&ts.isStringLiteral(n.moduleSpecifier)&&n.moduleSpecifier.text==='./ColumnInvestigation'&&n.importClause&&!n.importClause.isTypeOnly&&n.importClause.namedBindings&&ts.isNamedImports(n.importClause.namedBindings)&&n.importClause.namedBindings.elements.some(e=>!e.isTypeOnly&&e.name.text==='ColumnInvestigation'&&(!e.propertyName||e.propertyName.text==='ColumnInvestigation')));\n  assert.equal(imports.length,1,'dedicated component imported');\n  const mounts=[];\n  function walk(n){\n    if(ts.isJsxSelfClosingElement(n)&&text(n.tagName)==='ColumnInvestigation')mounts.push(n);\n    if(ts.isJsxElement(n)&&text(n.openingElement.tagName)==='h2')assert.notEqual(n.children.map(c=>text(c)).join('').trim(),'Column intelligence','no shallow heading');\n    ts.forEachChild(n,walk);\n  }\n  walk(sf);\n  assert.equal(mounts.length,1,'dedicated component mounted once');\n  const m=mounts[0];\n  let within=false;\n  for(let n=m;n.parent;n=n.parent){const p=n.parent;if(binary(p,ts.SyntaxKind.AmpersandAmpersandToken)&&p.right===n&&route(p.left)){within=true;break;}}\n  assert.ok(within,'mount is in understand/profile branch');\n  assert.ok(m.attributes.properties.every(p=>ts.isJsxAttribute(p)),'no spread overriding required props');\n  const prop=name=>{const a=m.attributes.properties.filter(p=>ts.isJsxAttribute(p)&&text(p.name)===name);assert.equal(a.length,1,'one '+name+' prop');assert.ok(a[0].initializer&&ts.isJsxExpression(a[0].initializer)&&a[0].initializer.expression,'expression for '+name);return a[0].initializer.expression;};\n  for(const name of ['key','projectId']){const e=prop(name);assert.ok(ts.isPropertyAccessExpression(e)&&eq(e.expression,'project')&&e.name.text==='id',name+' binds project.id');}\n  assert.ok(eq(prop('versionToken'),'qualityVersion'),'version bound to current quality version');\n  const cb=prop('onUnsavedChange');\n  assert.ok(ts.isArrowFunction(cb)&&cb.parameters.length===1&&eq(cb.parameters[0].name,'dirty')&&ts.isBlock(cb.body),'unsaved callback');\n  const stmts=cb.body.statements;\n  assert.equal(stmts.length,2,'callback retains embedded guard and draft routing');\n  const [guard,change]=stmts;\n  assert.ok(ts.isIfStatement(guard)&&eq(guard.expression,'embedded')&&ts.isReturnStatement(guard.thenStatement)&&!guard.thenStatement.expression&&!guard.elseStatement,'embedded guard');\n  function call(st,name){return st&&ts.isExpressionStatement(st)&&ts.isCallExpression(st.expression)&&eq(st.expression.expression,name)&&!!st.expression.questionDotToken&&st.expression.arguments.length===1&&ts.isStringLiteral(st.expression.arguments[0])&&st.expression.arguments[0].text==='understand';}\n  assert.ok(ts.isIfStatement(change)&&eq(change.expression,'dirty')&&call(change.thenStatement,'onPrimaryDraftEdited')&&call(change.elseStatement,'onPrimaryDraftCleared'),'unsaved draft notifications');\n}\nconst {test}=require('node:test');\nconst assert=require('node:assert/strict');\nconst fs=require('node:fs');\nconst path=require('node:path');\nconst src=fs.readFileSync(path.join(__dirname,'../src/ColumnInvestigation.tsx'),'utf8');\nconst app=fs.readFileSync(path.join(__dirname,'../src/App.tsx'),'utf8');\nconst css=fs.readFileSync(path.join(__dirname,'../src/column-investigation.css'),'utf8');\n\ntest('Your data includes the dedicated full column investigator in place of shallow table',()=>{\n assert.match(app,/import \\{ColumnInvestigation\\} from '\\.\\/ColumnInvestigation'/);\n assertColumnMount(require('typescript'),assert,app);\n assert.doesNotMatch(app,/<h2>Column intelligence<\\/h2>/);\n});\n\ntest('dictionary exposes physical dtype and explicitly provisional analytical role',()=>{\n assert.match(src,/STORED DTYPE/);\n assert.match(src,/ANALYTICAL ROLE/);\n assert.match(src,/Stored dtype/);\n assert.match(src,/role_explanation/);\n assert.match(src,/Date-like and numeric-like strings remain text/);\n assert.match(src,/Sort columns/);\n assert.match(src,/Search columns by name or type/);\n});\n\ntest('column drill-down is version-aware, bounded and does not mutate source data',()=>{\n assert.match(src,/get<Dictionary>\\(\\`\\/projects\\/\\$\\{projectId\\}\\/columns\\/overview\\`\\)/);\n assert.match(src,/expected_version=\\$\\{dictionary\\.version\\}/);\n assert.match(src,/setDictionary\\(null\\);setDetail\\(null\\);setSelected\\(''\\)/);\n assert.match(src,/if\\(data\\.version!==dictionary\\.version\\)/);\n assert.match(src,/sample_rows/);\n assert.match(src,/invalid_or_nonfinite/);\n assert.doesNotMatch(src,/post<|put<|deleteRequest/);\n});\n\ntest('responsive inspector supports row examples and consistent focus states',()=>{\n assert.match(src,/Most frequent values/);\n assert.match(src,/Numerical profile/);\n assert.match(src,/Source-order sample/);\n assert.match(src,/aria-pressed=\\{selected===col\\.name\\}/);\n assert.match(css,/@media\\(max-width:1050px\\)/);\n assert.match(css,/\\.po-col-field:focus-visible/);\n});\n";
const R6_RECEIPT="OPERATION=P4-DAI-SPLIT-VALIDATION-R6-20261204\nWINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c\nCANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5\nCANDIDATE_TREE=612c58301e77cfc792a39e08a27946867a473435\nWINDOWS_NODE=v24.22.0 x64\nR2_R3_R4_R5_TERMINAL_MARKERS=VERIFIED_PRESERVED\nFRONTEND_PRIOR_EVIDENCE=R5_18_FULL_GROUP_PASS_NOT_RERUN\nBACKEND_PRIOR_EVIDENCE=R4_179_PASS_NOT_RERUN\nWINDOWS_ATTEMPT_RESERVED=YES\nFRONTEND_SOURCE_BLOBS=306\nRAW_TRANSPORT=PASS bytes=2511957\nWINDOWS_SCOPED_NODE_METADATA=PASS installed=27 optional_absent=60 excluded=3 copied_files=4193 bytes=110129942\nPLAYWRIGHT_QUALIFICATION=NOT_RUN_EXCLUDED\nCOLUMN_QA_BLOB=8d6810f2762584d6d5b0f696e29fcea87501889d\nSTAGE=WINDOWS_FRONTEND_RUNNING\nFRONTEND_GROUP=immutable_lock_structure exit=0\nFRONTEND_GROUP=scoped_compilation_closure exit=0\nSCOPED_COMPILATION_FILES=147\nFRONTEND_GROUP=typecheck exit=0\nFRONTEND_GROUP=column_investigation_corrected tests=4 passed=4 failed=0 cancelled=0 skipped=0 todo=0\nFRONTEND_GROUP=p1-quality-investigation-staleness tests=9 passed=9 failed=0 cancelled=0 skipped=0 todo=0\nFRONTEND_GROUP=report-workflow-gates tests=2 passed=1 failed=1 cancelled=0 skipped=0 todo=0\nFIRST_NODE_FAILURE=HTML fallback filename never falsely uses pdf extension\nBACKEND_PRIOR_EVIDENCE=R4_179_PASS_NOT_RERUN\nFRONTEND_DISPOSITION=NOT_PASSED\nWINDOWS_RETAINED_METADATA=UNCHANGED\nR2_R3_R4_R5_PRESERVATION=UNCHANGED\nSTOP_STAGE=frontend\nSTOP_REASON=FRONTEND_TEST_FAILURE\nSTATUS=STOP_NO_REPLAY\n";
const reportQA="async function assertReportContract(ts,assert,source){\n const sf=ts.createSourceFile('api.ts',source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TS);\n assert.equal(sf.parseDiagnostics.length,0);\n const defs=sf.statements.filter(n=>ts.isFunctionDeclaration(n)&&n.name?.text==='downloadReportFile');\n assert.equal(defs.length,1);\n const code=ts.transpileModule(defs[0].getText(sf),{compilerOptions:{target:ts.ScriptTarget.ES2021,module:ts.ModuleKind.CommonJS},reportDiagnostics:true});\n assert.equal(code.diagnostics.filter(d=>d.category===ts.DiagnosticCategory.Error).length,0);\n const id='0123456789abcdef0123456789abcdef',prefix='pilotodin_report_0123456789ab_rev7.';\n const route=f=>'/reports/'+id+'/export/'+f+'?revision=7';\n const cases=[\n  ['valid HTML','html',prefix+'html','text/html; charset=utf-8','<!doctype html><html>',200,null],\n  ['valid PDF','pdf',prefix+'pdf','application/pdf','%PDF-1.7',200,null],\n  ['HTML named PDF','html',prefix+'pdf','text/html','<!doctype html>',200,/filename does not match/],\n  ['PDF returns HTML','pdf',prefix+'pdf','text/html','<!doctype html>',200,/unexpected file type/],\n  ['missing filename','html',null,'text/html','<!doctype html>',200,/filename header is unavailable/],\n  ['wrong revision','html',prefix.replace('rev7','rev8')+'html','text/html','<!doctype html>',200,/filename does not match/],\n  ['bad HTML signature','html',prefix+'html','text/html','%PDF-1.7',200,/incomplete or invalid/],\n  ['bad PDF signature','pdf',prefix+'pdf','application/pdf','<!doctype html>',200,/incomplete or invalid/],\n  ['HTTP error','html',prefix+'html','text/html','<!doctype html>',500,/synthetic HTTP failure/],\n ];\n for(const [label,format,filename,mime,content,status,error] of cases){\n  let calls=0,checked=0;const headers={'content-type':mime};if(filename!==null)headers['content-disposition']='attachment; filename=\"'+filename+'\"';\n  const response=new Response(content,{status,headers});const exports={};\n  const fetchLocal=async(p,options)=>{calls++;assert.equal(p,route(format));assert.equal(options.method,'GET');assert.deepEqual(options.headers,{'x-test':'synthetic'});return response;};\n  const check=async(r)=>{checked++;assert.equal(r,response);throw Error('synthetic HTTP failure');};\n  new Function('exports','fetchLocal','authHeaders','check',code.outputText)(exports,fetchLocal,()=>({'x-test':'synthetic'}),check);\n  assert.equal(typeof exports.downloadReportFile,'function');\n  if(error)await assert.rejects(()=>exports.downloadReportFile(route(format)),error,label);\n  else {const result=await exports.downloadReportFile(route(format));assert.equal(result.filename,prefix+format,label);assert.equal(await result.blob.text(),content,label);}\n  assert.equal(calls,1,label);assert.equal(checked,status===500?1:0,label);\n }\n const exports={};let calls=0;\n new Function('exports','fetchLocal','authHeaders','check',code.outputText)(exports,async()=>{calls++;throw Error('unexpected fetch');},()=>({}),async()=>{throw Error('unexpected check');});\n await assert.rejects(()=>exports.downloadReportFile('/reports/'+id+'/export/html?revision=0'),/exact saved report and revision/);\n assert.equal(calls,0,'malformed route must not fetch');\n}\nconst{test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');const read=n=>fs.readFileSync(path.join(__dirname,'../src',n),'utf8');\ntest('Report composer distinguishes saved revisions, drafts and explicit exports',()=>{const s=read('ReportWorkspace.tsx');assert.match(s,/hasDraftChanges/);assert.match(s,/Save a frozen report revision/);assert.match(s,/Preview report contents/);assert.match(s,/Export HTML/);assert.match(s,/userStartedDraft/);});\ntest('Saved report download verifies HTML and PDF filename, revision, MIME and signature',async()=>{await assertReportContract(require('typescript'),assert,read('api.ts'));});\n";
const receipt=[];
function emit(k,v){const s=k+"="+v;receipt.push(s);console.log(s)}
function need(ok,label){if(!ok)throw new Error(label)}
const blob=b=>crypto.createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex");
const digest=b=>crypto.createHash("sha256").update(b).digest("hex");
const same=(a,b)=>path.resolve(a).toLowerCase()===path.resolve(b).toLowerCase();
const gitEnv={...process.env,GIT_NO_LAZY_FETCH:"1",GIT_TERMINAL_PROMPT:"0",GIT_OPTIONAL_LOCKS:"0"};
delete gitEnv.GIT_DIR;delete gitEnv.GIT_WORK_TREE;delete gitEnv.GIT_INDEX_FILE;
function execute(exe,args,options={}){
  const r=spawnSync(exe,args,{cwd:ROOT,windowsHide:true,encoding:null,timeout:30000,maxBuffer:CAP,...options});
  need(!r.error && r.signal===null && Number.isInteger(r.status),"SUBPROCESS_UNKNOWN");
  return r;
}
function git(args,maxBuffer=CAP){const r=execute("git.exe",args,{env:gitEnv,maxBuffer,timeout:60000});need(r.status===0,"GIT_LOCAL_COMMAND");return r.stdout}
function gitText(args){return git(args).toString("utf8").trim()}
function checkPath(p){const st=fs.lstatSync(p);need(!st.isSymbolicLink()&&same(fs.realpathSync.native(p),p),"LINK_OR_REPARSE");return st}
function writeNew(p,b){fs.writeFileSync(p,b,{flag:"wx"})}
const EXCLUDED=new Set(["node_modules/@playwright/test","node_modules/playwright","node_modules/playwright-core"]);
const excludedKey=key=>[...EXCLUDED].some(k=>key===k||key.startsWith(k+"/"));
const excludedRequest=req=>typeof req==="string"&&/^(?:@playwright\/test|playwright|playwright-core)(?:\/|$)/i.test(req);
function excludedPath(rel){return excludedKey(rel)||/^node_modules\/\.bin\/playwright(?:-core)?(?:\.cmd|\.ps1)?$/i.test(rel)}
function snapshotPrevious(temp,allowCurrent=false){
  const names=["PilotODIN-DAI-SPLIT-R2-20261203","PilotODIN-DAI-SPLIT-R3-20261203"];
  const markers=fs.readdirSync(temp).filter(n=>/dai.*(split|validat)|(?:split|validat).*dai/i.test(n));
  const r4="PilotODIN-DAI-SPLIT-R4-20261203";
  const r5="PilotODIN-DAI-SPLIT-R5-20261203";
  const r6="PilotODIN-DAI-SPLIT-R6-20261204";
  const permitted=[...names,r4,r5,r6,...(allowCurrent?["PilotODIN-DAI-SPLIT-R7-20261204"]:[])].sort();
  need(JSON.stringify(markers.sort())===JSON.stringify(permitted),"PRIOR_DAI_WINDOWS_ATTEMPT_UNRECONCILED");
  const common=["WINDOWS_NODE_SHA256=ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c","CANDIDATE="+C,"CANDIDATE_TREE="+T,"WINDOWS_NODE=v24.22.0 x64"];
  const records=[
    {name:names[0],root:["candidate.tar","frontend","manifest.json","receipt.txt"],files:["candidate.tar","manifest.json","receipt.txt","frontend/package-lock.json","frontend/package.json"],
     receipt:["OPERATION=P4-DAI-SPLIT-VALIDATION-R2-20261203",...common,"WINDOWS_ATTEMPT_RESERVED=YES","STOP_STAGE=windows_dependency_admission","STOP_REASON=NODE_PACKAGE_VERSION","STATUS=STOP_NO_REPLAY"]},
    {name:names[1],root:["candidate.tar","manifest.json","receipt.txt","wsl.err","wsl.out"],files:["candidate.tar","manifest.json","receipt.txt","wsl.err","wsl.out"],
     receipt:["OPERATION=P4-DAI-SPLIT-VALIDATION-R3-20261203",...common,"R2_TERMINAL_MARKER=PRESERVED_VERIFIED_NO_TEST_ARTIFACTS","WINDOWS_ATTEMPT_RESERVED=YES","STAGE=WSL_BACKEND_RUNNING","WSL_ATTEMPT_RESERVED=YES","WSL_STATUS=STOP","WSL_STOP=ARCHIVE_SIZE","BACKEND_DISPOSITION=NOT_PASSED","FRONTEND_DISPOSITION=NOT_PASSED","R2_PRESERVATION=UNCHANGED","STOP_STAGE=wsl_backend","STOP_REASON=WSL_FAILED_OR_INCOMPLETE","STATUS=STOP_NO_REPLAY"]}
  ];
  const out=[];
  for(const record of records){
    const prior=path.join(temp,record.name);checkPath(prior);checkReparse(prior);
    need(JSON.stringify(fs.readdirSync(prior).sort())===JSON.stringify(record.root),"PRIOR_UNEXPECTED_ARTIFACT");
    if(record.name===names[0]){
      const front=path.join(prior,"frontend");checkPath(front);
      need(JSON.stringify(fs.readdirSync(front).sort())===JSON.stringify(["package-lock.json","package.json"]),"R2_UNEXPECTED_FRONTEND_ARTIFACT");
    }
    for(const rel of record.files){
      const f=path.join(prior,...rel.split("/"));const st=checkPath(f);
      need(st.isFile()&&st.size<=(rel==="candidate.tar"?64*1024**2:CAP)&&(st.size>0||rel==="wsl.err"),"PRIOR_ARTIFACT_CUSTODY");
      const raw=fs.readFileSync(f);
      if(rel==="receipt.txt")need(raw.toString("utf8").replace(/\r\n/g,"\n")===record.receipt.join("\n")+"\n","PRIOR_RECEIPT_MISMATCH");
      if(rel==="frontend/package-lock.json")need(blob(raw)==="5ee5736f9672e117c981b97446376cfb907d27c6","R2_LOCK_DRIFT");
      if(rel==="wsl.out")need(raw.toString("utf8").replace(/\r\n/g,"\n").split("\n").filter(Boolean).join("\n")==="WSL_ATTEMPT_RESERVED=YES\nWSL_STATUS=STOP\nWSL_STOP=ARCHIVE_SIZE","R3_WORKER_RECEIPT_MISMATCH");
      out.push([record.name+"/"+rel,digest(raw)]);
    }
  }
  const r4path=path.join(temp,r4);checkPath(r4path);checkReparse(r4path);
  const rootExpected=["candidate.raw","frontend","home","immutable_lock_structure.err","immutable_lock_structure.out","manifest.json","receipt.txt","scoped_compilation_closure.err","scoped_compilation_closure.out","tmp","wsl.err","wsl.out"];
  need(JSON.stringify(fs.readdirSync(r4path).sort())===JSON.stringify(rootExpected),"R4_UNEXPECTED_ARTIFACT");
  for(const name of ["receipt.txt","wsl.out","scoped_compilation_closure.err"]){const st=checkPath(path.join(r4path,name));need(st.isFile()&&st.size<=CAP,"R4_RECEIPT_BOUND");}
  const terminal=fs.readFileSync(path.join(r4path,"receipt.txt"),"utf8").replace(/\r\n/g,"\n");
  need(terminal===R4_RECEIPT,"R4_RECEIPT_MISMATCH");
  const workerLines=terminal.split("\n").filter(l=>/^(SOURCE_BLOBS|WSL_ATTEMPT_RESERVED|WSL_METADATA_ADMISSION|BACKEND_GROUP|WSL_RETAINED_METADATA|BACKEND_TOTAL_PASSED|WSL_STATUS|R3_WSL_MARKER|R3_WSL_PRESERVATION)=/.test(l));
  const workerText=fs.readFileSync(path.join(r4path,"wsl.out"),"utf8").replace(/\r\n/g,"\n");
  need(JSON.stringify(workerText.split("\n").filter(l=>/^(SOURCE_BLOBS|WSL_ATTEMPT_RESERVED|WSL_METADATA_ADMISSION|BACKEND_GROUP|WSL_RETAINED_METADATA|BACKEND_TOTAL_PASSED|WSL_STATUS|R3_WSL_MARKER|R3_WSL_PRESERVATION)=/.test(l)))===JSON.stringify(workerLines),"R4_BACKEND_RECEIPT_MISMATCH");
  need(/Error: EXCLUDED_SOURCE_REFERENCE\b/.test(fs.readFileSync(path.join(r4path,"scoped_compilation_closure.err"),"utf8")),"R4_CLOSURE_RECEIPT_MISMATCH");
  need(!fs.existsSync(path.join(r4path,"typecheck.out")),"R4_FRONTEND_EXECUTION_UNCERTAIN");
  let files=0,bytes=0;
  function walk(p,rel){
    const st=checkPath(p);
    if(st.isDirectory()){
      out.push([rel,"directory"]);
      for(const name of fs.readdirSync(p).sort())walk(path.join(p,name),rel+"/"+name);
    }else{
      need(st.isFile(),"R4_NONREGULAR_ARTIFACT");
      files++;bytes+=st.size;
      need(files<=50000&&bytes<=1024**3&&st.size<=64*1024**2,"R4_CUSTODY_BOUND");
      out.push([rel,digest(fs.readFileSync(p))]);
    }
  }
  walk(r4path,r4);
  const r5path=path.join(temp,r5);checkPath(r5path);checkReparse(r5path);
  const r5Root=["frontend.raw","frontend","home","tmp","manifest.json","receipt.txt",...["immutable_lock_structure","scoped_compilation_closure","typecheck","c5-npm-lock","p1-primary-canvas-exit","column-investigation"].flatMap(n=>[n+".err",n+".out"])].sort();
  need(JSON.stringify(fs.readdirSync(r5path).sort())===JSON.stringify(r5Root),"R5_UNEXPECTED_ARTIFACT");
  function retainedText(name){const f=path.join(r5path,name);const st=checkPath(f);need(st.isFile()&&st.size<=CAP,"R5_RECEIPT_BOUND");return fs.readFileSync(f,"utf8").replace(/\r\n/g,"\n");}
  need(retainedText("receipt.txt")===R5_RECEIPT,"R5_RECEIPT_MISMATCH");
  need(/^SCOPED_COMPILATION_FILES=147$/m.test(retainedText("scoped_compilation_closure.out")),"R5_CLOSURE_RECEIPT_MISMATCH");
  for(const [name,n,p,f] of [["c5-npm-lock",14,14,0],["p1-primary-canvas-exit",4,4,0],["column-investigation",4,3,1]]){
    const log=retainedText(name+".out");
    const expected={tests:n,pass:p,fail:f,cancelled:0,skipped:0,todo:0};
    for(const [k,v] of Object.entries(expected))need(new RegExp("^# "+k+" "+v+"$","m").test(log),"R5_TAP_RECEIPT_MISMATCH");
    if(f)need(/^not ok \d+ - Your data includes the dedicated full column investigator in place of shallow table$/m.test(log),"R5_FAILURE_RECEIPT_MISMATCH");
  }
  walk(r5path,r5);
  const r6path=path.join(temp,r6);checkPath(r6path);checkReparse(r6path);
  const r6Root=["frontend.raw","frontend","home","tmp","manifest.json","receipt.txt",...["immutable_lock_structure","scoped_compilation_closure","typecheck","column_investigation_corrected","p1-quality-investigation-staleness","report-workflow-gates"].flatMap(n=>[n+".err",n+".out"])].sort();
  need(JSON.stringify(fs.readdirSync(r6path).sort())===JSON.stringify(r6Root),"R6_UNEXPECTED_ARTIFACT");
  function r6Text(name){const f=path.join(r6path,name);const st=checkPath(f);need(st.isFile()&&st.size<=CAP,"R6_RECEIPT_BOUND");return fs.readFileSync(f,"utf8").replace(/\r\n/g,"\n");}
  need(r6Text("receipt.txt")===R6_RECEIPT,"R6_RECEIPT_MISMATCH");
  need(/^SCOPED_COMPILATION_FILES=147$/m.test(r6Text("scoped_compilation_closure.out")),"R6_CLOSURE_RECEIPT_MISMATCH");
  for(const [name,n,p,f] of [["column_investigation_corrected",4,4,0],["p1-quality-investigation-staleness",9,9,0],["report-workflow-gates",2,1,1]]){
    const log=r6Text(name+".out");
    const expected={tests:n,pass:p,fail:f,cancelled:0,skipped:0,todo:0};
    for(const [k,v] of Object.entries(expected))need(new RegExp("^# "+k+" "+v+"$","m").test(log),"R6_TAP_RECEIPT_MISMATCH");
    if(f)need(/^not ok \d+ - HTML fallback filename never falsely uses pdf extension$/m.test(log),"R6_FAILURE_RECEIPT_MISMATCH");
  }
  const oldQA=path.join(r6path,"frontend","tests","dai-r6-column-investigation.test.cjs");
  const oldQAStat=checkPath(oldQA);need(oldQAStat.isFile()&&oldQAStat.size<=CAP&&blob(fs.readFileSync(oldQA))==="8d6810f2762584d6d5b0f696e29fcea87501889d","R6_COLUMN_QA_DRIFT");
  walk(r6path,r6);
  return out;
}
function rawTransport(rows, run, expectedCount, expectedBytes){
  need(rows.length===expectedCount&&rows.reduce((a,b)=>a+b.size,0)===expectedBytes&&expectedBytes<=64*1024**2,"TREE_TOTAL");
  const paths=new Set();
  for(const row of rows){
    const n=row.path,parts=n.split("/");
    need(n.length>0&&n.length<=500&&parts.every(p=>p&&p!=="."&&p!==".."&&!/[\\:<>|"*?\x00-\x1f]/.test(p)&&!/[ .]$/.test(p)&&!/^(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?$/i.test(p))&&!paths.has(n.toLowerCase())&&["100644","100755"].includes(row.mode)&&/^[0-9a-f]{40}$/.test(row.sha)&&Number.isSafeInteger(row.size)&&row.size>=0&&row.size<=CAP,"TREE_MEMBER");
    paths.add(n.toLowerCase());
  }
  const input=Buffer.from(rows.map(r=>r.sha+"\n").join(""),"ascii"),raw=run(input);
  need(Buffer.isBuffer(raw)&&raw.length<=64*1024**2,"RAW_BATCH_BOUND");
  let offset=0;const chunks=[];
  for(const row of rows){
    const end=raw.indexOf(10,offset);need(end>=offset&&end-offset<=100,"RAW_HEADER");
    need(raw.toString("ascii",offset,end)===row.sha+" blob "+row.size,"RAW_HEADER");
    offset=end+1;const data=raw.subarray(offset,offset+row.size);
    need(data.length===row.size&&blob(data)===row.sha&&raw[offset+row.size]===10,"RAW_BLOB");
    chunks.push(data);offset+=row.size+1;
  }
  need(offset===raw.length,"RAW_TRAILING_BYTES");
  return Buffer.concat(chunks,expectedBytes);
}
function copyModules(src,dst){
  let files=0,bytes=0;const inventory=[];
  function walk(a,b,rel){
    if(excludedPath(rel))return;
    const st=checkPath(a);
    if(st.isDirectory()){fs.mkdirSync(b);for(const name of fs.readdirSync(a).sort())walk(path.join(a,name),path.join(b,name),rel+"/"+name);}
    else{
      need(st.isFile(),"NONREGULAR_NODE_MEMBER");files++;bytes+=st.size;
      need(files<=50000&&bytes<=1024**3,"NODE_COPY_BOUNDS");
      fs.copyFileSync(a,b,fs.constants.COPYFILE_EXCL);
      if(path.basename(a)==="package.json")inventory.push([rel,digest(fs.readFileSync(a))]);
    }
  }
  walk(src,dst,"node_modules");
  return {files,bytes,inventory};
}
function packageInventory(root,lock,owner){
  const result=[],absent=[],excluded=[];
  const mandatory=new Set(["node_modules/@esbuild/win32-x64","node_modules/@rollup/rollup-win32-x64-msvc","node_modules/@tauri-apps/cli-win32-x64-msvc"]);
  need(Object.keys(lock.packages).length===91,"LOCK_ENTRY_COUNT");
  for(const [key,item] of Object.entries(lock.packages)){
    if(!key)continue;
    need(/^node_modules\/(?:@[\w.-]+\/)?[\w.-]+$/.test(key),"LOCK_PATH");
    const dir=path.join(root,...key.split("/")),f=path.join(dir,"package.json");
    if(EXCLUDED.has(key)){
      need(item.version==="1.65.1","EXCLUDED_LOCK_DRIFT");
      if(!owner){need(!fs.existsSync(dir),"EXCLUDED_PACKAGE_PRESENT");continue}
      checkPath(dir);checkPath(f);const raw=fs.readFileSync(f);need(raw.length<=CAP,"EXCLUDED_METADATA_CAP");
      const p=JSON.parse(raw);need(p.name===key.slice("node_modules/".length)&&p.version==="1.64.1","EXCLUDED_OWNER_METADATA_DRIFT");
      excluded.push([key,p.version,digest(raw)]);continue;
    }
    for(const field of ["dependencies","optionalDependencies","peerDependencies"]){
      need(!Object.keys(item[field]||{}).some(excludedRequest),"EXCLUDED_DEPENDENCY_REACHABLE");
    }
    if(!fs.existsSync(dir)){need(item.optional===true&&!mandatory.has(key),"MISSING_REQUIRED_NODE_PACKAGE");absent.push(key);continue}
    need((!item.os||item.os.includes("win32"))&&(!item.cpu||item.cpu.includes("x64"))&&!item.libc,"WRONG_NODE_PLATFORM");
    checkPath(dir);checkPath(f);const raw=fs.readFileSync(f);need(raw.length<=CAP,"NODE_PACKAGE_METADATA_CAP");
    const p=JSON.parse(raw);if(p.version!==item.version||p.name!==key.slice("node_modules/".length)){
      emit("NODE_METADATA_MISMATCH",key);throw Error("NODE_PACKAGE_VERSION");
    }
    for(const field of ["dependencies","optionalDependencies","peerDependencies"]){
      need(!Object.keys(p[field]||{}).some(excludedRequest),"EXCLUDED_INSTALLED_DEPENDENCY_REACHABLE");
    }
    result.push([key,p.version,digest(raw)]);
  }
  checkPath(path.join(root,"node_modules",".bin","vite.cmd"));
  need(owner?excluded.length===3:excluded.length===0,"EXCLUSION_COUNT");
  return {result,absent,excluded};
}
function checkReparse(modules){
  // Enumerate each level, reject Windows reparse attributes before descent.
  const ps=String.raw`$ErrorActionPreference='Stop';$q=New-Object 'System.Collections.Generic.Stack[string]';$q.Push($env:DAI_MODULE_ROOT);$n=0;while($q.Count){$p=$q.Pop();$a=[IO.File]::GetAttributes($p);if(($a -band [IO.FileAttributes]::ReparsePoint)-ne 0){exit 3};if(($a -band [IO.FileAttributes]::Directory)-ne 0){foreach($c in [IO.Directory]::EnumerateFileSystemEntries($p)){$q.Push($c)}}else{$n++;if($n -gt 50000){exit 4}}};exit 0`;
  const r=execute("powershell.exe",["-NoProfile","-NonInteractive","-Command",ps],{timeout:120000,env:{...process.env,DAI_MODULE_ROOT:modules}});
  need(r.status===0,"WINDOWS_REPARSE_OR_COPY_BOUND");
}
const closureGuard="\"use strict\";\nconst fs=require(\"node:fs\"),path=require(\"node:path\"),Module=require(\"node:module\");\nconst root=path.resolve(__dirname);\nconst denied=req=>typeof req===\"string\"&&/(?:^|[\\\\/])(?:@playwright[\\\\/]test|playwright|playwright-core)(?:[\\\\/]|$)/i.test(req);\nfunction inside(p){const rel=path.relative(root,path.resolve(p));return !path.isAbsolute(rel)&&rel!==\"..\"&&!rel.startsWith(\"..\"+path.sep)}\nconst resolve=Module._resolveFilename;\nModule._resolveFilename=function(req,...args){\n  if(denied(req))throw Error(\"EXCLUDED_PLAYWRIGHT_REQUEST\");\n  const actual=resolve.call(this,req,...args);\n  if(!Module.isBuiltin(actual)&&(!inside(actual)||denied(actual)))throw Error(\"OUTSIDE_SCOPED_FRONTEND_RESOLUTION\");\n  return actual;\n};\n";
const closureProbe="\"use strict\";\nconst fs=require(\"node:fs\"),path=require(\"node:path\"),ts=require(\"typescript\");\nconst root=path.resolve(__dirname),cap=2*1024**2;\nconst denied=req=>typeof req===\"string\"&&/(?:^|[\\\\/])(?:@playwright[\\\\/]test|playwright|playwright-core)(?:[\\\\/]|$)/i.test(req);\nfunction check(p){\n  const rel=path.relative(root,path.resolve(p)),normal=rel.replace(/\\\\/g,\"/\");\n  if(path.isAbsolute(rel)||normal===\"..\"||normal.startsWith(\"../\")||denied(normal))throw Error(\"OUTSIDE_SCOPED_COMPILATION\");\n  const actual=fs.realpathSync.native(p),resolved=path.relative(root,actual).replace(/\\\\/g,\"/\");\n  if(path.isAbsolute(resolved)||resolved===\"..\"||resolved.startsWith(\"../\")||denied(resolved))throw Error(\"OUTSIDE_SCOPED_REALPATH\");\n  return normal;\n}\nfunction checkModuleSyntax(ts,sf,denied){\n  function spec(node,kind){\n    if(!node||!ts.isStringLiteralLike(node))throw Error(\"DYNAMIC_MODULE_SPECIFIER\");\n    if(denied(node.text))throw Error(kind);\n  }\n  const prep=ts.preProcessFile(sf.text,true,true);\n  for(const imp of prep.importedFiles)if(denied(imp.fileName))throw Error(\"EXCLUDED_IMPORT\");\n  for(const ref of [...prep.typeReferenceDirectives,...prep.referencedFiles])if(denied(ref.fileName))throw Error(\"EXCLUDED_REFERENCE\");\n  function visit(n){\n    if(ts.isImportDeclaration(n)||ts.isExportDeclaration(n)){\n      if(n.moduleSpecifier)spec(n.moduleSpecifier,\"EXCLUDED_STATIC_IMPORT\");\n    }else if(ts.isImportEqualsDeclaration(n)&&ts.isExternalModuleReference(n.moduleReference)){\n      spec(n.moduleReference.expression,\"EXCLUDED_IMPORT_EQUALS\");\n    }else if(ts.isImportTypeNode(n)&&ts.isLiteralTypeNode(n.argument)){\n      spec(n.argument.literal,\"EXCLUDED_IMPORT_TYPE\");\n    }else if(ts.isCallExpression(n)){\n      const e=n.expression;\n      const isRequire=ts.isIdentifier(e)&&e.text===\"require\";\n      const isMember=ts.isPropertyAccessExpression(e)&&ts.isIdentifier(e.expression)&&((e.expression.text===\"require\"&&e.name.text===\"resolve\")||(e.expression.text===\"module\"&&e.name.text===\"require\"));\n      if(e.kind===ts.SyntaxKind.ImportKeyword||isRequire||isMember)spec(n.arguments[0],\"EXCLUDED_DYNAMIC_IMPORT\");\n    }\n    ts.forEachChild(n,visit);\n  }\n  visit(sf);\n}\nconst cfg=ts.readConfigFile(path.join(root,\"tsconfig.json\"),ts.sys.readFile);\nif(cfg.error)throw Error(\"TSC_CONFIG\");\nconst parsed=ts.parseJsonConfigFileContent(cfg.config,ts.sys,root);\nif(parsed.errors.length)throw Error(\"TSC_CONFIG\");\nfor(const p of parsed.fileNames)check(p);\nconst program=ts.createProgram(parsed.fileNames,parsed.options);\nlet count=0;\nfunction scan(sf,rel){\n  try{checkModuleSyntax(ts,sf,denied)}catch(e){\n    console.log(\"CLOSURE_FAILURE=\"+(/^[A-Z_]+$/.test(e.message)?e.message:\"SYNTAX_SCAN_ERROR\"));\n    console.log(\"CLOSURE_FILE=\"+(/^[A-Za-z0-9_@./ -]{1,240}$/.test(rel)?rel:\"RETAINED_IN_PRIVATE_LOG\"));\n    throw e;\n  }\n}\nfor(const sf of program.getSourceFiles()){\n  const rel=check(sf.fileName);\n  if(Buffer.byteLength(sf.text)>cap)throw Error(\"SOURCE_SCAN_BOUND\");\n  // All actual resolution paths are checked, including third-party declarations.\n  // Scan application files and declarations for actual import syntax, not comments.\n  scan(sf,rel);\n  count++;\n}\nfor(const rel of [\"scripts/verify-npm-lock.mjs\",\"tests/c5-npm-lock.test.cjs\",\"tests/p1-primary-canvas-exit.test.cjs\",\"tests/column-investigation.test.cjs\",\"tests/p1-quality-investigation-staleness.test.cjs\",\"tests/report-workflow-gates.test.cjs\",\"tests/dai-r1-guided-structured.test.cjs\",\"tests/dai-r6-column-investigation.test.cjs\",\"tests/dai-r7-report-workflow.test.cjs\"]){\n  const p=path.join(root,...rel.split(\"/\"));check(p);const raw=fs.readFileSync(p);if(raw.length>cap)throw Error(\"SOURCE_SCAN_BOUND\");\n  scan(ts.createSourceFile(p,raw.toString(\"utf8\"),ts.ScriptTarget.Latest,true,ts.ScriptKind.JS),rel);\n}\nconsole.log(\"SCOPED_COMPILATION_FILES=\"+count);\n";
function nodeRun(label,args,front,env,scratch,test=false){
  const r=execute(process.execPath,["--no-addons","--require",path.join(front,"dai-r3-guard.cjs"),...(test?["--test-reporter=tap"]:[]),...args],{cwd:front,env,timeout:180000});
  writeNew(path.join(scratch,label+".out"),r.stdout);writeNew(path.join(scratch,label+".err"),r.stderr);
  if(test){
    const out=r.stdout.toString("utf8").replace(/\r\n/g,"\n");const pick=k=>{const m=out.match(new RegExp("^# "+k+" (\\d+)$","m"));need(m,"NODE_TAP_MISSING");return Number(m[1])};
    const n=pick("tests"),p=pick("pass"),f=pick("fail"),c=pick("cancelled"),s=pick("skipped"),t=pick("todo");
    emit("FRONTEND_GROUP",label+" tests="+n+" passed="+p+" failed="+f+" cancelled="+c+" skipped="+s+" todo="+t);
    if(f){const m=out.match(/^not ok \d+ - ([^\r\n]+)$/m);emit("FIRST_NODE_FAILURE",m&&/^[\w .,:()/'-]{1,160}$/.test(m[1])?m[1]:"RETAINED_IN_PRIVATE_LOG")}
    need(r.status===0&&n>0&&p===n&&f+c+s+t===0,"FRONTEND_TEST_FAILURE");return p;
  }
  emit("FRONTEND_GROUP",label+" exit="+r.status);
  if(label==="scoped_compilation_closure"&&r.status!==0){
    for(const l of r.stdout.toString("utf8").split(/\r?\n/))if(/^(CLOSURE_FAILURE=[A-Z_]+|CLOSURE_FILE=[A-Za-z0-9_@./ -]{1,240})$/.test(l)){receipt.push(l);console.log(l)}
    const m=r.stderr.toString("utf8").match(/^Error: ([A-Z_]+)$/m);if(m)emit("FRONTEND_ERROR_CATEGORY",m[1]);
  }
  if(label==="scoped_compilation_closure"&&r.status===0){const m=r.stdout.toString("utf8").match(/^SCOPED_COMPILATION_FILES=(\d+)\r?$/m);need(m&&Number(m[1])>0,"COMPILATION_CLOSURE_RECEIPT");emit("SCOPED_COMPILATION_FILES",m[1]);}
  need(r.status===0,"FRONTEND_TYPECHECK_OR_ADMISSION_FAILURE");return 0;
}
const witness=String.raw`const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const ts=require("typescript"),React=require("react"),{renderToStaticMarkup}=require("react-dom/server");
const src=fs.readFileSync(path.resolve(__dirname,"../src/InvestigationCanvas.tsx"),"utf8");
const start=src.indexOf("type GuidedKind="),end=src.indexOf("function EvidenceCard(",start);
assert.ok(start>=0&&end>start);
const code=ts.transpileModule(src.slice(start,end)+"\nexports.GuidedObjective=GuidedObjective;exports.VerifiedFacts=VerifiedFacts;",{compilerOptions:{target:ts.ScriptTarget.ES2021,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.React},reportDiagnostics:true});
assert.equal(code.diagnostics.filter(d=>d.category===ts.DiagnosticCategory.Error).length,0);
function bind(states){let i=0;const exports={};new Function("React","useState","exports",code.outputText)(React,init=>[states[i++]??init,()=>{}],exports);return exports}
function find(el,type){if(!React.isValidElement(el))return null;if(el.type===type)return el;for(const child of React.Children.toArray(el.props.children)){const got=find(child,type);if(got)return got}return null}
const columns=[{name:"x",kind:"numeric"},{name:"y",kind:"numeric"},{name:"record_id",kind:"numeric"},{name:"group",kind:"categorical"}];
test("guided objective is preview only and explicit Apply emits exact distribution or correlation",()=>{
 for(const [states,expected] of [
  [["distribution","x"],'Deterministic: Investigate the numeric distribution of "x"'],
  [["relationship","x","y","median","","spearman"],'Deterministic: Investigate spearman correlation between "x" and "y"']]){
  const {GuidedObjective}=bind(states);const called=[];
  const el=GuidedObjective({columns,version:0,onApply:v=>called.push(v),disabled:false});
  assert.equal(called.length,0);const button=find(el,"button");assert.equal(button.props.disabled,false);button.props.onClick();assert.deepEqual(called,[expected]);
  assert.match(renderToStaticMarkup(el),/This prepares a question only/);
 }
});
test("guided relationship refuses identifier and identical columns",()=>{
 for(const values of [["relationship","x","record_id"],["relationship","x","x"]]){
  const el=bind(values).GuidedObjective({columns,version:0,onApply:()=>assert.fail(),disabled:false});
  assert.equal(find(el,"button").props.disabled,true);
 }
});
function render(op,facts,version="verified-analysis.v2",scope=0){
 const {VerifiedFacts}=bind([]);return renderToStaticMarkup(React.createElement(VerifiedFacts,{artifact:{version:0,tool_version:version,params:{operation:op},result:{analysis:{operation:op,measure:"x",method:"pearson"},facts,scope:{version:scope}}}}));
}
test("structured distribution and relationship show verified facts and report limitation",()=>{
 const dist={matching_rows:4,usable_rows:4,excluded_rows:0,min:1,q1:1.75,median:2.5,q3:3.25,max:4,mean:2.5,outliers_by_iqr:0};
 const d=render("numeric_distribution",dist);assert.match(d,/<dt>Median<\/dt><dd>2.5<\/dd>/);assert.match(d,/Report export remains unsupported/);
 const corr={matching_rows:4,usable_pairs:3,excluded_rows:1,r:null};
 const c=render("pairwise_correlation",corr);assert.match(c,/<dt>Correlation coefficient<\/dt><dd>Unavailable<\/dd>/);assert.match(c,/Correlation is not causation or prediction/);
 assert.match(render("pairwise_correlation",corr,"verified-analysis.v1"),/Structured presentation unavailable/);
 assert.match(render("pairwise_correlation",corr,"verified-analysis.v2",1),/Structured presentation unavailable/);
 assert.match(render("pairwise_correlation",{...corr,r:Infinity}),/Structured presentation unavailable/);
});
`;
let stage="entry",scratch=null,initial=null,sourceInventory=null,sourceFront=null,sourceLock=null,priorSnapshot=null,tempRoot=null,backendPassed=false,frontendPassed=false;
try{
  emit("OPERATION",OP);
  need(process.platform==="win32"&&process.arch==="x64"&&[22,24].includes(Number(process.versions.node.split(".")[0])),"WINDOWS_NODE_PROFILE");
  need(process.argv.length===4&&process.argv[2]==="--frontend-only"&&/^[0-9a-f]{40}$/.test(process.argv[3]),"OWNER_ATTESTATION_OR_BINDING");
  const expectedHead=process.argv[3];
  stage="repository";
  need(same(gitText(["rev-parse","--show-toplevel"]),ROOT),"REPOSITORY_ROOT");
  const origin=gitText(["remote","get-url","origin"]);
  need(/^(https:\/\/github\.com\/|git@github\.com:|ssh:\/\/git@github\.com\/)Sonkhe-Shongwe\/PilotODIN(?:\.git)?$/i.test(origin),"REPOSITORY_ORIGIN");
  need(gitText(["branch","--show-current"])===BR&&gitText(["rev-parse","HEAD"])===expectedHead&&!gitText(["status","--porcelain=v1","--untracked-files=normal"]),"HEAD_BRANCH_OR_DIRTY");
  initial=expectedHead;
  need(gitText(["rev-parse","refs/pilotodin/held/dai-5ca5a78"])===C&&gitText(["rev-parse",C+"^{tree}"])===T&&gitText(["rev-list","--parents","-n","1",C])===C+" "+P,"CANDIDATE_IDENTITY");
  const nodeDigest=digest(fs.readFileSync(process.execPath));
  need(nodeDigest==="ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c","R4_NODE_IDENTITY_DRIFT");
  emit("WINDOWS_NODE_SHA256",nodeDigest);
  emit("CANDIDATE",C);emit("CANDIDATE_TREE",T);emit("WINDOWS_NODE",process.version+" "+process.arch);
  stage="one_use_guard";
  const temp=path.resolve(os.tmpdir());checkPath(temp);
  tempRoot=temp;priorSnapshot=snapshotPrevious(temp);emit("R2_R3_R4_R5_R6_TERMINAL_MARKERS","VERIFIED_PRESERVED");
  emit("FRONTEND_PRIOR_EVIDENCE","R5_R6_31_FULL_GROUP_PASS_NOT_RERUN");
  backendPassed=true;emit("BACKEND_PRIOR_EVIDENCE","R4_179_PASS_NOT_RERUN");
  scratch=path.join(temp,"PilotODIN-DAI-SPLIT-R7-20261204");fs.mkdirSync(scratch);emit("WINDOWS_ATTEMPT_RESERVED","YES");
  const rows=git(["ls-tree","-rlz",C],CAP).toString("utf8").split("\0").filter(Boolean).map(line=>{
    const m=line.match(/^(\d+) blob ([0-9a-f]{40}) +(\d+)\t([^\r\n]+)$/);need(m,"TREE_ENTRY");return {mode:m[1],sha:m[2],size:Number(m[3]),path:m[4]};
  });
  need(rows.length===2018&&rows.reduce((a,b)=>a+b.size,0)===29210425,"TREE_TOTAL");
  stage="frontend_raw_source";
  const frontendRows=rows.filter(r=>r.path.startsWith("frontend/"));
  writeNew(path.join(scratch,"manifest.json"),JSON.stringify(frontendRows));
  const payload=rawTransport(frontendRows,input=>{
    const r=execute("git.exe",["cat-file","--batch"],{env:gitEnv,input,maxBuffer:64*1024**2,timeout:60000});
    need(r.status===0,"RAW_GIT_BATCH");return r.stdout;
  },306,2511957);
  writeNew(path.join(scratch,"frontend.raw"),payload);
  let offset=0;
  for(const row of frontendRows){
    const block=payload.subarray(offset,offset+row.size);offset+=row.size;
    need(block.length===row.size&&blob(block)===row.sha,"FRONTEND_RAW_BLOB");
    const dest=path.join(scratch,...row.path.split("/"));fs.mkdirSync(path.dirname(dest),{recursive:true});writeNew(dest,block);
    need(blob(fs.readFileSync(dest))===row.sha,"FRONTEND_STAGED_BLOB");
  }
  need(offset===payload.length,"FRONTEND_RAW_COVERAGE");
  emit("FRONTEND_SOURCE_BLOBS",frontendRows.length);emit("RAW_TRANSPORT","PASS bytes="+payload.length);
  stage="windows_dependency_admission";
  sourceFront=path.join(ROOT,"frontend");const front=path.join(scratch,"frontend");
  const lockRaw=git(["show",C+":frontend/package-lock.json"]);
  need(blob(lockRaw)==="5ee5736f9672e117c981b97446376cfb907d27c6"&&fs.readFileSync(path.join(front,"package-lock.json")).equals(lockRaw),"NODE_LOCK_BLOB");
  sourceLock=JSON.parse(lockRaw);
  checkReparse(path.join(sourceFront,"node_modules"));
  sourceInventory=packageInventory(sourceFront,sourceLock,true);
  const copied=copyModules(path.join(sourceFront,"node_modules"),path.join(front,"node_modules"));
  const staged=packageInventory(front,sourceLock,false);
  need(JSON.stringify(staged.result)===JSON.stringify(sourceInventory.result)&&JSON.stringify(staged.absent)===JSON.stringify(sourceInventory.absent),"NODE_COPY_METADATA");
  emit("WINDOWS_SCOPED_NODE_METADATA","PASS installed="+staged.result.length+" optional_absent="+staged.absent.length+" excluded=3 copied_files="+copied.files+" bytes="+copied.bytes);
  emit("PLAYWRIGHT_QUALIFICATION","NOT_RUN_EXCLUDED");
  // No inherited NODE_OPTIONS/NODE_PATH, provider keys or user-data path.
  const isolatedHome=path.join(scratch,"home"),isolatedTemp=path.join(scratch,"tmp");fs.mkdirSync(isolatedHome);fs.mkdirSync(isolatedTemp);
  const env={SystemRoot:process.env.SystemRoot,WINDIR:process.env.WINDIR,PATH:path.dirname(process.execPath),TEMP:isolatedTemp,TMP:isolatedTemp,HOME:isolatedHome,USERPROFILE:isolatedHome,APPDATA:isolatedHome,LOCALAPPDATA:isolatedHome};
  writeNew(path.join(front,"dai-r3-guard.cjs"),closureGuard);
  writeNew(path.join(front,"dai-r3-closure.cjs"),closureProbe);
  writeNew(path.join(front,"tests","dai-r1-guided-structured.test.cjs"),witness);
  need(blob(fs.readFileSync(path.join(front,"tests","column-investigation.test.cjs")))==="b3c239cd3190b3636a9f964e826b706deb3beea4","ORIGINAL_COLUMN_TEST_DRIFT");
  need(blob(Buffer.from(columnQA,"utf8"))==="8d6810f2762584d6d5b0f696e29fcea87501889d","COLUMN_QA_IDENTITY");
  writeNew(path.join(front,"tests","dai-r6-column-investigation.test.cjs"),columnQA);
  emit("COLUMN_QA_BLOB","8d6810f2762584d6d5b0f696e29fcea87501889d");
  need(blob(fs.readFileSync(path.join(front,"tests","report-workflow-gates.test.cjs")))==="4b1b3e991c9acc9d7e14251a90037eb3466bd465","ORIGINAL_REPORT_TEST_DRIFT");
  need(blob(fs.readFileSync(path.join(front,"src","api.ts")))==="f594a03df006d9d2aca4187e0a42f74af89680e2","REPORT_API_SOURCE_DRIFT");
  need(blob(Buffer.from(reportQA,"utf8"))==="b9d35fd53d6581396216bf543de43ef7874285a8","REPORT_QA_IDENTITY");
  writeNew(path.join(front,"tests","dai-r7-report-workflow.test.cjs"),reportQA);
  emit("REPORT_QA_BLOB","b9d35fd53d6581396216bf543de43ef7874285a8");
  stage="frontend";emit("STAGE","WINDOWS_FRONTEND_RUNNING");
  need(blob(fs.readFileSync(path.join(front,"package-lock.json")))==="5ee5736f9672e117c981b97446376cfb907d27c6","FRONTEND_LOCK_DRIFT");
  nodeRun("immutable_lock_structure",["scripts/verify-npm-lock.mjs"],front,env,scratch);
  nodeRun("scoped_compilation_closure",["dai-r3-closure.cjs"],front,env,scratch);
  nodeRun("typecheck",["node_modules/typescript/bin/tsc","--noEmit","-p","tsconfig.json"],front,env,scratch);
  let passed=nodeRun("report_workflow_corrected",["--test","--test-concurrency=1","tests/dai-r7-report-workflow.test.cjs"],front,env,scratch,true);
  need(passed===2,"REPORT_QA_COUNT");
  const daiPassed=nodeRun("dai_guided_structured",["--test","--test-concurrency=1","tests/dai-r1-guided-structured.test.cjs"],front,env,scratch,true);
  need(daiPassed===3,"DAI_QA_COUNT");passed+=daiPassed;
  emit("FRONTEND_NEW_BATCH_PASSED",passed);emit("FRONTEND_COMBINED_DISTINCT_SCOPED_PASSED",passed+31);frontendPassed=true;emit("FRONTEND_DISPOSITION","PASS");
  stage="settlement";
  need(digest(fs.readFileSync(process.execPath))===nodeDigest,"NODE_EXECUTABLE_DRIFT");
  need(JSON.stringify(packageInventory(sourceFront,sourceLock,true))===JSON.stringify(sourceInventory),"WINDOWS_RETAINED_METADATA_DRIFT");
  need(JSON.stringify(snapshotPrevious(tempRoot,true))===JSON.stringify(priorSnapshot),"R2_R3_R4_R5_R6_PRESERVATION_DRIFT");
  emit("R2_R3_R4_R5_R6_PRESERVATION","UNCHANGED");emit("WINDOWS_RETAINED_METADATA","UNCHANGED");
  need(gitText(["rev-parse","HEAD"])===initial&&gitText(["branch","--show-current"])===BR&&!gitText(["status","--porcelain=v1","--untracked-files=normal"]),"CHECKOUT_DRIFT");
  for(const row of frontendRows){const dest=path.join(scratch,...row.path.split("/"));need(blob(fs.readFileSync(dest))===row.sha,"FRONTEND_SOURCE_DRIFT");}
  need(blob(fs.readFileSync(path.join(front,"tests","dai-r7-report-workflow.test.cjs")))==="b9d35fd53d6581396216bf543de43ef7874285a8","REPORT_QA_DRIFT");
  need(fs.readFileSync(path.join(front,"tests","dai-r1-guided-structured.test.cjs"),"utf8")===witness,"DAI_QA_DRIFT");
  emit("LOCAL_WORK_PRESERVED","PASS");
  emit("STATUS","PASS");
}catch(e){
  emit("BACKEND_PRIOR_EVIDENCE",backendPassed?"R4_179_PASS_NOT_RERUN":"NOT_RECONCILED");emit("FRONTEND_DISPOSITION",frontendPassed?"PASS":"NOT_PASSED");
  if(sourceInventory){try{need(JSON.stringify(packageInventory(sourceFront,sourceLock,true))===JSON.stringify(sourceInventory),"WINDOWS_RETAINED_METADATA_DRIFT");emit("WINDOWS_RETAINED_METADATA","UNCHANGED")}catch{emit("WINDOWS_RETAINED_METADATA","UNVERIFIED_OR_DRIFT")}}
  if(priorSnapshot&&scratch){try{need(JSON.stringify(snapshotPrevious(tempRoot,true))===JSON.stringify(priorSnapshot),"R2_R3_R4_R5_R6_PRESERVATION_DRIFT");emit("R2_R3_R4_R5_R6_PRESERVATION","UNCHANGED")}catch{emit("R2_R3_R4_R5_R6_PRESERVATION","UNVERIFIED_OR_DRIFT")}}
  emit("STOP_STAGE",stage);emit("STOP_REASON",/^[A-Z0-9_]+$/.test(e.message)?e.message:e.name);emit("STATUS","STOP_NO_REPLAY");process.exitCode=1;
}finally{
  if(scratch){
    try{writeNew(path.join(scratch,"receipt.txt"),receipt.join("\n")+"\n")}catch{console.log("RECEIPT_WRITE=FAILED");process.exitCode=1}
  }
}
