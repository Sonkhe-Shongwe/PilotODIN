"""Exact private native dependency build only. Never run as root; no application installation."""
import fcntl, hashlib, json, os, pathlib, platform, pwd, re, shutil, signal, stat, subprocess, sys, time
Path=pathlib.Path
OP="P4-WSL-V21-PILLOW-NATIVE-BUILD-20261202"
PLAN_OP="P4-WSL-V21-PILLOW-BUILDER-PLAN-20261202"
PLAN_HASH="95ea3e80f929a53b06eafca327f3d2ff662a69e8949f2af46175658c0954e3ef"
REGISTRY="ba33ef1a2fb3c6519e819cd767bb8fd1677f1323"
TOOL_HASH="8b10d43c1392a2d51622b1e439cb952289dcf56cbb595eb935847e79fe00d303"

SPECS=[
  "aom:pilotodin-x64-linux@3.15.3",
  "brotli:pilotodin-x64-linux@1.2.1",
  "bzip2[core,tool]:pilotodin-x64-linux@1.0.8#6",
  "dav1d:pilotodin-x64-linux@1.5.5",
  "freetype[brotli,bzip2,core,png,zlib]:pilotodin-x64-linux@2.15.0",
  "fribidi:x64-linux@1.0.18",
  "fribidi:pilotodin-x64-linux@1.0.18",
  "harfbuzz[core,freetype]:pilotodin-x64-linux@15.1.0#1",
  "lcms:pilotodin-x64-linux@2.19.1#1",
  "libavif[aom,core,dav1d]:pilotodin-x64-linux@1.4.2#1",
  "libiconv:x64-linux@1.19#1",
  "libiconv:pilotodin-x64-linux@1.19#1",
  "libjpeg-turbo:pilotodin-x64-linux@3.2.1#1",
  "liblzma:pilotodin-x64-linux@5.8.4",
  "libpng:pilotodin-x64-linux@1.6.59#1",
  "libwebp[core,libwebpmux,nearlossless,simd]:pilotodin-x64-linux@1.6.0#3",
  "libxau:pilotodin-x64-linux@1.0.12#2",
  "libxcb:pilotodin-x64-linux@1.17.0",
  "libxdmcp:pilotodin-x64-linux@1.1.5#1",
  "libxml2[core,iconv,tools,zlib]:x64-linux@2.15.4",
  "libxml2[core,iconv,zlib]:pilotodin-x64-linux@2.15.4",
  "libxslt[core,profiler,thread,tools]:x64-linux@1.1.45",
  "libxslt[core,profiler,thread]:pilotodin-x64-linux@1.1.45",
  "libyuv:pilotodin-x64-linux@1916",
  "openjpeg:pilotodin-x64-linux@2.5.4",
  "pthread:pilotodin-x64-linux@3.0.0#2",
  "pthread-stubs:pilotodin-x64-linux@0.5#1",
  "pthreads:pilotodin-x64-linux@3.0.0#14",
  "tiff[core,jpeg,lzma,zip]:pilotodin-x64-linux@4.7.2",
  "vcpkg-cmake:x64-linux@2026-11-09",
  "vcpkg-cmake-config:x64-linux@2026-07-21",
  "vcpkg-cmake-get-vars:x64-linux@2025-05-29",
  "vcpkg-make:x64-linux@2026-07-09#2",
  "vcpkg-tool-meson:x64-linux@1.12.1#2",
  "xcb-proto:pilotodin-x64-linux@1.17.0",
  "xcb-util-m4:pilotodin-x64-linux@2022-07-01",
  "xorg-macros:pilotodin-x64-linux@1.20.2#1",
  "xproto:pilotodin-x64-linux@2021.5",
  "zlib:x64-linux@1.4",
  "zlib:pilotodin-x64-linux@1.4"
]
PORT_PINS={
  "aom": "8a96094bb112877fbfd6ac7b4f21166041464db6",
  "brotli": "650d25d51e93c1903a56550b90b87fda0732846d",
  "bzip2": "d91aac67a2427824b142d9e95a54195dc76cf790",
  "dav1d": "41d3b97a2a59d753d17d0b70fcde8ffe221e0e73",
  "freetype": "32718ec0abf216d61ddb999fb1bc09a096e00794",
  "fribidi": "1ecac4b05086012c997b54161875365592be4030",
  "harfbuzz": "08a5268eab2bb289d63164d4396385259327ebda",
  "lcms": "0443c4f8c3e6c59ead9908c9d45614db2e344418",
  "libavif": "2b8e42622c8e3da722e0e1885a58b9f8b0b7dd58",
  "libiconv": "357e8c7ff3259e05a1100f9844be6937b5adecd6",
  "libjpeg-turbo": "644ad93c41c49751e66e655f62ef807cec841f62",
  "liblzma": "4c3b02fa4e8be4aacaf77e984f5295d29e4b1b62",
  "libpng": "d993266df0e9586408b4c79ad0b913ad898f4ec6",
  "libwebp": "0bb0ce933f670cb11085a3dcaccb9205792d1aae",
  "libxau": "18a0fe48275d8aefbc7e9a5fc1fd280be3921861",
  "libxcb": "81956238a1b620565e47e74991bedd6995776277",
  "libxdmcp": "ecb82b821a91ab72216b8d82a3fd780e8bca8687",
  "libxml2": "1f147e852aff255f9a6cba762bf35e30f2f22e6c",
  "libxslt": "9f0fb793523ffd335ed565a4ebc4583110a75e7e",
  "libyuv": "ee4b5006c79ba8105a1428814cccca7eb09006c3",
  "openjpeg": "c09bf7ec1ee19e046fc9a976e97200652a8d5cba",
  "pthread": "9aefc82414d12559b5d1b39a39141663d17a4607",
  "pthread-stubs": "dc681abb0ab782327a037ecbd386f2eff0f6e98e",
  "pthreads": "682ffa0993dc2c6ee5dcc251d5320791ba9e99e7",
  "tiff": "50e0db0e7f271ae49f562652584d808fc1868100",
  "vcpkg-cmake": "0b7dd502017ef7ccffa2638e29f203fee7b3d964",
  "vcpkg-cmake-config": "fc3dbafd51847b5a4d427455c73a7f77527cd676",
  "vcpkg-cmake-get-vars": "0159dd531d9fc87f4443b1db1253855c63662c7c",
  "vcpkg-make": "369095c106df3dcd540dabc8b833f04470b7b30b",
  "vcpkg-tool-meson": "e4e4da257232d9cdb8303c53b0987486f4a3f34d",
  "xcb-proto": "6300ec87d6e0bf78c399a40bb4a4617a6ab42ec6",
  "xcb-util-m4": "90869f4d70cd5c30aa51aca6be0b396d4aaa8415",
  "xorg-macros": "3c33a94cbd6c32fdcea9598b5b91a8f8219ffb24",
  "xproto": "87380da9aee29c1b8ff99f80c8a0a0fa82d75cea",
  "zlib": "70441b06a856824248bc5a81a9cc6adc57636a36"
}

