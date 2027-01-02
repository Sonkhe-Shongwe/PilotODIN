import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from diagnostic_runner import run_command, port_logs, read_prefix, describe, PORT_FILE_CAP
from diagnostic_capture import MAX_INPUT


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.work = Path(self.temp.name).resolve()
        self.events = []

    def tearDown(self):
        self.temp.cleanup()

    def emit(self, key, value):
        self.events.append((key,value))

    def run_fixture(self, code, seconds=5, native=False, command_id=1):
        return run_command(self.work,[sys.executable,'-I','-B','-c',code],self.work,dict(os.environ),seconds,command_id,self.emit,native)

    def event(self, key):
        return [v for k,v in self.events if k==key]

    def port(self, name='openjpeg'):
        p=self.work/'vcpkg'/'buildtrees'/name
        p.mkdir(parents=True)
        return p

    def test_success(self):
        self.assertEqual(self.run_fixture('print("ok")'),'ok\n')
        self.assertEqual(self.event('COMMAND')[0]['exit'],0)
        self.assertFalse((self.work/'command-001.log').exists())

    def test_failure_early_error_and_exit(self):
        with self.assertRaisesRegex(RuntimeError,'COMMAND_FAILED'):
            self.run_fixture('print("CMake Error: synthetic failure");print("noise\\n"*80);print("PILLOW_NATIVE_STEP vcpkg EXIT 7");raise SystemExit(7)',native=True)
        d=self.event('DIAGNOSTIC')[0]
        self.assertEqual(d['first_candidate_line'],1)
        self.assertEqual(d['native_steps'],['PILLOW_NATIVE_STEP vcpkg EXIT 7'])
        self.assertEqual(self.event('COMMAND')[0]['exit'],7)
        self.assertTrue((self.work/'command-001.log').is_file())

    def test_native_port_capture(self):
        p=self.port()
        (p/'build-x64-err.log').write_text('fatal error C1001: synthetic compiler failure\n')
        (p/'unrelated.txt').write_text('DO_NOT_PUBLISH')
        with self.assertRaisesRegex(RuntimeError,'COMMAND_FAILED'):
            self.run_fixture('print("error: building openjpeg:pilotodin-x64-windows failed with: BUILD_FAILED");raise SystemExit(1)',native=True)
        self.assertEqual(self.event('PORT_DIAGNOSTIC')[0]['file'],'build-x64-err.log')
        self.assertEqual(self.event('PORT_CAPTURE_SUMMARY')[0]['files_attempted'],1)
        self.assertNotIn('DO_NOT_PUBLISH',json.dumps(self.events))

    def test_timeout(self):
        with self.assertRaisesRegex(RuntimeError,'COMMAND_TIMEOUT'):
            self.run_fixture('import time; print("error: synthetic before timeout",flush=True);time.sleep(20)',seconds=2)
        self.assertEqual(self.event('COMMAND')[0]['reason'],'COMMAND_TIMEOUT')
        self.assertEqual(self.event('DIAGNOSTIC')[0]['first_candidate_line'],1)

    def test_output_cap(self):
        with self.assertRaisesRegex(RuntimeError,'COMMAND_OUTPUT_CAP'):
            self.run_fixture('import sys;sys.stdout.buffer.write(b"error: cap\\n"+b"x"*'+str(MAX_INPUT)+');sys.stdout.flush()')
        d=self.event('DIAGNOSTIC')[0]
        self.assertFalse(d['complete_file']);self.assertEqual(d['bytes_sampled'],MAX_INPUT)
        self.assertIsNone(self.event('COMMAND')[0]['log_sha256'])

    def test_symlink_refusal(self):
        p=self.port();secret=self.work/'secret.txt';secret.write_text('DO_NOT_PUBLISH')
        (p/'build-x64-err.log').symlink_to(secret)
        port_logs(self.work,['openjpeg:x64-windows'],self.emit,1)
        self.assertFalse(self.event('PORT_DIAGNOSTIC'));self.assertTrue(self.event('PORT_LOG_UNAVAILABLE'))

    def test_hardlink_refusal(self):
        p=self.port();secret=self.work/'secret.txt';secret.write_text('DO_NOT_PUBLISH')
        os.link(secret,p/'build-x64-err.log')
        port_logs(self.work,['openjpeg:x64-windows'],self.emit,1)
        self.assertFalse(self.event('PORT_DIAGNOSTIC'));self.assertTrue(self.event('PORT_LOG_UNAVAILABLE'))

    def test_directory_link_refusal(self):
        target=self.work/'outside';target.mkdir();(target/'build-x64-err.log').write_text('DO_NOT_PUBLISH')
        p=self.work/'vcpkg'/'buildtrees';p.mkdir(parents=True);(p/'openjpeg').symlink_to(target,target_is_directory=True)
        port_logs(self.work,['openjpeg:x64-windows'],self.emit,1)
        self.assertFalse(self.event('PORT_DIAGNOSTIC'));self.assertTrue(self.event('PORT_LOG_UNAVAILABLE'))

    def test_unsafe_label(self):
        port_logs(self.work,['../../secret'],self.emit,1)
        self.assertEqual(self.event('PORT_CAPTURE_SUMMARY')[0]['files_attempted'],0)

    def test_port_file_count_and_size(self):
        p=self.port()
        for i in range(6):(p/f'build-{i}-err.log').write_bytes(b'error: synthetic\n'+b'x'*PORT_FILE_CAP)
        port_logs(self.work,['openjpeg:x64-windows'],self.emit,1)
        rows=self.event('PORT_DIAGNOSTIC');self.assertEqual(len(rows),4)
        self.assertTrue(all(x['bytes_sampled']==PORT_FILE_CAP and not x['complete_file'] for x in rows))

    def test_no_failed_port(self):
        p=self.port();(p/'build-x64-err.log').write_text('DO_NOT_PUBLISH')
        with self.assertRaisesRegex(RuntimeError,'COMMAND_FAILED'):
            self.run_fixture('print("wrapper only");raise SystemExit(1)',native=True)
        self.assertEqual(self.event('PORT_CAPTURE_SUMMARY')[0]['files_attempted'],0)
        self.assertEqual(self.event('DIAGNOSTIC')[0]['root_cause'],'UNDETERMINED')

    def test_sequence_exclusive(self):
        with self.assertRaisesRegex(RuntimeError,'COMMAND_FAILED'):self.run_fixture('raise SystemExit(1)')
        with self.assertRaises(FileExistsError):self.run_fixture('print("unexpected")')
        self.assertEqual(self.run_fixture('print("ok")',command_id=2),'ok\n')

    def test_redaction(self):
        with self.assertRaisesRegex(RuntimeError,'COMMAND_FAILED'):
            self.run_fixture('print("error: https://example.com/a?token=secret password=secret ghp_abc123");raise SystemExit(1)')
        t=json.dumps(self.events);self.assertNotIn('example.com',t);self.assertNotIn('abc123',t);self.assertNotIn('secret',t)

    def test_success_native_markers(self):
        self.run_fixture('print("PILLOW_NATIVE_STEP vcpkg START");print("PILLOW_NATIVE_STEP vcpkg PASS")',native=True)
        self.assertEqual(self.event('NATIVE_STEPS')[0]['steps'],['PILLOW_NATIVE_STEP vcpkg START','PILLOW_NATIVE_STEP vcpkg PASS'])

    def test_directory_count_cap(self):
        p=self.port()
        for i in range(129):(p/f'{i}.txt').touch()
        port_logs(self.work,['openjpeg:x64-windows'],self.emit,1)
        self.assertEqual(self.event('PORT_CAPTURE_SUMMARY')[0]['files_attempted'],0)
        self.assertTrue(self.event('PORT_LOG_UNAVAILABLE'))


if __name__=='__main__': unittest.main(verbosity=2)
