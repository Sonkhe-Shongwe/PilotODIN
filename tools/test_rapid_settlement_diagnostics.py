"""Pure regression for redacted evidence and existing outer log transport."""
import contextlib
import hashlib
import io
import json
import re
import unittest

from rapid_native_settlement import await_stage_settlement
from rapid_settlement_diagnostics import SettlementDiagnostics, engine_marker

# Exact retained prefix expression from the pinned outer binding.
OUTER = r"^(PILLOW_(?:HOST|RESULT|ENGINE|SETTLEMENT)|FRONTEND_(?:RESULT|DIST|SETTLEMENT)|M01_(?:HOST_ADMISSION_PASS|RUNTIME_QUALIFICATION|SETTLEMENT|RUNTIME_SAME_JOB_HANDOFF_READY)|RAPID_SMOKE_)"
SCOPE = 'PINNED_PILLOW_NATIVE_BUILD'


class SettlementEvidence(unittest.TestCase):
    def stage(self, rows, callback=None):
        tick = [0.0]
        calls = [0]
        def sample():
            i = calls[0]; calls[0] += 1
            return rows[min(i, len(rows)-1)]
        def pause(seconds):
            tick[0] += seconds
        return await_stage_settlement({1: ('1', 'base.exe')}, sample,
            clock=lambda: tick[0], pause=pause, on_refusal=callback)

    def test_role_counts_and_lifetime(self):
        d = SettlementDiagnostics({1: ('1', 'base.exe')})
        observer = (2, ('2', 'wmiprvse.exe'))
        unknown = (3, ('3', 'private-name.exe'))
        recycled = (1, ('4', 'base.exe'))
        d.observe({observer, unknown})
        d.observe({observer, recycled})
        d.observe({observer})
        s = d.summary()
        self.assertEqual(s['observedByBucket'], {'observer_host': 1, 'other': 2})
        self.assertEqual(s['lastByBucket'], {'observer_host': 1})
        self.assertEqual(s['longestConsecutiveSamplesByBucket'], {'observer_host': 3, 'other': 1})
        self.assertEqual(s['recycledPidIdentities'], 1)
        self.assertNotIn('private-name.exe', json.dumps(s))
        self.assertNotIn('wmiprvse.exe', json.dumps(s))

    def test_persistent_survivor_still_refused(self):
        seen = []
        with self.assertRaisesRegex(RuntimeError, '^SETTLEMENT_STAGE_NATURAL_DRAIN_TIMEOUT$'):
            self.stage([{1: ('1', 'base.exe'), 2: ('2', 'conhost.exe')}], seen.append)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0]['lastByBucket'], {'console_host': 1})
        self.assertEqual(seen[0]['longestConsecutiveSamplesByBucket'], {'console_host': 60})
        self.assertEqual(seen[0]['cleanSamples'], 0)

    def test_recycled_pid_still_refused(self):
        seen = []
        with self.assertRaisesRegex(RuntimeError, 'NATURAL_DRAIN_TIMEOUT'):
            self.stage([{1: ('2', 'base.exe')}], seen.append)
        self.assertEqual(seen[0]['recycledPidIdentities'], 1)

    def test_transient_clean_samples_unchanged(self):
        base = {1: ('1', 'base.exe')}
        extra = {**base, 2: ('2', 'python.exe')}
        seen = []
        self.assertEqual(self.stage([extra, base, base], seen.append),
            {'samples': 3, 'cleanSamples': 2, 'transientIdentities': 1, 'survivors': 0})
        self.assertEqual(seen, [])

    def test_failed_diagnostic_cannot_replace_refusal(self):
        def fail(_):
            raise ValueError('diagnostic failed')
        with self.assertRaisesRegex(RuntimeError, '^SETTLEMENT_STAGE_NATURAL_DRAIN_TIMEOUT$'):
            self.stage([{1: ('2', 'base.exe')}], fail)

    def test_outer_component_refusal_carries_redacted_stage_evidence(self):
        from unittest.mock import patch
        from rapid_owned_cargo import sample_component_settlement
        import rapid_native_settlement as settlement
        base={1:('1','base.exe')}
        rows=iter([base]+[{**base,2:('2','node.exe'),3:('3','private-name.exe')}]*60)
        ticks=[0.0]
        def pause(seconds): ticks[0]+=seconds
        def await_test(before, sample, *, on_refusal):
            self.assertEqual(before,base)
            return await_stage_settlement(before,sample,clock=lambda:ticks[0],
                pause=pause,on_refusal=on_refusal)
        out=io.StringIO()
        actions=[]
        with patch.object(settlement,'await_stage_settlement',side_effect=await_test):
            with contextlib.redirect_stdout(out):
                with self.assertRaisesRegex(RuntimeError,'^SETTLEMENT_STAGE_NATURAL_DRAIN_TIMEOUT$'):
                    sample_component_settlement('frontend',lambda:actions.append(1),lambda:next(rows))
        self.assertEqual(actions,[1])
        lines=out.getvalue().splitlines()
        self.assertEqual(len(lines),2)
        self.assertTrue(lines[1].startswith('RAPID_BUILD_STAGE_SETTLEMENT_REFUSED '))
        evidence=json.loads(lines[1].split(' ',1)[1])
        self.assertEqual(evidence['stage'],'frontend')
        self.assertEqual(evidence['cleanSamples'],0)
        self.assertEqual(evidence['lastByBucket'],{'frontend_tool':1,'other':1})
        self.assertEqual(evidence['longestConsecutiveSamplesByBucket'],{'frontend_tool':60,'other':60})
        self.assertNotIn('private-name.exe',lines[1])
        self.assertNotIn('node.exe',lines[1])

    def test_outer_component_positive_guard_preserves_value_and_samples(self):
        from unittest.mock import patch
        from rapid_owned_cargo import sample_component_settlement
        import rapid_native_settlement as settlement
        base={1:('1','base.exe')}
        rows=iter([base,base,base])
        value=object()
        def await_test(before, sample, *, on_refusal):
            tick=[0.0]
            return await_stage_settlement(before,sample,clock=lambda:tick[0],
                pause=lambda seconds:tick.__setitem__(0,tick[0]+seconds),on_refusal=on_refusal)
        with patch.object(settlement,'await_stage_settlement',side_effect=await_test):
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertIs(sample_component_settlement('frontend',lambda:value,lambda:next(rows)),value)
        self.assertTrue(out.getvalue().startswith('RAPID_BUILD_STAGE_SETTLED '))
        self.assertNotIn('REFUSED',out.getvalue())
        with self.assertRaises(StopIteration):next(rows)

    def test_marker_transport_preserves_exact_json(self):
        payload = {'scope': SCOPE, 'rootExit': 0, 'proof': {'sha256': 'a'*64, 'bytes': 100}}
        for event in ('ROOT_COMPLETION', 'OUTPUT_VERIFIED', 'OWNED_DRAIN', 'IMAGE_OBSERVATIONS',
                      'STAGE_SETTLEMENT_REFUSED'):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                engine_marker(SCOPE, event, payload)
            rows = out.getvalue().splitlines()
            self.assertEqual(len(rows), 2)
            self.assertTrue(rows[0].startswith('RAPID_ENGINE_' + event + ' '))
            forwarded = [line[:3000] for line in rows if re.match(OUTER, line)]
            self.assertEqual(len(forwarded), 1)
            self.assertEqual(json.loads(forwarded[0].split(' ', 1)[1]), payload)

    def test_non_product_fixture_marker_unchanged(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            engine_marker('TINY_MANAGED_C_FIXTURE', 'ROOT_COMPLETION', {'rootExit': 0})
        self.assertEqual(out.getvalue().splitlines(), ['RAPID_ENGINE_ROOT_COMPLETION {"rootExit": 0}'])

    def test_oversize_is_explicit_not_truncated(self):
        payload = {'large': 'x'*4000}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            engine_marker(SCOPE, 'OUTPUT_VERIFIED', payload)
        forwarded = [line[:3000] for line in out.getvalue().splitlines() if re.match(OUTER, line)]
        self.assertEqual(len(forwarded), 1)
        self.assertTrue(forwarded[0].startswith('PILLOW_ENGINE_OUTPUT_VERIFIED_OVERSIZE '))
        raw = json.dumps(payload, sort_keys=True).encode('utf-8')
        self.assertEqual(json.loads(forwarded[0].split(' ', 1)[1]),
            {'payloadBytes': len(raw), 'payloadSha256': hashlib.sha256(raw).hexdigest(),
             'exactPayloadForwarded': False})


if __name__ == '__main__':
    unittest.main(verbosity=2)
