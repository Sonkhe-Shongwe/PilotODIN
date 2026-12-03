"""Held WSL synthetic candidate validation; source preparation only.
No hosted impersonation, acquisition, product promotion or publication.
"""
import fcntl
import hashlib
import json
import os
import pathlib
import platform
import pwd
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import types
import zipfile
import io
import tarfile
from email.parser import BytesParser
from pathlib import Path

P = pathlib.Path
ROOT = P(__file__).resolve().parents[1]
OP = "P4-WSL-V21-LINUX-VALIDATION-20261203-R1"
GCC_OP = "P4-WSL-V21-PILLOW-WHEEL-APP-GCC-20261202"
FAILED_OP = "P4-WSL-V21-PILLOW-WHEEL-APP-CONTINUATION-20261202"
PREVIOUS_OP = "P4-WSL-V21-PILLOW-WHEEL-APP-20261202"
HELD = False
ACTIVE_STAGE = "preflight"
ACTIVATION = ("docs/WSL_V21_LINUX_VALIDATION_BINDING_R1_2026-12-03.json", "16e9db62f0be17b87c33cfe1ae1883296d9e86ca")
EXCLUDED = {"ax_compare_version.m4", "xcb_util_common.m4", "xcb_util_m4_with_include_path.m4"}
PINS = {
    "readiness": ("tools/wsl_pillow_wheel_readiness.py","4cc32bf577bf2eae668b73a5b4713c2c6b78d095"),
    "controller": ("tools/wsl_pillow_wheel_controller.py","98f9ef0b6a2b0bf86380fabe72d85454ead242d1"),
    "review": ("tools/wsl_pillow_wheel_review.py","c8c03112c44b3565c048e55ab58dbb8e72cf705b"),
}
NOTICE = ("docs/WSL_V21_PILLOW_NATIVE_NOTICE_RECOVERY_RESULT_2026-12-02.json","9a85cca099f41b07d869879d22f2f47f12126397")
READINESS = ("docs/WSL_V21_PILLOW_WHEEL_READINESS_RESULT_2026-12-02.json","1314b93229dd73ddae8cbcefd1b598986554ff14")
FEATURE_PROBE = "import os,sys,pathlib,ctypes\nfrom PIL import features\nrequired=['jpg','zlib','freetype2','libtiff','littlecms2','webp','jpg_2000','avif','raqm','fribidi','harfbuzz']\nif os.name!='nt': required.append('xcb')\nif not all(features.check(x) for x in required) or features.check('libimagequant') or features.version('freetype2')!='2.15.0':\n    raise RuntimeError('Pillow feature or FreeType mismatch')\nroot=pathlib.Path(sys.prefix).resolve()\nlibs=[p for p in root.rglob('*') if p.is_file() and 'brotlidec' in p.name.lower() and (p.suffix.lower()=='.dll' if os.name=='nt' else '.so' in p.name)]\nif len(libs)!=1: raise RuntimeError('Brotli decoder not unique')\nlib=libs[0].resolve()\nif os.name=='nt':\n    k=ctypes.WinDLL('kernel32',use_last_error=True)\n    k.GetModuleHandleW.argtypes=[ctypes.c_wchar_p]\n    k.GetModuleHandleW.restype=ctypes.c_void_p\n    if not k.GetModuleHandleW(str(lib)): raise RuntimeError('Brotli decoder not loaded from wheel')\nelse:\n    if not any(line.rstrip().endswith(str(lib)) for line in pathlib.Path('/proc/self/maps').read_text().splitlines()):\n        raise RuntimeError('Brotli decoder not loaded from wheel')\ndecoder=ctypes.CDLL(str(lib))\ndecoder.BrotliDecoderVersion.restype=ctypes.c_uint32\nif decoder.BrotliDecoderVersion()!=((1<<24)|(2<<12)|1): raise RuntimeError('Brotli decoder version mismatch')\nprint('C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK')\n"
INVENTORY = """import hashlib,importlib.metadata as m,json,pathlib,re,sys,sysconfig
prefix=pathlib.Path(sys.prefix).resolve()
site=pathlib.Path(sysconfig.get_path('purelib')).resolve()
if prefix!=pathlib.Path(sys.argv[1]) or pathlib.Path(sys.base_prefix).resolve()!=pathlib.Path(sys.argv[2]) or not site.is_relative_to(prefix):
    raise RuntimeError('environment origin')
rows=[]
for d in m.distributions(path=[str(site)]):
    paths=[f for f in d.files or [] if re.fullmatch(r'[^/]+\\.dist-info/METADATA',str(f))]
    if len(paths)!=1: raise RuntimeError('metadata identity')
    p=pathlib.Path(d.locate_file(paths[0])).resolve(strict=True)
    if not p.is_relative_to(site) or p.stat().st_size>2097152: raise RuntimeError('metadata origin')
    rows.append([d.metadata['Name'],d.version,hashlib.sha256(p.read_bytes()).hexdigest()])
print(json.dumps(rows))"""
BOOTSTRAP = "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('pip',run_name='__main__')"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(pair):
    rel, pin = pair
    p = ROOT / rel
    need(p.resolve()==p and p.is_file() and p.stat().st_size<=2*1024**2,"SOURCE_PATH")
    raw=p.read_bytes().replace(b"\r\n",b"\n")
    need(blob(raw)==pin,"SOURCE_PIN")
    return raw


