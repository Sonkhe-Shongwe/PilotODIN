"""Private candidate only: pin the exact locked scikit-learn OpenMP member.
A matching hash is not redistribution permission or native compatibility proof.
"""
import hashlib
from pathlib import Path, PureWindowsPath
import struct
import sys

MEMBER = "Lib/site-packages/sklearn/.libs/vcomp140.dll"
BYTES = 212920
SHA256 = "95d4ce4a6802d1e18b5e0e1722cc30ea72ca7e033f83828f05c0b7b993fe7cbf"
MARKER = "PILOT_LOCKED_OPENMP_SOURCE " + SHA256


def require(ok, code):
    if not ok:
        raise ValueError(code)


def identity(path):
    require(path.is_file() and not path.is_symlink() and path.resolve(strict=True) == path,
            "OPENMP_SOURCE_PATH")
    require(path.stat().st_size == BYTES, "OPENMP_SOURCE_SIZE")
    with path.open("rb") as stream:
        body = stream.read(BYTES + 1)
    require(len(body) == BYTES and hashlib.sha256(body).hexdigest() == SHA256,
            "OPENMP_SOURCE_HASH")
    require(body[:2] == b"MZ", "OPENMP_SOURCE_PE")
    offset = struct.unpack_from("<I", body, 60)[0]
    require(64 <= offset <= len(body) - 26 and body[offset:offset+4] == b"PE\0\0"
            and struct.unpack_from("<H", body, offset+4)[0] == 0x8664
            and struct.unpack_from("<H", body, offset+22)[0] & 0x2000
            and struct.unpack_from("<H", body, offset+24)[0] == 0x20b,
            "OPENMP_SOURCE_X64_DLL")
    return {"bytes": BYTES, "sha256": SHA256}


def select_root(rows, root):
    """Replace exactly one root BINARY entry; refuse other OpenMP identities."""
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root,
            "OPENMP_ENVIRONMENT_ROOT")
    member = root / MEMBER
    identity(member)
    out, count = [], 0
    for row in rows:
        require(isinstance(row, (list, tuple)) and len(row) == 3
                and all(isinstance(x, str) for x in row), "OPENMP_TOC_SHAPE")
        dest, source, kind = row
        if PureWindowsPath(dest).name.casefold() != "vcomp140.dll":
            out.append(row)
            continue
        require(kind == "BINARY" and PureWindowsPath(source).name.casefold() == "vcomp140.dll",
                "OPENMP_TOC_KIND")
        if dest.casefold() == "vcomp140.dll":
            count += 1
            out.append((dest, str(member), kind))
        else:
            require(dest.replace("\\", "/").casefold() == "sklearn/.libs/vcomp140.dll"
                    and Path(source) == member, "OPENMP_NESTED_IDENTITY")
            out.append(row)
    require(count == 1, "OPENMP_ROOT_COUNT")
    return out


def select_installed(rows):
    require(sys.platform == "win32" and sys.prefix != sys.base_prefix,
            "OPENMP_PRIVATE_WINDOWS_VENV")
    return select_root(rows, Path(sys.prefix))


def verify_frozen_assets(assets):
    rows = [r for r in assets if PureWindowsPath(r["path"]).name.casefold() == "vcomp140.dll"]
    root = [r for r in rows if r["path"].casefold() == "vcomp140.dll"]
    require(len(root) == 1, "OPENMP_FROZEN_ROOT_COUNT")
    require(len(rows) <= 2 and len({r["path"].replace("\\", "/").casefold() for r in rows}) == len(rows),
            "OPENMP_FROZEN_DUPLICATE")
    for row in rows:
        require(row["path"].replace("\\", "/").casefold() in ("vcomp140.dll", "sklearn/.libs/vcomp140.dll")
                and row["bytes"] == BYTES and row["sha256"] == SHA256,
                "OPENMP_FROZEN_IDENTITY")
    return {"bytes": BYTES, "sha256": SHA256, "redistribution_admitted": False}


