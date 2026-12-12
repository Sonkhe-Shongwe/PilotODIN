import unittest
from m3_r2_diagnostics import error_projection, training_projection

class Tests(unittest.TestCase):
    def test_none(self): self.assertEqual(error_projection(None)["error_category"], "NONE")
    def test_generic_fit(self): self.assertEqual(error_projection("ValueError: Every model failed; review data type, validation strategy and feature configuration")["error_category"], "ALL_MODELS_FAILED")
    def test_routing(self): self.assertEqual(error_projection("ValueError: metadata routing enabled")["error_category"], "METADATA_ROUTING")
    def test_boundary(self): self.assertEqual(error_projection("ValueError: Time split boundary crosses identical timestamps.")["error_category"], "EQUAL_TIME_BOUNDARY")
    def test_unknown_redacted(self):
        r = error_projection("PrivateClass: /private/secret TOKEN=abc")
        self.assertEqual(r["error_class"], "UNKNOWN")
        self.assertEqual(r["error_category"], "UNCLASSIFIED")
        self.assertNotIn("secret", str(r))
        self.assertNotIn("TOKEN", str(r))
        self.assertEqual(len(r["error_sha256"]), 64)
    def test_oversize(self): self.assertFalse(error_projection("x" * 4097)["error_bounded"])
    def test_wrong_type(self): self.assertFalse(error_projection({"private": "x"})["error_bounded"])
    def test_history(self):
        r=training_projection("classification", {"status":"failed", "error":"ValueError: secret", "progress":{"history":[{"stage":"loading_data","detail":"private"},{"stage":"training_models"},{"stage":"failed"}]},"control":{"interruption_is_cooperative":True}})
        self.assertEqual(r["stages"], ["loading_data","training_models","failed"])
        self.assertTrue(r["terminal"] and r["history_valid"] and r["cooperative"])
        self.assertNotIn("private", str(r))
        self.assertNotIn("secret", str(r))
    def test_invalid_history(self):
        r=training_projection("classification", {"status":"failed","progress":{"history":[{"stage":"PRIVATE_TOKEN"}]}})
        self.assertEqual(r["stages"], [])
        self.assertFalse(r["history_valid"])
        self.assertNotIn("PRIVATE_TOKEN", str(r))
    def test_oversize_history(self): self.assertFalse(training_projection("regression", {"progress":{"history":[{"stage":"queued"}]*33}})["history_valid"])
    def test_unknown_status(self): self.assertEqual(training_projection("regression", {"status":{"secret":1}})["training_status"], "UNKNOWN")
    def test_invalid_task(self):
        with self.assertRaises(ValueError): training_projection("private", {})

if __name__ == "__main__": unittest.main()