def module(key):
    m=types.ModuleType("held_"+key)
    m.__file__=str(ROOT/PINS[key][0])
    exec(compile(pinned(PINS[key]),m.__file__,"exec"),m.__dict__)
    return m


class Run:
    """Fixed orchestration calls only; private bounded stdout/stderr and receipts."""
    def __init__(self, root, write, review):
        self.review=review
        self.root=root
        self.write=write
        self.deadline=time.monotonic()+6000
        self.logs=root/"logs"
        self.logs.mkdir(mode=0o700)

    def budget(self):
        remaining=self.deadline-time.monotonic()
        need(remaining>0 and shutil.disk_usage(self.root).free>=8*1024**3,"BATCH_BOUNDS")
        return remaining

    def record(self,path,obj):
        self.write(path,(json.dumps(obj,sort_keys=True)+"\n").encode())

    def run(self,label,argv,cwd,env,seconds):
        need(label.isascii() and label.isidentifier() and cwd.resolve()==cwd and
             cwd.is_relative_to(self.root),"COMMAND_SCOPE")
        global ACTIVE_STAGE
        ACTIVE_STAGE=label
        print(json.dumps({"operation":OP,"stage":label,"status":"START"},sort_keys=True),flush=True)
        argv=tuple(map(str,argv))
        need(P(argv[0]).is_absolute(),"COMMAND_EXECUTABLE")
        end=time.monotonic()+min(seconds,self.budget())
        cap=64*1024**2
        self.record(self.logs/(label+".issued.json"),{"label":label,"argv_sha256":sha(json.dumps(argv).encode())})
        out,err=(self.logs/(label+x) for x in (".out",".err"))
        failed=None
        code=None
        with out.open("xb") as o,err.open("xb") as e:
            try:
                code=self.review.bounded_command(argv,cwd,env,o,e,cap,end,self.budget)
            except BaseException as exc:
                reason=str(exc)
                failed=reason if re.fullmatch(r"[A-Z0-9_]+",reason) else type(exc).__name__
                e.flush()
                with err.open("rb") as diagnostic:
                    diagnostic.seek(max(0,err.stat().st_size-16384))
                    tail=diagnostic.read(16384).decode("utf-8","replace")
                known=("metadata identity","metadata origin","environment origin","RequiredDependencyException","fatal error:","cannot find","undefined reference","No such file or directory","ModuleNotFoundError","ResolutionImpossible","GLIBC_","not a supported wheel","Permission denied","Killed","unknown revision","ambiguous argument","bad object","dubious ownership","safe.directory")
                print(json.dumps({"operation":OP,"stage":label,"status":"COMMAND_DIAGNOSTIC","stderr_bytes":err.stat().st_size,"known_indicators":[item for item in known if item in tail]},sort_keys=True),flush=True)
                raise
            finally:
                for stream in (o,e):
                    stream.flush()
                    os.fsync(stream.fileno())
                self.record(self.logs/(label+".exit.json"),{"exit":code,"failure":failed})
        print(json.dumps({"operation":OP,"stage":label,"status":"PASS"},sort_keys=True),flush=True)
        return out.read_bytes()


