import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from rapid_engine_resource_provenance import (engine_provenance, resource_provenance, expected_archives,
    PILLOW,VCPKG,MODEL,MODEL_REV,MODEL_FILE,SOURCE_NOTICES,TOOL_NOTICES,SMOKE)

def ident(data):
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.root=Path(td.name).resolve()
        self.work=self.root/'work';self.work.mkdir()
        self.engine=self.root/'engine';self.engine.mkdir()
        self.candidate=self.root/'candidate';self.candidate.mkdir()
        self.runtime=self.root/'runtime';self.runtime.mkdir()

    def write(self,p,data):
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return p
    def json(self,p,value):
        return self.write(p,json.dumps(value).encode())

    def engine_fixture(self):
        rows=[]
        for i in range(45):
            name=f'wheel-{i}.whl';body=name.encode()
            self.write(self.engine/'archives'/name,body)
            rows.append({'filename':name,**ident(body)})
        name='pillow-13.1.0.dev0-cp311-cp311-win_amd64.whl'
        plan={'rows':rows[:42],'pillow':{'filename':name}}
        self.json(self.candidate/'qa/p4_production_kit/python_inputs.PROPOSED.json',plan)
        builder=[['p','v',r['filename'],r['bytes'],r['sha256'],'url'] for r in rows[39:]]
        self.write(self.candidate/'qa/hosted-engineering/pillow-corrected/assembly_engine.py',('ROWS = '+repr(builder)).encode())
        vcpkg=b'verified fixture';self.write(self.engine/'vcpkg/vcpkg.exe',vcpkg)
        self.vcpkg=ident(vcpkg)
        wheel=b'pillow';self.write(self.engine/'native-build/wheelhouse'/name,wheel)
        build={'filename':name,**ident(wheel),'pillow_source':PILLOW,'vcpkg_source':VCPKG,
               'state':'BUILT_NOT_FUNCTIONALLY_VALIDATED','native_status':'native fixture'}
        self.json(self.engine/'native-build/build-receipt.json',build)
        self.json(self.engine/'engine-smoke.json',SMOKE)
        self.receipt={'engine':{'filename':'pilotodin-engine.exe',**ident(b'engine')}}
        self.rows=[*[('INPUT',r) for r in rows],('INPUT',{'filename':'vcpkg.exe',**self.vcpkg}),
                   ('WHEEL',{'filename':name,**ident(wheel)}),('ENGINE_BUILD',self.receipt),('ENGINE_SMOKE',SMOKE),
                   ('RESULT',{'status':'ENGINE_SAME_JOB_HANDOFF_READY','scratch':'RETAINED_FOR_CONSUMER',
                             'direct_commands':'RETURNED','independent_full_descendant_settlement':'NOT_ESTABLISHED',
                             'redistribution':False,'identity':ident(b'engine')}),
                   ('PATCH',{'blob':'ad76aca7da90dc9ddd8e106918d15ad4d6b57210','matches':1}),
                   ('NATIVE_PORT_STATUS',{'sha256':hashlib.sha256(b'native fixture').hexdigest()}),
                   ('PUBLISHER_PREFLIGHT',{'count':42})]
        self.log=self.work/'command-001.log';self.write_log()

    def write_log(self):
        self.write(self.log,('\n'.join('PILLOW_'+k+' '+json.dumps(v) for k,v in self.rows)+'\n').encode())

    def engine_capture(self):
        with patch('rapid_engine_resource_provenance.VCPKG_EXE',self.vcpkg):
            return engine_provenance(self.root,self.work,self.engine,self.candidate,self.log,self.receipt)

    def test_engine_capture(self):
        self.engine_fixture();entries=self.engine_capture()
        proof=json.loads((self.work/'engine-provenance.json').read_text())
        self.assertEqual(proof['evidence']['archiveCount'],45)
        self.assertFalse(proof['evidence']['fullSettlement'])
        self.assertFalse(proof['componentReuseAdmitted'])
        self.assertIn(self.log,entries)

    def test_engine_archive_drift(self):
        self.engine_fixture();self.write(self.engine/'archives/wheel-0.whl',b'changed')
        with self.assertRaisesRegex(RuntimeError,'PROVENANCE_FILE_IDENTITY'):self.engine_capture()

    def test_engine_wheel_drift(self):
        self.engine_fixture();self.write(self.engine/'native-build/wheelhouse/pillow-13.1.0.dev0-cp311-cp311-win_amd64.whl',b'changed')
        with self.assertRaisesRegex(RuntimeError,'PROVENANCE_FILE_IDENTITY'):self.engine_capture()

    def test_engine_missing_input(self):
        self.engine_fixture();self.rows.pop(0);self.write_log()
        with self.assertRaisesRegex(RuntimeError,'ENGINE_INPUT_LOG'):self.engine_capture()

    def test_engine_smoke_drift(self):
        self.engine_fixture();self.json(self.engine/'engine-smoke.json',{'passed':True})
        with self.assertRaisesRegex(RuntimeError,'ENGINE_SMOKE_SCOPE'):self.engine_capture()

    def test_engine_handoff_refusal(self):
        self.engine_fixture();self.rows=[r for r in self.rows if r[0]!='RESULT'];self.write_log()
        with self.assertRaisesRegex(RuntimeError,'ENGINE_HANDOFF'):self.engine_capture()

    def resource_fixture(self):
        self.model=self.work/MODEL_FILE
        self.json(self.work/'model-publisher.json',{'sha':MODEL_REV,'cardData':{'license':'apache-2.0'},'siblings':[{'rfilename':MODEL_FILE}]})
        body=b''
        for rel in SOURCE_NOTICES+TOOL_NOTICES:
            self.write(self.runtime/rel,b'notice')
            body+=('\n===== '+rel+' =====\n').encode()+b'notice'
        self.notices={'llama.cpp-MIT-LICENSE.txt':self.write(self.runtime/'src/LICENSE',b'MIT'),
                      'Qwen3-Apache-2.0-LICENSE.txt':self.write(self.work/'Qwen3-Apache-2.0-LICENSE.txt',b'Apache'),
                      'THIRD-PARTY-SOURCES.txt':self.write(self.work/'THIRD-PARTY-SOURCES.txt',b'sources'),
                      'runtime-third-party-notices.txt':self.write(self.work/'runtime-third-party-notices.txt',body)}
        self.expected={'model':MODEL,'runtime_profile':'static-b12864','dlls':{},'notices':{k:ident(p.read_bytes()) for k,p in self.notices.items()}}

    def resource_capture(self):
        return resource_provenance(self.root,self.work,self.runtime,self.model,self.notices,self.expected)

    def test_resource_capture(self):
        self.resource_fixture();entries=self.resource_capture()
        proof=json.loads((self.work/'resources-provenance.json').read_text())
        self.assertEqual(proof['evidence']['derivedNoticeCount'],9)
        self.assertFalse(proof['fullQualification'])
        self.assertEqual(len(entries),11)

    def test_resource_source_notice_drift(self):
        self.resource_fixture();self.write(self.runtime/SOURCE_NOTICES[0],b'changed')
        with self.assertRaisesRegex(RuntimeError,'RESOURCE_NOTICE_DERIVATION'):self.resource_capture()

    def test_resource_publisher_drift(self):
        self.resource_fixture();self.json(self.work/'model-publisher.json',{'sha':'wrong'})
        with self.assertRaisesRegex(RuntimeError,'RESOURCE_PUBLISHER'):self.resource_capture()

    def test_resource_model_identity_refusal(self):
        self.resource_fixture();self.expected['model']={'bytes':1,'sha256':'a'*64}
        with self.assertRaisesRegex(RuntimeError,'RESOURCE_MODEL_SCOPE'):self.resource_capture()

if __name__=='__main__':unittest.main(verbosity=2)
