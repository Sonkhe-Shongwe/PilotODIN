"""One isolated hash-locked builder environment and local native plan; no compilation."""
import fcntl, hashlib, json, os, pathlib, platform, pwd, re, shutil, signal, stat, subprocess, sys, time, zipfile
from email.parser import BytesParser
from urllib.parse import urlsplit
import tempfile
from collections import Counter
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
Path = pathlib.Path
OP = "P4-WSL-V21-PILLOW-BUILDER-PLAN-20261202"
ORIGINAL_OP = "P4-WSL-V21-PILLOW-INPUT-STAGING-20261201"

ROWS = [
  {
    "name": "setuptools",
    "version": "84.2.1",
    "filename": "setuptools-84.2.1-py3-none-any.whl",
    "url": "https://files.pythonhosted.org/packages/ef/55/6dc6d6bb953bdfc52519a0059592c52b6e3b8ad51cf8256dffceb55b0610/setuptools-84.2.1-py3-none-any.whl",
    "sha256": "ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2",
    "cap": 2097152
  },
  {
    "name": "pybind11",
    "version": "3.1.0",
    "filename": "pybind11-3.1.0-py3-none-any.whl",
    "url": "https://files.pythonhosted.org/packages/33/fd/8762f7ee3e4e4be6d1d846cffb4916dd9bb02b2f800d3603718a0efe494c/pybind11-3.1.0-py3-none-any.whl",
    "sha256": "b8488090f8acffbcb6b5d6a85571a6827a0a2981ffb75e5a0b27b87c4a6b7dd0",
    "cap": 2097152
  },
  {
    "name": "auditwheel",
    "version": "6.8.1",
    "filename": "auditwheel-6.8.1-py3-none-any.whl",
    "url": "https://files.pythonhosted.org/packages/52/bd/879d404d56e486dcbda0e83261c1f686eec67f6498d460f9955df96d365e/auditwheel-6.8.1-py3-none-any.whl",
    "sha256": "9cc3a9038d970c843ede84c6ebd3d837350162f6bb1843c11bda8a5d6b5fe39a",
    "cap": 2097152
  },
  {
    "name": "pyelftools",
    "version": "0.33",
    "filename": "pyelftools-0.33-py3-none-any.whl",
    "url": "https://files.pythonhosted.org/packages/46/2a/f9697576603dae937727827505a6126a066affb227034e77e6f9068910da/pyelftools-0.33-py3-none-any.whl",
    "sha256": "f215ad5f47d3f1373a21496a6c9e0707c622840d0622f23ff7ce08678b020036",
    "cap": 2097152
  },
  {
    "name": "patchelf",
    "version": "0.17.2.4",
    "filename": "patchelf-0.17.2.4-py3-none-manylinux1_x86_64.manylinux_2_5_x86_64.musllinux_1_1_x86_64.whl",
    "url": "https://files.pythonhosted.org/packages/7e/19/f7821ef31aab01fa7dc8ebe697ece88ec4f7a0fdd3155dab2dfee4b00e5c/patchelf-0.17.2.4-py3-none-manylinux1_x86_64.manylinux_2_5_x86_64.musllinux_1_1_x86_64.whl",
    "sha256": "d9b35ebfada70c02679ad036407d9724ffe1255122ba4ac5e4be5868618a5689",
    "cap": 2097152
  }
]
REUSE = [
  {
    "filename": "pip-26.3-py3-none-any.whl",
    "bytes": 1950951,
    "sha256": "f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13"
  },
  {
    "filename": "packaging-26.4-py3-none-any.whl",
    "bytes": 140049,
    "sha256": "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2"
  }
]

TOOL = {"filename":"vcpkg","url":"https://github.com/microsoft/vcpkg-tool/releases/download/2026-10-29/vcpkg-glibc","sha256":"8b10d43c1392a2d51622b1e439cb952289dcf56cbb595eb935847e79fe00d303","cap":8639624,"bytes":8639624}
SOURCES = (("pillow","python-pillow/Pillow","35a4496add72b26df649238d84a5be55a0b264ef"),("vcpkg-source","microsoft/vcpkg","ba33ef1a2fb3c6519e819cd767bb8fd1677f1323"))
class Stop(ValueError): pass
def need(ok, code):
    if not ok: raise Stop(code)
def private(path):
    s=path.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and not s.st_mode&0o077 and path.resolve()==path,"PRIVATE_DIRECTORY")
    return path
