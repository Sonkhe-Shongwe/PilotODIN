"""Exact Windows release frontend, isolated disposable runner only; no Tauri or installer."""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tarfile
import time
import zipfile

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'hosted-engineering'/'pillow-corrected'))
from diagnostic_runner import run_command
from cleanup_owned import remove_owned_builder_tree
OP='P4-D1-STATIC-ASSEMBLY-01'

def need(ok,reason):
    if not ok:
        raise ValueError(reason)

def emit(key,value):
    print('FRONTEND_'+key,json.dumps(value,sort_keys=True),flush=True)

def digest(p,algorithm='sha256'):
    with p.open('rb') as f:
        return hashlib.file_digest(f,algorithm).hexdigest()

def validate(lock,plan):
    selected={k:v for k,v in lock['packages'].items() if k and
              (not v.get('os') or 'win32' in v['os']) and
              (not v.get('cpu') or 'x64' in v['cpu'])}
    rows=plan['npm']['rows']
    need(len(selected)==len(rows)==len({r['id'] for r in rows})==30,'NPM_COUNT')
    need(set(selected)=={r['id'] for r in rows},'NPM_CLOSURE')
    need(sum(r['bytes'] for r in rows)==30978940,'NPM_BYTES')
    for r in rows:
        x=selected[r['id']]
        need(r['version']==x['version'] and r['integrity']==x['integrity'] and r['url']==x['resolved'] and r['declared_license']==x['license'],'NPM_LOCK_DRIFT')
        need(re.fullmatch(r'https://registry\.npmjs\.org/(?:@[a-z0-9._-]+/)?[a-z0-9._-]+/-/[a-z0-9._-]+-[0-9.]+\.tgz',r['url']) is not None,'NPM_URL')
        need(re.fullmatch(r'[@a-zA-Z0-9_.-]+\.tgz',r['filename']) is not None,'NPM_FILENAME')
        need(re.fullmatch(r'sha512-[A-Za-z0-9+/]{86}==',r['integrity']) is not None,'NPM_SRI')
    return selected

def inventory_tar(path,row):
    with tarfile.open(path,'r:gz') as t:
        members=t.getmembers()
        need(0<len(members)<=50000 and sum(x.size for x in members)<=512*1024**2,'TAR_BOUNDS')
        files={}
        for x in members:
            p=PurePosixPath(x.name)
            need(p.parts and not p.is_absolute() and not any(y in ('.','..') or ':' in y or chr(92) in y for y in p.parts)
                 and (x.isfile() or x.isdir()),'TAR_MEMBER')
            if x.isfile():
                need(x.name not in files,'TAR_DUPLICATE')
                files[x.name]=x
        roots={PurePosixPath(k).parts[0] for k in files}
        alternate={'node_modules/@types/estree':'estree','node_modules/@types/react':'react','node_modules/@types/react-dom':'react-dom'}
        need(len(roots)==1 and roots<={'package',alternate.get(row['id'],'package')},'TAR_ROOT')
        root=next(iter(roots))
        def read(name,cap):
            x=files[name]
            need(0<x.size<=cap,'TAR_MEMBER_SIZE')
            with t.extractfile(x) as f:
                data=f.read(cap+1)
            need(len(data)==x.size,'TAR_MEMBER_READ')
            return data
        meta=json.loads(read(root+'/package.json',2*1024**2))
        need(meta['name']==row['id'].removeprefix('node_modules/') and meta['version']==row['version'] and meta.get('license')==row['declared_license'],'NPM_METADATA')
        notices={n:hashlib.sha256(read(n,8*1024**2)).hexdigest() for n in files if re.fullmatch(r'(?:license|licence|copying|ofl|notice)(?:[._-].*)?',PurePosixPath(n).name,re.I)}
        prior=row['prior_review']
        need(not prior.get('require_primary_notice') or notices,'PRIMARY_NOTICE')
        expected=prior.get('expected_primary_notice_sha256')
        need(not expected or expected in notices.values(),'PRIMARY_NOTICE_HASH')
        return notices

def extract_node(archive,dest):
    prefix='node-v22.23.5-win-x64'
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        need(0<len(infos)<=50000 and sum(x.file_size for x in infos)<=512*1024**2,'NODE_ZIP_BOUNDS')
        seen=set()
        for x in infos:
            p=PurePosixPath(x.filename)
            need(p.parts and p.parts[0]==prefix and not p.is_absolute() and
                 not any(y in ('.','..') or ':' in y or chr(92) in y for y in p.parts) and
                 not stat.S_ISLNK(x.external_attr>>16) and not x.flag_bits&1,'NODE_ZIP_MEMBER')
            key='/'.join(p.parts).casefold()
            need(key not in seen,'NODE_ZIP_DUPLICATE')
            seen.add(key)
        z.extractall(dest)
    return dest/prefix

