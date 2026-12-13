"""Scoped same-job PDF source witness. Not an installer, freeze, or release entrypoint."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile
from email.parser import BytesParser


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def line(row):
    return f"{row.get('lock_name',row['name'])}=={row['version']} --hash=sha256:{row['sha256']}"


def prepare(request, source, plan, archives, get):
    """Verify exact source-test subset and reviewed 5.1.3 projection before native build."""
    rows=request["wheels"]
    need(len(rows)==46 and len({r["name"] for r in rows})==46,"PDF_SOURCE_TEST_COUNT")
    source_lock=(source/"backend/locks/windows-x64-cp311-source-test.txt").read_text(encoding="utf-8").splitlines()
    need(all(line(row) in source_lock for row in rows),"PDF_SOURCE_TEST_LOCK")
    need("reportlab==5.1.2" in (source/"backend/requirements.txt").read_text(encoding="utf-8").splitlines(),"PDF_DECLARED_ROOT_DRIFT")
    need(not {"pillow","reportlab","pypdfium2"} & {r["name"] for r in rows},"PDF_SOURCE_TEST_DUPLICATE")
    reportlab,=[r for r in plan["rows"] if r["name"]=="reportlab"]
    need(reportlab["version"]=="5.1.3" and reportlab["sha256"]=="1e2f6879aa1c62c329620f2658204a2bf48dd4203d03d2b221b43aa466deb372","PDF_REPORTLAB_PROJECTION")
    pdfplan=json.loads((source/"qa/c5_managed_dev/pdfium_use_candidate_20261127.json").read_text(encoding="utf-8"))
    profile,=[p for p in pdfplan["profiles"] if p["id"]=="windows-x64-cp311-source-test"]
    pdfium,=[r for r in profile["wheels"] if r["name"]=="pypdfium2"]
    need(pdfium["version"]=="5.15.2" and line(pdfium) in source_lock,"PDFIUM_LOCK")
    evidence=json.loads((source/"docs/C5_PDFIUM_TWO_WHEEL_RECEIPTS_45840503532.json").read_text(encoding="utf-8"))
    native_receipt,=[r for r in evidence["wheels"] if r["filename"]==pdfium["filename"]]
    all_rows=rows+[reportlab,pdfium]
    need(len({r["filename"] for r in all_rows})==48,"PDF_ARCHIVE_COUNT")
    for row in all_rows:
        path=archives/row["filename"]
        if not path.exists():
            get(row["url"],path,row["bytes"],row["sha256"])
        need(path.is_file() and not path.is_symlink() and path.stat().st_size==row["bytes"],"PDF_ARCHIVE_SIZE")
        raw=path.read_bytes()
        need(digest(raw)==row["sha256"],"PDF_ARCHIVE_DIGEST")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist()
            need(len(names)==len(set(n.casefold() for n in names)) and sum(i.file_size for i in z.infolist())<=512*1024**2,"PDF_ARCHIVE_BOUNDS")
            need(all(not n.startswith(("/","\\")) and "\\" not in n and ".." not in PurePosixPath(n).parts for n in names),"PDF_ARCHIVE_PATH")
            meta,=[n for n in names if n.endswith(".dist-info/METADATA")]
            fields=BytesParser().parsebytes(z.read(meta))
            need(fields.get("Name","").lower().replace("_","-")==row["name"] and fields.get("Version")==row["version"],"PDF_ARCHIVE_METADATA")
            if row.get("metadata_sha256"):
                need(digest(z.read(meta))==row["metadata_sha256"],"PDF_ARCHIVE_METADATA_DIGEST")
            need(any(re.search(r"(?i)(license|licence|copying|notice)",n) for n in names),"PDF_NOTICE")
            if row["name"]=="pypdfium2":
                member,=pdfium["native"]
                need(member in native_receipt["native_candidates"],"PDFIUM_PRIOR_NATIVE")
                body=z.read(member["path"])
                need(len(body)==member["bytes"] and digest(body)==member["sha256"],"PDFIUM_NATIVE_MEMBER")
                for notice in native_receipt["notice_comparison"]:
                    data=z.read(notice["path"])
                    gitsha=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
                    need(gitsha==notice["observed_git_blob"],"PDFIUM_NOTICE_IDENTITY")
    print("PDP_PDF_INPUT_PROJECTION_PASS 48",flush=True)
    return all_rows


def finish(source,work,archives,wheel,pillow,rows,bootstrap,run):
    """Install only the inspected current-job body and exact reviewed source-test inputs."""
    need(wheel.name==pillow["filename"] and wheel.stat().st_size==pillow["bytes"] and digest(wheel.read_bytes())==pillow["sha256"],"PDF_PILLOW_AT_USE")
    test=work/"pdf-source-test"
    test.mkdir()
    lock=test/"source-projected.txt"
    lock.write_text("\n".join(line(r) for r in rows)+"\npillow==13.1.0.dev0 --hash=sha256:"+pillow["sha256"]+"\n",encoding="ascii")
    run([bootstrap,"-I","-B","-m","venv",test/"venv"],seconds=150)
    py=test/"venv/Scripts/python.exe"
    prefix=[py,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","--no-input"]
    run(prefix+["install","--no-index","--no-deps","--only-binary=:all:","--require-hashes","--no-cache-dir","--find-links",archives,"--find-links",wheel.parent,"-r",lock],seconds=300)
    check=run(prefix+["check"],seconds=60)
    need("No broken requirements found." in check,"PDF_DEPENDENCY_CLOSURE")
    print("PDP_PDF_DEPENDENCY_CLOSURE_PASS 49",flush=True)
    out=run([py,"-I","-B",Path(__file__).resolve(),"journey",source,test],seconds=120)
    result=json.loads(out.splitlines()[-1])
    need(result.get("status")=="PDP_ACTUAL_SAVED_REPORT_PDF_PASS","PDF_ACTUAL_JOURNEY")
    print(json.dumps(result,sort_keys=True),flush=True)
    return result


def journey(source,root):
    from importlib.metadata import version
    need(version("reportlab")=="5.1.3" and version("pillow")=="13.1.0.dev0" and version("pypdfium2")=="5.15.2","PDF_RUNTIME_VERSIONS")
    sys.path.insert(0,str(source))
    from backend.workspace_boundary import hold_process_workspace,configure_process_scratch
    home=hold_process_workspace(str(root/"report-workspace"))
    os.environ["PILOTODIN_HOME"]=str(home)
    configure_process_scratch(home)
    from backend import main,storage,quality
    from tests.fixture_http import fixture_client
    from tools.pdf_test_inspection import inspect_pdf
    raw=("OrderID,Region,Revenue,Optional\n"+"".join(f'{i:04d},{"North" if i<=12 else "north"},{20+i},{"" if i in (2,5,9) else "yes"}\n' for i in range(1,25))).encode()
    external=root/"synthetic-source.csv"
    with external.open("xb") as out:out.write(raw)
    def stamp(p):
        s=p.stat()
        return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,digest(p.read_bytes())
    before=stamp(external)
    need(before[1]!=0,"ORIGINAL_IDENTITY")
    with fixture_client(main.app) as client:
        response=client.post("/api/projects",files={"file":("synthetic.csv",external.read_bytes(),"text/csv")})
        need(response.status_code==201,"PDF_IMPORT")
        pid=response.json()["id"]
        managed=Path(storage.get_project(pid)["dataset_path"])
        original=stamp(managed)
        need(original[1]!=0 and not os.path.samefile(managed,external) and managed.read_bytes()==raw,"MANAGED_ORIGINAL")
        audit=client.post(f"/api/projects/{pid}/report-quality",json={"expected_version":0})
        need(audit.status_code==201,"PDF_QUALITY_CAPTURE")
        title="Basic verified quality report"
        response=client.post(f"/api/projects/{pid}/reports",json={"title":title,"narrative":"Human review of verified aggregate evidence.","evidence_ids":[audit.json()["id"]]})
        need(response.status_code==201,"PDF_REPORT_SAVE")
        saved=response.json()
        path=f"/api/reports/{saved['id']}"
        revision=saved["revision"]
        before_response=client.get(path)
        need(before_response.status_code==200,"PDF_REPORT_LOAD")
        before_report=before_response.json()
        pdf=client.get(path+"/export/pdf",params={"revision":revision})
        html=client.get(path+"/export/html",params={"revision":revision})
        need(pdf.status_code==200 and pdf.headers["content-type"].startswith("application/pdf") and pdf.content.startswith(b"%PDF-") and pdf.content.rstrip().endswith(b"%%EOF"),"PDF_EXPORT")
        need(html.status_code==200 and title in html.text and "24" in html.text,"HTML_EXPORT")
        pages=inspect_pdf(pdf.content,max_pages=10)
        extracted=" ".join(" ".join(p.text.split()) for p in pages)
        hash_value=before_report["content_sha256"]
        need(title in extracted and "24" in extracted and hash_value in extracted.replace(" ",""),"PDF_EXTRACTED_EVIDENCE")
        need(hash_value in html.text,"HTML_REVISION_HASH")
        after=client.get(path)
        need(after.status_code==200 and after.json()==before_report and quality.current_version(pid)==0,"REPORT_OR_WORKING_VERSION_CHANGED")
        need(stamp(external)==before and stamp(managed)==original,"ORIGINAL_CHANGED")
        need(client.get("/api/health").status_code==200,"PDF_HEALTH")
    return {"status":"PDP_ACTUAL_SAVED_REPORT_PDF_PASS","pdf_bytes":len(pdf.content),"pdf_sha256":digest(pdf.content),"pages":len(pages),"html_bytes":len(html.content),"rows":24,"revision":revision,"immutable_report":True,"independent_original_endpoints":True,"versions":{"reportlab":version("reportlab"),"pillow":version("pillow"),"pypdfium2":version("pypdfium2")},"network":"IN_PROCESS_NO_SOCKET","source_lock_projection":True,"formal_credit":0}


if __name__=="__main__":
    need(len(sys.argv)==4 and sys.argv[1]=="journey" and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and os.name=="nt","PDF_JOURNEY_SCOPE")
    print(json.dumps(journey(Path(sys.argv[2]),Path(sys.argv[3])),sort_keys=True),flush=True)
