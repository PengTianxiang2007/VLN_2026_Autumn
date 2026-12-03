"""Stage the five ModelScope repositories offline, or install a downloaded snapshot."""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'scripts'))
from prepare_r2r import EPISODES_SHA, sha256
from core.paths import resource_root

REPOS = {
    'rxr500': 'RxR-CE-Online500-20261201',
    'rxr': 'RxR-CE-v0',
    'r2r': 'R2R-CE-v1-3',
    'scenes': 'Matterport3D-Habitat',
    'model': 'StreamVLN-R2R-RxR-v1-3',
}
ARCHIVES = {
    'rxr': ('RxR_VLNCE_v0.zip', 'c6f26f084ebafd71d759472e38cea9aaa417687eb8fa8f3c7bcb65e4e670ceb0'),
    'r2r': ('R2R_VLNCE_v1-3.zip', EPISODES_SHA),
    'scenes': ('mp3d_habitat.zip', '470948ee78ff4d6dc4c4870395d1e790a0f15c72065d1f62cdd229b2bcbe0d36'),
}
CAPTURE_SUMS = PROJECT / 'experiments/reproduction/streamvln_rxr/online500_20261201/SHA256SUMS'
MODEL_NAME = 'StreamVLN_R2R_v1_3'


def entries(key, root, captures):
    """Yield (hub path, installed path, frozen digest)."""
    if key in ARCHIVES:
        name, digest = ARCHIVES[key]
        yield name, root / 'assets/StreamVLN' / name, digest
    elif key == 'rxr500':
        for row in CAPTURE_SUMS.read_text().splitlines():
            digest, name = row.split('  ', 1)
            yield name, captures / name, digest
        yield 'SHA256SUMS', captures / 'SHA256SUMS', sha256(CAPTURE_SUMS)
    else:
        models = json.loads((PROJECT / 'migration/r2r_models.json').read_text())
        for folder, model in models.items():
            for name, digest in model['sha256'].items():
                remote = name if folder == MODEL_NAME else f'{folder}/{name}'
                yield remote, root / 'models' / folder / name, digest


def place(src, dst, expected):
    """Verify before exposing a new file. Preserve existing resource files."""
    def check(path):
        if sha256(path) != expected:
            raise ValueError(f'SHA256 mismatch: {path}')

    if dst.exists():
        check(dst)
        return
    src = src.resolve(strict=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.stat().st_dev == dst.parent.stat().st_dev:
        check(src)
        try:
            os.link(src, dst)
            return
        except OSError as exc:
            if exc.errno == errno.EEXIST:
                check(dst)
                return
            if exc.errno not in (errno.EXDEV, errno.EPERM, errno.EOPNOTSUPP):
                raise
    with tempfile.NamedTemporaryFile(dir=dst.parent) as tmp, src.open('rb') as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            tmp.write(block)
            h.update(block)
        if h.hexdigest() != expected:
            raise ValueError(f'SHA256 mismatch: {src}')
        tmp.flush()
        try:
            os.link(tmp.name, dst)
        except FileExistsError:
            check(dst)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['stage', 'download', 'install'])
    parser.add_argument('--folder', type=Path, help='Directory containing one folder per hub repository')
    parser.add_argument('--captures', type=Path, help='Source of the 45 release assets when staging')
    parser.add_argument('--only', choices=REPOS, nargs='+', default=list(REPOS))
    args = parser.parse_args()
    root = resource_root()
    folder = args.folder or root / 'cache' / ('modelscope-migration-20261203' if args.action == 'stage' else 'modelscope-downloads')
    captures = root / 'assets' / REPOS['rxr500']
    if args.action == 'stage' and args.captures:
        captures = args.captures
    for key in args.only:
        repo = folder / REPOS[key]
        if args.action == 'download':
            subprocess.run(
                ['ms-hub', 'download', f'TianxiangPeng/{REPOS[key]}', '--repo-type',
                 'model' if key == 'model' else 'dataset', '--local-dir', str(repo)],
                env={**os.environ, 'MODELSCOPE_CACHE': str(root / 'cache/modelscope')}, check=True,
            )
        files = list(entries(key, root, captures))
        if args.action == 'stage':
            expected = {name for name, _, _ in files} | {'README.md', 'SHA256SUMS'}
            if repo.exists():
                extras = {p.relative_to(repo).as_posix() for p in repo.rglob('*') if p.is_file()} - expected
                if extras:
                    raise ValueError(f'Unexpected files in upload directory {repo}: {sorted(extras)}')
        size = 0
        for name, local, digest in files:
            remote = repo / name
            if key == 'model' and name == 'config.json':
                upstream = local.with_name('config.upstream.json')
                if upstream.is_file() and (args.action == 'stage' or (local.is_file() and sha256(local) != digest)):
                    if args.action != 'stage':
                        original = json.loads(upstream.read_bytes())
                        configured = json.loads(local.read_bytes())
                        if Path(configured['mm_vision_tower']).name == Path(original['mm_vision_tower']).name:
                            configured['mm_vision_tower'] = original['mm_vision_tower']
                        if configured != original:
                            raise ValueError(f'Existing model configuration differs: {local}')
                    local = upstream
            src, dst = (local, remote) if args.action == 'stage' else (remote, local)
            place(src, dst, digest)
            size += dst.stat().st_size
        if args.action == 'stage':
            if key != 'rxr500':
                sums = ''.join(f'{digest}  {name}\n' for name, _, digest in files)
                (repo / 'SHA256SUMS').write_text(sums)
            shutil.copyfile(Path(__file__).parent / 'cards' / f'{key}.md', repo / 'README.md')
        print(f'{args.action}: {REPOS[key]} | {len(files)} files | {size:,} bytes', flush=True)


if __name__ == '__main__':
    main()
