"""Synthetic standard-library checks; no actual runtime or dependency use."""
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from wsl_runtime_install import archive_plan, notice_map, verify_notices, Stop


class ArchiveTests(unittest.TestCase):
    def run_case(self, entries, good=False):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'private'
            raw = io.BytesIO()
            with tarfile.open(fileobj=raw, mode='w:gz') as tar:
                for name, kind, target in entries:
                    m = tarfile.TarInfo(name)
                    m.type = kind
                    if kind == tarfile.REGTYPE:
                        data = target.encode()
                        m.size = len(data)
                        tar.addfile(m, io.BytesIO(data))
                    else:
                        m.linkname = target
                        tar.addfile(m)
            raw.seek(0)
            with tarfile.open(fileobj=raw, mode='r:gz') as tar:
                if not good:
                    with self.assertRaises((Stop, tarfile.FilterError)):
                        archive_plan(tar, dest)
                    self.assertFalse(dest.exists())
                    return
                members, total = archive_plan(tar, dest)
                notices = notice_map(tar, members)
                dest.mkdir(mode=0o700)
                tar.extractall(dest, members=members, filter='data')
                verify_notices(dest, notices)
                self.assertEqual(len(notices), 1)
                self.assertEqual(total, 3)
                (dest / 'python/LICENSE').write_text('changed')
                with self.assertRaises(Stop):
                    verify_notices(dest, notices)

    def test_valid(self):
        self.run_case([('python', tarfile.DIRTYPE, ''), ('python/LICENSE', tarfile.REGTYPE, 'abc'), ('python/link', tarfile.SYMTYPE, 'LICENSE'), ('python/hard', tarfile.LNKTYPE, 'python/LICENSE')], True)

    def test_absolute(self):
        self.run_case([('/python/file', tarfile.REGTYPE, 'x')])

    def test_traversal(self):
        self.run_case([('python/../file', tarfile.REGTYPE, 'x')])

    def test_wrong_root(self):
        self.run_case([('other/file', tarfile.REGTYPE, 'x')])

    def test_duplicate(self):
        self.run_case([('python/file', tarfile.REGTYPE, 'x'), ('python/file', tarfile.REGTYPE, 'y')])

    def test_fifo(self):
        self.run_case([('python/pipe', tarfile.FIFOTYPE, '')])

    def test_escape_link(self):
        self.run_case([('python/link', tarfile.SYMTYPE, '../../outside')])

    def test_absolute_link(self):
        self.run_case([('python/link', tarfile.SYMTYPE, '/etc/passwd')])

    def test_missing_link(self):
        self.run_case([('python/link', tarfile.SYMTYPE, 'missing')])

    def test_link_parent(self):
        self.run_case([('python/real', tarfile.DIRTYPE, ''), ('python/link', tarfile.SYMTYPE, 'real'), ('python/link/file', tarfile.REGTYPE, 'x')])

    def test_wrong_hardlink(self):
        self.run_case([('python/dir', tarfile.DIRTYPE, ''), ('python/link', tarfile.LNKTYPE, 'python/dir')])


if __name__ == '__main__':
    unittest.main()
