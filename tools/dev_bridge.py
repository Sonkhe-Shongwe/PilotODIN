"""Owner-started development transport. Never a remote shell or acceptance gate."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import threading

REPO = 'Sonkhe-Shongwe/PilotODIN'
BRANCH = 'feature/live-dev-workspace-20261023'
OWNER_ID = 141870024
ISSUE = 16
ISSUE_ID = 6723531784
ISSUE_MARK = '<!-- PILOTODIN-DEV-BRIDGE-V1 -->'
OP = 'P4-PERSISTENT-OWNER-LOCAL-VALIDATION-20261201'
TARGET = 'c3878a1de50d985345991e05ff0c4bd289506de1'
TREE = '65e529e6cb63b18afd31593574a170c7c9ce339c'
BINDING = 'docs/P4_PERSISTENT_CORRECTIVE_BINDING_2026-12-01.json'
BLOB = '59cca2148167d6a9b5f2cb1e20a574252d2ef8c5'
RUNNER = 'tools/p4_persistent_local.py'
RUNNER_BLOB = '84fa229374fbc7cfd5953d673b30d87fc0c54408'
PINS = {BINDING:BLOB, RUNNER:RUNNER_BLOB,
        'tools/c5_local_stage_a.py':'7c4478584967970acf3761c1d2a4e7af00adf87b',
        'tools/c5_local_stage_b.py':'0936922325b1f9454474e558ac44cbc41b9510d4'}
SIZES = [6,9,21,5,8,4]
ROOT = Path(__file__).resolve().parents[1]
MARK = '<!-- pilotodin-dev-bridge:v1:'+OP+':1 -->'
CATEGORIES = {'AssertionError','Failed','OperationalError','IntegrityError','KeyError','TypeError',
              'ValueError','RuntimeError','AttributeError','TimeoutError','OSError','OTHER'}
CODES = {'OWNER_WINDOWS_ONLY','NO_ARGUMENTS','GIT_REQUIRED','LIVE_CHECKOUT_NOT_CLEAN','BINDING_BLOB',
         'SOURCE_BINDING','SELECTOR_COUNTS','SELECTOR_SCOPE','FETCH_EXACT_CANDIDATE_FIRST','TARGET_PIN',
         'C5_ROOT','C5_PRIOR_DIRECTORY','C5_INTERPRETER','PRIOR_SOURCE_DRIFT','DEPENDENCY_REVIEW_PIN',
         'PRIOR_ADMISSION','ADMISSION_COUNT','ATTEMPT_EXISTS_PRESERVE_AND_REPORT','TARGET_CHECKOUT',
         'INTERPRETER_IDENTITY','WHEELHOUSE_SET','SMOKE_WHEELHOUSE_SET','LOCK_EQUIVALENCE','PDFIUM_IDENTITY',
         'REPORTLAB_CONTEXT','FAILURE_WITNESS','FAILURE_WITNESS_COUNT','FAILURE_WITNESS_SCOPE',
         'SELECTED_TEST_REFUSED','SUBTEST_RECEIPT','REGRESSION_TOTAL','OSError','FileNotFoundError',
         'RuntimeError','ValueError','KeyError','TypeError','CalledProcessError','TimeoutExpired',
         'RUNNER_NONZERO','EVIDENCE_REFUSED','NONE'}


class Stop(RuntimeError):
    pass


def need(ok, code):
    if not ok:
        raise Stop(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'))


def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def plain(path, directory=False):
    st = path.lstat()
    need(not path.is_symlink() and not getattr(st,'st_file_attributes',0)&0x400,'REPARSE_REFUSED')
    need(stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink==1,'PATH_TYPE')
    return st


def bounded_json(root, relative, limit=262144):
    plain(root, True)
    path = root
    parts = Path(relative).parts
    need(parts and not Path(relative).is_absolute() and '..' not in parts,'RECEIPT_PATH')
    for part in parts[:-1]:
        path = path/part
        plain(path, True)
    path = path/parts[-1]
    need(0 < plain(path).st_size <= limit,'RECEIPT_SIZE')
    with path.open('rb') as stream:
        raw = stream.read(limit+1)
    need(len(raw)<=limit,'RECEIPT_SIZE')
    def unique(pairs):
        result = {}
        for k,v in pairs:
            need(k not in result,'DUPLICATE_JSON_KEY')
            result[k]=v
        return result
    return json.loads(raw, object_pairs_hook=unique)


def binding_groups(binding):
    need(binding['source']==TARGET and binding['tree']==TREE,'BINDING_IDENTITY')
    groups = binding['exact_test_nodes']
    need(type(groups) is dict and [len(v) for v in groups.values()]==SIZES,'BINDING_GROUPS')
    nodes = [n for p, values in groups.items() for n in values]
    need(len(set(nodes))==53 and all(type(n) is str and n.startswith(p+'::') for p,v in groups.items() for n in v),'BINDING_NODES')
    return groups


def authority(state):
    op = state['operation']
    local = state['task']['persistent_owner_local_validation']
    grants = [g for g in state['authority']['restricted_active'] if g['id']==OP]
    bridge = state['task']['dev_bridge']
    need(state['repository']=={'name':REPO,'branch':BRANCH} and state['task']['id']==OP
         and op['id']==OP and op['state']=='PREPARED' and op['source_sha']==TARGET and op['source_tree']==TREE
         and op['runner']=={'path':RUNNER,'blob_sha':RUNNER_BLOB}
         and local['status']=='PREPARED_NOT_EXECUTED' and local['attempt']==1
         and not state['pending_runs'] and not state['pending_operations']
         and len(grants)==1 and grants[0]['state']=='APPROVED' and grants[0]['source_sha']==TARGET
         and grants[0]['reserved_operation']==OP and grants[0]['owner_invoked_only'] is True and grants[0]['attempt']==1
         and bridge['status']=='SOURCE_VERIFIED_PENDING_ROUND_TRIP' and bridge['issue']==ISSUE
         and state['phase']['active']=='P4' and state['phase']['installer_frozen'] is True
         and state['phase']['next_phase_authorized'] is False,'TASK_NOT_AUTHORISED')


def failure_rows(rows, selected):
    need(type(rows) is list and len(rows)<=32,'FAILURE_ROWS')
    for row in rows:
        need(type(row) is dict and set(row)=={'node','phase','line','category'} and row['node'] in selected
             and row['phase'] in ('setup','call','teardown') and type(row['line']) is int
             and 0<=row['line']<=10000 and row['category'] in CATEGORIES,'FAILURE_SCOPE')
    return [{k:r[k] for k in ('node','phase','line','category')} for r in rows]


def receipt(status, groups, completed=0, admitted=False, failures=None, code='NONE'):
    return {'schema':1,'operation':OP,'attempt':1,'source':TARGET,'tree':TREE,'binding':BLOB,'runner':RUNNER_BLOB,
            'scope':'OWNER_LOCAL_WINDOWS_SYNTHETIC','status':status,'admission':admitted,
            'historical_stage_a':[19,19] if admitted else None,'group_counts':SIZES[:completed],
            'verified_backend':sum(SIZES[:completed]),'planned_backend':53,'failure_code':code,
            'failures':failure_rows(failures or [],[n for v in groups.values() for n in v]),
            'linux':'NOT_TESTED','promotion':'HELD','acceptance_credit':0}


def validate_receipt(value, groups):
    need(type(value) is dict and type(value.get('admission')) is bool and type(value.get('group_counts')) is list,'RECEIPT_SHAPE')
    n = len(value['group_counts'])
    status,code = value['status'],value['failure_code']
    need(n<=6 and code in CODES and status in {'PASS','FAILED','PREFLIGHT_REFUSED','EVIDENCE_REFUSED'},'RECEIPT_STATUS')
    need((n==0 or value['admission']) and (status!='PASS' or (n==6 and value['admission'] and code=='NONE' and value['failures']==[]))
         and (status=='PASS' or code!='NONE') and (status!='PREFLIGHT_REFUSED' or (n==0 and not value['admission'] and not value['failures']))
         and (status!='EVIDENCE_REFUSED' or (n==0 and not value['admission'] and not value['failures'] and code=='EVIDENCE_REFUSED')),'RECEIPT_CONSISTENCY')
    expected_failed_group = list(groups.values())[n] if n<6 else []
    need(not value['failures'] or (status=='FAILED' and value['admission']), 'FAILURE_STATUS')
    failure_rows(value['failures'],expected_failed_group)
    clean = receipt(status,groups,n,value['admission'],value['failures'],code)
    need(canonical(value)==canonical(clean),'RECEIPT_FIELDS')
    return clean


def verify_group(stage, idx, selected):
    group = f'group-{idx:02d}'
    c = bounded_json(stage,group+'/collection/status.json')
    e = bounded_json(stage,group+'/execution/status.json')
    nodes = c['collected']
    need(type(nodes) is list and len(nodes)==len(selected) and set(nodes)==set(selected),'COLLECTION_SET')
    for report,mode in ((c,'COLLECTION'),(e,'EXECUTION')):
        expected = {'collected':nodes,'passed':[] if mode=='COLLECTION' else nodes,'failed':[],
                    'skipped':[],'xfailed':[],'exitstatus':0,'mode':mode}
        need(canonical(report)==canonical(expected),'GROUP_RECEIPT')
        sub = bounded_json(stage,group+'/'+mode.lower()+'/status.json.subtests.json')
        need(type(sub) is dict and set(sub)<=set(nodes) and all(type(n) is int and n>0 for n in sub.values()) and (mode!='COLLECTION' or not sub),'SUBTEST_RECEIPT')
        need(bounded_json(stage,group+'/'+mode.lower()+'/failure.json')==[],'GROUP_FAILURE')
    verified = {'collected':nodes,'passed':nodes,'state':'PASS'}
    need(bounded_json(stage,group+'/verified.json')==verified,'VERIFIED_GROUP')
    return verified


def collect(stage, groups, rc, code):
    # Only fixed schemas and selected synthetic identifiers cross the public boundary.
    if not os.path.lexists(stage):
        need(rc not in (None,0),'NO_TERMINAL_EVIDENCE')
        return receipt('PREFLIGHT_REFUSED',groups,code=code)
    try:
        attempt = bounded_json(stage,'attempt.json')
        need(attempt=={'source':TARGET,'tree':TREE,'status':'STARTED','attempt':1,'scope':'owner-local Windows synthetic only'},'ATTEMPT_IDENTITY')
        admitted = os.path.lexists(stage/'admission.json')
        if admitted:
            need(bounded_json(stage,'admission.json')=={'prior_stage_a':[19,19],'fresh_archive_and_inventory':'PASS',
                 'fresh_native_dependency_identity':'PASS','profile':'windows-x64-cp311-source-test',
                 'manifest':'ea4de3f3123bba0f952b76327a3ab8f3d6d8e206','disposition':'a7bf119643b765332410ff7a0474ac051babbf63',
                 'lock':'92303177614bf0fa659c51814298e293c4a9edf9','historical_not_fresh_stage_a':True},'ADMISSION_RECEIPT')
        results,failures = {},[]
        for idx,(selector,selected) in enumerate(groups.items(),1):
            prefix=f'group-{idx:02d}'
            if os.path.lexists(stage/prefix/'verified.json'):
                need(admitted and len(results)==idx-1,'GROUP_ORDER')
                results[selector]=verify_group(stage,idx,selected)
                continue
            for mode in ('collection','execution'):
                name=prefix+'/'+mode+'/failure.json'
                if os.path.lexists(stage/name):
                    failures.extend(failure_rows(bounded_json(stage,name,16384),selected))
            need(not any(os.path.lexists(stage/f'group-{j:02d}') for j in range(idx+1,7)),'GROUP_ORDER')
            break
        if rc in (0,None):
            expected = {'status':'LOCAL_WINDOWS_SYNTHETIC_PASS_NOT_HOSTED_ACCEPTANCE','source':TARGET,'tree':TREE,
                        'binding':BLOB,'backend':[53,53],'historical_stage_a':[19,19],'fresh_admission':'PASS',
                        'results':results,'hosted_linux':'NOT_TESTED','promotion':'HELD','acceptance_credit':0}
            need(admitted and len(results)==6 and not failures and bounded_json(stage,'summary.json')==expected,'TERMINAL_SUMMARY')
            return receipt('PASS',groups,6,True)
        need(not os.path.lexists(stage/'summary.json'),'CONTRADICTORY_SUMMARY')
        return receipt('FAILED' if admitted else 'PREFLIGHT_REFUSED',groups,len(results),admitted,failures,code)
    except (Stop,OSError,ValueError,KeyError,TypeError):
        if rc is None:
            raise Stop('EXECUTION_UNCERTAIN_NO_REPLAY') from None
        return receipt('EVIDENCE_REFUSED',groups,code='EVIDENCE_REFUSED')


class Journal:
    def __init__(self,path):
        for suffix in ('','-journal','-wal','-shm'):
            p=Path(str(path)+suffix)
            if os.path.lexists(p): plain(p)
        self.db=sqlite3.connect(path,timeout=5)
        self.db.execute('PRAGMA synchronous=FULL')
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY, state TEXT NOT NULL, receipt TEXT, comment INTEGER)')
            self.db.execute('INSERT OR IGNORE INTO attempts VALUES (?, ?, NULL, NULL)',(OP,'NEW'))

    def row(self):
        return self.db.execute('SELECT state,receipt,comment FROM attempts WHERE id=?',(OP,)).fetchone()

    def move(self, old, new, body=None, comment=None):
        with self.db:
            n=self.db.execute('UPDATE attempts SET state=?,receipt=COALESCE(?,receipt),comment=COALESCE(?,comment) WHERE id=? AND state=?',
                              (new,body,comment,OP,old)).rowcount
            need(n==1,'JOURNAL_CONFLICT')


def comment_body(value, groups):
    clean=validate_receipt(value,groups)
    return MARK+'\nSynthetic owner-local development receipt (not official acceptance).\n```json\n'+canonical(clean)+'\n```'


class Publisher:
    def __init__(self,api):
        self.api=api
        self.path=f'repos/{REPO}/issues/{ISSUE}'

    def check(self):
        user=self.api('GET','user')
        need(user['id']==OWNER_ID and user['login'].casefold()=='sonkhe-shongwe','GITHUB_OWNER_REQUIRED')
        issue=self.api('GET',self.path)
        need(issue['id']==ISSUE_ID and issue['number']==ISSUE and issue['state']=='open' and ISSUE_MARK in issue['body'] and type(issue['comments']) is int and 0<=issue['comments']<=100,'EVIDENCE_ISSUE_REFUSED')
        return issue['comments']

    def lookup(self,body):
        count=self.check()
        comments=self.api('GET',self.path+'/comments?per_page=100')
        need(type(comments) is list and len(comments)==count,'COMMENT_SET_INCOMPLETE')
        matches=[x for x in comments if type(x.get('body')) is str and x['body'].startswith(MARK)]
        need(len(matches)<=1,'DUPLICATE_RECEIPT_CONFLICT')
        if not matches: return None
        item=matches[0]
        need(item['user']['id']==OWNER_ID and item['body']==body and type(item['id']) is int and item['id']>0,'RECEIPT_CONFLICT')
        return item['id']

    def post(self,body):
        result=self.api('POST',self.path+'/comments',{'body':body})
        need(result['user']['id']==OWNER_ID and result['body']==body and type(result['id']) is int and result['id']>0,'POST_RESPONSE_REFUSED')
        return result['id']


def publish(journal,publisher,groups):
    state,raw,comment=journal.row()
    need(state in ('READY','POSTING','PUBLISHED') and type(raw) is str,'NO_PENDING_RECEIPT')
    body=comment_body(json.loads(raw),groups)
    existing=publisher.lookup(body)
    if existing is not None:
        if state=='PUBLISHED': need(existing==comment,'COMMENT_ID_DRIFT')
        else: journal.move(state,'PUBLISHED',comment=existing)
        return existing
    need(state=='READY','PUBLICATION_UNCERTAIN_NO_REPLAY')
    # Reserve the only POST before sending it. An uncertain response is lookup-only.
    need(publisher.check()<100,'EVIDENCE_ISSUE_FULL')
    journal.move('READY','POSTING')
    posted=publisher.post(body)
    verified=publisher.lookup(body)
    need(verified==posted,'PUBLICATION_UNCERTAIN_NO_REPLAY')
    journal.move('POSTING','PUBLISHED',comment=posted)
    return posted


def git_env():
    # No bridge credential in any Git or test child. Existing Git credential helper is separate.
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('GH_','GITHUB_','PILOTODIN_','GIT_','PYTHON','PYTEST_'))}
    env.update(GIT_TERMINAL_PROMPT='0',GIT_LFS_SKIP_SMUDGE='1')
    return env


def gh_api(gh):
    env=dict(os.environ)
    token=env.pop('PILOTODIN_BRIDGE_TOKEN',None)
    for k in list(env):
        if k.upper() in {'GH_TOKEN','GITHUB_TOKEN','GH_ENTERPRISE_TOKEN','GITHUB_ENTERPRISE_TOKEN','GH_HOST','GH_DEBUG'}: env.pop(k)
    if token: env['GH_TOKEN']=token
    env.update(GH_PROMPT_DISABLED='1',GH_NO_UPDATE_NOTIFIER='1',GH_NO_EXTENSION_UPDATE_NOTIFIER='1',NO_COLOR='1')
    def call(method,path,data=None):
        args=[gh,'api','--hostname','github.com','--method',method,path]
        if data is not None: args+=['--input','-']
        result=subprocess.run(args,input=None if data is None else canonical(data).encode('ascii'),stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,env=env,cwd=ROOT,timeout=60,check=False)
        need(result.returncode==0 and len(result.stdout)<=4*1024**2,'GITHUB_API_REFUSED')
        return json.loads(result.stdout)
    return call


def git_client(git,hooks):
    def call(*args,check=True):
        result=subprocess.run([git,'-c','core.hooksPath='+str(hooks),'-c','core.fsmonitor=false',*args],cwd=ROOT,
                              env=git_env(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=180,check=False)
        if check: need(result.returncode==0,'GIT_COMMAND_REFUSED')
        return result.stdout if check else result.returncode==0
    return call


def verify_checkout(g):
    need(g('branch','--show-current').decode().strip()==BRANCH and not g('status','--porcelain','--untracked-files=all').strip(),'CHECKOUT_DIRTY_OR_WRONG_BRANCH')
    remote=g('remote','get-url','origin').decode().strip().casefold()
    need(remote in {'https://github.com/sonkhe-shongwe/pilotodin','https://github.com/sonkhe-shongwe/pilotodin.git',
                    'git@github.com:sonkhe-shongwe/pilotodin.git','ssh://git@github.com/sonkhe-shongwe/pilotodin.git'},'ORIGIN_REFUSED')
    for path,pin in PINS.items():
        need(plain(ROOT/path).st_size<=262144,'ADAPTER_FILE_BOUND')
        need(blob(g('show','HEAD:'+path))==pin and blob((ROOT/path).read_bytes().replace(b'\r\n',b'\n'))==pin,'ADAPTER_PIN_REFUSED')
    for path in ('tools/dev_bridge.py','dev.py'):
        need(plain(ROOT/path).st_size<=262144 and (ROOT/path).read_bytes().replace(b'\r\n',b'\n')==g('show','HEAD:'+path),'BRIDGE_CHECKOUT_DRIFT')


def sync(g):
    verify_checkout(g)
    g('fetch','--no-tags','--no-recurse-submodules','origin','refs/heads/'+BRANCH)
    head=g('rev-parse','HEAD').decode().strip()
    remote=g('rev-parse','FETCH_HEAD').decode().strip()
    need(g('merge-base','--is-ancestor',head,remote,check=False),'LOCAL_AHEAD_OR_DIVERGED')
    if head!=remote:
        # v1 only fast-forwards the reviewed routing documentation, not newly fetched executable code.
        allowed={'AGENTS.md','CONTINUATION_STATE.json','docs/DEV_BRIDGE_CURRENT.md',
                 'docs/P4_INTELLIGENCE_WORKSTREAM_CURRENT.md','docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md'}
        changed=set(g('diff','--name-only','-z',head,remote).decode().rstrip('\0').split('\0'))
        need(changed<=allowed,'REVIEWED_PULL_REQUIRED')
        g('merge','--ff-only','--no-overwrite-ignore',remote)
    verify_checkout(g)


def ensure_candidate(g,journal):
    state=journal.row()[0]
    present=g('cat-file','-e',TARGET+'^{commit}',check=False)
    if not present:
        need(state=='NEW','CANDIDATE_FETCH_UNCERTAIN_NO_REPLAY')
        journal.move('NEW','FETCHING')
        g('fetch','--no-tags','--no-recurse-submodules','origin',TARGET)
        state='FETCHING'
    need(g('rev-parse',TARGET+'^{tree}').decode().strip()==TREE,'CANDIDATE_TREE')
    if state in ('NEW','FETCHING'): journal.move(state,'FETCHED')


def run_child():
    code=['RUNNER_NONZERO']
    # The runner needs only local Git and Windows paths; its test children use private homes.
    keys={'SYSTEMROOT','WINDIR','SYSTEMDRIVE','COMSPEC','PATHEXT','OS','PROCESSOR_ARCHITECTURE',
          'PROCESSOR_IDENTIFIER','NUMBER_OF_PROCESSORS','PATH','LOCALAPPDATA','APPDATA','TEMP','TMP',
          'USERPROFILE','HOMEDRIVE','HOMEPATH','HOME','PROGRAMFILES','PROGRAMFILES(X86)','PROGRAMDATA'}
    env={k:v for k,v in git_env().items() if k.upper() in keys}
    env.update(GIT_TERMINAL_PROMPT='0',GIT_LFS_SKIP_SMUDGE='1')
    proc=subprocess.Popen([sys.executable,'-I','-B','-u',str(ROOT/RUNNER)],cwd=ROOT,env=env,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    def read():
        for line in iter(lambda:proc.stdout.readline(4096),b''):
            text=line.decode('ascii','ignore').strip()
            match=re.fullmatch(r'P4 LOCAL PASS ([1-6]) /6 (\d+)',text)
            if match and int(match[2])==SIZES[int(match[1])-1]: print(text,flush=True)
            if text=='P4 LOCAL: exact reviewed environment reverified; historical Stage A 19/19, not repeated': print(text,flush=True)
            if text.startswith('P4 LOCAL STOPPED: '):
                value=text.removeprefix('P4 LOCAL STOPPED: ')
                if value in CODES-{'NONE','EVIDENCE_REFUSED'}: code[0]=value
    reader=threading.Thread(target=read,daemon=True)
    reader.start()
    rc=proc.wait(timeout=3600)
    reader.join(timeout=10)
    need(not reader.is_alive(),'EXECUTION_UNCERTAIN_NO_REPLAY')
    return rc,code[0]


def main():
    need(os.name=='nt' and not os.environ.get('GITHUB_ACTIONS') and len(sys.argv)==1,'OWNER_WINDOWS_ONLY')
    import ctypes
    import msvcrt
    # Owner accepts the existing invoking token; never request elevation.
    print('Bridge privileges:', 'Administrator' if ctypes.windll.shell32.IsUserAnAdmin() else 'Standard user', flush=True)
    git,gh=shutil.which('git'),shutil.which('gh')
    need(git and gh,'GIT_AND_AUTHENTICATED_GH_REQUIRED')
    local=Path(os.environ['LOCALAPPDATA'])
    plain(local,True)
    base=local/'PilotODIN-DevBridge'
    base.mkdir(exist_ok=True)
    plain(base,True)
    hooks=base/'empty-hooks'
    hooks.mkdir(exist_ok=True)
    plain(hooks,True)
    need(not any(hooks.iterdir()),'HOOK_DIRECTORY_NOT_EMPTY')
    lock=base/'bridge.lock'
    if os.path.lexists(lock): plain(lock)
    with lock.open('a+b') as guard:
        guard.seek(0,2)
        if guard.tell()==0: guard.write(b'0'); guard.flush()
        guard.seek(0)
        try: msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: raise Stop('BRIDGE_ALREADY_RUNNING') from None
        journal=Journal(base/'journal.sqlite3')
        g=git_client(git,hooks)
        verify_checkout(g)
        raw=g('show','HEAD:'+BINDING)
        groups=binding_groups(json.loads(raw))
        publisher=Publisher(gh_api(gh))
        state=journal.row()[0]
        c5=local/'PilotODIN-C5'
        if os.path.lexists(c5): plain(c5,True)
        stage=c5/'p4-persistent-local-20261201'
        if state in ('NEW','FETCHING','FETCHED'):
            sync(g)
            authority(json.loads(g('show','HEAD:CONTINUATION_STATE.json')))
            need(not os.path.lexists(stage),'PRIOR_ATTEMPT_RECONCILE')
            publisher.check()  # identity/read readiness; write permission confirmed only on real POST
            ensure_candidate(g,journal)
            journal.move('FETCHED','RUNNING')
            print('P4 local validation started; please keep this window open.',flush=True)
            rc,code=run_child()
            result=collect(stage,groups,rc,code)
            journal.move('RUNNING','READY',canonical(validate_receipt(result,groups)))
        elif state=='RUNNING':
            # A previous parent may have stopped while a child was active. Recover only a complete pass.
            result=collect(stage,groups,None,'NONE')
            journal.move('RUNNING','READY',canonical(validate_receipt(result,groups)))
        else:
            need(state in ('READY','POSTING','PUBLISHED'),'JOURNAL_STATE_REFUSED')
        result=json.loads(journal.row()[1])
        ident=publish(journal,publisher,groups)
        print('P4 LOCAL:',result['status'],str(result['verified_backend'])+'/53 verified; no official acceptance credit.',flush=True)
        print(f'Receipt: https://github.com/{REPO}/issues/{ISSUE}#issuecomment-{ident}',flush=True)
        return 0 if result['status']=='PASS' else 1


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (Stop,OSError,ValueError,KeyError,TypeError,sqlite3.Error,subprocess.SubprocessError,KeyboardInterrupt) as exc:
        # Never print untrusted exception text, environment, command lines or paths.
        print('BRIDGE STOPPED:',str(exc) if type(exc) is Stop else type(exc).__name__,file=sys.stderr,flush=True)
        raise SystemExit(1)
