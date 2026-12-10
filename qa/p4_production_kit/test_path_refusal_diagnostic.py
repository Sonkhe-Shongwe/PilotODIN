"""Synthetic diagnostic instrumentation checks, not actual wheel or inspector tests."""
import hashlib
import types
import unittest
from unittest.mock import patch
import path_refusal_diagnostic as d

class B(ValueError): pass
raw=b'fixture'; row={'filename':'fixture.whl','bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
class Checks(unittest.TestCase):
 def fixture(self,reason=None,where='name',value=b'bad/..'):
  m=types.SimpleNamespace(Blocked=B)
  def name(v):
   if reason: raise B(reason)
   return v
  def classify(v,a):
   if where=='classify' and reason: raise B(reason)
   return m.name(v)
  class Budget:
   def inspect(self,r,x):
    if where=='record': m.name(value)
    else: m.classify_entry(value,0)
    return {'status':'CANDIDATE_INTEGRITY_ONLY'}
  m.name=name;m.classify_entry=classify;m.InspectionBudget=Budget
  with patch.dict(d.PINS,{'fixture.whl':(len(raw),row['sha256'])},clear=True): result=d.observe(m,raw,row)
  self.assertIs(m.name,name);self.assertIs(m.classify_entry,classify)
  return result
 def test_name(self): self.assertEqual(self.fixture('UNSAFE_PATH')['path']['prefix_hex'],b'bad/..'.hex())
 def test_classify(self): self.assertEqual(self.fixture('UNSAFE_PATH','classify')['path']['origin'],'classify_entry')
 def test_record(self): self.assertEqual(self.fixture('UNSAFE_PATH','record','é')['path']['prefix_hex'],'é'.encode().hex())
 def test_other(self): self.assertIsNone(self.fixture('ZIP_SYMLINK')['path'])
 def test_pass(self): self.assertEqual(self.fixture()['status'],'PASS')
 def test_pin(self):
  with self.assertRaisesRegex(ValueError,'DIAGNOSTIC_INPUT_IDENTITY'): d.observe(None,raw,row)
 def test_bounded(self): self.assertTrue(d.describe(b'a'*4097,'x')['truncated']);self.assertEqual(len(d.describe(b'a'*4097,'x')['prefix_hex']),8192)
 def test_encoding(self): self.assertEqual(d.describe(b'\xff','x')['prefix_hex'],'ff')
if __name__=='__main__':
 unittest.main(verbosity=2)
