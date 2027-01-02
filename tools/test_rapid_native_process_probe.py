import struct
import unittest
from rapid_native_process_probe import parse_snapshot, compare_stable, DOTNET_EPOCH

BASE = 0x10000000


def record(pid=100, birth=1234567, name='python.exe', next_offset=0, start=0):
    data = bytearray(128)
    encoded = name.encode('utf-16-le')
    struct.pack_into('<I', data, 0, next_offset)
    struct.pack_into('<q', data, 32, birth)
    struct.pack_into('<HH4xQ', data, 56, len(encoded), len(encoded), BASE + start + 96)
    struct.pack_into('<Q', data, 80, pid)
    data[96:96+len(encoded)] = encoded
    return data


class NativeProcessProbeTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_snapshot(record(), BASE), {100: (str(DOTNET_EPOCH+1234567), 'python.exe')})
    def test_two_records(self):
        self.assertEqual(set(parse_snapshot(record(next_offset=128) + record(pid=101,start=128),BASE)), {100,101})
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,'PID'):
            parse_snapshot(record(next_offset=128) + record(start=128),BASE)
    def test_offset(self):
        for invalid in (8, 97, 256):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError,'OFFSET'):
                parse_snapshot(record(next_offset=invalid),BASE)
    def test_pointer(self):
        data = record()
        struct.pack_into('<Q',data,64,BASE+127)
        with self.assertRaisesRegex(ValueError,'IDENTITY'):
            parse_snapshot(data,BASE)
    def test_missing_birth(self):
        with self.assertRaisesRegex(ValueError,'IDENTITY'):
            parse_snapshot(record(birth=0),BASE)
    def test_stable_identity(self):
        before = {100:('1234567','python.exe'),101:('123','pwsh.exe')}
        self.assertEqual(compare_stable(before,{100:('1234560','python.exe')},{100:before[100]}),1)
    def test_stable_missing_or_mismatch(self):
        a = {100:('1234567','python.exe')}
        for b in ({},{100:('1234500','python.exe')},{100:('1234567','pwsh.exe')}):
            with self.subTest(b=b), self.assertRaisesRegex(ValueError,'MISMATCH'):
                compare_stable(a,b,a)

if __name__ == '__main__':
    unittest.main(verbosity=2)
