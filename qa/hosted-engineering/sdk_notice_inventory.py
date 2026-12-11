"""Focused exact SDK, macro and MPL evidence; read only, no installation."""
import hashlib,io,json,re,subprocess,sys,tarfile,zipfile,tomllib
from pathlib import Path,PurePosixPath
import xml.etree.ElementTree as ET
CURL=r"C:\Windows\System32\curl.exe"
def need(v,m):
    if not v: raise ValueError(m)
def sha(b): return hashlib.sha256(b).hexdigest()
def info(p,b): return {"path":p,"bytes":len(b),"sha256":sha(b)}
def emit(t,v): print("SDK_"+t,json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(",",":")),flush=True)
def get(url,limit,missing=False):
    need(url.startswith(("https://api.nuget.org/v3-flatcontainer/","https://static.crates.io/crates/","https://raw.githubusercontent.com/","https://www.mozilla.org/media/MPL/2.0/")),"URL_SCOPE")
    p=subprocess.run([CURL,"--disable","--silent","--show-error","--proto","=https","--max-time","35","--max-filesize",str(limit),"--write-out","\n%{http_code}",url],capture_output=True,timeout=40)
    body,sep,code=p.stdout.rpartition(b"\n")
    need(sep and len(body)<=limit,"HTTP_BOUND")
    if missing and code==b"404" and p.returncode==0:return None
    need(p.returncode==0 and code==b"200" and body,"HTTP_"+code.decode("ascii","replace"))
    return body
def archive(name,version,size,digest):
    prefix=name+"-"+version
    b=get("https://static.crates.io/crates/"+name+"/"+prefix+".crate",size+1024)
    need(len(b)==size and sha(b)==digest,"CRATE_IDENTITY")
    rows={}
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz") as t:
        total=0
        for m in t:
            p=PurePosixPath(m.name)
            need(p.parts and p.parts[0]==prefix and not p.is_absolute() and all(x not in (".","..") and ":" not in x and "\\" not in x for x in p.parts),"CRATE_PATH")
            need(m.isfile() or m.isdir(),"CRATE_TYPE")
            if m.isdir():continue
            rel="/".join(p.parts[1:])
            total+=m.size
            need(rel not in rows and total<=128*1024**2 and m.size<=32*1024**2 and len(rows)<20000,"CRATE_BOUND")
            with t.extractfile(m) as f: rows[rel]=f.read(m.size+1)
            need(len(rows[rel])==m.size,"CRATE_SIZE")
    return rows
