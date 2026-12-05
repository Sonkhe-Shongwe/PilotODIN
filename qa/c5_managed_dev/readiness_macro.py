"""One-use readiness evidence only; no package installation or archive execution."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from . import inspection_core as ic, validation_witnesses as w

ROOT=Path(__file__).resolve().parents[2]
MANIFEST=ROOT/'qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json'
WHEELS={'charset-normalizer','httptools','pandas','pydantic-core','pyyaml','scipy','watchfiles','websockets'}
NPM={'node_modules/@esbuild/win32-x64','node_modules/@rollup/rollup-win32-x64-gnu','node_modules/@rollup/rollup-win32-x64-msvc','node_modules/@tauri-apps/cli-win32-x64-msvc'}
MAX_GETS=12
MAX_BYTES=65629063

def emit(kind,obj):
    print(kind+' '+json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':')),flush=True)

def command(args):
    out=subprocess.run([str(x) for x in args],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    w.need(len(out.stdout)+len(out.stderr)<=4*1024**2,'TOOL_OUTPUT_CAP')
    return out.stdout.decode('utf-8',errors='strict').strip()

def locate(name):
    path=shutil.which(name)
    w.need(path is not None,'MISSING_TOOL_'+name)
    p=Path(path).resolve(strict=True)
    w.need(p.is_file(),'TOOL_NOT_FILE')
    return p

def fact(path,args):
    p=Path(path).resolve(strict=True)
    return {'path':str(p),'sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest(),'version':command(args)}

def tool_facts(profile):
    win=os.name=='nt'
    cache=Path(os.environ['RUNNER_TOOL_CACHE'])
    node=cache/'node'/profile['node']/'x64'/('node.exe' if win else 'bin/node')
    npm=node.parent/('node_modules/npm/bin/npm-cli.js' if win else '../lib/node_modules/npm/bin/npm-cli.js')
    npm=npm.resolve(strict=True)
    rustup=locate('rustup')
    rust=Path(command([rustup,'which','rustc'])).resolve(strict=True)
    cargo=Path(command([rustup,'which','cargo'])).resolve(strict=True)
    curl=Path(os.environ['SystemRoot'])/'System32/curl.exe' if win else Path('/usr/bin/curl')
    python=Path(sys.executable).resolve(strict=True)
    facts={'image':os.environ.get('ImageVersion'),'image_os':os.environ.get('ImageOS'),'platform':platform.platform(),
           'python':fact(python,[python,'--version']),'node':fact(node,[node,'--version']),
           'npm_cli':fact(npm,[node,npm,'--version']),'rustc':fact(rust,[rust,'-vV']),
           'cargo':fact(cargo,[cargo,'--version']),'git':fact(locate('git'),[locate('git'),'--version']),
           'curl':fact(curl,[curl,'--version'])}
    if win:
        pwsh=locate('pwsh')
        facts['powershell']=fact(pwsh,[pwsh,'-NoLogo','-NoProfile','-NonInteractive','-Command','$PSVersionTable.PSVersion.ToString()'])
    emit('READINESS_TOOLS',facts)
    w.need(facts['image']==('20261123.376.1' if win else '20261122.23.1'),'RUNNER_IMAGE')
    w.need(platform.python_version()==profile['python'] and facts['node']['version']=='v'+profile['node']
           and facts['npm_cli']['version']==profile['npm'] and facts['rustc']['version'].startswith('rustc '+profile['rust']+' ')
           and 'host: '+profile['rust_host'] in facts['rustc']['version'] and facts['cargo']['version'].startswith('cargo '+profile['rust']+' '),'TOOL_VERSION')
    return facts

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('REDIRECT_REFUSED')

def fetch(row):
    algo=ic.validate_row(row)
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request(row['url'],headers={'Accept-Encoding':'identity','User-Agent':'PilotODIN-C5-readiness'})
    with op.open(req,timeout=30) as res:
        w.need(res.status==200 and res.geturl()==row['url'] and res.headers.get('Content-Length')==str(row['bytes'])
               and res.headers.get('Content-Encoding','identity')=='identity','RESPONSE_IDENTITY')
        raw=res.read(row['bytes']+1)
    w.need(len(raw)==row['bytes'] and ic.digest(raw,algo)==row[algo],'ARCHIVE_IDENTITY')
    return raw

def scipy_linkage(raw,receipt,llvm):
    selected=[x for x in receipt['native'] if x['format']=='PE' and (x['path'].lower().endswith('.dll') or re.search(r'/(?:_fblas|_flapack)[^/]*\.pyd$',x['path'],re.I))]
    w.need(0<len(selected)<=32 and any(x['path'].lower().endswith('.dll') for x in selected) and any('_fblas' in x['path'] for x in selected),'SCIPY_LINKAGE_SET')
    facts=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z,tempfile.TemporaryDirectory(prefix='c5-readiness-') as td:
        for x in selected:
            payload=z.read(x['path'])
            w.need(len(payload)==x['bytes'] and ic.digest(payload)==x['sha256'],'NATIVE_IDENTITY')
            target=Path(td)/'member.bin'
            target.write_bytes(payload)
            output=command([llvm,'--file-headers','--coff-imports',target])
            w.need('IMAGE_FILE_MACHINE_AMD64' in output,'PE_MACHINE')
            imports=sorted(set(re.findall(r'^\s*Name: ([^\r\n]+\.dll)\s*$',output,re.M|re.I)))
            w.need(imports,'PE_IMPORTS')
            facts.append({'path':x['path'],'sha256':x['sha256'],'imports':imports})
    emit('READINESS_SCIPY_LINKAGE',facts)

def main():
    w.need(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_RUN_ATTEMPT')=='1','HOSTED_SCOPE')
    profile_id=sys.argv[1]
    w.need(profile_id in ('windows','linux') and (os.name=='nt')==(profile_id=='windows'),'PROFILE')
    plan=w.read_plan(MANIFEST.read_bytes())
    profiles=plan['profiles']
    tool_facts(profiles[0 if profile_id=='windows' else 1])
    if profile_id=='windows':
        return
    llvm=Path('/usr/bin/llvm-readobj-18').resolve(strict=True)
    version=command([llvm,'--version'])
    owner=command(['/usr/bin/dpkg-query','-S',llvm])
    w.need('18.1.3' in version and llvm.stat().st_uid==0 and owner.startswith('llvm-18'),'PE_TOOL')
    emit('READINESS_PE_TOOL',{'path':str(llvm),'version':version,'package':owner,'sha256':hashlib.file_digest(llvm.open('rb'),'sha256').hexdigest()})
    p=profiles[0]
    rows=[dict(x,kind='wheel') for x in p['wheels'] if x['name'] in WHEELS]+[dict(x,kind='npm',name=x['id']) for x in p['npm_archives'] if x['id'] in NPM]
    w.need(len(rows)==MAX_GETS and sum(x['bytes'] for x in rows)==MAX_BYTES,'MACRO_SCOPE')
    for row in rows:
        ic.validate_row(row)
    reserved=accepted=completed=0
    try:
        for row in rows:
            reserved+=row['bytes']
            emit('READINESS_REQUEST',{'filename':row['filename'],'reserved_bytes':reserved})
            raw=fetch(row)
            accepted+=len(raw)
            receipt=ic.inspect(raw,row)
            emit('READINESS_ARCHIVE',receipt)
            if row.get('name')=='scipy':
                scipy_linkage(raw,receipt,llvm)
            completed+=1
    finally:
        emit('READINESS_TOTAL',{'completed':completed,'reserved_bytes':reserved,'accepted_bytes':accepted,'max_gets':MAX_GETS,'max_bytes':MAX_BYTES})
    w.need(completed==MAX_GETS,'MACRO_INCOMPLETE')

if __name__=='__main__':
    main()
