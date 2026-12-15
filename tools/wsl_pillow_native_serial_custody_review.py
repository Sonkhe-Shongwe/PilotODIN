"""Exact private native dependency build only. Never run as root; no application installation."""
import fcntl, hashlib, json, os, pathlib, platform, pwd, re, shutil, signal, stat, subprocess, sys, time
Path=pathlib.Path
OP="P4-WSL-V21-PILLOW-NATIVE-SERIAL-CUSTODY-REVIEW-20261202"
ORIGINAL_OP="P4-WSL-V21-PILLOW-NATIVE-BUILD-20261202"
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
def parse_status(data,specs=SPECS):
    expected={k:(v,features) for k,v,features in map(split_spec,specs)}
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

COMPLETED=[
  "brotli:pilotodin-x64-linux@1.2.1",
  "bzip2[core,tool]:pilotodin-x64-linux@1.0.8#6",
  "freetype[brotli,bzip2,core,png,zlib]:pilotodin-x64-linux@2.15.0",
  "fribidi:x64-linux@1.0.18",
  "fribidi:pilotodin-x64-linux@1.0.18",
  "libpng:pilotodin-x64-linux@1.6.59#1",
  "vcpkg-cmake:x64-linux@2026-11-09",
  "vcpkg-cmake-config:x64-linux@2026-07-21",
  "vcpkg-cmake-get-vars:x64-linux@2025-05-29",
  "vcpkg-tool-meson:x64-linux@1.12.1#2",
  "zlib:pilotodin-x64-linux@1.4"
]
PENDING=[
  "aom:pilotodin-x64-linux@3.15.3",
  "dav1d:pilotodin-x64-linux@1.5.5",
  "harfbuzz[core,freetype]:pilotodin-x64-linux@15.1.0#1",
  "lcms:pilotodin-x64-linux@2.19.1#1",
  "libavif[aom,core,dav1d]:pilotodin-x64-linux@1.4.2#1",
  "libiconv:x64-linux@1.19#1",
  "libiconv:pilotodin-x64-linux@1.19#1",
  "libjpeg-turbo:pilotodin-x64-linux@3.2.1#1",
  "liblzma:pilotodin-x64-linux@5.8.4",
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
  "vcpkg-make:x64-linux@2026-07-09#2",
  "xcb-proto:pilotodin-x64-linux@1.17.0",
  "xcb-util-m4:pilotodin-x64-linux@2022-07-01",
  "xorg-macros:pilotodin-x64-linux@1.20.2#1",
  "xproto:pilotodin-x64-linux@2021.5",
  "zlib:x64-linux@1.4"
]
CACHE=[
  {
    "filename": "bzip2-1.0.8.tar.gz",
    "bytes": 810029,
    "sha512": "083f5e675d73f3233c7930ebe20425a533feedeaaa9d8cc86831312a6581cefbe6ed0d08d2fa89be81082f2a5abdabca8b3c080bf97218a1bd59dc118a30b9f3"
  },
  {
    "filename": "cmake-4.4.5-linux-x86_64.tar.gz",
    "bytes": 64865573,
    "sha512": "d25a395e3828998e0cfd06d8fcc7c5ae235a6709e3148b4819ef4c6dae16638cc620f0df0de514015603c765cc2e6e5c210243533c0610662fad6f43b7d220dd"
  },
  {
    "filename": "freetype-freetype-VER-2-15-0.tar.gz",
    "bytes": 2591768,
    "sha512": "ee8e234a8cf13b89698480e4805516ace966d94ffa8054825ba3bc3f28069fba51a7939b7ec3e99ec6cbb18519be5b74840f16faefcf58eff24911f777866905"
  },
  {
    "filename": "fribidi-fribidi-v1.0.18.tar.gz",
    "bytes": 2168230,
    "sha512": "639b806d28416b9c6fd053ebe112cfc0bbcd6e19bb947a7ec2746ff7006e8f5f3815f04a231621c170a7316a88eb10b3a65e1e221a1ce1adf9ce71fda216645f"
  },
  {
    "filename": "google-brotli-v1.2.1.tar.gz",
    "bytes": 646598,
    "sha512": "460591287d428c8b5a8a2766b5b424d14501fcda12c7118b8f3cc4bfae44b90ac75ca156557f07b6e22542612724d904533e5f70019be07dbbb604c46f03ab69"
  },
  {
    "filename": "harfbuzz-harfbuzz-15.1.0.tar.gz",
    "bytes": 39184393,
    "sha512": "65b7a0ca1a5fa6b1508384e8b777050e3370c88e48f82b2e90d2f194c9b9b49b0045b7106ad70d29f33a737848518dbb05892b2fac2b6ff2b6d33b30362b34d4"
  },
  {
    "filename": "madler-zlib-v1.4.tar.gz",
    "bytes": 1569065,
    "sha512": "67f3ce120210a69aa05cece6f76d5f45b50d947c095169f0d699732d0182d7d04aec1af56a3fc6bbcc2af91a57e099cd73980b17f7d96ad90aeabbeaafbf1cbc"
  },
  {
    "filename": "meson-1.12.1-COPYING",
    "bytes": 11358,
    "sha512": "98f6b79b778f7b0a15415bd750c3a8a097d650511cb4ec8115188e115c47053fe700f578895c097051c9bc3dfb6197c2b13a15de203273e1a3218884f86e90e8"
  },
  {
    "filename": "meson-1.12.1.tar.gz",
    "bytes": 5091918,
    "sha512": "0cc8434dbdfb2e32dd98277ca37c221c1e720dfc2922d49c749e0c70ec0a5e23bf4e15378814e2f17b1dc65ec6ec93d23df5ec31b2f7ed995a4ae36f4522c24a"
  },
  {
    "filename": "ninja-linux-1.13.2.zip",
    "bytes": 134040,
    "sha512": "714b900cf10b7ecb1b641c91f4ef696250c64984e5955a8088e4a538d6e8077f43e55f6da47efcedbe316c68d51a9e98feff51734eb0eac1b17aa85af5698753"
  },
  {
    "filename": "pnggroup-libpng-v1.6.59.tar.gz",
    "bytes": 1600400,
    "sha512": "2d753e764846a0a75a10f2a00c6f4ae23d2ae37237c69d59d5e619da3f143d59f4ea9ce29c1fb39435df1cef77877c83b042a2275934c353a6603061da2d2dd9"
  }
]

