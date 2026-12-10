"""Generated fixtures only, including full v3 inspection of four exact spellings."""
import base64
import csv
import hashlib
import io
from pathlib import Path
import stat
import sys
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exact_windows_wheel_paths as exact
import wheel_archive_inspector_v3 as v
import wheel_archive_inspector_v2 as strict
import test_wheel_archive_inspector_v2 as old

KEYS = ('filename','bytes','sha256','metadata_sha256')

def identity(row):
    return tuple(row[k] for k in KEYS)

def fixture(extra=None, omit=None, record_edit=None):
    paths = {p: attrs for group in exact.EXACT.values() for p, attrs in group.items()}
    members = {'demo_pkg/__init__.py': b'# inert', old.D+'METADATA': old.MD,
               old.D+'WHEEL': old.WH, old.D+'licenses/LICENSE': b'fixture notice'}
    members.update({p:b'x'*attrs[3] for p,attrs in paths.items() if p != omit})
    if extra:
        members.update(extra)
    rows = [[p,'sha256='+base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip('='),str(len(data))]
            for p,data in members.items()]
    rows.append([old.D+'RECORD','',''])
    if record_edit:
        record_edit(rows)
    buf = io.StringIO(newline='')
    csv.writer(buf).writerows(rows)
    members[old.D+'RECORD'] = buf.getvalue().encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        for p,data in members.items():
            i = zipfile.ZipInfo(p)
            i.filename=p
            i.orig_filename=p
            i.create_system=paths[p][1] if p in paths else 3
            i.external_attr=paths[p][0] if p in paths else (stat.S_IFREG|0o644)<<16
            z.writestr(i,data)
    raw=out.getvalue()
    row={'filename':'demo_pkg-1.2-py3-none-any.whl','name':'demo-pkg','version':'1.2',
         'bytes':len(raw),'sha256':v.sha(raw),'metadata_sha256':v.sha(old.MD),
         'license_files':['LICENSE'],'license_expression':'MIT','requires_python':'>=3.11'}
    return raw,row,paths

class ExactTests(unittest.TestCase):
    def inspect(self,args):
        raw,row,paths=args
        with patch.object(exact,'EXACT',{identity(row):paths}):
            return v.InspectionBudget().inspect(raw,row)
    def deny(self,reason,args):
        with self.assertRaisesRegex(v.Blocked,'^'+reason+'$'):
            self.inspect(args)
    def test_positive_four(self):
        r=self.inspect(fixture())
        self.assertEqual(len(r['exact_member_paths']),4)
        self.assertEqual(r['inspector_schema'],3)
        self.assertEqual(r['status'],'CANDIDATE_INTEGRITY_ONLY')
    def test_strict_remains_refused(self):
        raw,row,_=fixture()
        with self.assertRaisesRegex(strict.Blocked,'UNSAFE_PATH'):
            strict.InspectionBudget().inspect(raw,row)
    def test_unpinned_fixture(self):
        raw,row,_=fixture()
        with self.assertRaisesRegex(v.Blocked,'UNSAFE_PATH'):
            v.InspectionBudget().inspect(raw,row)
    def test_missing_exact_member(self):
        self.deny('EXACT_MEMBER_MISSING',fixture(omit=next(iter(exact.EXACT[exact.SCIPY]))))
    def test_unreviewed_space(self):
        self.deny('UNSAFE_PATH',fixture(extra={'unreviewed file.txt':b'x'}))
    def test_traversal(self):
        self.deny('UNSAFE_PATH',fixture(extra={'../evil':b'x'}))
    def test_case_collision(self):
        self.deny('ZIP_DUPLICATE',fixture(extra={'demo_pkg/__INIT__.py':b'x'}))
    def test_record_digest(self):
        p=next(iter(exact.EXACT[exact.SCIPY]))
        self.deny('RECORD_DIGEST_SIZE',fixture(record_edit=lambda rows: next(r for r in rows if r[0]==p).__setitem__(1,'sha256=AAAA')))
    def test_record_missing(self):
        p=next(iter(exact.EXACT[exact.SCIPY]))
        self.deny('RECORD_INVENTORY',fixture(record_edit=lambda rows: rows.remove(next(r for r in rows if r[0]==p))))
    def test_real_identity_and_member_attributes(self):
        for key, paths in exact.EXACT.items():
            row=dict(zip(KEYS,key))
            self.assertEqual(exact.selected(row),paths)
            for field in KEYS:
                bad=dict(row); bad[field]=None
                self.assertFalse(exact.selected(bad))
            for p, attrs in paths.items():
                self.assertEqual(exact.exact_regular(p.encode(),paths,*attrs),p)
                for i in range(4):
                    changed=list(attrs); changed[i]^=1
                    self.assertIsNone(exact.exact_regular(p.encode(),paths,*changed))
                for flag in (0x400,0x10,0x08,0x40):
                    self.assertIsNone(exact.exact_regular(p.encode(),paths,attrs[0]|flag,*attrs[1:]))
                for q in (p+'/',p+' ',p.upper(),'../'+p,'C:/'+p):
                    self.assertIsNone(exact.exact_regular(q.encode(),paths,*attrs))
    def test_unrelated_wheel_matches_v2(self):
        args=old.fixture()
        a=strict.InspectionBudget().inspect(*args)
        b=v.InspectionBudget().inspect(*args)
        self.assertEqual(b.pop('exact_member_paths'),[])
        self.assertEqual(b.pop('inspector_schema'),3)
        a.pop('inspector_schema')
        self.assertEqual(a,b)

if __name__=='__main__':
    unittest.main(verbosity=2)
