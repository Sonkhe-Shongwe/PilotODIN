"""Same-job, read-only PyInstaller contents and conservative notice assembly.

No extraction to executable paths, code execution from the archive, rights
approval, or product mutation. The private QA bundle is not a release kit.
"""
import ast
import hashlib
import os
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tempfile
import zipfile

NATIVE={".dll",".pyd",".exe",".lib",".a",".so"}
FONT={".ttf",".otf",".ttc",".pfb",".pfa",".afm",".woff",".woff2"}
PIN="4025791b808b124ad788d3619a841a18082ff609"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def info(b):
    return {"bytes":len(b),"sha256":digest(b)}

def blob(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()

def path_name(value):
    need(isinstance(value,str) and 0<len(value)<=1024,"MEMBER_NAME")
    name=value.replace("\\","/")
    p=PurePosixPath(name)
    need(not p.is_absolute() and all(x not in ("",".","..") and ":" not in x for x in name.split("/")),"MEMBER_PATH")
    return name

MAX_FILE_BYTES=256*1024**2

def file_info(p, role="file", limit=MAX_FILE_BYTES):
    # Fixed role labels only, never absolute host paths in failure messages.
    need(0<limit<=MAX_FILE_BYTES,"FILE_LIMIT")
    need(re.fullmatch(r"[a-zA-Z0-9_.-]{1,160}",role) is not None,"FILE_ROLE")
    need(not p.is_symlink(),f"FILE_SCOPE:{role}:SYMLINK")
    try:
        observed=p.stat()
    except FileNotFoundError:
        raise ValueError(f"FILE_SCOPE:{role}:MISSING") from None
    except OSError:
        raise ValueError(f"FILE_SCOPE:{role}:STAT_FAILED") from None
    need(stat.S_ISREG(observed.st_mode),f"FILE_SCOPE:{role}:NOT_REGULAR")
    need(observed.st_size<=limit,f"FILE_SCOPE:{role}:SIZE_{observed.st_size}_LIMIT_{limit}")
    with p.open("rb") as f:
        return {"bytes":observed.st_size,"sha256":hashlib.file_digest(f,"sha256").hexdigest()}

def write_new(path, body):
    with path.open("xb") as f:
        f.write(body)
    need(file_info(path,"notice-or-inventory")==info(body),"COPY_IDENTITY")

def add_notice(out, package, path, data):
    need(re.fullmatch("[a-z0-9_.-]+",package) and 0<len(data)<=4*1024**2,"NOTICE_SCOPE")
    path=path_name(path)
    name=package+"--"+digest(path.encode())[:20]+".txt"
    write_new(out/name,data)
    return {"package":package,"source_path":path,"file":name,**info(data)}

# Data files can be frozen under CArchive type b as well as native assets.
# A byte match establishes possible origin, not a redistribution licence.
# Keep legacy native/font matching separate and cap all additional reads.
MAX_ADDITIONAL_INDEX_BYTES=1024*1024**2
MAX_ADDITIONAL_INDEX_ENTRIES=100000

def index_wheel_data(z, names, package, data_index, scan_budget):
    for n,e in sorted(names.items()):
        if e.is_dir() or PurePosixPath(n).suffix.lower() in NATIVE|FONT:
            continue
        mode=(e.external_attr >> 16) & 0xffff
        if stat.S_IFMT(mode) not in (0, stat.S_IFREG):
            scan_budget["excluded_nonregular"]+=1
            continue
        if e.file_size==0:
            # Empty content cannot distinguish provenance.
            scan_budget["excluded_empty"]+=1
            continue
        if e.file_size>128*1024**2:
            scan_budget["excluded_large"]+=1
            continue
        need(scan_budget["entries"]<MAX_ADDITIONAL_INDEX_ENTRIES and
             scan_budget["bytes"]+e.file_size<=MAX_ADDITIONAL_INDEX_BYTES,
             "WHEEL_DATA_INDEX_BUDGET")
        h=hashlib.sha256(); total=0
        with z.open(e) as stream:
            while True:
                chunk=stream.read(1024*1024)
                if not chunk: break
                total+=len(chunk)
                need(total<=e.file_size,"WHEEL_DATA_SIZE")
                h.update(chunk)
        need(total==e.file_size,"WHEEL_DATA_SIZE")
        scan_budget["entries"]+=1
        scan_budget["bytes"]+=total
        key=h.hexdigest()
        # Keep bounded candidate examples, but count all matches.
        row=data_index.setdefault(key,{"count":0,"examples":[],"paths":{}})
        # Exact archive paths, not basenames or suffix guesses. The total number
        # of indexed path entries is bounded by MAX_ADDITIONAL_INDEX_ENTRIES.
        row["paths"].setdefault(n,[]).append(package+"/"+n)
        row["count"]+=1
        if len(row["examples"])<8:
            row["examples"].append(package+"/"+n)

def new_scan_budget():
    return {"entries":0,"bytes":0,"excluded_nonregular":0,
            "excluded_empty":0,"excluded_large":0}

def read_wheel(path, expected, rows, out, asset_index, notices, package, data_index=None, scan_budget=None):
    need(file_info(path,"wheel-"+package)==expected,"WHEEL_IDENTITY:"+package)
    with zipfile.ZipFile(path) as z:
        entries=z.infolist()
        need(len(entries)<=30000 and sum(x.file_size for x in entries)<=512*1024**2,"WHEEL_BOUND")
        names={path_name(x.filename.rstrip("/")):x for x in entries}
        need(len(names)==len(entries),"WHEEL_DUPLICATE")
        for n in rows:
            p=n["path"]; entry=names[p]
            need(0<entry.file_size<=4*1024**2,"NOTICE_BOUND")
            b=z.read(entry)
            need(info(b)=={k:n[k] for k in ("bytes","sha256")},"NOTICE_IDENTITY")
            notices.append(add_notice(out,package,p,b))
        for n,e in names.items():
            if not e.is_dir() and PurePosixPath(n).suffix.lower() in NATIVE|FONT:
                need(e.file_size<=128*1024**2,"WHEEL_ASSET_BOUND")
                data=z.read(e)
                asset_index.setdefault(digest(data),[]).append(package+"/"+n)
        if data_index is not None:
            need(scan_budget is not None,"WHEEL_DATA_BUDGET_MISSING")
            index_wheel_data(z,names,package,data_index,scan_budget)

def inspect(reader, asset_index, host_index, data_index=None):
    toc=[]; assets=[]; module_count=0; modules=[]; seen=set()
    need(0<len(reader.toc)<=30000,"CARCHIVE_BOUND")
    for raw,entry in sorted(reader.toc.items()):
        name=path_name(raw)
        need(name.casefold() not in seen,"CARCHIVE_DUPLICATE")
        seen.add(name.casefold())
        offset,compressed,size,flag,kind=entry
        need(isinstance(size,int) and 0<=size<=256*1024**2,"CARCHIVE_SIZE")
        toc.append({"path":name,"type":kind,"bytes":size})
        if kind=="z":
            # Only read embedded table of contents; never unmarshal a code entry.
            pyz=reader.open_embedded_archive(raw)
            module_count+=len(pyz.toc)
            need(module_count<=30000,"PYZ_MODULE_BOUND")
            for module in sorted(pyz.toc):
                need(isinstance(module,str) and 0<len(module)<=1024,"PYZ_MODULE_NAME")
                modules.append(module)
        ext=PurePosixPath(name).suffix.lower()
        if kind=="b" or ext in NATIVE|FONT:
            body=reader.extract(raw)
            need(isinstance(body,bytes) and len(body)==size,"CARCHIVE_ASSET_SIZE")
            row={"path":name,"type":kind,**info(body)}
            row["wheel_matches"]=asset_index.get(row["sha256"],[])
            row["host_matches"]=host_index.get(row["sha256"],[])
            row["classification"]="WHEEL_MATCH" if row["wheel_matches"] else ("HOST_MATCH" if row["host_matches"] else "UNATTRIBUTED")
            # Additional byte evidence is kept separate from native attribution.
            # A data match cannot qualify a native asset or an ambiguous origin.
            match=(data_index or {}).get(row["sha256"],{"count":0,"examples":[]})
            row["wheel_data_matches"]=match["examples"]
            row["wheel_data_match_count"]=match["count"]
            exact=match.get("paths",{}).get(name,[]) if ext not in NATIVE|FONT else []
            row["wheel_data_exact_path_count"]=len(exact)
            row["wheel_data_exact_path_examples"]=exact[:8]
            # Corroboration only: keep the legacy ambiguity classification;
            # neither a path nor a byte match proves build provenance or rights.
            row["wheel_data_path_corroborated"]=(row["classification"]=="UNATTRIBUTED" and match["count"]>1 and len(exact)==1)
            if row["classification"]=="UNATTRIBUTED" and ext not in NATIVE|FONT and match["count"]:
                row["classification"]="WHEEL_DATA_MATCH" if match["count"]==1 else "WHEEL_DATA_AMBIGUOUS"
            assets.append(row)
    return {"toc":toc,"assets":assets,"pyz_module_count":module_count,"pyz_modules":modules}

# PyInstaller's generated Analysis TOC records the build-time inputs, including
# binaries collected from the host and source files compiled into the PYZ.
# Exact destination linkage is supporting origin evidence, not rights approval
# or byte equivalence for transformed/compiled output. Never evaluate code.
def analysis_index(body):
    need(len(body)<=32*1024**2,"ANALYSIS_TOC_BOUND")
    value=ast.literal_eval(body.decode("utf-8"))
    need(isinstance(value,(list,tuple)),"ANALYSIS_TOC_SHAPE")
    index={}; entries=0
    for section in value:
        if not isinstance(section,(list,tuple)):
            continue
        for row in section:
            if not (isinstance(row,(list,tuple)) and len(row)==3 and
                    all(isinstance(x,str) for x in row)):
                continue
            dest,source,kind=row
            if kind not in ("BINARY","EXTENSION","DATA","PYMODULE"):
                continue
            need(0<len(source)<=4096,"ANALYSIS_SOURCE_NAME")
            key=("module",dest) if kind=="PYMODULE" else ("asset",path_name(dest))
            entries+=1
            need(entries<=100000,"ANALYSIS_TOC_ENTRIES")
            index.setdefault(key,set()).add((source,kind))
    need(entries>0,"ANALYSIS_TOC_EMPTY")
    return index

def analysis_roots(source):
    roots=[("product",source),("environment",Path(sys.prefix)),
           ("managed_python",Path(sys.base_prefix))]
    for name,role in (("SystemRoot","windows"),("ProgramFiles","program_files"),
                      ("ProgramFiles(x86)","program_files_x86")):
        value=os.environ.get(name)
        if value:
            roots.append((role,Path(value)))
    return roots

def source_member_evidence(evidence, asset_index, data_index, notice_packages):
    """Bind only an exact installed wheel member path and source-byte hash.
    This is supporting provenance/notice evidence, never a rights decision.
    """
    if evidence["status"]!="SOURCE_HASHED":
        return {"status":"SOURCE_NOT_HASHED"}
    if evidence["root_role"]!="environment":
        return {"status":"NON_WHEEL_ROOT"}
    parts=evidence["relative_path"].split("/")
    if len(parts)<3 or [x.casefold() for x in parts[:2]]!=["lib","site-packages"]:
        return {"status":"NOT_INSTALLED_WHEEL_MEMBER"}
    member="/".join(parts[2:])
    sha=evidence["sha256"]
    if PurePosixPath(member).suffix.lower() in NATIVE|FONT:
        matches=[p for p in asset_index.get(sha,[]) if p.partition("/")[2]==member]
    else:
        matches=data_index.get(sha,{}).get("paths",{}).get(member,[])
    matches=sorted(set(matches))
    if len(matches)!=1:
        return {"status":"AMBIGUOUS_LOCKED_MEMBER" if matches else "NO_EXACT_LOCKED_MEMBER",
                "candidate_count":len(matches)}
    package,_,member=matches[0].partition("/")
    return {"status":"EXACT_LOCKED_WHEEL_MEMBER","package":package,"member":member,
            "notice_status":"CAPTURED" if package in notice_packages else "NOT_CAPTURED"}


def capture_analysis_origins(analysis,observed,roots,asset_index=None,data_index=None,notice_packages=()):
    identity=file_info(analysis,"analysis-toc",32*1024**2)
    body=analysis.read_bytes()
    need(info(body)==identity,"ANALYSIS_TOC_DRIFT")
    index=analysis_index(body)
    resolved=[(role,p.resolve()) for role,p in roots if p.is_absolute()]
    cache={}; budget=0
    def source_evidence(source):
        nonlocal budget
        p=Path(source)
        if not p.is_absolute():
            return {"status":"SOURCE_OUTSIDE_SCOPE_OR_ALIAS","reason":"NONABSOLUTE"}
        if p.is_symlink():
            return {"status":"SOURCE_OUTSIDE_SCOPE_OR_ALIAS","reason":"LEAF_ALIAS"}
        try:
            target=p.resolve(strict=True)
            role,relative=next(((r,target.relative_to(root).as_posix())
                for r,root in resolved if target.is_relative_to(root)),(None,None))
            if role is None:
                return {"status":"SOURCE_OUTSIDE_SCOPE_OR_ALIAS","reason":"RESOLVED_OUTSIDE_ADMITTED_ROOT"}
            if target not in cache:
                st=target.stat()
                if not stat.S_ISREG(st.st_mode):
                    return {"status":"SOURCE_NOT_REGULAR"}
                if st.st_size>MAX_FILE_BYTES or budget+st.st_size>512*1024**2:
                    return {"status":"SOURCE_BUDGET_REFUSED"}
                budget+=st.st_size
                cache[target]=file_info(target,"analysis-source")
            return {"status":"SOURCE_HASHED","root_role":role,"relative_path":relative,**cache[target]}
        except (OSError,ValueError,RuntimeError):
            return {"status":"SOURCE_UNREADABLE"}
    def link(namespace,name,frozen=None):
        choices=index.get((namespace,name),set())
        out={"name":name,"analysis_candidates":len(choices)}
        if len(choices)!=1:
            return {**out,"status":"NO_EXACT_ANALYSIS_DESTINATION" if not choices else "AMBIGUOUS_ANALYSIS_DESTINATION"}
        source,kind=next(iter(choices))
        evidence=source_evidence(source)
        out.update({"analysis_type":kind,"source":evidence,"status":evidence["status"],
                    "source_member":source_member_evidence(evidence,asset_index or {},data_index or {},notice_packages)})
        if evidence["status"]=="SOURCE_HASHED":
            out["status"]=("COMPILED_SOURCE_REFERENCE_ONLY" if frozen is None else
                ("EXACT_SOURCE_BYTES" if frozen=={k:evidence[k] for k in ("bytes","sha256")}
                 else "SOURCE_BYTES_DIFFER"))
        return out
    residual=[link("asset",x["path"],{k:x[k] for k in ("bytes","sha256")})
              for x in observed["assets"] if x["classification"] in ("WHEEL_DATA_AMBIGUOUS","UNATTRIBUTED")]
    modules=[link("module",name) for name in observed["pyz_modules"]]
    def counts(rows):
        result={}
        for row in rows:
            key=row["status"];result[key]=result.get(key,0)+1
        return result
    def supporting_counts(rows,key):
        result={}
        for row in rows:
            item=row.get(key,{})
            label=item.get("reason") if key=="source" else item.get("status")
            if label is not None:
                result[label]=result.get(label,0)+1
        return result
    return {"analysis_toc":identity,"residual":residual,"modules":modules,
            "residual_counts":counts(residual),"module_counts":counts(modules),
            "residual_member_counts":supporting_counts(residual,"source_member"),
            "module_member_counts":supporting_counts(modules,"source_member"),
            "residual_refusal_reasons":supporting_counts(residual,"source"),
            "module_refusal_reasons":supporting_counts(modules,"source"),
            "source_files_hashed":len(cache),"source_bytes_hashed":budget,
            "redistribution_admitted":False}

def analysis_origin_fixture():
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder); inputs=root/"inputs";inputs.mkdir()
        dll=inputs/"demo.dll";dll.write_bytes(b"binary")
        py=inputs/"demo.py";py.write_bytes(b"source")
        other=inputs/"other.py";other.write_bytes(b"other")
        toc=root/"Analysis-00.toc"
        rows=[("demo.dll",str(dll),"BINARY"),("demo.py",str(py),"DATA"),
              ("duplicate.py",str(py),"DATA"),("duplicate.py",str(other),"DATA"),
              ("demo",str(py),"PYMODULE"),("Demo",str(other),"PYMODULE"),
              ("outside.py",str(py),"DATA"),("ignored",str(py),"PYSOURCE")]
        toc.write_text(repr(([],rows)),encoding="utf-8")
        def asset(name,data):
            return {"path":name,"classification":"UNATTRIBUTED",**info(data)}
        observed={"assets":[asset("demo.dll",b"binary"),asset("demo.py",b"transformed"),
                   asset("duplicate.py",b"source"),asset("DEMO.dll",b"binary"),
                   asset("missing",b"x")],"pyz_modules":["demo","Demo","absent"]}
        report=capture_analysis_origins(toc,observed,[("fixture",inputs)])
        need(report["residual_counts"]=={"EXACT_SOURCE_BYTES":1,"SOURCE_BYTES_DIFFER":1,
             "AMBIGUOUS_ANALYSIS_DESTINATION":1,"NO_EXACT_ANALYSIS_DESTINATION":2},"ANALYSIS_ASSET_FIXTURE")
        need(report["module_counts"]=={"COMPILED_SOURCE_REFERENCE_ONLY":2,
             "NO_EXACT_ANALYSIS_DESTINATION":1},"ANALYSIS_MODULE_FIXTURE")
        need(report["source_files_hashed"]==3 and report["redistribution_admitted"] is False,
             "ANALYSIS_SCOPE_FIXTURE")
        need(str(inputs) not in json.dumps(report),"ANALYSIS_ABSOLUTE_PATH_FIXTURE")
        denied=capture_analysis_origins(toc,observed,[])
        need(denied["residual_counts"]["SOURCE_OUTSIDE_SCOPE_OR_ALIAS"]==2,"ANALYSIS_ROOT_FIXTURE")
        try:
            analysis_index(repr(([("../escape",str(py),"DATA")],)).encode())
        except ValueError as exc:
            need(str(exc)=="MEMBER_PATH","ANALYSIS_TRAVERSAL_FIXTURE")
        else:
            raise ValueError("ANALYSIS_TRAVERSAL_NOT_REFUSED")
        try:
            analysis_index(b"__import__('os').getcwd()")
        except ValueError:
            pass
        else:
            raise ValueError("ANALYSIS_CODE_NOT_REFUSED")
    print("FROZEN_ANALYSIS_ORIGIN_FIXTURE_PASS",flush=True)


