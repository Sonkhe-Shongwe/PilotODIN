// One distinct owner-approved IPD-1 R3 invocation. Preserve both failed attempts.
"use strict";
const fs=require("node:fs"),path=require("node:path"),os=require("node:os"),crypto=require("node:crypto");
const {spawnSync}=require("node:child_process");
const C="2ffb55d74973ba49357744a3fab4c84053622deb",T="f1c55d2b0213e0cf3811d3ff6a2f247748c112b1",P="1a042370d09fe41100e594493ac1576867810493",BR="feature/live-dev-workspace-20261023",OP="P4-IPD-1-DEMONSTRATION-R3-20261205";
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

const scratchName="PilotODIN-IPD-1-R3-20261205";
function priorSnapshot(temp){
 const names=["PilotODIN-DAI-SPLIT-R2-20261203","PilotODIN-DAI-SPLIT-R3-20261203","PilotODIN-DAI-SPLIT-R4-20261203","PilotODIN-DAI-SPLIT-R5-20261203","PilotODIN-DAI-SPLIT-R6-20261204","PilotODIN-DAI-SPLIT-R7-20261204","PilotODIN-DAI-3-VALIDATION-20261204","PilotODIN-IPD-1-20261204","PilotODIN-IPD-1-R2-20261205"];
 return names.map((n,i)=>{
   const dir=path.join(temp,n),f=path.join(dir,"receipt.txt");checkPath(dir);
   const st=checkPath(f);need(st.isFile()&&st.size<=CAP,"PRIOR_RECEIPT_BOUND");
   const raw=fs.readFileSync(f),s=raw.toString("utf8").replace(/\r\n/g,"\n");
   if(i===8)need(s.includes("OPERATION=P4-IPD-1-DEMONSTRATION-R2-20261205\n")&&s.includes("PRODUCT="+C+"\n")&&s.includes("FIRST_FAILED_TEST=test_integrated_retail_journey\n")&&s.includes("WSL_STOP=BACKEND_TEST_FAILURE\n")&&s.trimEnd().endsWith("STATUS=STOP_NO_REPLAY"),"PRIOR_R2_RECEIPT");
   else if(i===7)need(s.includes("OPERATION=P4-IPD-1-DEMONSTRATION-20261204\n")&&s.includes("PRODUCT="+C+"\n")&&s.includes("FIRST_FAILED_TEST=test_integrated_retail_journey\n")&&s.includes("WSL_STOP=BACKEND_TEST_FAILURE\n")&&s.trimEnd().endsWith("STATUS=STOP_NO_REPLAY"),"PRIOR_IPD_RECEIPT");
   else if(i===6)need(s.includes("OPERATION=P4-DAI-3-VALIDATION-20261204\n")&&s.includes("BACKEND_TOTAL_PASSED=29\n")&&s.includes("FRONTEND_NEW_BATCH_PASSED=6\n")&&s.trimEnd().endsWith("STATUS=PASS"),"DAI3_RECEIPT");
   else need(s.includes("OPERATION=P4-DAI-SPLIT-VALIDATION-R"+(i+2)+"-")&&s.trimEnd().endsWith(i===5?"STATUS=PASS":"STATUS=STOP_NO_REPLAY"),"PRIOR_DAI_RECEIPT");
   return [n,digest(raw),fs.readdirSync(dir).sort()];
 });
}
let stage="entry",scratch=null,prior=null,temp=null;
try{
 emit("OPERATION",OP);
 // One owner-approved exact IPD-1 invocation.
 need(process.platform==="win32"&&process.arch==="x64"&&process.argv.length===6&&process.argv[2]==="--one-use"&&process.argv.slice(3).every(x=>/^[a-f0-9]{40}$/.test(x)),"OWNER_BINDING");
 const [expectedHead,workerBlob,witnessBlob]=process.argv.slice(3);
 stage="authority";
 need(workerBlob==="d62e59df61586c647b66b93102d717dfd479d7ae"&&witnessBlob==="1ef5e70f50b2e59ad5963cd3ae5e492118f52f6b","IPD1_EXECUTION_BINDING");
 stage="repository";
 need(same(gitText(["rev-parse","--show-toplevel"]),ROOT),"REPOSITORY_ROOT");
 need(/^(https:\/\/github\.com\/|git@github\.com:|ssh:\/\/git@github\.com\/)Sonkhe-Shongwe\/PilotODIN(?:\.git)?$/i.test(gitText(["remote","get-url","origin"])),"REPOSITORY_ORIGIN");
 need(gitText(["branch","--show-current"])===BR&&gitText(["rev-parse","HEAD"])===expectedHead&&!gitText(["status","--porcelain=v1","--untracked-files=normal"]),"HEAD_BRANCH_OR_DIRTY");
 const workerRaw=git(["show",expectedHead+":tools/ipd1_r3_worker.py"]),witnessRaw=git(["show",expectedHead+":tools/ipd1_r3_retail_journey.py"]);
 need(blob(workerRaw)===workerBlob&&blob(witnessRaw)===witnessBlob,"VALIDATION_ASSET_BLOB");
 const nodeDigest=digest(fs.readFileSync(process.execPath));
 need(nodeDigest==="ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c","NODE_IDENTITY_DRIFT");
 emit("WINDOWS_NODE_SHA256",nodeDigest);emit("PRODUCT",C);emit("PRODUCT_TREE",T);
 stage="one_use_guard";temp=path.resolve(os.tmpdir());checkPath(temp);prior=priorSnapshot(temp);
 const reserved=path.join(temp,scratchName);fs.mkdirSync(reserved);scratch=reserved;emit("WINDOWS_ATTEMPT_RESERVED","YES");
 stage="source_admission";
 need(gitText(["rev-parse",C+"^{tree}"])===T&&gitText(["rev-list","--parents","-n","1",C])===C+" "+P,"PRODUCT_IDENTITY");
 const rows=git(["ls-tree","-rlz",C],CAP).toString("utf8").split("\0").filter(Boolean).map(line=>{
   const m=line.match(/^(\d+) blob ([0-9a-f]{40}) +(\d+)\t([^\r\n]+)$/);need(m,"TREE_ENTRY");return {mode:m[1],sha:m[2],size:Number(m[3]),path:m[4]};
 });
 writeNew(path.join(scratch,"manifest.json"),JSON.stringify(rows));
 const payload=rawTransport(rows,input=>{
   const r=execute("git.exe",["cat-file","--batch"],{env:gitEnv,input,maxBuffer:64*1024**2,timeout:60000});need(r.status===0,"RAW_GIT_BATCH");return r.stdout;
 },2119,30264190);
 writeNew(path.join(scratch,"candidate.raw"),payload);
 writeNew(path.join(scratch,"ipd1_worker.py"),workerRaw);
 writeNew(path.join(scratch,"ipd1_retail_journey.py"),witnessRaw);
 emit("RAW_TRANSPORT","PASS blobs="+rows.length+" bytes="+payload.length);
 stage="wsl_journey";
 const wsl=execute("wsl.exe",["-d","Ubuntu-24.04","--exec","/bin/sh","-c",'exec "$HOME/PilotODIN-DevBridge-v2/pillow-wheel-retained-app-20261203/app/venv/bin/python" -I -B "$1" "$2" "$3"',"ipd1-worker",wslPath(path.join(scratch,"ipd1_worker.py")),wslPath(scratch),witnessBlob],{timeout:240000});
 writeNew(path.join(scratch,"wsl.out"),wsl.stdout);writeNew(path.join(scratch,"wsl.err"),wsl.stderr);
 for(const l of wsl.stdout.toString("utf8").split(/\r?\n/))if(/^(SOURCE_BLOBS|WSL_ATTEMPT_RESERVED|WSL_METADATA_ADMISSION|BACKEND_GROUP|FIRST_FAILED_TEST|WSL_RETAINED_METADATA|PRIOR_WSL_PRESERVATION|BACKEND_SETTLEMENT|CHECK_SUMMARY|CHECK_FAILURE|CHECK_REMAINING|PDF_DIGEST|PRIVATE_CHECK_RECORD_SHA256|JOURNEY|DELIVERABLE|WSL_STATUS|WSL_STOP)=[\w .:=+-]{1,240}$/.test(l)){receipt.push(l);console.log(l)}
 need(wsl.status===0&&receipt.includes("WSL_STATUS=PASS")&&receipt.includes("WSL_RETAINED_METADATA=UNCHANGED")&&receipt.includes("PRIOR_WSL_PRESERVATION=UNCHANGED"),"WSL_FAILED_OR_INCOMPLETE");
 stage="deliverable_settlement";
 const names=["synthetic-retail.csv","retail-report-rev1.html","retail-report-rev1.pdf","retail-report-rev2.html","retail-report-rev2.pdf","manifest.json"],folder=path.join(scratch,"deliverables");
 checkPath(folder);need(JSON.stringify(fs.readdirSync(folder).sort())===JSON.stringify([...names].sort()),"DELIVERABLES_LAYOUT");
 for(const name of names){const f=path.join(folder,name),st=checkPath(f);need(st.isFile()&&st.size<=CAP,"DELIVERABLE_BOUND");const b=fs.readFileSync(f);need(receipt.includes("DELIVERABLE="+name+" bytes="+b.length+" sha256="+digest(b)),"DELIVERABLE_DRIFT");}
 need(JSON.stringify(priorSnapshot(temp))===JSON.stringify(prior),"PRIOR_WINDOWS_PRESERVATION_DRIFT");
 need(gitText(["rev-parse","HEAD"])===expectedHead&&gitText(["branch","--show-current"])===BR&&!gitText(["status","--porcelain=v1","--untracked-files=normal"]),"CHECKOUT_DRIFT");
 need(digest(fs.readFileSync(process.execPath))===nodeDigest,"NODE_EXECUTABLE_DRIFT");
 emit("PRIOR_WINDOWS_PRESERVATION","UNCHANGED");emit("LOCAL_WORK_PRESERVED","PASS");
 emit("DELIVERABLES","PASS_6_FILES");emit("STATUS","PASS");
}catch(e){
 emit("STOP_STAGE",stage);emit("STOP_REASON",/^[A-Z0-9_]+$/.test(e.message)?e.message:e.name);emit("STATUS","STOP_NO_REPLAY");process.exitCode=1;
}finally{if(scratch){try{writeNew(path.join(scratch,"receipt.txt"),receipt.join("\n")+"\n")}catch{console.log("RECEIPT_WRITE=FAILED");process.exitCode=1}}}