def verify(path,row):
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and not st.st_mode&0o022,"ARCHIVE_CUSTODY")
    need(0<st.st_size<=row.get("cap",row.get("bytes",0)) and ("bytes" not in row or st.st_size==row["bytes"]),"ARCHIVE_SIZE")
    with path.open("rb") as fp: need(hashlib.file_digest(fp,"sha256").hexdigest()==row["sha256"],"ARCHIVE_HASH")
    return st.st_size

EXPECTED={
"setuptools":(876263,"24939b84ead30ff4581918c8d5a95aafd377f6a8afc61f30ea18358a8786bfa4",19),
"pybind11":(319402,"b00ce3708f23fe41c44be8cd46545c9a16c91d9a3e1c51a4047ac683cebe060c",1),
"auditwheel":(65293,"0fffa14395f46174f89bb3be1d1823b6ff9f46d02f6181e920447d5eb9ad6ad5",3),
"pyelftools":(201178,"dbbb739509c795b8b7e700057880a88365218bb1c7216b198a22c97c8aedce62",1),
"patchelf":(482846,"aa3669331c8f0eb42dd0cee1f53fc5503bebbcc65f92e9d9ba930d7455c2472f",2)}
ROOTS=("brotli","freetype","harfbuzz","fribidi","libjpeg-turbo","zlib","libpng","tiff","lcms","openjpeg","libwebp","libavif","libxcb")
def raw_file(p,cap):
    st=p.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and not st.st_mode&0o022 and st.st_size<=cap,"FILE_CUSTODY")
    return p.read_bytes()
def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def metadata(raw):
    md=BytesParser().parsebytes(raw)
    return {"name":str(md.get("Name",""))[:100],"version":str(md.get("Version",""))[:80],"license_expression":str(md.get("License-Expression",""))[:250],"license":str(md.get("License",""))[:250],"license_classifiers":[str(x)[:250] for x in md.get_all("Classifier",[]) if str(x).startswith("License ::")],"license_files":md.get_all("License-File",[]),"requires_dist":md.get_all("Requires-Dist",[])}
