"""Small, explicit development entry point; never launches a release build."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
BRANCH = 'feature/live-dev-workspace-20261023'
CACHE = ROOT / '.pilotodin-dev-cache' / 'pillow'
PINS = (
    (14984289920, 66081602, '33e1209e2352a39ab7603970c94225e040c55a1285f6798b2e3e348ee27cb87d',
     'pillow-13.1.0.dev0-cp311-cp311-win_amd64.whl', 7323162,
     '4e8c4a96f05f51db4db02b186ff2697d61ecd10913eaf8d55ba5032c955ffe96'),
    (14985180992, 65786382, 'c8785e8a17b11655203645a08e4a3fa3e79da30dcabcdf9df7d2af76cc8a2863',
     'pillow-13.1.0.dev0-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl', 7577621,
     '1efce33464fee627feb788b97b6c709203b7eaa13a72c5226f3c2a51d08a714d'),
)


def matches(path, size, sha):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        return False
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() == sha


def extract_wheel(archive, dest, pin):
    _, size, sha, name, wheel_size, wheel_sha = pin
    if not matches(archive, size, sha):
        raise RuntimeError('Publisher archive identity mismatch; no extraction')
    with zipfile.ZipFile(archive) as z:
        member, = [m for m in z.infolist() if m.filename == name]
        if member.file_size != wheel_size or member.is_dir():
            raise RuntimeError('Wheel size mismatch')
        with z.open(member) as src, dest.open('xb') as out:
            out.write(src.read(wheel_size + 1))
    if not matches(dest, wheel_size, wheel_sha):
        raise RuntimeError('Wheel identity mismatch')


def sync_pillow(archive_dir=None):
    # Explicit owner-invoked recovery only. No installation, CI, or token changes.
    for path in (CACHE.parent, CACHE):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise RuntimeError('Unexpected cache path')
    CACHE.mkdir(parents=True, exist_ok=True)
    for pin in PINS:
        artifact, _, _, name, size, sha = pin
        dest = CACHE / name
        if matches(dest, size, sha):
            print(f'REUSE {name}')
            continue
        if dest.exists() or dest.is_symlink():
            raise RuntimeError(f'Existing cache entry does not match: {name}')
        with tempfile.TemporaryDirectory(dir=CACHE) as work:
            tmp = Path(work)
            wheel = tmp / name
            if archive_dir is None:
                gh = shutil.which('gh')
                if gh is None:
                    raise RuntimeError('GitHub CLI with existing authorised login required')
                archive = tmp / 'publisher.zip'
                with archive.open('xb') as out:
                    subprocess.run([gh, 'api', '--hostname', 'github.com',
                                    f'/repos/python-pillow/Pillow/actions/artifacts/{artifact}/zip'],
                                   cwd=ROOT, stdout=out, check=True, timeout=180)
            else:
                profile = 'windows' if 'win_amd64' in name else 'linux'
                archive = archive_dir / f'pillow-original-{profile}-{artifact}.zip'
            extract_wheel(archive, wheel, pin)
            if dest.exists() or dest.is_symlink():
                raise RuntimeError('Cache changed during sync')
            # No overwrite: the temporary directory is on the same filesystem.
            os.link(wheel, dest)
        print(f'READY {name}')
    print(f'Verified internal-use wheels: {CACHE}')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def update():
    if git('branch', '--show-current') != BRANCH:
        raise RuntimeError(f'Check out {BRANCH} first')
    if git('status', '--porcelain'):
        raise RuntimeError('Working tree has changes; nothing overwritten')
    subprocess.run(['git', 'pull', '--ff-only', 'origin', BRANCH], cwd=ROOT, check=True)


def launch_c5_stage_a():
    """Run owner-approved local tests directly in the invoking Windows terminal."""
    if os.name != 'nt':
        raise RuntimeError('C5 Stage A is Windows-only')
    script = ROOT / 'tools' / 'c5_local_stage_a.py'
    root = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5'
    if (root / 'stage-a-r3').exists() or (root / 'stage-a-r3').is_symlink():
        raise RuntimeError('Recovery stage already exists; preserve prior results')
    return subprocess.call([sys.executable, '-I', '-B', '-u', str(script), str(root)], cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('update', help='Fast-forward the clean active checkout')
    commands.add_parser('validate', help='Run or reconcile the approved local development bridge task')
    commands.add_parser('start', help='Launch the existing prepared Windows preview')
    commands.add_parser('status', help='Show source and corrected Pillow cache status')
    commands.add_parser('c5-stage-a', help='Run isolated owner-local Windows Stage A validation')
    commands.add_parser('c5-stage-b', help='Run isolated owner-local Windows Stage B Python/report validation')
    commands.add_parser('c5-font', help='Run isolated owner-local C5 font validation')
    commands.add_parser('c5-frontend', help='Run isolated owner-local C5 frontend validation')
    commands.add_parser('c5-final-inputs', help='Acquire bounded owner-local C5 final toolchain metadata and archive')
    commands.add_parser('c5-final-components', help='Acquire exact reviewed Rust compiler and std archives only')
    commands.add_parser('c5-final-tools', help='Extract and identify exact local final toolchains without execution')
    commands.add_parser('c5-final-regression', help='Run original eight isolated local Windows final regression checks')
    sync = commands.add_parser('sync-pillow', help='Recover only the pinned Pillow wheels; no install')
    sync.add_argument('--archive-dir', type=Path, help='Reuse existing exact publisher ZIPs without network')
    args = parser.parse_args()
    if args.command == 'validate':
        return subprocess.call([sys.executable, '-I', '-B', '-u', str(ROOT / 'tools' / 'dev_bridge.py')], cwd=ROOT)
    elif args.command == 'update':
        update()
    elif args.command == 'start':
        return subprocess.call([sys.executable, str(ROOT / 'tools' / 'live_dev.py')], cwd=ROOT)
    elif args.command == 'c5-stage-a':
        return launch_c5_stage_a()
    elif args.command == 'c5-stage-b':
        root = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5'
        return subprocess.call([sys.executable, '-I', '-B', '-u', str(ROOT / 'tools' / 'c5_local_stage_b.py'), str(root)], cwd=ROOT)
    elif args.command == 'c5-font':
        root = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5'
        return subprocess.call([sys.executable, '-I', '-B', '-u', str(ROOT / 'tools' / 'c5_local_font.py'), str(root)], cwd=ROOT)
    elif args.command == 'c5-frontend':
        root = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5'
        return subprocess.call([sys.executable, '-I', '-B', '-u', str(ROOT / 'tools' / 'c5_local_frontend.py'), str(root)], cwd=ROOT)
    elif args.command == 'c5-final-inputs':
        return subprocess.call([sys.executable, '-I', '-B', '-u', str(ROOT / 'tools' / 'c5_final_inputs.py')], cwd=ROOT)
    elif args.command == 'c5-final-components':
        return subprocess.call([sys.executable, '-I', '-B', '-u', str(ROOT / 'tools' / 'c5_final_inputs.py'), 'components'], cwd=ROOT)
    elif args.command == 'c5-final-tools':
        return subprocess.call([sys.executable, '-I', '-B', '-u', str(ROOT / 'tools' / 'c5_final_inputs.py'), 'extract'], cwd=ROOT)
    elif args.command == 'c5-final-regression':
        root = Path(os.environ['LOCALAPPDATA']) / 'PilotODIN-C5'
        return subprocess.call([sys.executable, '-I', '-B', '-u', str(ROOT / 'tools' / 'c5_local_final_regression.py'), str(root)], cwd=ROOT)
    elif args.command == 'sync-pillow':
        sync_pillow(args.archive_dir)
    else:
        print(f'Branch: {git("branch", "--show-current")} | HEAD: {git("rev-parse", "--short", "HEAD")}')
        for _, _, _, name, size, sha in PINS:
            print(('READY ' if matches(CACHE / name, size, sha) else 'MISSING/INVALID ') + name)
        print('Pillow cache is not a complete environment or C5 acceptance result.')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        raise SystemExit(1)
