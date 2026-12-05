// Bound one-use synthetic DAI runner. No package manager, native desktop, model or CI.
"use strict";
const fs=require("node:fs"),path=require("node:path"),os=require("node:os"),crypto=require("node:crypto");
const {spawnSync}=require("node:child_process");
const C="5ca5a78d16f4bd9ea8d4baf1dfbe4bc3be49a4f5",T="612c58301e77cfc792a39e08a27946867a473435",P="cfdeb69fb1b29cad2e543deb03a7e4a086b808ad";
const BR="feature/live-dev-workspace-20261023",OP="P4-DAI-SPLIT-VALIDATION-R4-20261203";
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
function snapshotPrevious(temp,allowCurrent=false){
  const names=["PilotODIN-DAI-SPLIT-R2-20261203","PilotODIN-DAI-SPLIT-R3-20261203"];
  const markers=fs.readdirSync(temp).filter(n=>/dai.*(split|validat)|(?:split|validat).*dai/i.test(n));
  const permitted=allowCurrent?[...names,"PilotODIN-DAI-SPLIT-R4-20261203"].sort():names;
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
const closureProbe="\"use strict\";\nconst fs=require(\"node:fs\"),path=require(\"node:path\"),ts=require(\"typescript\");\nconst root=path.resolve(__dirname),cap=2*1024**2;\nconst denied=req=>typeof req===\"string\"&&/(?:^|[\\\\/])(?:@playwright[\\\\/]test|playwright|playwright-core)(?:[\\\\/]|$)/i.test(req);\nfunction check(p){const rel=path.relative(root,path.resolve(p));if(path.isAbsolute(rel)||rel===\"..\"||rel.startsWith(\"..\"+path.sep)||denied(rel))throw Error(\"OUTSIDE_SCOPED_COMPILATION\");}\nfunction scanText(text,p){if(/(?:@playwright\\/test|playwright-core|\\bplaywright\\b)/i.test(text))throw Error(\"EXCLUDED_SOURCE_REFERENCE\");}\nconst cfg=ts.readConfigFile(path.join(root,\"tsconfig.json\"),ts.sys.readFile);\nif(cfg.error)throw Error(\"TSC_CONFIG\");\nconst parsed=ts.parseJsonConfigFileContent(cfg.config,ts.sys,root);\nif(parsed.errors.length)throw Error(\"TSC_CONFIG\");\nfor(const p of parsed.fileNames)check(p);\nconst program=ts.createProgram(parsed.fileNames,parsed.options);\nlet count=0;\nfor(const sf of program.getSourceFiles()){\n  check(sf.fileName);if(Buffer.byteLength(sf.text)>cap)throw Error(\"SOURCE_SCAN_BOUND\");\n  for(const imp of ts.preProcessFile(sf.text,true,true).importedFiles)if(denied(imp.fileName))throw Error(\"EXCLUDED_IMPORT\");\n  for(const ref of ts.preProcessFile(sf.text,true,true).typeReferenceDirectives)if(denied(ref.fileName))throw Error(\"EXCLUDED_TYPE_REFERENCE\");\n  if(!sf.isDeclarationFile&&!sf.fileName.includes(path.sep+\"node_modules\"+path.sep))scanText(sf.text,sf.fileName);\n  count++;\n}\nfor(const rel of [\"scripts/verify-npm-lock.mjs\",\"tests/c5-npm-lock.test.cjs\",\"tests/p1-primary-canvas-exit.test.cjs\",\"tests/column-investigation.test.cjs\",\"tests/p1-quality-investigation-staleness.test.cjs\",\"tests/report-workflow-gates.test.cjs\",\"tests/dai-r1-guided-structured.test.cjs\"]){\n  const p=path.join(root,...rel.split(\"/\"));check(p);const raw=fs.readFileSync(p);if(raw.length>cap)throw Error(\"SOURCE_SCAN_BOUND\");\n  // The lock-structure verifier and fixture tests legitimately mention package names only as metadata. Check their imports, not metadata literals.\n  const text=raw.toString(\"utf8\");\n  const sf=ts.createSourceFile(p,text,ts.ScriptTarget.Latest,true,ts.ScriptKind.JS);\n  function visit(n){\n    if(ts.isImportDeclaration(n)&&n.moduleSpecifier&&denied(n.moduleSpecifier.text))throw Error(\"EXCLUDED_TEST_IMPORT\");\n    if(ts.isCallExpression(n)&&(n.expression.kind===ts.SyntaxKind.ImportKeyword||n.expression.getText(sf)===\"require\")&&n.arguments[0]&&ts.isStringLiteralLike(n.arguments[0])&&denied(n.arguments[0].text))throw Error(\"EXCLUDED_TEST_IMPORT\");\n    ts.forEachChild(n,visit);\n  }\n  visit(sf);\n}\nconsole.log(\"SCOPED_COMPILATION_FILES=\"+count);\n";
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
  if(label==="scoped_compilation_closure"&&r.status===0){const m=r.stdout.toString("utf8").match(/^SCOPED_COMPILATION_FILES=(\d+)\r?$/m);need(m&&Number(m[1])>0,"COMPILATION_CLOSURE_RECEIPT");emit("SCOPED_COMPILATION_FILES",m[1]);}
  need(r.status===0,"FRONTEND_TYPECHECK_OR_ADMISSION_FAILURE");return 0;
}
function wslPath(p){const r=execute("wsl.exe",["-d","Ubuntu-24.04","--exec","wslpath","-a","-u",p]);need(r.status===0,"WSL_PATH");const v=r.stdout.toString("utf8").trim();need(/^\/mnt\/[a-z]\//.test(v)&&!v.includes("\n"),"WSL_PATH_FORMAT");return v}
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
  need(process.argv.length===5&&process.argv[2]==="--original-not-run"&&/^[0-9a-f]{40}$/.test(process.argv[3])&&/^[0-9a-f]{40}$/.test(process.argv[4]),"OWNER_ATTESTATION_OR_BINDING");
  const expectedHead=process.argv[3],workerBlob=process.argv[4];
  stage="repository";
  need(same(gitText(["rev-parse","--show-toplevel"]),ROOT),"REPOSITORY_ROOT");
  const origin=gitText(["remote","get-url","origin"]);
  need(/^(https:\/\/github\.com\/|git@github\.com:|ssh:\/\/git@github\.com\/)Sonkhe-Shongwe\/PilotODIN(?:\.git)?$/i.test(origin),"REPOSITORY_ORIGIN");
  need(gitText(["branch","--show-current"])===BR&&gitText(["rev-parse","HEAD"])===expectedHead&&!gitText(["status","--porcelain=v1","--untracked-files=normal"]),"HEAD_BRANCH_OR_DIRTY");
  initial=expectedHead;
  need(gitText(["rev-parse","refs/pilotodin/held/dai-5ca5a78"])===C&&gitText(["rev-parse",C+"^{tree}"])===T&&gitText(["rev-list","--parents","-n","1",C])===C+" "+P,"CANDIDATE_IDENTITY");
  const worker=path.join(ROOT,"tools","dai_split_validation_r4.py");
  checkPath(worker);
  const workerRaw=fs.readFileSync(worker),workerCanonical=Buffer.from(workerRaw.toString("utf8").replace(/\r\n/g,"\n"),"utf8");
  need(blob(git(["show",expectedHead+":tools/dai_split_validation_r4.py"]))===workerBlob&&blob(workerCanonical)===workerBlob,"WORKER_BLOB");
  const nodeDigest=digest(fs.readFileSync(process.execPath));
  emit("WINDOWS_NODE_SHA256",nodeDigest);
  emit("CANDIDATE",C);emit("CANDIDATE_TREE",T);emit("WINDOWS_NODE",process.version+" "+process.arch);
  stage="one_use_guard";
  const temp=path.resolve(os.tmpdir());checkPath(temp);
  tempRoot=temp;priorSnapshot=snapshotPrevious(temp);emit("R2_R3_TERMINAL_MARKERS","PRESERVED_VERIFIED_NO_TEST_ARTIFACTS");
  scratch=path.join(temp,"PilotODIN-DAI-SPLIT-R4-20261203");fs.mkdirSync(scratch);emit("WINDOWS_ATTEMPT_RESERVED","YES");
  const rows=git(["ls-tree","-rlz",C],CAP).toString("utf8").split("\0").filter(Boolean).map(line=>{
    const m=line.match(/^(\d+) blob ([0-9a-f]{40}) +(\d+)\t([^\r\n]+)$/);need(m,"TREE_ENTRY");return {mode:m[1],sha:m[2],size:Number(m[3]),path:m[4]};
  });
  need(rows.length===2018&&rows.reduce((a,b)=>a+b.size,0)===29210425,"TREE_TOTAL");
  writeNew(path.join(scratch,"manifest.json"),JSON.stringify(rows));
  const payload=rawTransport(rows,input=>{
    const r=execute("git.exe",["cat-file","--batch"],{env:gitEnv,input,maxBuffer:64*1024**2,timeout:60000});
    need(r.status===0,"RAW_GIT_BATCH");return r.stdout;
  },2018,29210425);
  writeNew(path.join(scratch,"candidate.raw"),payload);
  emit("RAW_TRANSPORT","PASS blobs="+rows.length+" bytes="+payload.length);
  stage="wsl_backend";emit("STAGE","WSL_BACKEND_RUNNING");
  const wsl=execute("wsl.exe",["-d","Ubuntu-24.04","--exec","/bin/sh","-c",'exec "$HOME/PilotODIN-DevBridge-v2/pillow-wheel-retained-app-20261203/app/venv/bin/python" -I -B "$1" "$2"',"dai-worker",wslPath(worker),wslPath(scratch)],{timeout:1100000});
  writeNew(path.join(scratch,"wsl.out"),wsl.stdout);writeNew(path.join(scratch,"wsl.err"),wsl.stderr);
  for(const l of wsl.stdout.toString("utf8").split(/\r?\n/))if(/^(SOURCE_BLOBS|WSL_ATTEMPT_RESERVED|WSL_METADATA_ADMISSION|BACKEND_GROUP|FIRST_FAILED_TEST|WSL_RETAINED_METADATA|BACKEND_TOTAL_PASSED|WSL_STATUS|WSL_STOP|BACKEND_SETTLEMENT|R3_WSL_MARKER|R3_WSL_PRESERVATION)=[\w .:=+-]{1,240}$/.test(l)){receipt.push(l);console.log(l)}
  need(wsl.status===0&&receipt.includes("WSL_STATUS=PASS")&&receipt.includes("WSL_RETAINED_METADATA=UNCHANGED")&&receipt.includes("R3_WSL_PRESERVATION=UNCHANGED"),"WSL_FAILED_OR_INCOMPLETE");
  backendPassed=true;emit("BACKEND_DISPOSITION","PASS");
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
  stage="frontend";emit("STAGE","WINDOWS_FRONTEND_RUNNING");
  need(blob(fs.readFileSync(path.join(front,"package-lock.json")))==="5ee5736f9672e117c981b97446376cfb907d27c6","FRONTEND_LOCK_DRIFT");
  nodeRun("immutable_lock_structure",["scripts/verify-npm-lock.mjs"],front,env,scratch);
  nodeRun("scoped_compilation_closure",["dai-r3-closure.cjs"],front,env,scratch);
  nodeRun("typecheck",["node_modules/typescript/bin/tsc","--noEmit","-p","tsconfig.json"],front,env,scratch);
  const tests=["c5-npm-lock","p1-primary-canvas-exit","column-investigation","p1-quality-investigation-staleness","report-workflow-gates"];
  let passed=0;
  for(const n of tests)passed+=nodeRun(n,["--test","--test-concurrency=1","tests/"+n+".test.cjs"],front,env,scratch,true);
  passed+=nodeRun("dai_guided_structured",["--test","--test-concurrency=1","tests/dai-r1-guided-structured.test.cjs"],front,env,scratch,true);
  emit("FRONTEND_TOTAL_PASSED",passed);frontendPassed=true;emit("FRONTEND_DISPOSITION","PASS");
  stage="settlement";
  need(digest(fs.readFileSync(process.execPath))===nodeDigest,"NODE_EXECUTABLE_DRIFT");
  need(JSON.stringify(packageInventory(sourceFront,sourceLock,true))===JSON.stringify(sourceInventory),"WINDOWS_RETAINED_METADATA_DRIFT");
  need(JSON.stringify(snapshotPrevious(tempRoot,true))===JSON.stringify(priorSnapshot),"R2_R3_PRESERVATION_DRIFT");
  emit("R2_R3_PRESERVATION","UNCHANGED");emit("WINDOWS_RETAINED_METADATA","UNCHANGED");
  need(gitText(["rev-parse","HEAD"])===initial&&gitText(["branch","--show-current"])===BR&&!gitText(["status","--porcelain=v1","--untracked-files=normal"]),"CHECKOUT_DRIFT");
  emit("LOCAL_WORK_PRESERVED","PASS");
  emit("STATUS","PASS");
}catch(e){
  emit("BACKEND_DISPOSITION",backendPassed?"PASS":"NOT_PASSED");emit("FRONTEND_DISPOSITION",frontendPassed?"PASS":"NOT_PASSED");
  if(sourceInventory){try{need(JSON.stringify(packageInventory(sourceFront,sourceLock,true))===JSON.stringify(sourceInventory),"WINDOWS_RETAINED_METADATA_DRIFT");emit("WINDOWS_RETAINED_METADATA","UNCHANGED")}catch{emit("WINDOWS_RETAINED_METADATA","UNVERIFIED_OR_DRIFT")}}
  if(priorSnapshot&&scratch){try{need(JSON.stringify(snapshotPrevious(tempRoot,true))===JSON.stringify(priorSnapshot),"R2_R3_PRESERVATION_DRIFT");emit("R2_R3_PRESERVATION","UNCHANGED")}catch{emit("R2_R3_PRESERVATION","UNVERIFIED_OR_DRIFT")}}
  emit("STOP_STAGE",stage);emit("STOP_REASON",/^[A-Z0-9_]+$/.test(e.message)?e.message:e.name);emit("STATUS","STOP_NO_REPLAY");process.exitCode=1;
}finally{
  if(scratch){
    try{writeNew(path.join(scratch,"receipt.txt"),receipt.join("\n")+"\n")}catch{console.log("RECEIPT_WRITE=FAILED");process.exitCode=1}
  }
}
