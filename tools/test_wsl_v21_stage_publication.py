import hashlib
import json
from pathlib import Path
import os
import tempfile
import unittest
from wsl_transaction_stage import copy_verified, verified_paths, check_preinstall, check_notice_binding
from wsl_receipt_publication import Journal, publish, receipt_body, OP


class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data = b'fixture archive'
        self.row = {'package':'fixture','filename':'pool/main/f/fixture/fixture.deb','bytes':len(self.data),'sha256':hashlib.sha256(self.data).hexdigest()}
        self.src = self.root/'source'; self.src.write_bytes(self.data)
        self.folder = self.root/'stage'; self.folder.mkdir(mode=0o700)
        self.target = self.folder/'fixture.deb'
        self.receipt = dict(operation=OP,status='PASS_ARCHIVES_STAGED_NOTICE_REVIEW_PENDING',package_count=60,archive_bytes=91443642,retained_original=5,receipt_sha256='a'*64,acceptance_credit=0)

    def tearDown(self): self.tmp.cleanup()

    def test_copy(self):
        copy_verified(self.src,self.target,self.row,os.getuid())
        self.assertEqual(verified_paths(self.folder,[self.row],os.getuid()),[str(self.target)])

    def test_copy_corrupt(self):
        self.src.write_bytes(b'x'*len(self.data))
        with self.assertRaisesRegex(ValueError,'SOURCE_HASH'): copy_verified(self.src,self.target,self.row,os.getuid())

    def test_symlink(self):
        link=self.root/'link'; link.symlink_to(self.src)
        with self.assertRaises(OSError): copy_verified(link,self.target,self.row,os.getuid())

    def test_no_overwrite(self):
        self.target.write_bytes(b'original')
        with self.assertRaises(FileExistsError): copy_verified(self.src,self.target,self.row,os.getuid())
        self.assertEqual(self.target.read_bytes(),b'original')

    def test_extra(self):
        copy_verified(self.src,self.target,self.row,os.getuid()); (self.folder/'extra').touch()
        with self.assertRaisesRegex(ValueError,'STAGE_SET'): verified_paths(self.folder,[self.row],os.getuid())

    def test_preinstall(self):
        self.assertEqual(check_preinstall('/a.deb\n/b.deb\n',['/a.deb','/b.deb']),2)
        for bad in ('/a.deb\n','/a.deb\n/a.deb\n','/a.deb\n/c.deb\n'):
            with self.assertRaisesRegex(ValueError,'PREINSTALL_SET'): check_preinstall(bad,['/a.deb','/b.deb'])

    def test_notice(self):
        raw=json.dumps({'status':'PASS_PRIVATE_INTERNAL_DEVELOPMENT_ONLY','package_hashes':{'fixture':self.row['sha256']}}).encode()
        self.assertTrue(check_notice_binding(raw,hashlib.sha256(raw).hexdigest(),[self.row]))
        with self.assertRaisesRegex(ValueError,'NOTICE_BINDING'): check_notice_binding(raw,'0'*64,[self.row])
        with self.assertRaisesRegex(ValueError,'NOTICE_PACKAGE_SET'): check_notice_binding(raw,hashlib.sha256(raw).hexdigest(),[])

    def test_schema(self):
        with self.assertRaisesRegex(ValueError,'RECEIPT_FIELDS'): receipt_body(dict(self.receipt,private_path='/home/private'))
        with self.assertRaisesRegex(ValueError,'RECEIPT_SCOPE'): receipt_body(dict(self.receipt,acceptance_credit=True))

    def test_publish(self):
        j=Journal(self.root/'journal',self.receipt); self.addCleanup(j.close)
        remote={}; calls=[]
        def post(body): calls.append(body); remote[body]=7; return 7
        self.assertEqual(publish(j,remote.get,post),7)
        self.assertEqual(publish(j,remote.get,post),7)
        self.assertEqual(len(calls),1)

    def test_lost_response(self):
        j=Journal(self.root/'journal',self.receipt); self.addCleanup(j.close)
        remote={}
        def post(body): remote[body]=8; raise TimeoutError()
        with self.assertRaises(TimeoutError): publish(j,remote.get,post)
        self.assertEqual(publish(j,remote.get,lambda _:self.fail('POST replay')),8)

    def test_unknown_response(self):
        j=Journal(self.root/'journal',self.receipt); self.addCleanup(j.close)
        def post(body): raise TimeoutError()
        with self.assertRaises(TimeoutError): publish(j,lambda _:None,post)
        with self.assertRaisesRegex(ValueError,'PUBLICATION_UNCERTAIN_NO_REPLAY'): publish(j,lambda _:None,lambda _:self.fail('POST replay'))

if __name__ == '__main__': unittest.main(verbosity=2)
