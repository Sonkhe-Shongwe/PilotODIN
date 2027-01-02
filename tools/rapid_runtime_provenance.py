"""Same-job static runtime provenance, bound to existing admitted command evidence.
No acquisition, dispatch, restore, redistribution or new qualification authority.
"""
import json
import os
import re
from pathlib import Path

from rapid_component_capture import stamp, canonical, require

ASSETS = {
    'llvm': (190692164, '89853ceeae5863c9e69b13576d0da910b586aff5b250a3a4c2951cd71b497158'),
    'cmake': (50377806, 'cf35a516c4f5f4646b301e51c8e24b168cc012c3b1453b8f675303b54eb0ef45'),
    'ninja': (291570, '07fc8261b42b20e71d1720b39068c2e14ffcee6396b76fb7a795fb460b78dc65'),
}
SOURCE = {'commit':'2924a0e26b10f75e3f970443d5fca204cea4cae1',
          'tree':'d3499e6b37c06b7ab0ec4dbf38dec1a9f20ac1d7',
          'overlay':'8905b1a233cbd01cd31bec30b39e67cc09c49a71',
          'postimages':['8237806250c706db532171b97aa1f8882653d25f','b23a4481ffb197bf39e54f56250ba20c57428588'],
          'changed':['ggml/src/ggml-backend-dl.cpp','ggml/src/ggml-backend-reg.cpp']}
TC = 'llvm/llvm-mingw-20261202-ucrt-x86_64/bin/'
TOOLS = {'cmake.exe':'cmake/cmake-4.2.0-windows-x86_64/bin/cmake.exe',
         'ninja.exe':'ninja/ninja.exe',
         'x86_64-w64-mingw32-clang.exe':TC+'x86_64-w64-mingw32-clang.exe',
         'x86_64-w64-mingw32-clang++.exe':TC+'x86_64-w64-mingw32-clang++.exe',
         'llvm-readobj.exe':TC+'llvm-readobj.exe'}
LABELS = {'M01_HOST','M01_CACHED_IMAGE','M01_ASSET','M01_SOURCE','M01_TOOL_ID',
          'M01_BUILD_CONTAINER_CONFIG','M01_BUILD_CONTAINER_EXIT','M01_RUNTIME_PE',
          'M01_HOST_OUTPUT','M01_RUNTIME_QUALIFICATION','M01_SETTLEMENT'}


