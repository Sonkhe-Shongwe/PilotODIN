"""Six exact crate gaps: verify archives, VCS metadata and upstream notices; no execution."""
import hashlib, io, json, os, re, subprocess, sys, tarfile, tomllib
from pathlib import Path, PurePosixPath
from urllib.parse import quote
ROWS = [
("alloc-stdlib","0.3.0",6922,"0b5c1865780388bfa186411ab5f247819487fc4864c6e9c3106611fa347586e1","dropbox/rust-alloc-no-stdlib","BSD-3-Clause"),
("selectors","0.38.0",69601,"8adfa1c298912827b8a28b223b3b874357397ae706e6190acd9bf28cee99114d","servo/stylo","MPL-2.0"),
("tauri-plugin","2.7.4",22593,"6c18076d9b04211cb4899387aab97497e8edd0d02cd21710623afcdde27145d1","tauri-apps/tauri","Apache-2.0 OR MIT"),
("webview2-com-macros","0.8.1",3416,"67a921c1b6914c367b2b823cd4cde6f96beec77d30a939c8199bb377cf9b9b54","wravery/webview2-rs","MIT"),
("webview2-com-sys","0.39.1",5768930,"b3a07132775117d6065853d9d1178157b8c90e228de47129d6bce2c7edebedfb","wravery/webview2-rs","MIT"),
("webview2-com","0.39.1",19283,"3f89fca7a704cee10dcb3654c1dbb8941d1783132f1917358af75bec37a7d7e6","wravery/webview2-rs","MIT")]
CURL=r"C:\Windows\System32\curl.exe"
def need(v,m):
    if not v: raise ValueError(m)
def sha(b): return hashlib.sha256(b).hexdigest()
def emit(t,v): print("GAP_"+t,json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(",",":")),flush=True)
def get(url,limit,missing=False):
    # Exact official HTTPS hosts, no redirects, bounded reads, never run downloaded files.
    need(url.startswith(("https://static.crates.io/crates/","https://raw.githubusercontent.com/")),"URL_SCOPE")
    p=subprocess.run([CURL,"--disable","--silent","--show-error","--proto","=https","--max-time","12","--max-filesize",str(limit),"--write-out","\n%{http_code}",url],capture_output=True,timeout=16)
    body,sep,code=p.stdout.rpartition(b"\n")
    need(sep and len(body)<=limit,"HTTP_BOUND")
    if missing and code==b"404" and p.returncode==0: return None
    need(p.returncode==0 and code==b"200" and body,"HTTP_"+code.decode("ascii","replace"))
    return body
