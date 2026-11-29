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


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        # Never print a signed redirect URL or arbitrary environment details.
        print('STOP:', type(exc).__name__, str(exc) if isinstance(exc, RuntimeError) else 'input acquisition refused; preserve stage', file=sys.stderr)
        raise SystemExit(1)
