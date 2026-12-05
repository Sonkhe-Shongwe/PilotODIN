"""Generated data through actual owned HTTP composition and DATA coordinator."""
from pathlib import Path
import threading

import pytest
from tests.test_c1_product_integration import product, product_composition
from tests.fixture_http import fixture_client
from backend import autonomy, investigations, main, quality, storage, verified_answers
from backend.resource_admission import Operation
from backend import persistent_analysis as pa

RAW=b'Premium,Outcome\n20,Yes\n,No\n40,Yes\n50,\n'
MISSING='Deterministic: Investigate whether missing "Premium" values are associated with "Outcome".'
RATE='Deterministic: Investigate the percentage of "Outcome" = "Yes" using both all and labelled rows.'


@pytest.fixture(autouse=True)
def forbid_inference(monkeypatch):
    monkeypatch.setattr(main.ai_provider,'offline_inference_enabled',lambda:True)
    def refused(*args,**kwargs):
        pytest.fail('Unexpected model/provider transport')
    monkeypatch.setattr(autonomy,'default_planner',refused)
    monkeypatch.setattr(main.ai_provider,'respond',refused)
    monkeypatch.setattr(main.ai_provider,'_call_provider',refused)
    monkeypatch.setattr(main.ai_provider,'_call_ollama',refused)
    monkeypatch.setattr(autonomy.bundled_inference,'generate',refused)


def create(client,objective=MISSING):
    r=client.post('/api/projects',files={'file':('generated.csv',RAW,'text/csv')})
    assert r.status_code==201,r.text
    pid=r.json()['id']
    r=client.post(f'/api/projects/{pid}/investigations',json={'objective':objective})
    assert r.status_code==201,r.text
    return pid,r.json()['id']


def route(inv,action=''):
    return f'/api/investigations/{inv}/autonomy'+('/'+action if action else '')


def join(owner):
    t=owner._thread
    assert t is not None
    t.join(15)
    assert not t.is_alive()
    assert owner.reap()


def start(client,inv,steps=5):
    r=client.post(route(inv,'start'),json={'max_steps':steps})
    assert r.status_code==202,r.text
    return r.json()['id']


def state(client,inv):
    r=client.get(route(inv))
    assert r.status_code==200,r.text
    return r.json()


def artifacts(client,inv):
    r=client.get(f'/api/investigations/{inv}')
    assert r.status_code==200,r.text
    return r.json()['artifacts']


