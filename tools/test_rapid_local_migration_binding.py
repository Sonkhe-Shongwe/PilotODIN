import copy
import unittest
from rapid_local_migration_binding import binding, route

C = "a" * 40
T = "b" * 40


def fixture():
    return {"task": {"local_first_migration": {
        "hosted_activation": "SUSPENDED_DURING_MIGRATION",
        "m02": {"candidate": C, "tree": T, "source_tree_verified": True}}},
        "pending_runs": [], "pending_operations": [],
        "operation": {"state": "RECONCILED"},
        "authority": {"restricted_active": []}}


class MigrationBindingTests(unittest.TestCase):
    def test_exact_source_only(self):
        result = binding(fixture(), C, T)
        self.assertTrue(result["sourceOnly"])
        self.assertFalse(result["executionAuthorised"])
        self.assertFalse(result["localExecutionAdmitted"])

    def test_no_migration_preserves_legacy(self):
        self.assertIsNone(binding({}, C, T))

    def test_wrong_candidate_or_tree_or_unverified(self):
        for target, tree in (("c" * 40, T), (C, "d" * 40), ("bad", T)):
            with self.subTest(target=target, tree=tree), self.assertRaisesRegex(ValueError, "IDENTITY"):
                binding(fixture(), target, tree)
        s = fixture()
        s["task"]["local_first_migration"]["m02"]["source_tree_verified"] = False
        with self.assertRaisesRegex(ValueError, "IDENTITY"):
            binding(s, C, T)

    def test_latest_macro_supersedes_old_candidate(self):
        s = fixture()
        s["task"]["local_first_migration"]["m03"] = {"candidate": "c" * 40, "tree": T, "source_tree_verified": True}
        with self.assertRaisesRegex(ValueError, "IDENTITY"):
            binding(s, C, T)
        self.assertEqual(binding(s, "c" * 40, T)["candidate"], "c" * 40)

    def test_pending_and_unknown_refused(self):
        for key, value in (("pending_runs", [1]), ("pending_operations", [1]),
                           ("operation", {"state": "UNKNOWN"}),
                           ("authority", {"restricted_active": [{"state": "ISSUED"}]})):
            s = fixture()
            s[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "UNRECONCILED"):
                binding(s, C, T)

    def test_owner_stop_refused(self):
        s = fixture()
        s["task"]["owner_directed_halt"] = {"status": "OWNER_STOP_DOCUMENTATION_REVIEW"}
        with self.assertRaisesRegex(ValueError, "OWNER_STOP"):
            binding(s, C, T)

    def test_admission_record_is_not_authority(self):
        s = fixture()
        s["task"]["local_first_migration"]["local_execution_admitted"] = True
        self.assertFalse(binding(s, C, T)["executionAuthorised"])

    def test_routes_never_hosted_and_hold_preserved(self):
        for task in ("source", "diagnostic", "native-build", "native-launch", "physical", "clean-build"):
            for held in (True, False):
                result, _ = route(task, held)
                self.assertNotIn("HOSTED", result)
                if held and task not in ("source", "diagnostic"):
                    self.assertEqual(result, "LOCAL_NATIVE_HOLD")
        with self.assertRaisesRegex(ValueError, "TASK_UNKNOWN"):
            route("other", False)


if __name__ == "__main__":
    unittest.main()
