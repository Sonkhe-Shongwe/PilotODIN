// One approved DAI-3 validation. Reuse R4 raw-byte and R7 scoped Node helpers.
"use strict";
const fs=require("node:fs"),path=require("node:path"),os=require("node:os"),crypto=require("node:crypto");
const {spawnSync}=require("node:child_process");
const C="1cef8baabf84e91667ea4ce0a5f67363ce58a809",T="d47fea1d5eaef63cdd074c5db2517624eb4c2752",P="74513047b6b3c7457218ab3f834ed3c19e18cda9",BR="feature/live-dev-workspace-20261023",OP="P4-DAI-3-VALIDATION-20261204";
const ROOT=path.resolve(__dirname,".."),CAP=2*1024**2;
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

const scratchName="PilotODIN-DAI-3-VALIDATION-20261204";
function priorSnapshot(temp,allowCurrent=false){
 const names=["PilotODIN-DAI-SPLIT-R2-20261203","PilotODIN-DAI-SPLIT-R3-20261203","PilotODIN-DAI-SPLIT-R4-20261203","PilotODIN-DAI-SPLIT-R5-20261203","PilotODIN-DAI-SPLIT-R6-20261204","PilotODIN-DAI-SPLIT-R7-20261204"];
 const markers=fs.readdirSync(temp).filter(n=>/dai.*(split|validat)|(?:split|validat).*dai/i.test(n)).sort();
 need(JSON.stringify(markers)===JSON.stringify([...names,...(allowCurrent?[scratchName]:[])].sort()),"PRIOR_DAI_WINDOWS_ATTEMPT_UNRECONCILED");
 return names.map((n,i)=>{
   const dir=path.join(temp,n),f=path.join(dir,"receipt.txt");checkPath(dir);
   const st=checkPath(f);need(st.isFile()&&st.size<=CAP,"PRIOR_RECEIPT_BOUND");
   const raw=fs.readFileSync(f),s=raw.toString("utf8").replace(/\r\n/g,"\n");
   need(s.includes("CANDIDATE=5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5\n")&&s.includes("OPERATION=P4-DAI-SPLIT-VALIDATION-R"+(i+2)+"-")&&s.trimEnd().endsWith(i===5?"STATUS=PASS":"STATUS=STOP_NO_REPLAY"),"PRIOR_DAI_RECEIPT");
   if(i===5)need(s.includes("FRONTEND_COMBINED_DISTINCT_SCOPED_PASSED=36\n")&&s.includes("LOCAL_WORK_PRESERVED=PASS\n"),"R7_RECEIPT");
   return [n,digest(raw),fs.readdirSync(dir).sort()];
 });
}
function wslPath(p){const r=execute("wsl.exe",["-d","Ubuntu-24.04","--exec","wslpath","-a","-u",p]);need(r.status===0,"WSL_PATH");const v=r.stdout.toString("utf8").trim();need(/^\/mnt\/[a-z]\//.test(v)&&!v.includes("\n"),"WSL_PATH_FORMAT");return v}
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
const closureProbe="\"use strict\";\nconst fs=require(\"node:fs\"),path=require(\"node:path\"),ts=require(\"typescript\");\nconst root=path.resolve(__dirname),cap=2*1024**2;\nconst denied=req=>typeof req===\"string\"&&/(?:^|[\\\\/])(?:@playwright[\\\\/]test|playwright|playwright-core)(?:[\\\\/]|$)/i.test(req);\nfunction check(p){\n  const rel=path.relative(root,path.resolve(p)),normal=rel.replace(/\\\\/g,\"/\");\n  if(path.isAbsolute(rel)||normal===\"..\"||normal.startsWith(\"../\")||denied(normal))throw Error(\"OUTSIDE_SCOPED_COMPILATION\");\n  const actual=fs.realpathSync.native(p),resolved=path.relative(root,actual).replace(/\\\\/g,\"/\");\n  if(path.isAbsolute(resolved)||resolved===\"..\"||resolved.startsWith(\"../\")||denied(resolved))throw Error(\"OUTSIDE_SCOPED_REALPATH\");\n  return normal;\n}\nfunction checkModuleSyntax(ts,sf,denied){\n  function spec(node,kind){\n    if(!node||!ts.isStringLiteralLike(node))throw Error(\"DYNAMIC_MODULE_SPECIFIER\");\n    if(denied(node.text))throw Error(kind);\n  }\n  const prep=ts.preProcessFile(sf.text,true,true);\n  for(const imp of prep.importedFiles)if(denied(imp.fileName))throw Error(\"EXCLUDED_IMPORT\");\n  for(const ref of [...prep.typeReferenceDirectives,...prep.referencedFiles])if(denied(ref.fileName))throw Error(\"EXCLUDED_REFERENCE\");\n  function visit(n){\n    if(ts.isImportDeclaration(n)||ts.isExportDeclaration(n)){\n      if(n.moduleSpecifier)spec(n.moduleSpecifier,\"EXCLUDED_STATIC_IMPORT\");\n    }else if(ts.isImportEqualsDeclaration(n)&&ts.isExternalModuleReference(n.moduleReference)){\n      spec(n.moduleReference.expression,\"EXCLUDED_IMPORT_EQUALS\");\n    }else if(ts.isImportTypeNode(n)&&ts.isLiteralTypeNode(n.argument)){\n      spec(n.argument.literal,\"EXCLUDED_IMPORT_TYPE\");\n    }else if(ts.isCallExpression(n)){\n      const e=n.expression;\n      const isRequire=ts.isIdentifier(e)&&e.text===\"require\";\n      const isMember=ts.isPropertyAccessExpression(e)&&ts.isIdentifier(e.expression)&&((e.expression.text===\"require\"&&e.name.text===\"resolve\")||(e.expression.text===\"module\"&&e.name.text===\"require\"));\n      if(e.kind===ts.SyntaxKind.ImportKeyword||isRequire||isMember)spec(n.arguments[0],\"EXCLUDED_DYNAMIC_IMPORT\");\n    }\n    ts.forEachChild(n,visit);\n  }\n  visit(sf);\n}\nconst cfg=ts.readConfigFile(path.join(root,\"tsconfig.json\"),ts.sys.readFile);\nif(cfg.error)throw Error(\"TSC_CONFIG\");\nconst parsed=ts.parseJsonConfigFileContent(cfg.config,ts.sys,root);\nif(parsed.errors.length)throw Error(\"TSC_CONFIG\");\nfor(const p of parsed.fileNames)check(p);\nconst program=ts.createProgram(parsed.fileNames,parsed.options);\nlet count=0;\nfunction scan(sf,rel){\n  try{checkModuleSyntax(ts,sf,denied)}catch(e){\n    console.log(\"CLOSURE_FAILURE=\"+(/^[A-Z_]+$/.test(e.message)?e.message:\"SYNTAX_SCAN_ERROR\"));\n    console.log(\"CLOSURE_FILE=\"+(/^[A-Za-z0-9_@./ -]{1,240}$/.test(rel)?rel:\"RETAINED_IN_PRIVATE_LOG\"));\n    throw e;\n  }\n}\nfor(const sf of program.getSourceFiles()){\n  const rel=check(sf.fileName);\n  if(Buffer.byteLength(sf.text)>cap)throw Error(\"SOURCE_SCAN_BOUND\");\n  // All actual resolution paths are checked, including third-party declarations.\n  // Scan application files and declarations for actual import syntax, not comments.\n  scan(sf,rel);\n  count++;\n}\nfor(const rel of [\"scripts/verify-npm-lock.mjs\",\"tests/c5-npm-lock.test.cjs\",\"tests/p1-primary-canvas-exit.test.cjs\",\"tests/column-investigation.test.cjs\",\"tests/p1-quality-investigation-staleness.test.cjs\",\"tests/report-workflow-gates.test.cjs\",\"tests/dai-r1-guided-structured.test.cjs\"]){\n  const p=path.join(root,...rel.split(\"/\"));check(p);const raw=fs.readFileSync(p);if(raw.length>cap)throw Error(\"SOURCE_SCAN_BOUND\");\n  scan(ts.createSourceFile(p,raw.toString(\"utf8\"),ts.ScriptTarget.Latest,true,ts.ScriptKind.JS),rel);\n}\nconsole.log(\"SCOPED_COMPILATION_FILES=\"+count);\n";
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
test("structured distribution and relationship show verified facts and conditional report eligibility",()=>{
 const dist={matching_rows:4,usable_rows:4,excluded_rows:0,min:1,q1:1.75,median:2.5,q3:3.25,max:4,mean:2.5,outliers_by_iqr:0};
 const d=render("numeric_distribution",dist);assert.match(d,/<dt>Median<\/dt><dd>2.5<\/dd>/);assert.match(d,/Eligible completed steps can be selected in Report after backend receipt verification/);
 const corr={matching_rows:4,usable_pairs:3,excluded_rows:1,r:null};
 const c=render("pairwise_correlation",corr);assert.match(c,/<dt>Correlation coefficient<\/dt><dd>Unavailable<\/dd>/);assert.match(c,/Correlation is not causation or prediction/);
 assert.match(render("pairwise_correlation",corr,"verified-analysis.v1"),/Structured presentation unavailable/);
 assert.match(render("pairwise_correlation",corr,"verified-analysis.v2",1),/Structured presentation unavailable/);
 assert.match(render("pairwise_correlation",{...corr,r:Infinity}),/Structured presentation unavailable/);
});
test("only server-eligible verified receipts may be selected in Deliver",()=>{
 const source=fs.readFileSync(path.resolve(__dirname,"../src/ReportWorkspace.tsx"),"utf8");
 const sf=ts.createSourceFile("ReportWorkspace.tsx",source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
 const decls=[];function walk(n){if(ts.isVariableDeclaration(n)&&n.name.getText(sf)==="availableMap")decls.push(n);ts.forEachChild(n,walk)}walk(sf);
 assert.equal(decls.length,1);assert.ok(decls[0].initializer);
 const code=ts.transpileModule("const availableMap="+decls[0].initializer.getText(sf)+"; exports.value=availableMap;",{compilerOptions:{target:ts.ScriptTarget.ES2021,module:ts.ModuleKind.CommonJS},reportDiagnostics:true});
 assert.equal(code.diagnostics.filter(d=>d.category===ts.DiagnosticCategory.Error).length,0);
 const exports={},eligible={id:"verified",operation:"verified_analysis",source:"server"},fake={id:"forged",operation:"verified_analysis"},legacy={id:"legacy",operation:"overview"},override={id:"verified",operation:"verified_analysis",source:"local"};
 new Function("exports","projectEvidence","availableEvidence",code.outputText)(exports,[eligible],[fake,legacy,override]);
 assert.deepEqual([...exports.value.values()],[eligible,legacy]);
});

`;

let stage="entry",scratch=null,prior=null,temp=null,sourceInventory=null,sourceFront=null,sourceLock=null,backendPassed=false,frontendPassed=false;
try{
 emit("OPERATION",OP);
 need(process.platform==="win32"&&process.arch==="x64"&&process.argv.length===6&&process.argv[2]==="--one-use"&&process.argv.slice(3).every(x=>/^[a-f0-9]{40}$/.test(x)),"OWNER_BINDING");
 const [expectedHead,workerBlob,witnessBlob]=process.argv.slice(3);
 stage="repository";
 need(same(gitText(["rev-parse","--show-toplevel"]),ROOT),"REPOSITORY_ROOT");
 need(/^(https:\/\/github\.com\/|git@github\.com:|ssh:\/\/git@github\.com\/)Sonkhe-Shongwe\/PilotODIN(?:\.git)?$/i.test(gitText(["remote","get-url","origin"])),"REPOSITORY_ORIGIN");
 need(gitText(["branch","--show-current"])===BR&&gitText(["rev-parse","HEAD"])===expectedHead&&!gitText(["status","--porcelain=v1","--untracked-files=normal"]),"HEAD_BRANCH_OR_DIRTY");
 const workerRel="tools/dai3_validation.py",witnessRel="tools/dai3_generated_report.py";
 const workerRaw=git(["show",expectedHead+":"+workerRel]),witnessRaw=git(["show",expectedHead+":"+witnessRel]);
 need(blob(workerRaw)===workerBlob&&blob(witnessRaw)===witnessBlob,"VALIDATION_ASSET_BLOB");
 const nodeDigest=digest(fs.readFileSync(process.execPath));
 need(nodeDigest==="ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c","NODE_IDENTITY_DRIFT");
 emit("WINDOWS_NODE_SHA256",nodeDigest);
 emit("CANDIDATE",C);emit("CANDIDATE_TREE",T);
 stage="one_use_guard";temp=path.resolve(os.tmpdir());checkPath(temp);prior=priorSnapshot(temp);
 scratch=path.join(temp,scratchName);fs.mkdirSync(scratch);emit("WINDOWS_ATTEMPT_RESERVED","YES");
 stage="candidate_admission";
 const probe=execute("git.exe",["cat-file","-e",C+"^{commit}"],{env:gitEnv});
 if(probe.status!==0){
   // Exactly one candidate-object retrieval, no branch/ref activation or dependency acquisition.
   emit("CANDIDATE_RETRIEVAL","ONE_EXACT_GIT_FETCH");
   const fetched=execute("git.exe",["fetch","--no-tags","--no-write-fetch-head","--no-recurse-submodules","origin",C],{env:gitEnv,timeout:90000});
   need(fetched.status===0,"CANDIDATE_RETRIEVAL_FAILED");
 }else emit("CANDIDATE_RETRIEVAL","LOCAL_OBJECT");
 need(gitText(["rev-parse",C+"^{tree}"])===T&&gitText(["rev-list","--parents","-n","1",C])===C+" "+P,"CANDIDATE_IDENTITY");
 const rows=git(["ls-tree","-rlz",C],CAP).toString("utf8").split("\0").filter(Boolean).map(line=>{
   const m=line.match(/^(\d+) blob ([0-9a-f]{40}) +(\d+)\t([^\r\n]+)$/);need(m,"TREE_ENTRY");return {mode:m[1],sha:m[2],size:Number(m[3]),path:m[4]};
 });
 writeNew(path.join(scratch,"manifest.json"),JSON.stringify(rows));
 const payload=rawTransport(rows,input=>{
   const r=execute("git.exe",["cat-file","--batch"],{env:gitEnv,input,maxBuffer:64*1024**2,timeout:60000});need(r.status===0,"RAW_GIT_BATCH");return r.stdout;
 },2112,30185600);
 writeNew(path.join(scratch,"candidate.raw"),payload);
 writeNew(path.join(scratch,"dai3_validation.py"),workerRaw);
 writeNew(path.join(scratch,"dai3_generated_report.py"),witnessRaw);
 emit("RAW_TRANSPORT","PASS blobs="+rows.length+" bytes="+payload.length);
 stage="wsl_backend";emit("STAGE","WSL_BACKEND_RUNNING");
 const wsl=execute("wsl.exe",["-d","Ubuntu-24.04","--exec","/bin/sh","-c",'exec "$HOME/PilotODIN-DevBridge-v2/pillow-wheel-retained-app-20261203/app/venv/bin/python" -I -B "$1" "$2"',"dai3-worker",wslPath(path.join(scratch,"dai3_validation.py")),wslPath(scratch)],{timeout:580000});
 writeNew(path.join(scratch,"wsl.out"),wsl.stdout);writeNew(path.join(scratch,"wsl.err"),wsl.stderr);
 for(const l of wsl.stdout.toString("utf8").split(/\r?\n/))if(/^(SOURCE_BLOBS|WSL_ATTEMPT_RESERVED|WSL_METADATA_ADMISSION|BACKEND_GROUP|FIRST_FAILED_TEST|WSL_RETAINED_METADATA|BACKEND_TOTAL_PASSED|WSL_STATUS|WSL_STOP|BACKEND_SETTLEMENT|PRIOR_WSL_PRESERVATION)=[\w .:=+-]{1,240}$/.test(l)){receipt.push(l);console.log(l)}
 need(wsl.status===0&&receipt.includes("WSL_STATUS=PASS")&&receipt.includes("WSL_RETAINED_METADATA=UNCHANGED")&&receipt.includes("PRIOR_WSL_PRESERVATION=UNCHANGED"),"WSL_FAILED_OR_INCOMPLETE");
 backendPassed=true;emit("BACKEND_DISPOSITION","PASS");
 stage="windows_dependency_admission";sourceFront=path.join(ROOT,"frontend");const front=path.join(scratch,"frontend");
 const frontendRows=rows.filter(r=>r.path.startsWith("frontend/"));
 need(frontendRows.length===306&&frontendRows.reduce((a,b)=>a+b.size,0)===2518722,"FRONTEND_TREE_TOTAL");
 for(const row of frontendRows)need(blob(fs.readFileSync(path.join(scratch,...row.path.split("/"))))===row.sha,"FRONTEND_STAGED_BLOB");
 const lockRaw=git(["show",C+":frontend/package-lock.json"]);
 need(blob(lockRaw)==="5ee5736f9672e117c981b97446376cfb907d27c6"&&fs.readFileSync(path.join(front,"package-lock.json")).equals(lockRaw),"NODE_LOCK_BLOB");
 sourceLock=JSON.parse(lockRaw);
 checkReparse(path.join(sourceFront,"node_modules"));
 sourceInventory=packageInventory(sourceFront,sourceLock,true);
 const copied=copyModules(path.join(sourceFront,"node_modules"),path.join(front,"node_modules"));
 const staged=packageInventory(front,sourceLock,false);
 need(JSON.stringify(staged.result)===JSON.stringify(sourceInventory.result)&&JSON.stringify(staged.absent)===JSON.stringify(sourceInventory.absent),"NODE_COPY_METADATA");
 emit("WINDOWS_SCOPED_NODE_METADATA","PASS installed="+staged.result.length+" optional_absent="+staged.absent.length+" excluded=3 copied_files="+copied.files+" bytes="+copied.bytes);
 const isolatedHome=path.join(scratch,"home"),isolatedTemp=path.join(scratch,"tmp");fs.mkdirSync(isolatedHome);fs.mkdirSync(isolatedTemp);
 const env={SystemRoot:process.env.SystemRoot,WINDIR:process.env.WINDIR,PATH:path.dirname(process.execPath),TEMP:isolatedTemp,TMP:isolatedTemp,HOME:isolatedHome,USERPROFILE:isolatedHome,APPDATA:isolatedHome,LOCALAPPDATA:isolatedHome};
 writeNew(path.join(front,"dai-r3-guard.cjs"),closureGuard);writeNew(path.join(front,"dai-r3-closure.cjs"),closureProbe);
 writeNew(path.join(front,"tests","dai-r1-guided-structured.test.cjs"),witness);
 stage="frontend";emit("STAGE","WINDOWS_FRONTEND_RUNNING");
 nodeRun("immutable_lock_structure",["scripts/verify-npm-lock.mjs"],front,env,scratch);
 nodeRun("scoped_compilation_closure",["dai-r3-closure.cjs"],front,env,scratch);
 nodeRun("typecheck",["node_modules/typescript/bin/tsc","--noEmit","-p","tsconfig.json"],front,env,scratch);
 const a=nodeRun("report_workflow",["--test","--test-concurrency=1","tests/report-workflow-gates.test.cjs"],front,env,scratch,true);
 const b=nodeRun("dai_guided_structured",["--test","--test-concurrency=1","tests/dai-r1-guided-structured.test.cjs"],front,env,scratch,true);
 need(a===2&&b===4,"FRONTEND_TEST_COUNT");
 frontendPassed=true;emit("FRONTEND_NEW_BATCH_PASSED",a+b);
 stage="settlement";
 need(digest(fs.readFileSync(process.execPath))===nodeDigest,"NODE_EXECUTABLE_DRIFT");
 need(JSON.stringify(packageInventory(sourceFront,sourceLock,true))===JSON.stringify(sourceInventory),"WINDOWS_RETAINED_METADATA_DRIFT");
 need(JSON.stringify(priorSnapshot(temp,true))===JSON.stringify(prior),"PRIOR_WINDOWS_PRESERVATION_DRIFT");
 emit("PRIOR_WINDOWS_PRESERVATION","UNCHANGED");emit("WINDOWS_RETAINED_METADATA","UNCHANGED");
 need(gitText(["rev-parse","HEAD"])===expectedHead&&gitText(["branch","--show-current"])===BR&&!gitText(["status","--porcelain=v1","--untracked-files=normal"]),"CHECKOUT_DRIFT");
 for(const row of frontendRows)need(blob(fs.readFileSync(path.join(scratch,...row.path.split("/"))))===row.sha,"FRONTEND_SOURCE_DRIFT");
 need(fs.readFileSync(path.join(front,"tests","dai-r1-guided-structured.test.cjs"),"utf8")===witness,"FRONTEND_WITNESS_DRIFT");
 emit("LOCAL_WORK_PRESERVED","PASS");emit("STATUS","PASS");
}catch(e){
 emit("BACKEND_DISPOSITION",backendPassed?"PASS":"NOT_PASSED");emit("FRONTEND_DISPOSITION",frontendPassed?"PASS":"NOT_PASSED");
 if(sourceInventory){try{need(JSON.stringify(packageInventory(sourceFront,sourceLock,true))===JSON.stringify(sourceInventory),"WINDOWS_RETAINED_METADATA_DRIFT");emit("WINDOWS_RETAINED_METADATA","UNCHANGED")}catch{emit("WINDOWS_RETAINED_METADATA","UNVERIFIED_OR_DRIFT")}}
 if(prior&&scratch){try{need(JSON.stringify(priorSnapshot(temp,true))===JSON.stringify(prior),"PRIOR_WINDOWS_PRESERVATION_DRIFT");emit("PRIOR_WINDOWS_PRESERVATION","UNCHANGED")}catch{emit("PRIOR_WINDOWS_PRESERVATION","UNVERIFIED_OR_DRIFT")}}
 emit("STOP_STAGE",stage);emit("STOP_REASON",/^[A-Z0-9_]+$/.test(e.message)?e.message:e.name);emit("STATUS","STOP_NO_REPLAY");process.exitCode=1;
}finally{if(scratch){try{writeNew(path.join(scratch,"receipt.txt"),receipt.join("\n")+"\n")}catch{console.log("RECEIPT_WRITE=FAILED");process.exitCode=1}}}
