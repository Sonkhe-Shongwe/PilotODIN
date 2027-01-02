"""One-use NI-A manual browser witness. No automation, installation, CI or promotion."""
import ctypes
from ctypes import wintypes
import hashlib
import importlib.metadata as md
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import stat
import struct
import subprocess
import sys
import time
import urllib.request
import urllib.error

ROOT=Path.cwd()
PRODUCT="65b1893a920e9e4dd4db4bfea82aaa073606f326"
TREE="1ac3cd5f164a21a28b66c580b53a86914c569c4f"
OP="NI-A-BROWSER-SYNTHETIC-20261206-E"
SCRIPT="tools/ni_a_browser_witness_e.py"
BRANCH="feature/live-dev-workspace-20261023"
CACHE_MANIFEST="e3c1516b82ef67919c75cb117c9c38853b55a92ad38a2af6b81aff312cdf7d7a"
NODE_SHA="ba93f9a70bd86fce3ebbb39ec758501458453467aa92a34a0a3602d1e3fc2b9c"
PY_SHA="e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff"
JOB=None
FAILURE_LOG=None
BACKEND="import ipaddress, os, sys, threading\ndef guard(event,args):\n    host=None\n    if event in (\"socket.connect\",\"socket.sendto\"):\n        addr=args[1]\n        if not isinstance(addr,tuple) or not addr: raise RuntimeError(\"NI_SOCKET_ADDRESS_REFUSED\")\n        host=addr[0]\n    elif event in (\"socket.getaddrinfo\",\"socket.gethostbyname\",\"socket.gethostbyname_ex\",\"socket.gethostbyaddr\"):\n        host=args[0]\n    elif event in (\"subprocess.Popen\",\"os.system\",\"os.startfile\"):\n        raise RuntimeError(\"NI_CHILD_REFUSED\")\n    if host is not None:\n        try: ok=ipaddress.ip_address(host).is_loopback\n        except ValueError: ok=host==\"localhost\"\n        if not ok: raise RuntimeError(\"NI_NONLOOPBACK_REFUSED\")\nsys.addaudithook(guard)\nsys.path.insert(0,sys.argv[1])\nfrom backend import network_policy as policy, server_entry\nmode=os.environ[\"PILOTODIN_NETWORK_MODE\"]\nassert policy.SESSION_MODE==mode\n# Actual module capture, not monkeypatch of the mode variable.\nos.environ[\"PILOTODIN_NETWORK_MODE\"]=\"standard\" if mode==\"local-only\" else \"local-only\"\ntry: server_entry.owned_app()\nexcept server_entry.WorkspaceBoundaryError as e:\n    assert str(e)==\"Network mode changed before serving\"\nelse: raise RuntimeError(\"NI_CHANGED_MODE_ADMITTED\")\nfinally: os.environ[\"PILOTODIN_NETWORK_MODE\"]=mode\nassert policy.SESSION_MODE==mode\napp=server_entry.owned_app()\nfrom backend import ai_provider as ai, bundled_inference\ndef forbid(*a,**kw): raise AssertionError(\"NI_REAL_TRANSPORT_FORBIDDEN\")\nif mode==\"local-only\":\n    p=ai._CloudPermit({}, \"gemini\",(0,5,\"inert-fixture-key\"),forbid)\n    assert p() is False and p.current() is False\nai._call_provider=forbid\nai._call_ollama=forbid\nbundled_inference.generate=forbid\nimport uvicorn\nserver=uvicorn.Server(uvicorn.Config(app,host=\"127.0.0.1\",port=8000,proxy_headers=False,access_log=False,ws=\"none\",lifespan=\"on\"))\ndef stop():\n    sys.stdin.readline()\n    server.should_exit=True\nthreading.Thread(target=stop,daemon=True).start()\nprint(\"NI_MODE_CAPTURE_PASS \"+mode,flush=True)\nserver.run()\nassert server.started\nprint(\"NI_BACKEND_SETTLED \"+mode,flush=True)\n"
VITE="import {createServer} from './node_modules/vite/dist/node/index.js';\nimport {writeFileSync} from 'node:fs';\nimport process from 'node:process';\nconst token=process.env.NI_WITNESS_TOKEN,phase=process.env.PILOTODIN_NETWORK_MODE,root=process.env.NI_WITNESS_RESULT_DIR;\nif(!/^[a-f0-9]{32}$/.test(token??'')||!['standard','local-only'].includes(phase)||!root)throw Error('NI witness configuration');\nconst evidence={name:'ni-disposable-evidence',configureServer(server){\n  server.middlewares.use((req,res,next)=>{\n    const m=new RegExp('^/ni-witness/'+token+'/(controls|hmr|finish|stop)$').exec(req.url??'');\n    if(!m)return next();\n    if(req.method!=='POST'||req.socket.remoteAddress!=='127.0.0.1'||req.headers.host!=='127.0.0.1:5173'||req.headers.origin!=='http://127.0.0.1:5173'||req.headers['sec-fetch-site']!=='same-origin'||req.headers['content-type']!=='application/json'){res.writeHead(403);res.end();return;}\n    const chunks=[];let size=0;\n    req.on('data',chunk=>{size+=chunk.length;if(size>16384)req.destroy();else chunks.push(chunk)});\n    req.on('end',()=>{try{\n      if(size>16384)throw Error('bound');\n      const body=Buffer.concat(chunks);const parsed=JSON.parse(body);\n      if(parsed.phase!==phase)throw Error('phase');\n      writeFileSync(root+'/'+phase+'-'+m[1]+'.json',body,{flag:'wx'});\n      res.writeHead(204,{'Cache-Control':'no-store'});res.end();\n    }catch{res.writeHead(400);res.end()}});\n  });\n}};\nconst server=await createServer({mode:'development',plugins:[evidence]});\nawait server.listen();\nconsole.log('NI_VITE_READY');\nawait new Promise(resolve=>{process.stdin.once('data',resolve);process.stdin.once('end',resolve);process.stdin.resume()});\nawait server.close();process.stdin.pause();console.log('NI_VITE_SETTLED');\n"
HTML="<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"referrer\" content=\"no-referrer\"><title>NI-A browser witness</title><style>body{font:16px system-ui;max-width:850px;margin:40px auto;padding:0 20px}pre{white-space:pre-wrap;background:#eee;padding:15px}button,a{font:inherit;margin:8px;padding:8px}#objects{width:320px;min-height:40px}</style></head><body><h1>PilotODIN NI-A browser witness</h1><p id=\"phase\"></p><p id=\"state\" role=\"status\">Preparing controls...</p><pre id=\"results\"></pre><div id=\"objects\"></div><div id=\"actions\"></div><script type=\"module\" src=\"./probe.js\"></script></body></html>"
BROWSER_JS="import {config} from './config.js';\nimport {value} from './hmr.js';\nconst {phase,token,report}=config;\nconst dir=document.getElementById('objects'), state=document.getElementById('state'), out=document.getElementById('results'), actions=document.getElementById('actions');\ndocument.getElementById('phase').textContent=phase+' | synthetic loopback only | '+token.slice(0,8);\nconst sink='http://127.0.0.1:5189/'+token+'/'+phase+'/';\nconst origin='http://127.0.0.1:5189';\nconst sleep=ms=>new Promise(r=>setTimeout(r,ms));\nconst definitions={fetch:['connect-src'],ws:['connect-src'],script:['script-src-elem','script-src'],style:['style-src-elem','style-src'],image:['img-src'],frame:['frame-src','child-src'],font:['font-src'],form:['form-action'],object:['object-src'],base:['base-uri']};\nconst results={};\nlet sent=false;\nfunction safeBrowser(){\n  const ua=navigator.userAgent;\n  const edge=ua.match(/Edg\\/([0-9.]+)/), chrome=ua.match(/Chrome\\/([0-9.]+)/), ff=ua.match(/Firefox\\/([0-9.]+)/);\n  return edge?'Edge '+edge[1]:chrome?'Chrome '+chrome[1]:ff?'Firefox '+ff[1]:'other';\n}\nasync function submit(kind,data){\n  const r=await fetch('/ni-witness/'+token+'/'+kind,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'omit',cache:'no-store',body:JSON.stringify({phase,...data})});\n  if(!r.ok)throw Error('Evidence channel refused '+kind);\n}\nfunction elem(tag,props={}){const e=document.createElement(tag);Object.assign(e,props);dir.append(e);return e;}\nfunction load(tag,props,verify=()=>true){\n  return new Promise(resolve=>{\n    const e=document.createElement(tag);Object.assign(e,props);\n    e.onload=()=>resolve(Boolean(verify(e)));e.onerror=()=>resolve(false);\n    dir.append(e);\n  });\n}\nasync function action(name,url){\n  if(name==='fetch'){try{return (await fetch(url,{credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer'})).ok}catch{return false}}\n  if(name==='ws')return new Promise(resolve=>{try{const w=new WebSocket(url.replace('http:','ws:'));w.onopen=()=>{resolve(true);w.close()};w.onerror=()=>resolve(false);setTimeout(()=>{try{w.close()}catch{}},1800)}catch{resolve(false)}});\n  if(name==='script'){window.niScriptLoaded=false;return load('script',{src:url,referrerPolicy:'no-referrer'},()=>window.niScriptLoaded===true)}\n  if(name==='style')return load('link',{rel:'stylesheet',href:url,referrerPolicy:'no-referrer'},()=>getComputedStyle(dir).getPropertyValue('--ni-control').trim()==='yes');\n  if(name==='image')return load('img',{src:url,referrerPolicy:'no-referrer'},e=>e.naturalWidth===1);\n  if(name==='frame'){const f=document.createElement('iframe');f.sandbox='';f.referrerPolicy='no-referrer';f.src=url;dir.append(f);await sleep(700);return null}\n  if(name==='font'){try{const f=new FontFace('NIControl','url(\"'+url+'\")');await f.load();document.fonts.add(f);return f.status==='loaded'}catch{return false}}\n  if(name==='form'){\n    const f=document.createElement('iframe');f.name='ni-form-target';f.setAttribute('sandbox','');dir.append(f);\n    const form=elem('form',{action:url,method:'POST',target:'ni-form-target'});form.submit();await sleep(700);return null;\n  }\n  if(name==='object'){elem('object',{data:url,type:'text/html',width:100,height:35});await sleep(700);return null}\n  if(name==='base'){\n    const b=document.createElement('base');b.href=url;document.head.append(b);await sleep(150);\n    const changed=document.baseURI===url;b.remove();return changed;\n  }\n}\nasync function check(name){\n  const url=sink+name, events=[];\n  const listener=e=>{\n    const uri=e.blockedURI;\n    const expected=name==='ws'?url.replace('http:','ws:'):url;\n    const expectedOrigin=name==='ws'?origin.replace('http:','ws:'):origin;\n    const hostOK=uri===expected||uri===expectedOrigin||uri===expectedOrigin+'/';\n    if(hostOK&&definitions[name].includes(e.effectiveDirective)&&e.disposition==='enforce')events.push({directive:e.effectiveDirective,disposition:e.disposition,target:'loopback-cross-origin'});\n  };\n  document.addEventListener('securitypolicyviolation',listener);\n  let loaded=null;\n  try{loaded=await Promise.race([action(name,url),sleep(3500).then(()=>null)]);await sleep(450)}\n  finally{document.removeEventListener('securitypolicyviolation',listener);dir.replaceChildren()}\n  results[name]={loaded,events:events.slice(0,4)};\n  out.textContent=JSON.stringify(results,null,2);\n}\nfunction button(label,fn){\n  const b=elem('button',{textContent:label});dir.removeChild(b);actions.append(b);\n  b.onclick=async()=>{b.disabled=true;try{await fn()}catch(e){state.textContent='STOP: '+e.message;b.disabled=false}};\n}\nasync function main(){\n  if(Object.keys(localStorage).some(k=>k.startsWith('pilotodin-')))throw Error('Existing PilotODIN browser state; use a fresh ordinary private context');\n  const headers={'X-PilotODIN-Dev-Request':'1'};\n  const health=await fetch('/api/health',{headers,credentials:'omit',cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Local health failed');return r.json()});\n  if(health.network_mode!==phase)throw Error('Mode mismatch');\n  const settings=await fetch('/api/ai/settings',{headers,credentials:'omit',cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Local settings failed');return r.json()});\n  if(phase==='local-only'&&(health.cloud_ai!==false||settings.network_mode!==phase||settings.cloud_enabled!==false))throw Error('Restricted settings mismatch');\n  for(const name of Object.keys(definitions)){state.textContent='Testing '+name;await check(name)}\n  await submit('controls',{browser:safeBrowser(),health:true,settings:true,results});\n  state.textContent='Controls recorded. Wait for the terminal instructions.';\n  if(phase==='standard')button('Finish standard phase (this tab goes blank)',async()=>{await submit('finish',{done:true});location.replace('about:blank')});\n  else {\n    if(!import.meta.hot||value!=='before')throw Error('HMR module unavailable');\n    import.meta.hot.accept('./hmr.js',async updated=>{\n      if(sent||updated?.value!=='after')return;\n      sent=true;\n      await submit('hmr',{updated:true,from:'before',to:'after'});\n      state.textContent='Live Vite HMR update received. Open the real saved report.';\n      button('Open real saved report in a new tab',async()=>{\n        // Fresh ordinary private browsing context ONLY. All keys identify the synthetic project.\n        localStorage.setItem('pilotodin-current',report.project);\n        localStorage.setItem('pilotodin-workspace-tabs-v1-'+report.project,JSON.stringify(['deliver']));\n        localStorage.setItem('pilotodin-workspace-active-v1-'+report.project,'deliver');\n        const a=document.createElement('a');a.href='/#/studio/deliver';a.target='_blank';a.rel='noopener noreferrer';a.textContent='Open PilotODIN Deliver';actions.append(a);\n      });\n      button('Finish after closing the report tab',async()=>{await submit('finish',{done:true});location.replace('about:blank')});\n    });\n  }\n}\nmain().catch(e=>{state.textContent='STOP: '+e.message;button('Stop witness',async()=>{await submit('stop',{stopped:true});location.replace('about:blank')})});\n"
def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def plain(p, directory=False):
    p=Path(p)
    need(p.is_absolute(),"ABSOLUTE_PATH")
    for parent in reversed((p,*p.parents)):
        st=parent.lstat()
        need(not stat.S_ISLNK(st.st_mode) and not getattr(st,"st_file_attributes",0)&0x400,"REDIRECTED_PATH")
        if parent!=p or directory:
            need(stat.S_ISDIR(st.st_mode),"DIRECTORY_IDENTITY")
        else:
            need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"FILE_IDENTITY")
    need(os.path.normcase(str(p.resolve()))==os.path.normcase(str(p)),"PATH_IDENTITY")
    return p.lstat()