def self_test():
    import tempfile
    import unittest
    from unittest.mock import patch

    class Tests(unittest.TestCase):
        def setUp(self):
            self.temp = tempfile.TemporaryDirectory()
            self.addCleanup(self.temp.cleanup)
            self.root = Path(self.temp.name).resolve()
            self.member = self.root / MEMBER
            self.member.parent.mkdir(parents=True)
            body = bytearray(128)
            body[:2] = b"MZ"
            struct.pack_into("<I", body, 60, 64)
            body[64:68] = b"PE\0\0"
            struct.pack_into("<H", body, 68, 0x8664)
            struct.pack_into("<H", body, 86, 0x2000)
            struct.pack_into("<H", body, 88, 0x20b)
            self.body = bytes(body)
            self.member.write_bytes(self.body)
            self.size = len(body)
            self.sha = hashlib.sha256(body).hexdigest()
            self.addCleanup(patch.stopall)
            patch.dict(globals(), {"BYTES": self.size, "SHA256": self.sha}).start()
            self.row = ("VCOMP140.DLL", "C:/host/vcomp140.dll", "BINARY")
        def test_root_replaced_only(self):
            other = ("unrelated.dll", "C:/host/unrelated.dll", "BINARY")
            nested = ("sklearn/.libs/vcomp140.dll", str(self.member), "BINARY")
            self.assertEqual(select_root([other, self.row, nested], self.root),
                             [other, (self.row[0], str(self.member), "BINARY"), nested])
        def test_missing_and_duplicate_root(self):
            for rows in ([], [self.row, self.row]):
                with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "OPENMP_ROOT_COUNT"):
                    select_root(rows, self.root)
        def test_wrong_source_hash(self):
            self.member.write_bytes(b"X" + self.body[1:])
            with self.assertRaisesRegex(ValueError, "OPENMP_SOURCE_HASH"):
                select_root([self.row], self.root)
        def test_wrong_machine(self):
            body = bytearray(self.body)
            struct.pack_into("<H", body, 68, 0x14c)
            self.member.write_bytes(body)
            with patch.dict(globals(), {"SHA256": hashlib.sha256(body).hexdigest()}), self.assertRaisesRegex(ValueError, "OPENMP_SOURCE_X64_DLL"):
                select_root([self.row], self.root)
        def test_wrong_type_and_nested_source(self):
            for row in (("vcomp140.dll", "C:/host/vcomp140.dll", "DATA"),
                        ("other/vcomp140.dll", str(self.member), "BINARY"),
                        ("sklearn/.libs/vcomp140.dll", "C:/host/vcomp140.dll", "BINARY")):
                with self.subTest(row=row), self.assertRaises(ValueError):
                    select_root([self.row, row], self.root)
        def test_frozen_hash_and_scope(self):
            valid = {"path": "vcomp140.dll", "bytes": self.size, "sha256": self.sha}
            self.assertFalse(verify_frozen_assets([valid])["redistribution_admitted"])
            for rows in ([], [valid, valid], [{**valid, "sha256": "0"*64}],
                         [valid, {**valid, "path": "other/vcomp140.dll"}]):
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    verify_frozen_assets(rows)
        def test_symlink_refused(self):
            target = self.root / "target.dll"
            self.member.rename(target)
            try:
                self.member.symlink_to(target)
            except OSError:
                self.skipTest("symlink unavailable")
            with self.assertRaisesRegex(ValueError, "OPENMP_SOURCE_PATH"):
                select_root([self.row], self.root)
        def test_host_refused(self):
            with patch.object(sys, "platform", "linux"), self.assertRaisesRegex(ValueError, "OPENMP_PRIVATE_WINDOWS_VENV"):
                select_installed([self.row])

    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    require(result.wasSuccessful() and not result.skipped, "OPENMP_FIXTURES_FAILED_OR_SKIPPED")
    print("PILOT_LOCKED_OPENMP_FIXTURES_PASS", result.testsRun, flush=True)


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        raise SystemExit("STOP: exact synthetic fixture mode required")
    self_test()