HELPER_ORIGINAL="0351f271a4d5f78c6f21aeea3eed72785ecbaaed"
HELPER_PATCHED="3789069b71dd7a95990befe89bbe98bc3cbaba96"
JOURNAL_HASH="6e642ac9acb48ee6e9756057fd9efcf4c158c582ce2256c8c72d2edd6fa318e0"
def serial_plan(data):
    rows=[];section=""
    for line in data.decode("utf-8","replace").splitlines():
        if line.strip()=="The following packages will be built and installed:":
            need(not rows,"DUPLICATE_PLAN");section="new";continue
        if line.strip() in ("The following packages will be rebuilt:","The following packages will be removed:"):
            raise Stop("COMPLETED_REBUILD_OR_REMOVAL")
        if not line.startswith((" ","\t")):section=""
        if section=="new":
            s=line.strip().removeprefix("* ").strip()
            if not s:continue
            need(s in PENDING,"UNEXPECTED_PLAN_ENTRY")
            rows.append(s)
    need(len(rows)==29 and set(rows)==set(PENDING),"PENDING_PLAN_DRIFT")
    return rows
def original_database(installed):
    db=installed/"vcpkg"
    need(not os.path.lexists(db/"status"),"BASE_STATUS_DRIFT")
    updates=db/"updates";expected=[f"{i:010d}" for i in range(32)]
    need(sorted(p.name for p in updates.iterdir())==expected,"UPDATE_SET_DRIFT")
    combined={};files=[]
    for name in expected:
        data=raw(updates/name,256*1024)
        files.append({"file":"updates/"+name,"sha256":hashlib.sha256(data).hexdigest()})
        for block in data.decode("utf-8").split("\n\n"):
            if not block.strip():continue
            fields={}
            for line in block.splitlines():
                if not line or line[0].isspace():continue
                k,sep,v=line.partition(":")
                need(sep and k not in fields,"STATUS_FORMAT")
                fields[k]=v.strip()
            combined[(fields["Package"],fields["Architecture"],fields.get("Feature","core"))]=block
    need(hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()==JOURNAL_HASH,"JOURNAL_DRIFT")
    parse_status(("\n\n".join(combined.values())+"\n\n").encode(),COMPLETED)
def verify_cache(downloads,exact=False):
    if exact:need({p.name for p in downloads.iterdir()}=={r["filename"] for r in CACHE}|{"tools"},"CACHE_SET_DRIFT")
    for row in CACHE:
        p=downloads/row["filename"];st=p.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and not st.st_mode&0o022 and st.st_size==row["bytes"],"CACHE_CUSTODY")
        with p.open("rb") as f:need(hashlib.file_digest(f,"sha512").hexdigest()==row["sha512"],"CACHE_SHA512")