def read(p,limit,exact=None):
    st=plain(p)
    need(0<=st.st_size<=limit and (exact is None or st.st_size==exact),"FILE_BOUND")
    with p.open("rb") as f:
        opened=os.fstat(f.fileno())
        identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
        need(identity(opened)==identity(st),"FILE_DRIFT")
        data=f.read(st.st_size+1)
        need(len(data)==st.st_size and identity(os.fstat(f.fileno()))==identity(st),"FILE_DRIFT")
    need(identity(plain(p))==identity(st),"FILE_DRIFT")
    return data

def parts(s):
    v=s.split("/")
    need(all(x and x not in (".","..") and x==x.rstrip(" .") and
             not any(ord(c)<32 or c in '<>:"\\|?*' for c in x) and
             not re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\..*)?",x)
             for x in v),"UNSAFE_MEMBER")
    return v

def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    plain(p.parent,True)
    with p.open("xb") as f:
        f.write(data)

def safe_json(p,limit):
    return json.loads(read(p,limit))

def run(args,cwd,env,timeout,input=None):
    cp=subprocess.run([str(x) for x in args],cwd=cwd,env=env,input=input,
                      capture_output=True,timeout=timeout,check=False)
    if cp.returncode!=0:
        if FAILURE_LOG is not None and not FAILURE_LOG.exists():
            write(FAILURE_LOG,("exit="+str(cp.returncode)+"\n").encode()+cp.stderr[-16000:]+b"\n"+cp.stdout[-16000:])
        raise RuntimeError("CHILD_EXIT_"+str(cp.returncode).replace("-","NEG_"))
    return cp.stdout