ROOTS=("brotli","freetype","harfbuzz","fribidi","libjpeg-turbo","zlib","libpng","tiff","lcms","openjpeg","libwebp","libavif","libxcb")
class Stop(ValueError): pass
def need(ok,reason):
    if not ok: raise Stop(reason)
def private(p):
    s=p.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and not s.st_mode&0o077 and p.resolve()==p,"PRIVATE_DIRECTORY")
    return p
def raw(p,limit):
    st=p.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and not st.st_mode&0o022 and st.st_size<=limit,"FILE_CUSTODY")
    return p.read_bytes()
def digest(p):
    with p.open("rb") as fp: return hashlib.file_digest(fp,"sha256").hexdigest()
def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def write(p,data):
    with p.open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def dump(p,obj):
    write(p,(json.dumps(obj,sort_keys=True)+"\n").encode())
def split_spec(s):
    m=re.fullmatch(r"([a-z0-9-]+)(?:\[([a-z0-9,-]+)\])?:(pilotodin-x64-linux|x64-linux)@([^ \t\n]+)",s)
    need(m is not None,"SPEC_SYNTAX")
    name,features,arch,version=m.groups()
    return (name,arch),version,set(features.split(",")) if features else {"core"}
def parse_plan(data):
    result=[]
    for line in data.decode("utf-8","replace").splitlines():
        s=line.strip()
        if s.startswith("* "): s=s[2:].strip()
        if re.fullmatch(r"[a-z0-9-]+(?:\[[a-z0-9,-]+\])?:(?:pilotodin-x64-linux|x64-linux)@[^ \t\n]+",s):
            result.append(s)
    need(len(result)==40 and len(set(result))==40 and set(result)==set(SPECS),"NATIVE_PLAN_DRIFT")
    return result
