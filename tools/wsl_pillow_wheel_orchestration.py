"""Exact one-use WSL Pillow build/application sequence.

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

P = pathlib.Path
ROOT = P(__file__).resolve().parents[1]
OP = "P4-WSL-V21-PILLOW-WHEEL-APP-20261202"
HELD = False
ACTIVE_STAGE = "preflight"
ACTIVATION = ("docs/WSL_V21_PILLOW_WHEEL_ACTIVATION_BINDING_2026-12-02.json","a230701afc6865c34a26e60140893f3d38b9b124")
EXCLUDED = {"ax_compare_version.m4", "xcb_util_common.m4", "xcb_util_m4_with_include_path.m4"}
PINS = {
    "readiness": ("tools/wsl_pillow_wheel_readiness.py","4cc32bf577bf2eae668b73a5b4713c2c6b78d095"),
    "controller": ("tools/wsl_pillow_wheel_controller.py","98f9ef0b6a2b0bf86380fabe72d85454ead242d1"),
    "review": ("tools/wsl_pillow_wheel_review.py","c8c03112c44b3565c048e55ab58dbb8e72cf705b"),
}
NOTICE = ("docs/WSL_V21_PILLOW_NATIVE_NOTICE_RECOVERY_RESULT_2026-12-02.json","9a85cca099f41b07d869879d22f2f47f12126397")
READINESS = ("docs/WSL_V21_PILLOW_WHEEL_READINESS_RESULT_2026-12-02.json","1314b93229dd73ddae8cbcefd1b598986554ff14")
FEATURE_PROBE = "import os,sys,pathlib,ctypes\nfrom PIL import features\nrequired=['jpg','zlib','freetype2','libtiff','littlecms2','webp','jpg_2000','avif','raqm','fribidi','harfbuzz']\nif os.name!='nt': required.append('xcb')\nif not all(features.check(x) for x in required) or features.check('libimagequant') or features.version('freetype2')!='2.15.0':\n    raise RuntimeError('Pillow feature or FreeType mismatch')\nroot=pathlib.Path(sys.prefix).resolve()\nlibs=[p for p in root.rglob('*') if p.is_file() and 'brotlidec' in p.name.lower() and (p.suffix.lower()=='.dll' if os.name=='nt' else '.so' in p.name)]\nif len(libs)!=1: raise RuntimeError('Brotli decoder not unique')\nlib=libs[0].resolve()\nif os.name=='nt':\n    k=ctypes.WinDLL('kernel32',use_last_error=True)\n    k.GetModuleHandleW.argtypes=[ctypes.c_wchar_p]\n    k.GetModuleHandleW.restype=ctypes.c_void_p\n    if not k.GetModuleHandleW(str(lib)): raise RuntimeError('Brotli decoder not loaded from wheel')\nelse:\n    if not any(line.rstrip().endswith(str(lib)) for line in pathlib.Path('/proc/self/maps').read_text().splitlines()):\n        raise RuntimeError('Brotli decoder not loaded from wheel')\ndecoder=ctypes.CDLL(str(lib))\ndecoder.BrotliDecoderVersion.restype=ctypes.c_uint32\nif decoder.BrotliDecoderVersion()!=((1<<24)|(2<<12)|1): raise RuntimeError('Brotli decoder version mismatch')\nprint('C5_SOURCE_PILLOW_FEATURES_AND_BROTLI_OK')\n"
INVENTORY = """import hashlib,importlib.metadata as m,json,pathlib,sys,sysconfig
prefix=pathlib.Path(sys.prefix).resolve()
site=pathlib.Path(sysconfig.get_path('purelib')).resolve()
if prefix!=pathlib.Path(sys.argv[1]) or pathlib.Path(sys.base_prefix).resolve()!=pathlib.Path(sys.argv[2]) or not site.is_relative_to(prefix):
    raise RuntimeError('environment origin')
rows=[]
for d in m.distributions(path=[str(site)]):
    paths=[f for f in d.files or [] if f.name=='METADATA' and f.parent.name.endswith('.dist-info')]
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
    need(admission["operation"]==OP and admission["status"]=="PREPARED_SINGLE_OWNER_LOCAL_SCOPED_WHEEL_OPERATION"
         and admission["prospective_disposition"]["status"]=="REVIEWED_PRIVATE_COMPILED_INPUT_SCOPE_ONLY"
         and admission["prospective_disposition"]["historical_macro_status"]=="UNRESOLVED_NO_NEW_MACRO_USE_OR_DISTRIBUTION",
         "SCOPE_DISPOSITION")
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
        scratch=base/"pillow-wheel-app-20261202"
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
        house=scratch/"builder-house"
        expected={}
        build_rows=[]
        for row in builder.ROWS:
            src=inputs/"archives"/row["filename"]
            size,meta,_=builder.EXPECTED[row["name"]]
            need(builder.verify(src,row)==size,"BUILDER_SIZE")
            copy_body(src,house/src.name,row["sha256"],rd.read,2*1024**2)
            builder.root_metadata(house/src.name,row["name"],row["version"],meta)
            build_rows.append((row["name"],row["version"],row["sha256"]))
            expected[row["name"]]=(row["version"],meta)
        for row,name,version,meta in zip(builder.REUSE,("pip","packaging"),("26.3","26.4"),(builder.PIP_META,builder.PACKAGING_META)):
            src=base/"archives"/row["filename"]
            builder.verify(src,row)
            copy_body(src,house/src.name,row["sha256"],rd.read,2*1024**2)
            builder.root_metadata(house/src.name,name,version,meta)
            expected[name]=(version,meta)
            if name!="pip": build_rows.append((name,version,row["sha256"]))
        pip_row=profile["pip"]
        pip=house/pip_row["filename"]
        builder_py,inv=make_venv("builder",scratch/"builder",runtime,pip,pip_row,runner,env,stage)
        stage.validate_inventory(inv("pip_inventory"),[],builder.PIP_META)
        build_lock=scratch/"builder"/"builder.lock"
        ctl.write_once(build_lock,"".join(n+"=="+v+" --hash=sha256:"+d+"\n" for n,v,d in sorted(build_rows)).encode())
        runner.run("builder_install",[builder_py,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","--no-input","install","--no-index","--no-deps","--only-binary=:all:","--require-hashes","--no-cache-dir","--find-links",house,"-r",build_lock],scratch/"builder",env,180)
        runner.run("builder_check",[builder_py,"-I","-B","-m","pip","--isolated","check"],scratch/"builder",env,60)
        items=inv("full_inventory")
        actual={builder.norm(n):(v,d) for n,v,d in items}
        need(len(items)==len(actual) and actual==expected,"BUILDER_GRAPH")
        build_env=prep.build_environment(builder_py,projection,scratch)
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