def review(p,row,rec):
    size,digest,count=EXPECTED[row["name"]]
    need(verify(p,row)==size and rec["bytes"]==size and rec["sha256"]==row["sha256"],"ARCHIVE_BINDING")
    with zipfile.ZipFile(p) as z:
        infos=z.infolist()
        need(len(infos)<=20000 and len({x.filename for x in infos})==len(infos) and sum(x.file_size for x in infos)<=128*1024**2,"WHEEL_BOUNDS")
        top=[x for x in infos if re.fullmatch(r"[^/]+\.dist-info/METADATA",x.filename)]
        expected=row["filename"].split("-")[0]+"-"+row["version"]+".dist-info/METADATA"
        need(len(top)==1 and top[0].filename==expected and 0<top[0].file_size<=2*1024**2,"PRIMARY_METADATA")
        raw=z.read(top[0])
        need(hashlib.sha256(raw).hexdigest()==digest==rec["metadata_sha256"],"METADATA_HASH")
        primary=metadata(raw)
        need(re.sub(r"[-_.]+","-",primary["name"].lower())==row["name"] and primary["version"]==row["version"],"METADATA_IDENTITY")
        candidates=[]; notices=[]; nested=[]
        for x in infos:
            low=x.filename.lower()
            if x.filename!=expected and x.filename.endswith(".dist-info/METADATA"):
                need(0<x.file_size<=2*1024**2,"NESTED_METADATA_BOUND")
                nested.append(metadata(z.read(x)))
            if not x.is_dir() and ("/licenses/" in low or re.match(r"(license|licence|copying|notice)([._-]|$)",Path(low).name)):
                need(0<x.file_size<=2*1024**2,"NOTICE_BOUND")
                data=z.read(x)
                c={"file":x.filename,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
                candidates.append(c)
                notices.append({**c,"kind":"PYTHON_SOURCE_NOT_LICENCE_TEXT"} if low.endswith(".py") else {**c,"kind":"NOTICE_CANDIDATE","opening":" ".join(data.decode("utf-8","replace").split())[:280]})
        need(len(candidates)==count and candidates==rec["notice_inventory"],"NOTICE_INVENTORY_DRIFT")
        return {"primary":primary,"vendored":nested,"notices":notices}

SUPPLEMENTAL={
"vcpkg-tool-LICENSE.txt":"37eb258373db2b3e91059c2fde40fefaa57acadc",
"vcpkg-tool-NOTICE.txt":"3d26b1b4b5fb106f1f5524e429425a280b4d6322",
"pyelftools-construct-LICENSE.txt":"6529f04a89800852262ac1929ed13820b0572f82"}
PIP_META="ad63a8564cd158c8de9e6a912e92776b4abc56cfa2d8286ef4c35bfb9cb9e439"
PACKAGING_META="f2fe7a3440ed0e67f703ec9cf0275c9f9b27be0eae3844258606caa7b0c56d62"
DECLARED={"setuptools":"MIT","pybind11":"BSD-3-Clause","auditwheel":"MIT","pyelftools":"Public domain","patchelf":"GPL-3.0-or-later"}
def write_once(path,data):
    with path.open("xb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def dump(path,data):
    write_once(path,(json.dumps(data,sort_keys=True)+"\n").encode())
def canonical(raw):
    return raw.replace(b"\r\n",b"\n")
def norm(n):
    return re.sub(r"[-_.]+","-",n.lower())
def root_metadata(path,name,version,digest):
    with zipfile.ZipFile(path) as z:
        expected=path.name.split("-")[0]+"-"+version+".dist-info/METADATA"
        candidates=[x for x in z.infolist() if re.fullmatch(r"[^/]+\.dist-info/METADATA",x.filename)]
        need(len(candidates)==1 and candidates[0].filename==expected and 0<candidates[0].file_size<=2*1024**2,"ROOT_METADATA")
        raw=z.read(candidates[0])
        md=BytesParser().parsebytes(raw)
        need(hashlib.sha256(raw).hexdigest()==digest and len(md.get_all("Name",[]))==len(md.get_all("Version",[]))==1 and norm(md["Name"])==name and md["Version"]==version,"ROOT_METADATA_PIN")
def safe_output(raw,home):
    text=raw.decode("utf-8","replace").replace(str(home),"<private>")
    return re.sub(r"https?://\S+","[URL]",text)
def main():
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04" and "microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',Path("/etc/os-release").read_text(),re.M),"NOBLE_SCOPE")
    os.umask(0o077)
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME_SCOPE")
    base=private(home/"PilotODIN-DevBridge-v2")
    work=private(base/"pillow-inputs-20261201")
    archives=private(work/"archives")
    cache=private(base/"archives")
    lock=base/"stage.lock"
    need(raw_file(lock,2)==b"1\n","LOCK_BINDING")
    with lock.open("rb") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        need(shutil.disk_usage(base).free>=8*1024**3,"DISK_FLOOR")
        rec=json.loads(raw_file(work/"complete.json",512*1024))
        need(rec["operation"]=="P4-WSL-V21-PILLOW-INPUT-RESUME-20261201" and rec["status"]=="PASS_STAGED_NOT_ADMITTED" and rec["body_bytes"]==10584606 and rec["new_body_bytes"]==9708343 and rec["git_fetches"]==2 and rec["redirects"]==1,"STAGING_RECEIPT")
        records={x["filename"]:x for x in rec["archives"]}
        need(len(records)==len(rec["archives"])==6 and set(records)=={x["filename"] for x in [*ROWS,TOOL]},"STAGED_SET")
        entries=[]
        for row in ROWS:
            path=archives/row["filename"]
            v=review(path,row,records[row["filename"]])
            md=v["primary"]
            need((md["license_expression"] or md["license"])==DECLARED[row["name"]],"LICENCE_DECLARATION")
            entries.append((row["name"],row["version"],row["sha256"],EXPECTED[row["name"]][1],path))
        for row,name,version,digest in zip(REUSE,("pip","packaging"),("26.3","26.4"),(PIP_META,PACKAGING_META)):
            path=cache/row["filename"]
            verify(path,row);root_metadata(path,name,version,digest)
            entries.append((name,version,row["sha256"],digest,path))
        need(verify(archives/TOOL["filename"],TOOL)==TOOL["bytes"],"VCPKG_HASH")
        notice_src=Path(__file__).resolve().parents[1]/"docs/third_party/wsl_pillow_builder"
        notice_data={}
        for name,pin in SUPPLEMENTAL.items():
            p=notice_src/name
            need(p.is_file() and not p.is_symlink() and p.stat().st_size<=128*1024,"SUPPLEMENTAL_NOTICE_CUSTODY")
            data=canonical(p.read_bytes())
            need(blob(data)==pin,"SUPPLEMENTAL_NOTICE_PIN")
            notice_data[name]=data
        env_git={"PATH":"/usr/bin:/bin","HOME":str(private(work/"git-home")),"LC_ALL":"C","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0","GIT_ALLOW_PROTOCOL":"file"}
        for name,repo,commit in SOURCES:
            dest=work/name
            st=dest.lstat()
            need(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode&0o022 and dest.resolve()==dest,"CHECKOUT_CUSTODY")
            def git(*args):
                return subprocess.check_output(["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","core.fsmonitor=false",*args],cwd=dest,env=env_git,timeout=60,stderr=subprocess.PIPE).decode().strip()
            need(git("rev-parse","HEAD")==commit and not git("status","--porcelain","--untracked-files=all"),"SOURCE_DRIFT")
            lic,pin=("LICENSE","c011511a4ab6bd2bc901608e6b4c0fad95fc410f") if name=="pillow" else ("LICENSE.txt","4d23e0e39b2531c41499e7b1c5ec0efffd15c6b6")
            need(blob(raw_file(dest/lic,256*1024))==pin,"UPSTREAM_LICENSE_PIN")
            notice_data[name+"-upstream-LICENSE.txt"]=raw_file(dest/lic,256*1024)
        runtime=private(base/"runtime-cp31118-20261124")/"python"
        exe=runtime/"bin/python3.11"
        need(runtime.resolve()==runtime and exe.resolve().is_relative_to(runtime) and exe.is_file(),"PRIVATE_RUNTIME")
        dest=base/"pillow-builder-plan-20261202"
        need(not os.path.lexists(dest),"ATTEMPT_ALREADY_RESERVED")
        dest.mkdir(mode=0o700)
        dump(dest/"reserved.json",{"operation":OP,"archive_count":7,"plan_only":True})
        logs=dest/"logs";logs.mkdir()
        envhome=dest/"home";envhome.mkdir()
        temp=dest/"tmp";temp.mkdir()
        env={"PATH":"/usr/bin:/bin","HOME":str(envhome),"TMPDIR":str(temp),"XDG_CONFIG_HOME":str(envhome),"XDG_CACHE_HOME":str(envhome),"XDG_DATA_HOME":str(envhome),"LC_ALL":"C.UTF-8","LANG":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1","PYTHONNOUSERSITE":"1","PIP_CONFIG_FILE":"/dev/null","PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","GIT_ALLOW_PROTOCOL":"file","GIT_LFS_SKIP_SMUDGE":"1"}
        deadline=time.monotonic()+900
        def run(label,args,seconds=120,cwd=dest,child_env=env):
            remaining=min(seconds,deadline-time.monotonic())
            need(remaining>0,"STAGE_DEADLINE")
            out=logs/(label+".out");err=logs/(label+".err")
            with out.open("xb") as o,err.open("xb") as e:
                proc=subprocess.Popen(tuple(map(str,args)),cwd=cwd,env=child_env,stdin=subprocess.DEVNULL,stdout=o,stderr=e,start_new_session=True)
                try:
                    end=time.monotonic()+remaining
                    while proc.poll() is None:
                        if time.monotonic()>=end or out.stat().st_size+err.stat().st_size>4*1024**2:
                            raise Stop("COMMAND_LIMIT_"+label.upper())
                        time.sleep(.1)
                    try: os.killpg(proc.pid,0)
                    except ProcessLookupError: pass
                    else: raise Stop("PROCESS_GROUP_REMAINS_"+label.upper())
                except BaseException:
                    try: os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError: pass
                    proc.wait(timeout=10)
                    raise
            need(out.stat().st_size+err.stat().st_size<=4*1024**2,"OUTPUT_LIMIT")
            if proc.returncode:
                print(json.dumps({"stage":label,"exit":proc.returncode,"diagnostic":safe_output(out.read_bytes()+err.read_bytes(),home)[-2500:]},sort_keys=True),flush=True)
                raise Stop("COMMAND_FAILED_"+label.upper())
            print("BUILDER_STEP_PASS",label,flush=True)
            return out.read_bytes()
        probe="import sys,sysconfig,platform,json; print(json.dumps([list(sys.version_info[:3]),platform.machine(),sysconfig.get_config_var('SOABI'),sys.prefix]))"
        identity=json.loads(run("runtime",[exe,"-I","-B","-c",probe],30))
        need(identity==[[3,11,18],"x86_64","cpython-311-x86_64-linux-gnu",str(runtime)],"RUNTIME_PROFILE")
        notices=dest/"notices";notices.mkdir()
        for name,data in notice_data.items(): write_once(notices/name,data)
        house=dest/"wheelhouse";house.mkdir()
        for n,v,h,m,p in entries:
            target=house/p.name
            with p.open("rb") as src,target.open("xb") as dst: shutil.copyfileobj(src,dst)
            need(hashlib.sha256(target.read_bytes()).hexdigest()==h,"WHEEL_COPY_HASH")
        venv=dest/"venv"
        run("venv",[exe,"-I","-B","-m","venv","--without-pip","--copies",venv],90)
        python=venv/"bin/python"
        need(python.is_file() and python.resolve().is_relative_to(venv),"VENV_CUSTODY")
        invcode=r'''
import hashlib,importlib.metadata as m,json,pathlib,re,sys,sysconfig
prefix=pathlib.Path(sys.prefix).resolve()
base=pathlib.Path(sys.base_prefix).resolve()
if prefix!=pathlib.Path(sys.argv[1]) or base!=pathlib.Path(sys.argv[2]):
    raise RuntimeError("venv prefix mismatch")
site=pathlib.Path(sysconfig.get_path("purelib")).resolve()
if not site.is_relative_to(prefix):
    raise RuntimeError("site origin mismatch")
rows=[]
for d in m.distributions(path=[str(site)]):
    files=[f for f in d.files or [] if re.fullmatch(r"[^/]+\.dist-info/METADATA",str(f))]
    if len(files)!=1:
        raise RuntimeError("primary metadata missing or ambiguous")
    q=pathlib.Path(d.locate_file(files[0])).resolve(strict=True)
    if not q.is_relative_to(site) or q.stat().st_size>2097152:
        raise RuntimeError("metadata origin or bounds")
    rows.append([d.metadata["Name"],d.version,hashlib.sha256(q.read_bytes()).hexdigest()])
print(json.dumps(rows))
'''
        need(json.loads(run("empty_venv",[python,"-I","-B","-c",invcode,venv,runtime],30))==[],"VENV_NOT_EMPTY")
        pip_entry=next(x for x in entries if x[0]=="pip")
        pip_lock=dest/"pip-lock.txt"
        write_once(pip_lock,("pip==26.3 --hash=sha256:"+pip_entry[2]+"\n").encode())
        pip_base=["--isolated","--disable-pip-version-check","--no-input","--keyring-provider","disabled"]
        install_flags=["install","--no-index","--only-binary=:all:","--require-hashes","--no-cache-dir","--find-links",house]
        bootstrap="import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('pip',run_name='__main__')"
        run("pip_bootstrap",[python,"-I","-B","-c",bootstrap,house/pip_entry[4].name,*pip_base,*install_flags,"--no-deps","-r",pip_lock],120)
        def check_inventory(label,expected):
            items=json.loads(run(label,[python,"-I","-B","-c",invcode,venv,runtime],30))
            actual={(norm(n),v,h) for n,v,h in items}
            need(len(items)==len(actual) and actual=={(n,v,m) for n,v,h,m,p in expected},"INSTALLED_GRAPH")
        check_inventory("pip_inventory",[pip_entry])
        builder_rows=[x for x in entries if x[0]!="pip"]
        build_lock=dest/"builder-lock.txt"
        write_once(build_lock,("".join(n+"=="+v+" --hash=sha256:"+h+"\n" for n,v,h,m,p in sorted(builder_rows))).encode())
        report=dest/"pip-report.json"
        cmd=[python,"-I","-B","-m","pip",*pip_base,*install_flags,"-r",build_lock]
        run("resolve",[*cmd,"--dry-run","--ignore-installed","--report",report],120)
        resolved=json.loads(raw_file(report,2*1024**2))
        expected={x[0]:x for x in builder_rows};seen=set()
        for item in resolved["install"]:
            n=norm(item["metadata"]["name"])
            need(n in expected and n not in seen,"RESOLVED_GRAPH")
            row=expected[n];info=item["download_info"]
            need(item["metadata"]["version"]==row[1] and info["archive_info"]["hashes"]["sha256"]==row[2] and info["url"]==(house/row[4].name).as_uri() and item.get("is_direct") is False,"RESOLVED_IDENTITY")
            seen.add(n)
        need(seen==set(expected),"RESOLVED_GRAPH")
        run("install",cmd,180)
        run("pip_check",[python,"-I","-B","-m","pip",*pip_base,"check"],60)
        check_inventory("builder_inventory",entries)
        dump(dest/"builder-complete.json",{"operation":OP,"packages":7,"graph":"PASS","notice_files":len(notice_data),"status":"PASS"})
        print(json.dumps({"operation":OP,"status":"BUILDER_ENVIRONMENT_PASS","packages":7,"notice_files":len(notice_data),"native_build":"NOT_PERFORMED","acceptance_credit":0}),flush=True)
        # The original source checkouts and staged executable remain untouched.
        registry=dest/"registry"
        shutil.copytree(work/"vcpkg-source",registry,symlinks=True)
        tool=registry/"vcpkg"
        need(not os.path.lexists(tool),"TOOL_DESTINATION")
        shutil.copyfile(archives/"vcpkg",tool)
        need(tool.stat().st_size==TOOL["bytes"] and hashlib.sha256(tool.read_bytes()).hexdigest()==TOOL["sha256"],"TOOL_COPY_PIN")
        tool.chmod(0o700)
        manifest=dest/"manifest";manifest.mkdir()
        triplets=dest/"triplets";triplets.mkdir()
        downloads=dest/"downloads";downloads.mkdir()
        ports=[{"name":"libavif","features":["aom","dav1d"]} if p=="libavif" else p for p in ROOTS]
        dump(manifest/"vcpkg.json",{"name":"pilotodin-dev-pillow-native","version-string":"1","builtin-baseline":SOURCES[1][2],"dependencies":ports})
        write_once(triplets/"pilotodin-x64-linux.cmake",b"set(VCPKG_TARGET_ARCHITECTURE x64)\nset(VCPKG_CRT_LINKAGE dynamic)\nset(VCPKG_LIBRARY_LINKAGE dynamic)\nset(VCPKG_BUILD_TYPE release)\nset(VCPKG_CMAKE_SYSTEM_NAME Linux)\nset(VCPKG_FIXUP_ELF_RPATH ON)\nset(X_VCPKG_FORCE_VCPKG_X_LIBRARIES ON)\n")
        plan_env=dict(env,PATH=str(venv/"bin")+":/usr/bin:/bin",VCPKG_ROOT=str(registry),VCPKG_DISABLE_METRICS="1",VCPKG_BINARY_SOURCES="clear",VCPKG_DOWNLOADS=str(downloads),VCPKG_MAX_CONCURRENCY="2",VCPKG_FORCE_SYSTEM_BINARIES="1",X_VCPKG_ASSET_SOURCES="clear;x-block-origin")
        run("registry_head",["/usr/bin/git","rev-parse","HEAD"],20,cwd=registry,child_env=plan_env)
        need((logs/"registry_head.out").read_text().strip()==SOURCES[1][2],"REGISTRY_COPY_PIN")
        raw=run("native_plan",[tool,"install","--triplet=pilotodin-x64-linux","--host-triplet=x64-linux","--x-manifest-root="+str(manifest),"--x-install-root="+str(dest/"installed"),"--overlay-triplets="+str(triplets),"--binarysource=clear","--disable-metrics","--dry-run","--no-downloads"],180,child_env=plan_env)
        plan=safe_output(raw,home)
        need(len(plan)<=24000 and all(p in plan for p in ROOTS),"PLAN_OUTPUT_INCOMPLETE")
        need(not (dest/"installed"/"vcpkg"/"status").exists() or not (dest/"installed"/"vcpkg"/"status").read_bytes().strip(),"UNEXPECTED_NATIVE_INSTALL")
        dump(dest/"plan-complete.json",{"operation":OP,"status":"PLAN_READY_REVIEW_REQUIRED","builder_packages":7,"plan_sha256":hashlib.sha256(raw).hexdigest(),"root_ports":13,"native_build":"NOT_PERFORMED"})
        print(json.dumps({"operation":OP,"status":"PLAN_READY_REVIEW_REQUIRED","builder_packages":7,"root_ports":13,"plan_sha256":hashlib.sha256(raw).hexdigest(),"plan":plan,"native_build":"NOT_PERFORMED","native_asset_policy":"NO_DOWNLOADS_BLOCK_ORIGIN","network_sandbox":False,"acceptance_credit":0},sort_keys=True),flush=True)
if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(json.dumps({"operation":OP,"status":"STOP","reason":str(exc) if isinstance(exc,Stop) and re.fullmatch(r"[A-Z0-9_]+",str(exc)) else type(exc).__name__,"recovery":"PRESERVE_PRIVATE_BUILDER_JOURNAL_NO_REPLAY","acceptance_credit":0},sort_keys=True),flush=True)
        sys.exit(1)
