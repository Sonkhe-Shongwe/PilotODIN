"""Same-job engine and resource custody, not a reuse or settlement grant."""
import ast
import hashlib
import json
import re
from pathlib import Path
from rapid_component_capture import canonical, require, stamp
from rapid_frontend_provenance import bounded_read

PILLOW='35a4496add72b26df649238d84a5be55a0b264ef'
VCPKG='ba33ef1a2fb3c6519e819cd767bb8fd1677f1323'
VCPKG_EXE={'bytes':6836024,'sha256':'191ee64b0887af80aad3eff6c5e888ab733d3ef2182885ed4747b4574c201834'}
MODEL={'bytes':1282439264,'sha256':'d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5'}
MODEL_REV='daeb8e2d528a760970442092f6bf1e55c3b659eb'
MODEL_FILE='Qwen3-1.7B-Q4_K_M.gguf'
SOURCE_NOTICES=('src/licenses/LICENSE-jsonhpp','src/vendor/cpp-httplib/LICENSE',
    'src/vendor/hash/xxhash/LICENSE','src/vendor/hash/rotate-bits/LICENSE.md','src/vendor/hash/sha256/LICENSE')
TOOL_NOTICES=tuple('llvm/llvm-mingw-20261202-ucrt-x86_64/'+x for x in
    ('LICENSE.TXT','x86_64-w64-mingw32/share/mingw32/COPYING',
     'x86_64-w64-mingw32/share/mingw32/COPYING.MinGW-w64.txt',
     'x86_64-w64-mingw32/share/mingw32/COPYING.MinGW-w64-runtime.txt'))
SMOKE={'passed':True,'auth_required':True,'wrong_origin_rejected':True,
       'user_storage_isolated':True,'model_started':False,'owner_disconnect_stops_engine':True,
       'analytics_fixture':{'rows':6,'columns':3,'pearson':1.0,'spearman':1.0,'missing_cells':0,'training':False}}


def identity(row):
    return {k:row[k] for k in ('bytes','sha256')}


def add(entries, root, p, expected=None):
    p=Path(p)
    require(p not in entries,'PROVENANCE_DUPLICATE')
    observed=identity(stamp(root,p))
    require(expected is None or observed==expected,'PROVENANCE_FILE_IDENTITY')
    entries[p]=observed
    return observed


def read(root,p,entries,limit=4*1024**2):
    row,body=bounded_read(root,p,limit)
    require(p not in entries,'PROVENANCE_DUPLICATE')
    entries[p]=identity(row)
    return body


def publish(work, stage, entries, root, evidence):
    path=work/(stage+'-provenance.json')
    proof={'schema':1,'scope':stage.upper()+'_SAME_JOB_PROVENANCE_ONLY',
           'componentReuseAdmitted':False,'fullQualification':False,'evidence':evidence,
           'files':[{**row,'path':p.relative_to(root).as_posix()} for p,row in sorted(entries.items())]}
    body=canonical(proof)
    require(len(body)<=65536,'PROVENANCE_RECEIPT_BOUND')
    with path.open('xb') as f:
        f.write(body)
    entries[path]=identity(stamp(root,path))
    return entries


def expected_archives(plan,builder):
    nodes=[n for n in ast.parse(builder).body if isinstance(n,ast.Assign)
           and any(isinstance(t,ast.Name) and t.id=='ROWS' for t in n.targets)]
    require(len(nodes)==1,'ENGINE_BUILDER_ROWS')
    rows=ast.literal_eval(nodes[0].value)
    require(len(rows)==6 and len(plan['rows'])==42,'ENGINE_ARCHIVE_COUNT')
    expected={}
    def put(name,size,digest):
        require(re.fullmatch(r'[A-Za-z0-9_.-]+\.whl',name) and type(size) is int and
                0<size<=512*1024**2 and re.fullmatch(r'[a-f0-9]{64}',digest),'ENGINE_ARCHIVE_SCOPE')
        value={'bytes':size,'sha256':digest}
        require(name not in expected or expected[name]==value,'ENGINE_ARCHIVE_CONFLICT')
        expected[name]=value
    for _,_,name,size,digest,_ in rows: put(name,size,digest)
    for row in plan['rows']: put(row['filename'],row['bytes'],row['sha256'])
    require(len(expected)==45 and len({n.casefold() for n in expected})==45,'ENGINE_ARCHIVE_COUNT')
    return expected


def log_rows(body):
    labels=('INPUT','WHEEL','ENGINE_BUILD','ENGINE_SMOKE','RESULT','PATCH','NATIVE_PORT_STATUS','PUBLISHER_PREFLIGHT')
    result={k:[] for k in labels}
    for line in body.decode('utf-8',errors='replace').splitlines():
        label,_,data=line.partition(' ')
        if label.startswith('PILLOW_') and label[7:] in result:
            require(len(data)<=4*1024**2,'ENGINE_LOG_BOUND')
            row=json.loads(data)
            require(type(row) is dict,'ENGINE_LOG_SCHEMA')
            result[label[7:]].append(row)
            require(len(result[label[7:]])<=128,'ENGINE_LOG_CARDINALITY')
    return result