def parse_log(body, output, tools):
    require(isinstance(body, bytes) and 0 < len(body) <= 64*1024**2, 'RUNTIME_LOG_BOUND')
    rows = {name:[] for name in LABELS}
    terminal = 0
    for line in body.decode('utf-8', errors='strict').splitlines():
        if line == 'M01_RUNTIME_SAME_JOB_HANDOFF_READY':
            terminal += 1
        name, sep, value = line.partition(' ')
        if name in rows:
            require(bool(sep) and len(value) <= 65536, 'RUNTIME_LOG_MARKER')
            row = json.loads(value)
            require(type(row) is dict, 'RUNTIME_LOG_SCHEMA')
            rows[name].append(row)
            require(len(rows[name]) <= 5, 'RUNTIME_LOG_DUPLICATE')
    def one(name):
        require(len(rows[name]) == 1, 'RUNTIME_LOG_CARDINALITY_'+name)
        return rows[name][0]
    require(terminal == 1, 'RUNTIME_HANDOFF_MARKER')
    assets = rows['M01_ASSET']
    require(len(assets)==3 and {x.get('name'):(x.get('bytes'),x.get('sha256')) for x in assets}==ASSETS,
            'RUNTIME_ASSET_IDENTITY')
    require(one('M01_SOURCE')==SOURCE, 'RUNTIME_SOURCE_IDENTITY')
    observed = rows['M01_TOOL_ID']
    require(len(observed)==5 and set(tools)==set(TOOLS) and
            {x.get('name'):x.get('sha256') for x in observed}=={k:v['sha256'] for k,v in tools.items()},
            'RUNTIME_TOOL_IDENTITY')
    host, image = one('M01_HOST'), one('M01_CACHED_IMAGE')
    require(host.get('build')=='20348' and host.get('localDaemon') is True and
            type(host.get('activeWindowsLicenses')) is int and host['activeWindowsLicenses']>=1 and
            host.get('platform') in ('windows|x86_64','windows|amd64'), 'RUNTIME_HOST')
    require(image.get('repoDigestMatch') is True and image.get('os')=='windows' and
            image.get('arch')=='amd64' and re.fullmatch(r'sha256:[0-9a-f]{64}',image.get('imageId','')) and
            re.fullmatch(r'10\.0\.20348\.[0-9]+',image.get('osVersion','')), 'RUNTIME_IMAGE')
    cfg, exit = one('M01_BUILD_CONTAINER_CONFIG'), one('M01_BUILD_CONTAINER_EXIT')
    require(all(cfg.get(k) is True for k in ('image','isolation','network','mountExact')) and
            cfg.get('mountCount')==1 and cfg.get('portCount')==0 and cfg.get('publishAll') is False and
            exit.get('startExit')==0 and exit.get('exit')==0 and exit.get('status')=='exited' and
            exit.get('network')=='none', 'RUNTIME_CONTAINER')
    pe, observed_output = one('M01_RUNTIME_PE'), one('M01_HOST_OUTPUT')
    require(pe.get('machine')=='AMD64' and
            all({k:row.get(k) for k in ('bytes','sha256')}==output for row in (pe,observed_output)) and
            observed_output.get('retainedOutsideRunner') is False, 'RUNTIME_OUTPUT_IDENTITY')
    qa, settled = one('M01_RUNTIME_QUALIFICATION'), one('M01_SETTLEMENT')
    require(qa.get('sha256')==output['sha256'] and all(qa.get(k) is True for k in
            ('inertControl','version','missingModelRefused','allModuleEventsReconciled','noModel','normalTrustUnchanged')) and
            qa.get('noRetainedBinary') is False, 'RUNTIME_QUALIFICATION')
    require(settled.get('remaining')==0 and settled.get('ownedScratchRemoved') is False and
            all(settled.get(k) is True for k in ('retainedForSameJobConsumer','noPull','noArtifactUpload')),
            'RUNTIME_SETTLEMENT')
    return {'assets':ASSETS,'source':SOURCE,'tools':tools,'host':host,'image':image,
            'container':cfg,'output':output,'qualification':qa,'settlement':settled}



