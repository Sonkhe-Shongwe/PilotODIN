"""One-use, read-only A07 recovery. No product startup or database writes."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
from contextlib import closing

OP = 'NI-A-A07-READONLY-RECOVERY-20261207'
PRODUCT = '500c197559dd8caceb278ac6250e085ba55c2113'
BRANCH = 'feature/live-dev-workspace-20261023'
SCRIPT = 'tools/ni_a_a07_recovery.py'
BOUNDARY = 'backend/workspace_boundary.py'
BOUNDARY_PIN = '8a2eacbf262fb2346e96c66b68e80dd035221870'
FIXTURE = '884585433399fbaf7f2ffb44d0a4bd28ebd38a8c0ba00ce142daf190f41cfcab'
FILENAME = 'PilotODIN_A07_logistics_d420bf6c.csv'
REPORT = '9e1a35bad57c40d39481fdc97981235c'
CONTENT = '2df26020b7e6137c67827f7a42cb996b3194a7f1d13f2050fff10ca964f7afbc'
INV = '27f3691e65084ad2867583b317ced942'
RUN = '75f40ca88bb848b0bc8e2e2ae672a5d7'
IDS = ['5b6899a631824622a320422ca002595b','38379fd243ae4cde91343ffa8b798cbc','60ea08ad249b48f2a0e34150bb3d0a37','8cba858ea6bd4393bed6a44dbb5153ec']
HASHES = ['9c604b942ab94fdf26f2322ab4fe47abc098de5f8245706eeaa050e38e083c74','27f07ff283ba11e5f66ecb16502ea9fc5cbd5ce34588c9448ddadccfe45c24cb','f2e8ffa50164e2f7f526a0b91259d8122ed3603d8399c4ef8e53cc64e04589f8','6f7fd9ad4df1e221853403e9598b2e05998438ba3b6ecba20a92469a7c789cd5']
OBJECTIVE = 'Deterministic: Investigate the percentage of "DeliveryStatus" = "Delivered" using both all and labelled rows'
ID = re.compile(r'[0-9a-f]{32}')
STATES = {'intent','staged','publishing','committed','interrupted','blocked'}
REASONS = {None,'validation_failed','interrupted_before_commit','collision','unsafe_identity','reference_conflict','integrity_mismatch','storage_unavailable','unknown_commit'}
# Broad screenshot-derived UTC window, not the original before/after delta.
WINDOW = ('2026-12-07T09:55:00+00:00','2026-12-07T10:20:00+00:00')


def need(ok, reason):
    if not ok: raise ValueError(reason)


def sha(raw): return hashlib.sha256(raw).hexdigest()


def blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def canonical(value): return json.dumps(value,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')


def query(con, sql, args=(), cap=16):
    rows=con.execute(sql,args).fetchmany(cap+1)
    need(len(rows)<=cap,'QUERY_ROW_BOUND')
    return [dict(r) for r in rows]


def one(con, sql, args=()):
    rows=query(con,sql,args,1)
    need(len(rows)==1,'EXPECTED_SINGLE_RECORD')
    return rows[0]


def ledger(con,pid):
    # Aggregate classifications only; no unrelated project IDs or paths emitted.
    rows=query(con,"""SELECT CASE WHEN subject_id=? THEN 'target' WHEN EXISTS(SELECT 1 FROM projects p WHERE p.id=a.subject_id) THEN 'other_project' ELSE 'no_project' END AS association,
        CASE WHEN sha256=? THEN 'fixture' ELSE 'other_digest' END AS digest_class,state,reason_code,
        CASE WHEN created_at BETWEEN ? AND ? THEN 'observed_window' ELSE 'outside_window' END AS time_class,COUNT(*) AS count
        FROM artifact_publications_v1 a WHERE subject_id=? OR sha256=? OR created_at BETWEEN ? AND ?
        GROUP BY 1,2,3,4,5 ORDER BY 1,2,3,4,5""",(pid,FIXTURE,*WINDOW,pid,FIXTURE,*WINDOW),128)
    need(all(r['state'] in STATES and r['reason_code'] in REASONS and type(r['count']) is int and 0<r['count']<=100000 for r in rows),'LEDGER_CLASSIFICATION')
    target=query(con,'SELECT operation_id,kind,subject_id,schema_version,suffix,expected_bytes,sha256,state,reason_code FROM artifact_publications_v1 WHERE subject_id=?',(pid,),8)
    return rows,target


def inspect(con,home,file_hash,out):
    project=one(con,'SELECT id,filename,file_ext,dataset_path FROM projects WHERE filename=?',(FILENAME,))
    pid=project['id'];need(isinstance(pid,str) and ID.fullmatch(pid) and project['file_ext']=='.csv','TARGET_IDENTITY')
    out['target_project_id']=pid
    groups,target=ledger(con,pid);out['ledger_groups']=groups;out['target_publication_count']=len(target)
    path=Path(project['dataset_path'])
    need(path.is_absolute() and path.parent==home/'datasets' and re.fullmatch(r'[0-9a-f]{32}\.csv',path.name),'DATASET_PATH')
    size,digest=file_hash(path,40*1024**2)
    out['imported_file_matches_fixture']=digest==FIXTURE
    out['target_committed_publication_matches']=len(target)==1 and target[0]['kind']=='dataset' and target[0]['schema_version']==1 and target[0]['suffix']=='.csv' and target[0]['state']=='committed' and target[0]['reason_code'] is None and target[0]['sha256']==digest==FIXTURE and target[0]['expected_bytes']==size and target[0]['operation_id']+'.csv'==path.name
    q=one(con,'SELECT original_sha256,current_version FROM quality_state WHERE project_id=?',(pid,))
    v=query(con,'SELECT version,event,operations_json FROM quality_versions WHERE project_id=? ORDER BY version',(pid,),8)
    lc=query(con,'SELECT revision,archived_at FROM project_lifecycle WHERE project_id=?',(pid,),2)
    out['version_zero_matches']=q=={'original_sha256':FIXTURE,'current_version':0} and v==[{'version':0,'event':'original','operations_json':'[]'}] and (not lc or lc==[{'revision':0,'archived_at':None}])
    inv=query(con,'SELECT id,objective,dataset_version FROM investigations_v1 WHERE project_id=?',(pid,),8)
    runs=query(con,'SELECT id,investigation_id,dataset_version,status,stop_reason FROM odin_runs WHERE project_id=?',(pid,),8)
    out['objective_matches']=len(inv)==1 and inv[0]['id']==INV and inv[0]['dataset_version']==0 and inv[0]['objective'] in (OBJECTIVE,OBJECTIVE+'.')
    out['run_matches']=runs==[{'id':RUN,'investigation_id':INV,'dataset_version':0,'status':'ready_for_review','stop_reason':'OBJECTIVE_COVERAGE_VERIFIED'}]
    steps=query(con,'SELECT ordinal,status,evidence_id, id FROM odin_run_steps WHERE run_id=? ORDER BY ordinal',(RUN,),8)
    out['step_order_matches']=steps==[{'ordinal':i,'status':'completed','evidence_id':e,'id':RUN+':'+str(i)} for i,e in enumerate(IDS)]
    ev=query(con,'SELECT id,operation,status,dataset_version,execution_key,result FROM evidence_v1 WHERE investigation_id=?',(INV,),8)
    byid={e['id']:e for e in ev};matched=[]
    for i,(ident,dig) in enumerate(zip(IDS,HASHES)):
        e=byid.get(ident)
        if not e: matched.append(False);continue
        data=json.loads(e['result']);actual=data.pop('evidence_id',None)
        matched.append(e['operation']=='verified_analysis' and e['status']=='completed' and e['dataset_version']==0 and e['execution_key']==RUN+':'+str(i) and actual==dig==sha(canonical(data)))
    out['evidence_receipt_hashes_match']=len(ev)==4 and all(matched)
    reports=query(con,'SELECT id FROM reports_v1 WHERE project_id=?',(pid,),8)
    revs=query(con,'SELECT number,title,snapshot_json,content_sha256 FROM report_revisions_v1 WHERE report_id=? ORDER BY number',(REPORT,),8)
    out['report_revision_matches']=False
    if reports==[{'id':REPORT}] and len(revs)==1:
        r=revs[0];snap=json.loads(r['snapshot_json']);art=snap.get('evidence',[])
        out['report_revision_matches']=r['number']==1 and r['title']=='Verified NI-A A07 Local Only' and r['content_sha256']==CONTENT==sha(r['snapshot_json'].encode('utf-8')) and snap.get('project_id')==pid and snap.get('dataset_versions')==[0] and [e.get('id') for e in art]==IDS and [e.get('source_receipt_sha256') for e in art]==HASHES
    out['target_checks_pass']=all(out[k] for k in ('imported_file_matches_fixture','target_committed_publication_matches','version_zero_matches','objective_matches','run_matches','step_order_matches','evidence_receipt_hashes_match','report_revision_matches'))


def main(head):
    root=Path.cwd().resolve(strict=True)
    need(os.name=='nt' and sys.version_info[:2]==(3,11),'WINDOWS_CP311_REQUIRED')
    need(Path(sys.prefix).resolve()==(Path(os.environ['LOCALAPPDATA'])/'PilotODIN-C5'/'venv').resolve(),'RETAINED_INTERPRETER_MISMATCH')
    def git(*args): return subprocess.run(['git',*args],capture_output=True,check=True,timeout=90).stdout
    def text(*args): return git(*args).decode().strip()
    need(Path(text('rev-parse','--show-toplevel')).resolve()==root and text('branch','--show-current')==BRANCH,'WRONG_REPO_BRANCH')
    need(text('remote','get-url','origin').lower().removesuffix('.git') in ('https://github.com/sonkhe-shongwe/pilotodin','git@github.com:sonkhe-shongwe/pilotodin','ssh://git@github.com/sonkhe-shongwe/pilotodin'),'WRONG_ORIGIN')
    need(not git('status','--porcelain','--untracked-files=normal'),'LOCAL_WORK_PRESENT_PRESERVE')
    need(text('ls-remote','--exit-code','origin','refs/heads/'+BRANCH).split()==[head,'refs/heads/'+BRANCH],'REMOTE_HEAD_CHANGED')
    state=json.loads(git('show',head+':CONTINUATION_STATE.json'));op=state['operation'];token=op['run_id']
    need(ID.fullmatch(token) and op['id']==OP and op['state']=='ISSUED' and op['source_sha']==state['product']['sha']==PRODUCT and sum(a['id']==OP and a['state']=='ISSUED' and a['run_id']==token and a['source_sha']==PRODUCT for a in state['authority']['restricted_active'])==1,'RECOVERY_AUTHORITY')
    need(text('rev-parse',head+':'+SCRIPT)==op['helper']['blob_sha'],'HELPER_PIN')
    git('merge-base','--is-ancestor','HEAD',head)
    git('merge-base','--is-ancestor',PRODUCT,'HEAD')
    git('diff','--quiet',PRODUCT,'HEAD','--','backend','frontend','desktop','tests')
    raw=git('show',PRODUCT+':'+BOUNDARY);need(blob(raw)==BOUNDARY_PIN,'BOUNDARY_PIN')
    # Use only the exact retained stdlib boundary code, not storage or startup imports.
    b={'__name__':'_a07_boundary','__file__':BOUNDARY};exec(compile(raw,BOUNDARY,'exec'),b)
    existing=b['existing_fixture_file'];pin=b['pinned_existing_directory'];lease=b['existing_maintenance_workspace']
    build=root/'build';base=build/'owner-witness';stage=base/(OP+'-'+token)
    with pin(str(root)) as vr:
        vr();build.mkdir(exist_ok=True)
        with pin(str(build)) as vb:
            vb();base.mkdir(exist_ok=True)
            with pin(str(base)) as vp:
                need(git('check-ignore','--',str(stage/'receipt.json')).strip(),'STAGE_NOT_IGNORED')
                vp();stage.mkdir();vp()
    out={'operation':OP,'head':head,'product':PRODUCT,'run_id':token,'status':'STOP','acceptance_credit':0,'original_delta_reconstructed':False,'window_utc':list(WINDOW)}
    with pin(str(stage)) as vs:
        try:
            home=root/'.pilotodin-dev-data';db=home/'pilotodin.sqlite3'
            def no_sidecars():
                need(not any(os.path.lexists(str(db)+s) for s in ('-wal','-shm','-journal')),'DATABASE_SIDECAR_PRESENT')
            def hash_file(p,limit):
                st=existing(p);need(st.st_size<=limit,'FILE_BOUND');h=hashlib.sha256();n=0
                with p.open('rb') as f:
                    need(os.path.samestat(st,os.fstat(f.fileno())),'FILE_IDENTITY')
                    while True:
                        need(time.monotonic()<deadline,'DEADLINE');chunk=f.read(1024**2)
                        if not chunk:break
                        n+=len(chunk);need(n<=st.st_size,'FILE_GROWTH');h.update(chunk)
                    end=os.fstat(f.fileno())
                now=existing(p);need(n==st.st_size and os.path.samestat(st,end) and os.path.samestat(st,now) and st.st_mtime_ns==end.st_mtime_ns==now.st_mtime_ns and st.st_size==end.st_size==now.st_size,'FILE_CHANGED')
                return n,h.hexdigest()
            deadline=time.monotonic()+90
            need(existing(home/b['LOCK_NAME']).st_size==0,'EXISTING_LOCK_REQUIRED')
            with lease(str(home)) as (owned,verify):
                need(owned==home,'WORKSPACE_IDENTITY');verify();no_sidecars()
                before=hash_file(db,128*1024**2)
                with closing(sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=3)) as con:
                    con.row_factory=sqlite3.Row
                    con.execute('PRAGMA query_only=ON');con.execute('PRAGMA trusted_schema=OFF');con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,8*1024**2)
                    con.set_progress_handler(lambda:int(time.monotonic()>=deadline),10000)
                    con.set_authorizer(lambda action,*args: sqlite3.SQLITE_OK if action in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,sqlite3.SQLITE_FUNCTION) else sqlite3.SQLITE_DENY)
                    inspect(con,home,hash_file,out)
                verify();no_sidecars();out['database_bytes_unchanged_during_recovery']=before==hash_file(db,128*1024**2);need(out['database_bytes_unchanged_during_recovery'],'DATABASE_CHANGED')
            out['status']='RECOVERY_OBSERVATIONS_COMPLETE'
        except BaseException as e:
            out['reason']=str(e) if isinstance(e,ValueError) and re.fullmatch(r'[A-Z0-9_]+',str(e)) else type(e).__name__
        finally:
            vs()
            with (stage/'receipt.json').open('x',encoding='utf-8') as f: json.dump(out,f,indent=2)
            print(json.dumps(out,indent=2));print('Receipt:',stage/'receipt.json')
    return 0 if out['status']=='RECOVERY_OBSERVATIONS_COMPLETE' else 1


if __name__=='__main__':
    try: code=main(sys.argv[1])
    except BaseException as e:
        print(json.dumps({'operation':OP,'status':'STOP_OR_RECEIPT_UNAVAILABLE','reason':str(e) if isinstance(e,ValueError) and re.fullmatch(r'[A-Z0-9_]+',str(e)) else type(e).__name__,'acceptance_credit':0}));code=1
    raise SystemExit(code)