def engine_provenance(root,work,engine,candidate,log,receipt):
    root,work,engine,candidate,log=map(Path,(root,work,engine,candidate,log))
    entries={}
    plan=json.loads(read(root,candidate/'qa/p4_production_kit/python_inputs.PROPOSED.json',entries))
    builder=read(root,candidate/'qa/hosted-engineering/pillow-corrected/assembly_engine.py',entries)
    expected=expected_archives(plan,builder)
    archives=engine/'archives'
    require({p.name for p in archives.iterdir()}==set(expected),'ENGINE_ARCHIVE_INVENTORY')
    for name,row in expected.items(): add(entries,root,archives/name,row)
    add(entries,root,engine/'vcpkg/vcpkg.exe',VCPKG_EXE)
    build=json.loads(read(root,engine/'native-build/build-receipt.json',entries))
    name=plan['pillow']['filename']
    require(build['filename']==name and name=='pillow-13.1.0.dev0-cp311-cp311-win_amd64.whl'
            and build['pillow_source']==PILLOW and build['vcpkg_source']==VCPKG
            and build['state']=='BUILT_NOT_FUNCTIONALLY_VALIDATED','ENGINE_WHEEL_SCOPE')
    wheel=add(entries,root,engine/'native-build/wheelhouse'/name,identity(build))
    smoke=json.loads(read(root,engine/'engine-smoke.json',entries))
    require(smoke==SMOKE,'ENGINE_SMOKE_SCOPE')
    rows=log_rows(read(root,log,entries,64*1024**2))
    inputs={n:{'filename':n,**r} for n,r in {**expected,'vcpkg.exe':VCPKG_EXE}.items()}
    require(len(rows['INPUT'])==46 and {r.get('filename'):r for r in rows['INPUT']}==inputs,'ENGINE_INPUT_LOG')
    require(len(rows['WHEEL'])==1 and rows['WHEEL'][0]['filename']==name and identity(rows['WHEEL'][0])==wheel,'ENGINE_WHEEL_LOG')
    require(rows['ENGINE_BUILD']==[receipt] and rows['ENGINE_SMOKE']==[SMOKE],'ENGINE_OUTPUT_LOG')
    require(rows['RESULT']==[{'status':'ENGINE_SAME_JOB_HANDOFF_READY','scratch':'RETAINED_FOR_CONSUMER',
            'direct_commands':'RETURNED','independent_full_descendant_settlement':'NOT_ESTABLISHED',
            'redistribution':False,'identity':identity(receipt['engine'])}],'ENGINE_HANDOFF')
    require(rows['PATCH']==[{'blob':'ad76aca7da90dc9ddd8e106918d15ad4d6b57210','matches':1}],'ENGINE_PATCH_LOG')
    require(len(rows['NATIVE_PORT_STATUS'])==1 and rows['NATIVE_PORT_STATUS'][0]['sha256']==hashlib.sha256(build['native_status'].encode()).hexdigest(),'ENGINE_NATIVE_STATUS')
    require(len(rows['PUBLISHER_PREFLIGHT'])==1 and rows['PUBLISHER_PREFLIGHT'][0]['count']==42,'ENGINE_PUBLISHER_LOG')
    return publish(work,'engine',entries,root,{'archiveCount':45,'publisherCount':42,'wheel':wheel,
                   'fullSettlement':False,'smokePassed':True})


def resource_provenance(root,work,runtime,model,notices,expected):
    root,work,runtime,model=map(Path,(root,work,runtime,model))
    entries={}
    require(expected['model']==MODEL and expected['runtime_profile']=='static-b12864'
            and expected['dlls']=={} and model==work/MODEL_FILE,'RESOURCE_MODEL_SCOPE')
    publisher=json.loads(read(root,work/'model-publisher.json',entries,2*1024**2))
    require(publisher.get('sha')==MODEL_REV and publisher.get('cardData',{}).get('license')=='apache-2.0'
            and MODEL_FILE in {r.get('rfilename') for r in publisher.get('siblings',[])},'RESOURCE_PUBLISHER')
    require(set(notices)==set(expected['notices'])=={'llama.cpp-MIT-LICENSE.txt','Qwen3-Apache-2.0-LICENSE.txt',
             'THIRD-PARTY-SOURCES.txt','runtime-third-party-notices.txt'},'RESOURCE_NOTICE_SCOPE')
    require(notices['llama.cpp-MIT-LICENSE.txt']==runtime/'src/LICENSE' and
            notices['Qwen3-Apache-2.0-LICENSE.txt']==work/'Qwen3-Apache-2.0-LICENSE.txt','RESOURCE_NOTICE_PATH')
    # Independently reconstruct exactly the aggregate from nine retained source/tool notice files.
    body=b''
    for rel in SOURCE_NOTICES+TOOL_NOTICES:
        p=runtime/rel
        data=read(root,p,entries,2*1024**2)
        body+=('\n===== '+rel+' =====\n').encode()+data
    aggregate=notices['runtime-third-party-notices.txt']
    require(aggregate==work/'runtime-third-party-notices.txt','RESOURCE_NOTICE_PATH')
    row,actual=bounded_read(root,aggregate,20*1024**2)
    require(actual==body and identity(row)==expected['notices'][aggregate.name],'RESOURCE_NOTICE_DERIVATION')
    # Model and all four final notices are already captured independently by the existing adapter.
    return publish(work,'resources',entries,root,{'publisherRevision':MODEL_REV,'model':MODEL,
                   'derivedNoticeCount':9,'aggregate':identity(row),'inference':False})
