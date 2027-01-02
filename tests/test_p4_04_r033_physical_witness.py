"""Unit tests for qa.p4_production_kit.r03_physical_witness (no engine/model launch)."""
from __future__ import annotations

import copy
import subprocess
import sys
import unittest

from qa.p4_production_kit import r03_physical_witness as witness


class TestR033PhysicalWitness(unittest.TestCase):
    def test_synthetic_receipt_passes_all_twelve_gates(self) -> None:
        res = witness.evaluate_receipt(witness.build_synthetic_passing_receipt())
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["gates_passed"], 12)
        self.assertEqual(res["receipt_scope"], witness.RECEIPT_SCOPE)

    def test_needs_review_step_budget_terminal_status_passes(self) -> None:
        receipt = witness.build_synthetic_passing_receipt()
        receipt["autonomous_plan"]["final_status"] = "needs_review"
        receipt["autonomous_plan"]["stop_reason"] = "Step budget reached; investigation may be incomplete"
        res = witness.evaluate_receipt(receipt)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["gates_passed"], 12)

    def test_each_single_gate_tamper_fails_closed(self) -> None:
        base = witness.build_synthetic_passing_receipt()
        cases = [
            ("cpu_vector_gate", lambda r: r["cpu_vector_gate"]["flags"].__setitem__("fma", False)),
            ("asset_identities_and_rights", lambda r: r["assets"].__setitem__("model_sha256", "0" * 64)),
            ("low_memory_2gib_floor_admitted", lambda r: r["low_memory_preflight"].__setitem__("decision", "defer")),
            ("cold_worker_startup_and_props", lambda r: r["worker_startup"]["props"].__setitem__("n_ctx", 1024)),
            ("unauth_refusals_both_processes", lambda r: r["unauth_refusals"].__setitem__("worker_unauth_chat", 200)),
            ("owned_sockets_loopback_only", lambda r: r["owned_sockets"]["after_inference"].__setitem__("non_loopback_count", 1)),
            ("cold_bundled_insight_verified_fallback", lambda r: r["cold_insight"].__setitem__("fallback", True)),
            ("cold_bundled_insight_verified_think", lambda r: r["cold_insight"].__setitem__("answer", "<think>x</think> 24 3")),
            ("warm_bundled_insight_verified", lambda r: r["warm_insight"].__setitem__("provider", "ollama")),
            ("bundled_autonomous_plan_verified", lambda r: r["autonomous_plan"].__setitem__("artifact_count", 0)),
            ("low_memory_deferral_control", lambda r: r["low_memory_deferral_control"]["verdict"].__setitem__("decision", "allow")),
            ("resource_measurements_recorded", lambda r: r["host_memory"].pop("settled")),
            ("clean_settlement_zero_survivors", lambda r: r.__setitem__("remaining_workers_after_shutdown", [{"ProcessId": 1}])),
        ]
        for label, mutate in cases:
            with self.subTest(case=label):
                tampered = copy.deepcopy(base)
                mutate(tampered)
                res = witness.evaluate_receipt(tampered)
                self.assertFalse(res["ok"], label)
                self.assertTrue(res["error"].startswith("RECEIPT_GATE_FAILED:"), res)

    def test_cli_self_test_exit_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, "qa/p4_production_kit/r03_physical_witness.py", "--self-test"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("R033_PHYSICAL_WITNESS_SELF_TEST_PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
