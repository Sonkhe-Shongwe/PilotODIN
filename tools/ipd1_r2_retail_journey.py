"""One generated retail journey through actual guarded owned application APIs.
No socket, browser, model, owner data, or production acceptance."""
from pathlib import Path
import hashlib
import json
import os
import re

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

def pair(html,txt,label,value):
    assert f"<td>{label}</td><td>{value}</td>" in html,(label,value)
    assert re.search(r"(?<!\w)"+re.escape(label)+r"\s+"+re.escape(str(value))+r"(?![\w.])",txt),(label,value)

def row(html,txt,values):
    assert "<tr>"+"".join(f"<td>{v}</td>" for v in values)+"</tr>" in html,values
    assert re.search(r"(?<!\w)"+r"\s+".join(re.escape(str(v)) for v in values)+r"(?![\w.])",txt),values

def export(client,report):
    route=f"/api/reports/{report['id']}/export"
    html=client.get(route+"/html?revision="+str(report["revision"]))
    pdf=client.get(route+"/pdf?revision="+str(report["revision"]))
    assert html.status_code==pdf.status_code==200
    assert html.headers["cache-control"]==pdf.headers["cache-control"]=="no-store"
    assert len(html.content)<=2*1024**2 and len(pdf.content)<=2*1024**2
    pages=inspect_pdf(pdf.content,max_pages=24)
    txt=norm(" ".join(p.text for p in pages))
    for v in (report["id"],report["title"],report["content_sha256"],"Correlation is not causation or prediction.","Missingness alone cannot identify its cause.","IQR outliers are not necessarily errors"):
        assert v in html.text and v in txt,v
    for art in report["evidence"]:
        assert art["id"] in html.text and art["id"] in txt
        assert art["source_receipt_sha256"] in html.text and art["source_receipt_sha256"] in txt
        assert art["dataset_version"]==0
    for label,value in [("Denominator count",6),("Denominator count",5),("Percentage (%)",50.0),("Percentage (%)",60.0),("Median",300.0),("Mean",2200.0),("First quartile",200.0),("Third quartile",400.0),("IQR outliers",1),("Correlation coefficient",1.0),("Usable pairs",5),("Excluded rows",1)]:
        pair(html.text,txt,label,value)
    for values in [("Value: No",2,1,50.0),("Value: Yes",3,0,0.0),("(Blank grouping value)",1,0,0.0),("Value: Gauteng",0,2,150.0,2),("Value: Limpopo",1,2,10000.0,1),("Value: Mpumalanga",0,2,350.0,2)]:
        row(html.text,txt,values)
    return html.content,pdf.content,len(pages)

def test_integrated_retail_journey(report_ready_product,monkeypatch):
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
    h1,p1,n1=export(client,first)
    second=check(client.post(f"/api/reports/{first['id']}/revisions",json={**body,"title":title+" reviewed"}),201)
    assert second["revision"]==2 and second["content_sha256"]!=first["content_sha256"] and second["evidence"]==first["evidence"]
    h2,p2,n2=export(client,second)
    old=check(client.get(f"/api/reports/{first['id']}?revision=1"),200)
    latest=check(client.get(f"/api/reports/{first['id']}"),200)
    assert old["content_sha256"]==first["content_sha256"] and old["evidence"]==first["evidence"]
    assert latest["content_sha256"]==second["content_sha256"] and latest["revisions"]==[1,2]
    listing=check(client.get(f"/api/projects/{pid}/investigations"),200)
    assert {x["id"] for x in listing}=={x[0] for x in history}
    for inv,runid,evidence in history:
        assert owned.state(client,inv)["id"]==runid and owned.artifacts(client,inv)==evidence
    assert source==original.read_bytes() and quality.current_version(pid)==0 and not c.status()["active"] and not calls
    # Deliver only the generated report bytes, not the fixture DB, private logs or raw owner paths.
    dest=Path(os.environ["PILOTODIN_HOME"]).parent/"deliverables"
    dest.mkdir(mode=0o700)
    output={"synthetic-retail.csv":RAW,"retail-report-rev1.html":h1,"retail-report-rev1.pdf":p1,"retail-report-rev2.html":h2,"retail-report-rev2.pdf":p2}
    manifest={"classification":"SYNTHETIC_GUARDED_API_DEMONSTRATION","source_sha":"2ffb55d74973ba49357744a3fab4c84053622deb","report_id":first["id"],"revision_digests":[first["content_sha256"],second["content_sha256"]],"page_counts":[n1,n2],"investigations":5,"verified_steps":14,"selected_exhibits":6,"files":{k:{"bytes":len(v),"sha256":sha(v)} for k,v in output.items()}}
    output["manifest.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    for name,raw in output.items():
        with (dest/name).open("xb") as out:out.write(raw)