def installed_witness(installed,helper_pin):
    info=installed/"vcpkg"/"info";result={};lists=set()
    for spec in COMPLETED:
        (name,arch),version,_=split_spec(spec)
        listname=name+"_"+version.split("#")[0]+"_"+arch+".list";lists.add(listname)
        data=raw(info/listname,4*1024**2);result["vcpkg/info/"+listname]=hashlib.sha256(data).hexdigest()
        for rel in data.decode("utf-8").splitlines():
            p=Path(rel)
            need(not p.is_absolute() and ".." not in p.parts and p.parts and p.parts[0]==arch,"LIST_PATH")
            q=installed/p;st=q.lstat()
            if stat.S_ISDIR(st.st_mode):continue
            need(st.st_uid==os.getuid() and q.parent.resolve().is_relative_to(installed),"INSTALLED_CUSTODY")
            if stat.S_ISLNK(st.st_mode):
                need(q.resolve().is_relative_to(installed),"INSTALLED_LINK")
                result[rel]="symlink:"+os.readlink(q)
            else:
                need(stat.S_ISREG(st.st_mode) and not st.st_mode&0o022,"INSTALLED_FILE")
                if rel=="x64-linux/share/vcpkg-tool-meson/vcpkg_install_meson.cmake":
                    need(blob(raw(q,65536))==helper_pin,"HELPER_PIN");result[rel]="approved-helper"
                else:result[rel]=digest(q)
    need("x64-linux/share/vcpkg-tool-meson/vcpkg_install_meson.cmake" in result,"HELPER_NOT_LISTED")
    return result,lists
