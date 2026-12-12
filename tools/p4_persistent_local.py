"""One owner-invoked Windows synthetic validation; never hosted or release evidence."""
from __future__ import annotations
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TARGET = 'c3878a1de50d985345991e05ff0c4bd289506de1'
TREE = '65e529e6cb63b18afd31593574a170c7c9ce339c'
BINDING = 'docs/P4_PERSISTENT_CORRECTIVE_BINDING_2026-12-01.json'
BINDING_BLOB = '59cca2148167d6a9b5f2cb1e20a574252d2ef8c5'
LOCK = 'backend/locks/windows-x64-cp311-source-test.txt'
LOCK_BLOB = '92303177614bf0fa659c51814298e293c4a9edf9'
BRANCH = 'feature/live-dev-workspace-20261023'


def need(ok, code):
    if not ok:
        raise RuntimeError(code)


def write(path, value):
    with path.open('x', encoding='ascii') as stream:
        json.dump(value, stream, ensure_ascii=True, indent=2)
        stream.write('\n')


def validate_binding(binding):
    need(binding['source'] == TARGET and binding['tree'] == TREE, 'SOURCE_BINDING')
    groups = binding['exact_test_nodes']
    need([len(v) for v in groups.values()] == [6, 9, 21, 5, 8, 4], 'SELECTOR_COUNTS')
    nodes = [n for values in groups.values() for n in values]
    need(len(set(nodes)) == 53 and all(n.startswith(p+'::') for p, v in groups.items() for n in v), 'SELECTOR_SCOPE')
    return groups


def read_receipt(path, selected):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 16384, 'FAILURE_WITNESS')
    rows = json.loads(path.read_bytes())
    allowed = {'AssertionError','Failed','OperationalError','IntegrityError','KeyError','TypeError','ValueError','RuntimeError','AttributeError','TimeoutError','OSError','OTHER'}
    need(isinstance(rows,list) and len(rows)<=32, 'FAILURE_WITNESS_COUNT')
    for row in rows:
        need(type(row) is dict and set(row)=={'node','phase','line','category'} and row['node'] in selected
             and row['phase'] in ('setup','call','teardown') and type(row['line']) is int
             and 0<=row['line']<=10000 and row['category'] in allowed, 'FAILURE_WITNESS_SCOPE')
    return rows


