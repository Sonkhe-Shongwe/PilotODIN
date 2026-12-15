"""Same-job output handoff for an isolated assembly candidate; no launcher."""
from pathlib import Path
import hashlib
import stat


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    path = Path(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink()
            and not getattr(info, 'st_file_attributes', 0) & 0x400
            and info.st_nlink == 1, 'UNSAFE_OUTPUT')
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    after = path.lstat()
    keys = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
    require(all(getattr(after, k) == getattr(info, k) for k in keys), 'OUTPUT_CHANGED')
    return {'bytes': info.st_size, 'sha256': sha}


def checked_output(root, relative):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root, 'OUTPUT_ROOT')
    rel = Path(relative)
    require(not rel.is_absolute() and all(x not in ('', '.', '..') and ':' not in x for x in rel.parts), 'OUTPUT_PATH')
    path = root / rel
    require(path.resolve(strict=True) == path, 'OUTPUT_REDIRECT')
    return path


def verify_engine(work, result):
    path = checked_output(work, 'engine/dist/pilotodin-engine.exe')
    row = result['engine']
    require(row['filename'] == path.name and identity(path) == {k: row[k] for k in ('bytes', 'sha256')}, 'ENGINE_IDENTITY')
    require(result['scope'] == 'FROZEN_ENGINE_BUILD_ONLY_NOT_LAUNCHED', 'ENGINE_SCOPE')
    return {'path': path, 'identity': identity(path)}


def verify_frontend(work, receipt):
    dist = checked_output(work, 'product/frontend/dist')
    expected = {}
    for row in receipt['files']:
        name = row['path']
        require(name not in expected and '\\' not in name, 'DIST_DUPLICATE')
        expected[name] = {k: row[k] for k in ('bytes', 'sha256')}
    observed = {}
    for file in dist.rglob('*'):
        require(not file.is_symlink() and not getattr(file.lstat(), 'st_file_attributes', 0) & 0x400, 'DIST_REDIRECT')
        if file.is_dir():
            continue
        name = file.relative_to(dist).as_posix()
        observed[name] = identity(checked_output(dist, name))
    require(observed == expected and 'index.html' in observed and bool(observed), 'DIST_IDENTITY')
    require(receipt['count'] == len(observed) and receipt['bytes'] == sum(x['bytes'] for x in observed.values()) and receipt['scope'] == 'RELEASE_FRONTEND_ONLY', 'DIST_RECEIPT')
    return {'path': dist, 'files': observed}