def make_venv(label,root,runtime,pip,pip_row,runner,env,stage):
    root.mkdir(mode=0o700)
    exe=runtime/"bin/python3.11"
    venv=root/"venv"
    runner.run(label+"_venv",[exe,"-I","-B","-m","venv","--without-pip","--copies",venv],root,env,90)
    python=venv/"bin/python"
    need(python.resolve().is_relative_to(venv) and python.is_file(),"VENV_PYTHON")
    def inventory(tag):
        data=runner.run(label+"_"+tag,[python,"-I","-B","-c",INVENTORY,venv,runtime],root,env,30)
        return json.loads(data)
    need(inventory("empty")==[],"VENV_NOT_EMPTY")
    lock=root/"pip.lock"
    runner.write(lock,("pip==26.3 --hash=sha256:"+pip_row["sha256"]+"\n").encode())
    stage.file_digest(pip,pip_row)
    runner.run(label+"_pip",[python,"-I","-B","-c",BOOTSTRAP,pip,
        "--isolated","--disable-pip-version-check","--no-input","--keyring-provider","disabled",
        "install","--no-index","--only-binary=:all:","--require-hashes","--no-deps",
        "--no-cache-dir","--find-links",pip.parent,"-r",lock],root,env,120)
    return python,inventory



BINDING = ("docs/P4_PERSISTENT_CORRECTIVE_BINDING_2026-12-01.json","59cca2148167d6a9b5f2cb1e20a574252d2ef8c5")
APP_RESULT = ("docs/WSL_V21_PILLOW_RETAINED_WHEEL_APP_RESULT_2026-12-03.json","762e3ab864c9631fef6899851dadcb8869c7c571")
APP_WORKER = ("tools/wsl_pillow_retained_wheel_continuation.py","1f9da98e97cfd29d0af7461f4d833e79d85a3264")
RECEIPT = ("tools/wsl_persistent_linux_receipt_r1.py","28140697d9a4701d03945b466bcd5c77be023853")
TARGET = "c3878a1de50d985345991e05ff0c4bd289506de1"
TREE = "65e529e6cb63b18afd31593574a170c7c9ce339c"
HARNESS = "da35086aedade7c6d8be7c1872ebe9c84613c773"
HARNESS_TREE = "82a3c4ab332c9c20bec31faefdb5326af0582933"
NATIVE_PROBE = "\nimport ctypes, hashlib, importlib.metadata as metadata, json, os, pathlib, sys\nfrom importlib import util\ndef marker(stage):\n    print('C5_NATIVE_STAGE '+stage, file=sys.stderr, flush=True)\nmarker('PREIMPORT_PATH')\nspec = util.find_spec(\"pypdfium2_raw\")\nif spec is None or spec.origin is None: raise RuntimeError(\"native package absent\")\npre = pathlib.Path(spec.origin).parent / pathlib.Path(sys.argv[1]).name\npre = pre.resolve(strict=True)\nif not pre.is_relative_to(pathlib.Path(sys.prefix).resolve()) or pre.stat().st_size != int(sys.argv[4]):\n    raise RuntimeError(\"native path/size mismatch before import\")\nmarker('PREIMPORT_HASH')\nwith pre.open(\"rb\") as stream:\n    if hashlib.file_digest(stream, \"sha256\").hexdigest() != sys.argv[3]:\n        raise RuntimeError(\"native digest mismatch before import\")\nmarker('TEST_GATE_IMPORT')\nsys.path.insert(0, sys.argv[2])\nfrom tools.pdf_test_inspection import require_pdfium\nrequire_pdfium()\nmarker('PACKAGE_IMPORT')\nimport pypdfium2\nimport pypdfium2_raw\npath = pathlib.Path(pypdfium2_raw.__file__).parent / pathlib.Path(__import__('sys').argv[1]).name\npath = path.resolve(strict=True)\nmarker('LOADER_MAPPING')\nif os.name == 'nt':\n    kernel = ctypes.WinDLL('kernel32', use_last_error=True)\n    handle = kernel.GetModuleHandleW\n    handle.argtypes = [ctypes.c_wchar_p]\n    handle.restype = ctypes.c_void_p\n    module = handle(str(path))\n    if not module: raise RuntimeError('native member not loaded')\n    getname = kernel.GetModuleFileNameW\n    getname.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]\n    getname.restype = ctypes.c_uint32\n    buf = ctypes.create_unicode_buffer(32768)\n    size = getname(module, buf, len(buf))\n    if not 0 < size < len(buf): raise RuntimeError('loader path unavailable')\n    loaded = pathlib.Path(buf.value).resolve(strict=True) == path\nelse:\n    loaded = False\n    for line in pathlib.Path('/proc/self/maps').read_text().splitlines():\n        parts = line.split(None, 5)\n        if len(parts) == 6 and parts[5].startswith('/') and not parts[5].endswith(' (deleted)'):\n            if pathlib.Path(parts[5]).resolve() == path: loaded = True\nmarker('POSTIMPORT_HASH')\nwith path.open('rb') as f:\n    sha = hashlib.file_digest(f, 'sha256').hexdigest()\nprint(json.dumps({'loaded': loaded, 'sha256': sha, 'bytes': path.stat().st_size,\n                  'inside_venv': path.is_relative_to(pathlib.Path(__import__('sys').prefix).resolve()),\n                  'version': metadata.version('pypdfium2')}))\n"
COUNTS = [6,9,21,5,8,4]
SMOKE = {"iniconfig","packaging","pillow","pluggy","pygments","pypdfium2","pytest"}
LOCAL_RECEIPT_PLUGIN = "import json\nimport os\nfrom pathlib import Path\nfrom _pytest.subtests import SubtestReport\nfrom qa.c5_managed_dev import pytest_receipt as base\npytest_collection_finish = base.pytest_collection_finish\npytest_collectreport = base.pytest_collectreport\npytest_internalerror = base.pytest_internalerror\n_subtests = {}\ndef pytest_runtest_logreport(report):\n    if isinstance(report, SubtestReport):\n        if report.when != \"call\" or report.outcome != \"passed\" or hasattr(report, \"wasxfail\"):\n            base._errors = True\n            base.pytest_runtest_logreport(report)\n        else:\n            _subtests[report.nodeid] = _subtests.get(report.nodeid, 0) + 1\n        return\n    base.pytest_runtest_logreport(report)\ndef pytest_sessionfinish(session, exitstatus):\n    if set(_subtests) - set(base._collected) or (session.config.option.collectonly and _subtests):\n        base._errors = True\n    base.pytest_sessionfinish(session, exitstatus)\n    with Path(os.environ[\"C5_PDFIUM_TEST_STATUS\"] + \".subtests.json\").open(\"x\", encoding=\"ascii\") as stream:\n        json.dump(_subtests, stream, sort_keys=True)\n"