def link_closure(body, recipe, root, runtime):
    """Recheck the retained link inputs against the pinned recipe and actual log.

    This is same-job evidence, not an independent licence or cache admission.
    The recipe already verifies archive membership; here bind that exact list
    and each retained archive's bytes to the at-use provenance witness.
    """
    require(isinstance(recipe, bytes) and 0 < len(recipe) <= 512*1024,
            'RUNTIME_RECIPE_BOUND')
    text=recipe.decode('utf-8-sig', errors='strict')
    declarations=re.findall(r"(?m)^  \$expectedArchives=ConvertFrom-Json -InputObject '(\[[^\r\n]+\])'\r?$", text)
    require(len(declarations)==1, 'RUNTIME_LINK_RECIPE')
    expected=json.loads(declarations[0])
    require(type(expected) is list and len(expected)==18, 'RUNTIME_LINK_RECIPE')
    def hex64(x):
        return isinstance(x,str) and re.fullmatch(r'[a-f0-9]{64}',x) is not None
    def relpath(x):
        return (isinstance(x,str) and len(x)<=256 and x.endswith('.a') and
                all(p not in ('','.','..') and re.fullmatch(r'[A-Za-z0-9_.+-]+',p)
                    for p in x.split('/')))
    def members_ok(xs,n):
        return (type(xs) is list and type(n) is int and 0<n<=1000 and
                len(xs)==n and all(isinstance(x,str) and 0<len(x)<=256
                and re.fullmatch(r'[A-Za-z0-9_.+-]+',x) for x in xs)
                and len(set(xs))==n)
    reviewed={}
    for row in expected:
        require(type(row) is dict and set(row)=={'relative','memberCount','members','sha256'}
                and relpath(row['relative']) and members_ok(row['members'],row['memberCount'])
                and (row['sha256'] is None or hex64(row['sha256']))
                and row['relative'].casefold() not in reviewed,'RUNTIME_LINK_RECIPE')
        reviewed[row['relative'].casefold()]=row
    require(sum(x['sha256'] is not None for x in reviewed.values())==6,'RUNTIME_LINK_RECIPE')
    labels={'M01_B4_LINK_ARCHIVE','M01_B4_LINK_EVIDENCE','M01_RUNTIME_RIGHTS_CONTINUITY',
            'M01_BUILD_CONFIG','M01_COMPILE_DATABASE','M01_WINDOWS_API_CONFIG',
            'M01_PE_IMPORT_DISPOSITION','M01_RUNTIME_PE'}
    rows={k:[] for k in labels}
    for line in body.decode('utf-8',errors='strict').splitlines():
        label,sep,value=line.partition(' ')
        if label not in rows:
            continue
        require(bool(sep) and len(value)<=65536,'RUNTIME_LINK_MARKER')
        row=json.loads(value)
        require(type(row) is dict,'RUNTIME_LINK_MARKER')
        rows[label].append(row)
        require(len(rows[label])<=(18 if label=='M01_B4_LINK_ARCHIVE' else 1),
                'RUNTIME_LINK_CARDINALITY')
    def one(label):
        require(len(rows[label])==1,'RUNTIME_LINK_CARDINALITY_'+label)
        return rows[label][0]
    rights=one('M01_RUNTIME_RIGHTS_CONTINUITY')
    require(rights=={'archiveFamilies':18,'exactMemberLists':True,'toolArchiveHashes':True},
            'RUNTIME_LINK_RIGHTS_CONTINUITY')
    cfg=one('M01_BUILD_CONFIG')
    require(type(cfg.get('requiredFlags')) is int and cfg['requiredFlags']>0 and
            cfg.get('patchedUnits')==2 and cfg.get('cpu')=='x86-64 generic' and
            cfg.get('static') is True and cfg.get('staticExecutableLink') is True and
            cfg.get('openmp') is False and cfg.get('dynamicBackend') is False,
            'RUNTIME_LINK_BUILD_CONFIG')
    db=one('M01_COMPILE_DATABASE')
    require(type(db.get('rows')) is int and db['rows']>0 and db.get('reg')==1 and
            db.get('dl')==1 and db.get('badDefinitions')==0 and db.get('invalidRows')==0,
            'RUNTIME_LINK_COMPILE_DATABASE')
    api=one('M01_WINDOWS_API_CONFIG')
    require(api.get('badTarget')==0 and api.get('hits')=={
            'ggml/src/ggml-backend-reg.cpp':1,'ggml/src/ggml-backend-dl.cpp':1,
            'vendor/cpp-httplib/httplib.cpp':1},'RUNTIME_LINK_API_CONFIG')
    imports=one('M01_PE_IMPORT_DISPOSITION')
    pe=one('M01_RUNTIME_PE')
    require(type(pe.get('imports')) is list and len(pe['imports'])>0 and
            imports.get('importCount')==len(pe['imports']) and imports.get('unexpected')==[],
            'RUNTIME_LINK_PE_IMPORTS')
    summary=one('M01_B4_LINK_EVIDENCE')
    require(summary.get('archives')==18 and summary.get('unresolved')==0 and
            type(summary.get('memberRecords')) is int and
            sum(x['memberCount'] for x in reviewed.values())<=summary['memberRecords']<=10000 and
            type(summary.get('mapBytes')) is int and summary['mapBytes']>0 and
            hex64(summary.get('mapSha256')) and summary.get('completeNoticeClosure') is False,
            'RUNTIME_LINK_SUMMARY')
    archives=rows['M01_B4_LINK_ARCHIVE']
    require(len(archives)==18,'RUNTIME_LINK_ARCHIVE_COUNT')
    seen=set()
    files=[]
    for row in archives:
        rel=row.get('relative')
        require(relpath(rel) and rel.casefold() not in seen and rel.casefold() in reviewed,
                'RUNTIME_LINK_ARCHIVE_PATH')
        old=reviewed[rel.casefold()]
        seen.add(rel.casefold())
        kind='toolchain' if old['sha256'] is not None else 'build'
        require(rel==old['relative'] and row.get('kind')==kind and
                row.get('reason')=='verified_members' and row.get('missing')==[] and
                row.get('candidateCount')==1 and type(row.get('tableCount')) is int and
                row['tableCount']>=old['memberCount'] and
                row.get('memberCount')==old['memberCount'] and row.get('members')==old['members'] and
                hex64(row.get('sha256')) and (kind=='build' or row['sha256']==old['sha256']),
                'RUNTIME_LINK_ARCHIVE_IDENTITY')
        parent=runtime/('llvm/llvm-mingw-20261202-ucrt-x86_64' if kind=='toolchain' else 'build')
        observed=stamp(root,parent/rel)
        require(observed['sha256']==row['sha256'],'RUNTIME_LINK_ARCHIVE_DRIFT')
        files.append(observed)
    map_file=stamp(root,runtime/'llama-server.map')
    require(map_file['bytes']==summary['mapBytes'] and map_file['sha256']==summary['mapSha256'],
            'RUNTIME_LINK_MAP_DRIFT')
    return {'archiveFamilies':18,'toolArchives':6,'archiveFiles':sorted(files,key=lambda x:x['path']),
            'linkMap':map_file,'config':cfg,'compileDatabase':db,'windowsApi':api,
            'peImports':imports,'rightsContinuity':rights,'completeNoticeClosure':False}


