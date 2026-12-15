"""Frozen generated-data expectations for adaptive owned HTTP and report consumers."""
import json
import threading
from pathlib import Path
import pandas as pd
import pytest
from backend import autonomy, storage, quality, persistent_analysis as pa, autonomous_analysis as aa
from backend.resource_admission import Operation
from tests.test_c1_product_integration import product, product_composition
from tests.test_p4_persistent_owned_http import (forbid_inference, report_ready_product, create, start, join, state, artifacts, route, MISSING)

ADAPTIVE=MISSING.replace('Deterministic: ','Adaptive: ',1)
RATE='Adaptive: Investigate the rate of "Outcome" = "Yes" by "Region" using labelled rows'
RAW=b'Region,Outcome,Revenue\nEast,Yes,20\nEast,No,30\nWest,Yes,40\nWest,,50\n,Yes,60\n'
VERSION='verified-analysis.v4-adaptive'

def generated(client,objective=RATE):
    r=client.post('/api/projects',files={'file':('synthetic.csv',RAW,'text/csv')})
    assert r.status_code==201,r.text
    pid=r.json()['id']
    r=client.post(f'/api/projects/{pid}/investigations',json={'objective':objective})
    assert r.status_code==201,r.text
    return pid,r.json()['id']

def preview(client,pid,eid):
    return client.get(f'/api/projects/{pid}/report-evidence/{eid}/preview')

def test_grouped_rate_report_and_original(report_ready_product,monkeypatch):
    client,c,owner,_=report_ready_product
    pid,inv=generated(client)
    path=Path(storage.get_project(pid)['dataset_path']); raw=path.read_bytes()
    execute=pa.plan_execute
    calls=[]
    def checked(*args):
        assert c.status()['operation']=='data'
        calls.append(args[2].operation)
        return execute(*args)
    monkeypatch.setattr(pa,'plan_execute',checked)
    start(client,inv);join(owner)
    run=state(client,inv);ev=artifacts(client,inv)
    assert run['status']=='ready_for_review' and calls==['overview','rate','grouped_rate']
    assert len(ev)==3 and all(x['tool_version']==VERSION for x in ev)
    assert {x['id'] for x in ev}=={x['evidence_id'] for x in run['steps']}
    grouped=next(x for x in ev if x['params']['operation']=='grouped_rate')
    f=grouped['result']['facts']
    assert [(x['group'],x['matching_rows'],x['denominator'],x['positives'],x['percent']) for x in f['groups']]==[('East',2,2,1,50.0),('West',2,1,1,100.0)]
    assert f['blank_group']['denominator']==1 and f['blank_group']['positives']==1
    assert not c.status()['active'] and path.read_bytes()==raw and quality.current_version(pid)==0
    # Report projection is data-free: no reload or analytical execution.
    def forbidden(*a,**k): pytest.fail('Unexpected report calculation/data reload')
    monkeypatch.setattr(pa,'plan_execute',forbidden)
    monkeypatch.setattr(quality,'current_data',forbidden)
    good=grouped['id']
    assert preview(client,pid,good).status_code==200
    r=client.post(f'/api/projects/{pid}/reports',json={'title':'Generated adaptive','narrative':'','evidence_ids':[good]})
    assert r.status_code==201,r.text
    frozen=r.json()
    assert frozen['evidence'][0]['result']['data'][0]['Percentage (%)']==50
    first=run['steps'][0]['evidence_id']
    with storage.connect() as con:
        original=con.execute('SELECT result FROM evidence_v1 WHERE id=?',(first,)).fetchone()[0]
        con.execute('UPDATE evidence_v1 SET result=? WHERE id=?',('{}',first))
    try:
        assert preview(client,pid,good).status_code==403
        assert client.post(f'/api/projects/{pid}/reports',json={'title':'Refused','narrative':'','evidence_ids':[good]}).status_code==403
        reread=client.get(f"/api/reports/{frozen['id']}").json()
        assert reread['content_sha256']==frozen['content_sha256'] and reread['evidence']==frozen['evidence']
    finally:
        with storage.connect() as con: con.execute('UPDATE evidence_v1 SET result=? WHERE id=?',(original,first))

@pytest.mark.parametrize('damage',['proposal','version','foreign'])
def test_adaptive_report_refuses_journal_drift(report_ready_product,damage):
    client,c,owner,_=report_ready_product
    pid,inv=generated(client);start(client,inv);join(owner)
    run=state(client,inv);good=run['steps'][-1]['evidence_id'];first=run['steps'][0]
    assert preview(client,pid,good).status_code==200
    with storage.connect() as con:
        if damage=='proposal':
            p=first['proposal'];p['adaptive']['revision']=1
            con.execute('UPDATE odin_run_steps SET proposal=? WHERE id=?',(json.dumps(p),first['id']))
        elif damage=='version':
            con.execute('UPDATE evidence_v1 SET tool_version=? WHERE id=?',('verified-analysis.v3-adaptive',first['evidence_id']))
    if damage=='foreign':
        # Create a second independent completed investigation; substitute its evidence id.
        _,other=generated(client);start(client,other);join(owner)
        foreign=state(client,other)['steps'][0]['evidence_id']
        with storage.connect() as con:
            con.execute('UPDATE odin_run_steps SET evidence_id=? WHERE id=?',(foreign,first['id']))
    assert preview(client,pid,good).status_code==403

