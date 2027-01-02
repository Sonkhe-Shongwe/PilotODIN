"""Unit tests for qa.p4_production_kit.r03_coexistence_witness (no desktop/engine/model launch)."""
from __future__ import annotations

import copy
import subprocess
import sys
import unittest
from unittest import mock

from qa.p4_production_kit import r03_coexistence_witness as witness


class TestR034CoexistenceWitness(unittest.TestCase):
    def test_synthetic_receipt_passes_all_fourteen_gates(self) -> None:
        res = witness.evaluate_receipt(witness.build_synthetic_passing_receipt())
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["gates_passed"], 14)
        self.assertEqual(res["receipt_scope"], witness.RECEIPT_SCOPE)

    def test_each_single_gate_tamper_fails_closed(self) -> None:
        base = witness.build_synthetic_passing_receipt()
        cases = [
            ("cpu_vector_gate", lambda r: r["cpu_vector_gate"]["flags"].__setitem__("avx2", False)),
            ("asset_identities_engine_held", lambda r: r["assets"].__setitem__("engine_sha256", witness.HELD_NATIVE_004_SHA256)),
            ("asset_identities_desktop_sha", lambda r: r["assets"].__setitem__("desktop_sha256", "f" * 64)),
            ("admission_floor_admitted", lambda r: r["admission_preflight"].__setitem__("decision", "defer")),
            ("admission_floor_mismatch", lambda r: r["admission_preflight"].__setitem__("required_free_gib", 1.0)),
            ("missing_webview2_processes", lambda r: r["desktop_coexistence_start"].__setitem__("webview2_process_count", 0)),
            ("unauth_refusals_both_processes", lambda r: r["unauth_refusals"].__setitem__("worker_unauth_chat", 200)),
            ("non_loopback_socket", lambda r: r["owned_sockets"]["during_coexistence"].__setitem__("pilotodin_non_loopback_count", 1)),
            ("unresponsive_hwnd_during_inference", lambda r: r["cold_responsiveness_probes"].__setitem__("all_hwnd_responsive", False)),
            ("slow_hwnd_during_inference", lambda r: r["cold_responsiveness_probes"].__setitem__("max_hwnd_ms", 2500.0)),
            ("warm_analytics_chart_failed", lambda r: r["analytics_suite"].__setitem__("chart_status", 500)),
            ("missing_503_overlap_refusal", lambda r: r["training_overlap"].__setitem__("exp2_overlap_status", 202)),
            ("exp1_not_completed", lambda r: r["training_overlap"].__setitem__("exp1_final_status", "failed")),
            ("exp1_missing_results", lambda r: r["training_overlap"].__setitem__("exp1_has_results", False)),
            ("failed_autonomy_cancel", lambda r: r["cancellation"].__setitem__("autonomy_final_status", "completed")),
            ("failed_exp3_cancel", lambda r: r["cancellation"].__setitem__("exp3_final_status", "completed")),
            ("failed_continuation_resume", lambda r: r["continuation_resume"].__setitem__("resume_http_status", 409)),
            ("lost_artifact_on_resume", lambda r: r["continuation_resume"].__setitem__("resumed_artifact_count", 0)),
            ("missing_memory_stage", lambda r: r["host_memory"].pop("after_webview2_coexistence")),
            ("missing_page_faults", lambda r: r["webview2_desktop_tree_peak"].pop("page_fault_count")),
            ("admission_deferral_controls", lambda r: r["admission_deferral_controls"]["checks"].__setitem__("adaptive_training_0_60_defers_at_0_65", False)),
            ("desktop_unclean_exit", lambda r: r["desktop_settlement"].__setitem__("clean_exit", False)),
            ("nonzero_survivors", lambda r: r.__setitem__("remaining_workers_after_shutdown", [{"ProcessId": 99}])),
            ("owner_profile_changed", lambda r: r["owner_profile_after"].__setitem__("top_level_count", 3)),
        ]
        for label, mutate in cases:
            with self.subTest(case=label):
                tampered = copy.deepcopy(base)
                mutate(tampered)
                res = witness.evaluate_receipt(tampered)
                self.assertFalse(res["ok"], label)
                self.assertTrue(res["error"].startswith("RECEIPT_GATE_FAILED:"), res)

    def test_submit_experiment_retries_only_retryable_low_memory_headroom(self) -> None:
        responses = [
            (503, {"detail": {"code": "low_memory_headroom", "retryable": True}}),
            (503, {"detail": {"code": "low_memory_headroom", "retryable": True}}),
            (202, {"id": "exp-1", "status": "queued"}),
        ]
        with mock.patch.object(witness, "_http_call", side_effect=responses) as call_mock, \
             mock.patch.object(witness.time, "sleep") as sleep_mock:
            st, body, deferrals = witness._submit_experiment_with_retry(
                5000, "proj1", {}, {"target": "outcome"}, max_attempts=5, delay_s=0.01
            )
        self.assertEqual(st, 202)
        self.assertEqual(body["id"], "exp-1")
        self.assertEqual(deferrals, 2)
        self.assertEqual(call_mock.call_count, 3)
        self.assertEqual(sleep_mock.call_count, 2)

        with mock.patch.object(
            witness,
            "_http_call",
            return_value=(503, {"detail": {"code": "ml_training_slot_busy", "retryable": True}}),
        ) as busy_mock:
            st, _body, deferrals = witness._submit_experiment_with_retry(
                5000, "proj1", {}, {"target": "outcome"}, max_attempts=5, delay_s=0.01
            )
        self.assertEqual(st, 503)
        self.assertEqual(deferrals, 0)
        self.assertEqual(busy_mock.call_count, 1)

        with mock.patch.object(witness, "_http_call", return_value=(422, {"detail": "bad"})) as err_mock:
            st, _body, deferrals = witness._submit_experiment_with_retry(
                5000, "proj1", {}, {"target": "outcome"}, max_attempts=5, delay_s=0.01
            )
        self.assertEqual(st, 422)
        self.assertEqual(deferrals, 0)
        self.assertEqual(err_mock.call_count, 1)

    def test_verify_deferral_control_in_clean_process(self) -> None:
        code = (
            "import json, pathlib, tempfile; "
            "from qa.p4_production_kit import r03_coexistence_witness as w; "
            "res = w._verify_deferral_control(pathlib.Path(tempfile.mkdtemp())); "
            "print(json.dumps(res))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        import json
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertTrue(payload["ok"], payload)
        self.assertTrue(all(payload["checks"].values()), payload)

    def test_cli_self_test_exit_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, "qa/p4_production_kit/r03_coexistence_witness.py", "--self-test"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("R034_COEXISTENCE_WITNESS_SELF_TEST_PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