def port_free(port):
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        try:
            s.bind(("127.0.0.1",port))
        except OSError:
            raise RuntimeError("LOOPBACK_PORT_OCCUPIED") from None

def attach_job():
    # Assign the supervisor itself first. Children inherit the job, so there
    # is no launch-before-assignment race for browser/server descendants.
    global JOB
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    class Basic(ctypes.Structure):
        _fields_=[("PerProcessUserTimeLimit",ctypes.c_int64),("PerJobUserTimeLimit",ctypes.c_int64),
                  ("LimitFlags",wintypes.DWORD),("MinimumWorkingSetSize",ctypes.c_size_t),
                  ("MaximumWorkingSetSize",ctypes.c_size_t),("ActiveProcessLimit",wintypes.DWORD),
                  ("Affinity",ctypes.c_size_t),("PriorityClass",wintypes.DWORD),("SchedulingClass",wintypes.DWORD)]
    class IO(ctypes.Structure):
        _fields_=[(n,ctypes.c_uint64) for n in ("ReadOperationCount","WriteOperationCount","OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]
    class Extended(ctypes.Structure):
        _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO),("ProcessMemoryLimit",ctypes.c_size_t),
                  ("JobMemoryLimit",ctypes.c_size_t),("PeakProcessMemoryUsed",ctypes.c_size_t),("PeakJobMemoryUsed",ctypes.c_size_t)]
    k.CreateJobObjectW.argtypes=(ctypes.c_void_p,wintypes.LPCWSTR)
    k.CreateJobObjectW.restype=wintypes.HANDLE
    k.SetInformationJobObject.argtypes=(wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD)
    k.AssignProcessToJobObject.argtypes=(wintypes.HANDLE,wintypes.HANDLE)
    k.GetCurrentProcess.restype=wintypes.HANDLE
    job=k.CreateJobObjectW(None,None)
    need(bool(job),"JOB_CREATE")
    limits=Extended()
    limits.BasicLimitInformation.LimitFlags=0x2000
    need(k.SetInformationJobObject(job,9,ctypes.byref(limits),ctypes.sizeof(limits)),"JOB_LIMIT")
    need(k.AssignProcessToJobObject(job,k.GetCurrentProcess()),"JOB_ASSIGNMENT")
    JOB=job # non-inherited handle retained until this supervisor exits

