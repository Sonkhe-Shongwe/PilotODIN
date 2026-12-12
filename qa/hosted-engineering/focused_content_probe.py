"""Focused disposable Windows content-admission probe; no product freeze or launch."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def emit(stage, **facts):
    print("RAPID_CONTENT_" + stage, json.dumps(facts, sort_keys=True), flush=True)

def run(args, cwd, seconds, env):
    p=subprocess.run(list(map(str,args)),cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=seconds,check=False)
    if p.returncode:
        emit("COMMAND_FAIL",exe=Path(args[0]).name,exit=p.returncode,
             bytes=len(p.stdout),sha256=hashlib.sha256(p.stdout).hexdigest())
        raise RuntimeError("COMMAND_FAILED")

def main():
    need(os.name=="nt" and sys.version_info[:3]==(3,11,9)
         and os.environ.get("GITHUB_ACTIONS")=="true"
         and os.environ.get("GITHUB_REPOSITORY")=="Sonkhe-Shongwe/PilotODIN"
         and os.environ.get("GITHUB_REF")=="refs/heads/qa/standing-hosted-engineering"
         and os.environ.get("GITHUB_RUN_ATTEMPT")=="1","HOST_SCOPE")
    kit=Path(sys.argv[1]).resolve(strict=True)
    root=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)/"rapid-content-58"
    root.mkdir()
    archives=root/"archives"; archives.mkdir()
    notices=root/"notices"; notices.mkdir()
    sys.path.insert(0,str(kit))
    import frozen_content_receipt as receipt
    receipt.self_test()
    excluded=[]
    host=receipt.host_assets(excluded)
    need(excluded==["python3.exe"],"OBSERVED_HOST_ALIAS_NOT_REPRODUCED")
    emit("HOST_PASS",distinct_hashes=len(host),files=sum(map(len,host.values())),
         excluded_host_aliases=excluded,image=os.environ.get("ImageVersion"))
    plan=json.loads((kit/"python_inputs.PROPOSED.json").read_text(encoding="utf-8"))
    need(plan["profile"]=="windows-x64-cp311-production-build" and len(plan["rows"])==42
         and sum(row["bytes"] for row in plan["rows"])==80685861,"MANIFEST_SCOPE")
    prior=receipt.load_receipt(kit/"python_rights_inventory_48892540616.json")
    rows={r["name"]:r for r in plan["rows"]}
    need(len(rows)==42 and set(rows)=={r["name"] for r in prior["rows"]},"ROW_CLOSURE")
    env=dict(os.environ)
    for k in list(env):
        if k.upper().startswith(("PIP_","PYTHONPATH","PYTHONHOME","HTTP_PROXY","HTTPS_PROXY","ALL_PROXY")):
            env.pop(k)
    env.update(PIP_CONFIG_FILE=os.devnull,PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1")
    curl=Path(r"C:\Windows\System32\curl.exe")
    def acquire(row):
        p=rows[row["name"]]
        expected={k:row["archive"][k] for k in ("bytes","sha256")}
        need(p["filename"]==row["archive"]["path"] and
             {k:p[k] for k in expected}==expected and
             p["url"].startswith("https://files.pythonhosted.org/") and
             Path(p["filename"]).name==p["filename"],"PUBLISHER_PIN")
        dest=archives/p["filename"]
        run([curl,"--disable","--silent","--show-error","--fail","--proto","=https",
             "--noproxy","*","--retry","0","--connect-timeout","10","--max-time","35",
             "--max-filesize",str(p["bytes"]),"--header","Accept-Encoding: identity",
             "--no-ssl-auto-client-cert","--max-redirs","0","--output",dest,"--url",p["url"]],root,40,env)
        need(receipt.file_info(dest,"wheel-"+p["name"])==expected,"PUBLISHER_IDENTITY:"+p["name"])
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(acquire,prior["rows"]))
    index={}; copies=[]
    for row in prior["rows"]:
        p=archives/row["archive"]["path"]
        receipt.read_wheel(p,{k:row["archive"][k] for k in ("bytes","sha256")},
                           row["notice_files"]+row["additional_notice_candidates"],notices,index,copies,row["name"])
    need(len(copies)==96,"NOTICE_COUNT")
    emit("PUBLISHER_PASS",wheels=len(rows),bytes=sum(x["bytes"] for x in rows.values()),
         notices=len(copies),asset_hashes=len(index))
    # Real PyInstaller reader contract on a tiny generated executable, not the product.
    # Only its exact already-admitted wheels are installed; no Pillow substitution.
    names={"altgraph","packaging","pefile","pyinstaller","pyinstaller-hooks-contrib","pywin32-ctypes","setuptools"}
    lock=root/"freezer-lock.txt"
    lock.write_text("".join(f'{n}=={rows[n]["version"]} --hash=sha256:{rows[n]["sha256"]}\n'
                            for n in sorted(names)),encoding="ascii")
    run([sys.executable,"-I","-B","-m","venv",root/"venv"],root,90,env)
    py=root/"venv"/"Scripts"/"python.exe"
    run([py,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","--no-input",
         "install","--no-index","--no-deps","--only-binary=:all:","--require-hashes",
         "--no-cache-dir","--force-reinstall","--find-links",archives,"-r",lock],root,90,env)
    run([py,"-I","-B","-m","pip","--isolated","check"],root,30,env)
    run([py,"-I","-B","-c",
         "import json,sys,pathlib;sys.path.insert(0,sys.argv[1]);from python_kit import validate_manifest;validate_manifest(json.loads((pathlib.Path(sys.argv[1])/'python_inputs.PROPOSED.json').read_text(encoding='utf-8')))",
         kit],root,30,env)
    synthetic=root/"fixture.py"; synthetic.write_text("print('synthetic only')\n",encoding="ascii")
    env["PYINSTALLER_CONFIG_DIR"]=str(root/"freezer-cache")
    run([py,"-I","-B","-m","PyInstaller","--noconfirm","--clean","--onefile",
         "--name","content-fixture","--distpath",root/"dist","--workpath",root/"build",
         "--specpath",root,synthetic],root,120,env)
    engine=root/"dist"/"content-fixture.exe"
    before=receipt.file_info(engine,"synthetic-engine")
    need(before["bytes"]>2,"SYNTHETIC_ENGINE")
    # Read from the same installed freezer, without executing the executable.
    code=("import json,sys,pathlib;sys.path.insert(0,sys.argv[1]);"
          "import frozen_content_receipt as r;"
          "from PyInstaller.archive.readers import CArchiveReader;"
          "from importlib.metadata import version;"
          "r.need(version('pyinstaller')=='6.22.3','FREEZER_VERSION');"
          "p=pathlib.Path(sys.argv[2]);a=r.file_info(p,'synthetic-engine');"
          "v=r.inspect(CArchiveReader(str(p)),{},r.host_assets());"
          "r.need(r.file_info(p,'synthetic-engine')==a,'ENGINE_DRIFT');"
          "print(json.dumps({'engine':a,'toc_entries':len(v['toc']),"
          "'pyz_modules':v['pyz_module_count'],'assets':len(v['assets'])}))")
    p=subprocess.run([str(py),"-I","-B","-c",code,str(kit),str(engine)],cwd=root,
                     env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT,timeout=45,check=False)
    if p.returncode:
        emit("ARCHIVE_REFUSED",exit=p.returncode,bytes=len(p.stdout),sha256=hashlib.sha256(p.stdout).hexdigest())
        tail=p.stdout.decode("utf-8","replace").splitlines()
        reason=tail[-1] if tail else "NO_OUTPUT"
        # Preserve only the bounded final exception, no host paths.
        if reason.startswith("ValueError: ") and all(c.isalnum() or c in " _:-." for c in reason):
            raise ValueError("SYNTHETIC_CARCHIVE:"+reason[:180])
        raise ValueError("SYNTHETIC_CARCHIVE")
    observed=json.loads(p.stdout)
    need(observed["engine"]==before and observed["toc_entries"]>0 and observed["pyz_modules"]>0,"SYNTHETIC_CONTENT")
    emit("ARCHIVE_PASS",**observed)
    emit("RESULT",publisher_wheels=42,notice_copies=96,synthetic_archive=True,
         pillow_actual=False,product_engine=False,product_launch=False,redistribution=False,formal_credit=0)

if __name__=="__main__":
    main()
