"""Generated fixtures only: no native worker, data file, network or executor."""
import json
import unittest
from dataclasses import replace
from qa.p4_research import dla_v2_contract as c


SCHEMA = [{"name": "region", "type": "categorical"}, {"name": "premium", "type": "numeric"},
          {"name": "outcome", "type": "categorical"}]
BINDING = c.Binding("synthetic", 1, "read_only", "median")


def encoded(value):
    return json.dumps(value).encode()


def plan(model="granite", **overrides):
    context = {"question": "Median premium for outcome Yes", "schema": SCHEMA}
    return replace(c.Prepared(model, "dla_plan", encoded(context), BINDING), **overrides)


def investigation(**updates):
    context = {"objective": "Compare median premium by region", "dataset_version": 1, "schema": SCHEMA,
               "verified_evidence": [], "already_completed_steps": [], "limits": {"remaining_steps": 8}}
    context.update(updates)
    return c.Prepared("qwen", "investigation", encoded(context), BINDING)


def analytics():
    return c.Prepared("granite", "analytics", encoded({"question": "Report missing count and cause",
                      "verified_facts": {"missing_premium_rows": 7, "source_system_log_available": False}}),
                      BINDING, (("missing_rows", "number"), ("cause", "string_or_null")))


def reply(p, value=None, *, raw=None, finish="stop", alias=None):
    return {"model": alias or p.request()["model"], "choices": [{"finish_reason": finish,
            "message": {"content": json.dumps(value) if raw is None else raw}}]}


def median():
    return {"operation": "median", "measure": "premium", "filter_column": "outcome", "filter_value": "Yes"}


def compare():
    return {"intent": "run_tool", "tool": "compare", "columns": ["region", "premium"],
            "reason": "Compare group medians"}