def job_idle():
    class Accounting(ctypes.Structure):
        _fields_=[(n,ctypes.c_int64) for n in ("TotalUserTime","TotalKernelTime","ThisPeriodTotalUserTime","ThisPeriodTotalKernelTime")]+[(n,wintypes.DWORD) for n in ("TotalPageFaultCount","TotalProcesses","ActiveProcesses","TotalTerminatedProcesses")]
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.QueryInformationJobObject.argtypes=(wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.c_void_p)
    data=Accounting()
    need(k.QueryInformationJobObject(JOB,1,ctypes.byref(data),ctypes.sizeof(data),None),"JOB_ACCOUNTING")
    return data.ActiveProcesses==1


def materialise(git,stage,env):
    need(run((git,"rev-parse",PRODUCT+"^{tree}"),ROOT,env,30).decode().strip()==TREE,"PRODUCT_TREE")
    lines=run((git,"ls-tree","-r","-z","--full-tree",PRODUCT,"--","backend","frontend","tools/live_dev.py"),ROOT,env,30).split(b"\0")
    need(lines[-1]==b"","PRODUCT_BLOB_COUNT")
    entries=[]
    seen=set()
    for line in lines[:-1]:
        meta,name=line.split(b"\t",1)
        mode,typ,oid=meta.decode("ascii").split()
        name=name.decode("utf-8")
        if name.startswith("frontend/src-tauri/"): continue
        parts(name)
        need(mode in ("100644","100755") and typ=="blob" and re.fullmatch(r"[0-9a-f]{40}",oid) and name.casefold() not in seen,"PRODUCT_MEMBER")
        seen.add(name.casefold());entries.append((name,oid))
    need(len(entries)==343,"PRODUCT_BLOB_COUNT")
    raw=run((git,"cat-file","--batch"),ROOT,env,60,input=b"".join((oid+"\n").encode("ascii") for _,oid in entries))
    need(len(raw)<32*1024**2,"RAW_TRANSPORT_CAP")
    pos=0;total=0;source=stage/"source";source.mkdir()
    for name,oid in entries:
        end=raw.index(b"\n",pos)
        got,typ,size=raw[pos:end].decode("ascii").split()
        n=int(size);pos=end+1;data=raw[pos:pos+n];pos+=n
        need(got==oid and typ=="blob" and len(data)==n and blob(data)==oid and raw[pos:pos+1]==b"\n","RAW_BLOB_IDENTITY")
        pos+=1;total+=n
        write(source.joinpath(*parts(name)),data)
    need(pos==len(raw) and total==3188127,"RAW_TRANSPORT_SETTLEMENT")
    return source

def stage_graph(cache,source):
    manifest=read(cache/"package-manifest.json",64*1024**2)
    need(sha(manifest)==CACHE_MANIFEST,"CACHE_MANIFEST_DRIFT")
    d=json.loads(manifest)
    need(d["operation"]=="P4-IPD-2-CACHE-PREPARATION-20261205","CACHE_OPERATION")
    lock=safe_json(source/"frontend/package-lock.json",1024**2)
    expected={k for k,v in lock["packages"].items() if k and ("os" not in v or "win32" in v["os"]) and ("cpu" not in v or "x64" in v["cpu"])}
    need(len(d["packages"])==len(expected)==30 and {p["package"] for p in d["packages"]}==expected,"CACHE_PACKAGE_SET")
    import base64
    total=count=0
    for row in d["packages"]:
        k=row["package"];entry=lock["packages"][k]
        need(row["version"]==entry["version"] and row["archive_sha512"]==base64.b64decode(entry["integrity"][7:],validate=True).hex(),"CACHE_PACKAGE_IDENTITY")
        root=cache/"frontend"/Path(*parts(k))
        actual=set()
        for directory,dirs,files in os.walk(root,followlinks=False):
            base=Path(directory)
            for name in dirs: plain(base/name,True)
            for name in files:
                plain(base/name);actual.add((base/name).relative_to(root).as_posix())
        need(len(row["files"])==len(actual) and {m["name"] for m in row["files"]}==actual,"CACHE_FILE_SET")
        for m in row["files"]:
            n=m["bytes"];need(type(n) is int and 0<=n<=512*1024**2,"CACHE_MEMBER_BOUND")
            total+=n;count+=1
            need(total<=122453052 and count<=4334,"CACHE_GRAPH_BOUND")
            data=read(root.joinpath(*parts(m["name"])),n,n)
            need(sha(data)==m["sha256"],"CACHE_FILE_HASH")
            write((source/"frontend").joinpath(*parts(k),*parts(m["name"])),data)
    need((count,total)==(4334,122453052),"CACHE_GRAPH_SETTLEMENT")
    need(sha(read(cache/"package-manifest.json",64*1024**2))==CACHE_MANIFEST,"CACHE_MANIFEST_CHANGED")



def probe(url,headers=None,body=None,method=None):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    if body is not None:
        headers={**(headers or {}),"Content-Type":"application/json"}
        body=json.dumps(body).encode()
    try:
        with opener.open(urllib.request.Request(url,data=body,headers=headers or {},method=method),timeout=3) as res:
            data=res.read(2*1024*1024+1)
            need(len(data)<=2*1024*1024,"HTTP_BODY_BOUND")
            return res.status,res.headers,data
    except urllib.error.HTTPError as e:
        with e: return e.code,e.headers,e.read(4096)
    except OSError:
        return 0,{},b""

