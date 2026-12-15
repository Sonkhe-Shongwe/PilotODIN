"""Read-only reconciliation of the failed native HarfBuzz build; no replay."""
import fcntl, hashlib, json, os, pathlib, platform, pwd, re, shutil, signal, stat, subprocess, sys, time
Path=pathlib.Path
OP="P4-WSL-V21-PILLOW-NATIVE-DIAGNOSTIC-V2-20261202"
INSTALL_OP="P4-WSL-V21-PILLOW-NATIVE-BUILD-20261202"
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

def partial_status(data):
    expected={k:(v,features) for k,v,features in map(split_spec,SPECS)}
    core={};features={};anomalies=[]
    for block in data.decode("utf-8").split("\n\n"):
        if not block.strip(): continue
        fields={}
        for line in block.splitlines():
            if not line or line[0].isspace(): continue
            k,sep,val=line.partition(":")
            need(sep and k not in fields,"STATUS_FORMAT")
            fields[k]=val.strip()
        key=(fields.get("Package"),fields.get("Architecture"))
        need(key in expected,"UNEXPECTED_NATIVE_STATUS")
        feature=fields.get("Feature","core")
        if fields.get("Status")!="install ok installed":
            anomalies.append({"package":key[0],"triplet":key[1],"feature":feature,"status":fields.get("Status")})
            continue
        fs=features.setdefault(key,set())
        need(feature not in fs,"DUPLICATE_NATIVE_FEATURE")
        fs.add(feature)
        if feature=="core":
            version=fields["Version"]
            port=fields.get("Port-Version","0")
            if port!="0": version+="#"+port
            need(key not in core and version==expected[key][0],"NATIVE_VERSION_DRIFT")
            core[key]=version
    complete=[]
    incomplete=[]
    for k,fs in sorted(features.items()):
        row={"package":k[0],"triplet":k[1],"version":core.get(k),"features":sorted(fs)}
        if k in core and fs==expected[k][1]: complete.append(row)
        else: incomplete.append(row)
    return complete,incomplete,anomalies
def safe(s,home):
    s=redacted(s.encode("utf-8","replace"),home)
    return re.sub(r"/mnt/[a-z]/Users/[^/\s]+","<private>",s,flags=re.I)[:1200]
def log_review(p,home):
    if not os.path.lexists(p): return {"present":False}
    data=raw(p,64*1024**2)
    lines=data.decode("utf-8","replace").splitlines()
    pattern=re.compile(r"fatal error|(?:^|\s)error:|FAILED:|killed|out of memory|cannot allocate|undefined reference|internal compiler error|ninja:|no space left|permission denied|segmentation fault|collect2:|ld:|terminated|cc1plus",re.I)
    matches=[i for i,line in enumerate(lines) if pattern.search(line)]
    indexes=sorted({j for i in matches[-24:] for j in range(max(0,i-1),min(len(lines),i+3))})
    return {"present":True,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"matching_lines":len(matches),"error_context":[{"line":i+1,"text":safe(lines[i],home)} for i in indexes[-40:]],"tail":[safe(l,home) for l in lines[-8:]]}

