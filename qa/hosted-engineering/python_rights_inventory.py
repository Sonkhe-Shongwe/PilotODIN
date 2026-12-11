"""Read exact publisher wheels without installing; reconcile notices and obligation candidates."""
import hashlib,io,json,re,subprocess,sys,zipfile,collections
from pathlib import Path,PurePosixPath
from email.parser import BytesParser
from concurrent.futures import ThreadPoolExecutor
CURL=r"C:\Windows\System32\curl.exe"
def need(v,m):
    if not v: raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def info(n,b):return {"path":n,"bytes":len(b),"sha256":sha(b)}
def emit(t,v):print("PYRIGHTS_"+t,json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(",",":")),flush=True)
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def readpin(root,path,pin):
    b=(root/path).read_bytes();need(blob(b)==pin,"SOURCE_PIN_"+path);return b
def get(row):
    url=row["url"]
    need(re.fullmatch(r"https://files\.pythonhosted\.org/packages/[a-zA-Z0-9/_.+-]+",url) and url.endswith("/"+row["filename"]),"URL_SCOPE")
    p=subprocess.run([CURL,"--disable","--silent","--show-error","--fail","--proto","=https","--noproxy","*","--connect-timeout","10","--max-time","90","--max-filesize",str(row["bytes"]),"--url",url],capture_output=True,timeout=100)
    b=p.stdout;need(p.returncode==0 and len(b)==row["bytes"] and sha(b)==row["sha256"],"WHEEL_IDENTITY_"+row["name"]);return b
# These flags identify text for human/engineering review; they are not SPDX classification.
PATTERNS={
"gpl":r"gnu general public license|gnu general public licence|\bGPL[- ]?[23]\b",
"lgpl":r"gnu lesser general public licen[cs]e|gnu library general public licen[cs]e|\bLGPL\b",
"gpl_runtime_exception":r"runtime library exception|gcc runtime library exception",
"freezer_exception":r"special exception|bootloader exception|exception to the gpl|bundle.*commercial|bundled.*commercial",
"mpl":r"mozilla public licen[cs]e|\bMPL[- ]?2",
"font":r"font software|font licen[cs]e|typeface|adobe systems|bitstream|urw",
"source_offer":r"corresponding source|written offer|source code.*available|relink",
"patent":r"patent license|patent licence|patent grant",
"apache":r"apache license|apache licence",
"bsd":r"redistribution and use in source and binary forms",
"mit":r"permission is hereby granted, free of charge",
"psf":r"python software foundation license",
"copyright":r"copyright",
"public_domain":r"public domain|cc0 1.0",
"restriction":r"not permitted|may not be distributed|redistribution is prohibited|non-commercial|not for commercial use"
}
def signals(text):
    return sorted(k for k,p in PATTERNS.items() if re.search(p,text,re.I|re.S))
def primary_metadata(entries):
    return [x for x in entries if len(PurePosixPath(x.filename).parts)==2 and x.filename.endswith(".dist-info/METADATA")]

def inspect(row,prior):
    b=get(row);name=row["name"];previous={x["path"]:x for x in prior["notices"]}
    observed=[];extra=[];assets=[];hooks=[];primary=[];all_flags=set()
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        entries=z.infolist();seen=set()
        need(len(entries)<=30000 and sum(x.file_size for x in entries)<=512*1024**2,"ZIP_BOUND")
        meta=primary_metadata(entries)
        need(len(meta)==1 and meta[0].file_size<=4*1024**2,"METADATA_COUNT")
        mdbytes=z.read(meta[0]);need(sha(mdbytes)==row["metadata_sha256"],"METADATA_PIN")
        md=BytesParser().parsebytes(mdbytes)
        norm=lambda x:re.sub(r"[-_.]+","-",x).lower()
        need(norm(md["Name"])==name and md["Version"]==row["version"],"METADATA_IDENTITY")
        for x in entries:
            p=PurePosixPath(x.filename);rel=x.filename;low=rel.lower();base=p.name.lower()
            need(not p.is_absolute() and all(k not in (".","..") and ":" not in k and "\\" not in k for k in p.parts) and low not in seen,"ZIP_PATH")
            seen.add(low)
            if x.is_dir():continue
            is_notice=rel in previous or re.search(r"licen[cs]e|copying|copyright|notice|ofl|readme|redistribut|eula",base,re.I) and (base.endswith((".txt",".md",".rst",".license",".python",".html")) or "." not in base)
            if is_notice and x.file_size<=4*1024**2:
                data=z.read(x);t=data.decode("utf-8",errors="replace");flags=signals(t);all_flags.update(flags)
                item={**info(rel,data),"signals":flags}
                # retain only relevant clause fragments from exact terms, not wholesale text
                if name in ("pyinstaller","reportlab","scipy","numpy","scikit-learn"):
                    lines=[v.strip()[:240] for v in t.splitlines() if re.search(r"exception|bootloader|runtime library|corresponding source|font|redistribut|relink|commercial|libgfortran|openblas|libgcc",v,re.I)]
                    item["review_fragments"]=lines[:12]
                if rel in previous:
                    need(item["bytes"]==previous[rel]["bytes"] and item["sha256"]==previous[rel]["sha256"],"NOTICE_DRIFT")
                    observed.append(item)
                elif flags:
                    extra.append(item)
            if low.endswith((".ttf",".otf",".ttc",".pfb",".pfa",".afm",".woff",".woff2",".dll",".pyd",".exe",".lib",".so",".a")):
                need(x.file_size<=128*1024**2,"ASSET_BOUND")
                data=z.read(x)
                assets.append(info(rel,data))
            if "hook-reportlab" in low or "hook-pil" in low:
                need(x.file_size<=1024**2,"HOOK_BOUND")
                data=z.read(x)
                hooks.append({**info(rel,data),"data_collection_lines":[v.strip()[:250] for v in data.decode("utf-8",errors="replace").splitlines() if re.search(r"collect_data_files|datas\s*=|collect_all|include|exclude",v)][:10]})
        need(len(observed)==len(previous),"NOTICE_CLOSURE")
        license_value=md.get("License")
        if license_value: license_value=str(license_value)
        legacy={"present":bool(license_value),"bytes":len(license_value.encode()) if license_value else 0,"sha256":sha(license_value.encode()) if license_value else None,"first_line":license_value.strip().splitlines()[0][:240] if license_value and license_value.strip() else None,"signals":signals(license_value or "")}
        classes=[x for x in md.get_all("Classifier",[]) if x.startswith("License ::")]
        # No installed wheel is assumed distributed; freezer-specific roles only candidates.
        role="FREEZER_TOOL_OR_BOOTLOADER_REVIEW" if name=="pyinstaller" else ("BUILD_TOOL_CANDIDATE" if name in ("altgraph","pefile","pyinstaller-hooks-contrib","pywin32-ctypes","setuptools") else "APPLICATION_DEPENDENCY_CANDIDATE")
        return {"name":name,"version":row["version"],"archive":info(row["filename"],b),"license_expression":md.get("License-Expression"),"legacy_license":legacy,"classifiers":classes,"notice_files":sorted(observed,key=lambda x:x["path"]),"additional_notice_candidates":sorted(extra,key=lambda x:x["path"]),"asset_files":sorted(assets,key=lambda x:x["path"]),"hook_candidates":hooks,"signals":sorted(all_flags),"role":role,"nested_vendor_metadata":[x.filename for x in entries if x.filename.endswith(".dist-info/METADATA") and len(PurePosixPath(x.filename).parts)>2],"distribution_admitted":False}
