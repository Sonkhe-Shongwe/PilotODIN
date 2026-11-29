"""Owner-local C5 final input acquisition; no extraction or execution."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tomllib
import urllib.parse
import urllib.request
import time
import shutil
import tarfile
import zipfile

RUST = 'https://static.rust-lang.org/dist/channel-rust-1.100.0.toml'
PS_NAME = 'PowerShell-7.6.10-win-x64.zip'
PS_URL = 'https://github.com/PowerShell/PowerShell/releases/download/v7.6.10/' + PS_NAME
PS_SIZE = 109626781
PS_SHA = '7d871531806eb1646264e4bbabd9f0c30c23355591bc756bb9909448c29ae166'
TARGET = 'x86_64-pc-windows-msvc'


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def plain_dir(path):
    st = path.lstat()
    need(stat.S_ISDIR(st.st_mode) and not path.is_symlink()
         and not getattr(st, 'st_file_attributes', 0) & 0x400, 'UNSAFE_DIRECTORY')


class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, origin):
        self.origin = origin
        self.count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlsplit(newurl)
        need(self.origin == PS_URL and self.count == 0 and req.full_url == PS_URL
             and code in (301, 302, 303, 307, 308) and u.scheme == 'https'
             and u.netloc == 'release-assets.githubusercontent.com', 'REDIRECT_REFUSED')
        self.count += 1
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, dest, cap, exact=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirect(url))
    req = urllib.request.Request(url, headers={'Accept-Encoding': 'identity', 'User-Agent': 'PilotODIN-C5-local-inputs'})
    deadline = time.monotonic() + 300
    digest = hashlib.sha256()
    total = 0
    with opener.open(req, timeout=30) as response:
        need(response.status == 200 and response.headers.get('Content-Encoding', 'identity') == 'identity', 'HTTP_RESPONSE')
        length = response.headers.get('Content-Length')
        if length is not None:
            need(length.isdecimal() and 0 < int(length) <= cap and (exact is None or int(length) == exact), 'HTTP_LENGTH')
        with dest.open('xb') as out:
            while True:
                need(time.monotonic() < deadline, 'TRANSFER_DEADLINE')
                chunk = response.read(min(65536, cap - total + 1))
                if not chunk:
                    break
                total += len(chunk)
                need(total <= cap and time.monotonic() < deadline, 'TRANSFER_BOUND')
                out.write(chunk)
                digest.update(chunk)
    need(total > 0 and (exact is None or total == exact), 'TRANSFER_SIZE')
    return digest.hexdigest()


def rust_pins(raw, checksum):
    tokens = checksum.decode('ascii').split()
    need(len(tokens) in (1, 2) and re.fullmatch('[0-9a-fA-F]{64}', tokens[0])
         and (len(tokens) == 1 or tokens[1].lstrip('*') == 'channel-rust-1.100.0.toml'), 'RUST_CHECKSUM_FORMAT')
    digest = hashlib.sha256(raw).hexdigest()
    need(digest == tokens[0].lower(), 'RUST_MANIFEST_HASH')
    data = tomllib.loads(raw.decode('utf-8'))
    need(data['manifest-version'] == '2' and data['date'] == '2026-11-12', 'RUST_MANIFEST_IDENTITY')
    rows = []
    for name in ('rustc', 'rust-std'):
        pkg = data['pkg'][name]
        item = pkg['target'][TARGET]
        expected = f'https://static.rust-lang.org/dist/2026-11-12/{name}-1.100.0-{TARGET}.tar.xz'
        need(pkg['version'].split()[0] == '1.100.0' and item['available'] is True
             and item['xz_url'] == expected and re.fullmatch('[0-9a-f]{64}', item['xz_hash']), 'RUST_COMPONENT_IDENTITY')
        rows.append({'name': name, 'url': expected, 'sha256': item['xz_hash']})
    return {'manifest_sha256': digest, 'components': rows}


def main():
    need(os.name == 'nt' and not os.environ.get('GITHUB_ACTIONS'), 'OWNER_WINDOWS_ONLY')
    root = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5'
    need(root.is_absolute() and root.resolve() == root, 'LOCAL_ROOT')
    for folder in (root, *root.parents):
        plain_dir(folder)
    stage = root / 'final-toolchain-inputs'
    stage.mkdir(exist_ok=False)
    print('Input directory:', stage, flush=True)
    # Separate known PowerShell archive from Rust binary acquisition, which is held.
    checksum = stage / 'channel-rust-1.100.0.toml.sha256'
    manifest = stage / 'channel-rust-1.100.0.toml'
    fetch(RUST + '.sha256', checksum, 4096)
    fetch(RUST, manifest, 4*1024**2)
    pins = rust_pins(manifest.read_bytes(), checksum.read_bytes())
    print('Rust publisher manifest verified; component binaries not downloaded', flush=True)
    with (stage / 'rust-pins.json').open('x', encoding='utf-8') as out:
        json.dump(pins, out, indent=2)
    digest = fetch(PS_URL, stage / PS_NAME, PS_SIZE, PS_SIZE)
    need(digest == PS_SHA, 'POWERSHELL_ARCHIVE_HASH')
    result = {'rust': pins, 'powershell': {'name': PS_NAME, 'bytes': PS_SIZE, 'sha256': digest},
              'status': 'ARCHIVE_AND_METADATA_ONLY_NO_EXTRACTION_OR_EXECUTION'}
    with (stage / 'summary.json').open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)
    print(json.dumps(result, indent=2), flush=True)



# Fixed independently reconciled owner-local evidence. Caps are engineering
# transfer ceilings, not claimed publisher byte sizes.
MANIFEST_SHA = '3051e859570f64a8c5acb9d09e87425db52c7d97287c67e8f6d57d7d34ef9258'
RUST_COMPONENTS = (
    ('rustc', '4f1f70145ab94e1036b6a9fb0a1fa1393352999701699aedab4dd2724047149e', 192*1024**2),
    ('rust-std', '24ad2f28791e08a573b9c7df5efa3ace884eecd1fa7e7f5b62c65f4b49bb4532', 64*1024**2),
)
INPUT_FILES = {
    'channel-rust-1.100.0.toml': (893976, MANIFEST_SHA),
    'channel-rust-1.100.0.toml.sha256': (92, '7759a37e28d41a09b4d67d0febfbed352a079c244e5ba694d517d361c7e7475e'),
    'rust-pins.json': (581, 'e25e7d0d28690794ee14d9887d5b2e3a1b2f793be1a4f8f6c74e1c45806d2efa'),
    'summary.json': (872, 'fd73c15a5099970530ad9a4680b150c0e71da451978bc575f24290bdc2c415cb'),
    PS_NAME: (PS_SIZE, PS_SHA),
}


def check_file(path, size, digest):
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and not path.is_symlink()
         and not getattr(st, 'st_file_attributes', 0) & 0x400 and st.st_size == size,
         'INPUT_FILE_IDENTITY: ' + path.name)
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    need(actual == digest, 'INPUT_HASH: ' + path.name)


def expected_components():
    return [{'name': name, 'url': f'https://static.rust-lang.org/dist/2026-11-12/{name}-1.100.0-{TARGET}.tar.xz',
             'sha256': digest} for name, digest, _ in RUST_COMPONENTS]


def reconcile_inputs(prior):
    plain_dir(prior)
    need({p.name for p in prior.iterdir()} == set(INPUT_FILES), 'PRIOR_INPUT_SET')
    for name, (size, digest) in INPUT_FILES.items():
        check_file(prior / name, size, digest)
    pins = rust_pins((prior / 'channel-rust-1.100.0.toml').read_bytes(),
                     (prior / 'channel-rust-1.100.0.toml.sha256').read_bytes())
    need(pins == {'manifest_sha256': MANIFEST_SHA, 'components': expected_components()}
         and json.loads((prior / 'rust-pins.json').read_bytes()) == pins, 'PIN_RECONCILIATION')
    need(json.loads((prior / 'summary.json').read_bytes()) ==
         {'rust': pins, 'powershell': {'name': PS_NAME, 'bytes': PS_SIZE, 'sha256': PS_SHA},
          'status': 'ARCHIVE_AND_METADATA_ONLY_NO_EXTRACTION_OR_EXECUTION'}, 'INPUT_SUMMARY')
    return pins


def acquire_components():
    need(os.name == 'nt' and not os.environ.get('GITHUB_ACTIONS'), 'OWNER_WINDOWS_ONLY')
    root = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5'
    need(root.is_absolute() and root.resolve() == root, 'LOCAL_ROOT')
    for folder in (root, *root.parents):
        plain_dir(folder)
    prior = root / 'final-toolchain-inputs'
    stage = root / 'final-toolchain-components'
    need(not stage.exists() and not stage.is_symlink(), 'COMPONENT_STAGE_EXISTS')
    pins = reconcile_inputs(prior)
    print('Prior metadata and PowerShell ZIP reverified; no repeat downloads', flush=True)
    stage.mkdir(exist_ok=False)
    print('Component directory:', stage, flush=True)
    rows = []
    for row, (name, digest, cap) in zip(pins['components'], RUST_COMPONENTS, strict=True):
        filename = name + '-1.100.0-' + TARGET + '.tar.xz'
        dest = stage / filename
        print('Acquiring', filename, 'maximum bytes', cap, flush=True)
        actual = fetch(row['url'], dest, cap)
        need(actual == digest, 'RUST_ARCHIVE_HASH: ' + name)
        size = dest.stat().st_size
        need(0 < size <= cap, 'RUST_ARCHIVE_SIZE: ' + name)
        check_file(dest, size, digest)
        rows.append({**row, 'filename': filename, 'bytes': size, 'sha256': actual, 'maximum_bytes': cap})
        with (stage / (name + '-receipt.json')).open('x', encoding='utf-8') as out:
            json.dump(rows[-1], out, indent=2)
        print('VERIFIED', filename, size, flush=True)
    result = {'status': 'RUST_ARCHIVES_VERIFIED_NO_EXTRACTION_OR_EXECUTION',
              'manifest_sha256': MANIFEST_SHA, 'components': rows,
              'powershell_reverified': {'bytes': PS_SIZE, 'sha256': PS_SHA}}
    with (stage / 'summary.json').open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)
    print(json.dumps(result, indent=2), flush=True)


# The exact reviewed hosted binary hashes are also checked here before any
# version invocation. Local evidence never substitutes for hosted acceptance.
COMPONENT_BYTES = (77945164, 23418404)
TOOL_HASHES = {
    'rustc': 'd4f8a0283de2dba0dc458cd13c333337d2b76c3649eb39e91c4acce618e661a1',
    'pwsh': 'e94166ed9f376559c1359bafb08bc49e463a494c330f67644ec1d9f1ffeb5ee5',
}


def checked_receipt(path):
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and not path.is_symlink()
         and not getattr(st, 'st_file_attributes', 0) & 0x400 and 0 < st.st_size <= 65536,
         'COMPONENT_RECEIPT: ' + path.name)
    return json.loads(path.read_bytes())


def reconcile_components(prior):
    plain_dir(prior)
    rows = []
    names = {'summary.json'}
    for row, (name, digest, cap), size in zip(expected_components(), RUST_COMPONENTS, COMPONENT_BYTES, strict=True):
        filename = name + '-1.100.0-' + TARGET + '.tar.xz'
        expected = {**row, 'filename': filename, 'bytes': size, 'maximum_bytes': cap}
        check_file(prior / filename, size, digest)
        receipt = name + '-receipt.json'
        need(checked_receipt(prior / receipt) == expected, 'COMPONENT_RECEIPT_MISMATCH: ' + name)
        names.update((filename, receipt))
        rows.append(expected)
    need({p.name for p in prior.iterdir()} == names, 'COMPONENT_INPUT_SET')
    need(checked_receipt(prior / 'summary.json') ==
         {'status': 'RUST_ARCHIVES_VERIFIED_NO_EXTRACTION_OR_EXECUTION',
          'manifest_sha256': MANIFEST_SHA, 'components': rows,
          'powershell_reverified': {'bytes': PS_SIZE, 'sha256': PS_SHA}}, 'COMPONENT_SUMMARY')
    return rows


def safe_parts(name):
    parts = name.rstrip('/').split('/')
    reserved = {'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$',
                *('COM' + x for x in '123456789¹²³'), *('LPT' + x for x in '123456789¹²³')}
    need(0 < len(parts) <= 40 and all(
        p and p not in ('.', '..') and len(p) <= 255 and p[-1] not in ' .'
        and not any(ord(c) < 32 or c in '<>:"\\|?*' for c in p)
        and p.split('.')[0].upper() not in reserved for p in parts),
        'UNSAFE_ARCHIVE_PATH: ' + repr(name[:200]))
    return tuple(parts)


class Extractor:
    def __init__(self, root):
        self.root = root
        self.names = {}
        self.files = {}

    def directory(self, parts):
        for n in range(1, len(parts)+1):
            key = '/'.join(parts[:n])
            folded = key.casefold()
            old = self.names.setdefault(folded, (key, 'dir'))
            need(old == (key, 'dir'), 'PATH_COLLISION: ' + key)
            path = self.root.joinpath(*parts[:n])
            path.mkdir(exist_ok=True)
            plain_dir(path)

    def member(self, parts, is_dir, size, stream=None):
        need(parts, 'EMPTY_DESTINATION')
        if is_dir:
            self.directory(parts)
            return
        self.directory(parts[:-1])
        key = '/'.join(parts)
        folded = key.casefold()
        need(folded not in self.names, 'DUPLICATE_DESTINATION: ' + key)
        self.names[folded] = (key, 'file')
        need(stream is not None and 0 <= size <= 512*1024**2, 'MEMBER_SIZE')
        path = self.root.joinpath(*parts)
        digest = hashlib.sha256()
        total = 0
        with path.open('xb') as out:
            while True:
                chunk = stream.read(min(65536, size-total+1))
                if not chunk:
                    break
                total += len(chunk)
                need(total <= size, 'MEMBER_LENGTH')
                out.write(chunk)
                digest.update(chunk)
        need(total == size, 'MEMBER_LENGTH')
        check_file(path, size, digest.hexdigest())
        self.files[key] = {'bytes': size, 'sha256': digest.hexdigest()}


def extract_rust(path, name, dest):
    component = name if name == 'rustc' else 'rust-std-' + TARGET
    top = name + '-1.100.0-' + TARGET
    seen = set()
    total = 0
    count = 0
    with tarfile.open(path, 'r|xz') as archive:
        for info in archive:
            count += 1
            total += info.size
            need(count <= 30000 and 0 <= total <= 2*1024**3
                 and (info.isdir() or info.isreg()) and not info.issparse()
                 and (not info.isdir() or info.size == 0), 'RUST_MEMBER_TYPE_OR_BOUND')
            parts = safe_parts(info.name)
            need(parts[0] == top, 'RUST_ARCHIVE_ROOT')
            key = '/'.join(parts).casefold()
            need(key not in seen, 'DUPLICATE_RUST_MEMBER')
            seen.add(key)
            if len(parts) == 1:
                need(info.isdir(), 'RUST_ROOT_TYPE')
                continue
            # Never run the publisher installer. Keep distribution metadata
            # separately, and merge only the component payload into the sysroot.
            if parts[1] == component and len(parts) > 2 and parts[2] != 'manifest.in':
                target = ('rust',) + parts[2:]
            elif parts[1] == component and len(parts) == 2:
                need(info.isdir(), 'RUST_COMPONENT_ROOT')
                continue
            else:
                target = ('notices', name) + parts[1:]
            if info.isdir():
                dest.member(target, True, 0)
            else:
                with archive.extractfile(info) as stream:
                    dest.member(target, False, info.size, stream)
    prefix = dest.root / 'notices' / name
    for notice in ('LICENSE-APACHE', 'LICENSE-MIT'):
        key = f'notices/{name}/{notice}'
        need(key in dest.files and dest.files[key]['bytes'] > 0, 'RUST_NOTICE_MISSING: ' + key)
    need((prefix / 'components').read_text(encoding='utf-8').split() == [component],
         'RUST_COMPONENT_LIST')
    need(f'notices/{name}/{component}/manifest.in' in dest.files, 'RUST_PAYLOAD_MANIFEST')
    return {'members': count, 'bytes': total}


def extract_powershell(path, dest):
    total = 0
    seen = set()
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        need(0 < len(infos) <= 30000, 'ZIP_MEMBER_COUNT')
        for info in infos:
            parts = safe_parts(info.filename)
            key = '/'.join(parts).casefold()
            total += info.file_size
            mode = stat.S_IFMT(info.external_attr >> 16)
            need(key not in seen and 0 <= total <= 2*1024**3 and not info.flag_bits & 1
                 and not info.external_attr & 0x400
                 and mode in (0, stat.S_IFDIR if info.is_dir() else stat.S_IFREG)
                 and (not info.is_dir() or info.file_size == 0), 'ZIP_MEMBER_TYPE_OR_BOUND')
            seen.add(key)
            if info.is_dir():
                dest.member(('pwsh',) + parts, True, 0)
            else:
                with archive.open(info) as stream:
                    dest.member(('pwsh',) + parts, False, info.file_size, stream)
    for notice in ('license.txt', 'thirdpartynotices.txt'):
        need(any(k.casefold() == 'pwsh/' + notice and v['bytes'] > 0
                 for k, v in dest.files.items()), 'POWERSHELL_NOTICE_MISSING: ' + notice)
    return {'members': len(infos), 'bytes': total}


def prepare_tools():
    need(os.name == 'nt' and not os.environ.get('GITHUB_ACTIONS'), 'OWNER_WINDOWS_ONLY')
    root = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5'
    need(root.is_absolute() and root.resolve() == root, 'LOCAL_ROOT')
    for folder in (root, *root.parents):
        plain_dir(folder)
    inputs = root / 'final-toolchain-inputs'
    components = root / 'final-toolchain-components'
    stage = root / 'final-tools'
    need(not stage.exists() and not stage.is_symlink(), 'TOOLS_STAGE_EXISTS')
    reconcile_inputs(inputs)
    rows = reconcile_components(components)
    need(shutil.disk_usage(root).free >= 7*1024**3, 'INSUFFICIENT_FREE_SPACE_7_GIB')
    stage.mkdir(exist_ok=False)
    print('Tool directory:', stage, flush=True)
    dest = Extractor(stage)
    stats = {}
    for row in rows:
        print('Extracting', row['name'], flush=True)
        stats[row['name']] = extract_rust(components / row['filename'], row['name'], dest)
    print('Extracting PowerShell', flush=True)
    stats['pwsh'] = extract_powershell(inputs / PS_NAME, dest)
    rust = stage / 'rust' / 'bin' / 'rustc.exe'
    pwsh = stage / 'pwsh' / 'pwsh.exe'
    lib = stage / 'rust' / 'lib' / 'rustlib' / TARGET / 'lib'
    plain_dir(lib)
    need(any(p.name.startswith('libstd-') and p.suffix == '.rlib' for p in lib.iterdir()), 'RUST_STD_NOT_FOUND')
    tools = {}
    for name, path in (('rustc', rust), ('pwsh', pwsh)):
        row = dest.files.get(path.relative_to(stage).as_posix())
        need(row is not None and row['bytes'] > 0, 'TOOL_NOT_FOUND: ' + name)
        tools[name] = {'path': str(path), **row, 'matches_reviewed_hosted_binary': row['sha256'] == TOOL_HASHES[name]}
    with (stage / 'tree.json').open('x', encoding='utf-8') as out:
        json.dump(dest.files, out, sort_keys=True, indent=2)
    result = {'status': 'LOCAL_TOOLCHAIN_EXTRACTED_NOT_EXECUTED', 'archives': stats,
              'files': len(dest.files), 'tools': tools, 'rust_target': TARGET,
              'tree_sha256': hashlib.sha256((stage / 'tree.json').read_bytes()).hexdigest()}
    with (stage / 'summary.json').open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)
    print(json.dumps(result, indent=2), flush=True)
    need(all(x['matches_reviewed_hosted_binary'] for x in tools.values()),
         'LOCAL_EXECUTABLE_HASH_REVIEW_REQUIRED')

if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['extract']:
            prepare_tools()
        elif sys.argv[1:] == ['components']:
            acquire_components()
        else:
            need(not sys.argv[1:], 'UNKNOWN_ARGUMENT')
            main()
    except Exception as exc:
        # Never print a signed redirect URL or arbitrary environment details.
        print('STOP:', type(exc).__name__, str(exc) if isinstance(exc, RuntimeError) else 'input acquisition refused; preserve stage', file=sys.stderr)
        raise SystemExit(1)