@pytest.fixture
def report_ready_product(product):
    # product_composition redirects storage after import-time report setup.
    # Initialise the real report schema in this fresh disposable database.
    main.reports.init()
    required={'explore_snapshots_v1','reports_v1','report_revisions_v1',
              'report_quality_audits_v1'}
    with storage.connect() as con:
        tables={row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    assert required <= tables, 'REPORT_FIXTURE_SCHEMA'
    return product


def test_owned_http_completion_and_verified_report_admission(report_ready_product,monkeypatch):
    client,c,owner,_=report_ready_product
    pid,inv=create(client)
    original=Path(storage.get_project(pid)['dataset_path'])
    before=original.read_bytes()
    calls=[]
    real=verified_answers.answer
    def checked(*args,**kwargs):
        assert c.status()['operation']=='data'
        calls.append(args[3])
        return real(*args,**kwargs)
    monkeypatch.setattr(verified_answers,'answer',checked)
    ident=start(client,inv)
    join(owner)
    run=state(client,inv)
    assert run['id']==ident and run['status']=='ready_for_review',run
    evidence=artifacts(client,inv)
    assert len(calls)==len(evidence)==3
    by_id={a['id']:a for a in evidence}
    assert set(by_id)=={s['evidence_id'] for s in run['steps']}
    assert all(s['status']=='completed' for s in run['steps'])
    assert all(a['operation']==pa.TOOL and a['tool_version']==pa.TOOL_VERSION for a in evidence)
    result=by_id[run['steps'][-1]['evidence_id']]['result']
    assert result['facts']['groups'][0]['percent']==100
    assert result['facts']['blank_group']['matching_rows']==1
    assert not c.status()['active']
    assert original.read_bytes()==before and quality.current_version(pid)==0
    options=client.get(f'/api/projects/{pid}/report-evidence')
    assert options.status_code==200,options.text
    assert set(by_id) <= {x['id'] for x in options.json()}
    good=run['steps'][-1]['evidence_id']
    assert client.get(f'/api/projects/{pid}/report-evidence/{good}/preview').status_code==200
    saved=client.post(f'/api/projects/{pid}/reports',json={'title':'Generated verified','narrative':'','evidence_ids':[good]})
    assert saved.status_code==201,saved.text
    frozen=saved.json()
    assert frozen['evidence'][0]['result']['data'][0]['Percentage (%)']==100
    bad=run['steps'][0]['evidence_id']
    with storage.connect() as con:
        original_result=con.execute('SELECT result FROM evidence_v1 WHERE id=?',(bad,)).fetchone()[0]
        con.execute('UPDATE evidence_v1 SET result=? WHERE id=?',('{}',bad))
    try:
        assert client.get(f'/api/projects/{pid}/report-evidence/{bad}/preview').status_code==403
        assert client.post(f'/api/projects/{pid}/reports',json={'title':'Generated','narrative':'','evidence_ids':[bad]}).status_code==403
        assert client.get(f'/api/projects/{pid}/report-evidence/{good}/preview').status_code==403
        reread=client.get(f"/api/reports/{frozen['id']}").json()
        assert reread['content_sha256']==frozen['content_sha256'] and reread['evidence']==frozen['evidence']
    finally:
        with storage.connect() as con:
            con.execute('UPDATE evidence_v1 SET result=? WHERE id=?',(original_result,bad))
    manual=client.post(f'/api/investigations/{inv}/runs',json={'operation':'overview','params':{},'expected_version':0})
    assert manual.status_code==200,manual.text
    manual_id=next(a['id'] for a in manual.json()['artifacts'] if a['operation']=='overview')
    assert client.post(f'/api/projects/{pid}/reports',json={'title':'Generated','narrative':'','evidence_ids':[manual_id]}).status_code==201


def test_owned_resource_deferral_and_resume_no_duplicate(product,monkeypatch):
    client,c,owner,_=product
    _,inv=create(client,RATE)
    real=owner.stages.data
    leases=[]
    def staged(callback,*args,**kwargs):
        result=real(callback,*args,**kwargs)
        if callback is pa.advance and result and not leases:
            lease=c.try_acquire(Operation.TRAINING).lease
            assert lease is not None and c.start(lease)
            leases.append(lease)
        return result
    monkeypatch.setattr(owner.stages,'data',staged)
    ident=start(client,inv)
    try:
        join(owner)
        run=state(client,inv)
        assert run['status']=='interrupted' and run['id']==ident,run
        assert c.status()['operation']=='training'
        assert [s['status'] for s in run['steps']]==['completed','proposed']
        first=run['steps'][0]['evidence_id']
    finally:
        for lease in leases:
            assert c.release(lease)
    before=artifacts(client,inv)
    assert len(before)==1 and before[0]['id']==first
    r=client.post(route(inv,'resume'),json={})
    assert r.status_code==202,r.text
    join(owner)
    run=state(client,inv)
    assert run['status']=='ready_for_review' and run['id']==ident,run
    assert run['steps'][0]['evidence_id']==first
    e=artifacts(client,inv)
    assert len(e)==4 and len({a['execution_key'] for a in e})==4
    assert next(a for a in e if a['id']==first)==before[0]
    assert not c.status()['active']


def test_owned_http_cancel_discards_uncommitted_evidence(product,monkeypatch):
    client,c,owner,_=product
    _,inv=create(client)
    entered,release=threading.Event(),threading.Event()
    real=verified_answers.answer
    def paused(*args,**kwargs):
        result=real(*args,**kwargs)
        entered.set()
        assert release.wait(10)
        return result
    monkeypatch.setattr(verified_answers,'answer',paused)
    start(client,inv)
    try:
        assert entered.wait(5)
        r=client.post(route(inv,'cancel'),json={})
        assert r.status_code==200 and r.json()['status']=='cancelled',r.text
    finally:
        release.set()
        join(owner)
    assert state(client,inv)['status']=='cancelled'
    assert artifacts(client,inv)==[] and not c.status()['active']
    assert client.post(route(inv,'resume'),json={}).status_code==409


def test_owned_stale_after_calculation_discards_evidence(product,monkeypatch):
    client,c,owner,_=product
    pid,inv=create(client)
    real=verified_answers.answer
    def supersede(*args,**kwargs):
        result=real(*args,**kwargs)
        assert quality.restore(pid,0,0)['version']==1
        return result
    monkeypatch.setattr(verified_answers,'answer',supersede)
    start(client,inv)
    join(owner)
    run=state(client,inv)
    assert run['status']=='stale' and run['stale'],run
    assert artifacts(client,inv)==[]
    assert client.post(route(inv,'resume'),json={}).status_code==409
    assert not c.status()['active']


def test_explicit_mode_refusal_and_existing_consent_gate(product,monkeypatch):
    client,c,owner,_=product
    _,inv=create(client,'Deterministic: Investigate unsupported variance')
    r=client.post(route(inv,'start'),json={'max_steps':5})
    assert r.status_code==409,r.text
    assert state(client,inv) is None and not c.status()['active']
    _,inv=create(client)
    monkeypatch.setattr(main.ai_provider,'offline_inference_enabled',lambda:False)
    assert client.post(route(inv,'start'),json={'max_steps':5}).status_code==403
    assert state(client,inv) is None and not c.status()['active']
    monkeypatch.setattr(main.ai_provider,'offline_inference_enabled',lambda:True)
    with fixture_client(main.app) as legacy:
        assert legacy.post(route(inv,'start'),json={'max_steps':5}).status_code==409
    assert state(client,inv) is None


def test_owned_budget_preserves_partial_and_no_silent_replay(product):
    client,c,owner,_=product
    _,inv=create(client)
    ident=start(client,inv,steps=1)
    join(owner)
    run=state(client,inv)
    assert run['status']=='needs_review' and run['stop_reason']=='STEP_BUDGET',run
    first=artifacts(client,inv)
    assert len(first)==1
    r=client.post(route(inv,'resume'),json={})
    assert r.status_code==202,r.text
    join(owner)
    assert state(client,inv)['id']==ident
    assert state(client,inv)['status']=='needs_review'
    assert artifacts(client,inv)==first and not c.status()['active']

def test_explicit_deterministic_only_owner_does_not_require_model(product_composition,monkeypatch):
    """The existing owned route contract, not the ordinary Live Dev factory."""
    from backend.resource_autonomy import AutonomyStages

    _,c,_,_=product_composition
    def forbidden(*args,**kwargs):
        pytest.fail('Deterministic-only owner reached inference')
    owner=autonomy.OwnedAutonomy(AutonomyStages(c,forbidden),deterministic_only=True)
    app=main.build_owned_app(c,owner,forbidden)
    monkeypatch.setattr(main.ai_provider,'offline_inference_enabled',lambda:False)
    with fixture_client(app) as client:
        try:
            _,other=create(client,'Investigate the outcome distribution')
            assert client.post(route(other,'start'),json={'max_steps':5}).status_code==409
            assert state(client,other) is None
            monkeypatch.setattr(main.ai_provider,'offline_inference_enabled',lambda:True)
            assert client.post(route(other,'start'),json={'max_steps':5}).status_code==409
            assert state(client,other) is None
            monkeypatch.setattr(main.ai_provider,'offline_inference_enabled',lambda:False)
            pid,inv=create(client)
            original=Path(storage.get_project(pid)['dataset_path'])
            raw=original.read_bytes()
            real=owner.stages.data
            leases=[]
            def staged(callback,*args,**kwargs):
                result=real(callback,*args,**kwargs)
                if callback is pa.advance and result and not leases:
                    lease=c.try_acquire(Operation.TRAINING).lease
                    assert lease is not None and c.start(lease)
                    leases.append(lease)
                return result
            monkeypatch.setattr(owner.stages,'data',staged)
            ident=start(client,inv)
            try:
                join(owner)
                run=state(client,inv)
                assert run['status']=='interrupted' and run['id']==ident,run
                assert c.status()['operation']=='training' and c.status()['active']
                assert [s['status'] for s in run['steps']]==['completed','proposed']
                first_id=run['steps'][0]['evidence_id']
                assert first_id
                # Status is exempt; artifact reads require the DATA lane.
                denied=client.get(f'/api/investigations/{inv}')
                assert denied.status_code==503,denied.text
                detail=denied.json()['detail']
                assert detail['code']=='resource_busy' and detail['operation']=='data',detail
                assert c.status()['operation']=='training'
            finally:
                for lease in leases:
                    assert c.release(lease)
            assert not c.status()['active']
            first=artifacts(client,inv)
            assert len(first)==1 and first[0]['id']==first_id
            monkeypatch.setattr(owner.stages,'data',real)
            resumed=client.post(route(inv,'resume'),json={})
            assert resumed.status_code==202,resumed.text
            join(owner)
            run=state(client,inv)
            assert run['id']==ident and run['status']=='ready_for_review'
            assert len(run['steps'])==3
            assert first[0] in artifacts(client,inv)
            assert original.read_bytes()==raw and quality.current_version(pid)==0
            assert not c.status()['active']
        finally:
            assert owner.drain(5)