def fixed_module(pair):
    m=types.ModuleType("held_"+P(pair[0]).stem)
    m.__file__=str(ROOT/pair[0])
    exec(compile(pinned(pair),m.__file__,"exec"),m.__dict__)
    return m

def snapshot(runner, label, commit, tree, count, dst, env):
    """No checkout hooks, fetch, worktree mutation or archive extraction APIs.
    Validate every materialised byte against the exact local Git tree listing.
    """
    git=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","core.fsmonitor=false","-C",str(ROOT)]
    need(runner.run(label+"_tree",git+["rev-parse","--verify",commit+"^{tree}"],runner.root,env,30).decode().strip()==tree,"SOURCE_TREE")
    listing=runner.run(label+"_listing",git+["ls-tree","-r","-z",commit],runner.root,env,30)
    expected={}
    for item in listing.split(b"\0"):
        if not item: continue
        info,name=item.split(b"\t",1)
        mode,kind,digest=info.decode("ascii").split()
        rel=name.decode("utf-8")
        path=P(rel)
        need(kind=="blob" and mode in ("100644","100755") and not path.is_absolute()
             and ".." not in path.parts and rel==path.as_posix() and chr(92) not in rel
             and not any(x==".git" for x in path.parts) and rel not in expected
             and re.fullmatch("[0-9a-f]{40}",digest),"SOURCE_MEMBER")
        expected[rel]=(mode,digest)
    need(len(expected)==count,"SOURCE_COUNT")
    raw=runner.run(label+"_archive",git+["archive","--format=tar",commit],runner.root,env,180)
    dst.mkdir(mode=0o700)
    seen=set()
    total=0
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as archive:
        for member in archive:
            rel=member.name.rstrip("/")
            if member.isdir():
                need(rel and any(x.startswith(rel+"/") for x in expected),"ARCHIVE_DIRECTORY")
                continue
            need(member.isfile() and rel in expected and rel not in seen and 0<=member.size<=8*1024**2,"ARCHIVE_MEMBER")
            data=archive.extractfile(member).read(member.size+1)
            total+=len(data)
            need(total<=64*1024**2 and len(data)==member.size and blob(data)==expected[rel][1],"ARCHIVE_BLOB")
            path=dst/rel
            path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            with path.open("xb") as out: out.write(data)
            path.chmod(0o700 if expected[rel][0]=="100755" else 0o600)
            seen.add(rel)
    need(seen==set(expected),"ARCHIVE_SET")
    return expected

