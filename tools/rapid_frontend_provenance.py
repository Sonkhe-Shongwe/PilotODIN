"""Scoped same-job frontend input/output provenance; never admits reuse."""
import base64
import hashlib
import json
import os
import re
import zipfile
from pathlib import Path
from rapid_component_capture import stamp, canonical, require

NODE_PREFIX = 'node-v22.23.5-win-x64'
TOOL_FILES = ('node.exe', 'node_modules/npm/bin/npm-cli.js')
LIMIT = 64 * 1024**2


def bounded_read(root, path, limit=LIMIT):
    row = stamp(root, path)
    require(row['bytes'] <= limit, 'FRONTEND_PROVENANCE_BOUND')
    body = path.read_bytes()
    require(hashlib.sha256(body).hexdigest() == row['sha256'] and stamp(root, path) == row,
            'FRONTEND_PROVENANCE_DRIFT')
    return row, body


def archive_evidence(root, frontend, plan):
    npm = plan['npm']
    node, rows = npm['node'], npm['rows']
    require(len(rows) == 30 and len({r['id'] for r in rows}) == 30, 'FRONTEND_PACKAGE_COUNT')
    expected = {}
    def add(name, size, algorithm, digest):
        require(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9@_.-]+', name)
                and name not in ('.', '..') and name.casefold() not in {x.casefold() for x in expected}
                and type(size) is int and 0 < size <= 512*1024**2
                and re.fullmatch(r'[a-f0-9]{'+str(64 if algorithm=='sha256' else 128)+r'}',digest),
                'FRONTEND_ARCHIVE_SCOPE')
        expected[name] = {'filename': name, 'bytes': size, algorithm: digest}
    add(node['id'], node['bytes'], 'sha256', node['sha256'])
    for row in rows:
        sri = row['integrity']
        require(sri.startswith('sha512-'), 'FRONTEND_PACKAGE_INTEGRITY')
        add(row['filename'], row['bytes'], 'sha512', base64.b64decode(sri[7:], validate=True).hex())
    archives = frontend / 'archives'
    require({p.name for p in archives.iterdir()} == set(expected), 'FRONTEND_ARCHIVE_INVENTORY')
    observed = {}
    for name, expected_row in expected.items():
        p = archives/name
        before = stamp(root, p)
        require(before['bytes'] == expected_row['bytes'], 'FRONTEND_ARCHIVE_IDENTITY')
        if 'sha512' in expected_row:
            with p.open('rb') as f:
                digest = hashlib.file_digest(f,'sha512').hexdigest()
            require(digest == expected_row['sha512'], 'FRONTEND_ARCHIVE_IDENTITY')
        else:
            require(before['sha256'] == expected_row['sha256'], 'FRONTEND_ARCHIVE_IDENTITY')
        require(stamp(root,p) == before,'FRONTEND_ARCHIVE_DRIFT')
        observed[name] = before
    # Independently compare actual selected extracted executables/scripts with
    # their exact member bytes in the admitted Node archive.
    tools = {}
    archive = archives/node['id']
    with zipfile.ZipFile(archive) as z:
        for rel in TOOL_FILES:
            member = NODE_PREFIX+'/'+rel
            matches = [x for x in z.infolist() if x.filename.casefold()==member.casefold()]
            require(len(matches)==1 and matches[0].filename==member and
                    0<matches[0].file_size<=512*1024**2,'FRONTEND_NODE_MEMBER')
            tool = stamp(root,frontend/'node'/member)
            with z.open(matches[0]) as stream:
                digest = hashlib.file_digest(stream,'sha256').hexdigest()
            require(tool['bytes']==matches[0].file_size and tool['sha256']==digest,'FRONTEND_TOOL_IDENTITY')
            tools[rel]=tool
    require(stamp(root,archive)==observed[node['id']],'FRONTEND_ARCHIVE_DRIFT')
    return expected, observed, tools


