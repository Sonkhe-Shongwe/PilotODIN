"""One-use private CfT acquisition/admission. No browser execution."""
import base64
import ctypes as C
from ctypes import wintypes as W
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import stat
import struct
import sys
import time
import urllib.request as U
import zipfile

OP = "P4-IPD-2-CFT-ACQUISITION-20261205"
VERSION = "159.0.8154.6"
REVISION = "1255"
URL = "https://storage.googleapis.com/chrome-for-testing-public/159.0.8154.6/win64/chrome-win64.zip"
CACHE = "PilotODIN-IPD-2-CFT-159.0.8154.6"
MAX_ZIP = 256 * 1024**2
MAX_EXPANDED = 1024**3
MAX_MEMBER = 512 * 1024**2
MAX_FILES = 2500
PY_SHA = "e28f5b95e929738774687cd6f9f5a8c1b54b16053e9b0d4381a476bc1ec523ff"
STAGE = "PREFLIGHT"
ROOT = None

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def plain(path, directory=False):
    p = Path(path)
    need(p.is_absolute(), "ABSOLUTE_PATH")
    for a in reversed((p, *p.parents)):
        s = a.lstat()
        need(not stat.S_ISLNK(s.st_mode) and not getattr(s, "st_file_attributes", 0) & 0x400, "REDIRECTED_PATH")
        if a != p or directory:
            need(stat.S_ISDIR(s.st_mode), "DIRECTORY_IDENTITY")
        else:
            need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "FILE_IDENTITY")
    need(os.path.normcase(str(p.resolve())) == os.path.normcase(str(p)), "PATH_IDENTITY")
    return p.lstat()

def sha_file(p, limit):
    st = plain(p)
    need(st.st_size <= limit, "FILE_BOUND")
    h = hashlib.sha256()
    count = 0
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024**2), b""):
            count += len(b)
            need(count <= st.st_size and count <= limit, "FILE_STREAM_CAP")
            h.update(b)
    need(count == st.st_size, "FILE_LENGTH_DRIFT")
    after = plain(p)
    need((st.st_size, st.st_mtime_ns, st.st_ino) == (after.st_size, after.st_mtime_ns, after.st_ino), "FILE_DRIFT")
    return h.hexdigest()

