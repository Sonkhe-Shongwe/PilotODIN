"""Generated file-only managed-tool identity contracts; no executable launched."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from qa.c5_managed_dev import functional_driver as d


class ManagedToolObservationTest(unittest.TestCase):
    def test_disarmed(self):
        self.assertIs(d.LIVE_ENABLED, False)
        with self.assertRaisesRegex(ValueError, 'FUNCTIONAL_DRIVER_DISARMED'):
            d.main()

    def test_managed_fingerprint_observed_then_rechecked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp).resolve()/'fake-tool'
            path.write_bytes(b'generated tool identity only')
            row={'path':str(path),'use':'REVIEWED','security':'REVIEWED',
                 'licence_use':'REVIEWED','sha256':None,
                 'origin':'PINNED_ACTIONS_SETUP_NODE',
                 'fingerprint_policy':'OBSERVE_AND_RECHECK_MANAGED'}
            expected=hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(d.tool(row,'node'),(path,expected))
            self.assertEqual(d.tool(row,'node',expected),(path,expected))
            path.write_bytes(b'changed identity')
            with self.assertRaisesRegex(ValueError,'MANAGED_TOOL_DRIFT'):
                d.tool(row,'node',expected)

    def test_no_unreviewed_or_direct_asset_observation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp).resolve()/'fake-tool'
            path.write_bytes(b'generated')
            row={'path':str(path),'use':'REVIEWED','security':'REVIEWED',
                 'licence_use':'REVIEWED','sha256':None,
                 'origin':'GITHUB_HOSTED_SYSTEM_TOOL',
                 'fingerprint_policy':'OBSERVE_AND_RECHECK_MANAGED'}
            for role,change in [('browser',{}),('curl',{'origin':'DIRECT_ARCHIVE'}),
                                ('curl',{'fingerprint_policy':'UNREVIEWED'}),
                                ('curl',{'security':'HELD'}),('curl',{'licence_use':'HELD'}),
                                ('curl',{'use':'HELD'})]:
                with self.subTest(role=role,change=change), self.assertRaises(ValueError):
                    d.tool(dict(row,**change),role)

    def test_explicit_digest_remains_mandatory_when_supplied(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp).resolve()/'fake-tool'
            path.write_bytes(b'generated')
            expected=hashlib.sha256(path.read_bytes()).hexdigest()
            row={'path':str(path),'use':'REVIEWED','security':'REVIEWED',
                 'licence_use':'REVIEWED','sha256':expected}
            self.assertEqual(d.tool(row,'browser'),(path,expected))
            with self.assertRaisesRegex(ValueError,'MANAGED_TOOL_IDENTITY'):
                d.tool(dict(row,sha256='0'*64),'browser')
            with self.assertRaisesRegex(ValueError,'MANAGED_TOOL_IDENTITY'):
                d.tool(dict(row,sha256='invalid'),'browser')


class ChromeRouteDecisionTest(unittest.TestCase):
    def test_signed_package_row_and_budget(self):
        from qa.c5_managed_dev import chrome_route as cr
        row=('Package: google-chrome-stable\nVersion: '+cr.VERSION+
             '\nArchitecture: amd64\nFilename: '+cr.DEB+'\nSize: '+str(cr.DEB_BYTES)+
             '\nSHA256: '+cr.DEB_SHA256+'\n')
        self.assertEqual(cr.package_identity(row),cr.DEB_SHA256)
        self.assertEqual(cr.MAX_BYTES,131072+262144+2097152+cr.DEB_BYTES)
        for invalid in (row.replace(cr.VERSION,'158.0.8127.36-1'),
                        row.replace(str(cr.DEB_BYTES),'1'),row+'SHA256: '+cr.DEB_SHA256+'\n'):
            with self.assertRaises(RuntimeError):
                cr.package_identity(invalid)

    def test_exact_route_and_refusals(self):
        from qa.c5_managed_dev import chrome_route as cr
        row=dict(route=cr.ROUTE,compatibility='REVIEWED',use='REVIEWED',
                 security='REVIEWED',licence_use='REVIEWED',path='/opt/google/chrome/chrome',
                 version='158.0.8127.88',sha256=cr.CHROME_SHA256,deb_sha256=cr.DEB_SHA256,
                 credits_sha256=cr.CREDITS_SHA256,historical_run=46058183125,
                 max_gets=4,max_bytes=155231488)
        cr.check_decision(row)
        for key,value in [('use','HELD'),('security','HELD'),('licence_use','HELD'),
                          ('version','158.0.8127.36'),('sha256','0'*64),('deb_sha256','0'*64),
                          ('credits_sha256','0'*64),('max_gets',5),('max_bytes',155231489)]:
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError,'CHROME_DISPOSITION'):
                cr.check_decision(dict(row,**{key:value}))

class DirectCurlResponseTest(unittest.TestCase):
    def test_multiline_publisher_headers(self):
        raw=b'200\n0\n{"content-length":["1950951"],\n"content-type":["application/octet-stream"],\n"content-encoding":["identity"]\n}'
        for response in (raw,raw.replace(b'\n',b'\r\n'),b'200\n0\n{"content-length":["1950951"]\n}'):
            d.direct_curl_response(response,1950951)

    def test_response_refusals(self):
        for raw in (
            b'302\n0\n{"content-length":["1950951"]\n}',
            b'200\n1\n{"content-length":["1950951"]\n}',
            b'200\n0\n{"content-length":["1"]\n}',
            b'200\n0\n{"content-length":["1950951","1950951"]\n}',
            b'200\n0\n{"content-length":["1950951"],\n"content-encoding":["gzip"]\n}',
            b'200\n0\n{"content-length":["1950951"],"content-length":["1950951"]\n}',
            b'200\n0\n[]',
            b'200\n0',
            b'200\n0\n{"content-length":["1950951"]\n}extra',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                d.direct_curl_response(raw,1950951)


class PillowCurlResponseTest(unittest.TestCase):
    def test_exact_lf_and_crlf(self):
        target=b'https://binstar-cio-packages-prod.s3.amazonaws.com/generated?token=fixture'
        for sep in (b'\n',b'\r\n'):
            self.assertEqual(d.pillow_curl_response(b'302'+sep+target),('302',target.decode('ascii')))
            self.assertEqual(d.pillow_curl_response(b'200'+sep),('200',''))
        # Numeric response remains intact so the existing exact 302/200 gates refuse it.
        self.assertEqual(d.pillow_curl_response(b'301\n'+target),('301',target.decode('ascii')))

    def test_malformed_framing_refused(self):
        for raw in (b'302',b'302\r',b'302 \n',b' 302\n',b'302\r\r\n',
                    b'30\n',b'000\n',b'600\n',b'302\nhttps://example.invalid/\n',
                    b'302\nhttps://example.invalid/\r',b'302\n https://example.invalid/',
                    b'302\nhttps://example.invalid/\xff',b'302\n'+b'a'*16386):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                d.pillow_curl_response(raw)


class NativeBindingSourceTest(unittest.TestCase):
    def test_disarmed_guard_and_mocked_authorised_branch(self):
        import sys
        import types
        from unittest.mock import patch
        from tools import pdf_test_inspection as qa
        from tests.c5_pdfium_fixture_helpers import disarmed_gate_check
        self.assertIs(qa.PDFIUM_TEST_EXECUTION_ENABLED, False)
        disarmed_gate_check()
        fake = types.ModuleType('pypdfium2')
        with patch.object(qa, 'PDFIUM_TEST_EXECUTION_ENABLED', True), patch.dict(sys.modules, {'pypdfium2': fake}), patch('importlib.metadata.version', return_value='5.15.2') as version:
            qa.require_pdfium()
            version.assert_called_once_with('pypdfium2')
        with patch.object(qa, 'PDFIUM_TEST_EXECUTION_ENABLED', True), patch.dict(sys.modules, {'pypdfium2': fake}), patch('importlib.metadata.version', return_value='0.0'):
            with self.assertRaisesRegex(ValueError, 'Unexpected PDFium'):
                qa.require_pdfium()
        self.assertIs(qa.PDFIUM_TEST_EXECUTION_ENABLED, False)

    def test_native_script_syntax_and_diagnostic_order(self):
        import ast
        import inspect
        from qa.c5_managed_dev import python_stage as stage
        self.assertIs(stage.LIVE_ENABLED, False)
        tree = ast.parse(inspect.getsource(stage.verify_loaded_native))
        scripts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and 'def marker(stage)' in n.value]
        self.assertEqual(len(scripts), 1)
        script = scripts[0]
        compile(script, '<generated-native-probe>', 'exec')
        ordered = ["marker('PREIMPORT_PATH')", "marker('PREIMPORT_HASH')", "marker('TEST_GATE_IMPORT')", "require_pdfium()", "marker('PACKAGE_IMPORT')", "marker('LOADER_MAPPING')", "marker('POSTIMPORT_HASH')"]
        positions = [script.index(x) for x in ordered]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('hashlib.file_digest(stream, "sha256")', script)
        self.assertIn('GetModuleHandleW', script)
        self.assertIn('/proc/self/maps', script)


class LegacyPaginationDiagnosticTest(unittest.TestCase):
    def test_only_exact_nodes_and_assertion_locations(self):
        from types import SimpleNamespace as NS
        from qa.c5_managed_dev import pytest_receipt as pr
        nodes = list(pr._LEGACY_NODES)
        for node, line, code in ((nodes[0],117,'PAGE_COUNT'),(nodes[0],134,'TABLE_GEOMETRY'),(nodes[1],143,'COMPACT_HEIGHT')):
            for path in (pr._LEGACY_PATH, 'D:/generated/'+pr._LEGACY_PATH, 'D:\\generated\\'+pr._LEGACY_PATH.replace('/','\\')):
                report=NS(outcome='failed',when='call',nodeid=node,longrepr=NS(reprcrash=NS(path=path,lineno=line,message='DO_NOT_LOG')))
                marker=pr.legacy_failure_marker(report)
                self.assertEqual(marker,'C5_LEGACY_FAILURE '+pr._LEGACY_NODES[node]+' CALL '+code)
                self.assertTrue(pr.is_legacy_failure_marker(marker))
        report=NS(outcome='failed',when='call',nodeid=nodes[0],longrepr=NS(reprcrash=NS(path='unittest/case.py',lineno=116),reprtraceback=NS(reprentries=[NS(reprfileloc=NS(path=pr._LEGACY_PATH,lineno=134))])))
        self.assertEqual(pr.legacy_failure_marker(report),'C5_LEGACY_FAILURE PAGINATION CALL TABLE_GEOMETRY')
        report.longrepr=NS(reprcrash=NS(path='unrelated.py',lineno=116))
        self.assertEqual(pr.legacy_failure_marker(report),'C5_LEGACY_FAILURE PAGINATION CALL UNKNOWN')
        report.nodeid='tests/test_unrelated.py::test_private'
        self.assertIsNone(pr.legacy_failure_marker(report))

    def test_receipt_schema_and_bounded_marker(self):
        import contextlib, io, json
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        from qa.c5_managed_dev import pytest_receipt as pr
        from qa.c5_managed_dev import validation_coordinator as co
        node=next(iter(pr._LEGACY_NODES))
        with tempfile.TemporaryDirectory() as tmp, patch.object(pr,'_collected',[node]), patch.object(pr,'_reports',{}), patch.object(pr,'_legacy_failures',[]), patch.object(pr,'_errors',False):
            target=Path(tmp).resolve()/'receipt.json'
            with patch.dict('os.environ',{'C5_PDFIUM_TEST_STATUS':str(target)}), contextlib.redirect_stdout(io.StringIO()) as out:
                pr.pytest_runtest_logreport(NS(nodeid=node,when='call',outcome='failed',longrepr=NS(reprcrash=NS(path=pr._LEGACY_PATH,lineno=117,message='PRIVATE_CANARY'))))
                pr.pytest_sessionfinish(NS(config=NS(option=NS(collectonly=False))),1)
            receipt=json.loads(target.read_bytes())
            self.assertEqual(set(receipt),co.RECEIPT_FIELDS)
            self.assertEqual(receipt['failed'],[node])
            self.assertEqual(out.getvalue().strip(),'C5_LEGACY_FAILURE PAGINATION CALL PAGE_COUNT')
            self.assertNotIn('PRIVATE_CANARY',out.getvalue())
            with self.assertRaisesRegex(ValueError,'PYTEST_REFUSED'):
                co.receipt_pair(dict(receipt,mode='COLLECTION'),receipt,pr._LEGACY_PATH)
        for bad in ('C5_LEGACY_FAILURE PAGINATION CALL DEFAULT_HEIGHT','C5_LEGACY_FAILURE PAGINATION CALL PAGE_COUNT extra','C5_LEGACY_FAILURE PRIVATE CALL UNKNOWN','C5_LEGACY_FAILURE PAGINATION CALL '+('A'*100)):
            self.assertFalse(pr.is_legacy_failure_marker(bad))


if __name__=='__main__':
    unittest.main()