def parse_log(body, expected, package_ids, candidate, output):
    rows = {k: [] for k in ('FRONTEND_INPUT','FRONTEND_NOTICE','FRONTEND_BUILD','FRONTEND_RESULT')}
    for line in body.decode('utf-8',errors='strict').splitlines():
        name, sep, data = line.partition(' ')
        if name in rows:
            require(bool(sep) and len(data)<=1024**2,'FRONTEND_LOG_MARKER')
            value=json.loads(data)
            require(type(value) is dict,'FRONTEND_LOG_SCHEMA')
            rows[name].append(value)
            require(len(rows[name])<=64,'FRONTEND_LOG_CARDINALITY')
    inputs=rows['FRONTEND_INPUT']
    require(len(inputs)==len(expected) and {x.get('filename'):x for x in inputs}==expected,
            'FRONTEND_LOG_INPUT_IDENTITY')
    notices=rows['FRONTEND_NOTICE']
    require(len(notices)==len(package_ids) and {x.get('package') for x in notices}==package_ids and
            all(type(x.get('files')) is dict and all(isinstance(k,str) and re.fullmatch(r'[a-f0-9]{64}',v)
                for k,v in x['files'].items()) for x in notices),'FRONTEND_LOG_NOTICE_IDENTITY')
    require(rows['FRONTEND_BUILD']==[output] and output['scope']=='RELEASE_FRONTEND_ONLY',
            'FRONTEND_LOG_OUTPUT_IDENTITY')
    require(rows['FRONTEND_RESULT']==[
        {'status':'CLOSE_CONTRACT_PASS','source':candidate},
        {'status':'FRONTEND_SAME_JOB_HANDOFF_READY','scratch':'RETAINED_FOR_CONSUMER','retained':True,'native_shell':False}
    ],'FRONTEND_HANDOFF')
    return {'inputCount':len(inputs),'noticeCount':len(notices),'noticeManifestSha256':hashlib.sha256(canonical(notices)).hexdigest(),
            'outputReceiptSha256':hashlib.sha256(canonical(output)).hexdigest()}


class FrontendProvenance:
    def __init__(self, runner, work, frontend, plan, log, candidate, output):
        self.runner,self.work,self.frontend,self.plan,self.log=map(Path,(runner,work,frontend,plan,log))
        require(self.work.parent==self.runner and self.frontend.parent==self.runner and
                self.log.parent==self.work and re.fullmatch(r'[a-f0-9]{40}',candidate),'FRONTEND_PROVENANCE_SCOPE')
        self.candidate=candidate
        self.output=json.loads(canonical(output))
        self.path=self.work/'frontend-provenance.json'
        self.initial=None

    def observe(self):
        plan_stamp,body=bounded_read(self.runner,self.plan,4*1024**2)
        plan=json.loads(body)
        log_stamp,log=bounded_read(self.runner,self.log)
        expected,archives,tools=archive_evidence(self.runner,self.frontend,plan)
        result=parse_log(log,expected,{r['id'] for r in plan['npm']['rows']},self.candidate,self.output)
        return {'schema':1,'scope':'FRONTEND_SAME_JOB_PROVENANCE_ONLY','candidate':self.candidate,
                'plan':plan_stamp,'commandLog':log_stamp,'archives':archives,'tools':tools,'evidence':result,
                'componentReuseAdmitted':False,'frontendToolchainQualified':False}

    def capture(self):
        require(self.initial is None,'FRONTEND_PROVENANCE_ORDER')
        body=canonical(self.observe())
        require(len(body)<=65536,'FRONTEND_PROVENANCE_BOUND')
        with self.path.open('xb') as f:
            f.write(body);f.flush();os.fsync(f.fileno())
        self.initial=body
        return self.path

    def verify(self):
        require(self.initial is not None,'FRONTEND_PROVENANCE_MISSING')
        _,body=bounded_read(self.runner,self.path,65536)
        require(body==self.initial==canonical(self.observe()),'FRONTEND_PROVENANCE_DRIFT')
        return True