def main():
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04" and "microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME_SCOPE")
    base=private(home/"PilotODIN-DevBridge-v2")
    need(raw(base/"stage.lock",2)==b"1\n","LOCK_BINDING")
    with (base/"stage.lock").open("rb") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        dest=private(base/"pillow-native-build-20261202")
        results={}
        def checked(rel):
            p=dest/rel
            need(p.resolve().is_relative_to(dest) and p.resolve()==p,"PATH_CUSTODY")
            return p
        def probe(rel,func):
            try:
                results[rel]={"status":"PASS","data":func(checked(rel))}
            except FileNotFoundError:
                results[rel]={"status":"MISSING"}
            except Exception as e:
                results[rel]={"status":"ERROR","reason":str(e) if isinstance(e,Stop) else type(e).__name__}
        def listing(p):
            need(p.is_dir(),"NOT_DIRECTORY")
            out=[]
            for q in sorted(p.iterdir()):
                st=q.lstat()
                out.append({"name":q.name,"kind":"directory" if stat.S_ISDIR(st.st_mode) else "file" if stat.S_ISREG(st.st_mode) else "other","bytes":st.st_size if stat.S_ISREG(st.st_mode) else None})
                if len(out)>=200: break
            return out
        # Report each file independently, including expected missing files.
        for rel in ("reserved.json","issued.json","preflight-exit.json","native-exit.json","complete.json"):
            probe(rel,lambda p:json.loads(raw(p,65536)))
        probe("logs/preflight.log",lambda p:{"specs":len(parse_plan(raw(p,4*1024**2)))})
        probe("logs/native.log",lambda p:log_review(p,home))
        probe("registry/buildtrees/harfbuzz/package-pilotodin-x64-linux-rel-out.log",lambda p:log_review(p,home))
        probe("registry/buildtrees/harfbuzz/package-pilotodin-x64-linux-rel-err.log",lambda p:log_review(p,home))
        for rel in ("installed/vcpkg","installed/vcpkg/updates","installed/vcpkg/info","registry/buildtrees/harfbuzz","downloads"):
            probe(rel,listing)
        # vcpkg can hold an interrupted database in its numbered update journal.
        # Do not call database_sync: it would mutate the original evidence.
        def paragraphs(data):
            out=[]
            for block in data.decode("utf-8").split("\n\n"):
                if not block.strip(): continue
                fields={}
                for line in block.splitlines():
                    if not line or line[0].isspace(): continue
                    k,sep,val=line.partition(":")
                    need(sep and k not in fields,"STATUS_FORMAT")
                    fields[k]=val.strip()
                need(all(k in fields for k in ("Package","Architecture","Status")),"STATUS_FIELDS")
                out.append(( (fields["Package"],fields["Architecture"],fields.get("Feature","core")),block,fields))
            return out
        def status_review():
            expected={k:(v,fs) for k,v,fs in map(split_spec,SPECS)}
            combined={};files=[]
            p=checked("installed/vcpkg/status")
            if p.exists():
                data=raw(p,8*1024**2)
                for k,block,_ in paragraphs(data):
                    need(k not in combined,"DUPLICATE_BASE_STATUS")
                    combined[k]=block
                files.append({"file":"status","sha256":hashlib.sha256(data).hexdigest()})
            update_dir=checked("installed/vcpkg/updates")
            other=[]
            if update_dir.is_dir():
                numbered=[]
                for q in update_dir.iterdir():
                    if re.fullmatch(r"[0-9]+",q.name): numbered.append(q)
                    else: other.append(q.name)
                need(len(numbered)<=400 and len({int(q.name) for q in numbered})==len(numbered),"UPDATE_BOUND")
                for q in sorted(numbered,key=lambda p:int(p.name)):
                    need(q.resolve()==q,"UPDATE_CUSTODY")
                    data=raw(q,256*1024)
                    for k,block,_ in paragraphs(data): combined[k]=block
                    files.append({"file":"updates/"+q.name,"sha256":hashlib.sha256(data).hexdigest()})
            need(files,"NO_STATUS_EVIDENCE")
            merged=("\n\n".join(combined.values())+"\n\n").encode()
            complete,incomplete,anomalies=partial_status(merged)
            keys={(x["package"],x["triplet"]) for x in complete}
            return {"completed_count":len(complete),"completed":complete,"incomplete":incomplete,"anomalies":anomalies,"pending":[s for s in SPECS if split_spec(s)[0] not in keys],"base_status_present":p.exists(),"journal_files":len(files),"journal_manifest_sha256":hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest(),"other_update_entries":other,"interpretation":"Read-only reconstruction, not vcpkg database_sync; no authority to resume until reviewed."}
        try: results["effective_status"]={"status":"PASS","data":status_review()}
        except Exception as e: results["effective_status"]={"status":"ERROR","reason":str(e) if isinstance(e,Stop) else type(e).__name__}
        mem={}
        try:
            for line in Path("/proc/meminfo").read_text().splitlines():
                k,_,val=line.partition(":")
                if k in ("MemTotal","MemAvailable","SwapTotal","SwapFree"): mem[k]=val.strip()
        except OSError: pass
        events={}
        for name in ("memory.max","memory.swap.max","memory.events"):
            try: events[name]=(Path("/sys/fs/cgroup")/name).read_text()[:1000].strip()
            except OSError: pass
        # Print critical compiler logs first, then other independent evidence.
        critical=[k for k in results if k.startswith("registry/buildtrees/harfbuzz/package-")]
        for key in critical:
            item=results.pop(key)
            print(json.dumps({"operation":OP,"probe":key,**item},sort_keys=True),flush=True)
        for key,item in results.items():
            if key=="logs/native.log" and item["status"]=="PASS":
                item={"status":"PASS","data":{k:v for k,v in item["data"].items() if k not in ("error_context","tail")}}
            print(json.dumps({"operation":OP,"probe":key,**item},sort_keys=True),flush=True)
        print(json.dumps({"operation":OP,"status":"DIAGNOSTIC_COLLECTED_REVIEW_REQUIRED","memory_current":mem,"cgroup_current":events,"resource_note":"Current counters only; no historical baseline.","free_disk_bytes":shutil.disk_usage(base).free,"network_requests":0,"build_replayed":False,"acceptance_credit":0},sort_keys=True),flush=True)
if __name__=="__main__":
    try: main()
    except Exception as e:
        print(json.dumps({"operation":OP,"status":"STOP","reason":str(e) if isinstance(e,Stop) else type(e).__name__,"network_requests":0,"build_replayed":False,"acceptance_credit":0},sort_keys=True),flush=True)
        sys.exit(1)
