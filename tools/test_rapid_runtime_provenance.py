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
        self.recipe=self.root/'candidate/qa/p4_production_kit/assembly_runtime.ps1'
        self.recipe.parent.mkdir(parents=True)
        self.link_rows=[]
        self.archives=[]
        self.paths=[]
        for i in range(18):
            kind='toolchain' if i<6 else 'build'
            parent=self.runtime/('llvm/llvm-mingw-20261202-ucrt-x86_64' if i<6 else 'build')
            rel='lib/archive-%02d.a'%i
            path=parent/rel;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(('archive fixture %d'%i).encode())
            self.paths.append(path)
            sha=stamp(self.root,path)['sha256']
            self.archives.append(dict(relative=rel,memberCount=1,members=['fixture.obj'],
                                      sha256=sha if i<6 else None))
            self.link_rows.append(('M01_B4_LINK_ARCHIVE',dict(relative=rel,kind=kind,reason='verified_members',
                  missing=[],candidateCount=1,tableCount=1,memberCount=1,members=['fixture.obj'],sha256=sha)))
        self.recipe.write_text("  $expectedArchives=ConvertFrom-Json -InputObject '"+json.dumps(self.archives)+"'\\n",encoding='utf-8')
        self.map=self.runtime/'llama-server.map';self.map.write_bytes(b'link map fixture')
        map_stamp=stamp(self.root,self.map)
        self.rows.extend(self.link_rows)
        self.rows.extend([
            ('M01_B4_LINK_EVIDENCE',dict(archives=18,unresolved=0,memberRecords=18,mapBytes=map_stamp['bytes'],
                 mapSha256=map_stamp['sha256'],completeNoticeClosure=False)),
            ('M01_RUNTIME_RIGHTS_CONTINUITY',dict(archiveFamilies=18,exactMemberLists=True,toolArchiveHashes=True)),
            ('M01_BUILD_CONFIG',dict(requiredFlags=40,patchedUnits=2,cpu='x86-64 generic',static=True,
                                      staticExecutableLink=True,openmp=False,dynamicBackend=False)),
            ('M01_COMPILE_DATABASE',dict(rows=18,reg=1,dl=1,badDefinitions=0,invalidRows=0)),
            ('M01_WINDOWS_API_CONFIG',dict(badTarget=0,hits={'ggml/src/ggml-backend-reg.cpp':1,
                 'ggml/src/ggml-backend-dl.cpp':1,'vendor/cpp-httplib/httplib.cpp':1})),
            ('M01_PE_IMPORT_DISPOSITION',dict(importCount=1,unexpected=[]))])
        for k,v in self.rows:
            if k=='M01_RUNTIME_PE':v['imports']=['KERNEL32.dll']
        self.write()
        self.p=RuntimeProvenance(self.root,self.work,self.runtime,self.log,self.output,self.recipe)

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

    def test_link_closure_capture(self):
        value=json.loads(self.p.capture().read_text())
        closure=value['evidence']['linkClosure']
        self.assertEqual(closure['archiveFamilies'],18)
        self.assertEqual(closure['toolArchives'],6)
        self.assertEqual(len(closure['archiveFiles']),18)
        self.assertEqual(closure['linkMap'],stamp(self.root,self.map))
        self.assertTrue(self.p.verify())
        self.assertFalse(value['runtimeToolchainQualified'])

    def test_link_archive_drift_refused(self):
        self.p.capture()
        self.paths[10].write_bytes(b'changed archive')
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_LINK_ARCHIVE_DRIFT'):self.p.verify()

    def test_link_map_drift_refused(self):
        self.p.capture()
        self.map.write_bytes(b'changed link map')
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_LINK_MAP_DRIFT'):self.p.verify()

    def test_link_duplicate_archive_refused(self):
        self.rows.append(copy.deepcopy(self.link_rows[0]));self.write()
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_LINK_CARDINALITY'):self.p.capture()

    def test_link_member_drift_refused(self):
        self.link_rows[0][1]['members']=['other.obj'];self.write()
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_LINK_ARCHIVE_IDENTITY'):self.p.capture()

    def test_link_path_escape_refused(self):
        self.link_rows[0][1]['relative']='../archive.a';self.write()
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_LINK_ARCHIVE_PATH'):self.p.capture()

    def test_link_rights_refusal(self):
        self.replace('M01_RUNTIME_RIGHTS_CONTINUITY','toolArchiveHashes',False)
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_LINK_RIGHTS_CONTINUITY'):self.p.capture()

    def test_link_static_config_refusal(self):
        self.replace('M01_BUILD_CONFIG','staticExecutableLink',False)
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_LINK_BUILD_CONFIG'):self.p.capture()

    def test_link_recipe_drift_refused(self):
        self.p.capture()
        self.recipe.write_bytes(self.recipe.read_bytes()+b'\n# changed')
        with self.assertRaisesRegex(RuntimeError,'RUNTIME_PROVENANCE_DRIFT'):self.p.verify()

if __name__=='__main__': unittest.main(verbosity=2)
