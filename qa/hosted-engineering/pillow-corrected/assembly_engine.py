"""Consolidated internal Python engine controller; no installer or distribution."""
import base64
import csv
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import zipfile
from email.parser import BytesParser
from pathlib import Path
from cleanup_owned import remove_owned_builder_tree
from diagnostic_runner import run_command
ROWS = [["pip","26.3","pip-26.3-py3-none-any.whl",1950951,"f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13","https://files.pythonhosted.org/packages/07/25/ee8c38ae72d66b844ce8eb9711ba905dba21ca1a8a0c960057c41cd23337/pip-26.3-py3-none-any.whl"],["packaging","26.4","packaging-26.4-py3-none-any.whl",140049,"81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2","https://files.pythonhosted.org/packages/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/packaging-26.4-py3-none-any.whl"],["setuptools","84.2.1","setuptools-84.2.1-py3-none-any.whl",876263,"ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2","https://files.pythonhosted.org/packages/ef/55/6dc6d6bb953bdfc52519a0059592c52b6e3b8ad51cf8256dffceb55b0610/setuptools-84.2.1-py3-none-any.whl"],["pybind11","3.1.0","pybind11-3.1.0-py3-none-any.whl",319402,"b8488090f8acffbcb6b5d6a85571a6827a0a2981ffb75e5a0b27b87c4a6b7dd0","https://files.pythonhosted.org/packages/33/fd/8762f7ee3e4e4be6d1d846cffb4916dd9bb02b2f800d3603718a0efe494c/pybind11-3.1.0-py3-none-any.whl"],["delvewheel","1.13.2","delvewheel-1.13.2-py3-none-any.whl",60391,"acdb03e1d7040982db65e525065f08163e9dedad54eeb8c7038be61f76c08816","https://files.pythonhosted.org/packages/e4/05/ed05a24fb628232b68c4a0c701865bf0c2b3eb79cfbd14b1cde11c55edea/delvewheel-1.13.2-py3-none-any.whl"],["pefile","2024.8.26","pefile-2024.8.26-py3-none-any.whl",74766,"76f8b485dcd3b1bb8166f1128d395fa3d87af26360c2358fb75b80019b957c6f","https://files.pythonhosted.org/packages/54/16/12b82f791c7f50ddec566873d5bdd245baa1491bac11d15ffb98aecc8f8b/pefile-2024.8.26-py3-none-any.whl"]]
OP = "P4-D1-STATIC-ASSEMBLY-01"
ROOT = Path(__file__).resolve().parent
FIX = "ad76aca7da90dc9ddd8e106918d15ad4d6b57210"
def need(c,m):
    if not c:
        raise RuntimeError(m)
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def emit(k,v):
    print("PILLOW_"+k,json.dumps(v,sort_keys=True),flush=True)
def builder_metadata(z,name,version):
    root=name.replace("-","_")+"-"+version+".dist-info/METADATA"
    matches=[n for n in z.namelist() if n==root]
    need(len(matches)==1,"BUILDER_METADATA_ROOT")
    md=BytesParser().parsebytes(z.read(matches[0]))
    need(md.get("Name","").lower().replace("_","-")==name and md.get("Version")==version,"BUILDER_METADATA")
    return md
