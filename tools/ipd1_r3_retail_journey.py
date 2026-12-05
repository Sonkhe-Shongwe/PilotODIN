"""One generated retail journey through actual guarded owned application APIs.
No socket, browser, model, owner data, or production acceptance."""
from pathlib import Path
import hashlib
import json
import os
import re
from html.parser import HTMLParser

from tests import test_p4_persistent_owned_http as owned
from tests.test_p4_persistent_owned_http import (
    product, product_composition, report_ready_product, forbid_inference)
from backend import storage, quality
from tools.pdf_test_inspection import inspect_pdf

RAW=b"Region,Sales,Cost,Outcome\nGauteng,100,10,Yes\nGauteng,200,20,No\nMpumalanga,300,30,Yes\nMpumalanga,400,40,Yes\nLimpopo,10000,1000,\nLimpopo,,60,No\n"

def check(r, status):
    assert r.status_code==status,r.text[:800]
    return r.json()

def mgroup(name, rows, missing, percent):
    return dict(group=name,matching_rows=rows,missing_rows=missing,percent=percent)

def vgroup(name, rows, usable, excluded, value):
    return dict(group=name,matching_rows=rows,usable_rows=usable,excluded_rows=excluded,value=value)

OVERVIEW=dict(rows=6,columns=4,missing_cells=2,exact_duplicate_rows=0)
MISSING=dict(groups=[mgroup("No",2,1,50.0),mgroup("Yes",3,0,0.0)],blank_group=mgroup(None,1,0,0.0))
MEDIAN=dict(groups=[vgroup("Gauteng",2,2,0,150.0),vgroup("Limpopo",2,1,1,10000.0),vgroup("Mpumalanga",2,2,0,350.0)],blank_group=vgroup(None,0,0,0,None))
ALL=dict(positives=3,denominator=6,percent=50.0)
LABELLED=dict(positives=3,denominator=5,percent=60.0)
DIST=dict(matching_rows=6,usable_rows=5,excluded_rows=1,min=100.0,q1=200.0,median=300.0,q3=400.0,max=10000.0,mean=2200.0,outliers_by_iqr=1)
CORR=dict(matching_rows=6,usable_pairs=5,excluded_rows=1,r=1.0)
CASES=[
 ('Deterministic: Investigate whether missing "Sales" values are associated with "Outcome".',"verified-analysis.v1",[OVERVIEW,dict(missing_rows=1,cause=None),MISSING],[2]),
 ('Deterministic: Investigate the median of "Sales" across "Region" groups',"verified-analysis.v1",[OVERVIEW,dict(matching_rows=6,usable_rows=5,excluded_rows=1,value=300.0),MEDIAN],[2]),
 ('Deterministic: Investigate the percentage of "Outcome" = "Yes" using both all and labelled rows.',"verified-analysis.v1",[OVERVIEW,dict(missing_rows=1,cause=None),ALL,LABELLED],[2,3]),
 ('Deterministic: Investigate the numeric distribution of "Sales"',"verified-analysis.v2",[OVERVIEW,DIST],[1]),
 ('Deterministic: Investigate pearson correlation between "Sales" and "Cost"',"verified-analysis.v2",[OVERVIEW,CORR],[1]),
]
NARRATIVE=("Generated retail data only. The 10000 sale is an IQR outlier, not a proven error. "
           "Missing Sales and Outcome warrant source review. The observed correlation is descriptive, not causal or predictive.")

def sha(b):return hashlib.sha256(b).hexdigest()
def norm(s):return " ".join(s.split())


