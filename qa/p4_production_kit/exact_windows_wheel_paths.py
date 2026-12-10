"""Exact observed ordinary-file exceptions for the two Windows wheel identities.
No transport, extraction, or installation. The caller first verifies body identity.
"""
from types import MappingProxyType
import stat

SCIPY = ('scipy-1.17.1-cp311-cp311-win_amd64.whl', 36607512,
         'd30e57c72013c2a4fe441c2fcb8e77b14e152ad48b5464858e07e2ad9fbfceff',
         '3a61ac02d145c9ca53f53d3f6f58d09017727a317731d0af02909730d4403e32')
SETUPTOOLS = ('setuptools-84.2.1-py3-none-any.whl', 876263,
              'ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2',
              '24939b84ead30ff4581918c8d5a95aafd377f6a8afc61f30ea18358a8786bfa4')
# Value: observed external attributes, creator, flags, expanded size.
EXACT = MappingProxyType({
    SCIPY: MappingProxyType({'scipy/io/tests/data/Transparent Busy.ani': (0x81b60000, 0, 0, 4362)}),
    SETUPTOOLS: MappingProxyType({
        'setuptools/launcher manifest.xml': (0x81a40000, 3, 0, 628),
        'setuptools/script (dev).tmpl': (0x81a40000, 3, 0, 218),
        'setuptools/_vendor/jaraco/text/Lorem ipsum.txt': (0x81a40000, 3, 0, 1335),
    }),
})
EMPTY = MappingProxyType({})

def selected(row):
    return EXACT.get(tuple(row.get(k) for k in ('filename', 'bytes', 'sha256', 'metadata_sha256')), EMPTY)

def exact_regular(raw, allowed, attrs, creator, flags, expanded):
    if not allowed or not isinstance(raw, bytes):
        return None
    if stat.S_IFMT(attrs >> 16) != stat.S_IFREG or attrs & (0x400 | 0x10 | 0x08 | 0x40):
        return None
    try:
        path = raw.decode('ascii')
    except UnicodeError:
        return None
    if allowed.get(path) == (attrs, creator, flags, expanded):
        return path
    return None