def native_check(python, profile, source, runner, env, label):
    row,=[x for x in profile["wheels"] if x["name"]=="pypdfium2"]
    expected,=row["native"]
    result=json.loads(runner.run(label,[python,"-I","-B","-c",NATIVE_PROBE,expected["path"],source,
                                       expected["sha256"],str(expected["bytes"])],runner.root,env,30))
    need(result=={"loaded":True,"sha256":expected["sha256"],"bytes":expected["bytes"],
                  "inside_venv":True,"version":"5.15.2"},"LOADED_NATIVE_IDENTITY")
    return expected["sha256"]

def verify_pair(python,source,runner,env,selector,selected,co,rd,label,failure_plugin=False):
    global ACTIVE_STAGE
    reports=[]
    for mode in ("COLLECTION","EXECUTION"):
        work=runner.root/(label+"_"+mode.lower())
        work.mkdir(mode=0o700)
        home=work/"home"
        home.mkdir(mode=0o700)
        status=work/"status.json"
        failure=work/"failure.json"
        child=dict(env,HOME=str(home),PILOTODIN_HOME=str(home),TMPDIR=str(work),TEMP=str(work),TMP=str(work),
                   PATH=str(P(python).parent)+":/usr/bin:/bin",
                   PYTHONPATH=os.pathsep.join((str(source),str(runner.root/"receipt-plugin"))),
                   C5_PDFIUM_TEST_STATUS=str(status))
        args=[python,"-B","-m","pytest","-p","no:cacheprovider","-p","c5_local_receipt","--strict-markers","-q"]
        if failure_plugin:
            child["P4_PERSISTENT_FAILURE_WITNESS"]=str(failure)
            args+=["-p","qa.c5_managed_dev.persistent_failure_witness"]
        if mode=="COLLECTION": args.append("--collect-only")
        runner.run(label+"_"+mode.lower(),args+list(selected),source,child,180 if mode=="COLLECTION" else 300)
        if failure_plugin: need(json.loads(rd.read(failure,16384,True))==[],"FAILURE_WITNESS")
        reports.append(json.loads(rd.read(status,4*1024**2,True)))
        subtests=json.loads(rd.read(P(str(status)+".subtests.json"),4*1024**2,True))
        need(type(subtests) is dict and set(subtests)<=set(reports[-1]["collected"])
             and all(type(n) is int and n>0 for n in subtests.values())
             and (mode!="COLLECTION" or not subtests),"SUBTEST_RECEIPT")
    result=co.receipt_pair(*reports,selector,expected=selected)
    runner.record(runner.root/(label+".verified.json"),result)
    return result