class Outcomes:
    def __init__(self, folder):
        self.folder=folder
        self.items=[]
        self.labels=set()
        folder.mkdir(mode=0o700)

    def eq(self,label,observed,expected):
        assert re.fullmatch(r"[A-Za-z0-9_]{1,96}",label) and label not in self.labels
        self.labels.add(label)
        ok=observed==expected
        self.items.append({"label":label,"status":"PASS" if ok else "FAIL",
                           "observed":repr(observed)[:1000],"expected":repr(expected)[:1000]})
        return ok

    def skip(self,label,reason):
        assert re.fullmatch(r"[A-Za-z0-9_]{1,96}",label) and label not in self.labels
        self.labels.add(label)
        self.items.append({"label":label,"status":"NOT_REACHED","observed":reason,"expected":"Executed comparison"})

    def save(self):
        raw=(json.dumps({"classification":"SYNTHETIC_PRIVATE_DIAGNOSTIC","checks":self.items},
                        ensure_ascii=True,sort_keys=True,indent=2)+"\n").encode()
        assert len(raw)<=2*1024**2
        with (self.folder/"checks.json").open("xb") as out:out.write(raw)

    def finish(self):
        bad=[x["label"] for x in self.items if x["status"]!="PASS"]
        assert self.items and not bad, "IPD3_CHECKS_FAILED "+",".join(bad[:40])


