"""Synthetic fixtures only; real wheel identity is never patched in the driver."""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import setuptools_distinfo_policy as p
import exact_windows_wheel_paths as exact
import wheel_archive_inspector_v3 as old
import wheel_archive_inspector_v4 as v
import test_wheel_archive_inspector_v2 as fixtures

D=fixtures.D.rstrip('/')
V='setuptools/_vendor/demo-1.2.dist-info/METADATA'
R=dict(zip(p.KEYS,exact.SETUPTOOLS))
C={D+'/'+x for x in ('METADATA','RECORD','WHEEL')}

class Tests(unittest.TestCase):
    def test_positive_inventory(self):
        result=p.inventory(C|{V},D)
        self.assertEqual(result['nested'],[V])
        self.assertTrue(p.allowed(result,R))
    def test_wrong_identity(self):
        for k in p.KEYS:
            self.assertFalse(p.allowed(p.inventory(C|{V},D),dict(R,**{k:None})))
    def test_wrong_scope(self):
        for x in ('other/_vendor/demo-1.2.dist-info/METADATA',
                  'setuptools/not_vendor/demo-1.2.dist-info/METADATA',
                  'setuptools/_vendor/deep/demo-1.2.dist-info/METADATA',
                  'setuptools/_vendor/demo-1.2.dist-info/other-1.dist-info/METADATA'):
            self.assertFalse(p.allowed(p.inventory(C|{x},D),R))
    def test_foreign_and_missing(self):
        self.assertFalse(p.allowed(p.inventory(C|{'foreign-1.dist-info/METADATA',V},D),R))
        self.assertFalse(p.allowed(p.inventory((C- {D+'/WHEEL'})|{V},D),R))
    def test_bounded(self):
        with patch.object(p,'MAX_CONFLICTS',0):
            result=p.inventory(C|{V},D)
            self.assertFalse(result['complete'])
            self.assertEqual(result['nested_count'],1)
            self.assertFalse(p.allowed(result,R))
    def test_full_fixture(self):
        args=fixtures.fixture(changes={V:b'Name: demo\nVersion: 1.2\n'})
        with self.assertRaisesRegex(old.Blocked,'DIST_INFO_IDENTITY'):
            old.InspectionBudget().inspect(*args)
        with self.assertRaisesRegex(v.Blocked,'DIST_INFO_IDENTITY'):
            v.InspectionBudget().inspect(*args)
        with patch.object(p,'bound',return_value=True):
            result=v.InspectionBudget().inspect(*args)
        self.assertEqual(result['dist_info_inventory']['nested'],[V])
        self.assertEqual(result['inspector_schema'],4)
    def test_outer_record_integrity(self):
        def bad(rows):
            next(x for x in rows if x[0]==V)[1]='sha256=AAAA'
        with patch.object(p,'bound',return_value=True):
            with self.assertRaisesRegex(v.Blocked,'RECORD_DIGEST_SIZE'):
                v.InspectionBudget().inspect(*fixtures.fixture(changes={V:b'x'},record_edit=bad))
    def test_foreign_refused_full(self):
        with patch.object(p,'bound',return_value=True):
            with self.assertRaisesRegex(v.Blocked,'DIST_INFO_IDENTITY'):
                v.InspectionBudget().inspect(*fixtures.fixture(changes={V:b'x','foreign-1.dist-info/METADATA':b'x'}))
    def test_unrelated_receipt(self):
        args=fixtures.fixture()
        a=old.InspectionBudget().inspect(*args)
        b=v.InspectionBudget().inspect(*args)
        self.assertEqual(b.pop('dist_info_inventory')['nested_count'],0)
        self.assertEqual(b.pop('inspector_schema'),4)
        a.pop('inspector_schema')
        self.assertEqual(a,b)

if __name__=='__main__':
    unittest.main(verbosity=2)
