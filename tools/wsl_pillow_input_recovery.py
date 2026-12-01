"""Read-only recovery of exact Pillow input staging. No transfer or installation."""
import fcntl, hashlib, json, os, pathlib, platform, pwd, re, shutil, signal, stat, subprocess, sys, time, zipfile
from email.parser import BytesParser
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
Path = pathlib.Path
OP = "P4-WSL-V21-PILLOW-INPUT-RECOVERY-20261201"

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

def inspect_wheel(path,row):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if not (len(infos)<=20000 and len({x.filename for x in infos})==len(infos) and sum(x.file_size for x in infos)<=128*1024**2): raise ValueError('WHEEL_BOUNDS')
        top=[x for x in infos if re.fullmatch(r'[^/]+\.dist-info/METADATA',x.filename)]
        expected=row['filename'].split('-')[0]+'-'+row['version']+'.dist-info/METADATA'
        if not (len(top)==1 and top[0].filename==expected and 0<top[0].file_size<=2*1024**2): raise ValueError('WHEEL_PRIMARY_METADATA')
        raw=z.read(top[0]); md=BytesParser().parsebytes(raw)
        if not (len(md.get_all('Name',[]))==len(md.get_all('Version',[]))==1 and re.sub(r'[-_.]+','-',md['Name'].lower())==row['name'] and md['Version']==row['version']): raise ValueError('WHEEL_IDENTITY')
        nested=[x for x in infos if x.filename.endswith('.dist-info/METADATA') and x.filename!=expected]
        return {'primary_metadata':expected,'nested_metadata_count':len(nested),'metadata_sha256':hashlib.sha256(raw).hexdigest()}

def read_small(path,limit=65536):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as fp:
        st=os.fstat(fp.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and not st.st_mode&0o022 and st.st_size<=limit,"MARKER_CUSTODY")
        data=fp.read(limit+1)
        need(len(data)<=limit,"MARKER_BOUND")
        return data

def present(p):
    return os.path.lexists(p)

def main():
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04" and "microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',Path("/etc/os-release").read_text(),re.M),"NOBLE_SCOPE")
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME_SCOPE")
    base=private(home/"PilotODIN-DevBridge-v2")
    cache=private(base/"archives")
    lock=base/"stage.lock"
    need(read_small(lock,2)==b"1\n","LOCK_BINDING")
    with lock.open("rb") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for row in REUSE: verify(cache/row["filename"],row)
        work=private(base/"pillow-inputs-20261201")
        archives=private(work/"archives")
        need(json.loads(read_small(work/"reserved.json"))=={"operation":"P4-WSL-V21-PILLOW-INPUT-STAGING-20261201","wheels":5,"tool":1,"git_fetches":2},"RESERVATION_BINDING")
        expected_names={row["filename"]+suffix for row in [*ROWS,TOOL] for suffix in ("",".started",".partial",".verified")}
        need(all(p.name in expected_names for p in archives.iterdir()),"UNEXPECTED_ARCHIVE_ENTRY")
        entries=[]
        for row in [*ROWS,TOOL]:
            name=row["filename"]
            p=archives/name
            marker=archives/(name+".started")
            checked=archives/(name+".verified")
            partial=archives/(name+".partial")
            flags={k:present(v) for k,v in (("started",marker),("body",p),("verified",checked),("partial",partial))}
            result={"filename":name,"markers":flags,"status":"UNUSED"}
            if any(flags.values()):
                result["status"]="UNCERTAIN"
                if flags=={"started":True,"body":True,"verified":True,"partial":False}:
                    need(read_small(marker,2)==b"1\n","TRANSFER_MARKER")
                    size=verify(p,row)
                    receipt=json.loads(read_small(checked))
                    need(receipt=={"bytes":size,"sha256":row["sha256"],"redirects":receipt.get("redirects")} and type(receipt["redirects"]) is int and 0<=receipt["redirects"]<=(1 if row is TOOL else 0),"TRANSFER_RECEIPT")
                    result.update(status="VERIFIED",bytes=size,sha256=row["sha256"],redirects=receipt["redirects"])
                    if row is not TOOL:
                        try:
                            result["metadata"]=inspect_wheel(p,row)
                            result["metadata_status"]="PASS"
                            # Count primary and vendored notices, retain original archive.
                            with zipfile.ZipFile(p) as z:
                                result["notice_candidates"]=sum(not x.is_dir() and bool("/licenses/" in x.filename.lower() or re.match(r"(license|licence|copying|notice)([._-]|$)",Path(x.filename.lower()).name)) for x in z.infolist())
                        except ValueError as e:
                            result["metadata_status"]="STOP"
                            result["reason"]=str(e) if str(e) in ("WHEEL_BOUNDS","WHEEL_PRIMARY_METADATA","WHEEL_IDENTITY") else "METADATA_ERROR"
            entries.append(result)
        source_flags=[{"name":name,"started":present(work/(name+".started")),"directory":present(work/name)} for name,_,_ in SOURCES]
        finished=present(work/"complete.json")
        ready=(entries[0]["status"]=="VERIFIED" and entries[0].get("metadata_status")=="PASS" and all(x["status"]=="UNUSED" for x in entries[1:]) and not any(x["started"] or x["directory"] for x in source_flags) and not finished)
        print(json.dumps({"operation":OP,"status":"RECONCILED_READ_ONLY","archives":entries,"sources":source_flags,"complete_marker":finished,"safe_unused_transfer_scope":ready,"reused_cached_wheels":2,"network_requests":0,"installation":"NOT_PERFORMED","acceptance_credit":0},sort_keys=True),flush=True)
if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(json.dumps({"operation":OP,"status":"STOP","reason":str(exc) if isinstance(exc,Stop) else type(exc).__name__,"network_requests":0,"acceptance_credit":0}),flush=True)
        sys.exit(1)
