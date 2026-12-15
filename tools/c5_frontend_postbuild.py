"""C5 post-build dependency verification; no execution or mutation."""
import hashlib
import json
from pathlib import Path
import re
import stat


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def plain(path):
    st = path.lstat()
    require(not path.is_symlink() and not getattr(st, 'st_file_attributes', 0) & 0x400,
            'LINKED_PATH: ' + path.name)
    return st


def directory(path):
    require(stat.S_ISDIR(plain(path).st_mode), 'EXPECTED_DIRECTORY: ' + path.name)
    return path


def regular(path):
    st = plain(path)
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, 'EXPECTED_FILE: ' + path.name)
    return st


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def graph(work, expected, *, postbuild=False):
    work = Path(work)
    modules = directory(work / 'node_modules')
    observed = {}
    for entry in modules.iterdir():
        if entry.name == '.bin':
            directory(entry)
            continue
        if entry.name == '.package-lock.json':
            regular(entry)
            continue
        if entry.name == '.vite-temp':
            require(postbuild, 'VITE_TEMP_BEFORE_BUILD')
            directory(entry)
            require(not any(entry.iterdir()), 'VITE_TEMP_NOT_EMPTY')
            continue
        directory(entry)
        packages = list(entry.iterdir()) if entry.name.startswith('@') else [entry]
        if not packages:
            # The pinned lock includes @napi-rs/lzma-linux-x64-gnu, optional
            # and Linux-only; npm may leave its empty scope on Windows.
            require(entry.name == '@napi-rs' and not any(
                key.startswith('node_modules/@napi-rs/') for key in expected),
                'UNEXPECTED_EMPTY_PACKAGE_SCOPE: ' + entry.name)
            continue
        for package in packages:
            directory(package)
            path = package / 'package.json'
            st = regular(path)
            require(0 < st.st_size <= 2*1024**2, 'PACKAGE_METADATA_SIZE')
            doc = json.loads(path.read_bytes(), object_pairs_hook=unique_pairs,
                             parse_constant=lambda _: require(False, 'NONFINITE_JSON'))
            key = package.relative_to(work).as_posix()
            require(doc['name'] == key.removeprefix('node_modules/'), 'INSTALLED_NAME')
            observed[key] = doc['version']
    require(observed == expected, 'INSTALLED_GRAPH')
    return observed


def build_receipt(log, dist):
    """Check retained output against the already successful Vite log, read-only."""
    text = re.sub(r'\x1b\[[0-9;]*m', '', log)
    require('1662 modules transformed.' in text and 'built in 5.90s' in text,
            'BUILD_RECEIPT')
    outputs = {}
    for line in text.splitlines():
        match = re.match(r'^dist/([^\s]+)\s+([\d,.]+) kB\s*[|│] gzip:', line)
        if match:
            name, size = match.groups()
            # Vite omits gzip size for some assets; handle both forms below.
            outputs[name] = float(size.replace(',', '')) * 1000
        else:
            match = re.match(r'^dist/([^\s]+)\s+([\d,.]+) kB\s*$', line)
            if match:
                name, size = match.groups()
                outputs[name] = float(size.replace(',', '')) * 1000
    require('index.html' in outputs and any(n.endswith('.js') for n in outputs)
            and any(n.endswith('.css') for n in outputs), 'BUILD_OUTPUT_RECEIPT')
    dist = directory(Path(dist))
    observed = {}
    for name, size in outputs.items():
        path = dist / name
        require(path.resolve().is_relative_to(dist.resolve()), 'BUILD_OUTPUT_PATH')
        for parent in path.parents:
            if parent == dist:
                break
            directory(parent)
        st = regular(path)
        require(abs(st.st_size - size) <= 5.01, 'BUILD_OUTPUT_SIZE: ' + name)
        observed[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return observed
