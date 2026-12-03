"""One-use GCC-bound WSL Pillow correction from the confirmed compiler failure.

Owner-invoked only under the pinned conditional compiled-input scope.
Historical macro sources remain excluded and unresolved. No hosted runner
spoofing, native rebuild, redistribution or acceptance substitution.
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
import csv
import base64

P = pathlib.Path
ROOT = P(__file__).resolve().parents[1]
OP = "P4-WSL-V21-PILLOW-WHEEL-APP-GCC-20261202"
FAILED_OP = "P4-WSL-V21-PILLOW-WHEEL-APP-CONTINUATION-20261202"
PREVIOUS_OP = "P4-WSL-V21-PILLOW-WHEEL-APP-20261202"
HELD = False
ACTIVE_STAGE = "preflight"
ACTIVATION = ("docs/WSL_V21_PILLOW_WHEEL_GCC_BINDING_2026-12-03.json","fb63ce6976b148ea29c9fa2db93924785e12a13b")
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
        self.deadline=time.monotonic()+3240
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
                known=("metadata identity","metadata origin","environment origin","RequiredDependencyException","fatal error:","cannot find","undefined reference","No such file or directory","ModuleNotFoundError","ResolutionImpossible","GLIBC_","not a supported wheel","Permission denied","Killed")
                print(json.dumps({"operation":OP,"stage":label,"status":"COMMAND_DIAGNOSTIC","stderr_bytes":err.stat().st_size,"known_indicators":[item for item in known if item in tail]},sort_keys=True),flush=True)
                raise
            finally:
                for stream in (o,e):
                    stream.flush()
                    os.fsync(stream.fileno())
                self.record(self.logs/(label+".exit.json"),{"exit":code,"failure":failed})
        print(json.dumps({"operation":OP,"stage":label,"status":"PASS"},sort_keys=True),flush=True)
        return out.read_bytes()


def copy_body(src,dst,digest,read,cap):
    data=read(src,cap,True)
    need(sha(data)==digest,"COPY_INPUT_HASH")
    with dst.open("xb") as f:
        f.write(data)
    need(sha(dst.read_bytes())==digest,"COPY_OUTPUT_HASH")


def source_copy(src,dst,runner,env,read,expected,review):
    dst.mkdir(mode=0o700)
    git=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","core.fsmonitor=false","-C",str(src)]
    need(runner.run("source_head",git+["rev-parse","HEAD"],dst,env,30).decode().strip()==expected["commit"],"SOURCE_HEAD")
    need(not runner.run("source_clean",git+["status","--porcelain","--untracked-files=all"],dst,env,30),"SOURCE_DIRTY")
    tree=runner.run("source_tree",git+["ls-tree","-r","-z","HEAD"],dst,env,30)
    need(sha(tree)==expected["tree_listing_sha256"],"SOURCE_TREE")
    need(expected["tracked_entries"]==1819,"SOURCE_COUNT")
    entries=review.tree_entries(tree,1819)
    need(len(entries)==1818,"SOURCE_BLOB_COUNT")
    total=0
    for name,mode,digest in entries:
        runner.budget()
        rel=P(name)
        need(rel.name.lower() not in EXCLUDED and rel.suffix.lower()!=".m4","MACRO_IN_SOURCE")
        raw=read(src/rel,64*1024**2,True)
        total+=len(raw)
        need(total<=512*1024**2 and blob(raw)==digest,"SOURCE_MEMBER_PIN")
        path=dst/rel
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        with path.open("xb") as f: f.write(raw)
        path.chmod(0o700 if mode=="100755" else 0o600)
    need(json.loads((dst/".github/dependencies.json").read_text())["brotli"]=="1.2.1","PILLOW_BROTLI_PIN")
    return dst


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


def verify_retained_builder(venv,runtime,house,expected,read):
    """Bind retained site payloads to original wheel bodies and installed RECORD.
    Generated launchers are checked against RECORD, not publisher byte hashes.
    Bytecode is not used as independent publisher evidence.
    """
    from email.parser import BytesParser
    site=venv/"lib/python3.11/site-packages"
    need(site.resolve()==site and site.is_dir(),"BUILDER_SITE")
    exe=venv/"bin/python"
    need(sha(read(exe.resolve(),64*1024**2,True))==
         sha(read((runtime/"bin/python3.11").resolve(),64*1024**2,True)),"BUILDER_EXECUTABLE")
    actual={}
    covered=set()
    for p in sorted(site.glob("*.dist-info/METADATA")):
        raw=read(p,2*1024**2,True)
        md=BytesParser().parsebytes(raw)
        name=re.sub(r"[-_.]+","-",md["Name"].lower())
        need(name not in actual,"BUILDER_DUPLICATE")
        actual[name]=(md["Version"],sha(raw))
        record=read(p.parent/"RECORD",8*1024**2,True).decode("utf-8")
        for row in csv.reader(record.splitlines()):
            need(len(row)==3,"BUILDER_RECORD")
            rel,digest,size=row
            q=(site/rel).resolve(strict=True)
            need(q.is_relative_to(venv) and q.is_file(),"BUILDER_RECORD_PATH")
            if q.is_relative_to(site): covered.add(q)
            if digest:
                need(digest.startswith("sha256=") and size.isdigit(),"BUILDER_RECORD_HASH")
                data=read(q,64*1024**2,True)
                need(len(data)==int(size) and base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")==digest[7:],"BUILDER_RECORD_DRIFT")
            else:
                need(q.suffix==".pyc" or q==p.parent/"RECORD","BUILDER_RECORD_UNHASHED")
    need(actual==expected,"BUILDER_ROOT_METADATA")
    for path in site.rglob("*"):
        need(not path.is_symlink() and (path.is_dir() or path.is_file()),"BUILDER_SITE_MEMBER")
        if path.is_file(): need(path in covered,"BUILDER_UNLISTED_FILE")
    wheels=sorted(house.glob("*.whl"))
    need(len(wheels)==7,"BUILDER_HOUSE_COUNT")
    for wheel in wheels:
        with zipfile.ZipFile(wheel) as z:
            for member in z.infolist():
                if member.is_dir(): continue
                rel=P(member.filename)
                need(not rel.is_absolute() and ".." not in rel.parts and member.file_size<=64*1024**2,"BUILDER_WHEEL_MEMBER")
                if len(rel.parts)==2 and rel.name=="RECORD" and rel.parent.name.endswith(".dist-info"): continue
                parts=rel.parts
                if parts[0].endswith(".data"):
                    need(len(parts)>2,"BUILDER_DATA_PATH")
                    scheme=parts[1]
                    if scheme in ("purelib","platlib"): target=site.joinpath(*parts[2:])
                    elif scheme=="scripts": target=(venv/"bin").joinpath(*parts[2:])
                    elif scheme=="data": target=venv.joinpath(*parts[2:])
                    else: raise ValueError("BUILDER_DATA_SCHEME")
                else: target=site/rel
                data=z.read(member)
                installed=read(target,64*1024**2,True)
                # pip may rewrite a wheel's explicit #!python script marker.
                if parts[0].endswith(".data") and parts[1]=="scripts" and data.startswith(b"#!python\n"):
                    data=b"#!"+str(exe).encode()+b"\n"+data.split(b"\n",1)[1]
                need(installed==data,"BUILDER_PUBLISHER_PAYLOAD")


def bind_gcc(runner,builder_py,scratch,env):
    """Use existing Ubuntu toolchain, keep interpreter flags, test actual backend.
    Never install a compiler or modify runtime sysconfig.
    """
    tools={"CC":"/usr/bin/gcc-13","CXX":"/usr/bin/g++-13","AR":"/usr/bin/ar","RANLIB":"/usr/bin/ranlib"}
    for tool in tools.values():
        resolved=P(tool).resolve(strict=True)
        st=resolved.stat()
        need(resolved.is_relative_to(P("/usr/bin")) and stat.S_ISREG(st.st_mode)
             and st.st_uid==0 and not st.st_mode&0o022 and st.st_mode&0o111,"COMPILER_CUSTODY")
    for label,pkg in (("gcc_package","gcc-13"),("gxx_package","g++-13")):
        actual=runner.run(label,["/usr/bin/dpkg-query","-W","-f=${db:Status-Status}\t${Version}",pkg],scratch,env,30).decode().strip()
        need(actual=="installed\t13.3.0-6ubuntu2~24.04.1","COMPILER_PACKAGE_PIN")
    for label,tool in (("gcc_version",tools["CC"]),("gxx_version",tools["CXX"])):
        need(runner.run(label,[tool,"-dumpfullversion"],scratch,env,30).decode().strip()=="13.3.0","COMPILER_VERSION")
    config=json.loads(runner.run("compiler_config",[builder_py,"-I","-B","-c",
        "import json,sysconfig;print(json.dumps({k:sysconfig.get_config_var(k) for k in ('CC','CXX','LDSHARED','LDCXXSHARED','CFLAGS','CCSHARED','AR','ARFLAGS')}))"],scratch,env,30))
    def replace_driver(key,driver,allowed):
        value=config[key]
        need(isinstance(value,str) and len(value)<=8192,"COMPILER_CONFIG")
        parts=value.split(maxsplit=1)
        need(parts and P(parts[0]).name in allowed,"COMPILER_CONFIG_DRIVER")
        return driver+(" "+parts[1] if len(parts)==2 else "")
    cdrivers={"clang","clang-18","gcc","gcc-13","cc"}
    cxxdrivers={"clang++","clang++-18","g++","g++-13","c++"}|cdrivers
    bound=dict(env,AR=tools["AR"],RANLIB=tools["RANLIB"])
    bound["CC"]=replace_driver("CC",tools["CC"],cdrivers)
    bound["CXX"]=replace_driver("CXX",tools["CXX"],cxxdrivers)
    bound["LDSHARED"]=replace_driver("LDSHARED",tools["CC"],cdrivers)
    bound["LDCXXSHARED"]=replace_driver("LDCXXSHARED",tools["CXX"],cxxdrivers)
    # The actual setuptools version determines effective flags. Exercise its
    # compiler, C/Python header, C++, archive and both shared-link paths.
    probe=scratch/"compiler-probe"
    probe.mkdir(mode=0o700)
    runner.write(probe/"probe.c",b"#include <Python.h>\nint pilotodin_c(void){return PY_MAJOR_VERSION;}\n")
    runner.write(probe/"probe.cpp",b"#include <string>\nextern \"C\" int pilotodin_cpp(void){return std::string(\"ok\").size();}\n")
    script="""import pathlib,sysconfig
