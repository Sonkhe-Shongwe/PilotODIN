import tempfile
import unittest
from pathlib import Path
from backend.m1_demo_contract import JourneyGuard, RAW, layout, stage_name, report_receipt

P = "/api/projects/" + "a" * 32
I = "/api/investigations/" + "b" * 32
R = "/api/reports/" + "c" * 32


class M1ContractTests(unittest.TestCase):
    def test_layout_is_separate_and_pure(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            result = layout(base, "a" * 32)
            self.assertEqual(result["home"], base / ("PilotODIN-M1-" + "a" * 32) / "workspace")
            self.assertEqual(len(set(result.values())), len(result))
            self.assertEqual(list(base.iterdir()), [])

    def test_refuse_arbitrary_paths(self):
        for bad in ("../old", "a" * 31, "A" * 32, "a" * 33, None, "/tmp"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                stage_name(bad)
        with self.assertRaises(ValueError):
            layout("relative", "a" * 32)

    def test_fixture_expected_values(self):
        import csv
        import io
        import statistics
        rows = list(csv.DictReader(io.StringIO(RAW.decode())))
        self.assertEqual(len(rows), 6)
        self.assertEqual(sum(v == "" for row in rows for v in row.values()), 2)
        self.assertEqual(statistics.median(int(row["Sales"]) for row in rows if row["Sales"]), 300)
        self.assertEqual({group: statistics.median(int(row["Sales"]) for row in rows if row["Region"] == group and row["Sales"])
                          for group in ("Gauteng", "Limpopo", "Mpumalanga")},
                         {"Gauteng": 150, "Limpopo": 10000, "Mpumalanga": 350})

    def test_exact_journey(self):
        guard = JourneyGuard()
        for method, path in (("GET", "/api/health"), ("POST", "/api/projects"),
                             ("GET", P + "/quality"), ("POST", P + "/investigations"),
                             ("POST", I + "/autonomy/start"), ("POST", P + "/reports")):
            self.assertEqual(guard.decide(method, path), "allow")
            if method == "POST":
                self.assertTrue(guard.confirm_write(202 if path.endswith("/start") else 201))
        for kind in ("html", "pdf"):
            self.assertEqual(guard.decide("GET", R + "/export/" + kind, b"revision=1"), "allow")
        self.assertTrue(guard.complete())

    def test_negative_controls(self):
        for method, path, query in (("POST", P + "/reports", b""), ("POST", "/api/ai/test/openai", b""),
                                    ("DELETE", P, b""), ("POST", P + "/quality", b""),
                                    ("GET", R + "/export/pdf", b"revision=2"), ("GET", "/api/projects", b"x=1")):
            with self.subTest(path=path):
                guard = JourneyGuard()
                self.assertEqual(guard.decide(method, path, query), "deny")
                self.assertFalse(guard.complete())
        guard = JourneyGuard()
        self.assertEqual(guard.decide("GET", "/api/ai/local/status"), "model-excluded")
        self.assertEqual(guard.denied, 0)
        self.assertEqual(guard.decide("POST", "/api/projects"), "allow")
        self.assertEqual(guard.decide("POST", "/api/projects"), "deny")
        self.assertFalse(guard.complete())

    def test_failed_write_cannot_advance(self):
        for status in (None, 200, 400, 500):
            guard = JourneyGuard()
            self.assertEqual(guard.decide("POST", "/api/projects"), "allow")
            self.assertFalse(guard.confirm_write(status))
            self.assertEqual(guard.decide("POST", P + "/investigations"), "deny")
            self.assertFalse(guard.complete())

    def test_unsettled_write_cannot_advance(self):
        guard = JourneyGuard()
        self.assertEqual(guard.decide("POST", "/api/projects"), "allow")
        self.assertEqual(guard.decide("POST", P + "/investigations"), "deny")
        self.assertFalse(guard.complete())

    def test_report_receipt_identity(self):
        ident = "c" * 32
        record = {"bytes": 7, "sha256": "a" * 64}
        exports = {(ident, fmt): dict(record) for fmt in ("html", "pdf")}
        receipt = report_receipt(ident, {ident}, exports)
        self.assertEqual(receipt["pdf"]["filename"], "pilotodin_report_" + "c" * 12 + "_rev1.pdf")
        self.assertEqual(receipt["html"]["sha256"], record["sha256"])
        with self.assertRaises(ValueError):
            report_receipt(ident, set(), exports)
        with self.assertRaises(ValueError):
            report_receipt(ident, {ident}, {(ident, "html"): record})
        exports[ident, "pdf"]["bytes"] = 0
        with self.assertRaises(ValueError):
            report_receipt(ident, {ident}, exports)


class M1PolicyTests(unittest.TestCase):
    class Registry:
        HKEY_LOCAL_MACHINE = 1
        HKEY_CURRENT_USER = 2
        KEY_WOW64_32KEY = 0x200
        KEY_WOW64_64KEY = 0x100
        KEY_READ = 0x20019

        def __init__(self, mode):
            self.mode = mode
            self.calls = []

        def OpenKey(self, hive, path, reserved, access):
            from contextlib import nullcontext
            self.calls.append((hive, path, access))
            if self.mode == "missing":
                raise FileNotFoundError()
            if self.mode == "inaccessible":
                raise PermissionError()
            return nullcontext(path)

        def QueryInfoKey(self, key):
            return (0, 1 if self.mode == "managed" else 0, 0)

    def test_policy_snapshot_checks_all_hives_and_views(self):
        from tools.live_dev_m1 import require_unmanaged_browser
        for mode in ("missing", "empty"):
            registry = self.Registry(mode)
            require_unmanaged_browser(registry)
            self.assertEqual(len(registry.calls), 4)
            self.assertEqual({row[1] for row in registry.calls}, {r"SOFTWARE\Policies\Microsoft\Edge"})

    def test_policy_present_or_inaccessible_refused(self):
        from tools.live_dev_m1 import require_unmanaged_browser
        for mode, reason in (("managed", "EDGE_POLICY_PRESENT"),
                             ("inaccessible", "EDGE_POLICY_UNVERIFIED")):
            with self.assertRaisesRegex(RuntimeError, reason):
                require_unmanaged_browser(self.Registry(mode))



class M1EdgeIdentityTests(unittest.TestCase):
    def test_edge_binding_refuses_missing_and_arbitrary_root(self):
        from tools.live_dev_m1 import validate_edge_binding
        record = {"root": "ProgramFiles(x86)", "version": "150.0.1.2",
                  "exe_sha256": "a" * 64, "core_sha256": "b" * 64}
        validate_edge_binding(record)
        for value in (None, {}, {**record, "root": "TEMP"}, {**record, "version": "../old"},
                      {**record, "exe_sha256": "unknown"}):
            with self.assertRaises(RuntimeError):
                validate_edge_binding(value)

    def test_edge_pe_architecture_and_bounds(self):
        from tools.live_dev_m1 import require_x64_pe
        import struct
        data = bytearray(128)
        data[:2] = b"MZ"
        struct.pack_into("<I", data, 60, 64)
        data[64:68] = b"PE\0\0"
        struct.pack_into("<H", data, 68, 0x8664)
        require_x64_pe(data)
        struct.pack_into("<H", data, 68, 0x14c)
        with self.assertRaises(RuntimeError):
            require_x64_pe(data)
        struct.pack_into("<I", data, 60, 200)
        with self.assertRaises(RuntimeError):
            require_x64_pe(data)

if __name__ == "__main__":
    unittest.main()