def test_advisory_not_report_clearance(report_ready_product):
    client,c,owner,_=report_ready_product
    pid,inv=generated(client,'Adaptive: Review prediction timing for "Outcome"')
    start(client,inv);join(owner)
    assert state(client,inv)['status']=='ready_for_review'
    ev=next(x for x in artifacts(client,inv) if x['params']['operation']=='prediction_timing_review')
    assert ev['result']['facts']['safe_to_train_automatically'] is False
    assert ev['result']['facts']['status']=='context_missing'
    assert preview(client,pid,ev['id']).status_code==403

def test_adaptive_deferral_and_resume(product,monkeypatch):
    client,c,owner,_=product
    _,inv=create(client,ADAPTIVE)
    real=owner.stages.data;leases=[]
    def stage(callback,*args,**kw):
        result=real(callback,*args,**kw)
        if callback is pa.advance and result and not leases:
            lease=c.try_acquire(Operation.TRAINING).lease
            assert lease and c.start(lease);leases.append(lease)
        return result
    monkeypatch.setattr(owner.stages,'data',stage)
    ident=start(client,inv)
    try:
        join(owner); run=state(client,inv)
        assert run['status']=='interrupted' and run['id']==ident
        assert [s['status'] for s in run['steps']]==['completed','proposed']
    finally:
        for lease in leases: assert c.release(lease)
    first=artifacts(client,inv)[0]
    assert client.post(route(inv,'resume'),json={}).status_code==202
    join(owner);run=state(client,inv);ev=artifacts(client,inv)
    assert run['status']=='ready_for_review' and run['id']==ident
    assert len(ev)==3 and first in ev and len({e['execution_key'] for e in ev})==3
    assert not c.status()['active']

@pytest.mark.parametrize('event',['cancel','stale'])
def test_adaptive_discard_before_publication(product,monkeypatch,event):
    client,c,owner,_=product
    pid,inv=create(client,ADAPTIVE);entered=threading.Event();released=threading.Event()
    real=pa.plan_execute
    def calculate(*args):
        result=real(*args)
        if event=='stale': assert quality.restore(pid,0,0)['version']==1
        else:
            entered.set(); assert released.wait(10)
        return result
    monkeypatch.setattr(pa,'plan_execute',calculate);start(client,inv)
    try:
        if event=='cancel':
            assert entered.wait(5)
            assert client.post(route(inv,'cancel'),json={}).status_code==200
    finally:
        released.set();join(owner)
    assert state(client,inv)['status']==('cancelled' if event=='cancel' else 'stale')
    assert artifacts(client,inv)==[] and not c.status()['active']

def test_database_failure_rolls_back_and_blocks_lane(product):
    client,c,owner,_=product
    _,inv=create(client,ADAPTIVE)
    with storage.connect() as con:
        con.execute("CREATE TRIGGER reject_adaptive_step BEFORE UPDATE ON odin_run_steps BEGIN SELECT RAISE(ABORT,'generated rollback'); END")
    ident=start(client,inv);join(owner)
    assert state(client,inv)['status']=='failed'
    with storage.connect() as con:
        assert con.execute('SELECT COUNT(*) FROM evidence_v1 WHERE investigation_id=?',(inv,)).fetchone()[0]==0
        s=con.execute('SELECT status,evidence_id FROM odin_run_steps WHERE run_id=?',(ident,)).fetchall()
        assert [tuple(x) for x in s]==[('proposed',None)]
    assert c.status()['phase']=='blocked' and c.status()['active']
    assert c.try_acquire(Operation.DATA).lease is None

def test_budget_and_mode_drift(product):
    client,c,owner,_=product
    pid,inv=create(client,ADAPTIVE)
    ident=start(client,inv,steps=1);join(owner)
    run=state(client,inv);first=artifacts(client,inv)
    assert run['status']=='needs_review' and len(first)==1
    with storage.connect() as con:
        con.execute('UPDATE investigations_v1 SET objective=? WHERE id=?',(MISSING,inv))
    r=client.post(route(inv,'resume'),json={})
    assert r.status_code==409,r.text
    assert artifacts(client,inv)==first and state(client,inv)['id']==ident

def test_empty_guard():
    with pytest.raises(aa.Refused):
        pa.prepare(ADAPTIVE,pd.DataFrame(columns=['Premium','Outcome']),aa.Scope('fixture',0))
