"""DEV-VM-01 proposed ordinary managed-runner adapter.

No permission is inferred from the manifest, fixture or successful inspection.
All gates and pins are intentionally disarmed. No native, model, installer,
owner data, privileged setup, cross-job dependency cache or artifact upload.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import ssl
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request

from .pytest_receipt import is_legacy_failure_marker as legacy_failure_marker
from .hybrid_controls import transport_fields, observation_line
from . import profile_operations as operations, validation_witnesses as w, chrome_route, pillow_source_build

LIVE_ENABLED = True
PLAN_PATH = 'qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json'
DISPOSITION_PATH = 'qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json'
PROFILES = ('windows-x64-cp311-source-test','linux-x64-cp311-source-test')
HOSTS = frozenset(('files.pythonhosted.org','registry.npmjs.org','raw.githubusercontent.com'))
MAX_OUTPUT = 16 * 1024**2
DISK_FLOOR = 8 * 1024**3
MAX_SOURCE = 128 * 1024**2
JOB_SECONDS = 93 * 60
HEX40 = re.compile(r'[a-f0-9]{40}\Z')
HEX64 = re.compile(r'[a-f0-9]{64}\Z')


def regular(path):
    path=Path(path)
    st=path.lstat()
    w.need(stat.S_ISREG(st.st_mode) and not path.is_symlink()
           and not getattr(st,'st_file_attributes',0)&0x400,'REGULAR_FILE')
    return st


def digest(path):
    st=regular(path)
    with Path(path).open('rb') as inp:
        got=hashlib.file_digest(inp,'sha256').hexdigest()
    w.need(regular(path).st_size==st.st_size,'FILE_DRIFT')
    return got


# C-D09 permits a same-job observed fingerprint for explicitly reviewed
# provider-managed tools, not for a directly acquired application archive.
MANAGED_ORIGINS = {
    'interpreter':'PINNED_ACTIONS_SETUP_PYTHON',
    'node':'PINNED_ACTIONS_SETUP_NODE',
    'npm_cli':'PINNED_ACTIONS_SETUP_NODE',
    'rustc':'GITHUB_HOSTED_RUST_TOOLCHAIN',
    'cargo':'GITHUB_HOSTED_RUST_TOOLCHAIN',
    'git':'GITHUB_HOSTED_SYSTEM_TOOL',
    'curl':'GITHUB_HOSTED_SYSTEM_TOOL',
    'powershell':'GITHUB_HOSTED_SYSTEM_TOOL',
}


def tool(row, role, observed=None):
    path=Path(row['path'])
    expected=row['sha256']
    w.need(path.is_absolute() and row['use']=='REVIEWED'
           and row['security']==row['licence_use']=='REVIEWED'
           and path.resolve(strict=True)==path,'MANAGED_TOOL_IDENTITY')
    if expected is None:
        w.need(role in MANAGED_ORIGINS
               and row.get('origin')==MANAGED_ORIGINS[role]
               and row.get('fingerprint_policy')=='OBSERVE_AND_RECHECK_MANAGED',
               'MANAGED_TOOL_OBSERVATION_SCOPE')
    else:
        w.need(isinstance(expected,str) and HEX64.fullmatch(expected),'MANAGED_TOOL_IDENTITY')
    measured=digest(path)
    w.need(expected is None or measured==expected,'MANAGED_TOOL_IDENTITY')
    w.need(observed is None or (HEX64.fullmatch(observed) and measured==observed),
           'MANAGED_TOOL_DRIFT')
    return path,measured


def direct_curl_response(raw, size):
    # curl header_json is a multiline JSON object (including closing newline).
    # Only split the two status records; retain the whole JSON document.
    parts = raw.split(b'\n', 2)
    w.need(len(parts)==3 and parts[0] in (b'200',b'200\r')
           and parts[1] in (b'0',b'0\r'),'APPLICATION_RESPONSE')
    headers = w.strict_json(parts[2])
    w.need(isinstance(headers,dict) and headers.get('content-length')==[str(size)]
           and headers.get('content-encoding',['identity'])==['identity'],'APPLICATION_RESPONSE')


def pillow_curl_response(raw):
    # Windows curl may translate its write-out LF to CRLF. Normalize only
    # the single status-record delimiter, never whitespace in the redirect.
    w.need(isinstance(raw, bytes) and len(raw)<=16389,'PILLOW_CURL_STATUS')
    status,sep,target=raw.partition(b'\n')
    if status.endswith(b'\r'):
        status=status[:-1]
    w.need(bool(sep) and re.fullmatch(rb'[1-5][0-9]{2}',status) is not None,
           'PILLOW_CURL_STATUS')
    w.need(all(32<c<127 for c in target),'PILLOW_REDIRECT_SYNTAX')
    return status.decode('ascii'),target.decode('ascii')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*_args,**_kw):
        raise ValueError('APPLICATION_REDIRECT_REFUSED')


class Adapter:
    def __init__(self,profile,reviewed,source,generation):
        self.profile=profile;self.reviewed=reviewed;self.source=source
        self.deadline=time.monotonic()+JOB_SECONDS
        self.rows={r['filename']:r for r in [profile['pip'],*profile['wheels'],*profile['npm_archives'],*profile['fonts']]}
        w.need(len(self.rows)==86,'ARCHIVE_INVENTORY')
        self.seen=set();self.reserved_bytes=0;self.accepted_bytes=0
        self.requests=0;self.publisher_response_bytes=0
        self.browser_requests=0;self.browser_reserved_bytes=0;self.browser_accepted_bytes=0
        self.uncertain=False;self.counter=0
        root=Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
        w.need(shutil.disk_usage(root).free>=DISK_FLOOR,'SCRATCH_FREE_SPACE')
        self.scratch=w.host_scratch(Path(tempfile.mkdtemp(prefix='pilotodin-c5-',dir=root)))
        self.browser_home=root/('pilotodin-p1-real-http-'+os.environ['GITHUB_RUN_ID'])
        w.need(not self.browser_home.exists() and not self.browser_home.is_symlink(),'BROWSER_HOME_EXISTS')
        self.env=self.environment(root)
        self.opener=None if os.name=='nt' else build_opener(ProxyHandler({}),NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
        self.tools={};self.tool_hashes={}
        names=('interpreter','node','npm_cli','rustc','cargo','git','curl')
        if os.name=='nt': names+=('powershell',)
        for name in names:
            self.tools[name],self.tool_hashes[name]=tool(reviewed[name],name)
            print('C5_MANAGED_TOOL_OBSERVED',name,str(self.tools[name]),
                  self.tool_hashes[name],flush=True)
        self.env['PATH']=os.pathsep.join(dict.fromkeys([str(self.tools[k].parent) for k in ('interpreter','node','rustc','cargo','git')]+self.system_paths()))
        w.need(Path(sys.executable).resolve()==self.tools['interpreter'],'BOOTSTRAP_EXECUTABLE')

    def system_paths(self):
        if os.name!='nt':
            return ['/usr/bin','/bin']
        root=Path(self.env['SystemRoot'])
        return [str(root/'System32'),str(root),str(root/'System32/WindowsPowerShell/v1.0')]

    def environment(self,root):
        env={k:os.environ[k] for k in ('GITHUB_ACTIONS','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_SHA') if k in os.environ}
        env.update(CI='true',RUNNER_TEMP=str(root),PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',
                   PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1',NPM_CONFIG_OFFLINE='true',
                   NPM_CONFIG_IGNORE_SCRIPTS='true',NPM_CONFIG_AUDIT='false',NPM_CONFIG_FUND='false',
                   PIP_CONFIG_FILE=os.devnull,PIP_DISABLE_PIP_VERSION_CHECK='1')
        for key in ('HOME','USERPROFILE','LOCALAPPDATA','APPDATA','TMPDIR','TEMP','TMP',
                    'XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_DATA_HOME','XDG_RUNTIME_DIR'):
            path=self.scratch/('env-'+key.lower());path.mkdir()
            env[key]=str(path)
        if os.name=='nt':
            for key in ('SystemRoot','WINDIR','COMSPEC','PATHEXT','PROCESSOR_ARCHITECTURE','PROCESSOR_ARCHITEW6432'):
                if key in os.environ: env[key]=os.environ[key]
        else:
            env.update(LANG='C.UTF-8',LC_ALL='C.UTF-8')
        return env

    def remaining(self):
        value=self.deadline-time.monotonic()
        w.need(value>0,'JOB_DEADLINE')
        return value

    def recheck_command_tools(self,argv):
        # Recheck direct managed executables and the npm JS entry point.
        # This is not a recursive runtime-tree or child-process attestation.
        executable=Path(argv[0])
        for name,path in self.tools.items():
            if path==executable or (name=='npm_cli' and any(str(path)==str(arg) for arg in argv[1:])):
                checked,measured=tool(self.reviewed[name],name,self.tool_hashes[name])
                w.need(checked==path and measured==self.tool_hashes[name],'MANAGED_TOOL_DRIFT')

    def run(self,argv,*,cwd,env,seconds,pillow_diagnostic=False,source_build=False):
        w.need(argv and Path(argv[0]).is_absolute() and Path(cwd).is_absolute()
               and 0<seconds<=(3300 if source_build else 900),'COMMAND_SCOPE')
        if source_build:
            w.need(tuple(argv[1:4])==('-B','-m','qa.c5_managed_dev.pillow_source_build'),'SOURCE_BUILD_COMMAND')
        w.need(Path(cwd).resolve().is_relative_to(self.scratch.resolve()) or
               Path(cwd).resolve().is_relative_to(w.ROOT.resolve()),'COMMAND_CWD')
        self.recheck_command_tools(argv)
        self.counter+=1
        out=self.scratch/('command-'+str(self.counter)+'.out')
        err=self.scratch/('command-'+str(self.counter)+'.err')
        until=time.monotonic()+min(seconds,self.remaining())
        with out.open('xb') as stdout,err.open('xb') as stderr:
            child=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                                   start_new_session=(os.name!='nt'),shell=False)
            try:
                while child.poll() is None:
                    if time.monotonic()>=until or out.stat().st_size+err.stat().st_size>MAX_OUTPUT:
                        self.uncertain=True
                        if os.name!='nt':
                            try: os.killpg(child.pid,signal.SIGTERM)
                            except ProcessLookupError: pass
                        else:
                            child.terminate()
                        try: child.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            if os.name!='nt':
                                try: os.killpg(child.pid,signal.SIGKILL)
                                except ProcessLookupError: pass
                            else: child.kill()
                            child.wait(timeout=5)
                        raise ValueError('COMMAND_LIMIT')
                    time.sleep(.05)
                if os.name!='nt':
                    try: os.killpg(child.pid,0)
                    except ProcessLookupError: pass
                    else:
                        self.uncertain=True
                        raise ValueError('OBSERVED_PROCESS_GROUP_REMAINS')
            except BaseException:
                if child.poll() is None:
                    self.uncertain=True
                raise
        w.need(out.stat().st_size+err.stat().st_size<=MAX_OUTPUT,'COMMAND_OUTPUT_CAP')
        raw=out.read_bytes()
        # Emit bounded structured counts and test identifiers only. Do not dump
        # arbitrary output or fixture capabilities on either success or failure.
        for line in (raw+err.read_bytes()).decode('utf-8','replace').splitlines():
            counts=re.findall(r'\b\d+ (?:passed|failed|skipped|xfailed|xpassed|errors?)\b',line)
            if counts and re.fullmatch(r'[= 0-9a-zA-Z.,()_-]+',line):
                print('C5_TEST_COUNTS',self.counter,'; '.join(counts),flush=True)
            if legacy_failure_marker(line):
                print(line,flush=True)
            if re.fullmatch(r'C5_NATIVE_STAGE (PREIMPORT_PATH|PREIMPORT_HASH|TEST_GATE_IMPORT|PACKAGE_IMPORT|LOADER_MAPPING|POSTIMPORT_HASH)',line):
                print(line,flush=True)
            if re.fullmatch(r'# (?:tests|pass|fail|skipped|cancelled|todo) \d+',line):
                print('C5_NODE_COUNTS',self.counter,line,flush=True)
            # Print only safe node identities, never the exception message.
            marker = re.fullmatch(r'(FAILED|ERROR) (tests/[A-Za-z0-9_./-]+\.py::[A-Za-z0-9_:.\[\]-]+)(?: - .*)?', line)
            if marker:
                print('C5_FAILED_CASE', self.counter, marker.group(1), marker.group(2), flush=True)
        for line in raw.decode('utf-8','replace').splitlines():
            if re.fullmatch(r'C5_CHROME_EMBEDDED_CREDITS_PASS [0-9]+ [a-f0-9]{64}',line):
                print(line,flush=True)
        # Generated logs stay in the disposable job. Emit only bounded metadata,
        # not arbitrary stdout, dependency bytes or private fixture credentials.
        print('C5_COMMAND',self.counter,Path(argv[0]).name,child.returncode,
              hashlib.sha256(raw).hexdigest(),digest(err),flush=True)
        self.recheck_command_tools(argv)
        if source_build and child.returncode:
            lines=(raw+err.read_bytes()).decode('utf-8','replace').splitlines()
            # Keep bounded failure summaries before the traceback tail.
            failures=[line for line in lines if re.search(
                r'(?i)error:|fatal error|failed to build|build_failed|CMake Error|error building|could not find|not found',
                line)][:30]
            for line in failures+lines[-25:]:
                print('C5_BUILD_LOG',re.sub(r'https?://\S+','[URL]',line)[:400],flush=True)
        if pillow_diagnostic:
            print(observation_line(raw,child.returncode),flush=True)
        if child.returncode and len(argv)>2 and Path(argv[1]).name=='cli.js':
            report = operations.final.browser_failure_summary(raw, argv)
            if report is not None:
                print('C5_BROWSER_FAILURE', json.dumps(report, ensure_ascii=True), flush=True)
        w.need(child.returncode==0,'COMMAND_FAILED_'+str(self.counter))
        out.unlink();err.unlink()
        return raw

    def check_bootstrap(self):
        t=self.tools
        call=lambda argv:self.run(tuple(map(str,argv)),cwd=w.ROOT,env=self.env,seconds=30)
        w.need(call((t['git'],'rev-parse','HEAD')).decode().strip()==self.source,'EXECUTION_CHECKOUT')
        w.need(call((t['git'],'rev-parse','HEAD^')).decode().strip()==operations.SOURCE_PIN,'BASE_SOURCE_PARENT')
        w.need(not call((t['git'],'status','--porcelain','--untracked-files=normal')).strip(),'CHECKOUT_DIRTY')
        w.need(os.environ.get('ImageVersion')==self.reviewed['runner_image'],'MANAGED_RUNNER_IMAGE')
        print('C5_MANAGED_RUNNER_IMAGE',self.reviewed['runner_image'],flush=True)
        for name in ('git','curl'):
            version=self.reviewed[name]['version']
            w.need(isinstance(version,str) and re.fullmatch(r'[0-9]+(?:\.[0-9A-Za-z]+){2,4}',version),
                   'MANAGED_TOOL_VERSION_PIN')
            first=call((t[name],'--version')).decode('ascii','strict').splitlines()[0]
            expected=('git version ' if name=='git' else 'curl ')+version
            w.need(first==expected if name=='git' else first.startswith(expected+' '),
                   'MANAGED_TOOL_VERSION')
        if os.name=='nt':
            w.need(call((t['powershell'],'-NoProfile','-NonInteractive','-Command',
                        '$PSVersionTable.PSVersion.ToString()')).decode().strip()
                   ==self.reviewed['powershell']['version'],'POWERSHELL_VERSION')
        py=call((t['interpreter'],'-I','-B','-c',"import platform,sys; print(sys.implementation.name); print(platform.python_version()); print(sys.maxsize); print(platform.machine().lower())")).decode().splitlines()
        w.need(len(py)==4 and py[:3]==['cpython',self.profile['python'],'9223372036854775807']
               and py[3] in ('x86_64','amd64'),'PYTHON_TOOL_VERSION')
        w.need(call((t['node'],'--version')).decode().strip()=='v'+self.profile['node'],'NODE_TOOL_VERSION')
        w.need(call((t['node'],t['npm_cli'],'--version')).decode().strip()==self.profile['npm'],'NPM_TOOL_VERSION')
        rust=call((t['rustc'],'-Vv')).decode()
        w.need('release: '+self.profile['rust'] in rust.splitlines() and 'host: '+self.profile['rust_host'] in rust.splitlines()
               and call((t['cargo'],'--version')).decode().startswith('cargo '+self.profile['rust']+' '),'RUST_TOOL_VERSION')
        call((t['interpreter'],'-B','tools/build_input_preflight.py','--audit-policy'))
        call((t['node'],'frontend/scripts/verify-npm-lock.mjs'))
        if os.name!='nt':
            chrome=chrome_route.prepare(self,self.reviewed['browser'])
            t['browser'],self.tool_hashes['browser']=tool(self.reviewed['browser'],'browser')
            w.need(t['browser']==chrome,'CHROME_TOOL_BINDING')

    def acquire(self,row,path):
        path=w.owned(path,self.scratch)
        name=row['filename']
        w.need(self.rows.get(name)==row and name not in self.seen and path.name==name and not path.exists(),'ARCHIVE_SCOPE')
        pillow=row.get('transport')=='PILLOW_SAME_JOB_SOURCE_BUILD'
        local=getattr(self,'local_wheels',{}).get(name)
        parsed=urlsplit(row['url'])
        w.need(pillow or (parsed.scheme=='https' and parsed.netloc in HOSTS and parsed.path.startswith('/')
               and not parsed.query and not parsed.fragment),'APPLICATION_ENDPOINT')
        size=row['bytes'];w.need(type(size)is int and 0<size<=64*1024**2,'ARCHIVE_SIZE')
        self.seen.add(name);self.reserved_bytes+=size
        w.need(len(self.seen)<=86 and self.reserved_bytes<=self.profile['application_bounds']['body_bytes'],'APPLICATION_BUDGET')
        if local is not None:
            w.need(regular(local).st_size==size and digest(local)==row['sha256'],'LOCAL_ARCHIVE_IDENTITY')
            shutil.copyfile(local,path)
            w.need(regular(path).st_size==size and digest(path)==row['sha256'],'LOCAL_ARCHIVE_COPY')
            self.accepted_bytes+=size
            print('C5_LOCAL_ARCHIVE_ACCEPTED',len(self.seen),size,row['sha256'],flush=True)
            return
        w.need(not pillow,'SOURCE_WHEEL_NOT_AVAILABLE')
        self.requests+=1
        w.need(self.requests<=self.profile['application_bounds']['requests']==83,'APPLICATION_REQUEST_CAP')
        key='sha512' if 'sha512' in row else 'sha256' if 'sha256' in row else 'git_blob_sha1'
        h=hashlib.new('sha1' if key=='git_blob_sha1' else key)
        if key=='git_blob_sha1':h.update(b'blob '+str(size).encode()+b'\0')
        if os.name=='nt':
            # The selected Windows CPython is for local generated fixtures, not public TLS.
            curl,measured=tool(self.reviewed['curl'],'curl',self.tool_hashes['curl'])
            w.need(curl==self.tools['curl'] and measured==self.tool_hashes['curl'],'CURL_TOOL_DRIFT')
            args=(str(curl),'--disable','--silent','--show-error','--fail','--proto','=https',
                  '--proto-redir','=https','--noproxy','*','--retry','0','--max-redirs','0',
                  '--no-ssl-auto-client-cert','--connect-timeout','10','--max-time','30',
                  '--max-filesize',str(size),'--header','Accept-Encoding: identity',
                  '--output',str(path),'--write-out','%{http_code}\\n%{num_redirects}\\n%{header_json}',
                  '--url',row['url'])
            reply=self.run(args,cwd=self.scratch,env=self.env,seconds=40)
            direct_curl_response(reply,size)
            w.need(regular(path).st_size==size,'APPLICATION_SIZE')
            with path.open('rb') as stream:
                while data:=stream.read(65536):
                    self.remaining();h.update(data)
        else:
            req=Request(row['url'],method='GET',headers={'Accept-Encoding':'identity','User-Agent':'PilotODIN-C5-DEV-VM-01'})
            with self.opener.open(req,timeout=min(30,self.remaining())) as res,path.open('xb') as dst:
                w.need(res.status==200 and res.geturl()==row['url'] and res.headers.get('Content-Length')==str(size)
                       and res.headers.get('Content-Encoding','identity')=='identity','APPLICATION_RESPONSE')
                total=0
                while total<size:
                    self.remaining()
                    data=res.read(min(65536,size-total));w.need(bool(data),'APPLICATION_SHORT_BODY')
                    dst.write(data);h.update(data);total+=len(data)
                w.need(not res.read(1),'APPLICATION_OVER_BODY')
        w.need(regular(path).st_size==size and h.hexdigest()==row[key],'APPLICATION_HASH')
        if key=='sha512' and 'sha256' in row:
            w.need(hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256'],'APPLICATION_SECONDARY_HASH')
        self.accepted_bytes+=size
        print('C5_ARCHIVE_ACCEPTED',len(self.seen),size,key,h.hexdigest(),flush=True)

    def frontend_copy(self,frontend):
        source=w.owned(Path(frontend).parent,self.scratch)
        w.need(not source.exists(),'SOURCE_COPY_EXISTS');source.mkdir()
        raw=self.run((str(self.tools['git']),'ls-files','-s','-z'),cwd=w.ROOT,env=self.env,seconds=30)
        entries=raw.decode('utf-8','strict').split('\0')
        w.need(entries[-1]=='' and 0<len(entries)-1<=5000,'TRACKED_SOURCE_COUNT')
        total=0;seen=set()
        for item in entries[:-1]:
            meta,name=item.split('\t',1);mode,expected,stage=meta.split(' ')
            rel=Path(name)
            w.need(mode in ('100644','100755') and stage=='0' and HEX40.fullmatch(expected)
                   and not rel.is_absolute() and '..' not in rel.parts and name not in seen,'TRACKED_SOURCE_ENTRY')
            seen.add(name)
            src=w.owned(w.ROOT/rel,w.ROOT);st=regular(src)
            w.need(st.st_size<=32*1024**2,'TRACKED_SOURCE_FILE_CAP')
            data=src.read_bytes()
            if w.blob(data)!=expected:data=data.replace(b'\r\n',b'\n')
            w.need(w.blob(data)==expected,'TRACKED_SOURCE_HASH')
            total+=len(data);w.need(total<=MAX_SOURCE,'TRACKED_SOURCE_CAP')
            dst=w.owned(source/rel,source);dst.parent.mkdir(parents=True,exist_ok=True)
            with dst.open('xb') as stream:stream.write(data)
            if mode=='100755' and os.name!='nt':dst.chmod(0o700)
        w.need((source/'backend/main.py').is_file() and (source/'frontend/package-lock.json').is_file(),'FULL_SOURCE_COPY')
        return Path(frontend)

    def cleanup(self):
        w.need(not self.uncertain,'OBSERVED_UNCERTAIN_PROCESS_SETTLEMENT')
        if os.name!='nt':
            for port in (8000,5178,5187):
                with socket.socket() as listener:
                    listener.settimeout(1)
                    w.need(listener.connect_ex(('127.0.0.1',port))!=0,'OBSERVED_LISTENER_REMAINS')
        if self.browser_home.exists():
            w.need(not self.browser_home.is_symlink() and self.browser_home.is_dir()
                   and self.browser_home.resolve()==self.browser_home,'BROWSER_HOME_SCOPE')
            shutil.rmtree(self.browser_home)
        pillow_source_build.remove_owned_builder_tree(self.scratch)
        return {'archive_uses':len(self.seen),'requests':self.requests,'body_bytes':self.accepted_bytes,
                'publisher_response_bytes':self.publisher_response_bytes,
                'cleanup':'OWNED_SCRATCH_REMOVED'}


def main():
    w.need(LIVE_ENABLED is True,'FUNCTIONAL_DRIVER_DISARMED')
    w.require_live()
    w.need(len(sys.argv)==2 and sys.argv[1] in PROFILES,'PROFILE_ARGUMENT')
    pid=sys.argv[1]
    w.need((os.name=='nt')==(pid==PROFILES[0]),'PROFILE_HOST')
    source=os.environ['C5_EXECUTION_SOURCE_SHA'];generation=os.environ['C5_GENERATION']
    w.need(HEX40.fullmatch(source) and HEX64.fullmatch(generation) and operations.SOURCE_PIN is not None
           and os.environ['C5_BASE_SOURCE_SHA']==operations.SOURCE_PIN,'EXECUTION_BINDING')
    raw_plan=(w.ROOT/PLAN_PATH).read_bytes();plan=w.read_plan(raw_plan)
    profile,=[p for p in plan['profiles'] if p['id']==pid]
    raw_disposition=(w.ROOT/DISPOSITION_PATH).read_bytes()
    reviewed,sha=operations.disposition(raw_disposition,plan,profile,source,generation)
    w.need('C5_WINDOWS_RECEIPT' not in os.environ,'HDP_FOREIGN_RECEIPT')
    windows=None
    adapter=Adapter(profile,reviewed,source,generation)
    # Verify all currently required reviewed tool identities before any GET.
    # A failure here must not consume the application download budget.
    try:
        adapter.check_bootstrap()
    except BaseException:
        adapter.cleanup()
        raise
    from . import pillow_source_binding
    adapter.disposition_sha=sha
    try:
        built_disposition=pillow_source_binding.prepare(adapter,profile,reviewed)
    except BaseException:
        if not adapter.uncertain:
            adapter.cleanup()
        raise
    print('C5_SOURCE_DISPOSITION',built_disposition,flush=True)
    adapter.deadline=min(adapter.deadline,time.monotonic()+39*60)
    ops=operations.ProfileOperations(profile,reviewed,adapter.scratch,adapter.env,
        adapter.tools['interpreter'],adapter.tools['node'],adapter.tools['npm_cli'],
        adapter.acquire,adapter.run,adapter.frontend_copy,adapter.cleanup,runtime_lock=adapter.runtime_lock)
    try:
        receipt=operations.c.run_profile(plan,profile,generation,source,built_disposition,windows,ops)
    finally:
        if ops.scratch.exists() and not ops.cleanup_attempted:
            ops.finish_owned_scratch()
    output=json.dumps(receipt,separators=(',',':'),ensure_ascii=True)
    w.need(len(output.encode())<=64*1024,'TERMINAL_RECEIPT_CAP')
    print('C5_FUNCTIONAL_TERMINAL',output,flush=True)
    with Path(os.environ['GITHUB_OUTPUT']).open('a',encoding='utf-8') as stream:
        stream.write('receipt='+output+'\n')


if __name__=='__main__':
    main()