def source_member_fixture():
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder).resolve(); env=root/"env"; installed=env/"Lib/site-packages/pkg"
        installed.mkdir(parents=True)
        py=installed/"demo.py"; py.write_bytes(b"source")
        dll=installed/"native.dll"; dll.write_bytes(b"binary")
        outside=root/"outside.py"; outside.write_bytes(b"other")
        toc=root/"Analysis-00.toc"
        toc.write_text(repr(([],[
            ("pkg.demo",str(py),"PYMODULE"),("native.dll",str(dll),"BINARY"),
            ("outside",str(outside),"PYMODULE"),("relative","pkg/demo.py","PYMODULE")
        ])),encoding="utf-8")
        asset={"path":"native.dll","classification":"UNATTRIBUTED",**info(b"binary")}
        observed={"assets":[asset],"pyz_modules":["pkg.demo","outside","relative"]}
        native={digest(b"binary"):["package/pkg/native.dll"]}
        data={digest(b"source"):{"paths":{"pkg/demo.py":["package/pkg/demo.py"]}}}
        report=capture_analysis_origins(toc,observed,[("environment",env)],native,data,{"package"})
        need(report["residual"][0]["source_member"]=={"status":"EXACT_LOCKED_WHEEL_MEMBER",
             "package":"package","member":"pkg/native.dll","notice_status":"CAPTURED"},"MEMBER_NATIVE")
        module=report["modules"][0]
        need(module["status"]=="COMPILED_SOURCE_REFERENCE_ONLY" and
             module["source_member"]["status"]=="EXACT_LOCKED_WHEEL_MEMBER","MEMBER_COMPILED")
        need(report["module_refusal_reasons"]=={"RESOLVED_OUTSIDE_ADMITTED_ROOT":1,"NONABSOLUTE":1},
             "MEMBER_REFUSALS")
        need(report["module_member_counts"]=={"EXACT_LOCKED_WHEEL_MEMBER":1,"SOURCE_NOT_HASHED":2},
             "MEMBER_COUNTS")
        source=module["source"]
        need(source_member_evidence(source,native,data,set())["notice_status"]=="NOT_CAPTURED","MEMBER_NOTICE_MISSING")
        need(source_member_evidence(source,native,{},set())["status"]=="NO_EXACT_LOCKED_MEMBER","MEMBER_NO_HASH")
        wrong={digest(b"source"):{"paths":{"pkg/Demo.py":["package/pkg/Demo.py"]}}}
        need(source_member_evidence(source,native,wrong,set())["status"]=="NO_EXACT_LOCKED_MEMBER","MEMBER_NO_CASE_GUESS")
        ambiguous={digest(b"source"):{"paths":{"pkg/demo.py":["package/pkg/demo.py","other/pkg/demo.py"]}}}
        need(source_member_evidence(source,native,ambiguous,set())["status"]=="AMBIGUOUS_LOCKED_MEMBER","MEMBER_AMBIGUITY")
        need(source_member_evidence({**source,"root_role":"managed_python"},native,data,set())["status"]=="NON_WHEEL_ROOT",
             "MEMBER_ROOT")
        need(source_member_evidence({**source,"relative_path":"Scripts/demo.py"},native,data,set())["status"]=="NOT_INSTALLED_WHEEL_MEMBER",
             "MEMBER_PATH")
        need(str(root) not in json.dumps(report) and report["redistribution_admitted"] is False,"MEMBER_SCOPE")
    print("FROZEN_SOURCE_MEMBER_FIXTURE_PASS",flush=True)

