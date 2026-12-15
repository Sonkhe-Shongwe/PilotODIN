"""Read-only local source and syntax preflight for held WSL validation R1.
No acquisition, native imports, source materialization or execution.
"""
import ast
import json
import os
import pathlib
import platform
import pwd
import re
import subprocess
import sys

ROOT=pathlib.Path(__file__).resolve().parents[1]
OP="P4-WSL-V21-LINUX-VALIDATION-20261203-R1"
SOURCES={
    "candidate":("c3878a1de50d985345991e05ff0c4bd289506de1","65e529e6cb63b18afd31593574a170c7c9ce339c",1872),
    "harness":("da35086aedade7c6d8be7c1872ebe9c84613c773","82a3c4ab332c9c20bec31faefdb5326af0582933",1669),
}
ENV={"PATH":"/usr/bin:/bin","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
     "GIT_NO_LAZY_FETCH":"1","GIT_ALLOW_PROTOCOL":"file","GIT_NO_REPLACE_OBJECTS":"1",
     "GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0","LANG":"C.UTF-8","LC_ALL":"C.UTF-8"}
GIT=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","core.fsmonitor=false","-C",str(ROOT)]
def need(ok,code):
    if not ok: raise ValueError(code)
def git(*args,data=None):
    p=subprocess.run(GIT+list(args),input=data,env=ENV,capture_output=True,timeout=60)
    need(len(p.stdout)<=4*1024**2 and len(p.stderr)<=65536,"GIT_OUTPUT_BOUND")
    return p
def source(name):
    commit,tree,count=SOURCES[name]
    c=git("cat-file","-t",commit)
    t=git("rev-parse","--verify",commit+"^{tree}")
    if c.returncode!=0 and t.returncode!=0:
        need(name=="harness","CANDIDATE_MISSING")
        return {"available":False,"expected_files":count}
    need(c.returncode==0 and c.stdout.strip()==b"commit" and t.returncode==0
         and t.stdout.decode("ascii").strip()==tree,"SOURCE_TREE")
    listing=git("ls-tree","-r","-z",commit)
    need(listing.returncode==0,"TREE_LISTING")
    objects=set()
    paths=set()
    for raw in listing.stdout.split(b"\0"):
        if not raw: continue
        meta,path=raw.split(b"\t",1)
        mode,kind,digest=meta.split()
        need(mode in (b"100644",b"100755") and kind==b"blob" and re.fullmatch(b"[0-9a-f]{40}",digest)
             and path not in paths,"TREE_MEMBER")
        paths.add(path);objects.add(digest)
    need(len(paths)==count,"TREE_COUNT")
    sorted_ids=sorted(objects)
    checked=git("cat-file","--batch-check",data=b"\n".join(sorted_ids)+b"\n")
    rows=checked.stdout.splitlines()
    need(checked.returncode==0 and len(rows)==len(sorted_ids),"OBJECT_CHECK")
    for digest,row in zip(sorted_ids,rows):
        fields=row.split()
        need(len(fields)==3 and fields[0]==digest and fields[1]==b"blob"
             and fields[2].isdigit() and 0<=int(fields[2])<=8*1024**2,"OBJECT_MISSING_OR_TYPE")
    return {"available":True,"expected_files":count,"observed_files":len(paths),"unique_blobs":len(objects)}
def main():
    need(len(sys.argv)==1 and os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04"
         and platform.machine()=="x86_64" and "microsoft-standard-wsl2" in platform.release().lower(),"WSL_SCOPE")
    base=pathlib.Path(pwd.getpwuid(os.getuid()).pw_dir)/"PilotODIN-DevBridge-v2"
    need((base/"persistent-linux-validation-20261203/logs/harness_tree.exit.json").is_file()
         and not os.path.lexists(base/"persistent-linux-validation-20261203-r1"),"JOURNAL_SCOPE")
    for rel in ("tools/wsl_persistent_linux_validation_r1.py","tools/wsl_persistent_linux_receipt_r1.py",
                "tools/wsl_persistent_linux_publish_r1.py","tools/wsl_persistent_linux_preflight_r1.py"):
        ast.parse((ROOT/rel).read_bytes())
    need(git("rev-parse","--git-dir").returncode==0,"GIT_CONTEXT")
    results={name:source(name) for name in SOURCES}
    status="PASS" if results["harness"]["available"] else "HARNESS_MISSING"
    print(json.dumps({"operation":OP,"status":status,"syntax":"PASS","sources":results},sort_keys=True))
    return 0 if status=="PASS" else 2
if __name__=="__main__":
    try: sys.exit(main())
    except Exception as exc:
        reason=str(exc)
        print(json.dumps({"operation":OP,"status":"STOP","reason":reason if re.fullmatch("[A-Z0-9_]+",reason) else type(exc).__name__},sort_keys=True))
        sys.exit(1)