def await_probe(proc,url,headers):
    until=time.monotonic()+60
    while time.monotonic()<until:
        need(proc.poll() is None,"OWNED_SERVICE_EXIT")
        result=probe(url,headers)
        if result[0]==200: return result
        time.sleep(.25)
    raise RuntimeError("OWNED_SERVICE_TIMEOUT")

def settle(proc):
    if proc is None: return
    if proc.poll() is None:
        proc.stdin.write(b"STOP\n")
        proc.stdin.flush()
        proc.stdin.close()
        proc.wait(timeout=20)
    need(proc.returncode==0,"OWNED_SERVICE_STOP_FAILED")

def canon(name):
    return re.sub(r"[-_.]+","-",name).lower()


# QA-only browser controls; no actual internet destinations, no arbitrary proxy.
import base64
import http.server
import threading
import urllib.parse

CASES=("fetch","ws","script","style","image","frame","font","form","object","base")
DIRECTIVES={"fetch":{"connect-src"},"ws":{"connect-src"},"script":{"script-src","script-src-elem"},"style":{"style-src","style-src-elem"},"image":{"img-src"},"frame":{"frame-src","child-src"},"font":{"font-src"},"form":{"form-action"},"object":{"object-src"},"base":{"base-uri"}}
PIXEL=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWQAAAABJRU5ErkJggg==")

class Sink(http.server.HTTPServer):
    allow_reuse_address=False
    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