def self_test():
    analysis_origin_fixture()
    source_member_fixture()
    class Reader:
        toc={"example.dll":(0,3,3,0,"b"),"fonts/demo.ttf":(3,4,4,0,"x"),"PYZ.pyz":(7,1,1,0,"z")}
        def extract(self,name):
            return {"example.dll":b"dll","fonts/demo.ttf":b"font"}[name]
        def open_embedded_archive(self,name):
            return type("PYZ",(),{"toc":{"example":0}})()
    v=inspect(Reader(),{digest(b"dll"):["example/example.dll"]},{})
    need(len(v["assets"])==2 and v["assets"][0]["classification"]=="WHEEL_MATCH" and v["assets"][1]["classification"]=="UNATTRIBUTED" and v["pyz_module_count"]==1,"FIXTURE_CLASSIFICATION")
    class Bad(Reader):
        toc={"../escape.dll":(0,3,3,0,"b")}
    try:
        inspect(Bad(),{}, {})
    except ValueError as e:
        need(str(e)=="MEMBER_PATH","FIXTURE_REFUSAL")
    else:
        raise ValueError("FIXTURE_TRAVERSAL")
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder); row=add_notice(p,"demo","demo/LICENSE",b"notice")
        need(file_info(p/row["file"])==info(b"notice"),"FIXTURE_NOTICE")
        def refused(path, reason, limit=MAX_FILE_BYTES):
            try:
                file_info(path,"fixture",limit)
            except ValueError as e:
                need(str(e)==f"FILE_SCOPE:fixture:{reason}","FIXTURE_SCOPE_REASON")
            else:
                raise ValueError("FIXTURE_SCOPE_NOT_REFUSED")
        refused(p/"absent","MISSING")
        refused(p,"NOT_REGULAR")
        refused(p/row["file"],"SIZE_6_LIMIT_5",5)
        from unittest.mock import patch
        with patch.object(type(p),"is_symlink",return_value=True):
            refused(p/row["file"],"SYMLINK")
    # Emulate the observed Windows alias without needing symlink privilege.
    with tempfile.TemporaryDirectory() as folder:
        base=Path(folder); regular=base/"python.exe"; alias=base/"python3.exe"
        regular.write_bytes(b"canonical"); alias.write_bytes(b"not-attributed")
        from unittest.mock import patch
        cls=type(base); real_is_symlink=cls.is_symlink
        with patch.object(cls,"is_symlink",lambda p: p==alias or real_is_symlink(p)):
            excluded=[]
            need(host_asset_index(base,excluded)=={digest(b"canonical"):["python.exe"]},"FIXTURE_HOST_ALIAS_INDEX")
            need(excluded==["python3.exe"],"FIXTURE_HOST_ALIAS_EXCLUDED")
            try:
                file_info(alias,"fixture-host-alias")
            except ValueError as e:
                need(str(e)=="FILE_SCOPE:fixture-host-alias:SYMLINK","FIXTURE_HOST_ALIAS_STRICT")
            else:
                raise ValueError("FIXTURE_HOST_ALIAS_NOT_REFUSED")
            other=base/"unexpected.dll"; other.write_bytes(b"unexpected")
        with patch.object(cls,"is_symlink",lambda p: p==alias or p==other or real_is_symlink(p)):
            try:
                host_asset_index(base,[])
            except ValueError as e:
                need(str(e)=="FILE_SCOPE:host-unexpected.dll:SYMLINK","FIXTURE_OTHER_ALIAS_STRICT")
            else:
                raise ValueError("FIXTURE_OTHER_ALIAS_NOT_REFUSED")
    # A synthetic locked wheel with exact data bytes, duplicates, empty data,
    # and a Unix symlink entry. Never extract or execute wheel members.
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder); wheel=p/"demo.whl"; out=p/"notices"; out.mkdir()
        with zipfile.ZipFile(wheel,"w") as z:
            z.writestr("demo/a.json",b"exact-data")
            z.writestr("demo/b.txt",b"shared-data")
            z.writestr("demo/c.txt",b"shared-data")
            z.writestr("demo/empty.txt",b"")
            z.writestr("demo/example.dll",b"dll")
            alias=zipfile.ZipInfo("demo/alias.txt")
            alias.create_system=3; alias.external_attr=(stat.S_IFLNK|0o777)<<16
            z.writestr(alias,b"target")
        data={}; native={}; budget=new_scan_budget()
        read_wheel(wheel,file_info(wheel),[],out,native,[],"demo",data,budget)
        need(budget=={"entries":3,"bytes":len(b"exact-data")+2*len(b"shared-data"),
                      "excluded_nonregular":1,"excluded_empty":1,"excluded_large":0},"FIXTURE_DATA_BUDGET")
        need(data[digest(b"exact-data")]["count"]==1 and data[digest(b"shared-data")]["count"]==2
             and digest(b"target") not in data and digest(b"") not in data,"FIXTURE_DATA_INDEX")
        class DataReader:
            bodies={"a.json":b"exact-data","b.txt":b"shared-data","unknown.txt":b"unknown",
                    "not-native.dll":b"exact-data","native.dll":b"dll"}
            toc={n:(0,len(b),len(b),0,"b") for n,b in bodies.items()}
            def extract(self,name): return self.bodies[name]
        rows={r["path"]:r for r in inspect(DataReader(),native,{},data)["assets"]}
        need(rows["a.json"]["classification"]=="WHEEL_DATA_MATCH" and
             rows["b.txt"]["classification"]=="WHEEL_DATA_AMBIGUOUS" and
             rows["unknown.txt"]["classification"]=="UNATTRIBUTED" and
             rows["not-native.dll"]["classification"]=="UNATTRIBUTED" and
             rows["native.dll"]["classification"]=="WHEEL_MATCH","FIXTURE_DATA_CLASSIFICATION")
        denied=new_scan_budget(); denied["entries"]=MAX_ADDITIONAL_INDEX_ENTRIES
        try:
            read_wheel(wheel,file_info(wheel),[],out,{},[],"demo",{},denied)
        except ValueError as exc:
            need(str(exc)=="WHEEL_DATA_INDEX_BUDGET","FIXTURE_DATA_BUDGET_REFUSAL")
        else:
            raise ValueError("FIXTURE_DATA_BUDGET_NOT_REFUSED")
    print("FROZEN_CONTENT_FIXTURE_PASS",flush=True)
    print("FROZEN_DATA_ATTRIBUTION_FIXTURE_PASS",flush=True)
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder); data={}; budget=new_scan_budget()
        for package,paths in (("a",["a/zone/A","same/path","a/other"]),("b",["b/zone/A","same/path"]),("c",["c/"+str(i) for i in range(10)])):
            wheel=p/(package+".whl")
            with zipfile.ZipFile(wheel,"w") as z:
                for name in paths: z.writestr(name,b"identical")
            with zipfile.ZipFile(wheel) as z:
                index_wheel_data(z,{x.filename:x for x in z.infolist()},package,data,budget)
        class PathReader:
            toc={n:(0,9,9,0,"b") for n in ("a/zone/A","b/zone/A","same/path","c/9","zone/A","a/zone/A.dll")}
            def extract(self,name): return b"identical"
        rows={r["path"]:r for r in inspect(PathReader(),{},{},data)["assets"]}
        need(all(rows[n]["wheel_data_path_corroborated"] and rows[n]["classification"]=="WHEEL_DATA_AMBIGUOUS" for n in ("a/zone/A","b/zone/A","c/9")),"FIXTURE_EXACT_PATH")
        need(rows["same/path"]["wheel_data_exact_path_count"]==2 and not rows["same/path"]["wheel_data_path_corroborated"],"FIXTURE_PATH_COLLISION")
        need(all(not rows[n]["wheel_data_path_corroborated"] for n in ("zone/A","a/zone/A.dll")),"FIXTURE_PATH_NO_GUESS")
        need(len(data[digest(b"identical")]["examples"])==8 and rows["c/9"]["wheel_data_exact_path_examples"]==["c/c/9"],"FIXTURE_PATH_BEYOND_EXAMPLES")
        case_only=PathReader()
        case_only.toc={"A/zone/A":(0,9,9,0,"b")}
        case_row=inspect(case_only,{},{},data)["assets"][0]
        need(not case_row["wheel_data_path_corroborated"],"FIXTURE_CASE_NO_GUESS")
        duplicate=PathReader()
        duplicate.toc={"a/zone/A":(0,9,9,0,"b"),"A/zone/A":(0,9,9,0,"b")}
        try:
            inspect(duplicate,{},{},data)
        except ValueError as exc:
            need(str(exc)=="CARCHIVE_DUPLICATE","FIXTURE_DUPLICATE_GUARD")
        else:
            raise ValueError("FIXTURE_DUPLICATE_NOT_REFUSED")
    print("FROZEN_DATA_PATH_FIXTURE_PASS",flush=True)

