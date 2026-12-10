"""Focused regression of the actual metadata comparator, no product workspace access."""
import ast
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "backend/dataset_publication.py"
node = next(n for n in ast.parse(SOURCE.read_text(encoding="utf-8")).body
            if isinstance(n, ast.FunctionDef) and n.name == "_same_bytes_metadata")
namespace = {"os": os}
exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
compare = namespace["_same_bytes_metadata"]


class MetadataRegression(unittest.TestCase):
    def test_platform_and_domain_matrix(self):
        base = dict(st_dev=1, st_ino=2, st_size=42, st_mtime_ns=100, st_ctime_ns=200)
        a = SimpleNamespace(**base)
        for platform in ("nt", "posix"):
            with patch.object(os, "name", platform):
                for cross in (True, False):
                    for key in base:
                        with self.subTest(platform=platform, cross=cross, field=key):
                            b = SimpleNamespace(**{**base, key: base[key]+1})
                            self.assertEqual(compare(a, b, cross_stat=cross),
                                             platform == "nt" and cross and key == "st_ctime_ns")
                    self.assertTrue(compare(a, a, cross_stat=cross))


if __name__ == "__main__":
    unittest.main()
