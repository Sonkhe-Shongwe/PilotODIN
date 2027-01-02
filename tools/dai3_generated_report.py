"""Focused generated DAI-3 application witnesses. No model or owner data."""
from pathlib import Path
import re
import pytest
from tests import test_p4_persistent_owned_http as owned
from tests.test_p4_persistent_owned_http import product, product_composition, report_ready_product, forbid_inference
from backend import storage, quality
from tools.pdf_test_inspection import inspect_pdf

def normalized(s):
    return " ".join(s.split())

def check_export(client, pid, eid, pairs=(), rows=(), notes=()):
    saved=client.post(f"/api/projects/{pid}/reports",json={"title":"DAI synthetic report","narrative":"","evidence_ids":[eid]})
    assert saved.status_code==201,saved.text
    report=saved.json()
    route=f"/api/reports/{report['id']}/export"
    html=client.get(route+"/html?revision=1")
    pdf=client.get(route+"/pdf?revision=1")
    assert html.status_code==pdf.status_code==200
    txt=normalized(" ".join(p.text for p in inspect_pdf(pdf.content,max_pages=12)))
    assert report["content_sha256"] in html.text and report["content_sha256"] in txt
    assert eid in html.text and eid in txt
    for label,value in pairs:
        assert report["evidence"][0]["result"]["summary"][label]==value
        assert f"<td>{label}</td><td>{value}</td>" in html.text
        assert re.search(r"(?<!\w)"+re.escape(label)+r"\s+"+re.escape(str(value))+r"(?![\w.])",txt),(label,value,txt)
    for row in rows:
        assert "<tr>"+"".join(f"<td>{v}</td>" for v in row)+"</tr>" in html.text
        assert re.search(r"(?<!\w)"+r"\s+".join(re.escape(str(v)) for v in row)+r"(?![\w.])",txt),row
    for note in notes:
        assert note in html.text and note in txt
    return report

def investigation(client, owner, monkeypatch, raw, objective, pid=None, steps=5):
    if pid is None:
        monkeypatch.setattr(owned,"RAW",raw)
        pid,inv=owned.create(client,objective)
    else:
        result=client.post(f"/api/projects/{pid}/investigations",json={"objective":objective})
        assert result.status_code==201,result.text
        inv=result.json()["id"]
    original=Path(storage.get_project(pid)["dataset_path"])
    before=original.read_bytes()
    rid=owned.start(client,inv,steps)
    owned.join(owner)
    run=owned.state(client,inv)
    assert run["id"]==rid and run["status"]==("ready_for_review" if steps==5 else "needs_review"),run
    artifacts=owned.artifacts(client,inv)
    byid={a["id"]:a for a in artifacts}
    ids=[s["evidence_id"] for s in run["steps"] if s["status"]=="completed"]
    assert set(byid)==set(ids)
    options=client.get(f"/api/projects/{pid}/report-evidence")
    assert options.status_code==200 and set(ids)<={a["id"] for a in options.json()}
    assert all(client.get(f"/api/projects/{pid}/report-evidence/{i}/preview").status_code==200 for i in ids)
    assert original.read_bytes()==before
    return pid, ids, byid