def parse_status(data):
    expected={k:(v,features) for k,v,features in map(split_spec,SPECS)}
    core={};features={}
    for block in data.decode("utf-8").split("\n\n"):
        if not block.strip(): continue
        fields={}
        for line in block.splitlines():
            if not line or line[0].isspace(): continue
            k,sep,v=line.partition(":")
            need(sep and k not in fields,"STATUS_FORMAT")
            fields[k]=v.strip()
        key=(fields.get("Package"),fields.get("Architecture"))
        need(key in expected and fields.get("Status")=="install ok installed","UNEXPECTED_NATIVE_STATUS")
        feature=fields.get("Feature","core")
        fs=features.setdefault(key,set())
        need(feature not in fs,"DUPLICATE_NATIVE_FEATURE")
        fs.add(feature)
        if feature=="core":
            version=fields["Version"]
            port=fields.get("Port-Version","0")
            if port!="0": version+="#"+port
            need(key not in core and version==expected[key][0],"NATIVE_VERSION_DRIFT")
            core[key]=version
    need(set(core)==set(expected) and all(features[k]==v[1] for k,v in expected.items()),"NATIVE_INSTALLED_GRAPH")
    return core
def redacted(data,home):
    s=data.decode("utf-8","replace").replace(str(home),"<private>")
    return re.sub(r"https?://\S+","[URL]",s)