def load_receipt(receipt_path):
    raw=receipt_path.read_bytes()
    need(blob(raw)==PIN,"RIGHTS_RECEIPT_PIN")
    prior=json.loads(raw)
    need(len(prior["rows"])==42 and prior["summary"]["notice_matches"]==92,"RIGHTS_RECEIPT_SCOPE")
    return prior

def host_asset_index(base, excluded=None):
    """Index regular managed-host files; never attribute bytes to a symlink."""
    host_index={}
    for folder in (base,base/"DLLs"):
        if folder.is_dir():
            for p in sorted(folder.iterdir()):
                if p.suffix.lower() not in NATIVE:
                    continue
                # The actual managed Python runner exposes python3.exe as an
                # alias. It is not a regular binary, and is not a source of
                # archive bytes. Do not follow it or relax file_info.
                if p==base/"python3.exe" and p.is_symlink():
                    if excluded is not None:
                        excluded.append("python3.exe")
                    continue
                if p.is_file():
                    role="host-"+p.name
                    host_index.setdefault(file_info(p,role)["sha256"],[]).append(p.relative_to(base).as_posix())
    return host_index

def host_assets(excluded=None):
    return host_asset_index(Path(sys.base_prefix),excluded)

def preflight_inputs(archives,pillow,receipt_path):
    prior=load_receipt(receipt_path)
    for row in prior["rows"]:
        expected={k:row["archive"][k] for k in ("bytes","sha256")}
        need(file_info(archives/row["archive"]["path"],"wheel-"+row["name"])==expected,
             "WHEEL_IDENTITY:"+row["name"])
    need(file_info(Path(pillow["path"]),"pillow")=={k:pillow[k] for k in ("bytes","sha256")},
         "PILLOW_IDENTITY")
    excluded=[]
    host_assets(excluded)
    print("FROZEN_CONTENT_INPUT_PREFLIGHT_PASS",flush=True)

