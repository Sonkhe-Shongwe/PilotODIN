"""Resume only proven-unused pinned Pillow inputs; retain all original markers."""
import fcntl, hashlib, json, os, pathlib, platform, pwd, re, shutil, signal, stat, subprocess, sys, time, zipfile
from email.parser import BytesParser
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
Path = pathlib.Path
OP = "P4-WSL-V21-PILLOW-INPUT-RESUME-20261201"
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
def write_once(path, data):
    with path.open("xb") as fp:
        fp.write(data); fp.flush(); os.fsync(fp.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
class Redirect(HTTPRedirectHandler):
    def __init__(self, tool): self.tool=tool; self.count=0
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urlsplit(newurl)
        need(self.tool and self.count==0 and u.scheme=="https" and u.hostname=="release-assets.githubusercontent.com" and u.port in (None,443) and not u.username and not u.password and not u.fragment,"REDIRECT_REFUSED")
        self.count+=1
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def acquire(folder,row,deadline,tool=False):
    name=row["filename"]
    need(Path(name).name==name and name not in (".",".."),"NAME")
    path=folder/name
    partial=folder/(name+".partial")
    write_once(folder/(name+".started"),b"1\n")
    redirect=Redirect(tool)
    opener=build_opener(ProxyHandler({}),redirect)
    req=Request(row["url"],headers={"Accept-Encoding":"identity","User-Agent":"PilotODIN-WSL-builder-stage/2.1"})
    limit=min(deadline,time.monotonic()+180)
    with opener.open(req,timeout=30) as response,partial.open("xb") as out:
        need(response.status==200 and response.headers.get("Content-Encoding","identity")=="identity","HTTP_RESPONSE")
        declared=response.headers.get("Content-Length")
        if declared is not None:
            need(declared.isdecimal() and 0<int(declared)<=row["cap"] and ("bytes" not in row or int(declared)==row["bytes"]),"HTTP_LENGTH")
        n=0
        while True:
            need(time.monotonic()<limit,"TRANSFER_DEADLINE")
            part=response.read1(min(65536,row["cap"]-n+1))
            if not part: break
            n+=len(part)
            need(n<=row["cap"],"BODY_EXCESS")
            out.write(part)
        need(declared is None or n==int(declared),"BODY_SHORT")
        out.flush(); os.fsync(out.fileno())
    verify(partial,row)
    need(not path.exists() and not path.is_symlink(),"DESTINATION_EXISTS")
    partial.rename(path)
    size=verify(path,row)
    write_once(folder/(name+".verified"),json.dumps({"bytes":size,"sha256":row["sha256"],"redirects":redirect.count}).encode())
    return path,size,redirect.count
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


def wheel_notice(path,row):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        need(len(infos)<=20000 and len({x.filename for x in infos})==len(infos) and sum(x.file_size for x in infos)<=128*1024**2,"WHEEL_BOUNDS")
        meta=[x for x in infos if re.fullmatch(r"[^/]+\.dist-info/METADATA",x.filename)]
        primary=row["filename"].split("-")[0]+"-"+row["version"]+".dist-info/METADATA"
        need(len(meta)==1 and meta[0].filename==primary and 0<meta[0].file_size<=2*1024**2,"WHEEL_PRIMARY_METADATA")
        raw=z.read(meta[0])
        md=BytesParser().parsebytes(raw)
        need(len(md.get_all("Name",[]))==len(md.get_all("Version",[]))==1 and re.sub(r"[-_.]+","-",md["Name"].lower())==row["name"] and md["Version"]==row["version"],"WHEEL_IDENTITY")
        root=meta[0].filename.rsplit("/",1)[0]+"/"
        names=[]
        for x in infos:
            low=x.filename.lower()
            if x.is_dir(): continue
            if "/licenses/" in low or re.match(r"(license|licence|copying|notice)([._-]|$)",Path(low).name):
                need(0<x.file_size<=2*1024**2,"NOTICE_SIZE")
                data=z.read(x)
                names.append({"file":x.filename,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
        return {"name":row["name"],"version":row["version"],"metadata_sha256":hashlib.sha256(raw).hexdigest(),"nested_metadata_count":sum(x.filename.endswith(".dist-info/METADATA") and x.filename!=primary for x in infos),"notice_inventory":names}
def git_run(args,cwd,env,deadline,log):
    remain=min(240,int(deadline-time.monotonic()))
    need(remain>0,"GIT_DEADLINE")
    with log.open("xb") as out:
        p=subprocess.Popen(["/usr/bin/git","-c","credential.helper=","-c","http.sslVerify=true","-c","http.followRedirects=false","-c","core.hooksPath=/dev/null","-c","core.autocrlf=false",*args],cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        try: p.wait(timeout=remain)
        except BaseException:
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait()
            raise
    need(p.returncode==0 and log.stat().st_size<=2*1024**2,"GIT_COMMAND")
    return log.read_bytes()
def main():
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04" and "microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',Path("/etc/os-release").read_text(),re.M),"NOBLE_SCOPE")
    os.umask(0o077)
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME_SCOPE")
    base=private(home/"PilotODIN-DevBridge-v2")
    cache=private(base/"archives")
    lock=base/"stage.lock"
    st=lock.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and not st.st_mode&0o022 and st.st_size==2,"LOCK_CUSTODY")
    with lock.open("rb") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        need(shutil.disk_usage(base).free>=8*1024**3,"DISK_FLOOR")
        for row in REUSE: verify(cache/row["filename"],row)
        work=base/"pillow-inputs-20261201"
        private(work)
        archives=private(work/"archives")
        git_home=private(work/"git-home")
        need(json.loads(read_small(work/"reserved.json"))=={"operation":ORIGINAL_OP,"wheels":5,"tool":1,"git_fetches":2},"RESERVATION_BINDING")
        first=ROWS[0]; name=first["filename"]
        need(set(x.name for x in work.iterdir())=={"reserved.json","archives","git-home"} and not any(git_home.iterdir()),"PRIOR_WORK_DRIFT")
        need(set(x.name for x in archives.iterdir())=={name,name+".started",name+".verified"},"PRIOR_ARCHIVE_SET_DRIFT")
        need(read_small(archives/(name+".started"),2)==b"1\n","TRANSFER_MARKER")
        size=verify(archives/name,first)
        need(size==876263 and json.loads(read_small(archives/(name+".verified")))=={"bytes":size,"sha256":first["sha256"],"redirects":0},"RECOVERY_RECEIPT_DRIFT")
        info=wheel_notice(archives/name,first)
        need(info["metadata_sha256"]=="24939b84ead30ff4581918c8d5a95aafd377f6a8afc61f30ea18358a8786bfa4" and info["nested_metadata_count"]==12 and len(info["notice_inventory"])==19,"RECOVERY_METADATA_DRIFT")
        # No prior partials, started markers or source directories; only unused inputs may proceed.
        write_once(work/"resume-reserved.json",json.dumps({"operation":OP,"original":ORIGINAL_OP,"remaining_bodies":5,"remaining_git_fetches":2}).encode())
        deadline=time.monotonic()+1800
        summary=[{"filename":name,"bytes":size,"sha256":first["sha256"],**info}]; total=size; redirects=0
        print("PILLOW_INPUT_REUSED",1,"/6",flush=True)
        for row in [*ROWS[1:],TOOL]:
            path,size,rc=acquire(archives,row,deadline,tool=row is TOOL)
            total+=size; redirects+=rc
            entry={"filename":row["filename"],"bytes":size,"sha256":row["sha256"]}
            if row is not TOOL: entry.update(wheel_notice(path,row))
            summary.append(entry)
            print("PILLOW_INPUT_VERIFIED",len(summary),"/6",flush=True)
        need(total<=19125384 and total-876263<=17028232 and redirects<=1,"TRANSFER_BOUNDS")
        env={"PATH":"/usr/bin:/bin","HOME":str(git_home),"XDG_CONFIG_HOME":str(git_home),"LC_ALL":"C","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","GIT_LFS_SKIP_SMUDGE":"1","GIT_ALLOW_PROTOCOL":"https:file"}
        sources=[]
        for name,repo,commit in SOURCES:
            dest=work/name; dest.mkdir()
            write_once(work/(name+".started"),commit.encode())
            cmds=[["init","--quiet"],["fetch","--quiet","--depth=1","--no-tags","--no-recurse-submodules","https://github.com/"+repo+".git",commit],["checkout","--quiet","--detach","FETCH_HEAD"],["rev-parse","HEAD"],["status","--porcelain","--untracked-files=no"]]
            results=[git_run(cmd,dest,env,deadline,work/(name+"-"+str(i)+".log")) for i,cmd in enumerate(cmds)]
            need(results[3].decode().strip()==commit and not results[4].strip(),"UPSTREAM_IDENTITY")
            need(shutil.disk_usage(base).free>=8*1024**3,"DISK_FLOOR")
            sources.append({"repository":repo,"commit":commit})
            print("PILLOW_SOURCE_VERIFIED",name,flush=True)
        result={"operation":OP,"status":"PASS_STAGED_NOT_ADMITTED","new_archives":5,"reused_archives":3,"total_builder_archives":6,"new_body_bytes":total-876263,"body_bytes":total,"redirects":redirects,"git_fetches":2,"archives":summary,"sources":sources,"installation":"NOT_PERFORMED","native_build":"NOT_PERFORMED","acceptance_credit":0}
        write_once(work/"complete.json",json.dumps(result,sort_keys=True).encode())
        print(json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":
    try: main()
    except Exception as e:
        print(json.dumps({"operation":OP,"status":"STOP","reason":str(e) if isinstance(e,Stop) else type(e).__name__,"recovery":"PRESERVE_PRIVATE_INPUTS_NO_REPLAY","acceptance_credit":0}),flush=True)
        sys.exit(1)
