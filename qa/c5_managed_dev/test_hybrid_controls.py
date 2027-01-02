"""Pure tests for C5-HDP-01 helpers, no external IO."""
import unittest
from qa.c5_managed_dev.hybrid_controls import (
    independent_profile, pillow_first, transport_fields, observation_line)


class HybridControls(unittest.TestCase):
    def test_independent_platforms_and_refusals(self):
        profiles = [{'id': n+'-x64-cp311-source-test'} for n in ('windows','linux')]
        for p in profiles:
            independent_profile(profiles, p, None)
            with self.assertRaises(ValueError):
                independent_profile(profiles, p, {})
        for pp, p in ((profiles[::-1],profiles[0]), (profiles,{}), (profiles[:1],profiles[0])):
            with self.assertRaises(ValueError):
                independent_profile(pp, p, None)

    def test_pillow_first_exact_set(self):
        rows = [{'name': n} for n in ('pytest','pillow','pluggy')]
        a, b = pillow_first(rows)
        self.assertEqual(a+b, [rows[1],rows[0],rows[2]])
        self.assertEqual(rows[1]['name'], 'pillow')
        for bad in (rows[:1], rows+[rows[1]]):
            with self.assertRaises(ValueError):
                pillow_first(bad)

    def test_numeric_diagnostics_and_secrecy(self):
        raw = b'302\nhttps://example.invalid/?secret=CANARY\n4017\n4017'
        self.assertEqual(transport_fields(raw), (raw.rsplit(b'\n',2)[0],302,4017,4017))
        self.assertEqual(observation_line(raw,0), 'C5_HDP_PILLOW_TRANSFER 0 302 4017 4017')
        self.assertEqual(observation_line(b'200\n\n0\n8000000',63), 'C5_HDP_PILLOW_TRANSFER 63 200 8000000 0')
        self.assertEqual(observation_line(b'200\r\n\r\n7323162\r\n7323162',0), 'C5_HDP_PILLOW_TRANSFER 0 200 7323162 7323162')
        for bad in (b'000\n\n0\n', b'200\n\n0\nCANARY', b'200\n\n0\n'+b'9'*19, b'bad', b'x'*16500):
            self.assertIn('UNKNOWN', observation_line(bad,63))
            self.assertNotIn('CANARY', observation_line(bad,63))
        with self.assertRaises(ValueError):
            observation_line(raw, '63')