def capture(engine, archives, pillow, receipt_path, out, analysis=None, source=None):
    from PyInstaller.archive.readers import CArchiveReader
    from importlib.metadata import version
    need(version("pyinstaller")=="6.22.3","FREEZER_VERSION")
    before=file_info(engine,"engine")
    prior=load_receipt(receipt_path)
    out.mkdir()
    index={}; notices=[]; data_index={}; scan_budget=new_scan_budget()
    for row in prior["rows"]:
        p=archives/row["archive"]["path"]
        expected={k:row["archive"][k] for k in ("bytes","sha256")}
        read_wheel(p,expected,row["notice_files"]+row["additional_notice_candidates"],out,index,notices,row["name"],data_index,scan_budget)
    # Current Pillow wheel is locally produced; bind actual same-job identity.
    p=Path(pillow["path"])
    expected={k:pillow[k] for k in ("bytes","sha256")}
    need(file_info(p,"pillow")==expected,"PILLOW_IDENTITY")
    with zipfile.ZipFile(p) as z:
        names=[n for n in z.namelist() if n.endswith(".dist-info/licenses/LICENSE")]
        need(len(names)==1 and z.getinfo(names[0]).file_size<=4*1024**2,"PILLOW_NOTICE")
        b=z.read(names[0]);need(b"===== fribidi =====" in b and b"===== freetype =====" in b,"PILLOW_NATIVE_NOTICES")
        rows=[{"path":names[0],**info(b)}]
    read_wheel(p,expected,rows,out,index,notices,"pillow",data_index,scan_budget)
    excluded_host_aliases=[]
    host_index=host_assets(excluded_host_aliases)
    license_file=Path(sys.base_prefix)/"LICENSE.txt"
    if license_file.is_file():
        notices.append(add_notice(out,"cpython","LICENSE.txt",license_file.read_bytes()))
    reader=CArchiveReader(str(engine))
    observed=inspect(reader,index,host_index,data_index)
    origin=(capture_analysis_origins(analysis,observed,analysis_roots(source),index,data_index,
                                     {n["package"] for n in notices})
            if analysis is not None and source is not None else None)
    need(file_info(engine,"engine")==before,"ENGINE_DRIFT")
    report={"engine":before,"contents":observed,"notices":notices,
            "scope":"Private same-job QA evidence; conservative wheel notices, actual CArchive asset hashes; no release or redistribution admission",
            "cpython_notice_present":license_file.is_file(),"excluded_host_aliases":excluded_host_aliases,"data_scan":scan_budget,"redistribution_admitted":False}
    report["analysis_origins"]=origin
    write_new(out/"inventory.json",(json.dumps(report,sort_keys=True,indent=1)+"\n").encode())
    assets=observed["assets"]
    summary={"engine":before,"toc_entries":len(observed["toc"]),"pyz_modules":observed["pyz_module_count"],
             "assets":len(assets),"fonts":sum(PurePosixPath(x["path"]).suffix.lower() in FONT for x in assets),
             "wheel_matches":sum(x["classification"]=="WHEEL_MATCH" for x in assets),
             "host_matches":sum(x["classification"]=="HOST_MATCH" for x in assets),
             "data_matches":sum(x["classification"]=="WHEEL_DATA_MATCH" for x in assets),
             "data_ambiguous":sum(x["classification"]=="WHEEL_DATA_AMBIGUOUS" for x in assets),
             "ambiguous_exact_path_corroborated":sum(x["wheel_data_path_corroborated"] for x in assets),
             "data_scan":scan_budget,
             "legacy_unattributed":sum(x["classification"] not in ("WHEEL_MATCH","HOST_MATCH") for x in assets),
             "unattributed":sum(x["classification"] in ("UNATTRIBUTED","WHEEL_DATA_AMBIGUOUS") for x in assets),
             "unattributed_names":[x["path"] for x in assets if x["classification"] in ("UNATTRIBUTED","WHEEL_DATA_AMBIGUOUS")][:40],
             "notice_files":len(notices),"inventory":file_info(out/"inventory.json","inventory"),
             "cpython_notice_present":license_file.is_file(),"excluded_host_aliases":excluded_host_aliases,"redistribution_admitted":False}
    summary["analysis_origins"]=(None if origin is None else {k:origin[k] for k in
        ("analysis_toc","residual_counts","module_counts","source_files_hashed","source_bytes_hashed","redistribution_admitted")})
    print(json.dumps(summary,sort_keys=True),flush=True)

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        self_test()
    elif len(sys.argv)==5 and sys.argv[1]=="--preflight":
        preflight_inputs(Path(sys.argv[2]),json.loads(sys.argv[3]),Path(sys.argv[4]))
    else:
        need(len(sys.argv) in (6,8),"ARGUMENTS")
        capture(Path(sys.argv[1]),Path(sys.argv[2]),json.loads(sys.argv[3]),Path(sys.argv[4]),Path(sys.argv[5]),
                *(Path(x) for x in sys.argv[6:]))