def main():
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04" and "microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',Path("/etc/os-release").read_text(),re.M),"NOBLE_SCOPE")
    os.umask(0o077)
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME_SCOPE")
    base=private(home/"PilotODIN-DevBridge-v2")
    lock=base/"stage.lock"
    need(raw(lock,2)==b"1\n","LOCK_BINDING")
    with lock.open("rb") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        need(shutil.disk_usage(base).free>=12*1024**3,"DISK_FLOOR")
        previous=private(base/"pillow-builder-plan-20261202")
        inputs=private(base/"pillow-inputs-20261201")
        prior=json.loads(raw(previous/"plan-complete.json",65536))
        builder=json.loads(raw(previous/"builder-complete.json",65536))
        need(prior=={"operation":PLAN_OP,"status":"PLAN_READY_REVIEW_REQUIRED","builder_packages":7,"plan_sha256":PLAN_HASH,"root_ports":13,"native_build":"NOT_PERFORMED"} and builder=={"operation":PLAN_OP,"packages":7,"graph":"PASS","notice_files":5,"status":"PASS"},"PRIOR_RECEIPT")
        p=raw(previous/"logs"/"native_plan.out",4*1024**2)
        need(hashlib.sha256(p).hexdigest()==PLAN_HASH,"PLAN_HASH")
        parse_plan(p)
        # Source and manifest identities, independent of the previous plan copy.
        manifest=raw(previous/"manifest"/"vcpkg.json",65536)
        ports=[{"name":"libavif","features":["aom","dav1d"]} if n=="libavif" else n for n in ROOTS]
        need(json.loads(manifest)=={"name":"pilotodin-dev-pillow-native","version-string":"1","builtin-baseline":REGISTRY,"dependencies":ports},"MANIFEST_DRIFT")
        triplet=raw(previous/"triplets"/"pilotodin-x64-linux.cmake",65536)
        need(triplet==b"set(VCPKG_TARGET_ARCHITECTURE x64)\nset(VCPKG_CRT_LINKAGE dynamic)\nset(VCPKG_LIBRARY_LINKAGE dynamic)\nset(VCPKG_BUILD_TYPE release)\nset(VCPKG_CMAKE_SYSTEM_NAME Linux)\nset(VCPKG_FIXUP_ELF_RPATH ON)\nset(X_VCPKG_FORCE_VCPKG_X_LIBRARIES ON)\n","TRIPLET_DRIFT")
        registry_src=inputs/"vcpkg-source"
        st=registry_src.lstat()
        need(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode&0o022 and registry_src.resolve()==registry_src,"REGISTRY_CUSTODY")
        env0={"PATH":"/usr/bin:/bin","HOME":str(private(inputs/"git-home")),"LC_ALL":"C","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0","GIT_ALLOW_PROTOCOL":"file"}
        def git(path,*args):
            return subprocess.check_output(["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","core.fsmonitor=false",*args],cwd=path,env=env0,stderr=subprocess.PIPE,timeout=60).decode().strip()
        need(git(registry_src,"rev-parse","HEAD")==REGISTRY and not git(registry_src,"status","--porcelain","--untracked-files=all"),"REGISTRY_DRIFT")
        for name,pin in PORT_PINS.items():
            need(blob(raw(registry_src/"ports"/name/"portfile.cmake",512*1024))==pin,"PORT_RECIPE_PIN")
        for rel,pin in {"scripts/vcpkg-tools.json":"5e860c9762abfe21edfcb1245e7d18a436261b55","scripts/cmake/vcpkg_find_acquire_program.cmake":"0545a4a7015cf5d25b8c8c459436ddd70d110ba7","scripts/cmake/vcpkg_find_acquire_program(NASM).cmake":"eda7b5d97fe3c51b47f1058a6ec06df3ec60e028","scripts/cmake/vcpkg_find_acquire_program(MESON).cmake":"0774cd930b8623aaabf8df62a367cce383039f77"}.items():
            need(blob(raw(registry_src/rel,2*1024**2))==pin,"TOOL_RECIPE_PIN")
        tool_src=inputs/"archives"/"vcpkg"
        need(len(raw(tool_src,8639624))==8639624 and digest(tool_src)==TOOL_HASH,"TOOL_PIN")
        for tool in ("cc","c++","nasm","make","cmake","ninja","pkg-config","autoconf","automake","libtoolize","m4","bison","flex","gperf","zip","unzip","git","perl","python3","tar"):
            p=Path("/usr/bin")/tool
            need(p.is_file() and p.resolve().stat().st_uid==0,"SYSTEM_TOOL_MISSING")
        nasm=subprocess.check_output(["/usr/bin/dpkg-query","-W","-f=${Version}","nasm"],env=env0,timeout=15).decode()
        need(nasm=="2.16.01-1build1","NASM_VERSION")
        dest=base/"pillow-native-build-20261202"
        need(not os.path.lexists(dest),"ATTEMPT_ALREADY_RESERVED")
        dest.mkdir(mode=0o700)
        dump(dest/"reserved.json",{"operation":OP,"previous_plan":PLAN_HASH,"package_specs":40,"registry":REGISTRY,"seconds":7200,"concurrency":2})
        for n in ("home","tmp","downloads","manifest","triplets","logs"): (dest/n).mkdir()
        registry=dest/"registry"
        shutil.copytree(registry_src,registry,symlinks=True)
        need(git(registry,"rev-parse","HEAD")==REGISTRY and not git(registry,"status","--porcelain","--untracked-files=all"),"REGISTRY_COPY_DRIFT")
        tool=registry/"vcpkg"
        need(not os.path.lexists(tool),"TOOL_DESTINATION")
        shutil.copyfile(tool_src,tool)
        need(digest(tool)==TOOL_HASH,"TOOL_COPY_PIN")
        tool.chmod(0o700)
        write(dest/"manifest"/"vcpkg.json",manifest)
        write(dest/"triplets"/"pilotodin-x64-linux.cmake",triplet)
        venv=private(previous/"venv")
        env={"PATH":str(venv/"bin")+":/usr/bin:/bin","HOME":str(dest/"home"),"TMPDIR":str(dest/"tmp"),"XDG_CONFIG_HOME":str(dest/"home"),"XDG_CACHE_HOME":str(dest/"home"),"XDG_DATA_HOME":str(dest/"home"),"LC_ALL":"C.UTF-8","LANG":"C.UTF-8","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","GIT_ALLOW_PROTOCOL":"https:file","GIT_LFS_SKIP_SMUDGE":"1","GIT_CONFIG_COUNT":"2","GIT_CONFIG_KEY_0":"http.sslVerify","GIT_CONFIG_VALUE_0":"true","GIT_CONFIG_KEY_1":"credential.helper","GIT_CONFIG_VALUE_1":"","VCPKG_ROOT":str(registry),"VCPKG_DISABLE_METRICS":"1","VCPKG_BINARY_SOURCES":"clear","VCPKG_DOWNLOADS":str(dest/"downloads"),"VCPKG_MAX_CONCURRENCY":"2","PIP_CONFIG_FILE":"/dev/null","PIP_NO_INDEX":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1","PYTHONNOUSERSITE":"1","PYTHONDONTWRITEBYTECODE":"1","MAX_CONCURRENCY":"2"}
        args=[str(tool),"install","--triplet=pilotodin-x64-linux","--host-triplet=x64-linux","--x-manifest-root="+str(dest/"manifest"),"--x-install-root="+str(dest/"installed"),"--overlay-triplets="+str(dest/"triplets"),"--binarysource=clear","--disable-metrics"]
        deadline=time.monotonic()+7200
        def run(label,argv,e,seconds):
            log=dest/"logs"/(label+".log")
            started=time.monotonic()
            last=started
            with log.open("xb") as f:
                p=subprocess.Popen(argv,cwd=dest,env=e,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    end=min(deadline,started+seconds)
                    while p.poll() is None:
                        now=time.monotonic()
                        if now>=end or log.stat().st_size>64*1024**2 or shutil.disk_usage(base).free<8*1024**3:
                            raise Stop("NATIVE_COMMAND_LIMIT")
                        if now-last>=60:
                            print("NATIVE_BUILD_RUNNING",label,"elapsed_seconds",int(now-started),flush=True);last=now
                        time.sleep(.5)
                    try: os.killpg(p.pid,0)
                    except ProcessLookupError: pass
                    else: raise Stop("PROCESS_GROUP_REMAINS")
                except BaseException:
                    try: os.killpg(p.pid,signal.SIGKILL)
                    except ProcessLookupError: pass
                    p.wait(timeout=15)
                    raise
                f.flush();os.fsync(f.fileno())
            dump(dest/(label+"-exit.json"),{"exit":p.returncode,"elapsed_seconds":int(time.monotonic()-started)})
            if p.returncode:
                with log.open("rb") as fp:
                    fp.seek(max(0,log.stat().st_size-16384))
                    tail=redacted(fp.read(16384),home)
                print(json.dumps({"stage":label,"exit":p.returncode,"diagnostic":tail[-5000:]},sort_keys=True),flush=True)
                raise Stop("NATIVE_COMMAND_FAILED_"+label.upper())
            return log
        plan_env=dict(env,GIT_ALLOW_PROTOCOL="file",VCPKG_FORCE_SYSTEM_BINARIES="1",X_VCPKG_ASSET_SOURCES="clear;x-block-origin")
        plan_log=run("preflight",args+["--dry-run","--no-downloads"],plan_env,180)
        parse_plan(raw(plan_log,4*1024**2))
        print("NATIVE_PREFLIGHT_PASS 40/40",flush=True)
        dump(dest/"issued.json",{"operation":OP,"package_specs":40,"scope":"pinned_registry_source_build","native_tool_acquisition":"registry_recipes_only","independent_network_sandbox":False})
        log=run("native",args,env,7200)
        # Actual plan and actual installed graph must both match the reviewed set.
        parse_plan(raw(log,64*1024**2))
        installed=dest/"installed"
        status=raw(installed/"vcpkg"/"status",8*1024**2)
        core=parse_status(status)
        notices=[];unresolved=[]
        for (name,arch),version in sorted(core.items()):
            p=installed/arch/"share"/name/"copyright"
            if p.is_file() and not p.is_symlink():
                data=raw(p,4*1024**2)
                notices.append({"package":name,"triplet":arch,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
                if not data: unresolved.append({"package":name,"triplet":arch,"reason":"EMPTY_NOTICE"})
            else: unresolved.append({"package":name,"triplet":arch,"reason":"NOTICE_ABSENT"})
        prefix=installed/"pilotodin-x64-linux"
        need((prefix/"include").is_dir() and (prefix/"lib").is_dir(),"NATIVE_PREFIX_MISSING")
        result={"operation":OP,"status":"NATIVE_GRAPH_PASS_NOTICE_REVIEW_REQUIRED","native_packages":len(core),"host_packages":sum(k[1]=="x64-linux" for k in core),"target_packages":sum(k[1]=="pilotodin-x64-linux" for k in core),"native_status_sha256":hashlib.sha256(status).hexdigest(),"notices":notices,"unresolved_notices":unresolved,"pillow_wheel":"NOT_BUILT","application_install":"NOT_PERFORMED","network_sandbox":False,"acceptance_credit":0}
        dump(dest/"complete.json",result)
        print(json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":
    try: main()
    except BaseException as exc:
        print(json.dumps({"operation":OP,"status":"STOP","reason":str(exc) if isinstance(exc,Stop) and re.fullmatch(r"[A-Z0-9_]+",str(exc)) else type(exc).__name__,"recovery":"PRESERVE_PRIVATE_NATIVE_JOURNAL_NO_REPLAY","acceptance_credit":0},sort_keys=True),flush=True)
        sys.exit(1)