class EvidenceHTML(HTMLParser):
    """Strictly scope parsed table cells and text to each evidence section."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections=[]
        self.current=None
        self.row=None
        self.cell=None
        self.depth=0

    def handle_starttag(self,tag,attrs):
        if tag=="section":
            if self.current is not None:
                self.depth+=1
            elif dict(attrs).get("class")=="evidence":
                self.current={"text":[],"rows":[]}
                self.depth=1
        elif self.current is not None:
            if tag=="tr":
                assert self.row is None
                self.row=[]
            elif tag in ("td","th"):
                assert self.row is not None and self.cell is None
                self.cell=[]

    def handle_data(self,data):
        if self.current is not None:
            self.current["text"].append(data)
            if self.cell is not None:self.cell.append(data)

    def handle_endtag(self,tag):
        if self.current is None:return
        if tag in ("td","th"):
            assert self.cell is not None and self.row is not None
            self.row.append(norm("".join(self.cell)))
            self.cell=None
        elif tag=="tr":
            assert self.row is not None and self.cell is None
            self.current["rows"].append(self.row)
            self.row=None
        elif tag=="section":
            self.depth-=1
            if self.depth==0:
                assert self.row is None and self.cell is None
                self.current["text"]=norm(" ".join(self.current["text"]))
                self.sections.append(self.current)
                self.current=None


def literal(value):
    return r"\s+".join(re.escape(x) for x in str(value).split())


def label_pattern(label):
    return r"(?<!\S)"+literal(label)+r"(?!\S)"


def digest_class(value,expected):
    # Only the content of ONE labelled field can be normalised.
    if value is None or not value.strip():return "ABSENT"
    value=value.strip()
    if not re.fullmatch(r"[0-9a-f]{64}",expected):return "INVALID_EXPECTATION"
    compact=re.sub(r"\s+","",value)
    if not re.fullmatch(r"[0-9a-f]{64}",compact) or compact!=expected:return "MISMATCH"
    return "CONTIGUOUS" if value==expected else "WRAPPED"


def field_values(section, labels):
    """Use actual label boundaries, not globally collapsed whitespace or guessed digests."""
    matches={}
    for label in labels:
        hits=list(re.finditer(label_pattern(label),section))
        if len(hits)==1:matches[label]=hits[0]
    errors=[k for k in labels if k not in matches]
    if sorted(matches,key=lambda k:matches[k].start())!=[k for k in labels if k in matches]:
        return {},errors+["ORDER"]
    fields={}
    for i,label in enumerate(labels):
        if label not in matches:continue
        if i+1<len(labels) and labels[i+1] not in matches:continue
        end=matches[labels[i+1]].start() if i+1<len(labels) else len(section)
        fields[label]=section[matches[label].end():end].strip()
    if labels[0] in matches and section[:matches[labels[0]].start()].strip():
        errors.append("UNEXPECTED_PREFIX")
    return fields, errors


def pdf_body(pages):
    # Remove only the exact generated footer and its own page marker per page.
    # Repeated table headers are handled later inside their respective section.
    bodies=[]
    footer=r"PilotODIN\s+·\s+Verified,\s+version-linked\s+analytical\s+evidence"
    for i,page in enumerate(pages,1):
        s=norm(page.text)
        hits=list(re.finditer(footer+r"\s+Page\s+"+str(i)+r"(?!\d)",s))
        if len(hits)==1:
            h=hits[0]
            s=(s[:h.start()]+" "+s[h.end():]).strip()
        bodies.append(s)
    return norm(" ".join(bodies))


def pdf_sections(txt,report):
    # The actual header carries the exhibit ID, dataset version and tool.
    # Do not infer sections merely from expected ordering of metric values.
    pattern=r"(?<!\S)Evidence\s+([A-Za-z0-9-]+)\s+·\s+Dataset\s+v(\d+)\s+·\s+Tool\s+(\S+)"
    hits=list(re.finditer(pattern,txt))
    ids=[x.group(1) for x in hits]
    sections={}
    for i,h in enumerate(hits):
        end=hits[i+1].start() if i+1<len(hits) else len(txt)
        block=txt[h.end():end]
        # Parameters are the final paragraph of each exhibit. Following
        # heading belongs to next exhibit, not this one's metrics.
        sections[h.group(1)]={"version":int(h.group(2)),"tool":h.group(3),"text":block}
    return ids,sections


def expected_tables(art):
    # Use the already independently checked frozen evidence, not another renderer.
    summary=art["result"]["summary"]
    facts=[[k,str(summary[k])] for k in sorted(summary)]
    rows=art["result"]["data"]
    if not rows:return facts,[],[]
    columns=["Group"]+sorted(k for k in rows[0] if k!="Group")
    return facts,columns,[[str(row[k]) for k in columns] for row in rows]


def audit_html(out,tag,raw,report):
    parser=EvidenceHTML()
    try:
        parser.feed(raw)
        parser.close()
    except (AssertionError,ValueError) as exc:
        out.eq(tag+"_parse",type(exc).__name__,"COMPLETE")
        return
    out.eq(tag+"_parse",parser.current is None,True)
    out.eq(tag+"_section_count",len(parser.sections),len(report["evidence"]))
    for index,art in enumerate(report["evidence"],1):
        prefix=tag+"_e"+str(index)
        if index>len(parser.sections):
            out.skip(prefix+"_content","Missing evidence section")
            continue
        section=parser.sections[index-1]
        facts,columns,rows=expected_tables(art)
        out.eq(prefix+"_id",len(re.findall(r"(?<!\S)Evidence ID\s+"+re.escape(art["id"])+r"(?!\S)",section["text"])),1)
        out.eq(prefix+"_version",bool(re.search(r"(?<!\S)Dataset v0\s+·\s+Tool\s+"+re.escape(art["tool_version"])+r"(?!\S)",section["text"])),True)
        out.eq(prefix+"_note",art["result"]["note"] in section["text"],True)
        found=[r[1] for r in section["rows"] if len(r)==2 and r[0]=="Receipt SHA-256"]
        out.eq(prefix+"_digest",found,[art["source_receipt_sha256"]])
        expected=[["Measure","Verified value"],*facts]+([columns,*rows] if rows else [])
        out.eq(prefix+"_tables",section["rows"],expected)


def audit_pdf(out,tag,pages,report):
    txt=pdf_body(pages)
    ids,sections=pdf_sections(txt,report)
    out.eq(tag+"_exhibit_order",ids,[a["id"] for a in report["evidence"]])
    for index,art in enumerate(report["evidence"],1):
        prefix=tag+"_e"+str(index)
        if ids.count(art["id"])!=1:
            out.skip(prefix+"_content","Missing or duplicate exhibit header")
            continue
        entry=sections[art["id"]]
        block=entry["text"]
        out.eq(prefix+"_version",entry["version"],art["dataset_version"])
        out.eq(prefix+"_tool",entry["tool"],art["tool_version"])
        out.eq(prefix+"_note",art["result"]["note"] in block,True)
        facts,columns,rows=expected_tables(art)
        # Require one first header; remove only exact repeated table headers
        # inside the summary area before locating field boundaries.
        start=re.search(label_pattern("Measure Verified value"),block)
        stop=re.search(label_pattern("Verified observations" if rows else "Interpretation note:"),block)
        if start is None or stop is None or start.end()>=stop.start():
            out.skip(prefix+"_facts","Unresolved summary table boundaries")
            out.skip(prefix+"_digest","Unresolved summary table boundaries")
        else:
            summary=re.sub(label_pattern("Measure Verified value")," ",block[start.end():stop.start()]).strip()
            fields,missing=field_values(summary,[k for k,v in facts])
            out.eq(prefix+"_fact_boundaries",missing,[])
            if "Receipt SHA-256" not in fields:
                out.skip(prefix+"_digest","Unresolved labelled receipt field")
            else:
                observed=fields["Receipt SHA-256"]
                classification=digest_class(observed,art["source_receipt_sha256"])
                out.eq(prefix+"_digest",classification in ("CONTIGUOUS","WRAPPED"),True)
                out.items[-1]["observed"]=classification
                out.items[-1]["expected"]="CONTIGUOUS or WRAPPED exact digest"
                out.items[-1]["detail"]=repr(observed)[:300]
            for n,(label,value) in enumerate(facts,1):
                if label=="Receipt SHA-256":continue
                if label not in fields:out.skip(prefix+"_fact"+str(n),"Unresolved labelled field")
                else:out.eq(prefix+"_fact"+str(n),norm(fields[label]),value)
        if rows:
            begin=re.search(label_pattern("Verified observations"),block)
            end=re.search(label_pattern("Interpretation note:"),block)
            if begin is None or end is None or begin.end()>=end.start():
                out.skip(prefix+"_rows","Unresolved grouped table boundaries")
            else:
                table=block[begin.end():end.start()].strip()
                header=" ".join(columns)
                h=re.match(literal(header)+r"(?!\S)",table)
                if h is None:
                    out.eq(prefix+"_columns",table[:300],header)
                    out.skip(prefix+"_rows","Missing or mismatched grouped table header")
                else:
                    out.eq(prefix+"_columns",header,header)
                    body=re.sub(label_pattern(header)," ",table[h.end():]).strip()
                    out.eq(prefix+"_rows",norm(body),norm(" ".join(" ".join(r) for r in rows)))
    return txt


def parser_preflight():
    # Pure synthetic controls run once inside the authorised test before product calls.
    good="0123456789abcdef"*4
    assert digest_class(good,good)=="CONTIGUOUS"
    assert digest_class(good[:32]+"\n"+good[32:],good)=="WRAPPED"
    assert digest_class(good[:-1]+"0",good)=="MISMATCH"
    assert digest_class(good+good,good)=="MISMATCH"
    assert digest_class(good[:32]+" unrelated "+good[32:],good)=="MISMATCH"
    assert digest_class("",good)=="ABSENT"
    fields,errors=field_values("A 12 Receipt SHA-256 "+good[:32]+" "+good[32:]+" Run ID id",["A","Receipt SHA-256","Run ID"])
    assert not errors and fields["A"]=="12" and digest_class(fields["Receipt SHA-256"],good)=="WRAPPED"
    bad,errors=field_values("A 12 A 13 Run ID id",["A","Run ID"])
    assert "A" in errors and "A" not in bad and bad["Run ID"]=="id"
    h=EvidenceHTML()
    h.feed('<section class="evidence"><p>Evidence ID a</p><table><tr><td>Receipt SHA-256</td><td>'+good+'</td></tr></table></section><section class="evidence"><p>Evidence ID b</p></section>')
    assert len(h.sections)==2 and h.sections[0]["rows"]==[["Receipt SHA-256",good]] and h.sections[1]["rows"]==[]


def export(client,report,out):
    tag="rev"+str(report["revision"])
    route=f"/api/reports/{report['id']}/export"
    html=client.get(route+"/html?revision="+str(report["revision"]))
    pdf=client.get(route+"/pdf?revision="+str(report["revision"]))
    assert html.status_code==pdf.status_code==200
    assert html.headers["cache-control"]==pdf.headers["cache-control"]=="no-store"
    assert len(html.content)<=2*1024**2 and len(pdf.content)<=2*1024**2
    # These are private, unverified diagnostic artifacts until all checks pass.
    for suffix,raw in (("html",html.content),("pdf",pdf.content)):
        with (out.folder/(tag+"."+suffix)).open("xb") as file:file.write(raw)
    pages=inspect_pdf(pdf.content,max_pages=24)
    txt=pdf_body(pages)
    for n,v in enumerate((report["id"],report["title"],report["content_sha256"],
               "Correlation is not causation or prediction.","Missingness alone cannot identify its cause.",
               "IQR outliers are not necessarily errors"),1):
        out.eq(tag+"_html_document"+str(n),v in html.text,True)
        out.eq(tag+"_pdf_document"+str(n),v in txt,True)
    audit_html(out,tag+"_html",html.text,report)
    audit_pdf(out,tag+"_pdf",pages,report)
    return html.content,pdf.content,len(pages)

def test_integrated_retail_journey(report_ready_product,monkeypatch):
    parser_preflight()
    client,c,owner,calls=report_ready_product
    created=check(client.post("/api/projects",files={"file":("synthetic-retail.csv",RAW,"text/csv")}),201)
    pid=created["id"]
    original=Path(storage.get_project(pid)["dataset_path"])
    source=original.read_bytes()
    assert source==RAW and quality.current_version(pid)==0
    q=check(client.get(f"/api/projects/{pid}/quality"),200)
    assert (q["version"],q["rows"],q["columns"])==(0,6,4) and q["summary"]["applied_actions"]==0
    issues={(x["kind"],x["column"]):x["affected_rows"] for x in q["issues"]}
    assert issues[("missing","Sales")]==issues[("missing","Outcome")]==1
    # Quality requires at least 20 finite and 6 distinct values; five Sales values are insufficient.
    assert ("outliers","Sales") not in issues
    ids=[]; history=[]; expected_by_id={}
    for objective,version,expected,selection in CASES:
        inv=check(client.post(f"/api/projects/{pid}/investigations",json={"objective":objective}),201)["id"]
        runid=owned.start(client,inv)
        owned.join(owner)
        run=owned.state(client,inv)
        assert run["id"]==runid and run["status"]=="ready_for_review" and len(run["steps"])==len(expected)
        evidence=owned.artifacts(client,inv)
        lookup={e["id"]:e for e in evidence}
        assert len(lookup)==len(expected)
        ordered=[]
        for step,facts in zip(run["steps"],expected):
            assert step["status"]=="completed"
            e=lookup[step["evidence_id"]]
            assert e["operation"]=="verified_analysis" and e["tool_version"]==version
            assert e["result"]["scope"]=={"project_id":pid,"version":0}
            assert e["result"]["facts"]==facts,(objective,facts,e["result"]["facts"])
            ordered.append(e)
        for idx in selection:
            e=ordered[idx]; ids.append(e["id"]);expected_by_id[e["id"]]=(expected[idx],e["result"]["evidence_id"])
        history.append((inv,runid,evidence))
        assert not c.status()["active"] and not calls
    assert len(ids)==6 and len(set(ids))==6 and sum(len(x[2]) for x in history)==14
    options=check(client.get(f"/api/projects/{pid}/report-evidence"),200)
    assert set(ids)<={x["id"] for x in options}
    for ident in ids:
        p=check(client.get(f"/api/projects/{pid}/report-evidence/{ident}/preview"),200)
        assert p["id"]==ident and p["dataset_version"]==0 and not p["historical"]
    title="Synthetic retail performance and data quality"
    body={"title":title,"narrative":NARRATIVE,"evidence_ids":ids}
    first=check(client.post(f"/api/projects/{pid}/reports",json=body),201)
    assert first["revision"]==1 and first["dataset_versions"]==[0]
    assert [a["id"] for a in first["evidence"]]==ids

    # Independently bind each projected exhibit to the intended receipt, not
    # merely to values found somewhere in the combined report.
    summaries=[
      {"Analytical operation":"grouped_missingness","Saved groups":2,"Blank group included":"Yes"},
      {"Analytical operation":"median","Saved groups":3,"Blank group included":"Yes"},
      {"Analytical operation":"rate","Denominator choice":"all_rows","Matching positive rows":3,"Denominator count":6,"Percentage (%)":50.0},
      {"Analytical operation":"rate","Denominator choice":"labelled","Matching positive rows":3,"Denominator count":5,"Percentage (%)":60.0},
      {"Analytical operation":"numeric_distribution","Median":300.0,"Mean":2200.0,"First quartile":200.0,"Third quartile":400.0,"Usable rows":5,"Excluded rows":1,"IQR outliers":1},
      {"Analytical operation":"pairwise_correlation","Method":"pearson","Correlation coefficient":1.0,"Usable pairs":5,"Excluded rows":1},
    ]
    for art,expected_summary in zip(first["evidence"],summaries):
        facts,receipt_hash=expected_by_id[art["id"]]
        assert art["source_receipt_sha256"]==receipt_hash
        summary=art["result"]["summary"]
        assert summary["Investigation coverage"]=="Complete plan"
        assert all(summary[k]==v for k,v in expected_summary.items())
        if "groups" in facts:
            labels={"matching_rows":"Matching rows","missing_rows":"Missing rows","percent":"Percentage (%)","usable_rows":"Usable rows","excluded_rows":"Excluded rows","value":"Result"}
            expected_rows=[{"Group":("Value: "+g["group"]) if g["group"] is not None else "(Blank grouping value)",**{labels[k]:("Unavailable" if v is None else v) for k,v in g.items() if k!="group"}} for g in [*facts["groups"],facts["blank_group"]]]
            assert art["result"]["data"]==expected_rows
        else:
            assert art["result"]["data"]==[]
    out=Outcomes(Path(os.environ["PILOTODIN_HOME"]).parent/"unverified-exports")
    try:
        h1,p1,n1=export(client,first,out)
        second=check(client.post(f"/api/reports/{first['id']}/revisions",json={**body,"title":title+" reviewed"}),201)
        # Saved snapshot identity is a hard prerequisite for comparing rev2.
        assert second["revision"]==2 and second["content_sha256"]!=first["content_sha256"] and second["evidence"]==first["evidence"]
        h2,p2,n2=export(client,second,out)
        old=check(client.get(f"/api/reports/{first['id']}?revision=1"),200)
        latest=check(client.get(f"/api/reports/{first['id']}"),200)
        out.eq("persist_original_digest",old["content_sha256"],first["content_sha256"])
        out.eq("persist_original_evidence",old["evidence"],first["evidence"])
        out.eq("persist_original_title",old["title"],title)
        out.eq("persist_original_version",old["dataset_versions"],[0])
        out.eq("persist_latest_digest",latest["content_sha256"],second["content_sha256"])
        out.eq("persist_latest_revisions",latest["revisions"],[1,2])
        out.eq("persist_latest_evidence",latest["evidence"],first["evidence"])
        out.eq("persist_latest_title",latest["title"],title+" reviewed")
        out.eq("persist_latest_version",latest["dataset_versions"],[0])
        listing=check(client.get(f"/api/projects/{pid}/investigations"),200)
        out.eq("persist_investigations",sorted(x["id"] for x in listing),sorted(x[0] for x in history))
        for n,(inv,runid,evidence) in enumerate(history,1):
            out.eq("persist_run"+str(n),owned.state(client,inv)["id"],runid)
            out.eq("persist_artifacts"+str(n),owned.artifacts(client,inv),evidence)
        out.eq("persist_source_bytes",source==original.read_bytes(),True)
        out.eq("persist_source_version",quality.current_version(pid),0)
        out.eq("persist_resource_idle",not c.status()["active"],True)
        out.eq("persist_no_inference",not calls,True)
    finally:
        out.save()
    out.finish()
    # Deliver only the generated report bytes, not the fixture DB, private logs or raw owner paths.
    dest=Path(os.environ["PILOTODIN_HOME"]).parent/"deliverables"
    dest.mkdir(mode=0o700)
    output={"synthetic-retail.csv":RAW,"retail-report-rev1.html":h1,"retail-report-rev1.pdf":p1,"retail-report-rev2.html":h2,"retail-report-rev2.pdf":p2}
    manifest={"classification":"SYNTHETIC_GUARDED_API_DEMONSTRATION","source_sha":"2ffb55d74973ba49357744a3fab4c84053622deb","report_id":first["id"],"revision_digests":[first["content_sha256"],second["content_sha256"]],"page_counts":[n1,n2],"investigations":5,"verified_steps":14,"selected_exhibits":6,"files":{k:{"bytes":len(v),"sha256":sha(v)} for k,v in output.items()}}
    output["manifest.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    for name,raw in output.items():
        with (dest/name).open("xb") as out:out.write(raw)