def main():
    root=Path(sys.argv[1])
    plan=json.loads(readpin(root,"qa/p4_production_kit/python_inputs.PROPOSED.json","bcc0053a7d443669c5e0a8acf40343255dcf78b9"))
    evidence=json.loads(readpin(root,"qa/p4_production_kit/consolidated_engine_receipt_48518058176.json","a9219bf81bf9f4bfffaf46ed282f79281e846add"))
    recipe=readpin(root,"qa/p4_production_kit/engine_handoff.py","d0e2bd366ab0d51e832998a4b13c548dead15652")
    font=readpin(root,"backend/pdf_release_font_loader.py","6c1e91e03b5f13239c41c4c80206cda3f807ce1d")
    need(b'RELEASE_APPROVAL_STATUS = "NOT_GRANTED"' in font and b'"include_font_resources": False' in recipe and b'"--collect-all", "sklearn", "--collect-all", "scipy"' in recipe,"POLICY")
    rows=plan["rows"];prev={x["filename"]:x for x in evidence["publisher_receipts"]}
    need(len(rows)==len(prev)==42 and sum(x["bytes"] for x in rows)==80685861,"PLAN_COUNT")
    for x in rows:
        p=prev[x["filename"]];need(x["sha256"]==p["sha256"] and x["bytes"]==p["bytes"],"HISTORICAL_IDENTITY")
    # Regression: nested vendored metadata must not count as primary; duplicates still fail.
    fixture=[zipfile.ZipInfo(n) for n in ("setuptools-84.2.1.dist-info/METADATA","setuptools/_vendor/a-1.dist-info/METADATA")]
    need(len(primary_metadata(fixture))==1 and len(primary_metadata(fixture+[zipfile.ZipInfo("other-1.dist-info/METADATA")]))==2,"METADATA_FIXTURE")
    emit("METADATA_FIXTURE",{"nested_ignored":True,"top_level_duplicate_detected":True})
    remaining=["setuptools","starlette","threadpoolctl","typing-extensions","typing-inspection","tzdata","uvicorn","watchfiles","websockets"]
    rows=[x for x in rows if x["name"] in remaining]
    need([x["name"] for x in rows]==remaining and len(rows)==9,"REMAINING_SCOPE")
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(inspect,x,prev[x["filename"]]) for x in rows]
        result=[]
        for future in futures:
            row=future.result();result.append(row);emit("ROW",row)
    summary={"rows":len(result),"archive_bytes":sum(x["archive"]["bytes"] for x in result),"notice_matches":sum(len(x["notice_files"]) for x in result),"extra_notice_candidates":sum(len(x["additional_notice_candidates"]) for x in result),"legacy_license_present":sum(x["legacy_license"]["present"] for x in result if not x["license_expression"]),"legacy_expression_missing":sum(not x["license_expression"] for x in result),"font_assets":sum(sum(v["path"].lower().endswith((".ttf",".otf",".ttc",".pfb",".pfa",".afm",".woff",".woff2")) for v in x["asset_files"]) for x in result),"native_assets":sum(sum(v["path"].lower().endswith((".dll",".pyd",".exe",".lib",".so",".a")) for v in x["asset_files"]) for x in result),"rows_sha256":sha(json.dumps(result,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()),"pillow_prior_notice_map":len(evidence["wheel"]["notice_map"]),"font_release_policy":"NOT_GRANTED_LEGACY_ENGINE_ONLY","compiled":False,"redistribution_admitted":False}
    emit("SUMMARY",summary)
if __name__=="__main__":main()
