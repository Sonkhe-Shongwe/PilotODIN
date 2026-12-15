import tempfile
import unittest
from pathlib import Path
from assembly_handoff import identity, verify_engine, verify_frontend


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.engine = self.root / 'engine/dist/pilotodin-engine.exe'
        self.engine.parent.mkdir(parents=True)
        self.engine.write_bytes(b'inert engine')
        self.dist = self.root / 'product/frontend/dist'
        self.dist.mkdir(parents=True)
        (self.dist / 'index.html').write_bytes(b'inert html')
        (self.dist / 'app.js').write_bytes(b'inert js')
        self.engine_result = {'engine': {'filename': self.engine.name, **identity(self.engine)}, 'scope': 'FROZEN_ENGINE_BUILD_ONLY_NOT_LAUNCHED'}
        rows = [{'path': p.name, **identity(p)} for p in self.dist.iterdir()]
        self.frontend_result = {'files': rows, 'count': len(rows), 'bytes': sum(r['bytes'] for r in rows), 'scope': 'RELEASE_FRONTEND_ONLY'}

    def test_engine_handoff(self):
        self.assertEqual(verify_engine(self.root, self.engine_result)['path'], self.engine)

    def test_engine_modified(self):
        self.engine.write_bytes(b'changed engine')
        with self.assertRaisesRegex(ValueError, 'ENGINE_IDENTITY'):
            verify_engine(self.root, self.engine_result)

    def test_frontend_handoff(self):
        self.assertEqual(verify_frontend(self.root, self.frontend_result)['path'], self.dist)

    def test_frontend_extra(self):
        (self.dist / 'foreign.js').write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError, 'DIST_IDENTITY'):
            verify_frontend(self.root, self.frontend_result)

    def test_frontend_missing(self):
        (self.dist / 'app.js').unlink()
        with self.assertRaisesRegex(ValueError, 'DIST_IDENTITY'):
            verify_frontend(self.root, self.frontend_result)

    def test_frontend_duplicate(self):
        self.frontend_result['files'].append(self.frontend_result['files'][0])
        with self.assertRaisesRegex(ValueError, 'DIST_DUPLICATE'):
            verify_frontend(self.root, self.frontend_result)

    def test_frontend_modified(self):
        (self.dist / 'app.js').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'DIST_IDENTITY'):
            verify_frontend(self.root, self.frontend_result)

    def test_frontend_receipt_drift(self):
        self.frontend_result['bytes'] += 1
        with self.assertRaisesRegex(ValueError, 'DIST_RECEIPT'):
            verify_frontend(self.root, self.frontend_result)


if __name__ == '__main__':
    unittest.main()