from setuptools._distutils.ccompiler import new_compiler
from setuptools._distutils.sysconfig import customize_compiler
c=new_compiler(compiler='unix')
customize_compiler(c)
assert c.compiler[0]=='/usr/bin/gcc-13'
assert c.compiler_so[0]=='/usr/bin/gcc-13'
assert c.compiler_so_cxx[0]=='/usr/bin/g++-13'
assert c.linker_so[0]=='/usr/bin/gcc-13'
assert c.linker_so_cxx[0]=='/usr/bin/g++-13'
assert c.archiver[0]=='/usr/bin/ar'
obj=c.compile(['probe.c'],output_dir='objects',include_dirs=[sysconfig.get_path('include')])
cpp=c.compile(['probe.cpp'],output_dir='objects')
c.create_static_lib(obj,'probe',output_dir='objects')
c.link_shared_object(obj,'objects/probe_c.so',target_lang='c')
c.link_shared_object(cpp,'objects/probe_cpp.so',target_lang='c++')
assert all(pathlib.Path(p).is_file() for p in ('objects/libprobe.a','objects/probe_c.so','objects/probe_cpp.so'))
print('GCC_BACKEND_SMOKE_PASS')"""
    out=runner.run("gcc_backend_smoke",[builder_py,"-I","-B","-c",script],probe,bound,120)
    need(out.decode().splitlines()[-1:]==["GCC_BACKEND_SMOKE_PASS"],"COMPILER_SMOKE")
    return bound


def wheel_members_no_macros(path):
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and not path.is_symlink() and st.st_nlink==1
         and 0<st.st_size<=36607512,"RAW_WHEEL_CUSTODY")
    with zipfile.ZipFile(path) as z:
        entries=z.infolist()
        names=[i.filename for i in entries]
        need(0<len(names)<=30000 and len(set(names))==len(names)
             and sum(i.file_size for i in entries)<=512*1024**2,"RAW_WHEEL_BOUNDS")
        for name in names:
            rel=P(name)
            need(not rel.is_absolute() and ".." not in rel.parts and chr(92) not in name
                 and rel.name.lower() not in EXCLUDED and rel.suffix.lower()!=".m4",
                 "RAW_WHEEL_MEMBER")


def execute():
    need(not HELD and len(sys.argv)==1,"EXECUTION_BINDING")
    admission=json.loads(pinned(ACTIVATION))
    need(admission["operation"]==OP and admission["status"]=="PREPARED_SINGLE_OWNER_LOCAL_GCC_CONTINUATION"
         and admission["prospective_disposition"]["status"]=="REVIEWED_PRIVATE_COMPILED_INPUT_SCOPE_ONLY"
         and admission["prospective_disposition"]["historical_macro_status"]=="UNRESOLVED_NO_NEW_MACRO_USE_OR_DISTRIBUTION",
         "SCOPE_DISPOSITION")
    auth=admission["authority_ref"]
    policy=pinned((auth["path"],auth["blob_sha"]))
    need(admission["owner_instruction"].encode() in policy,"CONTINUATION_AUTHORITY")
    cause=admission["cause"]
    prior_cause=json.loads(pinned((cause["path"],cause["blob_sha"])))
    need(prior_cause["status"]=="CAUSE_CONFIRMED_CORRECTION_PREPARED_HELD" and
         prior_cause["result"]["pillow_build_started"] is False and
         len(prior_cause["result"]["packages"])==7,"CAUSE_BINDING")
    gcc_cause=admission["compiler_cause"]
    compiler_failure=json.loads(pinned((gcc_cause["path"],gcc_cause["blob_sha"])))
    need(compiler_failure["status"]=="CAUSE_CONFIRMED_GCC_CORRECTION_PREPARED_HELD" and
         compiler_failure["result"]["raw_wheels"]==[] and
         compiler_failure["result"]["repair_started"] is False and
         "No such file or directory: 'clang'" in compiler_failure["result"]["stderr_terminal_excerpt"],
         "COMPILER_CAUSE_BINDING")
    decision=admission["conditional_owner_decision"]
    need(json.loads(pinned((decision["path"],decision["blob_sha"])))["status"]==
         "OWNER_APPROVED_CONDITIONAL_PRIVATE_COMPILED_INPUT_ROUTE_EXECUTION_HELD","OWNER_SCOPE_PIN")
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04"
         and platform.machine()=="x86_64" and "microsoft-standard-wsl2" in platform.release().lower(),"WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',P("/etc/os-release").read_text(),re.M),"NOBLE")
    os.umask(0o077)
    sys.dont_write_bytecode=True
    rd,ctl,review=module("readiness"),module("controller"),module("review")
    serial,prep,boot,builder=(rd.module(k) for k in ("serial","prep","bootstrap","builder"))
    home=P(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME")
    base=ctl.private(home/"PilotODIN-DevBridge-v2")
    native=ctl.private(base/"pillow-native-build-20261202")
    inputs=ctl.private(base/"pillow-inputs-20261201")
    runtime=review.runtime_root(base,ctl.private)
    installed=ctl.private(native/"installed")
    prefix=installed/"pilotodin-x64-linux"
    journal=ctl.private(base/"pillow-native-serial-20261202")
    ready=json.loads(pinned(READINESS))["results"]
    notice_rows=json.loads(pinned(NOTICE))["notices"]
    lock=base/"stage.lock"
    need(serial.raw(lock,2)==b"1\n","STAGE_LOCK")
    with lock.open("rb") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        need(shutil.disk_usage(base).free>=12*1024**3,"INITIAL_DISK_FLOOR")
        status=serial.raw(installed/"vcpkg/status",8*1024**2)
        prep.verify_native_status(status,serial.parse_status)
        need(json.loads(serial.raw(journal/"native-exit.json",65536))["exit"]==0,"SERIAL_EXIT")
        before=json.loads(serial.raw(journal/"original-installed-witness.json",8*1024**2))
        need(serial.installed_witness(installed,serial.HELPER_PATCHED)[0]==before,"ORIGINAL_FILES")
        serial.verify_cache(native/"downloads")
        projected=prep.native_projection_plan(prefix)
        need(len(projected)==740 and sha(json.dumps(projected).encode())==ready["native_projection"]["result"]["plan_sha256"],"PROJECTION_PIN")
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
        from qa.c5_managed_dev import profile_operations as ops,python_stage as stage
        need(P(ops.__file__).resolve()==pinned_dir/"qa/c5_managed_dev/profile_operations.py" and
             P(stage.__file__).resolve()==pinned_dir/"qa/c5_managed_dev/python_stage.py","VERIFIER_ORIGIN")
        profile,reviewed,rows=boot.rows_for(json.loads((pinned_dir/boot.MANIFEST).read_bytes()),
                                           json.loads((pinned_dir/boot.DECISION).read_bytes()))
        original_lock=stage.check_lock((pinned_dir/boot.LOCK).read_bytes(),profile)
        for row in rows:
            boot.verify_body(base/"archives"/row["filename"],row)
            ops.verify_staged_archive(base/"archives"/row["filename"],row,reviewed["archives"][row["filename"]])
        prior=ctl.private(base/"pillow-wheel-app-20261202")
        prior_logs=ctl.private(prior/"logs")
        reservation=json.loads(rd.read(prior/"reserved.json",65536,True))
        need(reservation=={"operation":PREVIOUS_OP,"projection_sha256":ready["native_projection"]["result"]["plan_sha256"]},"PREVIOUS_RESERVATION")
        completed=("runtime_identity","source_head","source_clean","source_tree","builder_venv","builder_empty","builder_pip","builder_pip_inventory","builder_install","builder_check")
        for label in completed:
            need((prior_logs/(label+".issued.json")).is_file() and
                 json.loads(rd.read(prior_logs/(label+".exit.json"),65536,True))=={"exit":0,"failure":None},"PREVIOUS_STAGE")
        need(json.loads(rd.read(prior_logs/"builder_full_inventory.exit.json",65536,True))=={"exit":None,"failure":"COMMAND_FAILED"} and
             b"RuntimeError: metadata identity" in rd.read(prior_logs/"builder_full_inventory.err",65536,True),"PREVIOUS_CAUSE")
        need(not any((prior_logs/(label+".issued.json")).exists() for label in ("pillow_build","pillow_repair","app_venv","app_install")) and
             not (prior/"complete.json").exists() and
             not any((prior/"raw-wheel").iterdir()) and not any((prior/"repaired").iterdir()) and
             not (prior/"app").exists(),"PREVIOUS_NOT_PREBUILD")
        failed=ctl.private(base/"pillow-wheel-app-continuation-20261202")
        failed_logs=ctl.private(failed/"logs")
        need(json.loads(rd.read(failed/"reserved.json",65536,True))==
             {"operation":FAILED_OP,"projection_sha256":ready["native_projection"]["result"]["plan_sha256"]},"FAILED_RESERVATION")
        for label in ("runtime_identity","source_head","source_clean","source_tree","retained_builder_inventory","retained_builder_check"):
            need((failed_logs/(label+".issued.json")).is_file() and
                 json.loads(rd.read(failed_logs/(label+".exit.json"),65536,True))=={"exit":0,"failure":None},"FAILED_STAGE")
        need(json.loads(rd.read(failed_logs/"pillow_build.exit.json",65536,True))=={"exit":None,"failure":"COMMAND_FAILED"} and
             (failed_logs/"pillow_build.issued.json").is_file() and
             b"No such file or directory: 'clang'" in rd.read(failed_logs/"pillow_build.err",65536,True),"FAILED_COMPILER_CAUSE")
        need(not (failed/"complete.json").exists() and not (failed/"app").exists() and
             not any((failed_logs/(x+".issued.json")).exists() for x in ("pillow_repair","app_venv","app_install")) and
             not any((failed/"raw-wheel").iterdir()) and not any((failed/"repaired").iterdir()),"FAILED_OUTPUT_PRESENT")
        scratch=base/"pillow-wheel-app-gcc-20261202"
        need(not os.path.lexists(scratch),"ATTEMPT_EXISTS_NO_REPLAY")
        scratch.mkdir(mode=0o700)
        ctl.write_once(scratch/"reserved.json",json.dumps({"operation":OP,"projection_sha256":ready["native_projection"]["result"]["plan_sha256"]}).encode())
        runner=Run(scratch,ctl.write_once,review)
        for n in ("home","tmp","builder-house","app-house","raw-wheel","repaired"):
            (scratch/n).mkdir(mode=0o700)
        env={"PATH":"/usr/bin:/bin","HOME":str(scratch/"home"),"TMPDIR":str(scratch/"tmp"),
             "LC_ALL":"C.UTF-8","LANG":"C.UTF-8","PIP_CONFIG_FILE":"/dev/null","PIP_NO_INDEX":"1",
             "PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1","PYTHONDONTWRITEBYTECODE":"1",
             "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_OPTIONAL_LOCKS":"0",
             "GIT_TERMINAL_PROMPT":"0","GIT_ALLOW_PROTOCOL":"file"}
        exe=runtime/"bin/python3.11"
        identity=json.loads(runner.run("runtime_identity",[exe,"-I","-B","-c",
            "import sys,sysconfig,platform,json;print(json.dumps([list(sys.version_info[:3]),platform.machine(),sysconfig.get_config_var('SOABI'),sys.prefix]))"],scratch,env,30))
        need(identity==[[3,11,18],"x86_64","cpython-311-x86_64-linux-gnu",str(runtime)],"RUNTIME_IDENTITY")
        source=source_copy(inputs/"pillow",scratch/"source",runner,env,rd.read,ready["source_checkout"]["result"],review)
        projection=ctl.materialize(prefix,scratch,prep)
        need(prep.native_projection_plan(projection)==projected,"PROJECTED_IDENTITY")
        def read_notice(name):
            a=prefix/"share"/name/"copyright"
            b=native/"registry/packages"/(name+"_pilotodin-x64-linux")/"share"/name/"copyright"
            sa,sb=a.lstat(),b.lstat()
            need(sa.st_nlink==sb.st_nlink==2 and (sa.st_dev,sa.st_ino)==(sb.st_dev,sb.st_ino),"NOTICE_ALIAS")
            raw=rd.read(a,4*1024**2,True)
            need(raw==rd.read(b,4*1024**2,True),"NOTICE_BODY")
            return raw
        need(len(notice_rows)==36 and sum(bool(x["bytes"]) for x in notice_rows)==35,"NOTICE_INVENTORY_PIN")
        notice=prep.assemble_notice((source/"LICENSE").read_bytes(),notice_rows,read_notice)
        need(sha(read_notice("libxcb"))=="c5ffbfeaa501071ceeb97b7de2c0d703fdaa35de01c0fb6cbac1c28453a3e9fd","XCB_COPYING_PIN")
        (source/"LICENSE").write_bytes(notice)
        house=ctl.private(prior/"builder-house")
        expected={}
        build_rows=[]
        for row in builder.ROWS:
            src=inputs/"archives"/row["filename"]
            size,meta,_=builder.EXPECTED[row["name"]]
            need(builder.verify(src,row)==size,"BUILDER_SIZE")
            builder.verify(house/src.name,row)
            builder.root_metadata(house/src.name,row["name"],row["version"],meta)
            build_rows.append((row["name"],row["version"],row["sha256"]))
            expected[row["name"]]=(row["version"],meta)
        for row,name,version,meta in zip(builder.REUSE,("pip","packaging"),("26.3","26.4"),(builder.PIP_META,builder.PACKAGING_META)):
            src=base/"archives"/row["filename"]
            builder.verify(src,row)
            builder.verify(house/src.name,row)
            builder.root_metadata(house/src.name,name,version,meta)
            expected[name]=(version,meta)
            if name!="pip": build_rows.append((name,version,row["sha256"]))
        pip_row=profile["pip"]
        pip=house/pip_row["filename"]
        venv=ctl.private(prior/"builder"/"venv")
        builder_py=venv/"bin/python"
        need(builder_py.is_file() and builder_py.resolve().is_relative_to(venv),"BUILDER_PYTHON")
        need(rd.read(prior/"builder"/"builder.lock",65536,True)=="".join(n+"=="+v+" --hash=sha256:"+d+"\n" for n,v,d in sorted(build_rows)).encode(),"BUILDER_LOCK")
        global ACTIVE_STAGE
        ACTIVE_STAGE="retained_builder_payload"
        print(json.dumps({"operation":OP,"stage":ACTIVE_STAGE,"status":"START"},sort_keys=True),flush=True)
        verify_retained_builder(venv,runtime,house,expected,rd.read)
        print(json.dumps({"operation":OP,"stage":ACTIVE_STAGE,"status":"PASS"},sort_keys=True),flush=True)
        items=json.loads(runner.run("retained_builder_inventory",[builder_py,"-I","-B","-c",INVENTORY,venv,runtime],scratch,env,30))
        actual={builder.norm(n):(v,d) for n,v,d in items}
        need(len(items)==len(actual) and actual==expected,"BUILDER_GRAPH")
        runner.run("retained_builder_check",[builder_py,"-I","-B","-m","pip","--isolated","check"],scratch,env,60)
        build_env=bind_gcc(runner,builder_py,scratch,prep.build_environment(builder_py,projection,scratch))
        runner.run("pillow_build",prep.build_arguments(builder_py,scratch/"raw-wheel"),source,build_env,1200)
        wheels=list((scratch/"raw-wheel").iterdir())
        need(len(wheels)==1 and re.fullmatch(r"pillow-13\.1\.0\.dev0-cp311-cp311-linux_x86_64\.whl",wheels[0].name),"RAW_WHEEL")
        wheel_members_no_macros(wheels[0])
        runner.run("pillow_repair",prep.repair_arguments(builder_py,scratch/"repaired",wheels[0]),scratch,build_env,300)
        wheels=list((scratch/"repaired").iterdir())
        need(len(wheels)==1,"REPAIRED_WHEEL_COUNT")
        wheel=wheels[0]
        wheel_members_no_macros(wheel)
        measured=prep.verify_repaired_wheel(wheel,notice)
        new_lock,new_profile,new_review=ctl.bind_wheel(wheel,measured,original_lock,profile,reviewed,prep,ops,stage)
        runtime_lock=scratch/"application.lock"
        ctl.write_once(runtime_lock,new_lock)
        app_house=scratch/"app-house"
        for row in new_profile["wheels"]:
            src=wheel if row["name"]=="pillow" else base/"archives"/row["filename"]
            dst=app_house/row["filename"]
            copy_body(src,dst,row["sha256"],rd.read,128*1024**2)
            ops.verify_staged_archive(dst,row,new_review["archives"][row["filename"]])
        app_py,app_inv=make_venv("app",scratch/"app",runtime,pip,pip_row,runner,env,stage)
        stage.validate_inventory(app_inv("pip_inventory"),[],builder.PIP_META)
        report=scratch/"app"/"pip-report.json"
        commands=stage.pip_arguments(app_py,app_house,runtime_lock,report)
        runner.run("app_resolve",commands["dry_run"],scratch/"app",env,180)
        stage.validate_resolution(json.loads(rd.read(report,8*1024**2,True)),new_profile["wheels"],app_house)
        runner.run("app_install",commands["install"],scratch/"app",env,180)
        runner.run("app_check",commands["check"],scratch/"app",env,60)
        stage.validate_inventory(app_inv("full_inventory"),new_profile["wheels"],builder.PIP_META)
        out=runner.run("pillow_runtime",[app_py,"-I","-B","-c",FEATURE_PROBE],scratch/"app",env,60)
        need(out.decode().strip()=="C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK","PILLOW_RUNTIME")
        need(prep.native_projection_plan(prefix)==projected and
             serial.raw(installed/"vcpkg/status",8*1024**2)==status and
             serial.installed_witness(installed,serial.HELPER_PATCHED)[0]==before,"ORIGINAL_DRIFT")
        serial.verify_cache(native/"downloads")
        result={"operation":OP,"status":"WHEEL_AND_LOCKED_PYTHON_GRAPH_PASS",
                "scope":"PRIVATE_COMPILED_INPUTS_ONLY","macro_members_selected":0,
                "historical_macro_rights":"UNRESOLVED","scope_receipt_blob":ACTIVATION[1],
                "retained_builder_payload":"PASS","builder_reinstalled":False,
                "compiler":"GCC_13.3.0","compiler_smoke":"PASS",
                "wheel":measured,"application_packages":len(new_profile["wheels"]),
                "pillow_runtime":"PASS","original_native_preserved":True,
                "linux_validation":"NOT_EXECUTED","acceptance_credit":0}
        runner.record(scratch/"complete.json",result)
        print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    try:
        execute()
    except BaseException as exc:
        reason=str(exc)
        print(json.dumps({"operation":OP,"status":"STOP","stage":ACTIVE_STAGE,
                          "reason":reason if re.fullmatch(r"[A-Z0-9_]+",reason) else type(exc).__name__,
                          "recovery":"PRESERVE_PRIVATE_JOURNAL_NO_REPLAY","acceptance_credit":0},
                         sort_keys=True),flush=True)
        sys.exit(1)