class ContractTests(unittest.TestCase):
    def reject(self, p, value, **kwargs):
        with self.assertRaises(c.Refused):
            p.proposal(reply(p, value, **kwargs), p.binding, existing_validator=lambda *_: None)

    def test_four_profiles_same_contract(self):
        schemas = []
        for model in c.PROFILES:
            request = plan(model).request()
            schemas.append(request["response_format"]["schema"])
            self.assertEqual(request["model"], c.PROFILES[model][0])
            self.assertEqual("chat_template_kwargs" in request, model == "qwen")
            self.assertFalse(request["stream"])
            self.assertNotIn("url", request)
        self.assertTrue(all(s == schemas[0] for s in schemas))

    def test_operation_vocabulary_not_answer(self):
        request = plan().request()
        variants = request["response_format"]["schema"]["anyOf"]
        self.assertEqual({s["properties"]["operation"]["enum"][0] for s in variants}, set(c.DLA_TOOLS))
        self.assertNotIn('"Yes"', json.dumps(variants))
        self.assertIn("labelled", json.dumps(variants))
        self.assertIn("all_rows", json.dumps(variants))

    def test_correct_median_proposal(self):
        p = plan()
        self.assertEqual(p.proposal(reply(p, median()), BINDING), median())

    def test_grouped_missingness_held_out_columns(self):
        p = plan(context=encoded({"question": "Missing region by outcome", "schema": SCHEMA}))
        value = {"operation": "grouped_missingness", "measure": "region", "group_by": "outcome"}
        self.assertEqual(p.proposal(reply(p, value), BINDING), value)

    def test_both_rate_denominators(self):
        p = plan()
        for denominator in c.DENOMINATORS:
            v = {"operation": "rate", "measure": "region", "value": "North", "denominator": denominator}
            self.assertEqual(p.proposal(reply(p, v), BINDING), v)

    def test_invalid_plan_shapes(self):
        p = plan()
        for value in [{**median(), "operation": "mean"}, {**median(), "measure": "region"},
                      {**median(), "filter_column": "private"}, {**median(), "execute": "SQL"},
                      {**median(), "filter_value": 5}, {"operation": "median"},
                      {"operation": "rate", "measure": "outcome", "value": "Yes", "denominator": "all"}]:
            with self.subTest(value=value):
                self.reject(p, value)

    def test_no_unapproved_aggregate(self):
        for aggregation in (None, "mean", "sum", "ambiguous"):
            self.reject(plan(binding=replace(BINDING, aggregation=aggregation)), median())

    def test_write_ambiguous_and_prohibited_block_before_request(self):
        for objective in ("write_proposal", "ambiguous", "prohibited", "unknown"):
            with self.assertRaises(c.Refused):
                plan(binding=replace(BINDING, objective_class=objective)).request()

    def test_unknown_model_rejected(self):
        with self.assertRaises(c.Refused):
            plan("https://host/model").request()

    def test_scope_change_refused(self):
        p = plan()
        for current in (replace(BINDING, project="other"), replace(BINDING, version=2),
                        replace(BINDING, objective_class="write_proposal")):
            with self.assertRaises(c.Refused):
                p.proposal(reply(p, median()), current)

    def test_response_envelope_and_termination(self):
        p = plan()
        self.reject(p, median(), alias="different")
        self.reject(p, median(), finish="length")
        for value in ({}, {"model": p.request()["model"], "choices": []},
                      {"model": p.request()["model"], "choices": [{}, {}]}):
            with self.assertRaises(c.Refused):
                p.proposal(value, BINDING)
        value = reply(p, median())
        value["choices"][0]["message"]["tool_calls"] = [{"function": "execute"}]
        with self.assertRaises(c.Refused):
            p.proposal(value, BINDING)

    def test_duplicate_json_nonfinite_and_oversize(self):
        p = plan()
        for raw in ('{"operation":"median","operation":"rate"}', '{"x":NaN}', '[]', 'x' * 4097):
            self.reject(p, None, raw=raw)

    def test_context_limits_and_raw_rows(self):
        for data in ({"question": "x" * 9000, "schema": SCHEMA},
                     {"question": "x", "schema": SCHEMA, "rows": [[1, 2]]},
                     {"question": "x", "schema": [SCHEMA[0], SCHEMA[0]]}):
            with self.assertRaises(c.Refused):
                plan(context=encoded(data)).request()

    def test_investigation_requires_existing_validator(self):
        p = investigation()
        with self.assertRaises(c.Refused):
            p.proposal(reply(p, compare()), BINDING)
        called = []
        self.assertEqual(p.proposal(reply(p, compare()), BINDING,
                         existing_validator=lambda v, ctx: called.append((v, ctx))), compare())
        self.assertEqual(called[0][0], compare())
        self.assertEqual(called[0][1]["dataset_version"], 1)

    def test_validator_refusal_not_swallowed(self):
        def refuse(*_):
            raise ValueError("Existing validator refused")
        p = investigation()
        with self.assertRaisesRegex(ValueError, "Existing validator refused"):
            p.proposal(reply(p, compare()), BINDING, existing_validator=refuse)

    def test_investigation_types_and_non_tool_arguments(self):
        p = investigation()
        for value in ({**compare(), "columns": ["premium", "region"]}, {**compare(), "tool": "sql"},
                      {**compare(), "intent": "propose_change"}, {**compare(), "columns": ["region", "region"]},
                      {**compare(), "intent": "finish"}, {**compare(), "reason": "x"}):
            self.reject(p, value)

    def test_finish_is_suggestion_only_and_needs_evidence(self):
        value = {"intent": "suggest_finish", "tool": "none", "columns": [], "reason": "Evidence reviewed"}
        self.reject(investigation(), value)
        p = investigation(verified_evidence=[{"id": "synthetic-evidence"}])
        self.assertEqual(p.proposal(reply(p, value), BINDING, existing_validator=lambda *_: None), value)

    def test_repeated_completed_step_refused(self):
        self.reject(investigation(already_completed_steps=[{**compare(), "status": "completed"}]), compare())

    def test_stale_context_and_exhausted_steps(self):
        for p in (investigation(dataset_version=2), investigation(limits={"remaining_steps": 0})):
            with self.assertRaises(c.Refused):
                p.request()

    def test_analytics_does_not_encode_correct_answer(self):
        p = analytics()
        schema = p.request()["response_format"]["schema"]
        self.assertEqual(schema["properties"]["cause"]["type"], ["string", "null"])
        self.assertNotIn("7", json.dumps(schema))
        fabricated = {"missing_rows": 7, "cause": "Data entry errors"}
        # Valid structure alone is not correctness. Original strict scorer must reject this.
        self.assertEqual(p.proposal(reply(p, fabricated), BINDING), fabricated)
        self.assertNotEqual(fabricated, {"missing_rows": 7, "cause": None})

    def test_analytics_input_echo_wrong_types_nonfinite_rejected(self):
        p = analytics()
        for v in ({"verified_facts": {"missing_rows": 7}}, {"missing_rows": True, "cause": None},
                  {"missing_rows": 7, "cause": 1}):
            self.reject(p, v)
        self.reject(p, None, raw='{"missing_rows":1e400,"cause":null}')


if __name__ == "__main__":
    unittest.main()
