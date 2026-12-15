"""Offline controls; no downloads or owner access."""
import hashlib
import io
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock

import wsl_bootstrap as b


class Body(io.BytesIO):
    status=200
    def __init__(self, data, length=None):
        super().__init__(data)
        self.headers={'Content-Length':str(len(data) if length is None else length)}


class Controls(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.cache=b.private_dir(self.root/'cache')
        self.attempts=b.private_dir(self.root/'attempts')
        self.data=b'generated body'
        self.row={'filename':'example.whl','bytes':len(self.data),'sha256':hashlib.sha256(self.data).hexdigest(),'url':'https://files.pythonhosted.org/example.whl'}

    def acquire(self, body, **kwargs):
        opener=Mock()
        opener.open.return_value=body
        self.factory=Mock(return_value=opener)
        return b.acquire(self.cache,self.attempts,self.row,time.monotonic()+60,opener_factory=self.factory,**kwargs)

    def test_success_and_reuse(self):
        path,new=self.acquire(Body(self.data))
        self.assertTrue(new)
        self.assertEqual(path.read_bytes(),self.data)
        self.assertEqual(self.acquire(Body(b'wrong')),(path,False))
        self.factory.assert_not_called()

    def test_short_body_no_replay(self):
        with self.assertRaisesRegex(b.Stop,'BODY_SHORT'):
            self.acquire(Body(b'short',len(self.data)))
        with self.assertRaisesRegex(b.Stop,'NO_REPLAY'):
            self.acquire(Body(self.data))
        self.factory.assert_not_called()

    def test_extra_body_refused(self):
        with self.assertRaisesRegex(b.Stop,'BODY_EXCESS'):
            self.acquire(Body(self.data+b'x',len(self.data)))
        self.assertFalse((self.cache/self.row['filename']).exists())

    def test_wrong_digest_refused(self):
        with self.assertRaisesRegex(b.Stop,'BODY_HASH'):
            self.acquire(Body(b'x'*len(self.data)))
        self.assertFalse((self.cache/self.row['filename']).exists())

    def test_bad_cached_body_refused(self):
        (self.cache/self.row['filename']).write_bytes(b'x'*len(self.data))
        with self.assertRaisesRegex(b.Stop,'BODY_HASH'):
            self.acquire(Body(self.data))
        self.factory.assert_not_called()

    def test_redirect_scope(self):
        for url in ('http://release-assets.githubusercontent.com/a','https://example.com/a','https://release-assets.githubusercontent.com.evil/a'):
            with self.assertRaisesRegex(b.Stop,'REDIRECT_REFUSED'):
                b.Redirect(True).redirect_request(None,None,302,'',{},url)
        with self.assertRaisesRegex(b.Stop,'REDIRECT_REFUSED'):
            b.Redirect(False).redirect_request(None,None,302,'',{},'https://release-assets.githubusercontent.com/a')
        redirect=b.Redirect(True)
        redirect.count=1
        with self.assertRaisesRegex(b.Stop,'REDIRECT_REFUSED'):
            redirect.redirect_request(None,None,302,'',{},'https://release-assets.githubusercontent.com/a')

    def test_path_escape(self):
        self.row['filename']='../outside'
        with self.assertRaisesRegex(b.Stop,'ARCHIVE_NAME'):
            self.acquire(Body(self.data))
        self.factory.assert_not_called()

    def test_symlink_refused(self):
        outside=self.root/'outside'
        outside.write_bytes(self.data)
        (self.cache/self.row['filename']).symlink_to(outside)
        with self.assertRaisesRegex(b.Stop,'FILE_TYPE'):
            self.acquire(Body(self.data))
        self.assertEqual(outside.read_bytes(),self.data)

    def test_source_identity(self):
        path=self.root/'pin.txt'
        path.write_bytes(b'example\r\n')
        self.assertEqual(b.checked_source(self.root,'pin.txt',b.blob(b'example\n')),b'example\n')
        with self.assertRaisesRegex(b.Stop,'SOURCE_PIN'):
            b.checked_source(self.root,'pin.txt','0'*40)

    def test_unsafe_directory(self):
        path=self.root/'unsafe'
        path.mkdir(mode=0o755)
        with self.assertRaisesRegex(b.Stop,'PRIVATE_DIRECTORY'):
            b.private_dir(path)


if __name__=='__main__':
    unittest.main()
