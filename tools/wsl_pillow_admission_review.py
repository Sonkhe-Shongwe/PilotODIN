"""Read-only builder admission evidence: no downloads, installs or acquired executable execution."""
import fcntl, hashlib, json, os, pathlib, platform, pwd, re, shutil, signal, stat, subprocess, sys, time, zipfile
from email.parser import BytesParser
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
Path = pathlib.Path
OP = "P4-WSL-V21-PILLOW-ADMISSION-REVIEW-20261201"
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
def main():
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04" and "microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',Path("/etc/os-release").read_text(),re.M),"NOBLE_SCOPE")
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
        rec=json.loads(raw_file(work/"complete.json",512*1024))
        need(rec["operation"]=="P4-WSL-V21-PILLOW-INPUT-RESUME-20261201" and rec["status"]=="PASS_STAGED_NOT_ADMITTED" and rec["body_bytes"]==10584606 and rec["new_body_bytes"]==9708343 and rec["git_fetches"]==2 and rec["redirects"]==1,"STAGING_RECEIPT")
        records={x["filename"]:x for x in rec["archives"]}
        need(len(records)==len(rec["archives"])==6 and set(records)=={x["filename"] for x in [*ROWS,TOOL]},"STAGED_SET")
        for row in REUSE: verify(cache/row["filename"],row)
        reviews=[review(archives/row["filename"],row,records[row["filename"]]) for row in ROWS]
        need(verify(archives/TOOL["filename"],TOOL)==TOOL["bytes"],"VCPKG_HASH")
        env={"PATH":"/usr/bin:/bin","HOME":str(private(work/"git-home")),"LC_ALL":"C","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0","GIT_ALLOW_PROTOCOL":"file"}
        sources=[]
        for name,repo,commit in SOURCES:
            dest=work/name
            st=dest.lstat()
            need(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode&0o022 and dest.resolve()==dest,"CHECKOUT_CUSTODY")
            def git(*args):
                return subprocess.check_output(["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","core.fsmonitor=false",*args],cwd=dest,env=env,timeout=60,stderr=subprocess.PIPE).decode().strip()
            need(git("rev-parse","HEAD")==commit and not git("status","--porcelain","--untracked-files=all"),"SOURCE_DRIFT")
            lic,pin=("LICENSE","c011511a4ab6bd2bc901608e6b4c0fad95fc410f") if name=="pillow" else ("LICENSE.txt","4d23e0e39b2531c41499e7b1c5ec0efffd15c6b6")
            need(blob(raw_file(dest/lic,256*1024))==pin,"UPSTREAM_LICENSE_PIN")
            sources.append({"repository":repo,"commit":commit,"license_blob":pin})
        registry=work/"vcpkg-source"
        pillow=work/"pillow"
        need(json.loads(raw_file(pillow/".github/dependencies.json",128*1024))["brotli"]=="1.2.1","PILLOW_BROTLI")
        roots=[]
        for name in ROOTS:
            item=json.loads(raw_file(registry/"ports"/name/"vcpkg.json",256*1024))
            need(item["name"]==name,"PORT_NAME")
            roots.append({"name":name,"version":{k:v for k,v in item.items() if k.startswith("version")},"license":item.get("license"),"default_features":item.get("default-features",[]),"dependencies":item.get("dependencies",[])})
            if name=="brotli": need(item.get("version")=="1.2.1","VCPKG_BROTLI")
        print(json.dumps({"operation":OP,"status":"REVIEW_EVIDENCE_COLLECTED_NOT_ADMITTED","builder_archives":6,"wheel_reviews":reviews,"source_reviews":sources,"root_port_metadata":roots,"note":"Root metadata is not the resolved native dependency graph. Full notices retained inside original wheel bodies; openings and declared licences are review evidence, not admission.","network_requests":0,"installation":"NOT_PERFORMED","native_build":"NOT_PERFORMED","acceptance_credit":0},sort_keys=True),flush=True)
if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(json.dumps({"operation":OP,"status":"STOP","reason":str(exc) if isinstance(exc,Stop) else type(exc).__name__,"network_requests":0,"acceptance_credit":0}),flush=True)
        sys.exit(1)