class RuntimeProvenance:
    def __init__(self, runner, work, runtime, log, output, recipe):
        self.runner,self.work,self.runtime,self.log=map(Path,(runner,work,runtime,log))
        require(self.work.parent==self.runner and self.runtime.parent==self.runner and
                self.log.parent==self.work, 'RUNTIME_PROVENANCE_SCOPE')
        self.recipe=Path(recipe)
        require(self.recipe.parts[-3:]==('qa','p4_production_kit','assembly_runtime.ps1'),
                'RUNTIME_RECIPE_SCOPE')
        self.output=dict(output)
        self.path=self.work/'runtime-provenance.json'
        self.initial=None

    def observe(self):
        log_stamp=stamp(self.runner,self.log)
        require(log_stamp['bytes']<=64*1024**2, 'RUNTIME_LOG_BOUND')
        body=self.log.read_bytes()
        require(stamp(self.runner,self.log)==log_stamp, 'RUNTIME_LOG_DRIFT')
        tools={k:stamp(self.runner,self.runtime/v) for k,v in TOOLS.items()}
        output=stamp(self.runner,self.runtime/'build/bin/llama-server.exe')
        require({k:output[k] for k in ('bytes','sha256')}==self.output, 'RUNTIME_OUTPUT_DRIFT')
        evidence=parse_log(body,self.output,tools)
        recipe_stamp=stamp(self.runner,self.recipe)
        require(recipe_stamp['bytes']<=512*1024,'RUNTIME_RECIPE_BOUND')
        recipe_body=self.recipe.read_bytes()
        require(stamp(self.runner,self.recipe)==recipe_stamp,'RUNTIME_RECIPE_DRIFT')
        evidence['linkClosure']=link_closure(body,recipe_body,self.runner,self.runtime)
        evidence['recipe']=recipe_stamp
        return {'schema':1,'scope':'STATIC_RUNTIME_SAME_JOB_PROVENANCE_ONLY',
                'commandLog':log_stamp,'evidence':evidence,
                'runtimeToolchainQualified':False,'componentReuseAdmitted':False}

    def capture(self):
        require(self.initial is None, 'RUNTIME_PROVENANCE_ORDER')
        data=canonical(self.observe())
        require(len(data)<=65536, 'RUNTIME_PROVENANCE_BOUND')
        with self.path.open('xb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        self.initial=data
        return self.path

    def verify(self):
        require(self.initial is not None, 'RUNTIME_PROVENANCE_MISSING')
        stamp(self.runner,self.path)
        require(self.path.read_bytes()==self.initial==canonical(self.observe()), 'RUNTIME_PROVENANCE_DRIFT')
        return True

    def verify_retained(self, capture):
        """Observe runtime and linker inputs anew after the producer process has exited."""
        from rapid_component_capture import read_receipt
        require(capture.local_projection=='consumer' and capture.work!=self.work,
                'RUNTIME_RESTORE_SCOPE')
        expected, receipt=read_receipt(self.runner,self.path,65536)
        require(capture.verify_output('runtime',self.path,{k:receipt[k] for k in ('bytes','sha256')}) and
                canonical(expected)==canonical(self.observe()),'RUNTIME_RESTORED_PROVENANCE_DRIFT')
        return True
