"""Candidate read-only x64 Windows process observer; NOT an admitted replacement."""
import ctypes
import os
import struct

MAX_BUFFER = 16 * 1024**2
MAX_ROWS = 2048
DOTNET_EPOCH = 504911232000000000


def parse_snapshot(raw, address):
    """Parse the x64 SYSTEM_PROCESS_INFORMATION prefix; reject malformed rows."""
    if not 96 <= len(raw) <= MAX_BUFFER or address <= 0:
        raise ValueError('NATIVE_OBSERVER_BUFFER')
    offset = 0
    result = {}
    seen = set()
    for _ in range(MAX_ROWS):
        if offset + 96 > len(raw):
            raise ValueError('NATIVE_OBSERVER_RECORD')
        next_offset = struct.unpack_from('<I', raw, offset)[0]
        end = offset + next_offset if next_offset else len(raw)
        if end > len(raw) or end < offset + 96 or (next_offset and next_offset % 8):
            raise ValueError('NATIVE_OBSERVER_OFFSET')
        birth = struct.unpack_from('<q', raw, offset + 32)[0]
        length, maximum, pointer = struct.unpack_from('<HH4xQ', raw, offset + 56)
        pid = struct.unpack_from('<Q', raw, offset + 80)[0]
        if pid > 0xffffffff or pid in seen:
            raise ValueError('NATIVE_OBSERVER_PID')
        seen.add(pid)
        if pid not in (0, 4):
            start = pointer - address
            if not (0 < length <= 520 and length % 2 == 0 and length <= maximum
                    and offset + 96 <= start and start + length <= end and birth > 0):
                raise ValueError('NATIVE_OBSERVER_IDENTITY')
            name = raw[start:start+length].decode('utf-16-le', errors='strict').casefold()
            if not name or '\x00' in name:
                raise ValueError('NATIVE_OBSERVER_NAME')
            result[pid] = (str(birth + DOTNET_EPOCH), name)
        if not next_offset:
            if not result:
                raise ValueError('NATIVE_OBSERVER_EMPTY')
            return result
        offset = end
    raise ValueError('NATIVE_OBSERVER_ROW_BOUND')


def native_snapshot():
    """No subprocess, WMI, process termination, or exclusions beyond PID 0/4."""
    if os.name != 'nt' or ctypes.sizeof(ctypes.c_void_p) != 8:
        raise RuntimeError('NATIVE_OBSERVER_PLATFORM')
    query = ctypes.WinDLL('ntdll').NtQuerySystemInformation
    query.argtypes = [ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong,
                      ctypes.POINTER(ctypes.c_ulong)]
    query.restype = ctypes.c_long
    size = 256 * 1024
    for _ in range(8):
        if size > MAX_BUFFER:
            break
        buffer = ctypes.create_string_buffer(size)
        returned = ctypes.c_ulong()
        status = query(5, buffer, size, ctypes.byref(returned)) & 0xffffffff
        if status == 0:
            if not 96 <= returned.value <= size:
                raise RuntimeError('NATIVE_OBSERVER_RETURN_LENGTH')
            return parse_snapshot(buffer.raw[:returned.value], ctypes.addressof(buffer))
        if status != 0xc0000004:
            raise RuntimeError('NATIVE_OBSERVER_QUERY_FAILED')
        size = max(size * 2, returned.value + 65536)
    raise RuntimeError('NATIVE_OBSERVER_CAPACITY')


def compare_stable(native_before, wmi, native_after):
    """Check common stable population; never authorize settlement or ignore a survivor."""
    stable = {pid: value for pid, value in native_before.items()
              if native_after.get(pid) == value}
    if not stable:
        raise ValueError('NATIVE_OBSERVER_NO_STABLE_ROWS')
    for pid, (birth, name) in stable.items():
        other = wmi.get(pid)
        if other is None or other[1] != name or abs(int(other[0])-int(birth)) > 9:
            raise ValueError('NATIVE_OBSERVER_WMI_MISMATCH')
    return len(stable)