@pytest.mark.parametrize("objective,raw,version,expected,pairs,rows,notes",[
 ('Deterministic: Investigate whether missing "Premium" values are associated with "Outcome".',
  b'Premium,Outcome\n20,Yes\n,No\n40,Yes\n50,\n','verified-analysis.v1',
  {"groups":[{"group":"No","matching_rows":1,"missing_rows":1,"percent":100.0},{"group":"Yes","matching_rows":2,"missing_rows":0,"percent":0.0}],"blank_group":{"group":None,"matching_rows":1,"missing_rows":0,"percent":0.0}},
  [],[("Value: No",1,1,100.0),("Value: Yes",2,0,0.0),("(Blank grouping value)",1,0,0.0)],["Missingness alone cannot identify its cause."]),
 ('Deterministic: Investigate the median of "x" across "group" groups',
  b'x,group\n2,A\n4,A\n10,B\n,\n','verified-analysis.v1',
  {"groups":[{"group":"A","matching_rows":2,"usable_rows":2,"excluded_rows":0,"value":3.0},{"group":"B","matching_rows":1,"usable_rows":1,"excluded_rows":0,"value":10.0}],"blank_group":{"group":None,"matching_rows":1,"usable_rows":0,"excluded_rows":1,"value":None}},
  [],[("Value: A",0,2,3.0,2),("Value: B",0,1,10.0,1),("(Blank grouping value)",1,1,"Unavailable",0)],[]),
 ('Deterministic: Investigate the percentage of "Outcome" = "Yes" using both all and labelled rows.',
  b'Premium,Outcome\n20,Yes\n,No\n40,Yes\n50,\n','verified-analysis.v1',
  {"positives":2,"denominator":3,"percent":66.6667},[("Denominator count",3),("Matching positive rows",2),("Percentage (%)",66.6667)],[],[]),
 ('Deterministic: Investigate the numeric distribution of "x"',
  b'x,y\n1,2\n2,4\n3,6\n4,8\n100,10\n,12\n','verified-analysis.v2',
  {"matching_rows":6,"usable_rows":5,"excluded_rows":1,"min":1.0,"q1":2.0,"median":3.0,"q3":4.0,"max":100.0,"mean":22.0,"outliers_by_iqr":1},
  [("Median",3.0),("Mean",22.0),("First quartile",2.0),("Third quartile",4.0),("IQR outliers",1),("Excluded rows",1)],[],["IQR outliers are not necessarily errors"]),
 ('Deterministic: Investigate pearson correlation between "x" and "y"',
  b'x,y\n1,6\n2,4\n3,2\n4,\n','verified-analysis.v2',
  {"matching_rows":4,"usable_pairs":3,"excluded_rows":1,"r":-1.0},
  [("Correlation coefficient",-1.0),("Usable pairs",3),("Excluded rows",1)],[],["Correlation is not causation or prediction."]),
],ids=["missingness","median","rate","distribution","pearson"])
def test_all_objective_report_parity(report_ready_product,monkeypatch,objective,raw,version,expected,pairs,rows,notes):
    client,c,owner,_=report_ready_product
    pid,ids,byid=investigation(client,owner,monkeypatch,raw,objective)
    assert not c.status()["active"] and quality.current_version(pid)==0
    last=byid[ids[-1]]
    assert last["tool_version"]==version and last["result"]["facts"]==expected
    check_export(client,pid,ids[-1],pairs,rows,notes)
    if len(ids)==4:
        assert byid[ids[-2]]["result"]["facts"]=={"positives":2,"denominator":4,"percent":50.0}
        check_export(client,pid,ids[-2],[("Denominator count",4),("Percentage (%)",50.0)])

def test_partial_historical_and_frozen_report(report_ready_product,monkeypatch):
    client,c,owner,_=report_ready_product
    raw=b'x,y\n1,2\n2,4\n3,6\n4,\n'
    objective='Deterministic: Investigate pearson correlation between "x" and "y"'
    pid,ids,_=investigation(client,owner,monkeypatch,raw,objective,steps=1)
    old=check_export(client,pid,ids[0],[("Investigation coverage","Partial investigation"),("Completed steps",1),("Dataset rows",4)],notes=["the investigation is partial"])
    assert quality.restore(pid,0,0)["version"]==1
    assert client.get(f"/api/projects/{pid}/report-evidence/{ids[0]}/preview").json()["historical"] is True
    _,newids,_=investigation(client,owner,monkeypatch,raw,objective,pid=pid)
    mix=client.post(f"/api/projects/{pid}/reports",json={"title":"Intentional historical comparison","narrative":"","evidence_ids":[ids[0],newids[-1]]})
    assert mix.status_code==201,mix.text
    m=mix.json()
    assert m["dataset_versions"]==[0,1]
    html=client.get(f"/api/reports/{m['id']}/export/html?revision=1")
    pdf=client.get(f"/api/reports/{m['id']}/export/pdf?revision=1")
    assert html.status_code==pdf.status_code==200
    txt=normalized(" ".join(p.text for p in inspect_pdf(pdf.content,max_pages=12)))
    for label in ["Cross-version report","Partial investigation","Dataset v0","Dataset v1","Correlation coefficient"]:
        assert label in html.text and label in txt
    reread=client.get(f"/api/reports/{old['id']}?revision=1").json()
    assert reread["content_sha256"]==old["content_sha256"] and reread["evidence"]==old["evidence"]
    assert not c.status()["active"]
