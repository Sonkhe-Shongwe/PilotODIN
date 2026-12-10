"""No-network verification of the exact retained manifest and dispatcher."""
import copy
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
import retained_publisher_inspection as d
import exact_windows_wheel_paths as exact
ROOT=Path(__file__).resolve().parent
P=json.loads((ROOT/'python_inputs.PROPOSED.json').read_text(encoding='utf-8'))
E=json.loads((ROOT/'publisher_integrity.RECONCILED.json').read_text(encoding='utf-8'))
class Tests(unittest.TestCase):
    def test_all_42(self):
        i=d.RetainedInspection(P,E)
        self.assertEqual(len(i.by),42)
        self.assertEqual([sum(d.schema(r)==k for r in P['rows']) for k in (2,3,4)],[40,1,1])
    def test_exact_identity_only(self):
        for name,k in [('scipy',3),('setuptools',4)]:
            r=next(x for x in P['rows'] if x['name']==name)
            self.assertEqual(d.schema(r),k)
            for key in d.KEYS:
                self.assertEqual(d.schema(dict(r,**{key:None})),2)
    def test_missing(self):
        e=copy.deepcopy(E);e['rows'].pop()
        with self.assertRaisesRegex(ValueError,'RETAINED_COUNT'):
            d.RetainedInspection(P,e)
    def test_digest_drift(self):
        e=copy.deepcopy(E);e['rows'][0]['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'RETAINED_IDENTITY'):
            d.RetainedInspection(P,e)
    def test_schema_drift(self):
        e=copy.deepcopy(E);e['rows'][0]['inspector_schema']=4
        with self.assertRaisesRegex(ValueError,'RETAINED_IDENTITY'):
            d.RetainedInspection(P,e)
if __name__=='__main__':
    unittest.main(verbosity=2)