def build_for_assembly():
    need(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true" and
         os.environ.get("GITHUB_REPOSITORY")=="Sonkhe-Shongwe/PilotODIN" and
         os.environ.get("GITHUB_REF")=="refs/heads/qa/standing-hosted-engineering" and
         os.environ.get("GITHUB_RUN_ATTEMPT")=="1" and os.environ.get("PILLOW_OPERATION")==OP and
         sys.version_info[:3]==(3,11,9) and platform.machine().lower() in ("amd64","x86_64"),"HOST_SCOPE")
    git=Path(r"C:\Program Files\Git\bin\git.exe")
    curl=Path(r"C:\Windows\System32\curl.exe")
    need(git.is_file() and curl.is_file() and shutil.which("git") and
         Path(shutil.which("git")).resolve()==git.resolve(),"MANAGED_TOOLS")
    emit("HOST",{"image":os.environ.get("ImageVersion"),"python":sys.version.split()[0],
                 "python_sha256":sha(Path(sys.executable)),"git_sha256":sha(git),"curl_sha256":sha(curl)})
    runner=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    work=runner/(OP+'-engine')
    work.mkdir()
    env=dict(os.environ)
    for k in list(env):
        if k.upper().startswith(("PIP_","VCPKG_","PYTHONPATH","PYTHONHOME","GIT_","HTTP_PROXY","HTTPS_PROXY","ALL_PROXY")):
            env.pop(k)
    env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT="0",
               GIT_LFS_SKIP_SMUDGE="1",PIP_CONFIG_FILE=os.devnull,PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1")
    start=time.monotonic()
    uncertain=False
    command_seq=0
    def run(argv,cwd=work,seconds=120,native=False):
        nonlocal uncertain,command_seq
        rem=min(seconds,int(6900-(time.monotonic()-start)))
        need(rem>0,"DEADLINE")
        command_seq+=1
        try:
            return run_command(work,argv,cwd,env,rem,command_seq,emit,native=native)
        except BaseException:
            uncertain=True
            raise
    def get(url,path,size,digest,redirect=False):
        need(url.startswith("https://files.pythonhosted.org/") or url=="https://github.com/microsoft/vcpkg-tool/releases/download/2026-10-29/vcpkg.exe","URL")
        args=[curl,"--disable","--silent","--show-error","--fail","--proto","=https","--proto-redir","=https",
              "--noproxy","*","--retry","0","--connect-timeout","10","--max-time","120","--max-filesize",str(size),
              "--header","Accept-Encoding: identity","--no-ssl-auto-client-cert","--max-redirs","1" if redirect else "0"]
        if redirect:
            args.append("--location")
        run(args+["--output",path,"--url",url],seconds=130)
        need(path.is_file() and not path.is_symlink() and path.stat().st_size==size and sha(path)==digest,"INPUT_IDENTITY")
        emit("INPUT",{"filename":path.name,"bytes":size,"sha256":digest})
    def checkout(name,rev,dest):
        dest.mkdir()
        run([git,"init","--quiet"],dest)
        run([git,"config","--local","core.autocrlf","false"],dest)
        run([git,"-c","credential.helper=","-c","http.sslVerify=true","fetch","--quiet","--depth=1","--no-tags",
             "https://github.com/"+name+".git",rev],dest,240)
        run([git,"checkout","--quiet","--detach","FETCH_HEAD"],dest)
        need(run([git,"rev-parse","HEAD"],dest).strip()==rev and not run([git,"status","--porcelain"],dest).strip(),"SOURCE_IDENTITY")
    try:
        archives=work/"archives"
        archives.mkdir()
        for name,version,file,size,digest,url in ROWS:
            wheel=archives/file
            get(url,wheel,size,digest)
            with zipfile.ZipFile(wheel) as z:
                md=builder_metadata(z,name,version)
                notices=[n for n in z.namelist() if not n.endswith("/") and ("/licenses/" in n.lower() or "/license" in n.lower())]
                need(bool(notices),"BUILDER_NOTICE")
                emit("BUILDER_NOTICE",{"package":name,"files":{n:hashlib.sha256(z.read(n)).hexdigest() for n in notices}})
        venv=work/"venv"
        run([sys.executable,"-I","-B","-m","venv",venv],seconds=150)
        python=venv/"Scripts"/"python.exe"
        for group in (ROWS[:1],ROWS[1:]):
            lock=work/"builder-lock.txt"
            lock.write_text("".join(n+"=="+v+" --hash=sha256:"+d+"\n" for n,v,_,_,d,_ in group),encoding="ascii")
            run([python,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","--no-input","install",
                 "--no-index","--no-deps","--only-binary=:all:","--require-hashes","--no-cache-dir","--find-links",archives,"-r",lock],seconds=180)
        run([python,"-I","-B","-m","pip","--isolated","check"],seconds=60)
        env["PATH"]=str(venv/"Scripts")+os.pathsep+env["PATH"]
        sys.path.insert(0, str(venv/"Lib"/"site-packages"))
        sys.path.insert(0, str(ROOT.parents[1]/"p4_production_kit"))
        from python_kit import preflight
        import python_kit, engine_handoff
        from retained_publisher_inspection import RetainedInspection
        plan=json.loads((ROOT.parents[1]/"p4_production_kit"/"python_inputs.PROPOSED.json").read_text(encoding="utf-8"))
        python_kit.validate_manifest(plan)
        builder_names={row[2] for row in ROWS}
        for row in plan["rows"]:
            file=archives/row["filename"]
            if row["filename"] not in builder_names:
                get(row["url"],file,row["bytes"],row["sha256"])
        evidence=json.loads((ROOT.parents[1]/'p4_production_kit'/'publisher_integrity.RECONCILED.json').read_text(encoding='utf-8'))
        inspector=RetainedInspection(plan,evidence)
        publisher_records,publisher_receipts,graph=preflight(plan,archives,inspector)
        need(len(inspector.seen)==42,'CURRENT_BODY_CLOSURE')
        for receipt in publisher_receipts:
            emit("PUBLISHER_ROW",receipt)
        emit("PUBLISHER_PREFLIGHT",{"graph":graph,"count":len(publisher_receipts),"bytes":plan["publisher_bytes"],"expanded":inspector.expanded,"notice_bytes":inspector.notices})
        product=work/"product"
        checkout("Sonkhe-Shongwe/PilotODIN","88d5f01c278aac7267b8e5b4e8b918787c7c9cbe",product)
        need(run([git,"rev-parse","HEAD^{tree}"],product).strip()=="9c03adee1c02622a8693f59f9742c22b8b9bacee","PRODUCT_TREE")
        rel="backend/dataset_publication.py"
        original=product/rel
        corrected=ROOT.parents[2]/rel
        need(blob(original)=="d18c622c7093c9dfd96676f649244255282bb111" and blob(corrected)=="7e7b431af7f8d6e40e64c935bc44a9ecb95b997c","DATASET_CORRECTION_PIN")
        original.write_bytes(corrected.read_bytes())
        need(blob(original)=="7e7b431af7f8d6e40e64c935bc44a9ecb95b997c","DATASET_CORRECTION_PROJECTION")
        emit("ENGINE_SOURCE_CORRECTION",{"path":rel,"blob":blob(original)})
        source,registry=work/"pillow",work/"vcpkg"
        checkout("python-pillow/Pillow","35a4496add72b26df649238d84a5be55a0b264ef",source)
        checkout("microsoft/vcpkg","ba33ef1a2fb3c6519e819cd767bb8fd1677f1323",registry)
        get("https://github.com/microsoft/vcpkg-tool/releases/download/2026-10-29/vcpkg.exe",registry/"vcpkg.exe",
            6836024,"191ee64b0887af80aad3eff6c5e888ab733d3ef2182885ed4747b4574c201834",True)
        output=work/"native-build"
        run([python,"-I","-B",ROOT/"build.py","--pillow-source",source,"--vcpkg-source",registry,"--workspace",output],seconds=3300,native=True)
        matches=[q for q in (registry/"buildtrees"/"openjpeg"/"src").rglob("j2k.c") if q.as_posix().endswith("/src/lib/openjp2/j2k.c") and blob(q)==FIX]
        need(len(matches)==1,"PATCHED_SOURCE_CUSTODY")
        emit("PATCH",{"blob":FIX,"matches":len(matches)})
        b=json.loads((output/"build-receipt.json").read_text(encoding="utf-8"))
        wheel=output/"wheelhouse"/"pillow-13.1.0.dev0-cp311-cp311-win_amd64.whl"
        need(b["filename"]==wheel.name and wheel.is_file() and 0<wheel.stat().st_size==b["bytes"]<=64*1024**2 and sha(wheel)==b["sha256"],"WHEEL_IDENTITY")
        with zipfile.ZipFile(wheel) as z:
            names=z.namelist()
            need(len(names)==len(set(names)) and sum(i.file_size for i in z.infolist())<=512*1024**2,"WHEEL_BOUNDS")
            meta,=[n for n in names if n.endswith(".dist-info/METADATA")]
            record,=[n for n in names if n.endswith(".dist-info/RECORD")]
            md=BytesParser().parsebytes(z.read(meta))
            need(md["Name"].lower()=="pillow" and md["Version"]=="13.1.0.dev0" and md["License-Expression"]=="MIT-CMU","WHEEL_METADATA")
            notice=z.read(meta.rsplit("/",1)[0]+"/licenses/LICENSE")
            need(notice==(source/"LICENSE").read_bytes() and all(("===== "+n+" =====").encode() in notice for n in ("brotli","freetype","openjpeg","fribidi")),"WHEEL_NOTICES")
            records=list(csv.reader(io.StringIO(z.read(record).decode("utf-8"))))
            need(len(records)==len({r[0] for r in records}) and {r[0] for r in records}=={n for n in names if not n.endswith("/")},"RECORD_CLOSURE")
            for n,h,size in records:
                if n==record:
                    need(not h and not size,"RECORD_SELF")
                else:
                    data=z.read(n)
                    need(h=="sha256="+base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=") and int(size)==len(data),"RECORD_DIGEST")
            emit("WHEEL",{"filename":wheel.name,"bytes":b["bytes"],"sha256":b["sha256"],"metadata_sha256":hashlib.sha256(z.read(meta)).hexdigest(),
                          "record_sha256":hashlib.sha256(z.read(record)).hexdigest(),"requires_dist":md.get_all("Requires-Dist",[]),
                          "requires_python":md["Requires-Python"],"notice_sha256":hashlib.sha256(notice).hexdigest(),"notice_map":b["notices"]})
        emit("NATIVE_PORT_STATUS",{"sha256":hashlib.sha256(b["native_status"].encode()).hexdigest(),
             "rows":[{k:v for k,v in (line.split(": ",1) for line in r.splitlines() if ": " in line) if k in ("Package","Version","Architecture","Feature","Status")} for r in b["native_status"].split("\n\n") if r.strip()]})
        lock=work/"wheel-lock.txt"
        lock.write_text("pillow==13.1.0.dev0 --hash=sha256:"+b["sha256"]+"\n",encoding="ascii")
        run([python,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","--no-input","install",
             "--no-index","--no-deps","--require-hashes","--no-cache-dir","--find-links",wheel.parent,"-r",lock],seconds=120)
        probe=run([python,"-I","-B",ROOT/"inspect_wheel.py",output,wheel],seconds=120)
        for line in probe.splitlines():
            if line.startswith("PILLOW_"):
                print(line,flush=True)
        need("PILLOW_INSPECTION_PASS" in probe,"INSPECTION_PASS")
        temp=work/"engine-temp"
        temp.mkdir()
        env.update(TEMP=str(temp),TMP=str(temp),PYINSTALLER_CONFIG_DIR=str(work/"pyinstaller-cache"))
        result=engine_handoff.consume(plan,publisher_records,b,probe,python_kit,product,work/"engine",archives,wheel.parent,sys.executable,run)
        emit("ENGINE_BUILD",result)
        exe=work/"engine"/"dist"/"pilotodin-engine.exe"
        engine_python=work/"engine"/"venv"/"Scripts"/"python.exe"
        pe_probe=run([engine_python,"-I","-B","-c","import pefile,sys; p=pefile.PE(sys.argv[1],fast_load=True); assert p.FILE_HEADER.Machine==0x8664; p.close(); print('ENGINE_PE_X64_PASS')",exe],seconds=60)
        need("ENGINE_PE_X64_PASS" in pe_probe.splitlines(),"ENGINE_PE_MACHINE")
        smoke_receipt=work/"engine-smoke.json"
        smoke=run([engine_python,"-I","-B",product/"desktop"/"verify_packaged_engine.py","--exe",exe,"--startup-seconds","100","--result-json",smoke_receipt],cwd=product,seconds=200)
        need("PACKAGED ENGINE CHECK PASSED:" in smoke,"ENGINE_SMOKE_MARKER")
        observed=json.loads(smoke_receipt.read_text(encoding="utf-8"))
        need(observed=={"passed":True,"auth_required":True,"wrong_origin_rejected":True,"user_storage_isolated":True,"model_started":False,"owner_disconnect_stops_engine":True},"ENGINE_SMOKE_RESULT")
        emit("ENGINE_SMOKE",observed)
        # Keep the exact current-job executable, lock and receipts for the
        # downstream assembly consumer. The outer controller owns settlement.
        from assembly_handoff import verify_engine
        handoff=verify_engine(work, result)
        emit("RESULT",{"status":"ENGINE_SAME_JOB_HANDOFF_READY","scratch":"RETAINED_FOR_CONSUMER",
                       "direct_commands":"RETURNED","independent_full_descendant_settlement":"NOT_ESTABLISHED",
                       "redistribution":False,"identity":handoff["identity"]})
        return work, result
    except BaseException as e:
        emit("STOP",{"type":type(e).__name__,"reason":str(e)[:120] if isinstance(e,RuntimeError) else "SEE_COMMAND_EVIDENCE",
                     "scratch":"RETAINED_ON_DISPOSABLE_RUNNER","settlement":"UNKNOWN" if uncertain else "NOT_FULLY_VERIFIED"})
        raise
if __name__=="__main__":
    raise SystemExit("STOP: assembly adapter has no standalone execution route")
