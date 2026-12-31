"""P7.4a contract test for the automated AI efficiency & accuracy benchmark harness."""
from __future__ import annotations

from qa import p7_ai_benchmark


def test_p7_4a_ai_benchmark_meets_all_targets(tmp_path):
    res = p7_ai_benchmark.run_benchmark(work_dir=tmp_path / "bench")
    assert res["ok"] is True, res
    assert res["tier0_exact_math_rate"] == 1.0
    assert res["cache_hit_rate"] == 1.0
    assert res["tier1_repeat_llm_calls"] == 0
    assert res["median_cache_hit_ms"] < 15.0
    assert res["hallucination_detection_rate"] == 1.0
    assert res["grounded_acceptance_rate"] == 1.0
    assert res["governed_tools_passed"] == 9
    assert res["forbidden_calls_blocked"] == 6
    assert res["original_sha256_intact"] is True
    assert res["memory_isolation_verified"] is True
    assert res["gate_explain_cache_verified"] is True
    assert res["idle_unload_verified"] is True
