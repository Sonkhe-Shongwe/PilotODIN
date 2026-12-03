"""Held Windows-only publication of a single exact WSL PASS summary.
No WSL execution, dependency acquisition, automatic credential transfer or retry.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import types
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
HELD=False
ACTIVATION=("docs/WSL_V21_LINUX_PUBLICATION_BINDING_R1_2026-12-03.json","7c5a2a7386ad6038d4aaadba2c75d79c6d027824")
OP="P4-WSL-V21-LINUX-VALIDATION-20261203-R1"
PINS={
    "receipt":("tools/wsl_persistent_linux_receipt_r1.py","28140697d9a4701d03945b466bcd5c77be023853"),
    "state_machine":("tools/wsl_receipt_publication.py","dfdd4fc286c9197f5e44e46630e7faca9ca0181b"),
    "windows":("tools/dev_bridge.py","2aa70436e1c3a9c5115ebae7868484921a17a931"),
}

def need(ok,code):
    if not ok: raise ValueError(code)

def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def pinned(pair):
    path=ROOT/pair[0]
    need(path.resolve()==path and path.is_file() and not path.is_symlink() and path.stat().st_size<=2*1024**2,"SOURCE_PATH")
    raw=path.read_bytes().replace(b"\r\n",b"\n")
    need(blob(raw)==pair[1],"SOURCE_PIN")
    return raw

def load(key):
    pair=PINS[key]
    mod=types.ModuleType("held_"+key)
    mod.__file__=str(ROOT/pair[0])
    exec(compile(pinned(pair),mod.__file__,"exec"),mod.__dict__)
    return mod

def unique(pairs):
    result={}
    for k,v in pairs:
        need(k not in result,"DUPLICATE_JSON_KEY")
        result[k]=v
    return result

def main():
    need(os.name=="nt" and not os.environ.get("GITHUB_ACTIONS") and len(sys.argv)==1
         and not HELD and ACTIVATION is not None,"PUBLICATION_HELD")
    import msvcrt
    binding=json.loads(pinned(ACTIVATION),object_pairs_hook=unique)
    need(binding["operation"]==OP and binding["status"]=="APPROVED_ONE_WSL_PASS_RECEIPT_PUBLICATION","PUBLICATION_BINDING")
    auth=binding["authority_ref"]
    need(binding["owner_instruction"].encode() in pinned((auth["path"],auth["blob_sha"])),"AUTHORITY_PIN")
    target=binding["target"]
    need(set(target)=={"number","id"} and all(type(v) is int and v>0 for v in target.values())
         and target=={"number":17,"id":6764119549},"PUBLICATION_TARGET")
    expected=binding["issued_worker"]
    need(re.fullmatch("[0-9a-f]{40}",expected["blob_sha"]) and expected["path"]=="tools/wsl_persistent_linux_validation_r1.py","WORKER_PIN")
    pub,sm,win=load("receipt"),load("state_machine"),load("windows")
    raw=sys.stdin.buffer.read(8193)
    need(0<len(raw)<=8192,"RECEIPT_BOUND")
    summary=json.loads(raw.decode("ascii"),object_pairs_hook=unique)
    pub.receipt_body(summary,expected["blob_sha"])
    gh=shutil.which("gh")
    need(gh is not None,"GITHUB_CLI_REQUIRED")
    local=Path(os.environ["LOCALAPPDATA"])
    win.plain(local,True)
    base=local/"PilotODIN-DevBridge-v2"
    base.mkdir(exist_ok=True)
    win.plain(base,True)
    stage=base/"persistent-linux-publication-20261203-r1"
    stage.mkdir(exist_ok=True)
    win.plain(stage,True)
    lock=stage/"publication.lock"
    if os.path.lexists(lock): win.plain(lock)
    with lock.open("a+b") as guard:
        guard.seek(0,2)
        if guard.tell()==0: guard.write(b"0"); guard.flush()
        guard.seek(0)
        msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        journal_path=stage/"publication.sqlite3"
        if os.path.lexists(journal_path): win.plain(journal_path)
        pub.TARGET=target
        pub.HELD=False
        publisher=pub.Publisher(win.gh_api(gh))
        journal=pub.Journal(journal_path,summary,expected["blob_sha"])
        try:
            ident=sm.publish(journal,publisher.lookup,publisher.post)
        finally:
            journal.close()
        print(json.dumps({"operation":OP,"status":"PUBLISHED","issue":target["number"],"comment":ident,
                          "acceptance_credit":0},sort_keys=True),flush=True)

if __name__=="__main__":
    try:
        main()
    except BaseException as exc:
        reason=str(exc)
        print(json.dumps({"operation":OP,"status":"STOP","reason":reason if re.fullmatch("[A-Z0-9_]+",reason) else type(exc).__name__,
                          "recovery":"PRESERVE_RECEIPT_LOOKUP_ONLY_IF_POST_UNCERTAIN","acceptance_credit":0},sort_keys=True),flush=True)
        sys.exit(1)
