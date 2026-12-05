// IPD-2 local feasibility inventory. Read-only, never a launch/admission.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ROOT = path.resolve(__dirname, '../..');
const EXPECTED_NODE = 'ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c';
const PINS = {
  'frontend/package.json':'f221df76e7d1093f628bb0acd8c31153b4a66564',
  'frontend/package-lock.json':'5ee5736f9672e117c981b97446376cfb907d27c6'
};
function need(ok, label) { if (!ok) throw Error(label); }
function plain(file) {
  const absolute = path.resolve(file);
  let current = path.parse(absolute).root;
  for (const part of absolute.slice(current.length).split(path.sep).filter(Boolean)) {
    current = path.join(current, part);
    const st = fs.lstatSync(current);
    need(!st.isSymbolicLink(), 'REDIRECTED_INPUT');
  }
  need(fs.realpathSync.native(absolute).toLowerCase() === absolute.toLowerCase(), 'PATH_IDENTITY');
  const st = fs.lstatSync(absolute);
  need(st.isFile() && st.size > 0 && st.nlink === 1, 'NOT_PLAIN_FILE');
  return st;
}
function fileDigest(file) {
  const before = plain(file);
  need(before.size <= 512*1024*1024, 'BINARY_SIZE_LIMIT');
  const fd = fs.openSync(file, 'r');
  try {
    const opened = fs.fstatSync(fd);
    need(opened.ino === before.ino && opened.dev === before.dev && opened.size === before.size, 'BINARY_IDENTITY');
    const hash = crypto.createHash('sha256'), buffer = Buffer.alloc(65536);
    let n, total = 0;
    while ((n = fs.readSync(fd, buffer, 0, buffer.length, null)) > 0) {
      total += n; need(total <= before.size, 'BINARY_CHANGED');
      hash.update(buffer.subarray(0, n));
    }
    const after = fs.fstatSync(fd);
    need(total === before.size && after.size === before.size && after.mtimeMs === before.mtimeMs && after.ino === before.ino, 'BINARY_CHANGED');
    return {bytes:total, sha256:hash.digest('hex')};
  } finally { fs.closeSync(fd); }
}
function jsonFile(file) {
  const st = plain(file);
  need(st.size <= 1024*1024, 'JSON_SIZE_LIMIT');
  const raw = fs.readFileSync(file);
  need(raw.length === st.size, 'JSON_CHANGED');
  return {raw, value:JSON.parse(raw.toString('utf8'))};
}
function gitBlob(raw) {
  return crypto.createHash('sha1').update(Buffer.from('blob '+raw.length+'\0')).update(raw).digest('hex');
}
function pinned(relative) {
  const v = jsonFile(path.join(ROOT, relative));
  const lf = Buffer.from(v.raw.toString('utf8').replace(/\r\n/g,'\n'));
  need(gitBlob(v.raw) === PINS[relative] || gitBlob(lf) === PINS[relative], 'SOURCE_PIN_MISMATCH');
  return v.value;
}
function observed(file) {
  try {return {status:'PRESENT_NOT_ADMITTED',...fileDigest(file)};}
  catch(e) {return {status:e.code==='ENOENT'?'MISSING':'REFUSED'};}
}
function systemRoot(name) {
  const value = process.env[name];
  return typeof value==='string' && path.isAbsolute(value) ? value : null;
}
function main() {
  need(process.argv.length===3 && process.argv[2]==='--ipd2-readiness-only', 'EXPLICIT_READ_ONLY_SCOPE_REQUIRED');
  need(process.platform==='win32' && process.arch==='x64', 'WINDOWS_X64_REQUIRED');
  const node = fileDigest(process.execPath);
  need(node.sha256===EXPECTED_NODE, 'NODE_IDENTITY_DRIFT');
  pinned('frontend/package.json');
  const lock = pinned('frontend/package-lock.json');
  const rows=Object.entries(lock.packages).filter(([k])=>k);
  need(rows.length===90, 'LOCK_PACKAGE_COUNT');
  const applicable=rows.filter(([k,v])=>(!v.os||v.os.includes('win32'))&&(!v.cpu||v.cpu.includes('x64')));
  need(applicable.length===30, 'WINDOWS_PACKAGE_COUNT');
  const packages={matched:0,missing:[],mismatched:[],refused:[]};
  for(const [k,v] of applicable) {
    need(/^node_modules\/(?:[A-Za-z0-9_.@-]+\/)*[A-Za-z0-9_.@-]+$/.test(k) && !k.split('/').some(x=>x==='.'||x==='..') && typeof v.version==='string', 'PACKAGE_PATH_SCOPE');
    try {
      const data=jsonFile(path.join(ROOT,'frontend',k,'package.json')).value;
      if(data.version===v.version) packages.matched++; else packages.mismatched.push(k);
    } catch(e) {packages[e.code==='ENOENT'?'missing':'refused'].push(k);}
  }
  const local=systemRoot('LOCALAPPDATA');
  const python=local?observed(path.join(local,'PilotODIN-C5','venv','Scripts','python.exe')):{status:'UNKNOWN'};
  const browsers={};
  for (const [label,root] of [['PROGRAM_FILES',systemRoot('ProgramFiles')],['PROGRAM_FILES_X86',systemRoot('ProgramFiles(x86)')]]) {
    if(!root) continue;
    browsers[label+'_CHROME']=observed(path.join(root,'Google','Chrome','Application','chrome.exe'));
    browsers[label+'_EDGE']=observed(path.join(root,'Microsoft','Edge','Application','msedge.exe'));
  }
  const allPresent=packages.matched===30 && python.status==='PRESENT_NOT_ADMITTED' && Object.values(browsers).some(x=>x.status==='PRESENT_NOT_ADMITTED');
  console.log(JSON.stringify({operation:'IPD2_LOCAL_READ_ONLY_INVENTORY',status:allPresent?'INPUTS_PRESENT_NOT_ADMITTED':'PREREQUISITES_MISSING_OR_REFUSED',node,packages,python,browsers,network:false,process_launch:false,files_written:false,acceptance_credit:0}));
}
try { main(); } catch(e) {
  const label=typeof e.message==='string' && /^[A-Z0-9_]{1,64}$/.test(e.message)?e.message:'UNAVAILABLE_OR_UNSAFE_INPUT';
  console.log(JSON.stringify({operation:'IPD2_LOCAL_READ_ONLY_INVENTORY',status:'STOP',reason:label,acceptance_credit:0}));
  process.exitCode=1;
}
