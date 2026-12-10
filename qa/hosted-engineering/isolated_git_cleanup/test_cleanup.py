import hashlib, os, re, shutil, stat, subprocess, sys, tempfile
from pathlib import Path

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def pack_path(parts):
    return len(parts) == 4 and parts[:3] == ('.git', 'objects', 'pack') and re.fullmatch(r'pack-[0-9a-f]{40}\.(idx|pack|rev)', parts[3]) is not None

def loose_path(parts):
    return len(parts) == 4 and parts[:2] == ('.git', 'objects') and re.fullmatch(r'[0-9a-f]{2}', parts[2]) is not None and re.fullmatch(r'[0-9a-f]{38}', parts[3]) is not None

def remove_owned(root, runner, allow_loose):
    runner = runner.resolve(strict=True)
    need(root == root.resolve(strict=True) and root.parent == runner and root != runner, 'Cleanup scope')
    need(not getattr(root.lstat(), 'st_file_attributes', 0) & 0x400, 'Cleanup reparse point')
    def onerror(func, name, exc_info):
        path = Path(name)
        if os.name != 'nt' or func is not os.unlink or not isinstance(exc_info[1], PermissionError):
            raise exc_info[1]
        parts = path.relative_to(root).parts
        st = path.lstat()
        need(path.resolve() == path and stat.S_ISREG(st.st_mode) and getattr(st, 'st_file_attributes', 0) & 1 and not getattr(st, 'st_file_attributes', 0) & 0x400 and (pack_path(parts) or (allow_loose and loose_path(parts))), 'Unexpected cleanup refusal')
        for parent in path.parents:
            if parent == runner:
                break
            need(not getattr(parent.lstat(), 'st_file_attributes', 0) & 0x400, 'Cleanup reparse point')
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
        func(path)
    shutil.rmtree(root, onerror=onerror)

def git(root, *args, data=None):
    exe = os.environ.get('TEST_GIT') or shutil.which('git')
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0')
    return subprocess.run([exe, '-C', str(root), *args], input=data, capture_output=True, check=True, timeout=15, env=env).stdout.decode('ascii').strip()

def fixture(root, packed=False):
    root.mkdir()
    git(root, 'init', '--quiet', '--object-format=sha1')
    data = b'PilotODIN synthetic cleanup fixture\n'
    oid = git(root, 'hash-object', '-w', '--stdin', data=data)
    need(oid == hashlib.sha1(b'blob '+str(len(data)).encode()+b'\x00'+data).hexdigest(), 'object identity')
    loose = root / '.git' / 'objects' / oid[:2] / oid[2:]
    need(loose.is_file() and loose_path(loose.relative_to(root).parts), 'loose fixture')
    if packed:
        git(root, 'pack-objects', str(root / '.git' / 'objects' / 'pack' / 'pack'), data=(oid+'\n').encode())
        paths = sorted((root / '.git' / 'objects' / 'pack').glob('pack-*'))
        need(len(paths) >= 2 and all(pack_path(x.relative_to(root).parts) for x in paths), 'pack fixtures')
    else:
        paths = [loose]
    return paths

def check(label, ok):
    need(ok, label)
    print('CLEANUP_CHECK PASS '+label, flush=True)

def refuse(call, message):
    try:
        call()
    except RuntimeError as e:
        return str(e) == message
    return False

def main():
    base = Path(os.environ.get('RUNNER_TEMP') or tempfile.gettempdir()).resolve(strict=True)
    runner = Path(tempfile.mkdtemp(prefix='pilotodin-isolated-cleanup-', dir=base)).resolve(strict=True)
    print('CLEANUP_HOST '+sys.platform+' '+sys.version.split()[0], flush=True)
    root = runner / 'loose'
    loose, = fixture(root)
    check('real-loose-git-object', loose_path(loose.relative_to(root).parts))
    check('old-pack-only-classifier-refuses-loose', not pack_path(loose.relative_to(root).parts))
    check('malformed-object-rejected', not loose_path(('.git','objects','zz','0'*38)))
    check('unrelated-path-rejected', not loose_path(('work','objects','aa','0'*38)))
    check('extra-depth-rejected', not loose_path(('.git','objects','aa','0'*38,'extra')))
    check('root-scope-refused', refuse(lambda: remove_owned(runner, runner, True), 'Cleanup scope'))
    if os.name == 'nt':
        loose.chmod(stat.S_IREAD)
        check('windows-readonly-loose', bool(loose.stat().st_file_attributes & 1))
        check('original-loose-cleanup-refusal', refuse(lambda: remove_owned(root, runner, False), 'Unexpected cleanup refusal') and loose.exists())
    remove_owned(root, runner, True)
    check('corrected-loose-tree-removed', not root.exists())
    root = runner / 'packed'
    paths = fixture(root, packed=True)
    check('real-git-pack-files', all(pack_path(x.relative_to(root).parts) for x in paths))
    if os.name == 'nt':
        for p in paths:
            p.chmod(stat.S_IREAD)
        check('windows-readonly-pack', all(p.stat().st_file_attributes & 1 for p in paths))
    remove_owned(root, runner, True)
    check('pack-tree-removed', not root.exists())
    if os.name == 'nt':
        root = runner / 'negative'
        root.mkdir()
        bad = root / 'unrelated.txt'
        bad.write_bytes(b'not a git object')
        bad.chmod(stat.S_IREAD)
        check('unrelated-readonly-refused', refuse(lambda: remove_owned(root, runner, True), 'Unexpected cleanup refusal') and bad.exists() and bool(bad.stat().st_file_attributes & 1))
        bad.chmod(stat.S_IREAD | stat.S_IWRITE)
        remove_owned(root, runner, True)
        check('negative-fixture-removed', not root.exists())
    runner.rmdir()
    check('isolated-root-removed', not runner.exists())
    print('CLEANUP_RESULT '+('WINDOWS_PASS' if os.name == 'nt' else 'LINUX_SCOPE_PASS'), flush=True)

if __name__ == '__main__':
    main()
