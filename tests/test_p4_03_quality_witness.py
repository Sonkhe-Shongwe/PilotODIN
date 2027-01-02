"""Unit tests for qa.p4_production_kit.r03_quality_witness (no model launch)."""
from __future__ import annotations

import copy
import subprocess
import sys
import unittest

from qa.p4_production_kit import r03_quality_witness as witness


class TestR03QualityWitness(unittest.TestCase):
    def test_inventory_and_strict_disjointness(self) -> None:
        result = witness.verify_heldout_disjointness()
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["original_count"], 9)
        self.assertEqual(result["heldout_count"], 4)
        self.assertEqual(result["shared_ids"], [])
        self.assertEqual(result["shared_columns"], [])
        self.assertEqual(result["shared_literals"], [])
        self.assertEqual(result["shared_fact_keys"], [])
        self.assertEqual(result["shared_fact_ints"], [])

    def test_heldout_disjoint_from_exposed_20261249_cases(self) -> None:
        exposed_ids = {
            "heldout_inventory_counts",
            "heldout_no_causal_claim",
            "heldout_filtered_median",
            "heldout_all_rows_rate",
        }
        exposed_cols = {"facility", "wait_minutes", "triage_band", "channel", "order_value", "settled"}
        exposed_lits = {"ClinicA", "ClinicB", "Urgent", "Routine", "Direct", "Partner", "Settled", "Pending"}
        exposed_fact_keys = {"sku_count", "warehouses", "null_entries", "duplicate_skus", "dropped_readings"}
        exposed_ints = {145, 4, 9, 2, 14}
        held = witness.build_heldout_cases()
        self.assertEqual(len(held), 4)
        self.assertFalse({c["id"] for c in held} & exposed_ids)
        self.assertFalse({k for c in held for k in c.get("schema_kinds", {}).keys()} & exposed_cols)
        self.assertFalse(
            {v for c in held for vals in c.get("category_domains", {}).values() for v in vals} & exposed_lits
        )
        self.assertFalse({k for c in held for k in c.get("guard_verified_facts", {}).keys()} & exposed_fact_keys)
        self.assertFalse(
            {v for c in held for v in c.get("guard_verified_facts", {}).values() if type(v) is int} & exposed_ints
        )

    def test_eight_guard_negatives_all_rejected(self) -> None:
        result = witness.run_guard_negatives()
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["total"], 8)
        self.assertEqual(result["passed"], 8)

    def test_synthetic_receipt_passes_all_ten_gates(self) -> None:
        receipt = witness.build_synthetic_passing_receipt()
        result = witness.evaluate_receipt(receipt)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["gates_passed"], 10)
        self.assertEqual(result["receipt_scope"], witness.RECEIPT_SCOPE)

    def test_each_single_gate_tamper_fails_closed(self) -> None:
        base = witness.build_synthetic_passing_receipt()
        mutations = [
            ("cpu_vector_gate", lambda r: r["cpu_vector_gate"]["flags"].__setitem__("avx2", False)),
            ("asset_identities_verified", lambda r: r.__setitem__("worker_sha256", "0" * 64)),
            ("props_verified", lambda r: r["props_check"].__setitem__("n_ctx", 1024)),
            ("unauth_refused_401", lambda r: r["unauthenticated_chat_check"].__setitem__("http_status", 200)),
            ("owned_sockets_loopback_only", lambda r: r["owned_sockets"].__setitem__("non_loopback_count", 1)),
            ("original_9_exact_and_guard", lambda r: r["original_cases"][0].__setitem__("raw_exact_match", False)),
            (
                "original_9_exact_and_guard_long_ctx",
                lambda r: r["original_cases"][4]["usage"].__setitem__("prompt_tokens", 200),
            ),
            ("heldout_4_exact_and_guard", lambda r: r["heldout_cases"][2].__setitem__("guard_ok", False)),
            ("guard_negatives_verified", lambda r: r["guard_negatives"].__setitem__("passed", 7)),
            (
                "within_60s_and_token_budgets_time",
                lambda r: r["original_cases"][1].__setitem__("elapsed_seconds", 60.5),
            ),
            (
                "within_60s_and_token_budgets_prompt",
                lambda r: r["heldout_cases"][0]["usage"].__setitem__("prompt_tokens", 1921),
            ),
            (
                "clean_settlement_zero_survivors",
                lambda r: r.__setitem__("remaining_workers_after_shutdown", [{"ProcessId": 999}]),
            ),
        ]
        for expected_prefix, mutate in mutations:
            with self.subTest(case=expected_prefix):
                tampered = copy.deepcopy(base)
                mutate(tampered)
                res = witness.evaluate_receipt(tampered)
                self.assertFalse(res["ok"], f"{expected_prefix} should have failed")
                self.assertTrue(res["error"].startswith("RECEIPT_GATE_FAILED:"), res)

    def test_cli_self_test_exit_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, "qa/p4_production_kit/r03_quality_witness.py", "--self-test"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("R03_QUALITY_WITNESS_SELF_TEST_PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
