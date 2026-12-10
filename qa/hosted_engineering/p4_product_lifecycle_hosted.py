"""P4 focused Quality development: reuse reviewed dependency staging, real generated-only browser/backend."""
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
ACTIVATION_READY = True  # Exact RAPID request, no historical grant replay.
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


def frontend_typecheck(w,profile_id, node, npm_cli, work, scratch, env, rows, extra, disposition, run):
    w.require_live()
    scratch = w.host_scratch(scratch); work = w.owned(work, scratch); extra = w.owned(extra, scratch)
    w.need(rows == w.profile_inputs(profile_id)['npm_archives'], 'NPM_PROFILE')
    w.need(Path(node).is_absolute() and Path(npm_cli).is_absolute(), 'NODE_TOOL_PATH')
    w.need(len(rows) == len({r['id'] for r in rows}) == 30 and not (work / 'node_modules').exists(), 'NPM_INPUT_SET')
    lock = work / 'package-lock.json'; original = w.checked_bytes(lock, lock.stat().st_size, git_blob=w.LOCK_PIN)
    for row in rows:
        approved = disposition['archives'][row['filename']]
        w.need(approved['use'] == 'REVIEWED' and approved['sha512'] == row['sha512'], 'NPM_USE')
        raw = w.checked_bytes(w.owned(extra / row['filename'], extra), row['bytes'])
        w.need(hashlib.sha512(raw).hexdigest() == row['sha512'], 'NPM_ARCHIVE_HASH')
    cache = Path(scratch) / 'npm-cache'; cache.mkdir()
    user_config = Path(scratch) / 'user.npmrc'
    global_config = Path(scratch) / 'global.npmrc'
    for config in (user_config, global_config):
        config.touch(exist_ok=False)
    child = dict(env, PATH=str(Path(node).parent), NPM_CONFIG_USERCONFIG=str(user_config), NPM_CONFIG_GLOBALCONFIG=str(global_config), NPM_CONFIG_CACHE=str(cache),
                 NPM_CONFIG_OFFLINE='true', NPM_CONFIG_IGNORE_SCRIPTS='true', NPM_CONFIG_AUDIT='false', NPM_CONFIG_FUND='false',
                 NPM_CONFIG_UPDATE_NOTIFIER='false', PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1')
    w.need(run((str(node), '--version'), cwd=work, env=child, seconds=10).strip() == b'v22.23.5', 'NODE_VERSION')
    base = (str(node), str(npm_cli))
    w.need(run(base + ('--version',), cwd=work, env=child, seconds=10).strip() == b'10.9.9', 'NPM_VERSION')
    flags = ('--offline', '--ignore-scripts', '--no-audit', '--no-fund', '--cache', str(cache))
    for row in rows:
        path = w.owned(extra / row['filename'], extra)
        raw = w.checked_bytes(path, row['bytes'])
        w.need(hashlib.sha512(raw).hexdigest() == row['sha512'], 'NPM_ARCHIVE_HASH')
        run(base + ('cache', 'add', str(path), *flags), cwd=work, env=child, seconds=60)
    run(base + ('ci', *flags), cwd=work, env=child, seconds=180)
    expected = {r['id']: r['version'] for r in rows}
    w.installed_graph(work, expected)
    modules = work / 'node_modules'
    run((str(node), str(work / 'scripts/verify-npm-lock.mjs'), *(('--installed',) if os.name == 'nt' else ())), cwd=work, env=child, seconds=60)
    run((str(node), str(modules / 'typescript/bin/tsc'), '--noEmit'), cwd=work, env=child, seconds=180)
    w.need(lock.read_bytes() == original, 'NPM_LOCK_MUTATION')
    w.installed_graph(work, expected)
    print('P4_FRONTEND_TYPECHECK_PASS',flush=True)


def main():
    require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_RUN_ATTEMPT')=='1' and os.environ.get('GITHUB_REF_NAME')=='qa/standing-hosted-engineering' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and os.environ.get('RUNNER_OS')=='Linux' and os.environ.get('RUNNER_ARCH')=='X64' and os.getuid()!=0,'HOSTED_SCOPE')
    require(ACTIVATION_READY and os.environ.get('SHEA_SCOPE')=='P4-RAPID-QUALITY-19','EXACT_ACTIVATION_SCOPE')
    require(len(sys.argv)==6,'QUALITY_LAUNCH_ARG_COUNT')
    source, harness, scratch, catalogue_file, fixture = map(Path,sys.argv[1:])
    print('RAPID_QUALITY_LAUNCH_ARGS_PASS count=5',flush=True)
    runner=Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    for p in (source,harness,scratch):
        require(p.is_absolute() and p.parent==runner and p.resolve()==p,'WORKSPACE_SCOPE')
    require(len({source,harness,scratch})==3 and not scratch.exists(),'WORKSPACE_COLLISION')
    scratch.mkdir(mode=0o700)
    env={k:os.environ[k] for k in ('GITHUB_ACTIONS','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_REF_NAME','RUNNER_TEMP')}
    env.update(CI='true',LANG='C.UTF-8',PATH='/opt/hostedtoolcache/Python/3.11.18/x64/bin:/opt/hostedtoolcache/node/22.23.5/x64/bin:/usr/local/bin:/usr/bin:/bin',PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1',PIP_CONFIG_FILE='/dev/null')
    for key in ('HOME','TMPDIR','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_DATA_HOME','XDG_RUNTIME_DIR'):
        d=scratch/key.lower(); d.mkdir(mode=0o700);env[key]=str(d)
    deadline=time.monotonic()+23*60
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
        if '--junitxml' in argv or '--test' in argv or 'playwright-quality' in env.get('RAPID_TEST_SCOPE',''):
            print('P4_TEST_OUTPUT_SHA256',hashlib.sha256(raw+err.read_bytes()).hexdigest(),flush=True)
            for line in (raw+err.read_bytes()).decode('utf8','replace').splitlines()[-180:]: print('P4_TEST',line[:700],flush=True)
        require(child.returncode==0,'COMMAND_FAILED_'+str(counter))
        return raw
    def cmd(argv,cwd=source,seconds=30): return run(argv,cwd=cwd,env=env,seconds=seconds)
    doc=a.catalogue(catalogue_file.read_bytes(),(source/'backend/locks/linux-x64-cp311-source-test.txt').read_bytes(),(source/'frontend/package-lock.json').read_bytes())
    tools={k:Path(v['path']) for k,v in doc['managed_tools'].items()}
    used=tools
    observed={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in used.items()}
    require(observed=={k:doc['managed_tools'][k]['sha256'] for k in used},'MANAGED_INPUT_DRIFT')
    print('P4_MANAGED_INPUTS_PASS',len(observed),os.environ.get('ImageVersion','UNKNOWN'),flush=True)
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
    require(cmd((git,'rev-parse','HEAD')).decode().strip()==os.environ['RAPID_CANDIDATE'] and cmd((git,'rev-parse','HEAD^{tree}')).decode().strip()==os.environ['RAPID_TREE'],'SOURCE_TREE')
    require(not cmd((git,'status','--porcelain','--untracked-files=all','--ignored')).strip(),'SOURCE_DIRTY')
    app=scratch/'app'; app.mkdir()
    entries=cmd((git,'ls-tree','-rz','HEAD')).split(b'\0')
    require(entries[-1]==b'' and 1<len(entries)<=4000,'SOURCE_FILE_COUNT')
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
    # Match the immutable paired Live Dev network contract before any dependency transfer.
    # The fixture capability is ephemeral, not a real owner credential, and is never printed.
    paired_env=dict(env,PILOTODIN_NETWORK_MODE='local-only',PILOTODIN_SERVER_MODE='dev',
                    PILOTODIN_DEV_ORIGIN='http://127.0.0.1:5173',PILOTODIN_DEV_PORT='8000',
                    PILOTODIN_DEV_CAPABILITY=secrets.token_hex(32))
    probe="import runpy; p=runpy.run_path('backend/network_policy.py'); assert p['local_only']() and p['EXPLICIT_MODE']; print('PAIRED_LOCAL_ONLY_PASS')"
    require(run((tools['interpreter'],'-I','-B','-c',probe),cwd=app,env=paired_env,seconds=20).strip()==b'PAIRED_LOCAL_ONLY_PASS','PAIRED_TEST_ENV')
    print('P4_PAIRED_LOCAL_ONLY_PREFLIGHT_PASS',flush=True)
    # The in-process test fixture is deliberately NOT a runtime launcher.
    # Its per-case HOME/DB_PATH redirection is incompatible with a process lease.
    # Verify the real fixture boundary in the exact environment used by pytest.
    home=scratch/'collection-home';home.mkdir(mode=0o700)
    test_env=dict(env,PILOTODIN_HOME=str(home),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    runtime_keys=('PILOTODIN_NETWORK_MODE','PILOTODIN_SERVER_MODE','PILOTODIN_DEV_ORIGIN','PILOTODIN_DEV_PORT','PILOTODIN_DEV_CAPABILITY','PILOTODIN_HOSTED_NATIVE_AUTH','PILOTODIN_DESKTOP_SESSION')
    require(not any(k in test_env for k in runtime_keys),'FIXTURE_RUNTIME_ENV')
    fixture_probe="""import os,runpy
from pathlib import Path
n=runpy.run_path('backend/network_policy.py')
w=runpy.run_path('backend/workspace_boundary.py')
assert n['SESSION_MODE']=='standard' and not n['EXPLICIT_MODE']
home=Path(os.environ['PILOTODIN_HOME'])
assert home.is_dir() and not any(home.iterdir()) and w['storage_home'](str(home))==home
assert not (home/w['LOCK_NAME']).exists()
print('FIXTURE_WORKSPACE_PASS')"""
    require(run((tools['interpreter'],'-I','-B','-c',fixture_probe),cwd=app,env=test_env,seconds=20).strip()==b'FIXTURE_WORKSPACE_PASS','FIXTURE_WORKSPACE')
    negative_probe="""import os,runpy
w=runpy.run_path('backend/workspace_boundary.py')
try:
    w['storage_home'](os.environ['PILOTODIN_HOME'])
except w['WorkspaceBoundaryError'] as exc:
    assert str(exc)=='Runtime workspace requires writer ownership'
else:
    raise AssertionError('Runtime guard must refuse unleased workspace')
print('RUNTIME_WORKSPACE_REFUSAL_PASS')"""
    require(run((tools['interpreter'],'-I','-B','-c',negative_probe),cwd=app,env=dict(paired_env,PILOTODIN_HOME=str(home)),seconds=20).strip()==b'RUNTIME_WORKSPACE_REFUSAL_PASS','RUNTIME_WORKSPACE_REFUSAL')
    print('P4_FIXTURE_WORKSPACE_AND_RUNTIME_REFUSAL_PREFLIGHT_PASS',flush=True)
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
    tests=('tests/test_cf04_quality_commit_transaction.py','tests/test_cf04_quality_preview_transaction.py')
    # TestClient uses in-process ASGI, not real network sockets. Existing
    # fixture-level planner/provider/generate denials remain unchanged.
    # A Python audit hook additionally refuses outbound socket operations.
    # This is not OS network isolation; no product networking code is edited.
    wrapper="""import sys
def no_network(event,args):
    if event in {'socket.connect','socket.sendto','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyname_ex','socket.gethostbyaddr'}:
        raise RuntimeError('Unexpected network operation in disposable HTTP fixture')
sys.addaudithook(no_network)
import pytest
raise SystemExit(pytest.main(sys.argv[1:]))"""
    result=run((python,'-B','-c',wrapper,'-vv','--tb=short','-p','no:cacheprovider','--basetemp',scratch/'pytest-temp','--junitxml',scratch/'http.xml',*tests),cwd=app,env=test_env,seconds=300)
    import xml.etree.ElementTree as ET
    cases=list(ET.parse(scratch/'http.xml').getroot().iter('testcase'))
    require(len(cases)==29 and all(not any(c.find(k) is not None for k in ('failure','error','skipped')) for c in cases),'FROZEN_HTTP_CASES')
    print('P4_HTTP_WITNESS',json.dumps({'passed':len(cases),'names':[c.attrib['classname']+'::'+c.attrib['name'] for c in cases],'xml_sha256':hashlib.sha256((scratch/'http.xml').read_bytes()).hexdigest()}),flush=True)
    frontend_typecheck(w,profile['id'],tools['node'],tools['npm_cli'],app/'frontend',scratch,env,profile['npm_archives'],scratch/'extra',reviewed,run)
    run((tools['node'],'--test',app/'frontend/tests/p1-quality-approval-focus.test.cjs',app/'frontend/tests/p1-quality-preview-whitespace.test.cjs'),cwd=app/'frontend',env=env,seconds=30)
    browser_env=dict(env,C5_CHROME=str(tools['browser']),C5_CHROME_CREDITS_SHA256=doc['managed_tools']['browser']['credits_sha256'])
    run((tools['node'],harness/'qa/c5_managed_dev/chrome_credits.cjs'),cwd=app/'frontend',env=browser_env,seconds=60)
    browser_home=runner/('pilotodin-p1-real-http-'+os.environ['GITHUB_RUN_ID'])
    require(not browser_home.exists() and not browser_home.is_symlink(),'QUALITY_HOME_SCOPE')
    live_env=dict(env,PATH=str(Path(python).parent)+os.pathsep+env['PATH'],PILOTODIN_HOME=str(browser_home),
        P1_REAL_HTTP_E2E='1',RAPID_QUALITY_CHROME=str(tools['browser']),RAPID_TEST_SCOPE='playwright-quality',
        OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    result=run((tools['node'],app/'frontend/node_modules/playwright/cli.js','test',
        '--config=playwright.p1-real-http.config.ts','--grep','real HTTP Quality approval, keyboard consent'),cwd=app/'frontend',env=live_env,seconds=180)
    require(b'RAPID_QUALITY_HTTP_PASS' in result,'QUALITY_HTTP_RESULT')
    print('RAPID_QUALITY_FOCUSED_COMPLETE no_native_build=true no_model=true formal_credit=0',flush=True)
    require(scratch.parent==runner and scratch.resolve()==scratch and scratch.name=='p4-lifecycle-work','SCRATCH_CLEANUP_SCOPE')
    shutil.rmtree(scratch)
    require(not scratch.exists(),'SCRATCH_CLEANUP')
    print('RAPID_QUALITY_FOCUSED_PASS OWNED_SCRATCH_REMOVED',flush=True)


if __name__=='__main__':
    try: main()
    except Exception as exc:
        import traceback
        # Diagnostic location without paths, locals, credentials or arbitrary exception text.
        frames=traceback.extract_tb(exc.__traceback__)
        for frame in frames[-4:]:
            print('RAPID_QUALITY_STOP_FRAME',Path(frame.filename).name,frame.name,frame.lineno,flush=True)
        print('SHEA_STOP',str(exc) if str(exc).replace('_','').isalnum() and len(str(exc))<100 else type(exc).__name__,flush=True)
        sys.exit(1)