def start_sink(token,font):
    counts={phase:{name:0 for name in CASES} for phase in ("standard","local-only")}
    unexpected=[]
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version="HTTP/1.1"
        def log_message(self,*args): pass
        def setup(self):
            super().setup();self.connection.settimeout(3)
        def do_GET(self): self.handle_case()
        def do_POST(self): self.handle_case()
        def handle_case(self):
            match=re.fullmatch("/"+token+r"/(standard|local-only)/([a-z]+)",self.path)
            if self.headers.get("Host")!="127.0.0.1:5189" or not match or match[2] not in CASES:
                # favicon/unmatched requests do not enter the witness ledger.
                self.send_response(404);self.send_header("Content-Length","0");self.send_header("Connection","close");self.end_headers();self.close_connection=True;return
            phase,name=match.groups()
            if sum(sum(row.values()) for row in counts.values())>=100:
                if len(unexpected)<10: unexpected.append("SINK_REQUEST_LIMIT")
                self.send_error(429);return
            counts[phase][name]+=1
            if name=="ws":
                key=self.headers.get("Sec-WebSocket-Key","")
                try: valid=len(base64.b64decode(key,validate=True))==16
                except ValueError: valid=False
                if self.command!="GET" or not valid or self.headers.get("Upgrade","").lower()!="websocket" or self.headers.get("Origin")!="http://127.0.0.1:5173":
                    unexpected.append("BAD_WS_REQUEST");self.send_error(400);return
                accept=base64.b64encode(hashlib.sha1((key+"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()).decode("ascii")
                self.send_response(101);self.send_header("Upgrade","websocket");self.send_header("Connection","Upgrade");self.send_header("Sec-WebSocket-Accept",accept);self.end_headers()
                # A valid close frame; no application payload or persistent session.
                self.wfile.write(b"\x88\x02\x03\xe8");self.wfile.flush();self.close_connection=True;return
            if (name=="form")!=(self.command=="POST"):
                unexpected.append("BAD_METHOD");self.send_error(405);return
            if name=="form":
                n=int(self.headers.get("Content-Length","0"))
                if not 0<=n<=1024: unexpected.append("FORM_BOUND");self.send_error(400);return
                self.rfile.read(n)
            body,ctype={
                "fetch":(b'{"synthetic":true}',"application/json"),
                "script":(b"window.niScriptLoaded=true;","text/javascript"),
                "style":(b"#objects{--ni-control:yes}","text/css"),
                "image":(PIXEL,"image/png"),
                "font":(font,"font/woff2"),
            }.get(name,(b"<!doctype html><title>NI synthetic</title><p>NI synthetic</p>","text/html"))
            self.send_response(200)
            self.send_header("Content-Type",ctype)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("Access-Control-Allow-Origin","http://127.0.0.1:5173")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Connection","close")
            self.end_headers()
            self.wfile.write(body);self.close_connection=True
    server=Sink(("127.0.0.1",5189),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    return server,thread,counts,unexpected

def validate_controls(data,phase,counts):
    need(data.get("phase")==phase and data.get("health") is True and data.get("settings") is True,"BROWSER_LOCAL_API")
    need(re.fullmatch(r"(?:Chrome|Edge|Firefox) [0-9.]{1,32}|other",data.get("browser","")) is not None,"BROWSER_IDENTITY")
    results=data.get("results",{})
    need(set(results)==set(CASES),"BROWSER_CONTROL_INVENTORY")
    for name in CASES:
        row=results[name]
        need(set(row)=={"loaded","events"} and (type(row["loaded"]) is bool or row["loaded"] is None) and isinstance(row["events"],list),"BROWSER_CONTROL_FORMAT")
        events=row["events"]
        need(len(events)<=4 and all(set(x)=={"directive","disposition","target"} and x["directive"] in DIRECTIVES[name] and x["disposition"]=="enforce" and x["target"]=="loopback-cross-origin" for x in events),"BROWSER_EVENT_FORMAT")
        if phase=="standard":
            need(not events,"STANDARD_POLICY_UNEXPECTED_"+name.upper())
            if name=="base": need(row["loaded"] is True and counts[name]==0,"STANDARD_BASE_CONTROL")
            else:
                need(counts[name]>0,"STANDARD_SINK_MISSING_"+name.upper())
                if name not in ("frame","form","object"):need(row["loaded"] is True,"STANDARD_RESOURCE_FAILED_"+name.upper())
        else:
            need(bool(events) and counts[name]==0 and row["loaded"] is not True,"RESTRICTED_CONTROL_FAILED_"+name.upper())
    return {"browser":data["browser"],"cases":{k:{"loaded":results[k]["loaded"],"enforced_events":len(results[k]["events"]),"sink_hits":counts[k]} for k in CASES}}

def wait_evidence(stage,phase,kind,children,seconds=600):
    path=stage/(phase+"-"+kind+".json")
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        if (stage/(phase+"-stop.json")).exists():raise RuntimeError("OWNER_BROWSER_STOP")
        need(all(p.poll() is None for p in children),"OWNED_SERVICE_EXIT")
        if path.exists():
            # Node writeFileSync is synchronous but the directory entry can become visible first.
            time.sleep(.2)
            return safe_json(path,16384)
        time.sleep(.25)
    raise RuntimeError("BROWSER_EVIDENCE_TIMEOUT_"+kind.upper())

def memory_mib():
    class Memory(ctypes.Structure):
        _fields_=[("dwLength",wintypes.DWORD),("dwMemoryLoad",wintypes.DWORD)]+[(n,ctypes.c_uint64) for n in ("ullTotalPhys","ullAvailPhys","ullTotalPageFile","ullAvailPageFile","ullTotalVirtual","ullAvailVirtual","ullAvailExtendedVirtual")]
    m=Memory();m.dwLength=ctypes.sizeof(m)
    need(ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(m)),"MEMORY_QUERY")
    return m.ullAvailPhys//1048576

def seed_report(api,auth):
    # Exactly one synthetic project, overview/compare artifact and immutable report.
    def call(path,body=None,expected=200):
        status,h,data=probe(api+path,auth,body)
        need(status==expected,"SEED_API_"+str(status))
        return json.loads(data)
    boundary="ni-fixture-boundary"
    csv=b"RecordID,Region,Revenue\n0001,West,120\n0002,East,240\n0003,West,180\n"
    payload=(("--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; filename=\"NI_Browser_Synthetic.csv\"\r\nContent-Type: text/csv\r\n\r\n").encode()+csv+("\r\n--"+boundary+"--\r\n").encode())
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(urllib.request.Request(api+"/projects",data=payload,headers={**auth,"Content-Type":"multipart/form-data; boundary="+boundary}),timeout=15) as res:
        need(res.status==201,"SEED_UPLOAD")
        pid=json.loads(res.read(65536))["id"]
    need(re.fullmatch(r"[a-f0-9]{32}",pid) is not None,"SEED_PROJECT_ID")
    inv=call("/projects/"+pid+"/investigations",{"objective":"Synthetic comparison for NI browser preview"},201)
    iid=inv["id"];need(re.fullmatch(r"[a-f0-9]{32}",iid) is not None,"SEED_INVESTIGATION_ID")
    completed=call("/investigations/"+iid+"/runs",{"operation":"compare","params":{"x":"Region","y":"Revenue"},"expected_version":inv["version"]})
    eid=completed["artifacts"][0]["id"]
    need(re.fullmatch(r"[a-f0-9]{32}",eid) is not None,"SEED_EVIDENCE_ID")
    title="NI Browser Synthetic Report"
    report=call("/projects/"+pid+"/reports",{"title":title,"narrative":"Synthetic preview marker: West and East; <safe> & evidence.","evidence_ids":[eid]},201)
    rid=report["id"];need(re.fullmatch(r"[a-f0-9]{32}",rid) is not None and report["revision"]==1,"SEED_REPORT")
    digest=report["content_sha256"];need(re.fullmatch(r"[a-f0-9]{64}",digest) is not None,"SEED_REPORT_DIGEST")
    status,h,html=probe(api+"/reports/"+rid+"/export/html?revision=1",auth)
    need(status==200 and title.encode() in html and digest.encode() in html and b"&lt;safe&gt;" in html,"SEED_HTML")
    return {"project":pid,"id":rid,"title":title,"revision":1,"content_sha256":digest,"html_sha256":sha(html),"evidence":eid}

def main():
    global FAILURE_LOG
    head=sys.argv[1]
    need(os.name=="nt" and sys.version_info[:2]==(3,11) and struct.calcsize("P")==8,"WINDOWS_SCOPE")
    need(re.fullmatch(r"[a-f0-9]{40}",head),"HEAD_FORMAT")
    stage=Path(os.environ["TEMP"])/("PilotODIN-"+OP)
    plain(stage.parent,True)
    stage.mkdir() # exclusive attempt marker; never replay
    FAILURE_LOG=stage/"command-failure.log"
    receipt={"operation":OP,"head":head,"candidate":PRODUCT,"status":"STOP","stage":"IDENTITY","acceptance_credit":0,"checks":[]}
    backend=vite=None
    sink=sink_thread=None
    counts=unexpected=None
    code=1
    try:
        git=shutil.which("git.exe");need(bool(git),"GIT_REQUIRED")
        env_git=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")
        def g(*args):
            return run((git,*args),ROOT,env_git,90).decode().strip()
        need(Path(g("rev-parse","--show-toplevel")).resolve()==ROOT.resolve(),"REPO_ROOT")
        need(g("remote","get-url","origin").lower().removesuffix(".git") in ("https://github.com/sonkhe-shongwe/pilotodin","git@github.com:sonkhe-shongwe/pilotodin","ssh://git@github.com/sonkhe-shongwe/pilotodin"),"ORIGIN")
        need(g("branch","--show-current")==BRANCH and g("rev-parse","HEAD")==head and not g("status","--porcelain","--untracked-files=normal"),"LOCAL_IDENTITY")
        need(g("ls-remote","--exit-code","origin","refs/heads/"+BRANCH).split()==[head,"refs/heads/"+BRANCH],"REMOTE_HEAD")
        op=json.loads(g("show",head+":CONTINUATION_STATE.json"))["operation"]
        bound=op["owner_local_verification"]
        need(op["id"]==OP and op["state"]=="ISSUED" and bound["candidate"]==PRODUCT and bound["tree"]==TREE and bound["script"]["path"]==SCRIPT and g("rev-parse",head+":"+SCRIPT)==bound["script"]["blob_sha"],"BINDING")
        py=Path(os.environ["LOCALAPPDATA"])/"PilotODIN-C5"/"venv"/"Scripts"/"python.exe"
        need(Path(sys.executable).resolve()==py.resolve() and Path(sys.prefix).resolve()==py.parent.parent.resolve(),"PYTHON_IDENTITY")
        need(sha(read(py,257024,257024))==PY_SHA,"PYTHON_DRIFT")
        node_path=shutil.which("node.exe");need(bool(node_path),"NODE_MISSING")
        node=Path(node_path)
        need(sha(read(node,93882184,93882184))==NODE_SHA,"NODE_DRIFT")
        receipt["stage"]="SOURCE"
        g("fetch","--no-tags","--no-write-fetch-head","origin",PRODUCT)
        source=materialise(git,stage,env_git)
        receipt.update(source_files_verified=343,source_expected_bytes=3188127)
        receipt["stage"]="CACHE"
        stage_graph(Path(os.environ["TEMP"])/"PilotODIN-IPD-2-Cache-Preparation-20261205",source)
        receipt.update(cache_manifest_sha256=CACHE_MANIFEST,cache_files_verified=4334,cache_bytes_verified=122453052)
        lock=read(source/"backend/locks/windows-x64-cp311-source-test.txt",1024**2)
        need(blob(lock)=="92303177614bf0fa659c51814298e293c4a9edf9","LOCK_IDENTITY")
        locked={}
        for row in lock.decode().splitlines():
            if not row.strip() or row.startswith(("#","--")): continue
            m=re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==(\S+)\s+--hash=sha256:",row)
            need(m is not None,"LOCK_FORMAT");locked[canon(m[1])]=m[2]
        actual={}
        for dist in md.distributions():
            name=canon(dist.metadata["Name"]);need(name not in actual,"DUPLICATE_DIST");actual[name]=dist.version
        need(len(locked)==49 and all(actual.get(k)==v for k,v in locked.items()) and not(set(actual)-set(locked)-{"pip","setuptools","wheel"}),"PYTHON_LOCK")
        receipt["lock_matches"]=49
        env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","PATH","COMSPEC","PATHEXT","NUMBER_OF_PROCESSORS","PROCESSOR_ARCHITECTURE","PROCESSOR_IDENTIFIER","OS"}}
        for key,leaf in (("TEMP","tmp"),("TMP","tmp"),("LOCALAPPDATA","local"),("APPDATA","roaming"),("USERPROFILE","profile"),("HOME","profile")):
            folder=stage/leaf;folder.mkdir(exist_ok=True);env[key]=str(folder)
        env.update(PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",NPM_CONFIG_OFFLINE="true",NPM_CONFIG_AUDIT="false",PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1",NO_PROXY="127.0.0.1,localhost")
        frontend=source/"frontend"
        receipt["stage"]="PREFLIGHT"
        attach_job()
        run((py,"-I","-B","-m","pip","check"),source,env,45)
        headroom=memory_mib();receipt["available_memory_mib"]=headroom
        need(headroom>=768,"MEMORY_HEADROOM")
        for port in (8000,5173,5189):port_free(port)
        token=secrets.token_hex(16)
        # Font is an exact member of the admitted retained JS package graph.
        font_path=frontend/"node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2"
        font=read(font_path,1024**2)
        need(font.startswith(b"wOF2"),"FONT_FIXTURE")
        sink,sink_thread,counts,unexpected=start_sink(token,font)
        witness=frontend/("ni-witness-"+token);witness.mkdir()
        write(witness/"index.html",HTML.encode("ascii"))
        write(witness/"probe.js",BROWSER_JS.encode("ascii"))
        write(frontend/"ni-browser-server.mjs",VITE.encode("ascii"))
        cap=secrets.token_hex(32)
        origin="http://127.0.0.1:5173"
        api="http://127.0.0.1:8000/api"
        pair=dict(env,PILOTODIN_HOME=str(source/".pilotodin-dev-data"),PILOTODIN_SERVER_MODE="dev",PILOTODIN_DEV_PORT="8000",PILOTODIN_DEV_ORIGIN=origin,PILOTODIN_DEV_CAPABILITY=cap,PILOTODIN_DESKTOP_ALLOW_DEV="0",VITE_PILOTODIN_AUTH_DEV="1",NI_WITNESS_TOKEN=token,NI_WITNESS_RESULT_DIR=str(stage))
        auth={"X-PilotODIN-Dev-Capability":cap}
        expected_csp="; ".join(("default-src 'none'","script-src 'self'","style-src 'self' 'unsafe-inline'","img-src 'self' data: blob:","font-src 'self'","connect-src 'self' ws://127.0.0.1:5173","frame-src 'self'","object-src 'none'","base-uri 'none'","form-action 'none'","frame-ancestors 'none'"))
        print("\nUse a NEW ordinary private browser window with no other private session using PilotODIN. Keep ChatGPT open in your normal window. No remote debugging, flags, downloads or security changes. If a fresh context is unavailable, Ctrl+C to STOP.",flush=True)
        for mode in ("standard","local-only"):
            receipt["stage"]="BROWSER_"+mode.upper().replace("-","_")
            need(memory_mib()>=768,"PHASE_MEMORY_HEADROOM")
            for port in (8000,5173):port_free(port)
            child=dict(pair,PILOTODIN_NETWORK_MODE=mode)
            with (stage/(mode+"-backend.log")).open("xb") as bl,(stage/(mode+"-vite.log")).open("xb") as vl:
                try:
                    backend=subprocess.Popen([str(py),"-I","-B","-u","-c",BACKEND,str(source)],cwd=source,env=child,stdin=subprocess.PIPE,stdout=bl,stderr=subprocess.STDOUT)
                    status,h,data=await_probe(backend,api+"/health",auth)
                    need(json.loads(data).get("network_mode")==mode,"BACKEND_MODE")
                    report=seed_report(api,auth) if mode=="local-only" else None
                    if report:receipt["synthetic_report"]=report
                    # Separate files only in the new QA directory; never alter candidate assets.
                    cfg={"phase":mode,"token":token,"report":report}
                    (witness/"config.js").write_text("export const config="+json.dumps(cfg,ensure_ascii=True)+";\n",encoding="ascii")
                    (witness/"hmr.js").write_text("export const value='before';\n",encoding="ascii")
                    vite=subprocess.Popen([str(node),str(frontend/"ni-browser-server.mjs")],cwd=frontend,env=child,stdin=subprocess.PIPE,stdout=vl,stderr=subprocess.STDOUT)
                    url=origin+"/"+witness.name+"/index.html"
                    status,h,content=await_probe(vite,url,{})
                    need(h.get("X-PilotODIN-Network-Mode")==mode,"WITNESS_MODE")
                    need((h.get("Content-Security-Policy")==expected_csp) if mode=="local-only" else not h.get("Content-Security-Policy"),"WITNESS_CSP_HEADER")
                    need(cap.encode() not in content,"WITNESS_CAPABILITY_LEAK")
                    print("\n"+mode.upper()+": open this URL in the fresh private window:\n"+url,flush=True)
                    print("Wait for the page's controls. Do not reload. Use its finish button when instructed.",flush=True)
                    observed=wait_evidence(stage,mode,"controls",(backend,vite))
                    receipt[mode.replace("-","_")+"_controls"]=validate_controls(observed,mode,counts[mode])
                    need(not unexpected,"SINK_UNEXPECTED")
                    receipt["checks"].append("B01_STANDARD" if mode=="standard" else "B02_RESTRICTED")
                    if mode=="local-only":
                        print("Controls passed. Testing real Vite HMR update...",flush=True)
                        # Delay after browser controls acknowledgement so accept handler is registered.
                        time.sleep(1)
                        (witness/"hmr.js").write_text("export const value='after';\n",encoding="ascii")
                        hmr=wait_evidence(stage,mode,"hmr",(backend,vite),60)
                        need(hmr=={"phase":mode,"updated":True,"from":"before","to":"after"},"HMR_WITNESS")
                        receipt["checks"].append("B03_BROWSER_API_AND_HMR")
                        print("In the probe page, use Open real saved report, then Open PilotODIN Deliver. In the actual app select the saved NI Browser Synthetic Report, revision 1, then Preview saved HTML. Capture one cropped screenshot of the visible preview (title, revision, escaped text/chart). No download or edits. Also capture the AI Settings local-only note. HMR is witnessed by the actual Vite scratch module update; if DevTools is available, record only the WS status 101 and loopback host, not its query token. Close only the app tab and finish from probe page. If preview fails, capture failure and Ctrl+C.",flush=True)
                    finish=wait_evidence(stage,mode,"finish",(backend,vite))
                    need(finish=={"phase":mode,"done":True},"BROWSER_FINISH")
                    # A short grace interval lets the page navigate to about:blank before the phase switch.
                    time.sleep(1)
                    if report:
                        status,h,body=probe(api+"/reports/"+report["id"]+"?revision=1",auth)
                        need(status==200 and json.loads(body)["content_sha256"]==report["content_sha256"],"REPORT_REVISION_CHANGED")
                        status,h,body=probe(api+"/reports/"+report["id"]+"/export/html?revision=1",auth)
                        need(status==200 and sha(body)==report["html_sha256"],"REPORT_HTML_CHANGED")
                        receipt["report_bytes_preserved"]=True
                        receipt["owner_preview_evidence"]="PENDING_SCREENSHOT_RECONCILIATION"
                    need(not unexpected and (mode!="local-only" or not any(counts[mode].values())),"SINK_LATE_REQUEST")
                finally:
                    try: settle(vite)
                    finally: settle(backend)
                    vite=backend=None
            need(("NI_MODE_CAPTURE_PASS "+mode).encode() in read(stage/(mode+"-backend.log"),2*1024**2),"MODE_CAPTURE_MARKER")
            need(("NI_BACKEND_SETTLED "+mode).encode() in read(stage/(mode+"-backend.log"),2*1024**2),"BACKEND_SETTLEMENT_MARKER")
            need(b"NI_VITE_SETTLED" in read(stage/(mode+"-vite.log"),2*1024**2),"VITE_SETTLEMENT_MARKER")
        sink.shutdown();sink.server_close();sink_thread.join(timeout=5)
        need(not sink_thread.is_alive(),"SINK_SETTLEMENT")
        sink=None
        receipt["sink_counts"]=counts
        receipt["stage"]="SETTLEMENT"
        deadline=time.monotonic()+10
        while not job_idle() and time.monotonic()<deadline: time.sleep(.2)
        need(job_idle(),"OWNED_DESCENDANTS_REMAIN")
        for port in (8000,5173,5189): port_free(port)
        need(g("rev-parse","HEAD")==head and not g("status","--porcelain","--untracked-files=normal"),"LOCAL_WORK_CHANGED")
        receipt.update(status="NI_BROWSER_SYNTHETIC_CONTROLS_PASS_OWNER_PREVIEW_PENDING",descendants_settled=True,browser_automation=False)
        code=0
    except (subprocess.TimeoutExpired,KeyboardInterrupt):
        receipt.update(status="UNKNOWN",reason="TIMEOUT_OR_INTERRUPTION_NO_REPLAY")
    except BaseException as exc:
        reason=str(exc)
        receipt["reason"]=reason if re.fullmatch(r"[A-Z0-9_]{1,100}",reason) else type(exc).__name__
    finally:
        if sink is not None:
            try:
                sink.shutdown();sink.server_close();sink_thread.join(timeout=5)
            except Exception: pass
        if counts is not None:
            receipt["sink_counts"]=counts
            receipt["sink_unexpected"]=unexpected[:10]
        # Job kill-on-close protects only owned descendants on abnormal termination;
        # absence of normal settlement is not recorded as a pass.
        (stage/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
        print(json.dumps(receipt,separators=(",",":")),flush=True)
    return code

if __name__=="__main__":
    raise SystemExit(main())
