"""Independent SQLite receipt fixtures for the existing read-only Quality audit.

No product launch, owner profile, dependency installation or production database.
"""
import hashlib
import json
import sqlite3
import unittest
from rapid_quality_audit import checked_approval_receipts

class ReceiptAuditTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.addCleanup(self.con.close)
        self.con.execute("""CREATE TABLE quality_approval_receipts (
            proposal_id TEXT PRIMARY KEY, project_id TEXT NOT NULL,
            expected_version INTEGER NOT NULL, proposal_hash TEXT NOT NULL,
            payload_json TEXT NOT NULL, issued_at TEXT NOT NULL,
            expires_at TEXT NOT NULL, consumed_at TEXT)""")
        self.pid = "a" * 32
        self.payload = dict(project_id=self.pid, expected_version=0,
            operation="autopilot", steps=[dict(issue_id="synthetic",
                proposal=dict(kind="trim_whitespace", column="Segment"),
                affected_rows=1)], review_binding="b"*64)
    def insert(self, proposal_id="c"*48, payload=None, version=0, digest=None, consumed=None):
        encoded=json.dumps(self.payload if payload is None else payload, separators=(",",":"))
        digest=hashlib.sha256(encoded.encode()).hexdigest() if digest is None else digest
        self.con.execute("INSERT INTO quality_approval_receipts VALUES (?,?,?,?,?,?,?,?)",
            (proposal_id,self.pid,version,digest,encoded,"fixture","fixture",consumed))
    def rows(self):
        return self.con.execute("SELECT proposal_id,expected_version,proposal_hash,payload_json,consumed_at FROM quality_approval_receipts WHERE project_id=?", (self.pid,)).fetchall()
    def check(self):
        return checked_approval_receipts(self.rows())
    def test_valid_distinct_cancelled_and_consumed(self):
        self.insert()
        self.insert(proposal_id="d"*48,consumed="fixture")
        self.assertEqual(sorted((v,p["operation"],bool(c)) for v,p,c in self.check()),
                         [(0,"autopilot",False),(0,"autopilot",True)])
    def test_payload_mutation_refused(self):
        self.insert()
        changed={**self.payload,"operation":"restore"}
        self.con.execute("UPDATE quality_approval_receipts SET payload_json=?",(json.dumps(changed),))
        with self.assertRaisesRegex(RuntimeError,"QUALITY_APPROVAL_HASH"): self.check()
    def test_digest_mutation_refused(self):
        self.insert(digest="0"*64)
        with self.assertRaisesRegex(RuntimeError,"QUALITY_APPROVAL_HASH"): self.check()
    def test_missing_binding_refused(self):
        payload={k:v for k,v in self.payload.items() if k!="review_binding"}
        self.insert(payload=payload)
        with self.assertRaisesRegex(RuntimeError,"QUALITY_APPROVAL_BINDING"): self.check()
    def test_malformed_binding_refused(self):
        self.insert(payload={**self.payload,"review_binding":"bad"})
        with self.assertRaisesRegex(RuntimeError,"QUALITY_APPROVAL_BINDING"): self.check()
    def test_version_mismatch_refused(self):
        self.insert(version=1)
        with self.assertRaisesRegex(RuntimeError,"QUALITY_APPROVAL_BINDING"): self.check()
    def test_bad_identity_refused(self):
        self.insert(proposal_id="short")
        with self.assertRaisesRegex(RuntimeError,"QUALITY_APPROVAL_ID"): self.check()
    def test_duplicate_identity_refused(self):
        self.insert()
        rows=self.rows()
        with self.assertRaisesRegex(RuntimeError,"QUALITY_APPROVAL_ID"): checked_approval_receipts(rows+rows)

if __name__ == "__main__":
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(ReceiptAuditTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.testsRun != 8: raise SystemExit(1)
    print("PDP_QUALITY_RECEIPT_AUDIT_CONTROLS_PASS 8/8; synthetic SQLite only")