def execute():
    global ACTIVE_STAGE
    need(not HELD and ACTIVATION is not None and len(sys.argv)==1,"EXECUTION_BINDING")
    admission=json.loads(pinned(ACTIVATION))
    need(admission["operation"]==OP and admission["status"]=="PREPARED_SINGLE_OWNER_LOCAL_WSL_VALIDATION","EXECUTION_BINDING")
    auth=admission["authority_ref"]
    need(admission["owner_instruction"].encode() in pinned((auth["path"],auth["blob_sha"])),"AUTHORITY_PIN")
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04"
         and platform.machine()=="x86_64" and "microsoft-standard-wsl2" in platform.release().lower()
         and not os.environ.get("GITHUB_ACTIONS"),"WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',P("/etc/os-release").read_text(),re.M),"NOBLE")
    os.umask(0o077)
    sys.dont_write_bytecode=True
    binding=json.loads(pinned(BINDING))
    groups=binding["exact_test_nodes"]
    need(binding["source"]==TARGET and binding["tree"]==TREE and binding["harness"]==HARNESS
         and binding["harness_tree"]==HARNESS_TREE and [len(v) for v in groups.values()]==COUNTS
         and len({n for v in groups.values() for n in v})==53
         and all(n.startswith(k+"::") for k,v in groups.items() for n in v),"TEST_SCOPE")
    evidence=json.loads(pinned(APP_RESULT))
    prior=evidence["events"][-1]
    need(prior["status"]=="WHEEL_AND_LOCKED_PYTHON_GRAPH_PASS" and prior["application_packages"]==49
         and prior["original_native_preserved"] is True and prior["historical_macro_rights"]=="UNRESOLVED","APP_RECEIPT")
    rd,ctl,review=module("readiness"),module("controller"),module("review")
    serial,prep,boot,builder=(rd.module(k) for k in ("serial","prep","bootstrap","builder"))
    retained=fixed_module(APP_WORKER)
    pub=fixed_module(RECEIPT)
    base=ctl.private(P(pwd.getpwuid(os.getuid()).pw_dir)/"PilotODIN-DevBridge-v2")
    app=ctl.private(base/"pillow-wheel-retained-app-20261203")
    need(json.loads(rd.read(app/"complete.json",65536,True))==prior,"APP_TERMINAL_DRIFT")
    runtime=review.runtime_root(base,ctl.private)
    venv=ctl.private(app/"app"/"venv")
    python=venv/"bin/python"
    need(python.is_file() and python.resolve().is_relative_to(venv),"APP_PYTHON")
    lock=base/"stage.lock"
    need(serial.raw(lock,2)==b"1\n","STAGE_LOCK")
    with lock.open("rb") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        need(shutil.disk_usage(base).free>=12*1024**3,"INITIAL_DISK_FLOOR")
        scratch=base/"persistent-linux-validation-20261203-r1"
        need(not os.path.lexists(scratch),"ATTEMPT_EXISTS_NO_REPLAY")
        scratch.mkdir(mode=0o700)
        ctl.write_once(scratch/"reserved.json",json.dumps({"operation":OP,"source":TARGET,"tree":TREE}).encode())
        runner=Run(scratch,ctl.write_once,review)
        for n in ("home","tmp","smoke-house","receipt-plugin"): (scratch/n).mkdir(mode=0o700)
        ctl.write_once(scratch/"receipt-plugin/c5_local_receipt.py",LOCAL_RECEIPT_PLUGIN.encode("utf-8"))
        env={"PATH":str(python.parent)+":/usr/bin:/bin","HOME":str(scratch/"home"),"TMPDIR":str(scratch/"tmp"),
             "LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PILOTODIN_HOME":str(scratch/"home"),
             "PIP_CONFIG_FILE":"/dev/null","PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1",
             "PYTHONNOUSERSITE":"1","PYTHONDONTWRITEBYTECODE":"1","PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1",
             "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_OPTIONAL_LOCKS":"0",
             "GIT_TERMINAL_PROMPT":"0","GIT_ALLOW_PROTOCOL":"file","GIT_NO_LAZY_FETCH":"1","GIT_LFS_SKIP_SMUDGE":"1","GIT_NO_REPLACE_OBJECTS":"1",
             "PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD":"1","NPM_CONFIG_OFFLINE":"true","NPM_CONFIG_IGNORE_SCRIPTS":"true",
             "NPM_CONFIG_AUDIT":"false","NPM_CONFIG_FUND":"false",
             "OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
        # Exact Git objects must already exist; no implicit fetch or checkout.
        harness_source=scratch/"harness"
        candidate=scratch/"candidate"
        hp=snapshot(runner,"harness",HARNESS,HARNESS_TREE,1669,harness_source,env)
        cp=snapshot(runner,"candidate",TARGET,TREE,1872,candidate,env)
        need(all(cp.get(k,(None,None))[1]==v for k,v in binding["source_pins"].items()),"CANDIDATE_PINS")
        # Preserve the original compiled-native graph under the existing stage lock.
        ACTIVE_STAGE="native_custody_before"
        native=ctl.private(base/"pillow-native-build-20261202")
        installed=ctl.private(native/"installed")
        prefix=installed/"pilotodin-x64-linux"
        journal=ctl.private(base/"pillow-native-serial-20261202")
        ready=json.loads(pinned(READINESS))["results"]
        status=serial.raw(installed/"vcpkg/status",8*1024**2)
        prep.verify_native_status(status,serial.parse_status)
        need(json.loads(serial.raw(journal/"native-exit.json",65536))["exit"]==0,"SERIAL_EXIT")
        before=json.loads(serial.raw(journal/"original-installed-witness.json",8*1024**2))
        need(serial.installed_witness(installed,serial.HELPER_PATCHED)[0]==before,"ORIGINAL_FILES")
        serial.verify_cache(native/"downloads")
        projected=prep.native_projection_plan(prefix)
        need(len(projected)==740 and sha(json.dumps(projected).encode())==ready["native_projection"]["result"]["plan_sha256"],"PROJECTION_PIN")
        ACTIVE_STAGE="retained_app_custody"
        pinned_dir=ctl.private(base/"reviewed-inputs")
        files=set(boot.PINS)|{"qa/__init__.py","qa/c5_managed_dev/__init__.py"}
        dirs={str(p) for n in files for p in P(n).parents if p!=P(".")}
        for p in pinned_dir.rglob("*"):
            rel=str(p.relative_to(pinned_dir))
            need(rel in files or rel in dirs,"UNREVIEWED_VERIFIER_FILE")
            if rel in dirs: ctl.private(p)
            else:
                data=serial.raw(p,2*1024**2)
                need(blob(data)==boot.PINS[rel] if rel in boot.PINS else not data,"VERIFIER_PIN")
        need(all((pinned_dir/n).is_file() for n in files),"VERIFIER_MISSING")
        need(not any(n=="qa" or n.startswith("qa.") for n in sys.modules),"VERIFIER_PRELOADED")
        sys.path.insert(0,str(pinned_dir))
        from qa.c5_managed_dev import profile_operations as ops,python_stage as stage,validation_coordinator as co,validation_witnesses as witnesses
        need(P(ops.__file__).resolve()==pinned_dir/"qa/c5_managed_dev/profile_operations.py" and
             P(stage.__file__).resolve()==pinned_dir/"qa/c5_managed_dev/python_stage.py","VERIFIER_ORIGIN")
        plan=json.loads(rd.read(pinned_dir/boot.MANIFEST,2*1024**2,True))
        profile,reviewed,rows=boot.rows_for(plan,json.loads(rd.read(pinned_dir/boot.DECISION,2*1024**2,True)))
        original_lock=stage.check_lock(rd.read(pinned_dir/boot.LOCK,2*1024**2,True),profile)
        wheel=prior["wheel"]
        house=ctl.private(app/"app-house")
        retained_dir=ctl.private(base/"pillow-wheel-app-gcc-20261202"/"repaired")
        original=retained_dir/wheel["filename"]
        need(sha(rd.read(original,128*1024**2,True))==wheel["sha256"],"RETAINED_WHEEL_HASH")
        notice_source=base/"pillow-wheel-app-gcc-20261202"/"source/LICENSE"
        notice=rd.read(notice_source,4*1024**2,True)
        need(sha(notice)==wheel["notice_sha256"] and retained.verify_repaired_wheel(original,notice)==wheel,"RETAINED_WHEEL_NOTICE")
        new_lock,new_profile,new_review=ctl.bind_wheel(original,wheel,original_lock,profile,reviewed,prep,ops,stage)
        need(rd.read(app/"application.lock",2*1024**2,True)==new_lock,"APP_LOCK_DRIFT")
        need({p.name for p in house.iterdir()}=={r["filename"] for r in new_profile["wheels"]},"APP_HOUSE_SET")
        for row in new_profile["wheels"]:
            stage.file_digest(house/row["filename"],row)
            ops.verify_staged_archive(house/row["filename"],row,new_review["archives"][row["filename"]])
        pip_row=profile["pip"]
        pip=base/"archives"/pip_row["filename"]
        stage.file_digest(pip,pip_row)
        ops.verify_staged_archive(pip,pip_row,reviewed["archives"][pip_row["filename"]])
        stage.validate_resolution(json.loads(rd.read(app/"app/pip-report.json",8*1024**2,True)),new_profile["wheels"],house)
        # A is fresh, separate minimal smoke environment, no B tests before A passes.
        smoke=[r for r in new_profile["wheels"] if r["name"] in SMOKE]
        need(len(smoke)==7 and {r["name"] for r in smoke}==SMOKE,"SMOKE_GRAPH")
        shouse=scratch/"smoke-house"
        for row in smoke:
            data=rd.read(house/row["filename"],128*1024**2,True)
            need(sha(data)==row["sha256"],"SMOKE_BODY")
            ctl.write_once(shouse/row["filename"],data)
            ops.verify_staged_archive(shouse/row["filename"],row,new_review["archives"][row["filename"]])
        smoke_env=dict(env,PATH=str(runtime/"bin")+":/usr/bin:/bin")
        smoke_py,smoke_inv=make_venv("smoke",scratch/"smoke",runtime,pip,pip_row,runner,smoke_env,stage)
        smoke_env["PATH"]=str(smoke_py.parent)+":/usr/bin:/bin"
        stage.validate_inventory(smoke_inv("pip_inventory"),[],builder.PIP_META)
        slock=scratch/"smoke.lock"
        ctl.write_once(slock,("--no-index\n--only-binary=:all:\n--require-hashes\n"+co.smoke_lock(smoke)).encode())
        report=scratch/"smoke"/"pip-report.json"
        cmds=stage.pip_arguments(smoke_py,shouse,slock,report)
        runner.run("smoke_resolve",cmds["dry_run"],scratch/"smoke",smoke_env,180)
        stage.validate_resolution(json.loads(rd.read(report,8*1024**2,True)),smoke,shouse)
        runner.run("smoke_install",cmds["install"],scratch/"smoke",smoke_env,180)
        runner.run("smoke_check",cmds["check"],scratch/"smoke",smoke_env,60)
        stage.validate_inventory(smoke_inv("full_inventory"),smoke,builder.PIP_META)
        a_native=native_check(smoke_py,new_profile,harness_source,runner,smoke_env,"smoke_native")
        selector=plan["stage_a"]["test_file"]
        selected=[selector+"::"+n for n in plan["stage_a"]["expected_node_ids"]]
        need(len(selected)==19 and len(set(selected))==19,"ADMISSION_COUNT")
        result_a=verify_pair(smoke_py,harness_source,runner,smoke_env,selector,selected,co,rd,"admission")
        generation=sha(pinned(ACTIVATION))
        disposition=sha(json.dumps(new_review,sort_keys=True,separators=(",",":")).encode())
        a_receipt=co.stage_a_report(plan,new_profile,result_a,a_native,generation,HARNESS,disposition)
        runner.record(scratch/"admission.json",a_receipt)
        def app_inventory(label):
            items=json.loads(runner.run(label,[python,"-I","-B","-c",INVENTORY,venv,runtime],scratch,env,30))
            stage.validate_inventory(items,new_profile["wheels"],builder.PIP_META)
        app_inventory("app_inventory_before")
        runner.run("app_check",[python,"-I","-B","-m","pip","--isolated","check"],scratch,env,60)
        need(native_check(python,new_profile,candidate,runner,env,"app_native_before")==a_native,"NATIVE_CHANGED")
        need(runner.run("pillow_runtime",[python,"-I","-B","-c",FEATURE_PROBE],scratch,env,60).decode().strip()=="C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK","PILLOW_RUNTIME")
        runner.run("combined_policy",[python,"-B",candidate/"tools/build_input_preflight.py","--audit-policy"],candidate,env,90)
        results={}
        for idx,(selector,selected) in enumerate(groups.items(),1):
            results[selector]=verify_pair(python,candidate,runner,env,selector,selected,co,rd,"backend_"+str(idx),True)
        counts=[len(x["passed"]) for x in results.values()]
        need(counts==COUNTS and sum(counts)==53,"BACKEND_TOTAL")
        app_inventory("app_inventory_after")
        need(native_check(python,new_profile,candidate,runner,env,"app_native_after")==a_native,"NATIVE_CHANGED")
        need(sha(rd.read(original,128*1024**2,True))==wheel["sha256"]
             and rd.read(app/"application.lock",2*1024**2,True)==new_lock,"RETAINED_APP_DRIFT")
        ACTIVE_STAGE="native_custody_after"
        need(prep.native_projection_plan(prefix)==projected and
             serial.raw(installed/"vcpkg/status",8*1024**2)==status and
             serial.installed_witness(installed,serial.HELPER_PATCHED)[0]==before,"ORIGINAL_DRIFT")
        serial.verify_cache(native/"downloads")
        details={"operation":OP,"admission":a_receipt,"backend":results,"wheel_sha256":wheel["sha256"],"status":"PASS"}
        runner.record(scratch/"complete.json",details)
        summary={"schema":1,"operation":OP,"attempt":1,"source":TARGET,"tree":TREE,"harness":HARNESS,"harness_tree":HARNESS_TREE,
                 "binding":BINDING[1],"worker":blob(P(__file__).read_bytes().replace(b"\r\n",b"\n")),
                 "wheel_sha256":wheel["sha256"],"status":"PASS","admission":19,"groups":counts,"backend":53,
                 "receipt_sha256":sha(rd.read(scratch/"complete.json",2*1024**2,True)),
                 "scope":"OWNER_LOCAL_WSL_SYNTHETIC_NOT_HOSTED_ACCEPTANCE","promotion":"HELD","acceptance_credit":0}
        pub.receipt_body(summary,blob(P(__file__).read_bytes().replace(b"\r\n",b"\n")))
        runner.record(scratch/"summary.json",summary)
        print(json.dumps(summary,sort_keys=True),flush=True)

if __name__=="__main__":
    try:
        execute()
    except BaseException as exc:
        reason=str(exc)
        print(json.dumps({"operation":OP,"status":"STOP","stage":ACTIVE_STAGE,
                          "reason":reason if re.fullmatch("[A-Z0-9_]+",reason) else type(exc).__name__,
                          "recovery":"PRESERVE_PRIVATE_JOURNAL_NO_REPLAY","acceptance_credit":0},sort_keys=True),flush=True)
        sys.exit(1)