def main():
    need(os.name=='nt' and not os.environ.get('GITHUB_ACTIONS'), 'OWNER_WINDOWS_ONLY')
    need(len(sys.argv)==1, 'NO_ARGUMENTS')
    git = shutil.which('git')
    need(git, 'GIT_REQUIRED')
    def g(*args, cwd=ROOT):
        return subprocess.check_output([git,*map(str,args)], cwd=cwd, stderr=subprocess.DEVNULL, timeout=60)
    def clean(path):
        return not g('status','--porcelain','--untracked-files=all',cwd=path).strip()
    need(g('branch','--show-current').decode().strip()==BRANCH and clean(ROOT), 'LIVE_CHECKOUT_NOT_CLEAN')
    need(g('rev-parse','HEAD:'+BINDING).decode().strip()==BINDING_BLOB, 'BINDING_BLOB')
    binding = json.loads(g('show','HEAD:'+BINDING))
    groups = validate_binding(binding)
    need(g('rev-parse',TARGET+'^{tree}').decode().strip()==TREE, 'FETCH_EXACT_CANDIDATE_FIRST')
    for path, blob in {**binding['source_pins'],LOCK:LOCK_BLOB}.items():
        need(g('rev-parse',TARGET+':'+path).decode().strip()==blob, 'TARGET_PIN')
    # Existing reviewed helpers, not the hosted activation driver.
    spec = importlib.util.spec_from_file_location('local_stage_b', ROOT/'tools'/'c5_local_stage_b.py')
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    a = b.a
    root = Path(os.environ['LOCALAPPDATA'])/'PilotODIN-C5'
    need(root.resolve()==root and stat.S_ISDIR(a.plain(root).st_mode), 'C5_ROOT')
    prior = root/'stage-a-r3'
    old = root/'stage-b-python'
    python = root/'venv'/'Scripts'/'python.exe'
    for folder in (prior,old,prior/'source',old/'source',prior/'wheelhouse',old/'wheelhouse',prior/'collection',prior/'execution',root/'venv',python.parent):
        need(stat.S_ISDIR(a.plain(folder).st_mode), 'C5_PRIOR_DIRECTORY')
    need(stat.S_ISREG(a.plain(python).st_mode), 'C5_INTERPRETER')
    for source in (prior/'source',old/'source'):
        need(g('rev-parse','HEAD',cwd=source).decode().strip()==a.SOURCE and clean(source), 'PRIOR_SOURCE_DRIFT')
    raw = g('show',a.SOURCE+':qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json')
    dr = g('show',a.DECISION_SOURCE+':qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json')
    need(a.digest(raw)==a.MANIFEST and a.digest(dr)==a.DECISION, 'DEPENDENCY_REVIEW_PIN')
    plan, decision = json.loads(raw), json.loads(dr)
    profile, = [p for p in plan['profiles'] if p['id']==a.PROFILE]
    reviewed = decision['profiles'][a.PROFILE]
    sys.path.insert(0,str(prior/'source'))
    from qa.c5_managed_dev import profile_operations as ops, python_stage as p, validation_coordinator as co, validation_witnesses as w
    smoke = a.local_stage_a_rows(plan,profile)
    full = profile['wheels']
    pip = profile['pip']
    ops.require_stage_use(reviewed,[pip,*full])
    need(b.read_json(prior/'summary.json',w)==b.EXPECTED_A,'PRIOR_ADMISSION')
    selector = plan['stage_a']['test_file']
    expected = [selector+'::'+n for n in plan['stage_a']['expected_node_ids']]
    need(len(expected)==19,'ADMISSION_COUNT')
    co.receipt_pair(b.read_json(prior/'collection'/'receipt.json',w),b.read_json(prior/'execution'/'receipt.json',w),selector,expected)
    stage = root/'p4-persistent-local-20261201'
    need(not os.path.lexists(stage),'ATTEMPT_EXISTS_PRESERVE_AND_REPORT')
    stage.mkdir()
    write(stage/'attempt.json',{'source':TARGET,'tree':TREE,'status':'STARTED','attempt':1,'scope':'owner-local Windows synthetic only'})
    source = stage/'source'
    hooks = stage/'empty-hooks'
    hooks.mkdir()
    env_git = dict(os.environ,GIT_LFS_SKIP_SMUDGE='1',GIT_TERMINAL_PROMPT='0')
    subprocess.run([git,'-c','core.hooksPath='+str(hooks),'-c','core.autocrlf=false','worktree','add','--detach',str(source),TARGET],cwd=ROOT,env=env_git,check=True,timeout=180,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    need(g('rev-parse','HEAD',cwd=source).decode().strip()==TARGET and clean(source),'TARGET_CHECKOUT')
    env = b.clean_environment(stage,python,Path(os.environ['SystemRoot']))
    version = a.run((python,'-I','-B','-c','import sys,platform; print(sys.version_info[:3],platform.machine(),sys.prefix)'),stage,env,capture=True).decode().strip()
    need(version=='(3, 11, 9) AMD64 '+str(root/'venv'),'INTERPRETER_IDENTITY')
    house = old/'wheelhouse'
    need({x.name for x in house.iterdir()}=={r['filename'] for r in full},'WHEELHOUSE_SET')
    need({x.name for x in (prior/'wheelhouse').iterdir()}=={r['filename'] for r in [pip,*smoke]},'SMOKE_WHEELHOUSE_SET')
    b.verify_wheel(prior/'wheelhouse'/pip['filename'],pip,reviewed['archives'][pip['filename']],ops,p)
    for row in full:
        b.verify_wheel(house/row['filename'],row,reviewed['archives'][row['filename']],ops,p)
    need(p.check_lock((source/LOCK).read_bytes(),profile)==p.check_lock((old/'full-lock.txt').read_bytes(),profile),'LOCK_EQUIVALENCE')
    p.validate_resolution(b.read_json(old/'pip-report.json',w),full,house)
    pip_meta=reviewed['archives'][pip['filename']]['wheel_expectation']['metadata_sha256']
    b.inventory(python,full,stage,env,pip_meta,p)
    a.run((python,'-I','-B','-m','pip','check'),stage,env,60,True)
    need(b.native_check(python,profile,source,stage,env)==b.EXPECTED_A['native_sha256'],'PDFIUM_IDENTITY')
    need(a.run((python,'-I','-B','-c',b.REPORTLAB_PROBE,source,root,'d60e6262cb1e3d19cbea70e250ade9c5ee1bc0ab'),stage,env,30,True).decode('ascii').strip()=='REPORTLAB_512_STATIC_CONTEXT_OK','REPORTLAB_CONTEXT')
    write(stage/'admission.json',{'prior_stage_a':[19,19],'fresh_archive_and_inventory':'PASS','fresh_native_dependency_identity':'PASS','profile':a.PROFILE,'manifest':a.MANIFEST,'disposition':a.DECISION,'lock':LOCK_BLOB,'historical_not_fresh_stage_a':True})
    print('P4 LOCAL: exact reviewed environment reverified; historical Stage A 19/19, not repeated',flush=True)
    # Use the previously adopted local pytest subtest receipt adapter, no test edits.
    plugins=stage/'receipt-plugin'
    plugins.mkdir()
    (plugins/'c5_local_receipt.py').write_text(b.LOCAL_RECEIPT_PLUGIN,encoding='utf-8')
    results={}
    for idx,(selector,selected) in enumerate(groups.items(),1):
        group=stage/f'group-{idx:02d}'
        group.mkdir()
        reports=[]
        for mode in ('COLLECTION','EXECUTION'):
            work=group/mode.lower()
            work.mkdir()
            home=work/'home'
            home.mkdir()
            status=work/'status.json'
            failure=work/'failure.json'
            child=dict(env,PYTHONPATH=os.pathsep.join((str(source),str(plugins))),PILOTODIN_HOME=str(home),TEMP=str(work),TMP=str(work),TMPDIR=str(work),C5_PDFIUM_TEST_STATUS=str(status),P4_PERSISTENT_FAILURE_WITNESS=str(failure))
            args=[str(python),'-B','-m','pytest','-p','no:cacheprovider','-p','c5_local_receipt','-p','qa.c5_managed_dev.persistent_failure_witness','--strict-markers','-q']
            if mode=='COLLECTION': args.append('--collect-only')
            outcome=subprocess.run(args+selected,cwd=source,env=child,timeout=180 if mode=='COLLECTION' else 300,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            rows=read_receipt(failure,selected)
            if outcome.returncode or rows:
                print('P4 LOCAL FAILURE',json.dumps(rows,ensure_ascii=True),flush=True)
                raise RuntimeError('SELECTED_TEST_REFUSED')
            reports.append(b.read_json(status,w))
            subtests=b.read_json(Path(str(status)+'.subtests.json'),w)
            need(type(subtests) is dict and set(subtests)<=set(selected) and all(type(n) is int and n>0 for n in subtests.values()) and (mode!='COLLECTION' or not subtests),'SUBTEST_RECEIPT')
        results[selector]=co.receipt_pair(*reports,selector,expected=selected)
        write(group/'verified.json',results[selector])
        print('P4 LOCAL PASS',idx,'/6',len(selected),flush=True)
    need(sum(len(r['passed']) for r in results.values())==53,'REGRESSION_TOTAL')
    write(stage/'summary.json',{'status':'LOCAL_WINDOWS_SYNTHETIC_PASS_NOT_HOSTED_ACCEPTANCE','source':TARGET,'tree':TREE,'binding':BINDING_BLOB,'backend':[53,53],'historical_stage_a':[19,19],'fresh_admission':'PASS','results':results,'hosted_linux':'NOT_TESTED','promotion':'HELD','acceptance_credit':0})
    print('P4 LOCAL COMPLETE: 53/53; preserve receipts. No hosted or official acceptance credit.',flush=True)


if __name__=='__main__':
    try:
        main()
    except (OSError,RuntimeError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        # Only emit fixed codes from our own guards; no raw subprocess output or paths.
        code=str(exc) if type(exc) is RuntimeError and str(exc).isascii() and str(exc).replace('_','').isalnum() else type(exc).__name__
        print('P4 LOCAL STOPPED:',code,file=sys.stderr,flush=True)
        raise SystemExit(1)