def backup_evidence(dest,journal):
    snapshot=journal/"original-evidence";snapshot.mkdir()
    files=[dest/n for n in ("reserved.json","issued.json","preflight-exit.json","native-exit.json")]
    files+=list((dest/"logs").glob("*.log"))+list((dest/"installed/vcpkg/updates").iterdir())+list((dest/"installed/vcpkg/info").glob("*.list"))
    for p in (dest/"registry/buildtrees").iterdir():
        if p.is_dir() and not p.is_symlink():
            files.extend(q for q in p.iterdir() if q.is_file() and not q.is_symlink() and q.suffix in (".log",".txt"))
    files.extend((dest/"registry/buildtrees/harfbuzz/pilotodin-x64-linux-rel/meson-logs").glob("*.txt"))
    need(len(files)<=2000,"EVIDENCE_COUNT")
    total=0;index=[]
    for p in files:
        rel=p.relative_to(dest);need(p.resolve()==p,"EVIDENCE_PATH")
        data=raw(p,64*1024**2);total+=len(data);need(total<=256*1024**2,"EVIDENCE_BYTES")
        q=snapshot/rel;q.parent.mkdir(parents=True,exist_ok=True);write(q,data)
        index.append({"file":str(rel),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
    dump(journal/"original-evidence.json",index)
    return len(index)


def main():
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04" and "microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',Path("/etc/os-release").read_text(),re.M),"NOBLE_SCOPE")
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME_SCOPE")
    base=private(home/"PilotODIN-DevBridge-v2")
    lock=base/"stage.lock"
    need(raw(lock,2)==b"1\n","LOCK_BINDING")
    with lock.open("rb") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        dest=private(base/"pillow-native-build-20261202")
        journal=base/"pillow-native-serial-20261202"
        installed=dest/"installed"
        results=[]; faults=[]
        def report(p,limit,category,pin=None):
            rel=str(p.relative_to(base))
            try:
                st=p.lstat()
                checks={"regular":stat.S_ISREG(st.st_mode),"owner":st.st_uid==os.getuid(),"single_link":st.st_nlink==1,"not_group_world_writable":not bool(st.st_mode&0o022),"size_within_limit":st.st_size<=limit,"resolved_path":p.resolve()==p}
                result={"path":rel,"category":category,"bytes":st.st_size,"mode":oct(stat.S_IMODE(st.st_mode)),"links":st.st_nlink,"checks":checks}
                if pin and checks["regular"] and checks["owner"] and checks["resolved_path"] and checks["size_within_limit"] and checks["not_group_world_writable"]:
                    result["pin_match"]=blob(p.read_bytes())==pin
                if not all(checks.values()) or result.get("pin_match") is False: faults.append(result)
                results.append(result)
            except OSError as e:
                faults.append({"path":rel,"category":category,"error":type(e).__name__})
        previous=base/"pillow-builder-plan-20261202"
        inputs=base/"pillow-inputs-20261201"
        for rel,limit in (("plan-complete.json",65536),("builder-complete.json",65536),("logs/native_plan.out",4*1024**2),("manifest/vcpkg.json",65536),("triplets/pilotodin-x64-linux.cmake",65536)):
            report(previous/rel,limit,"prior")
        for name,pin in PORT_PINS.items(): report(inputs/"vcpkg-source/ports"/name/"portfile.cmake",512*1024,"registry",pin)
        for rel,pin in {"scripts/vcpkg-tools.json":"5e860c9762abfe21edfcb1245e7d18a436261b55","scripts/cmake/vcpkg_find_acquire_program.cmake":"0545a4a7015cf5d25b8c8c459436ddd70d110ba7","scripts/cmake/vcpkg_find_acquire_program(NASM).cmake":"eda7b5d97fe3c51b47f1058a6ec06df3ec60e028","scripts/cmake/vcpkg_find_acquire_program(MESON).cmake":"0774cd930b8623aaabf8df62a367cce383039f77"}.items():
            report(inputs/"vcpkg-source"/rel,2*1024**2,"tool_recipe",pin)
        report(inputs/"archives/vcpkg",8639624,"tool_archive")
        for rel,limit in (("reserved.json",65536),("issued.json",65536),("native-exit.json",65536),("preflight-exit.json",65536),("logs/preflight.log",4*1024**2),("manifest/vcpkg.json",65536),("triplets/pilotodin-x64-linux.cmake",65536)):
            report(dest/rel,limit,"original")
        for row in CACHE:report(dest/"downloads"/row["filename"],row["bytes"],"cache")
        for i in range(32):report(installed/"vcpkg/updates"/f"{i:010d}",256*1024,"original_status_update")
        for spec in COMPLETED:
            (name,arch),version,_=split_spec(spec)
            report(installed/"vcpkg/info"/(name+"_"+version.split("#")[0]+"_"+arch+".list"),4*1024**2,"installed_list")
        helper=installed/"x64-linux/share/vcpkg-tool-meson/vcpkg_install_meson.cmake"
        report(helper,65536,"installed_helper",HELPER_ORIGINAL)
        # Check exactly the additional files the snapshot routine would read.
        evidence=list((dest/"logs").glob("*.log"))
        for p in (dest/"registry/buildtrees").iterdir():
            if p.is_dir() and not p.is_symlink():
                evidence.extend(q for q in p.iterdir() if q.is_file() and not q.is_symlink() and q.suffix in (".log",".txt"))
        evidence.extend((dest/"registry/buildtrees/harfbuzz/pilotodin-x64-linux-rel/meson-logs").glob("*.txt"))
        need(len(evidence)<=2000,"EVIDENCE_COUNT")
        for p in evidence: report(p,64*1024**2,"snapshot")
        # Recheck original journal and cache without relaxing the original guards.
        witnesses={}
        for name,fn in (("original_database",lambda:original_database(installed)),("cache_hashes",lambda:verify_cache(dest/"downloads",exact=True)),("completed_files",lambda:installed_witness(installed,HELPER_ORIGINAL))):
            try:
                fn();witnesses[name]="PASS"
            except Exception as e:
                witnesses[name]=str(e) if isinstance(e,Stop) else type(e).__name__
        markers={n:os.path.lexists(journal/n) for n in ("reserved.json","issued.json","original-evidence.json","original-installed-witness.json","preflight-exit.json","native-exit.json","complete.json")}
        state={"journal_present":os.path.lexists(journal),"markers":markers,"base_status_present":os.path.lexists(installed/"vcpkg/status"),"original_harfbuzz_log_unchanged":digest(dest/"registry/buildtrees/harfbuzz/package-pilotodin-x64-linux-rel-out.log")=="ce4ccafb4250dcdb35da98919a500a887350aaa982bf2975b854434f103e02dc"}
        print(json.dumps({"operation":OP,"status":"READ_ONLY_CUSTODY_REVIEW","checked":len(results),"fault_count":len(faults),"faults":faults[:60],"faults_truncated":len(faults)>60,"helper":next((x for x in results if x["category"]=="installed_helper"),None),"witnesses":witnesses,"continuation":state,"network_requests":0,"build_replayed":False,"acceptance_credit":0},sort_keys=True),flush=True)
if __name__=="__main__":
    try: main()
    except Exception as e:
        print(json.dumps({"operation":OP,"status":"STOP","reason":str(e) if isinstance(e,Stop) else type(e).__name__,"network_requests":0,"build_replayed":False,"acceptance_credit":0},sort_keys=True),flush=True)
        sys.exit(1)
