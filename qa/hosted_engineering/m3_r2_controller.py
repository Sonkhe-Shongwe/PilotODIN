"""Disarmed M3 R2 same-job QA controller; new exact authority and admission required."""
import ast
import hashlib
import json
from types import SimpleNamespace
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time

import shea_admission as a

PINS = {
    'qa/c5_managed_dev/profile_operations.py': '2b5fcf1684527f40af2efeee686276e9063b0b2e',
    'qa/c5_managed_dev/python_stage.py': '98449dd6526613e0470be8f6651f106f0e958381',
    'qa/c5_managed_dev/validation_witnesses.py': '1b50dc2665f99e3f93c86b2b8581de36dfc8465f',
    'qa/c5_managed_dev/notice_policy.py': 'ad012e1b2fe5c1e10ede0385d9b1cf0e56bf01be',
    'qa/c5_managed_dev/chrome_credits.cjs': 'ee24d39ea66ef1e7be8290d6fb83f9259edce592',
    'qa/c5_managed_dev/validation_coordinator.py': '88d49fc371ed28a09f274befd6bce64bab4e814a',
    'qa/c5_managed_dev/functional_regression.py': '941d7043def9fa702a828fc9ac203139a7175f87',
}
FIXTURE_PIN = 'b2c38ddaa45afdac007d519f4587f33e2276de9f'
ACTIVATION_READY = False  # Disarmed. Requires a distinct owner-approved exact binding.
PRODUCT = "500c197559dd8caceb278ac6250e085ba55c2113"
PRODUCT_TREE = "09595c8ce9cea43724ff5f3042751fe13b820fe9"
HARNESS = 'da35086aedade7c6d8be7c1872ebe9c84613c773'
HARNESS_TREE = '82a3c4ab332c9c20bec31faefdb5326af0582933'
PINS.update({
    'qa/c5_managed_dev/pillow_source_binding.py': '2a2c8627fe06bca8d7990bfb8095b37af0699dc8',
    'qa/c5_managed_dev/pillow_source_build.py': '98d729380921cc7381ff290c5859bd11bc1c0d1d',
    'qa/c5_managed_dev/linux_build_preflight.py': 'f51d678c565730d54e0a165ae28d35855eafb73b',
    'qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json': 'ea4de3f3123bba0f952b76327a3ab8f3d6d8e206',
    'backend/locks/linux-x64-cp311-source-test.txt': a.LOCK,
})
HISTORICAL_NOTICE = 'd78d36db2ed6962dc1960c227d49dd114bd3de4b00c06c95e114c6d269dea8b7'
MAX_APP_BYTES = 165099497



def require(ok, code):
    a.require(ok, code)


def seed_script(raw):
    require(a.blob(raw) == FIXTURE_PIN, 'FIXTURE_PIN')
    source = raw.decode('utf8')
    tree = ast.parse(source)
    names = {'ChartParser', 'extract_svgs'}
    nodes = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
    require({n.name for n in nodes} == names, 'FIXTURE_PARSER')
    return ('from html.parser import HTMLParser\nfrom xml.etree import ElementTree as ET\nimport sys\nfrom pathlib import Path\n' + '\n\n'.join(ast.get_source_segment(source,n) for n in nodes) + '''
raw=Path(sys.argv[1]).read_bytes()
assert 0<len(raw)<=4000000
svgs=extract_svgs(raw.decode('utf8'))
assert len(svgs)==1
svg=ET.fromstring(svgs[0])
assert svg.find('title').text=='Median of Revenue by Region'
assert sorted(r.find('title').text for r in svg.findall('rect') if r.find('title') is not None)==['East: 240','West: 150']
print('SHEA_XML_PASS')
''')


def free_ports():
    for port in (5173,8000):
        with socket.socket() as probe:
            probe.settimeout(.5)
            require(probe.connect_ex(('127.0.0.1',port))!=0,'LISTENER_OCCUPIED')
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind(('127.0.0.1',port))


def group_gone(pid):
    try:
        os.killpg(pid,0)
    except ProcessLookupError:
        return True
    return False


