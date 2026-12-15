import base64
import hashlib
import json
from pathlib import Path
import tempfile
import shutil
import subprocess
import unittest
import zipfile
from rapid_frontend_provenance import FrontendProvenance, NODE_PREFIX, TOOL_FILES
from rapid_component_capture import ComponentCapture
from rapid_component_inputs import bind_observed_inputs

class FrontendProvenanceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.work=self.root/'work';self.work.mkdir()
        self.front=self.root/'frontend';self.front.mkdir()
        archives=self.front/'archives';archives.mkdir()
        node=archives/'node.zip'
        with zipfile.ZipFile(node,'w') as z:
            for rel in TOOL_FILES:
                member=NODE_PREFIX+'/'+rel
                z.writestr(member,rel.encode())
                p=self.front/'node'/member;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(rel.encode())
        nr={'id':node.name,'bytes':node.stat().st_size,'sha256':hashlib.sha256(node.read_bytes()).hexdigest()}
        rows=[];inputs=[{'filename':nr['id'],'bytes':nr['bytes'],'sha256':nr['sha256']}];notices=[]
        for i in range(30):
            name=f'package-{i}.tgz';p=archives/name;data=name.encode();p.write_bytes(data)
            sha=hashlib.sha512(data)
            rows.append({'id':f'node_modules/p{i}','filename':name,'bytes':len(data),'integrity':'sha512-'+base64.b64encode(sha.digest()).decode()})
            inputs.append({'filename':name,'bytes':len(data),'sha512':sha.hexdigest()})
            notices.append({'package':rows[-1]['id'],'files':{}})
        self.plan=self.root/'plan.json';self.plan.write_text(json.dumps({'npm':{'node':nr,'rows':rows}}),encoding='utf-8')
        self.candidate='a'*40;self.output={'scope':'RELEASE_FRONTEND_ONLY','files':[{'path':'index.html'}]}
        self.rows=[*[('FRONTEND_INPUT',x) for x in inputs],*[('FRONTEND_NOTICE',x) for x in notices],
            ('FRONTEND_BUILD',self.output),('FRONTEND_RESULT',{'status':'CLOSE_CONTRACT_PASS','source':self.candidate}),
            ('FRONTEND_RESULT',{'status':'FRONTEND_SAME_JOB_HANDOFF_READY','scratch':'RETAINED_FOR_CONSUMER','retained':True,'native_shell':False})]
        self.log=self.work/'command-001.log';self.write()
        self.p=FrontendProvenance(self.root,self.work,self.front,self.plan,self.log,self.candidate,self.output)

    def write(self):
        self.log.write_text('\n'.join(k+' '+json.dumps(v) for k,v in self.rows)+'\n',encoding='utf-8')

    def test_capture(self):
        self.p.capture();self.assertTrue(self.p.verify())
        x=json.loads(self.p.path.read_text());self.assertEqual(len(x['archives']),31)
        self.assertFalse(x['componentReuseAdmitted'])

    def test_archive_drift(self):
        self.p.capture();p=self.front/'archives/package-0.tgz';p.write_bytes(b'x'*p.stat().st_size)
        with self.assertRaisesRegex(RuntimeError,'FRONTEND_ARCHIVE_IDENTITY'):self.p.verify()

    def test_extracted_tool_drift(self):
        (self.front/'node'/NODE_PREFIX/'node.exe').write_bytes(b'drift')
        with self.assertRaisesRegex(RuntimeError,'FRONTEND_TOOL_IDENTITY'):self.p.capture()

    def test_extra_archive(self):
        (self.front/'archives/extra').write_bytes(b'x')
        with self.assertRaisesRegex(RuntimeError,'FRONTEND_ARCHIVE_INVENTORY'):self.p.capture()

    def test_missing_handoff(self):
        self.rows.pop();self.write()
        with self.assertRaisesRegex(RuntimeError,'FRONTEND_HANDOFF'):self.p.capture()

    def test_wrong_candidate(self):
        self.rows[-2][1]['source']='b'*40;self.write()
        with self.assertRaisesRegex(RuntimeError,'FRONTEND_HANDOFF'):self.p.capture()

    def test_duplicate_input(self):
        self.rows.append(self.rows[0]);self.write()
        with self.assertRaisesRegex(RuntimeError,'FRONTEND_LOG_INPUT_IDENTITY'):self.p.capture()

    def test_missing_notice(self):
        del self.rows[31];self.write()
        with self.assertRaisesRegex(RuntimeError,'FRONTEND_LOG_NOTICE_IDENTITY'):self.p.capture()

    def test_receipt_drift(self):
        self.p.capture();self.p.path.write_text('{}')
        with self.assertRaisesRegex(RuntimeError,'FRONTEND_PROVENANCE_DRIFT'):self.p.verify()

    def journal(self):
        bridge=Path(__file__).resolve().with_name('rapid_assembly_recovery.mjs')
        node=Path(shutil.which('node')).resolve()
        cfg=dict(operation='frontend-fixture',run='123',attempt=1,candidate=self.candidate,tree='b'*40,
                 kitFingerprint='c'*64,qaFingerprint='d'*64,syntheticCorrection=False,
                 componentCapture=True,componentInputBinding=True,componentStageExecution=True,frontendProvenance=True)
        cfg_path=self.work/'assembly-recovery-config.json'
        cfg_path.write_text(json.dumps(cfg),encoding='utf-8')
        def run(verb):
            return subprocess.check_output([str(node),str(bridge),str(self.work),verb],stderr=subprocess.STDOUT,text=True,timeout=30)
        cap=ComponentCapture(self.root,self.work,cfg['kitFingerprint'],lambda s:run('record-component-'+s),require_observed=True)
        source={'scope':'SOURCE_IDENTITY_ONLY','componentReuseAdmitted':False,
                'sourceFingerprints':{k:'a'*64 for k in ('frontend','engine','runtime','resources','kit','qa')}}
        tools={k:'b'*64 for k in ('git','node','python','pwsh','cargo','rustc','linker','cl','rc')}
        host={'os':'Windows','arch':'X64','image':'fixture','pythonVersion':'3.11.9'}
        cap.bind_observed(bind_observed_inputs(source,tools,host,cfg['kitFingerprint']))
        run('begin-component-frontend')
        return cap,cfg,cfg_path,run

    def test_journal_records_provenance(self):
        cap,cfg,path,run=self.journal()
        proof=self.p.capture()
        cap.capture('frontend',{proof:None,self.log:None})
        state=json.loads((self.work/'assembly-recovery.json').read_text())
        self.assertTrue(state['plan']['frontendProvenance'])
        self.assertEqual(state['stages']['frontend']['status'],'verified')

    def test_journal_refuses_missing_provenance(self):
        cap,cfg,path,run=self.journal()
        with self.assertRaises(subprocess.CalledProcessError) as caught:
            cap.capture('frontend',{self.log:None})
        self.assertIn('FRONTEND_PROVENANCE_REQUIRED',caught.exception.output)
        state=json.loads((self.work/'assembly-recovery.json').read_text())
        self.assertEqual(state['stages']['frontend']['status'],'running')

    def test_journal_refuses_config_downgrade(self):
        cap,cfg,path,run=self.journal()
        cfg['frontendProvenance']=False
        path.write_text(json.dumps(cfg),encoding='utf-8')
        with self.assertRaises(subprocess.CalledProcessError):
            run('begin-component-engine')

if __name__=='__main__':unittest.main(verbosity=2)
