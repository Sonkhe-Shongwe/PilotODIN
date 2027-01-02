import unittest, json
from diagnostic_capture import extract, MAX_INPUT, MAX_LINES, MAX_CHARS
class Tests(unittest.TestCase):
    def test_lost_early_error(self):
        raw=('Installing 1/20 brotli:x64-windows\nBuilding openjpeg:pilotodin-x64-windows\nCMake Error: patch failed\n'+'noise\n'*100+'error: building openjpeg:pilotodin-x64-windows failed with: BUILD_FAILED\n'+'Traceback (most recent call last):\n'+'wrapper\n'*15).encode()
        self.assertNotIn(b'CMake Error', b'\n'.join(raw.splitlines()[-15:]))
        r=extract(raw); self.assertEqual(r['first_candidate_line'],3);self.assertIn('openjpeg:pilotodin-x64-windows',r['failed_ports']); self.assertTrue(any('CMake Error' in x['text'] for x in r['lines']))
    def test_no_error(self):
        r=extract(b'Installing 1/2 brotli:x64-windows\nTraceback (most recent call last):\nsubprocess.CalledProcessError: Command returned 1');self.assertIsNone(r['first_candidate_line']); self.assertEqual(r['root_cause'],'UNDETERMINED')
    def test_redaction(self):
        r=extract(b'error: https://user:password@example.com/a?token=secret ghp_abc123 password=secret D:\\private\\file /home/private/name Bearer abc123\n'); t=json.dumps(r);self.assertNotIn('example.com',t);self.assertNotIn('abc123',t);self.assertNotIn('secret',t);self.assertNotIn('private',t)
    def test_output_cap(self):
        r=extract(('error: '+'x'*1000+'\n').encode()*300);self.assertLessEqual(len(r['lines']),MAX_LINES);self.assertTrue(all(len(x['text'])<=MAX_CHARS for x in r['lines']));self.assertEqual(r['first_candidate_line'],1)
    def test_input_cap(self):
        with self.assertRaisesRegex(ValueError,'DIAGNOSTIC_INPUT_CAP'):extract(b'x'*(MAX_INPUT+1))
    def test_empty(self): self.assertEqual(extract(b'')['lines'],[])
    def test_decode(self): self.assertIn('\ufffd',extract(b'error: \xff')['lines'][0]['text'])
    def test_dedup_ports(self): self.assertEqual(extract(b'error: building libpng:x64-windows failed\nerror: building libpng:x64-windows failed\n')['failed_ports'],['libpng:x64-windows'])
    def test_control_chars(self): self.assertNotIn('\x1b',extract(b'\x1b[31merror: failure\x1b[0m')['lines'][0]['text'])
    def test_false_causal_claim(self): self.assertEqual(extract(b'error: building libpng:x64-windows failed')['root_cause'],'UNDETERMINED')
if __name__=='__main__': unittest.main(verbosity=2)
