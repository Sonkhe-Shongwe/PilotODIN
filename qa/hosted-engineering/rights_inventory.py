"""Read-only Windows-target Rust archive/notice inventory, no compilation or licence grant."""
import collections
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tarfile
import tomllib

TARGET = "x86_64-pc-windows-msvc"
REG = "registry+https://github.com/rust-lang/crates.io-index"
LOCK = "f635ba1f8257266c242429e2b44ae94b039329b9"
NOTICE = re.compile(r"^(?:licen[cs]e|copying|copyright|notice|unlicense|authors)(?:[._-].*|[0-9].*)?$", re.I)
def need(ok, code):
    if not ok:
        raise ValueError(code)
def emit(tag, row):
    print("RIGHTS_" + tag, json.dumps(row, sort_keys=True, ensure_ascii=True, separators=(",", ":")), flush=True)
def sha(path):
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode) and not path.is_symlink() and not getattr(s, "st_file_attributes", 0) & 0x400, "UNSAFE_FILE")
    with path.open("rb") as f:
        h = hashlib.file_digest(f, "sha256").hexdigest()
    after=path.lstat()
    keys=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
    need(all(getattr(s,k)==getattr(after,k) for k in keys),"FILE_DRIFT")
    return h
def notice_row(name, body):
    need(0 < len(body) <= 4*1024**2, "NOTICE_BOUND")
    return {"path":name,"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
def archive_notices(path, name, version, explicit):
    prefix = name + "-" + version
    rows, seen = [], set()
    with tarfile.open(path, "r:gz") as t:
        total = 0
        for i, m in enumerate(t):
            need(i < 100000, "ARCHIVE_MEMBER_BOUND")
            p = PurePosixPath(m.name)
            need(p.parts and p.parts[0] == prefix and not p.is_absolute() and all(x not in ("..", ".") and ":" not in x and "\\" not in x for x in p.parts), "ARCHIVE_PATH")
            rel = "/".join(p.parts[1:])
            need(rel not in seen, "ARCHIVE_DUPLICATE")
            seen.add(rel)
            need(m.isfile() or m.isdir(), "ARCHIVE_MEMBER_TYPE")
            total += m.size
            need(total <= 1024**3, "ARCHIVE_EXPANSION_BOUND")
            if m.isfile() and (NOTICE.fullmatch(p.name) or rel == explicit):
                need(0 < m.size <= 4*1024**2 and len(rows)<128, "NOTICE_BOUND")
                with t.extractfile(m) as f:
                    body=f.read(m.size+1)
                need(len(body)==m.size,"NOTICE_READ")
                rows.append(notice_row(rel, body))
    return sorted(rows,key=lambda x:x["path"])
def main():
    root=Path(sys.argv[1]).resolve(strict=True)
    cargo=Path(sys.argv[2]).resolve(strict=True)
    metadata=Path(sys.argv[3])
    lock=(root/"frontend/src-tauri/Cargo.lock").read_bytes()
    need(hashlib.sha1(b"blob "+str(len(lock)).encode()+b"\0"+lock).hexdigest()==LOCK,"LOCK_PIN")
    locked=tomllib.loads(lock.decode())["package"]
    pins={(x["name"],x["version"]):x["checksum"] for x in locked if x.get("source")==REG}
    need(len(pins)==455 and all(re.fullmatch("[0-9a-f]{64}",x) for x in pins.values()),"LOCK_INVENTORY")
    need(metadata.stat().st_size <= 64*1024**2,"METADATA_BOUND")
    md=json.loads(metadata.read_bytes())
    packages={p["id"]:p for p in md["packages"]}
    nodes={n["id"]:n for n in md["resolve"]["nodes"]}
    start=md["resolve"]["root"]
    need(start in packages and packages[start]["name"]=="pilotodin-desktop","ROOT")
    # Cargo metadata includes build and dev feature unification; include all
    # reachable target-filtered nodes conservatively, not a linker map.
    seen=set(); todo=[start]
    while todo:
        key=todo.pop()
        if key in seen: continue
        need(key in nodes and key in packages,"GRAPH_NODE")
        seen.add(key)
        todo.extend(x["pkg"] for x in nodes[key]["deps"])
    rows=[]
    for key in sorted(seen):
        p=packages[key]
        name,version=p["name"],p["version"]
        need(re.fullmatch(r"[A-Za-z0-9_-]+",name) and re.fullmatch(r"[A-Za-z0-9.+-]+",version),"PACKAGE_NAME")
        expression=p.get("license")
        explicit=p.get("license_file")
        if explicit:
            ep=Path(explicit)
            if ep.is_absolute():
                explicit=ep.relative_to(Path(p["manifest_path"]).parent).as_posix()
            else:
                explicit=ep.as_posix()
            need(".." not in PurePosixPath(explicit).parts and ":" not in explicit,"LICENSE_FILE_SCOPE")
        notices=[]; archive=None
        if p["source"]==REG:
            expected=pins.get((name,version))
            need(expected is not None,"UNLOCKED_PACKAGE")
            matches=list((cargo/"registry/cache").glob("*/"+name+"-"+version+".crate"))
            if len(matches)!=1:
                row={"name":name,"version":version,"source":"registry","license":expression,"license_file":explicit,"status":"ARCHIVE_MISSING_OR_AMBIGUOUS","notices":[]}
                rows.append(row);emit("ROW",row);continue
            path=matches[0]
            need(path.resolve(strict=True).is_relative_to(cargo),"ARCHIVE_REDIRECT")
            need(path.stat().st_size<=128*1024**2 and sha(path)==expected,"ARCHIVE_CHECKSUM")
            archive={"bytes":path.stat().st_size,"sha256":expected}
            notices=archive_notices(path,name,version,explicit)
            need(sha(path)==expected,"ARCHIVE_DRIFT")
            source="registry"
        else:
            need(p["source"] is None,"UNEXPECTED_SOURCE")
            local=Path(p["manifest_path"]).resolve(strict=True).parent
            if key==start:
                need(local==root/"frontend/src-tauri","LOCAL_ROOT")
                source="first_party"
            else:
                need(name=="tauri-plugin-shell" and version=="2.6.0" and local==root/"third_party/tauri-plugin-shell-2.6.0","LOCAL_DEPENDENCY")
                source="vendored"
                for q in sorted(local.iterdir()):
                    if q.is_file() and NOTICE.fullmatch(q.name):
                        need(q.stat().st_size<=4*1024**2,"LOCAL_NOTICE_BOUND")
                        notices.append(notice_row(q.name,q.read_bytes()))
        status="FIRST_PARTY" if source=="first_party" else ("NOTICE_AND_DECLARATION_OBSERVED" if expression and notices and (not explicit or any(n["path"]==explicit for n in notices)) else "REVIEW_GAP")
        row={"name":name,"version":version,"source":source,"license":expression,"license_file":explicit,"archive":archive,"notices":notices,"status":status}
        rows.append(row);emit("ROW",row)
    digest=hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
    emit("SUMMARY",{"scope":"target-filtered conservative Cargo metadata graph, includes build/dev; not exact linked code or licence clearance","target":TARGET,"lock_registry":len(pins),"reachable":len(seen),"registry":sum(x["source"]=="registry" for x in rows),"statuses":dict(collections.Counter(x["status"] for x in rows)),"expressions":dict(collections.Counter(x["license"] or "UNDECLARED" for x in rows if x["source"]!="first_party")),"notice_files":sum(len(x["notices"]) for x in rows),"rows_sha256":digest,"redistribution_admitted":False,"compiled":False})
if __name__=="__main__":
    main()
