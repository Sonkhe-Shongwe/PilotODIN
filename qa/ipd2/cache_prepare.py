"""IPD-2 cache-only isolated package preparation. No application or browser launch."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import re
import stat
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[2]
OP = "P4-IPD-2-CACHE-PREPARATION-20261205"
PINS = {
    "frontend/package-lock.json": "5ee5736f9672e117c981b97446376cfb907d27c6",
    "qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json": "ea4de3f3123bba0f952b76327a3ab8f3d6d8e206",
    "qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json": "b36e81aaf1c6cc2f5c5df8abf2b6e37e5d7d0754",
}
PROFILE = "windows-x64-cp311-source-test"
THREE = {"node_modules/@playwright/test", "node_modules/playwright", "node_modules/playwright-core"}
TYPES = {"node_modules/@types/estree":"estree", "node_modules/@types/react":"react", "node_modules/@types/react-dom":"react-dom"}
PY_SHA = "e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff"
MAX_EXPANDED = 512 * 1024**2
MAX_MEMBERS = 50000
DEADLINE = time.monotonic() + 600

def need(condition, label):
    if time.monotonic() > DEADLINE:
        raise ValueError("PREPARATION_DEADLINE")
    if not condition:
        raise ValueError(label)

def plain(path, directory=False):
    path = Path(path)
    need(path.is_absolute(), "ABSOLUTE_PATH")
    for part in reversed((path, *path.parents)):
        s = part.lstat()
        need(not stat.S_ISLNK(s.st_mode) and not getattr(s,"st_file_attributes",0) & 0x400, "REDIRECTED_INPUT")
        if part != path or directory:
            need(stat.S_ISDIR(s.st_mode), "DIRECTORY_IDENTITY")
        else:
            need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "FILE_IDENTITY")
    need(os.path.normcase(str(path.resolve())) == os.path.normcase(str(path)), "PATH_IDENTITY")
    return path.lstat()

def read(path, limit, expected=None):
    before=plain(path)
    need(0 < before.st_size <= limit and (expected is None or before.st_size==expected), "FILE_SIZE")
    with path.open("rb") as f:
        opened=os.fstat(f.fileno())
        need((opened.st_dev,opened.st_ino,opened.st_size,opened.st_mtime_ns)==(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns),"FILE_CHANGED")
        raw=f.read(before.st_size+1)
        end=os.fstat(f.fileno())
    after=plain(path)
    need(len(raw)==before.st_size and all((x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)==(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns) for x in (end,after)), "FILE_CHANGED")
    return raw

def sha(raw, algo="sha256"):
    return hashlib.new(algo, raw).hexdigest()

def blob(raw):
    return sha(b"blob "+str(len(raw)).encode()+b"\0"+raw,"sha1")

def strict_json(raw):
    def unique(pairs):
        d={}
        for k,v in pairs:
            need(k not in d,"DUPLICATE_JSON_KEY")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:need(False,"NONFINITE_JSON"))

def pinned(rel):
    raw=read(ROOT/rel,2*1024**2)
    normalized=raw.replace(b"\r\n",b"\n")
    need(blob(raw)==PINS[rel] or blob(normalized)==PINS[rel],"SOURCE_PIN")
    return strict_json(raw)

def path_parts(name):
    parts=name.split("/")
    for p in parts:
        need(bool(p) and p not in (".","..") and p==p.rstrip(" .") and
             not any(ord(c)<32 or c in '<>:"\\|?*' for c in p) and
             not re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\..*)?",p),"ARCHIVE_PATH")
    return parts

def archive_index(archive,row,decision):
    infos=archive.getmembers()
    need(0<len(infos)<=MAX_MEMBERS and sum(i.size for i in infos)<=MAX_EXPANDED,"ARCHIVE_BOUNDS")
    roots=set()
    entries={}
    spelling={}
    dirs=set()
    for i in infos:
        need((i.isfile() or i.isdir()) and not i.issparse() and i.size>=0,"ARCHIVE_MEMBER_TYPE")
        parts=path_parts(i.name)
        roots.add(parts[0])
        for n in range(1,len(parts)+1):
            p="/".join(parts[:n])
            folded=p.casefold()
            need(folded not in spelling or spelling[folded]==p,"ARCHIVE_CASE_COLLISION")
            spelling[folded]=p
            if n<len(parts) or i.isdir():
                dirs.add(p)
        if i.isfile():
            need(len(parts)>1 and i.name not in entries,"ARCHIVE_DUPLICATE")
            entries[i.name]=i
    need(not dirs.intersection(entries),"ARCHIVE_FILE_DIRECTORY_COLLISION")
    need(len(roots)==1 and roots <= ({"package",TYPES[row["id"]]} if row["id"] in TYPES else {"package"}),"ARCHIVE_ROOT")
    prefix=next(iter(roots))
    def member(n,cap):
        need(n in entries and 0<entries[n].size<=cap,"NOTICE_OR_METADATA_MISSING")
        with archive.extractfile(entries[n]) as f:
            data=f.read(entries[n].size+1)
        need(len(data)==entries[n].size,"ARCHIVE_MEMBER_LENGTH")
        return data
    meta=member(prefix+"/package.json",2*1024**2)
    m=strict_json(meta)
    need(m["name"]==row["id"].removeprefix("node_modules/") and m["version"]==row["version"] and m.get("license")==row["declared_license"],"ARCHIVE_METADATA")
    if row.get("package_json_sha256"):
        need(sha(meta)==row["package_json_sha256"],"ARCHIVE_METADATA_HASH")
    candidates=[n for n in entries if re.fullmatch(r"(?:license|licence|copying|ofl|notice)(?:[._-].*)?",n.rsplit("/",1)[-1],re.I)]
    if decision.get("require_primary_notice"):
        need(bool(candidates) and any(bool(member(n,8*1024**2)) for n in candidates),"PRIMARY_NOTICE")
    if decision.get("expected_primary_notice_sha256"):
        need(any(sha(member(n,8*1024**2))==decision["expected_primary_notice_sha256"] for n in candidates),"PRIMARY_NOTICE_HASH")
    for n,digest in decision.get("required_notice_sha256",{}).items():
        need(sha(member(n,8*1024**2))==digest,"NOTICE_HASH")
    return prefix,entries

def locate(row,local):
    digest=row["sha512"]
    candidates=[
        ("C5_FRONTEND_R3",local/"PilotODIN-C5"/"stage-b-frontend-r3"/"archives"/row["filename"]),
        ("C5_FRONTEND_R2",local/"PilotODIN-C5"/"stage-b-frontend-r2"/"archives"/row["filename"]),
        ("NPM_CONTENT_CACHE",local/"npm-cache"/"_cacache"/"content-v2"/"sha512"/digest[:2]/digest[2:4]/digest[4:]),
    ]
    for label,p in candidates:
        try:
            p.lstat()
        except FileNotFoundError:
            continue
        raw=read(p,row["bytes"],row["bytes"])
        need(sha(raw,"sha512")==digest and ("sha256" not in row or sha(raw)==row["sha256"]),"CACHED_ARCHIVE_HASH")
        return label,raw
    return None,None

def main():
    need(os.name=="nt" and os.environ.get("PROCESSOR_ARCHITECTURE")=="AMD64" and struct.calcsize("P")==8 and sys.implementation.name=="cpython" and sys.version_info[:3]==(3,11,9),"WINDOWS_PYTHON_PROFILE")
    need(len(sys.argv)==2 and sys.argv[1]=="--cache-only-ipd2","EXPLICIT_SCOPE")
    need(not os.environ.get("GITHUB_ACTIONS"),"LOCAL_ONLY")
    local=Path(os.environ["LOCALAPPDATA"])
    python=local/"PilotODIN-C5"/"venv"/"Scripts"/"python.exe"
    need(Path(sys.executable)==python and sha(read(python,257024,257024))==PY_SHA,"RETAINED_PYTHON_IDENTITY")
    temp=Path(os.environ["TEMP"])
    plain(temp,True)
    stage=temp/"PilotODIN-IPD-2-Cache-Preparation-20261205"
    plain(stage,True)
    need({p.name for p in stage.iterdir()}=={"attempt.txt"},"EXCLUSIVE_RESERVED_STAGE")
    need(read(stage/"attempt.txt",2048).decode("utf-8-sig").strip()==OP,"ATTEMPT_MARKER")
    lock=pinned("frontend/package-lock.json")
    plan=pinned("qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json")
    reviewed=pinned("qa/c5_managed_dev/dev_vm_01_functional_use.REVIEWED.json")
    profile,=[p for p in plan["profiles"] if p["id"]==PROFILE]
    rows=profile["npm_archives"]
    decision=reviewed["profiles"][PROFILE]["archives"]
    expected={k for k,v in lock["packages"].items() if k and ("os" not in v or "win32" in v["os"]) and ("cpu" not in v or "x64" in v["cpu"])}
    need(len(expected)==len(rows)==30 and {r["id"] for r in rows}==expected and len(lock["packages"])==91 and sum(r["bytes"] for r in rows)==30978940,"LOCK_GRAPH")
    need(sum(r["bytes"] for r in rows if r["id"] in THREE)==4151344,"CORRECTION_SCOPE")
    need(reviewed["manifest_blob"]==PINS["qa/c5_managed_dev/dev_vm_01_functional_inputs.PROPOSED.json"] and reviewed["redistribution"]=="NOT_AUTHORISED","REVIEW_IDENTITY")
    inputs={}
    missing=[]
    sources={}
    total=0
    for row in rows:
        k=row["id"]
        need(re.fullmatch(r"node_modules/(?:@[a-z0-9._-]+/)?[a-z0-9._-]+",k) and Path(row["filename"]).name==row["filename"],"PACKAGE_PATH")
        entry=lock["packages"][k]
        need(row["integrity"]==entry["integrity"] and row["url"]==entry["resolved"] and row["version"]==entry["version"],"LOCK_ENTRY")
        digest=base64.b64decode(entry["integrity"].removeprefix("sha512-"),validate=True).hex()
        need(len(digest)==128 and row.get("sha512",digest)==digest,"LOCK_INTEGRITY")
        row["sha512"]=digest
        d=decision[row["filename"]]
        need(d["sha512"]==digest and all(d.get(field)=="REVIEWED" for field in ("use","security","licence_use")) and d["notice_disposition"] in ("RETAINED_REQUIRED_NOTICES","REVIEWED_NO_APPLICABLE_NOTICE"),"REVIEW_HELD")
        label,raw=locate(row,local)
        if raw is None:
            missing.append(k)
            continue
        with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
            prefix,entries=archive_index(archive,row,d)
            total+=sum(i.size for i in entries.values())
        need(total<=MAX_EXPANDED,"AGGREGATE_EXPANSION_CAP")
        inputs[k]=raw
        sources[label]=sources.get(label,0)+1
    if missing:
        print(json.dumps({"operation":OP,"status":"CACHE_INCOMPLETE_NO_STAGING","verified":len(inputs),"missing":missing,"playwright_verified":len(THREE.intersection(inputs)),"sources":sources,"network":False,"browser_launch":False,"acceptance_credit":0},separators=(",",":")),flush=True)
        return 2
    frontend=stage/"frontend"
    frontend.mkdir()
    manifest=[]
    count=0
    for row in rows:
        k=row["id"]
        with tarfile.open(fileobj=io.BytesIO(inputs[k]),mode="r:gz") as archive:
            prefix,entries=archive_index(archive,row,decision[row["filename"]])
            destination=frontend.joinpath(*k.split("/"))
            destination.mkdir(parents=True,exist_ok=False)
            members=[]
            for name,i in entries.items():
                target=destination.joinpath(*path_parts(name)[1:])
                target.parent.mkdir(parents=True,exist_ok=True)
                plain(target.parent,True)
                with archive.extractfile(i) as stream,target.open("xb") as out:
                    hasher=hashlib.sha256()
                    remaining=i.size
                    while remaining:
                        block=stream.read(min(remaining,65536))
                        need(bool(block),"MEMBER_SHORT_READ")
                        out.write(block)
                        hasher.update(block)
                        remaining-=len(block)
                    need(not stream.read(1),"MEMBER_EXTRA_BYTES")
                need(plain(target).st_size==i.size,"STAGED_FILE_SIZE")
                with target.open("rb") as f:
                    need(hashlib.file_digest(f,"sha256").hexdigest()==hasher.hexdigest(),"STAGED_FILE_HASH")
                members.append({"name":"/".join(path_parts(name)[1:]),"bytes":i.size,"sha256":hasher.hexdigest()})
                count+=1
                need(count<=MAX_MEMBERS,"AGGREGATE_MEMBER_CAP")
            manifest.append({"package":k,"version":row["version"],"archive_sha512":row["sha512"],"files":members})
    manifest_bytes=json.dumps({"operation":OP,"packages":manifest},separators=(",",":"),sort_keys=True).encode()
    with (stage/"package-manifest.json").open("xb") as f:
        f.write(manifest_bytes)
    need(read(stage/"package-manifest.json",64*1024**2)==manifest_bytes,"MANIFEST_SETTLEMENT")
    print(json.dumps({"operation":OP,"status":"CACHE_GRAPH_STAGED_NOT_RUNTIME_ADMITTED","verified":30,"playwright_verified":3,"reused_matching_graph":27,"sources":sources,"archive_bytes":30978940,"expanded_bytes":total,"files":count,"manifest_sha256":sha(manifest_bytes),"network":False,"browser_launch":False,"acceptance_credit":0},separators=(",",":")),flush=True)
    return 0

if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        reason=str(exc)
        if not re.fullmatch(r"[A-Z0-9_]{1,64}",reason):
            reason=type(exc).__name__
        print(json.dumps({"operation":OP,"status":"STOP_NO_REPLAY","reason":reason,"acceptance_credit":0},separators=(",",":")),flush=True)
        sys.exit(1)