def settle(child):
    if group_gone(child.pid):
        child.wait(timeout=3)
        return
    try:
        os.killpg(child.pid,signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        child.wait(timeout=8)
    except subprocess.TimeoutExpired:
        if not group_gone(child.pid):
            os.killpg(child.pid,signal.SIGKILL)
        child.wait(timeout=5)
    deadline=time.monotonic()+5
    while not group_gone(child.pid) and time.monotonic()<deadline:
        time.sleep(.1)
    require(group_gone(child.pid),'OWNED_GROUP_REMAINS')


def main():
    require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_RUN_ATTEMPT')=='1' and os.environ.get('GITHUB_REF_NAME')=='qa/standing-hosted-engineering' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and os.environ.get('RUNNER_OS')=='Linux' and os.environ.get('RUNNER_ARCH')=='X64' and os.getuid()!=0,'HOSTED_SCOPE')
    require(ACTIVATION_READY and os.environ.get('SHEA_SCOPE')=='M3-R2-DISARMED-20261207','EXACT_ACTIVATION_SCOPE')
    source, harness, scratch, catalogue_file, witness = map(Path,sys.argv[1:])
    runner=Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    for p in (source,harness,scratch):
        require(p.is_absolute() and p.parent==runner and p.resolve()==p,'WORKSPACE_SCOPE')
    require(len({source,harness,scratch})==3 and not scratch.exists(),'WORKSPACE_COLLISION')
    scratch.mkdir(mode=0o700)
    env={k:os.environ[k] for k in ('GITHUB_ACTIONS','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_REF_NAME','RUNNER_TEMP')}
    env.update(CI='true',LANG='C.UTF-8',PATH='/opt/hostedtoolcache/Python/3.11.18/x64/bin:/opt/hostedtoolcache/node/22.23.5/x64/bin:/usr/local/bin:/usr/bin:/bin',PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1',PIP_CONFIG_FILE='/dev/null')
    for key in ('HOME','TMPDIR','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_DATA_HOME','XDG_RUNTIME_DIR'):
        d=scratch/key.lower(); d.mkdir(mode=0o700);env[key]=str(d)
    hard_deadline=float(os.environ['SHEA_T2_DEADLINE'])
    require(time.monotonic()<hard_deadline<=time.monotonic()+1320,'T2_DEADLINE')
    deadline=hard_deadline-600
    require(time.monotonic()<deadline,'T2_ADMISSION_BUDGET')
    require(shutil.disk_usage(runner).free>=8*1024**3,'SCRATCH_FREE_SPACE')
    counter=0
    def run(argv,*,cwd,env,seconds,source_build=False):
        nonlocal counter
        require(Path(argv[0]).is_absolute() and 0<seconds<=(3300 if source_build else 900),'COMMAND_SCOPE')
        if source_build: require(tuple(argv[1:4])==('-B','-m','qa.c5_managed_dev.pillow_source_build'),'BUILD_COMMAND')
        require(Path(cwd).resolve().is_relative_to(scratch) or Path(cwd).resolve().is_relative_to(harness) or Path(cwd).resolve().is_relative_to(source),'COMMAND_CWD')
        for k,v in doc['managed_tools'].items():
            if str(v['path']) in tuple(map(str,argv)): require(hashlib.sha256(Path(v['path']).read_bytes()).hexdigest()==v['sha256'],'TOOL_DRIFT')
        counter+=1; out=scratch/f'command-{counter}.out'; err=scratch/f'command-{counter}.err'
        with out.open('xb') as stdout,err.open('xb') as stderr:
            child=subprocess.Popen(tuple(map(str,argv)),cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True)
            try:
                until=min(deadline,time.monotonic()+seconds)
                while child.poll() is None:
                    require(time.monotonic()<until and out.stat().st_size+err.stat().st_size<=16*1024**2 and shutil.disk_usage(runner).free>=8*1024**3,'COMMAND_BOUND')
                    require(all(not (scratch/(label+'.log')).exists() or (scratch/(label+'.log')).stat().st_size<=16*1024**2 for label in ('backend','frontend')),'SERVICE_LOG_CAP')
                    time.sleep(.05)
            finally:
                settle(child)
        require(out.stat().st_size+err.stat().st_size<=16*1024**2,'COMMAND_OUTPUT')
        print('SHEA_COMMAND',counter,Path(argv[0]).name,child.returncode,flush=True)
        raw=out.read_bytes()
        for line in raw.decode('utf8','replace').splitlines():
            if line.startswith(('C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK','C5_SOURCE_WHEEL_BOUND ','SHEA_REPORT_SEEDED ','SHEA_BROWSER_PREVIEW_PASS ','SHEA_LIVE_PRESERVATION_PASS ','SHEA_BROWSER_SETTLEMENT ','C5_CHROME_EMBEDDED_CREDITS_PASS ','C5_CHROME_CREDITS_RETAINED')) and len(line)<=4096: print(line,flush=True)
        for line in err.read_text(errors='replace').splitlines():
            if line.startswith('SHEA_WITNESS_STOP ') and len(line)<=128: print(line,flush=True)
        if child.returncode and source_build:
            import re
            for line in (raw+err.read_bytes()).decode('utf8','replace').splitlines()[-40:]:
                print('SHEA_BUILD_STOP',re.sub(r'https?://\S+','[URL]',line)[:350],flush=True)
        require(child.returncode==0,'COMMAND_FAILED_'+str(counter))
        return raw
    def cmd(argv,cwd=source,seconds=30): return run(argv,cwd=cwd,env=env,seconds=seconds)
    doc=a.catalogue(catalogue_file.read_bytes(),(source/'backend/locks/linux-x64-cp311-source-test.txt').read_bytes(),(source/'frontend/package-lock.json').read_bytes())
    tools={k:Path(v['path']) for k,v in doc['managed_tools'].items()}
    observed={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in tools.items()}
    a.managed(doc,os.environ.get('ImageVersion'),observed)
    require(Path(sys.executable).resolve()==tools['interpreter'].resolve(),'INTERPRETER_PIN')
    # USN-9259-2: limited generated-fixture disposition only. No hostile SQL,
    # arbitrary database or WAL input, FTS, R-Tree, session changeset or authorizer test.
    # Verify the actually loaded system library/package before any acquisition.
    sqlite_probe = '''import hashlib,json,sqlite3,pathlib,sys
with sqlite3.connect(':memory:') as c:
    assert c.execute('SELECT 1').fetchone()==(1,)
    opts=[x[0] for x in c.execute('PRAGMA compile_options')]
libs=sorted({line.split()[-1] for line in pathlib.Path('/proc/self/maps').read_text().splitlines() if '/libsqlite3.so.' in line and line.split()[-1].startswith('/')})
assert len(libs)==1
p=pathlib.Path(libs[0]);assert p.resolve()==p and p.is_relative_to('/usr/lib/x86_64-linux-gnu')
print(json.dumps({'version':sqlite3.sqlite_version,'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'options':opts}))'''
    sqlite=json.loads(run((tools['interpreter'],'-I','-B','-c',sqlite_probe),cwd=scratch,env=env,seconds=20))
    sqlite_package=run(('/usr/bin/dpkg-query','-W','-f=${Version}','libsqlite3-0:amd64'),cwd=scratch,env=env,seconds=20).decode().strip()
    require(sqlite['version']=='3.45.1' and sqlite_package in ('3.45.1-1ubuntu2.11','3.45.1-1ubuntu2.12'),'SQLITE_RUNTIME_SCOPE')
    require(run(('/usr/bin/dpkg-query','-S',sqlite['path']),cwd=scratch,env=env,seconds=20).decode().strip()=='libsqlite3-0:amd64: '+sqlite['path'],'SQLITE_PACKAGE_OWNER')
    require(not run(('/usr/bin/dpkg','--verify','libsqlite3-0:amd64'),cwd=scratch,env=env,seconds=30).strip(),'SQLITE_PACKAGE_INTEGRITY')
    print('SHEA_SQLITE_SCOPE',sqlite_package,sqlite['sha256'],sqlite['version'],'GENERATED_ONLY',flush=True)
    for package,version in (('gcc','4:13.2.0-7ubuntu1'),('g++','4:13.2.0-7ubuntu1'),('binutils','2.42-4ubuntu2.11'),('autoconf','2.71-3'),('automake','1:1.16.5-1.3ubuntu1'),('libtool','2.4.7-7build1'),('make','4.3-4.1build2'),('pkg-config','1.8.1-2build1')):
        require(run(('/usr/bin/dpkg-query','-W','-f=${Version}',package),cwd=scratch,env=env,seconds=20).decode().strip()==version,'BUILDER_MANAGED_PACKAGE_'+package)
    git=tools['git']
    require(cmd((git,'rev-parse','HEAD')).decode().strip()==PRODUCT and cmd((git,'rev-parse','HEAD^{tree}')).decode().strip()==PRODUCT_TREE,'SOURCE_TREE')
    require(not cmd((git,'status','--porcelain','--untracked-files=all','--ignored')).strip(),'SOURCE_DIRTY')
    app=scratch/'app'; app.mkdir()
    entries=cmd((git,'ls-tree','-rz','HEAD')).split(b'\0')
    require(entries[-1]==b'' and len(entries)==2289,'SOURCE_FILE_COUNT')
    total=0
    for item in entries[:-1]:
        meta,name=item.split(b'\t',1); mode,kind,pin=meta.decode('ascii').split()
        rel=Path(name.decode('utf8'))
        require(mode in ('100644','100755') and kind=='blob' and not rel.is_absolute() and '..' not in rel.parts,'SOURCE_ENTRY')
        path=source/rel
        require(path.is_file() and not path.is_symlink() and path.resolve()==path,'SOURCE_PATH')
        raw=path.read_bytes(); total+=len(raw)
        require(total<=128*1024**2 and a.blob(raw)==pin,'SOURCE_BLOB')
        target=app/rel; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(raw)
        target.chmod(0o700 if mode=='100755' else 0o600)
    print('SHEA_SOURCE_BLOBS_PASS',len(entries)-1,total,flush=True)
    require(cmd((git,'rev-parse','HEAD'),cwd=harness).decode().strip()==HARNESS and cmd((git,'rev-parse','HEAD^{tree}'),cwd=harness).decode().strip()==HARNESS_TREE,'HARNESS_TREE')
    require(not cmd((git,'status','--porcelain','--untracked-files=all','--ignored'),cwd=harness).strip(),'HARNESS_DIRTY')
    for rel,pin in PINS.items(): require(a.blob((harness/rel).read_bytes())==pin,'GUARD_PIN')
    sys.path.insert(0,str(harness))
    from qa.c5_managed_dev import profile_operations as operations, python_stage as p, validation_witnesses as w
    from qa.c5_managed_dev import pillow_source_binding as pillow
    profile=w.profile_inputs('linux-x64-cp311-source-test')
    rows=doc['packages']
    reviews={r['filename']:dict(r['review']) for r in rows}
    by_name={r['filename']:r for r in rows}
    original=[profile['pip'],*profile['wheels'],*profile['npm_archives']]
    require(len(original)==len(by_name)==80,'PROFILE_COUNT')
    for r in original:
        other=by_name[r['filename']]
        fields=('bytes','version','url','sha256','sha512','metadata_sha256','integrity','id')
        require(all(other.get(k)==r[k] for k in fields if k in r),'PROFILE_ROW')
    original_lock=p.check_lock((source/'backend/locks/linux-x64-cp311-source-test.txt').read_bytes(),profile)
    prior=next(dict(r) for r in profile['wheels'] if r['name']=='pillow')
    require(a.blob((harness/'backend/locks/linux-x64-cp311-source-test.txt').read_bytes())==a.LOCK,'HARNESS_LOCK')
    require(not any(x.name in ('reportlab_settings.py','reportlab_settings') for x in app.rglob('reportlab_settings*')),'REPORTLAB_APP_SETTINGS')
    # Existing builder expects an owned scratch, the exact historical module root
    # and a bounded command adapter. Do not instantiate or replay its old grant.
    reviewed={'archives':reviews}
    adapter=SimpleNamespace(scratch=scratch,env=env,tools=tools,disposition_sha=hashlib.sha256(catalogue_file.read_bytes()).hexdigest(),counter=0)
    build_gets=build_caps=build_fetches=0
    def builder_run(argv,**kw):
        nonlocal build_gets,build_caps,build_fetches
        args=tuple(map(str,argv))
        if args[0]==str(tools['curl']):
            require('--max-filesize' in args,'BUILDER_TRANSFER_CAP')
            build_gets+=1;build_caps+=int(args[args.index('--max-filesize')+1])
            require(build_gets<=10 and build_caps<=38532016,'BUILDER_TRANSFER_BUDGET')
        if args[0]==str(tools['git']) and 'fetch' in args:
            build_fetches+=1;require(build_fetches<=2,'BUILDER_FETCH_BUDGET')
        try: return run(argv,**kw)
        finally: adapter.counter=counter
    adapter.run=builder_run
    # Prevent the retained builder appending ambient path locations.
    old_path=os.environ['PATH']; old_cwd=Path.cwd()
    try:
        os.environ['PATH']=env['PATH']
        os.chdir(harness)
        runtime_disposition=pillow.prepare(adapter,profile,reviewed)
    finally:
        os.chdir(old_cwd)
        os.environ['PATH']=old_path
    require(build_fetches==2 and 9<=build_gets<=10,'BUILDER_TRANSFER_COUNT')
    print('SHEA_BUILDER_TRANSFERS',build_gets,build_caps,build_fetches,flush=True)
    built=next(r for r in profile['wheels'] if r['name']=='pillow')
    require(built['version']==prior['version'] and built['metadata_sha256']==prior['metadata_sha256']
            and built['transport']=='PILLOW_SAME_JOB_SOURCE_BUILD'
            and reviews[built['filename']]['expected_primary_notice_sha256']==HISTORICAL_NOTICE,'BUILT_PILLOW_DISPOSITION')
    require(original_lock.count(prior['sha256'].encode())==1 and
            adapter.runtime_lock==original_lock.replace(prior['sha256'].encode(),built['sha256'].encode()),'SINGLE_LOCK_SUBSTITUTION')
    runtime_rows=[profile['pip'],*profile['wheels'],*profile['npm_archives']]
    require(len(runtime_rows)==80 and len({r['filename'] for r in runtime_rows})==80,'RUNTIME_GRAPH')
    require(sum(r['bytes'] for r in runtime_rows)<=MAX_APP_BYTES,'APP_BYTES')
    print('SHEA_PILLOW_BUILT',built['filename'],built['bytes'],built['sha256'],runtime_disposition,flush=True)
    for folder in ('pip','wheels','extra'): (scratch/folder).mkdir()
    from urllib.parse import urlsplit
    requests=0
    transferred=0
    for r in runtime_rows:
        name=r['filename']
        kind='pip' if name==profile['pip']['filename'] else ('npm' if 'sha512' in r else 'wheel')
        target=scratch/({'pip':'pip','wheel':'wheels','npm':'extra'}[kind])/name
        require(not target.exists(),'ARCHIVE_COLLISION')
        local=adapter.local_wheels.get(name)
        if local:
            shutil.copyfile(local,target)
        else:
            endpoint=urlsplit(r['url'])
            require(endpoint.scheme=='https' and endpoint.netloc in ('files.pythonhosted.org','registry.npmjs.org') and not endpoint.query and not endpoint.fragment,'ARCHIVE_URL')
            require(requests<77 and transferred+r['bytes']<=MAX_APP_BYTES,'ARCHIVE_TRANSFER_BUDGET')
            requests+=1;transferred+=r['bytes']
            result=run((tools['curl'],'--disable','--silent','--show-error','--fail','--proto','=https','--noproxy','*','--retry','0','--max-redirs','0','--connect-timeout','10','--max-time','120','--max-filesize',str(r['bytes']),'--header','Accept-Encoding: identity','--output',target,'--write-out','%{http_code}\n%{exitcode}\n%{header_json}','--url',r['url']),cwd=scratch,env=env,seconds=130)
            parts=result.split(b'\n',2)
            require(len(parts)==3 and parts[:2]==[b'200',b'0'],'ARCHIVE_RESPONSE')
            response=json.loads(parts[2])
            require(response.get('content-length')==[str(r['bytes'])] and response.get('content-encoding',['identity'])==['identity'],'ARCHIVE_RESPONSE_HEADERS')
        identity=dict(r,kind=kind)
        if name in by_name:
            identity.update({k:v for k,v in by_name[name].items() if k in ('native','sha256','sha512')})
        a.archive_identity(target,identity)
        operations.verify_staged_archive(target,r,reviews[name])
        a.archive_identity(target,identity)
    require(requests==77 and len(adapter.local_wheels)==3,'ARCHIVE_ROUTE_COUNT')
    print('SHEA_STAGED_ARCHIVES_PASS',len(runtime_rows),requests,transferred,flush=True)
    lock=scratch/'lock.txt'; lock.write_bytes(p.check_lock(adapter.runtime_lock,profile))
    pip=profile['pip']; pip_meta=reviews[pip['filename']]['wheel_expectation']['metadata_sha256']
    python=p.bootstrap_python(tools['interpreter'],scratch/'pip'/pip['filename'],profile,pip_meta,scratch,env,run)
    p.resolve_install(python,profile['wheels'],lock,scratch/'wheels',scratch,env,pip_meta,run)
    pillow.check_installed(python,scratch,env,run)
    p.reportlab_preuse(python,scratch,env,run)
    w.frontend_witness(profile['id'],tools['node'],tools['npm_cli'],app/'frontend',scratch,env,profile['npm_archives'],scratch/'extra',reviewed,run)
    # The generated-only SQLite and exact private source/build/archive/install gates
    # above must all pass before the real integrated factory is admitted.
    require(hard_deadline-time.monotonic()>=600,'T2_WITNESS_RESERVE')
    free_ports()
    witness_root=scratch/'ni06-run';witness_root.mkdir(mode=0o700)
    evidence_env=dict(env,RUNNER_ENVIRONMENT='github-hosted',SHEA_SCOPE='M3-R2-DISARMED-20261207',
                      NI06_RUNTIME_ADMISSION='PASS',NI06_WITNESS_DEADLINE=str(hard_deadline-120))
    print('NI06_FRESH_RUNTIME_ADMISSION_PASS',flush=True)
    # Same admitted runtime, bounded isolated engine diagnostic before any serving.
    # No model publication or holdout evaluation during this diagnostic.
    diagnostic_dir=scratch/'m3-diagnostic';diagnostic_dir.mkdir(mode=0o700)
    probe_log=diagnostic_dir/'probe.out'
    with probe_log.open('xb') as log:
        probe=subprocess.Popen((str(python),'-I','-B',str(witness),'--diagnose',str(app),str(diagnostic_dir)),cwd=scratch,env=dict(evidence_env,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1'),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        probe_deadline=min(hard_deadline-480,time.monotonic()+100)
        while probe.poll() is None and time.monotonic()<probe_deadline and probe_log.stat().st_size<=65536:time.sleep(.1)
    probe_exit=probe.poll()
    probe_gone=group_gone(probe.pid) if probe_exit is not None else False
    print('M3_PROBE_CUSTODY',json.dumps({'direct_exit':probe_exit,'group_gone':probe_gone,'output_bounded':probe_log.stat().st_size<=65536,'scratch_removed':False},sort_keys=True),flush=True)
    require(probe_exit is not None and probe_gone,'M3_PROBE_SETTLEMENT_UNKNOWN')
    require(probe_log.stat().st_size<=65536,'M3_PROBE_OUTPUT_BOUND')
    probe_rows=[]
    for line in probe_log.read_text(errors='replace').splitlines():
        if line.startswith(('M3 NUMERICAL_RUNTIME ','M3 ENGINE_EXCEPTION ','M3 GROUP_ENGINE_DIAGNOSTIC ','M3 TIME_PARSE_DIAGNOSTIC ','M3 ENGINE_DIAGNOSTIC ','M3_STOP ')) and len(line)<=4096:
            print(line,flush=True)
            if line.startswith('M3 ENGINE_DIAGNOSTIC '):probe_rows.append(json.loads(line.split(' ',2)[2]))
    print('M3_PROBE_SETTLED',flush=True)
    require(probe.returncode==0 and len(probe_rows)==1 and probe_rows[0]['status']=='PASS','M3_PROBE_FAILED')
    require(hard_deadline-time.monotonic()>=480,'M3_POST_PROBE_RESERVE')
    out=scratch/'ni06-witness.out'
    with out.open('xb') as log:
        child=subprocess.Popen((str(python),'-I','-B',str(witness),'--admitted',str(app),str(python),str(tools['node']),str(witness_root)),
                               cwd=scratch,env=evidence_env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        while child.poll() is None and time.monotonic()<hard_deadline and out.stat().st_size<=262144:time.sleep(.1)
    # Never signal/kill the actual service witness or its owned descendants here.
    if child.poll() is None:
        print('M3_CONTROLLER_FAILURE_CUSTODY',json.dumps({'witness_exit':None,'witness_group_gone':False,'ports_free':False,'failure_receipts':0,'scratch_removed':False},sort_keys=True),flush=True)
        raise RuntimeError('M3_WITNESS_SETTLEMENT_UNKNOWN')
    require(out.stat().st_size<=262144,'NI06_WITNESS_OUTPUT_BOUND')
    raw=out.read_text(errors='replace')
    cases=[];shutdowns=[];inspector=0;audits=[];failure_custody=[]
    for line in raw.splitlines():
        if line.startswith(('M3 ','M3_STOP ')) and len(line)<=4096:
            print(line,flush=True)
            if line.startswith('M3 '):
                case=line.split(' ',2)[1]
                if case in ('M3_1','M3_2','M3_3','M3_4','M3_5','M3_6','M3_7','M3_8','COMPLETE'):
                    row=json.loads(line.split(' ',2)[2]);require(row['status']=='PASS','M3_CASE_STATUS');cases.append(case)
                elif case=='INSPECTOR_SETTLED':
                    row=json.loads(line.split(' ',2)[2]);require(row['status']=='PASS' and row['direct_exit']==0 and row['group_gone'] is True and row['reader_alive'] is False and row['capture_error'] is False and row['overflow'] is False,'M3_INSPECTOR_SETTLEMENT');inspector+=1
                elif case=='AUDIT':
                    row=json.loads(line.split(' ',2)[2]);require(row['status']=='PASS' and row['verified_artifact'] is True and row['actual_membership'] is True,'M3_AUDIT_EVIDENCE');audits.append(row['task'])
                elif case=='FAILURE_CUSTODY':
                    failure_custody.append(json.loads(line.split(' ',2)[2]))
                elif case=='SHUTDOWN':
                    row=json.loads(line.split(' ',2)[2])
                    if row['status']=='PASS' and row['group_gone'] is True and row['reader_alive'] is False and row['capture_error'] is False and row['overflow'] is False:shutdowns.append(row['label'])
    if child.returncode!=0:
        gone=group_gone(child.pid)
        ports=False
        if gone:
            try:free_ports();ports=True
            except Exception:pass
        print('M3_CONTROLLER_FAILURE_CUSTODY',json.dumps({'witness_exit':child.returncode,'witness_group_gone':gone,'ports_free':ports,'failure_receipts':len(failure_custody),'scratch_removed':False},sort_keys=True),flush=True)
        raise RuntimeError('M3_WITNESS_EXIT')
    require(group_gone(child.pid),'M3_WITNESS_GROUP_REMAINS')
    require(cases==['M3_1','M3_2','M3_3','M3_4','M3_5','M3_6','M3_7','M3_8','COMPLETE'] and 'SETTLEMENT_UNKNOWN' not in raw,'M3_WITNESS_CASES')
    require(sorted(shutdowns)==sorted(('m3-backend','m3-vite','m3-reopen-backend','m3-reopen-vite')),'M3_SHUTDOWN_EVIDENCE')
    require(inspector==1 and audits==['classification','regression'] and not failure_custody,'M3_INSPECTOR_EVIDENCE')
    free_ports()
    print('M3_SERVICES_SETTLED',flush=True)
    # Only delete owned scratch after the exact browser and service settlement.
    require(scratch.parent==runner and scratch.resolve()==scratch and scratch.name=='shea-ni-a-work','SCRATCH_CLEANUP_SCOPE')
    shutil.rmtree(scratch)
    require(not scratch.exists(),'SCRATCH_CLEANUP')
    print('M3_COMPLETE OWNED_SCRATCH_REMOVED',flush=True)


if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('SHEA_STOP',str(exc) if str(exc).replace('_','').isalnum() and len(str(exc))<100 else type(exc).__name__,flush=True)
        sys.exit(1)
