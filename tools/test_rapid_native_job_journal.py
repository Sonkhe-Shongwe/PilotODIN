"""Actual Windows exercise of the owned-command adapter and existing journal.
Synthetic commands only; no PilotODIN kit, profile, network or product launch.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rapid_assembly_checkpoint import AssemblyCheckpoint

HERE = Path(__file__).resolve().parent


class Binding:
    uninstrumented_kit = True

    def __init__(self, work):
        self.work = work
        self.env = dict(os.environ)

    def preflight(self, candidate, roots):
        self.work.mkdir()

    def run(self, args, cwd, seconds):
        return subprocess.check_output(list(map(str, args)), cwd=cwd, timeout=seconds,
                                       stderr=subprocess.STDOUT, text=True)


class NativeJobJournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"])
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.binding = Binding(self.root / "binding")
        self.work = self.binding.work
        node = Path(shutil.which("node")).resolve(strict=True)
        self.cp = AssemblyCheckpoint(self.binding, node, HERE / "rapid_assembly_recovery.mjs",
            dict(operation="job-journal-fixture", run="run1", attempt=1, candidate="1"*40,
                 tree="2"*40, kitFingerprint="a"*64, qaFingerprint="b"*64,
                 syntheticCorrection=False, nativeOwnedJob=True))
        self.cp.preflight(self.root, {})
        kit = self.work / "desktop-launch"
        kit.mkdir()
        (kit / "fixture.txt").write_text("unchanged", encoding="utf-8")
        self.cp.command("complete-kit")
        self.original = self.state()["stages"]["kit"]["manifest"]

    def state(self):
        return json.loads((self.work / "assembly-recovery.json").read_text(encoding="utf-8"))

    def execute(self, code):
        return self.cp.run_owned_qa([Path(sys.executable).resolve(strict=True), "-I", "-B", "-c", code], seconds=20)

    def assert_kit(self):
        self.assertEqual(self.state()["stages"]["kit"]["manifest"], self.original)
        self.assertEqual((self.work / "desktop-launch/fixture.txt").read_text(), "unchanged")
        self.assertEqual(sum(e["kind"] == "start" and e["stage"] == "kit" for e in self.state()["events"]), 1)

    def test_observed_command_success(self):
        def qa():
            code, output = self.execute("import time; print('qa-fixture',flush=True); time.sleep(.25)")
            return code == 0 and "qa-fixture" in output
        self.assertTrue(self.cp.verify(qa))
        s = self.state()
        e = [e for e in s["events"] if e["kind"] == "native-job"]
        self.assertEqual(len(e), 1)
        self.assertEqual(e[0]["observation"], "OBSERVED_DRAIN")
        self.assertFalse(e[0]["fullSettlement"])
        self.assertTrue(s["terminal"])
        self.assertEqual(s["stages"]["qa"]["status"], "verified")
        self.assert_kit()

    def test_nonzero_stays_terminal_unknown(self):
        def qa():
            code, _ = self.execute("import time; time.sleep(.25); raise SystemExit(17)")
            self.assertEqual(code, 17)
            return False
        with self.assertRaisesRegex(RuntimeError, "NATIVE_VERIFICATION_NOT_PASSED"):
            self.cp.verify(qa)
        s = self.state()
        e = [e for e in s["events"] if e["kind"] == "native-job"][0]
        self.assertEqual(e["observation"], "OBSERVED_DRAIN")
        self.assertEqual(e["exitCode"], 17)
        self.assertFalse(e["fullSettlement"])
        self.assertEqual(s["stages"]["qa"]["failure"]["settlement"], "UNKNOWN")
        self.assertTrue(s["terminal"])
        self.assert_kit()

    def test_missing_witness_refuses_success(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.cp.verify(lambda: True)
        self.assertTrue(self.state()["terminal"])
        self.assertEqual(self.state()["stages"]["qa"]["failure"]["settlement"], "UNKNOWN")

    def test_changed_receipt_refuses_success(self):
        def qa():
            self.execute("import time; time.sleep(.25)")
            p = self.work / "native-job-observation.json"
            v = json.loads(p.read_text())
            v["externalRolesQualified"] = True
            p.write_text(json.dumps(v))
            return True
        with self.assertRaises(subprocess.CalledProcessError):
            self.cp.verify(qa)
        self.assertTrue(self.state()["terminal"])
        self.assertEqual(self.state()["stages"]["qa"]["failure"]["settlement"], "UNKNOWN")
        self.assert_kit()

    def test_changed_kit_prevents_launch(self):
        def qa():
            (self.work / "desktop-launch/fixture.txt").write_text("changed")
            self.execute("raise SystemExit(99)")
            return True
        with self.assertRaises(subprocess.CalledProcessError):
            self.cp.verify(qa)
        self.assertFalse((self.work / "native-job-qa.log").exists())
        self.assertTrue(self.state()["terminal"])


if __name__ == "__main__":
    if not (os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_REPOSITORY") == "Sonkhe-Shongwe/PilotODIN"
            and os.environ.get("GITHUB_REF") == "refs/heads/qa/standing-hosted-engineering"
            and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"):
        raise SystemExit("FIXTURE_HOST_SCOPE")
    unittest.main(verbosity=2)