def write_new(path, data):
    plain(path.parent, True)
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def dump(path, obj):
    data = (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()
    write_new(path, data)
    return hashlib.sha256(data).hexdigest()

class NoRedirect(U.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def opener():
    return U.build_opener(U.ProxyHandler({}), NoRedirect(), U.HTTPSHandler(context=ssl.create_default_context()))

def request(client, method, url, generation=None):
    headers = {"Accept-Encoding": "identity", "User-Agent": "PilotODIN-CfT-private-admission/1"}
    if generation:
        headers["x-goog-if-generation-match"] = generation
    return client.open(U.Request(url, method=method, headers=headers), timeout=25)

def metadata(res, url):
    need(res.status == 200 and res.geturl() == url, "HTTP_IDENTITY")
    def one(name):
        values = res.headers.get_all(name, [])
        need(len(values) == 1, "HEADER_IDENTITY")
        return values[0].strip()
    raw = one("Content-Length")
    gen = one("x-goog-generation")
    need(re.fullmatch(r"[1-9][0-9]{0,19}", raw) and re.fullmatch(r"[1-9][0-9]{0,24}", gen), "OBJECT_METADATA")
    n = int(raw)
    need(0 < n <= MAX_ZIP, "ARCHIVE_SIZE_CAP")
    need(res.headers.get("Content-Encoding", "identity").lower() == "identity", "CONTENT_ENCODING")
    need(not res.headers.get("Transfer-Encoding"), "TRANSFER_ENCODING")
    checks = {}
    for line in res.headers.get_all("x-goog-hash", []):
        for part in line.split(","):
            key, sep, value = part.strip().partition("=")
            need(sep and key in ("md5", "crc32c") and key not in checks, "HASH_HEADER")
            rawhash = base64.b64decode(value, validate=True)
            need(len(rawhash) == (16 if key == "md5" else 4), "HASH_HEADER")
            checks[key] = value
    need("md5" in checks, "PUBLISHER_MD5_REQUIRED")
    return {"bytes": n, "generation": gen, "hashes": checks}

def crc_table():
    t = []
    for i in range(256):
        for _ in range(8):
            i = (i >> 1) ^ (0x82F63B78 if i & 1 else 0)
        t.append(i)
    return t

def crc_update(c, b, table):
    for v in b:
        c = table[(c ^ v) & 255] ^ (c >> 8)
    return c

def acquire(root):
    global STAGE
    client = opener()
    STAGE = "PUBLISHER_METADATA"
    with request(client, "HEAD", URL) as res:
        m = metadata(res, URL)
    dump(root / "publisher-metadata.json", m)
    print("CFT_METADATA=" + json.dumps(m, separators=(",", ":")), flush=True)
    STAGE = "ONE_GENERATION_BOUND_DOWNLOAD"
    url = URL + "?generation=" + m["generation"]
    sha = hashlib.sha256()
    md = hashlib.md5(usedforsecurity=False)
    table = crc_table()
    crc = 0xFFFFFFFF
    total = 0
    deadline = time.monotonic() + 600
    with request(client, "GET", url, m["generation"]) as res:
        need(metadata(res, url) == m, "PUBLISHER_METADATA_DRIFT")
        with (root / "chrome-win64.zip").open("xb") as out:
            while total < m["bytes"]:
                need(time.monotonic() < deadline, "TRANSFER_DEADLINE")
                b = res.read(min(1024**2, m["bytes"] - total))
                need(bool(b), "SHORT_BODY")
                total += len(b)
                need(total <= m["bytes"] and total <= MAX_ZIP, "BODY_CAP")
                out.write(b)
                sha.update(b)
                md.update(b)
                if "crc32c" in m["hashes"]:
                    crc = crc_update(crc, b, table)
            out.flush()
            os.fsync(out.fileno())
    need(total == m["bytes"], "BODY_LENGTH")
    need(base64.b64encode(md.digest()).decode() == m["hashes"]["md5"], "PUBLISHER_MD5_MISMATCH")
    if "crc32c" in m["hashes"]:
        need(base64.b64encode(struct.pack(">I", crc ^ 0xFFFFFFFF)).decode() == m["hashes"]["crc32c"], "PUBLISHER_CRC32C_MISMATCH")
    archive = root / "chrome-win64.zip"
    need(sha_file(archive, MAX_ZIP) == sha.hexdigest(), "ARCHIVE_DRIFT")
    return m, sha.hexdigest()

def parts(s):
    v = s.split("/")
    need(all(x and x not in (".", "..") and x == x.rstrip(" .") and len(x) <= 160 and
             not any(ord(c) < 32 or c in '<>:"\\|?*' for c in x) and
             not re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\..*)?", x)
             for x in v), "UNSAFE_MEMBER")
    return v

def inventory(z):
    entries = z.infolist()
    need(2 <= len(entries) <= MAX_FILES, "ARCHIVE_ENTRY_COUNT")
    names, implied, files = {}, {}, []
    total = 0
    for a in entries:
        n = a.filename
        need(a.orig_filename == n and "\0" not in n and not a.flag_bits & 1 and
             a.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "ZIP_MEMBER_TYPE")
        p = parts(n.rstrip("/") if a.is_dir() else n)
        need(p[0] == "chrome-win64" and len(p) <= 12 and (len(p) > 1 or a.is_dir()), "ZIP_ROOT")
        kind = (a.external_attr >> 16) & 0o170000
        need(kind in (0, 0o040000 if a.is_dir() else 0o100000) and not (a.external_attr & 0x400), "ZIP_SPECIAL_MEMBER")
        key = "/".join(p).casefold()
        need(key not in names, "ZIP_DUPLICATE_MEMBER")
        names[key] = ("/".join(p), a.is_dir())
        for i in range(1, len(p)):
            parent = "/".join(p[:i])
            k = parent.casefold()
            need(k not in implied or implied[k] == parent, "ZIP_CASE_COLLISION")
            implied[k] = parent
        if a.is_dir():
            need(a.file_size == 0, "ZIP_DIRECTORY_SIZE")
        else:
            need(0 <= a.file_size <= MAX_MEMBER, "ZIP_MEMBER_CAP")
            total += a.file_size
            need(total <= MAX_EXPANDED, "ZIP_TOTAL_CAP")
            files.append((a, p))
    for k, (name, is_dir) in names.items():
        if k in implied:
            need(is_dir and name == implied[k], "ZIP_PREFIX_COLLISION")
    need(all(any(p == ["chrome-win64", f] for _, p in files) for f in ("chrome.exe", "chrome.dll")), "ZIP_CORE_MISSING")
    return files, total

def extract(root, archive_sha):
    global STAGE
    STAGE = "SAFE_EXTRACTION"
    archive = root / "chrome-win64.zip"
    need(sha_file(archive, MAX_ZIP) == archive_sha, "ARCHIVE_DRIFT")
    records = []
    with zipfile.ZipFile(archive, "r") as z:
        files, expected = inventory(z)
        total = 0
        deadline = time.monotonic() + 300
        for a, p in files:
            need(time.monotonic() < deadline, "EXTRACTION_DEADLINE")
            dest = root.joinpath(*p)
            dest.parent.mkdir(parents=True, exist_ok=True)
            plain(dest.parent, True)
            h = hashlib.sha256()
            count = 0
            with z.open(a) as source, dest.open("xb") as out:
                while True:
                    need(time.monotonic() < deadline, "EXTRACTION_DEADLINE")
                    b = source.read(1024**2)
                    if not b:
                        break
                    count += len(b)
                    total += len(b)
                    need(count <= a.file_size and total <= expected, "ZIP_STREAM_CAP")
                    out.write(b)
                    h.update(b)
            need(count == a.file_size and sha_file(dest, MAX_MEMBER) == h.hexdigest(), "ZIP_OUTPUT_DRIFT")
            records.append({"path": "/".join(p[1:]), "bytes": count, "sha256": h.hexdigest()})
    need(total == expected and sha_file(archive, MAX_ZIP) == archive_sha, "ZIP_SETTLEMENT")
    records.sort(key=lambda x: x["path"])
    return records, total

class GUID(C.Structure):
    _fields_ = [("a", W.DWORD), ("b", W.WORD), ("c", W.WORD), ("d", C.c_ubyte*8)]
class File(C.Structure):
    _fields_ = [("cbStruct", W.DWORD), ("pcwszFilePath", W.LPCWSTR), ("hFile", W.HANDLE), ("pgKnownSubject", C.c_void_p)]
class Trust(C.Structure):
    _fields_ = [("cbStruct", W.DWORD), ("pPolicyCallbackData", C.c_void_p), ("pSIPClientData", C.c_void_p),
                ("dwUIChoice", W.DWORD), ("fdwRevocationChecks", W.DWORD), ("dwUnionChoice", W.DWORD),
                ("pFile", C.POINTER(File)), ("dwStateAction", W.DWORD), ("hWVTStateData", W.HANDLE),
                ("pwszURLReference", W.LPCWSTR), ("dwProvFlags", W.DWORD), ("dwUIContext", W.DWORD),
                ("pSignatureSettings", C.c_void_p)]
class ProviderCertPrefix(C.Structure):
    _fields_ = [("cbStruct", W.DWORD), ("pCert", C.c_void_p)]

def signature(path):
    # Cache-only WinVerifyTrust, not a fresh online revocation check.
    win = C.WinDLL("wintrust.dll", use_last_error=True, winmode=0x800)
    crypt = C.WinDLL("crypt32.dll", use_last_error=True, winmode=0x800)
    f = File(C.sizeof(File), str(path), None, None)
    t = Trust()
    t.cbStruct = C.sizeof(Trust)
    t.dwUIChoice = 2
    t.dwUnionChoice = 1
    t.pFile = C.pointer(f)
    t.dwStateAction = 1
    t.dwProvFlags = 0x1000 | 0x10
    action = GUID(0x00AAC56B, 0xCD44, 0x11D0, (C.c_ubyte*8)(0x8C,0xC2,0x00,0xC0,0x4F,0xC2,0x95,0xEE))
    verify = win.WinVerifyTrust
    verify.argtypes = (W.HWND, C.POINTER(GUID), C.POINTER(Trust))
    verify.restype = C.c_long
    try:
        need(verify(None, C.byref(action), C.byref(t)) == 0, "CFT_CACHED_TRUST_REFUSED")
        pd = win.WTHelperProvDataFromStateData
        pd.argtypes = (W.HANDLE,)
        pd.restype = C.c_void_p
        signer = win.WTHelperGetProvSignerFromChain
        signer.argtypes = (C.c_void_p, W.DWORD, W.BOOL, W.DWORD)
        signer.restype = C.c_void_p
        cert = win.WTHelperGetProvCertFromChain
        cert.argtypes = (C.c_void_p, W.DWORD)
        cert.restype = C.POINTER(ProviderCertPrefix)
        prov = pd(t.hWVTStateData)
        need(bool(prov), "CFT_PROVIDER_STATE")
        signed = signer(prov, 0, False, 0)
        need(bool(signed), "CFT_SIGNER_STATE")
        leaf = cert(signed, 0)
        need(bool(leaf) and bool(leaf.contents.pCert), "CFT_SIGNER_CERT")
        get = crypt.CertGetNameStringW
        get.argtypes = (C.c_void_p, W.DWORD, W.DWORD, C.c_void_p, W.LPWSTR, W.DWORD)
        get.restype = W.DWORD
        # Exact organisation of the trusted leaf, not an arbitrary embedded certificate.
        oid = C.create_string_buffer(b"2.5.4.10")
        buf = C.create_unicode_buffer(256)
        n = get(leaf.contents.pCert, 3, 0, C.cast(oid, C.c_void_p), buf, len(buf))
        need(1 < n <= len(buf) and buf.value == "Google LLC", "CFT_SIGNER_ORGANISATION")
        return "Google LLC"
    finally:
        if t.hWVTStateData:
            t.dwStateAction = 2
            verify(None, C.byref(action), C.byref(t))

def version_and_arch(path):
    with path.open("rb") as f:
        header = f.read(64)
        need(len(header) == 64 and header[:2] == b"MZ", "CFT_PE_HEADER")
        offset = struct.unpack_from("<I", header, 60)[0]
        need(64 <= offset <= 1024**2, "CFT_PE_OFFSET")
        f.seek(offset)
        pe = f.read(6)
        need(len(pe) == 6 and pe[:4] == b"PE\0\0" and struct.unpack_from("<H", pe, 4)[0] == 0x8664, "CFT_ARCHITECTURE")
    v = C.WinDLL("version.dll", use_last_error=True, winmode=0x800)
    size = v.GetFileVersionInfoSizeW
    size.argtypes = (W.LPCWSTR, C.POINTER(W.DWORD))
    size.restype = W.DWORD
    dummy = W.DWORD()
    n = size(str(path), C.byref(dummy))
    need(52 <= n <= 1024**2, "CFT_VERSION_RESOURCE")
    data = C.create_string_buffer(n)
    read = v.GetFileVersionInfoW
    read.argtypes = (W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p)
    read.restype = W.BOOL
    need(read(str(path), 0, n, data), "CFT_VERSION_RESOURCE")
    query = v.VerQueryValueW
    query.argtypes = (C.c_void_p, W.LPCWSTR, C.POINTER(C.c_void_p), C.POINTER(W.UINT))
    query.restype = W.BOOL
    ptr, length = C.c_void_p(), W.UINT()
    need(query(data, "\\", C.byref(ptr), C.byref(length)) and length.value >= 52, "CFT_VERSION_FIXED")
    magic, _, ms, ls = struct.unpack("<4I", C.string_at(ptr, 16))
    value = ".".join(str(x) for x in (ms >> 16, ms & 65535, ls >> 16, ls & 65535))
    need(magic == 0xFEEF04BD and value == VERSION, "CFT_VERSION_MISMATCH")
    return value

def self_checks():
    # In-memory synthetic controls only, before cache reservation/network.
    need((crc_update(0xFFFFFFFF, b"123456789", crc_table()) ^ 0xFFFFFFFF) == 0xE3069283, "CRC32C_CONTROL")
    def build(extra=None):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            z.writestr("chrome-win64/chrome.exe", b"a")
            z.writestr("chrome-win64/chrome.dll", b"b")
            if extra is not None:
                z.writestr(extra, b"c")
        buffer.seek(0)
        return buffer
    with zipfile.ZipFile(build()) as z:
        records, size = inventory(z)
        need(len(records) == 2 and size == 2, "ZIP_POSITIVE_CONTROL")
    link = zipfile.ZipInfo("chrome-win64/link")
    link.create_system = 3
    link.external_attr = 0o120777 << 16
    negatives = ("chrome-win64/../escape", "/chrome-win64/absolute",
                 "chrome-win64/CON.txt", "chrome-win64/CHROME.EXE",
                 "chrome-win64/chrome.exe/child", "chrome-win64/stream:ads", link)
    for bad in negatives:
        refused = False
        try:
            with zipfile.ZipFile(build(bad)) as z:
                inventory(z)
        except RuntimeError:
            refused = True
        need(refused, "ZIP_NEGATIVE_CONTROL")
    print("CFT_CONTROLS=PASS crc32c=1 zip_positive=1 zip_negative=7", flush=True)

def main():
    global STAGE, ROOT
    need(os.name == "nt" and sys.version_info[:3] == (3,11,9) and not os.environ.get("CI") and not os.environ.get("GITHUB_ACTIONS"), "WINDOWS_SCOPE")
    need(len(sys.argv) == 2 and sys.argv[1] == "--one-acquisition", "EXACT_INVOCATION")
    python = Path(os.environ["LOCALAPPDATA"]) / "PilotODIN-C5" / "venv" / "Scripts" / "python.exe"
    need(Path(sys.executable) == python and sha_file(python, 1024**2) == PY_SHA, "PYTHON_IDENTITY")
    temp = Path(os.environ["TEMP"])
    plain(temp, True)
    ROOT = temp / CACHE
    need(not os.path.lexists(ROOT), "CACHE_EXISTS_RECONCILE_ONLY")
    need(shutil.disk_usage(temp).free >= 3 * 1024**3, "DISK_SPACE")
    self_checks()
    ROOT.mkdir()
    plain(ROOT, True)
    write_new(ROOT / "attempt.txt", OP.encode())
    print("CFT_STAGE=ATTEMPT_RESERVED", flush=True)
    meta, digest = acquire(ROOT)
    print("CFT_STAGE=ARCHIVE_CHECKSUMS_PASS", flush=True)
    records, expanded = extract(ROOT, digest)
    print("CFT_STAGE=SAFE_EXTRACTION_PASS", flush=True)
    STAGE = "BINARY_ADMISSION"
    binaries = {}
    for name in ("chrome.exe", "chrome.dll"):
        p = ROOT / "chrome-win64" / name
        binaries[name] = {"version": version_and_arch(p), "signer": signature(p), "sha256": sha_file(p, MAX_MEMBER)}
        need(binaries[name]["sha256"] == next(r["sha256"] for r in records if r["path"] == name), "SIGNED_BINARY_DRIFT")
    STAGE = "NOTICE_INVENTORY"
    notices = [r for r in records if re.search(r"(?i)(?:^|/)(?:about|licen[cs]e|notices?|copying|credits|third.party)(?:[_.-]|$)", r["path"])]
    dump(ROOT / "notice-inventory.json", {"scope":"private test only; no redistribution; binary notices require review", "files":notices})
    manifest = {"version": VERSION, "revision": REVISION, "platform": "win64", "archive_sha256": digest, "files": records}
    pin = dump(ROOT / "browser-manifest.json", manifest)
    result = {"operation": OP, "status": "STAGED_BINARY_CHECKS_PASS_NOTICE_REVIEW_PENDING",
              "archive_bytes": meta["bytes"], "generation": meta["generation"], "publisher_checks": sorted(meta["hashes"]),
              "archive_sha256": digest, "manifest_sha256": pin, "files": len(records), "expanded_bytes": expanded,
              "binaries": binaries, "notice_candidates": notices[:20], "notice_count": len(notices),
              "browser_launched": False, "acceptance_credit": 0}
    dump(ROOT / "terminal-receipt.json", result)
    print(json.dumps(result, separators=(",", ":")), flush=True)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        reason = str(e)
        if not re.fullmatch(r"[A-Z0-9_]{1,80}", reason):
            reason = type(e).__name__
        print(json.dumps({"operation": OP, "status": "STOP_NO_REPLAY", "stage": STAGE, "reason": reason,
                          "browser_launched": False, "acceptance_credit": 0}, separators=(",", ":")), flush=True)
        sys.exit(1)
