"""Focused stdlib fixtures, no engine, external network, model or real data."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("private_smoke", ROOT/"desktop/verify_packaged_engine.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
sys.path.insert(0, str(ROOT/"qa/hosted-engineering/pillow-corrected"))
from diagnostic_runner import run_command

HEADERS = {"X-PilotODIN-Session":"fixture-only-secret","Origin":"http://tauri.localhost"}
PAYLOADS = [
    {"id":"fixture","profile":{"rows":6,"columns_count":3,"missing_cells":0}},
    {"rows":6,"missing_cells":0,"columns":[{"name":"units","mean":3.5},{"name":"revenue","mean":35},{"name":"category"}]},
    {"method":"pearson","cells":[{"x":"units","y":"revenue","n":6,"r":1.0}]},
    {"method":"spearman","cells":[{"x":"units","y":"revenue","n":6,"r":1.0}]},
]


class FakeHTTP:
    def __init__(self, timeout_stage=None):
        self.index = 0
        self.timeout_stage = timeout_stage
        self.closed = 0
    def __call__(self, host, port, timeout):
        assert host=="127.0.0.1" and port==45678 and timeout==15
        owner = self
        i = owner.index
        owner.index += 1
        class Connection:
            def request(self, method, path, body=None, headers=None):
                assert method == ("POST" if i==0 else "GET")
                assert headers["X-PilotODIN-Session"] == HEADERS["X-PilotODIN-Session"]
            def getresponse(self):
                if i==owner.timeout_stage:
                    raise TimeoutError("fixture-only-secret")
                class Response:
                    status = 201 if i==0 else 200
                    def read(self, n):
                        assert n==1024*1024+1
                        return json.dumps(PAYLOADS[i]).encode()
                return Response()
            def close(self):
                owner.closed += 1
        return Connection()


class DiagnosticFixtures(unittest.TestCase):
    def test_each_analytics_timeout_has_exact_label(self):
        for index, name in enumerate(("CSV_IMPORT","OVERVIEW","PEARSON","SPEARMAN")):
            with self.subTest(name=name):
                output=io.StringIO()
                fake=FakeHTTP(index)
                with patch.object(mod.http.client,"HTTPConnection",fake), contextlib.redirect_stdout(output):
                    with self.assertRaises(TimeoutError):
                        mod._private_analytics_fixture(45678,HEADERS)
                lines=output.getvalue().splitlines()
                self.assertRegex(lines[-1],r"^RAPID_SMOKE_STAGE "+name+r" FAIL \d+ TIMEOUT$")
                self.assertEqual(len([line for line in lines if " FAIL " in line]),1)
                self.assertEqual(fake.closed,index+1)
                self.assertNotIn("fixture-only-secret",output.getvalue())

    def test_success_returns_unchanged_contract(self):
        out=io.StringIO()
        with patch.object(mod.http.client,"HTTPConnection",FakeHTTP()),contextlib.redirect_stdout(out):
            result=mod._private_analytics_fixture(45678,HEADERS)
        self.assertEqual(result,{"rows":6,"columns":3,"pearson":1.0,"spearman":1.0,"missing_cells":0,"training":False})
        self.assertEqual(sum(" PASS " in x for x in out.getvalue().splitlines()),4)

    def test_stage_contract_and_disabled_output(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            with self.assertRaises(ValueError):
                with mod._stage("AUTH_HEALTH",True):
                    raise ValueError("fixture-only-secret")
            with mod._stage("CLEANUP",False):
                pass
        self.assertRegex(out.getvalue(),r"AUTH_HEALTH FAIL \d+ CONTRACT")
        self.assertNotIn("fixture-only-secret",out.getvalue())
        self.assertNotIn("CLEANUP",out.getvalue())

    def test_cleanup_does_not_replace_primary(self):
        out=io.StringIO()
        class Child:
            stdin=None
            returncode=0
            def poll(self): return 0
            def wait(self, timeout): return 0
        with patch.object(mod.subprocess,"Popen",return_value=Child()),patch.object(mod,"_wait_for_database_unlock",side_effect=OSError("cleanup failure")),contextlib.redirect_stdout(out):
            with self.assertRaisesRegex(RuntimeError,"stopped before health readiness"):
                mod.smoke_test_engine(["fixture"],ROOT,5,private_analytics=True)
        self.assertRegex(out.getvalue(),r"READINESS FAIL \d+ CONTRACT")
        self.assertRegex(out.getvalue(),r"CLEANUP FAIL \d+ OS_ERROR")

    def test_runner_forwards_allowlisted_witness_on_failure(self):
        out=io.StringIO()
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(out):
            root=Path(tmp).resolve()
            code="print('RAPID_SMOKE_STAGE CSV_IMPORT START 0 NONE');print('RAPID_SMOKE_STAGE CSV_IMPORT FAIL 15000 TIMEOUT');print('RAPID_SMOKE_STAGE UNTRUSTED FAIL 1 OTHER');raise SystemExit(1)"
            with self.assertRaisesRegex(RuntimeError,"COMMAND_FAILED"):
                run_command(root,[sys.executable,"-I","-B","-c",code],root,dict(os.environ),5,1,lambda *x:None)
        self.assertEqual(out.getvalue().splitlines(),["RAPID_SMOKE_STAGE CSV_IMPORT START 0 NONE","RAPID_SMOKE_STAGE CSV_IMPORT FAIL 15000 TIMEOUT"])

    def test_runner_forwards_success_witness(self):
        out=io.StringIO()
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(out):
            root=Path(tmp).resolve()
            run_command(root,[sys.executable,"-I","-B","-c","print('RAPID_SMOKE_STAGE PEARSON PASS 5 NONE')"],root,dict(os.environ),5,1,lambda *x:None)
        self.assertEqual(out.getvalue().strip(),"RAPID_SMOKE_STAGE PEARSON PASS 5 NONE")


if __name__=="__main__":
    unittest.main(verbosity=2)
