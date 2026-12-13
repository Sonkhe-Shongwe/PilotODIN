"""Scoped filesystem and parser regression; no real build or acquisition."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from rapid_runtime_provenance import RuntimeProvenance, ASSETS, SOURCE, TOOLS
from rapid_component_capture import stamp


class RuntimeProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.work=self.root/'binding';self.work.mkdir()
        self.runtime=self.root/'runtime';self.runtime.mkdir()
        self.log=self.work/'command-001.log'
        self.exe=self.runtime/'build/bin/llama-server.exe'
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b'harmless fixture')
        self.output={k:v for k,v in stamp(self.root,self.exe).items() if k!='path'}
        self.tools={}
        for name,rel in TOOLS.items():
            p=self.runtime/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(name.encode('ascii'))
            self.tools[name]=stamp(self.root,p)
        self.rows=[
            ('M01_HOST',dict(build='20348',localDaemon=True,activeWindowsLicenses=1,platform='windows|amd64')),
            ('M01_CACHED_IMAGE',dict(repoDigestMatch=True,os='windows',arch='amd64',imageId='sha256:'+'a'*64,osVersion='10.0.20348.1')),
            *[('M01_ASSET',dict(name=k,bytes=v[0],sha256=v[1])) for k,v in ASSETS.items()],
            ('M01_SOURCE',copy.deepcopy(SOURCE)),
            *[('M01_TOOL_ID',dict(name=k,sha256=v['sha256'])) for k,v in self.tools.items()],
            ('M01_BUILD_CONTAINER_CONFIG',dict(image=True,isolation=True,network=True,mountExact=True,mountCount=1,portCount=0,publishAll=False)),
            ('M01_BUILD_CONTAINER_EXIT',dict(startExit=0,exit=0,status='exited',network='none')),
            ('M01_RUNTIME_PE',dict(machine='AMD64',**self.output)),
            ('M01_HOST_OUTPUT',dict(retainedOutsideRunner=False,**self.output)),
            ('M01_RUNTIME_QUALIFICATION',dict(sha256=self.output['sha256'],inertControl=True,version=True,missingModelRefused=True,allModuleEventsReconciled=True,noModel=True,normalTrustUnchanged=True,noRetainedBinary=False)),
            ('M01_SETTLEMENT',dict(remaining=0,ownedScratchRemoved=False,retainedForSameJobConsumer=True,noPull=True,noArtifactUpload=True))]
        self.write()
        self.p=RuntimeProvenance(self.root,self.work,self.runtime,self.log,self.output)

    def write(self):
        self.log.write_text('\n'.join(k+' '+json.dumps(v) for k,v in self.rows)+'\nM01_RUNTIME_SAME_JOB_HANDOFF_READY\n',encoding='utf-8')

    def replace(self,label,key,value):
        for k,v in self.rows:
            if k==label:
                v[key]=value
                break
        self.write()

    def test_capture_and_reobserve(self):
        p=self.p.capture()
        self.assertTrue(self.p.verify())
        value=json.loads(p.read_text())
        self.assertFalse(value['runtimeToolchainQualified'])
        self.assertFalse(value['componentReuseAdmitted'])
        self.assertEqual(len(value['evidence']['tools']),5)

    def test_asset_drift(self):
        self.replace('M01_ASSET','sha256','a'*64)
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_ASSET_IDENTITY'): self.p.capture()

    def test_duplicate_source(self):
        self.rows.append(('M01_SOURCE',SOURCE));self.write()
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_LOG_CARDINALITY'): self.p.capture()

    def test_tool_drift(self):
        self.p.capture()
        (self.runtime/TOOLS['ninja.exe']).write_bytes(b'changed')
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_TOOL_IDENTITY'): self.p.verify()

    def test_output_drift(self):
        self.exe.write_bytes(b'changed')
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_OUTPUT_DRIFT'): self.p.capture()

    def test_unsettled_refused(self):
        self.replace('M01_SETTLEMENT','remaining',1)
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_SETTLEMENT'): self.p.capture()

    def test_qualification_missing(self):
        self.replace('M01_RUNTIME_QUALIFICATION','missingModelRefused',False)
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_QUALIFICATION'): self.p.capture()

    def test_log_drift(self):
        self.p.capture()
        with self.log.open('ab') as f:f.write(b'other output\n')
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_PROVENANCE_DRIFT'): self.p.verify()

    def test_receipt_drift(self):
        self.p.capture()
        self.p.path.write_text('{}')
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_PROVENANCE_DRIFT'): self.p.verify()

    def test_missing_handoff(self):
        self.log.write_bytes(self.log.read_bytes().replace(b'M01_RUNTIME_SAME_JOB_HANDOFF_READY',b''))
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_HANDOFF_MARKER'): self.p.capture()

if __name__=='__main__': unittest.main(verbosity=2)