def build_for_assembly():
    need(os.name=='nt' and os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REPOSITORY')=='Sonkhe-Shongwe/PilotODIN' and os.environ.get('GITHUB_REF')=='refs/heads/qa/standing-hosted-engineering' and os.environ.get('GITHUB_RUN_ATTEMPT')=='1' and os.environ.get('PILLOW_OPERATION')==OP and sys.version_info[:3]==(3,11,9),'HOST')
    plan=json.loads((ROOT/'desktop_inputs.RECONCILED.json').read_text(encoding='utf-8'))
    work=Path(os.environ['RUNNER_TEMP']).resolve(strict=True)/(OP+'-frontend')
    work.mkdir()
    git=Path(r'C:\Program Files\Git\bin\git.exe')
    curl=Path(r'C:\Windows\System32\curl.exe')
    env=dict(os.environ)
    for k in list(env):
        if k.upper().startswith(('GIT_','NPM_CONFIG_','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NODE_OPTIONS','NODE_PATH')):
            env.pop(k)
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',GIT_LFS_SKIP_SMUDGE='1')
    start=time.monotonic()
    seq=0
    uncertain=False
    def run(argv,cwd=work,seconds=120):
        nonlocal seq,uncertain
        rem=min(seconds,int(1020-(time.monotonic()-start)))
        need(rem>0,'DEADLINE')
        seq+=1
        try:
            return run_command(work,argv,cwd,env,rem,seq,emit,native=False)
        except BaseException:
            uncertain=True
            raise
    def get(url,dest,size,algorithm,expected):
        run([curl,'--disable','--silent','--show-error','--fail','--proto','=https','--max-redirs','0','--noproxy','*','--retry','0','--connect-timeout','10','--max-time','90','--max-filesize',str(size),'--header','Accept-Encoding: identity','--no-ssl-auto-client-cert','--output',dest,'--url',url],seconds=100)
        need(dest.stat().st_size==size and digest(dest,algorithm)==expected,'BODY_IDENTITY')
        emit('INPUT',{'filename':dest.name,'bytes':size,algorithm:expected})
    try:
        product=work/'product'
        product.mkdir()
        run([git,'init','--quiet'],product)
        run([git,'config','--local','core.autocrlf','false'],product)
        run([git,'-c','credential.helper=','-c','http.sslVerify=true','fetch','--quiet','--depth=1','--no-tags','https://github.com/Sonkhe-Shongwe/PilotODIN.git',plan['product']],product,240)
        run([git,'checkout','--quiet','--detach','FETCH_HEAD'],product)
        need(run([git,'rev-parse','HEAD'],product).strip()==plan['product'] and run([git,'rev-parse','HEAD^{tree}'],product).strip()==plan['tree'] and run([git,'rev-parse','HEAD:frontend'],product).strip()==plan['frontend_tree'],'PRODUCT_IDENTITY')
        for path,sha in plan['source_pins'].items():
            need(run([git,'hash-object','--no-filters','--',path],product).strip()==sha,'SOURCE_PIN')
        # Exact ordinary correction projected after baseline pin admission.
        projection={"frontend/src/main.tsx":["2586c24eaadf028d09978c4f98779bea31f448e6","b3e3bc3cadbaee00a8389bb71e1baf5becd8b3eb"],"frontend/src/UnifiedShell.tsx":["73766da6f829e8242b3299e9b4d21ea98d212881","e2a07b934a37ebb6c13509cb52e6f156f75ee895"],"frontend/src/nativeCloseConsent.ts":["a7b067d7251f8452d9ac3c29f54247c5ed41efe2","c8f79a97a6b2fc61410d8d12da7a4544f82aa2c8"],"frontend/src-tauri/src/lib.rs":["fbb3763dbcb74b39e1f8a066d41df4c5f3650c5d","aa371ecd04b58d8d398bac637e416e16c00a1a91"],"frontend/src/QualityWorkspace.tsx":["d471c83cd69a2106e5f7d22f05bd3ce828026fb1","82ca2a53f4eb5743b17c9f1000841c6c1fee0407"],"frontend/tests/p1-native-close-consent.test.cjs":["546cdad68e6f0d17a9644f0cd407d4a580eb45b9","6cd40602107e547cccf5e2d899d7ece018a97aa8"]}
        for rel,(before,after) in projection.items():
            src=ROOT.parents[1]/rel
            dst=product/rel
            need(run([git,'hash-object','--no-filters','--',rel],product).strip()==before,'CORRECTION_BASE')
            need(run([git,'hash-object','--no-filters','--',rel],ROOT.parents[1]).strip()==after,'CORRECTION_PIN')
            dst.write_bytes(src.read_bytes())
            need(run([git,'hash-object','--no-filters','--',rel],product).strip()==after,'CORRECTION_PROJECTION')
        front=product/'frontend'
        lock=front/'package-lock.json'
        original=lock.read_bytes()
        selected=validate(json.loads(original),plan)
        archives=work/'archives'
        archives.mkdir()
        node_row=plan['npm']['node']
        node_zip=archives/node_row['id']
        get(node_row['url'],node_zip,node_row['bytes'],'sha256',node_row['sha256'])
        node_root=extract_node(node_zip,work/'node')
        node=node_root/'node.exe'
        npm=node_root/'node_modules/npm/bin/npm-cli.js'
        cache=work/'npm-cache'
        user=work/'user.npmrc'
        glob=work/'global.npmrc'
        user.touch()
        glob.touch()
        env.update(PATH=str(node_root)+os.pathsep+env['PATH'],NPM_CONFIG_OFFLINE='true',NPM_CONFIG_USERCONFIG=str(user),NPM_CONFIG_GLOBALCONFIG=str(glob),NPM_CONFIG_IGNORE_SCRIPTS='true',NPM_CONFIG_AUDIT='false',NPM_CONFIG_FUND='false',NPM_CONFIG_UPDATE_NOTIFIER='false',PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1')
        need(run([node,'--version'],front).strip()=='v22.23.5' and run([node,npm,'--version'],front).strip()=='10.9.9' and run([node,'-p','process.platform+":"+process.arch'],front).strip()=='win32:x64','NODE_PROFILE')
        flags=['--offline','--ignore-scripts','--no-audit','--no-fund','--cache',cache,'--userconfig',user,'--globalconfig',glob]
        for row in plan['npm']['rows']:
            dest=archives/row['filename']
            expected=base64.b64decode(row['integrity'][7:],validate=True).hex()
            get(row['url'],dest,row['bytes'],'sha512',expected)
            emit('NOTICE',{'package':row['id'],'files':inventory_tar(dest,row)})
            run([node,npm,'cache','add',dest,*flags],front,60)
        run([node,npm,'ci',*flags],front,180)
        run([node,front/'scripts/verify-npm-lock.mjs','--installed'],front,60)
        modules=front/'node_modules'
        actual={}
        for root in modules.iterdir():
            if root.name.startswith('.'):
                continue
            for item in (list(root.iterdir()) if root.name.startswith('@') else [root]):
                meta=json.loads((item/'package.json').read_text(encoding='utf-8'))
                actual['node_modules/'+meta['name']]=meta['version']
        need(actual=={k:v['version'] for k,v in selected.items()},'INSTALLED_GRAPH')
        result=run([node,'--test','tests/p1-native-close-consent.test.cjs'],front,120)
        need('fail 0' in result,'CLOSE_CONTRACT_RESULT')
        emit('RESULT',{'status':'CLOSE_CONTRACT_PASS','source':os.environ['RAPID_CANDIDATE']})
        run([node,modules/'typescript/bin/tsc','--noEmit'],front,180)
        run([node,modules/'vite/bin/vite.js','build'],front,180)
        need(lock.read_bytes()==original,'LOCK_MUTATION')
        dist=front/'dist'
        need((dist/'index.html').is_file(),'DIST_INDEX')
        files=[{'path':q.relative_to(dist).as_posix(),'bytes':q.stat().st_size,'sha256':digest(q)} for q in sorted(dist.rglob('*')) if q.is_file()]
        need(files and any(x['path'].endswith('.js') for x in files) and any(x['path'].endswith('.css') for x in files),'DIST_PAYLOAD')
        receipt={'files':files,'count':len(files),'bytes':sum(x['bytes'] for x in files),'installed':len(actual),'identifier':'com.pilotodin.studio','scope':'RELEASE_FRONTEND_ONLY'}
        emit('BUILD',receipt)
        from assembly_handoff import verify_frontend
        verify_frontend(work, receipt)
        emit('RESULT',{'status':'FRONTEND_SAME_JOB_HANDOFF_READY','scratch':'RETAINED_FOR_CONSUMER','retained':True,'native_shell':False})
        return work, receipt
    except BaseException as e:
        emit('STOP',{'type':type(e).__name__,'reason':str(e)[:160],'settlement':'UNKNOWN' if uncertain else 'NOT_FULLY_VERIFIED'})
        raise
if __name__=='__main__':
    raise SystemExit("STOP: assembly adapter has no standalone execution route")
