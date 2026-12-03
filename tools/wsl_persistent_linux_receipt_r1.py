"""Held fixed-schema WSL synthetic validation receipt; no live target or CLI.
The original recovery publication state machine is reused via a pinned loader.
"""
import json
import re
import sqlite3
from pathlib import Path
OP = "P4-WSL-V21-LINUX-VALIDATION-20261203-R1"
SOURCE = "c3878a1de50d985345991e05ff0c4bd289506de1"
TREE = "65e529e6cb63b18afd31593574a170c7c9ce339c"
HARNESS = "da35086aedade7c6d8be7c1872ebe9c84613c773"
HARNESS_TREE = "82a3c4ab332c9c20bec31faefdb5326af0582933"
BINDING = "59cca2148167d6a9b5f2cb1e20a574252d2ef8c5"
WHEEL = "5f0484984582b1f52388b4fde2326aa7c9a79a129b0da7ef260a68471c471567"
MARK = "<!-- pilotodin-wsl-v21-persistent-linux-20261203-r1:1 -->"
ISSUE_MARK = "<!-- PILOTODIN-WSL-V21-LINUX-RECEIPTS -->"
REPO = "Sonkhe-Shongwe/PilotODIN"
OWNER_ID = 141870024
GROUPS = [6,9,21,5,8,4]
TARGET = None  # No live publication target or authority.
HELD = True

def need(ok, code):
    if not ok:
        raise ValueError(code)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)

def receipt_body(r, expected_worker=None):
    keys = {"schema","operation","attempt","source","tree","harness","harness_tree","binding","worker","wheel_sha256","status","admission","groups","backend","receipt_sha256","scope","promotion","acceptance_credit"}
    need(type(r) is dict and set(r)==keys,"RECEIPT_FIELDS")
    need(r["schema"]==r["attempt"]==1 and type(r["schema"]) is int and type(r["attempt"]) is int
         and r["operation"]==OP and r["source"]==SOURCE and r["tree"]==TREE and r["harness"]==HARNESS
         and r["harness_tree"]==HARNESS_TREE and r["binding"]==BINDING and r["wheel_sha256"]==WHEEL
         and r["scope"]=="OWNER_LOCAL_WSL_SYNTHETIC_NOT_HOSTED_ACCEPTANCE" and r["promotion"]=="HELD"
         and type(r["acceptance_credit"]) is int and r["acceptance_credit"]==0,"RECEIPT_SCOPE")
    need(type(r["worker"]) is str and re.fullmatch("[0-9a-f]{40}",r["worker"])
         and type(r["receipt_sha256"]) is str and re.fullmatch("[0-9a-f]{64}",r["receipt_sha256"]),"RECEIPT_HASH")
    if expected_worker is not None:
        need(r["worker"]==expected_worker,"WORKER_PIN")
    need(r["status"]=="PASS" and type(r["admission"]) is int and r["admission"]==19
         and type(r["groups"]) is list and all(type(n) is int for n in r["groups"]) and r["groups"]==GROUPS
         and type(r["backend"]) is int and r["backend"]==53,"RECEIPT_COUNTS")
    return MARK+"\nOwner-local WSL synthetic validation; not hosted or official acceptance.\n```json\n"+canonical(r)+"\n```"

class Journal:
    """Private Windows-side journal. Compatible with original publish() state machine."""
    def __init__(self,path,receipt,expected_worker):
        body=receipt_body(receipt,expected_worker)
        self.db=sqlite3.connect(path,timeout=5)
        self.db.execute("PRAGMA synchronous=FULL")
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS publication (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT, body TEXT, comment INTEGER)")
            self.db.execute("INSERT OR IGNORE INTO publication VALUES (1,'READY',?,NULL)",(body,))
        need(self.row()[1]==body,"RECEIPT_CONFLICT")
    def row(self):
        return self.db.execute("SELECT state,body,comment FROM publication WHERE id=1").fetchone()
    def move(self,old,new,comment=None):
        with self.db:
            need(self.db.execute("UPDATE publication SET state=?,comment=? WHERE id=1 AND state=?",(new,comment,old)).rowcount==1,"JOURNAL_CONFLICT")
    def close(self):
        self.db.close()

class Publisher:
    """Windows authenticated gh callbacks only; target must be separately bound."""
    def __init__(self,api):
        need(not HELD and TARGET is not None,"PUBLICATION_HELD")
        self.api=api
        self.path=f"repos/{REPO}/issues/{TARGET['number']}"
    def check(self):
        user=self.api("GET","user")
        need(user["id"]==OWNER_ID and user["login"].casefold()=="sonkhe-shongwe","GITHUB_OWNER_REQUIRED")
        issue=self.api("GET",self.path)
        need(issue["id"]==TARGET["id"] and issue["number"]==TARGET["number"] and issue["state"]=="open"
             and ISSUE_MARK in issue["body"] and type(issue["comments"]) is int and 0<=issue["comments"]<=100,"EVIDENCE_ISSUE_REFUSED")
        return issue["comments"]
    def lookup(self,body):
        count=self.check()
        rows=self.api("GET",self.path+"/comments?per_page=100")
        need(type(rows) is list and len(rows)==count,"COMMENT_SET_INCOMPLETE")
        matches=[r for r in rows if type(r.get("body")) is str and r["body"].startswith(MARK)]
        need(len(matches)<=1 and not any(type(r.get("body")) is str and r["body"].startswith("<!-- pilotodin-wsl-v21-persistent-linux-20261203:1 -->") for r in rows),"DUPLICATE_RECEIPT_CONFLICT")
        if not matches: return None
        r=matches[0]
        need(r["user"]["id"]==OWNER_ID and r["body"]==body and type(r["id"]) is int and r["id"]>0,"RECEIPT_CONFLICT")
        return r["id"]
    def post(self,body):
        need(self.check()<100,"EVIDENCE_ISSUE_FULL")
        r=self.api("POST",self.path+"/comments",{"body":body})
        need(r["user"]["id"]==OWNER_ID and r["body"]==body and type(r["id"]) is int and r["id"]>0,"POST_RESPONSE_REFUSED")
        return r["id"]

if __name__=="__main__":
    raise SystemExit("PUBLICATION_HELD")