def main():
    root=Path(sys.argv[1])
    lock=(root/"frontend/src-tauri/Cargo.lock").read_bytes()
    need(hashlib.sha1(b"blob "+str(len(lock)).encode()+b"\0"+lock).hexdigest()=="f635ba1f8257266c242429e2b44ae94b039329b9","LOCK")
    pins={(p["name"],p["version"]):p.get("checksum") for p in tomllib.loads(lock.decode())["package"]}
    for n,v,d in [("webview2-com-sys","0.39.1","b3a07132775117d6065853d9d1178157b8c90e228de47129d6bce2c7edebedfb"),("webview2-com-macros","0.8.1","67a921c1b6914c367b2b823cd4cde6f96beec77d30a939c8199bb377cf9b9b54"),("selectors","0.38.0","8adfa1c298912827b8a28b223b3b874357397ae706e6190acd9bf28cee99114d")]:
        need(pins[(n,v)]==d,"LOCK_ROW")
    syscrate=archive("webview2-com-sys","0.39.1",5768930,pins[("webview2-com-sys","0.39.1")])
    url="https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.3800.47/microsoft.web.webview2.1.0.3800.47.nupkg"
    body=get(url,128*1024**2)
    comparisons=[];notices=[];manifest=None;signature=None
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        entries=z.infolist()
        need(len(entries)<20000 and sum(x.file_size for x in entries)<512*1024**2,"SDK_BOUND")
        names=set()
        for x in entries:
            p=PurePosixPath(x.filename)
            need(not p.is_absolute() and all(k not in (".","..") and ":" not in k and "\\" not in k for k in p.parts) and x.filename.lower() not in names,"SDK_PATH")
            names.add(x.filename.lower())
            if x.is_dir():continue
            if p.name.lower().endswith(".nuspec"):
                need(manifest is None and x.file_size<1024**2,"NUSPEC")
                v=z.read(x);m=ET.fromstring(v)
                fields={k.tag.split("}")[-1]:(k.text or "").strip() for k in m.iter() if k.tag.split("}")[-1] in ("id","version","authors","license","licenseUrl")}
                need(fields.get("id","").lower()=="microsoft.web.webview2" and fields.get("version")=="1.0.3800.47","SDK_ID")
                manifest={"file":info(x.filename,v),"fields":fields}
            if p.name.lower()==".signature.p7s":
                need(x.file_size<1024**2,"SIG_BOUND");signature=info(x.filename,z.read(x))
            if re.search(r"licen[cs]e|notice|redist|eula",p.name,re.I) and not p.name.lower().endswith((".dll",".lib",".exe",".xml",".png",".jpg",".targets",".props")):
                need(x.file_size<=4*1024**2,"NOTICE_BOUND")
                v=z.read(x)
                # Log only bounded short relevant clause lines; full publisher text not copied to repo.
                t=v.decode("utf-8-sig",errors="replace")
                hits=[line.strip()[:450] for line in t.splitlines() if re.search(r"distributable|redistribut|object code|static.lib|loader|distribution|third party|third-party",line,re.I)]
                notices.append({**info(x.filename,v),"relevant_lines":hits[:20]})
        need(manifest is not None,"NUSPEC_MISSING")
        for path,expected in sorted(syscrate.items()):
            if not path.lower().endswith((".dll",".lib")):continue
            found=[x for x in entries if not x.is_dir() and x.filename.lower().endswith("/"+path.lower())]
            need(len(found)<=1,"SDK_MEMBER_AMBIGUOUS")
            actual=z.read(found[0]) if found else None
            comparisons.append({"crate":info(path,expected),"sdk":info(found[0].filename,actual) if actual is not None else None,"match":actual==expected})
    emit("PACKAGE",{"url":url,"archive":info("microsoft.web.webview2.1.0.3800.47.nupkg",body),"manifest":manifest,"signature":signature,"signature_validated":False,"comparisons":comparisons,"notices":notices})
    macro=archive("webview2-com-macros","0.8.1",3416,pins[("webview2-com-macros","0.8.1")])
    rev="dffa41a8a46d3f5565eefbff2de57d38d399f158"
    local=macro["src/lib.rs"]
    remote=get("https://raw.githubusercontent.com/wravery/webview2-rs/"+rev+"/crates/callback-macros/src/lib.rs",1024**2,True)
    norm=lambda b:b.replace(b"\r\n",b"\n")
    emit("MACRO",{"revision":rev,"archive":info("src/lib.rs",local),"upstream":info("crates/callback-macros/src/lib.rs",remote) if remote is not None else None,"exact_match":remote==local,"newline_normalized_match":remote is not None and norm(remote)==norm(local),"trim_final_newline_match":remote is not None and norm(remote).rstrip(b"\n")==norm(local).rstrip(b"\n"),"upstream_missing":remote is None})
    selectors=archive("selectors","0.38.0",69601,pins[("selectors","0.38.0")])
    rev="572ecba2d1600e7c3d490586692a209faf703baa"
    entries=[]
    for k,v in sorted(selectors.items()):
        if not k.endswith(".rs"):continue
        u=get("https://raw.githubusercontent.com/servo/stylo/"+rev+"/selectors/"+k,2*1024**2,True)
        entries.append({"archive":info(k,v),"upstream":info("selectors/"+k,u) if u is not None else None,"exact_match":u==v,"newline_normalized_match":u is not None and norm(u)==norm(v)})
    mplurl="https://www.mozilla.org/media/MPL/2.0/index.f75d2927d3c1.txt"
    mpl=get(mplurl,128*1024)
    need(mpl.startswith(b"Mozilla Public License Version 2.0") and b"3.2. Distribution of Executable Form" in mpl and b"Exhibit A" in mpl,"MPL_TEXT")
    emit("MPL",{"license":info("MPL-2.0.txt",mpl),"url":mplurl,"selector_revision":rev,"crate_source_url":"https://static.crates.io/crates/selectors/selectors-0.38.0.crate","source_files":entries,"source_file_count":len(entries),"exact_matches":sum(x["exact_match"] for x in entries),"redistribution_admitted":False})
    emit("SUMMARY",{"sdk_members":len(comparisons),"sdk_matches":sum(x["match"] for x in comparisons),"sdk_notices":len(notices),"macro_exact":remote==local,"macro_newline_match":remote is not None and norm(remote)==norm(local),"selectors_source_matches":sum(x["exact_match"] for x in entries),"selectors_source_files":len(entries),"mpl_text_observed":True,"compiled":False,"redistribution_admitted":False})
if __name__=="__main__":main()