def info(path,b): return {"path":path,"bytes":len(b),"sha256":sha(b)}
def main():
    root=Path(sys.argv[1])
    lock=(root/"frontend/src-tauri/Cargo.lock").read_bytes()
    need(hashlib.sha1(b"blob "+str(len(lock)).encode()+b"\0"+lock).hexdigest()=="f635ba1f8257266c242429e2b44ae94b039329b9","LOCK")
    pins={(p["name"],p["version"]):p.get("checksum") for p in tomllib.loads(lock.decode())["package"]}
    results=[]; cache={}
    for name,version,size,expected,repo,lic in ROWS:
        need(pins[(name,version)]==expected,"LOCK_ROW")
        prefix=name+"-"+version
        body=get("https://static.crates.io/crates/"+name+"/"+prefix+".crate",size+1024)
        need(len(body)==size and sha(body)==expected,"ARCHIVE_IDENTITY")
        members={}; total=0
        with tarfile.open(fileobj=io.BytesIO(body),mode="r:gz") as tf:
            for m in tf:
                p=PurePosixPath(m.name)
                need(p.parts and p.parts[0]==prefix and not p.is_absolute() and all(x not in (".","..") and ":" not in x and "\\" not in x for x in p.parts),"ARCHIVE_PATH")
                rel="/".join(p.parts[1:])
                need(m.isfile() or m.isdir(),"ARCHIVE_TYPE")
                if m.isdir(): continue
                need(rel not in members and len(members)<20000,"ARCHIVE_DUPLICATE")
                total+=m.size
                need(total<=128*1024**2 and m.size<=32*1024**2,"ARCHIVE_BOUND")
                with tf.extractfile(m) as f: members[rel]=f.read(m.size+1)
                need(len(members[rel])==m.size,"MEMBER_SIZE")
        manifest=tomllib.loads(members["Cargo.toml"].decode())["package"]
        need(manifest["name"]==name and manifest["version"]==version and manifest.get("license")==lic,"MANIFEST")
        need(manifest.get("repository","").rstrip("/").removesuffix(".git")=="https://github.com/"+repo,"REPO_SCOPE")
        vcs=json.loads(members.get(".cargo_vcs_info.json",b"{}"))
        rev=vcs.get("git",{}).get("sha1"); dirty=vcs.get("git",{}).get("dirty",False); path=vcs.get("path_in_vcs","")
        # A missing or dirty VCS declaration is evidence of a gap, not a guessed revision.
        row={"name":name,"version":version,"license":lic,"archive":info(prefix+".crate",body),"repo":repo,"revision":rev,"dirty":dirty,"path_in_vcs":path,"archive_members":len(members),"native_members":[info(k,v) for k,v in sorted(members.items()) if k.lower().endswith((".dll",".lib",".exe",".a",".so",".winmd",".nupkg"))],"notice_candidates":[],"source_matches":[],"source_mismatches":[],"header_evidence":[]}
        for k,v in sorted(members.items()):
            if k.endswith((".rs",".c",".h",".cpp")):
                head=v[:4096]
                if re.search(rb"copyright|mozilla public license|spdx-license-identifier|redistribution and use|permission is hereby granted",head,re.I):
                    if len(row["header_evidence"])<12:
                        row["header_evidence"].append(info(k,head))
        if not isinstance(rev,str) or not re.fullmatch("[a-f0-9]{40}",rev) or dirty or not isinstance(path,str) or (path and not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*",path)) or ".." in PurePosixPath(path).parts:
            row["status"]="VCS_REVIEW_GAP";results.append(row);emit("ROW",row);continue
        def raw(rel):
            url="https://raw.githubusercontent.com/"+repo+"/"+rev+"/"+quote(rel,safe="/")
            if url not in cache: cache[url]=get(url,4*1024**2,True)
            return cache[url]
        def under(rel): return path+"/"+rel if path else rel
        # Match unchanged representative source and original manifest when present.
        choices=[]
        if "Cargo.toml.orig" in members: choices.append(("Cargo.toml.orig","Cargo.toml"))
        rust=sorted(k for k in members if k.endswith(".rs") and k.startswith("src/"))
        if "src/lib.rs" in rust: rust.remove("src/lib.rs");rust.insert(0,"src/lib.rs")
        choices.extend((k,k) for k in rust[:2])
        for local,remote in choices:
            upstream=raw(under(remote))
            if upstream is not None and upstream==members[local]: row["source_matches"].append(info(under(remote),upstream))
            else: row["source_mismatches"].append(under(remote))
        # Check package directory, its ancestors and workspace root; never follow a moving branch.
        parents=[""]
        if path:
            parts=path.split("/")
            parents+=["/".join(parts[:i]) for i in range(1,len(parts)+1)]
        names=("LICENSE","LICENSE.txt","LICENSE.md","LICENSE-MIT","LICENSE-APACHE","LICENSE_MIT","LICENSE_APACHE-2.0","COPYING","COPYING.txt","NOTICE","NOTICE.txt")
        for parent in parents:
            for filename in names:
                rel=parent+"/"+filename if parent else filename
                data=raw(rel)
                if data is not None:
                    row["notice_candidates"].append(info(rel,data))
        row["status"]="PINNED_UPSTREAM_NOTICE_CANDIDATE" if row["notice_candidates"] and row["source_matches"] else "UPSTREAM_REVIEW_GAP"
        results.append(row);emit("ROW",row)
    encoded=json.dumps(results,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()
    emit("SUMMARY",{"rows":len(results),"archive_matches":len(results),"upstream_notice_candidates":sum(x["status"]=="PINNED_UPSTREAM_NOTICE_CANDIDATE" for x in results),"native_members":sum(len(x["native_members"]) for x in results),"rows_sha256":sha(encoded),"redistribution_admitted":False,"compiled":False})
if __name__=="__main__": main()
