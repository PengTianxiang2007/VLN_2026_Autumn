"""Restore R2R-CE v1-3 resources for a fresh Linux x86_64 checkout."""
import argparse
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote
import zipfile
import zlib

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from core.paths import CHECKPOINTS, resource_root

EPISODES = 'R2R_VLNCE_v1-3'
EPISODES_SHA = 'e2a81331524a6ca9a987d014a1affcb3b7174240cfae3647532bbaf68ef18404'
EPISODES_URL = 'https://drive.usercontent.google.com/download?id=1T9SjqZWyR2PCLSXYkFckfDeIs6Un0Rjm&export=download&confirm=t'
FLASH = {
    'streamvln': ('StreamVLN', '2.7.0.post2', '2.1', 'a0d7a126d77885cd49de710f9bc7f008565ddef27f63b9fe2c1f1d05396e43bc'),
    'janusvln': ('JanusVLN', '2.7.1.post4', '2.5', 'd576e1c36905e58646dfa6ecef413b0315352587a4ba5b0acf301da55931151f'),
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as src:
        for block in iter(lambda: src.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def fetch(target, expected, urls):
    if target.exists():
        if sha256(target) != expected:
            raise ValueError(f'Existing file has a different SHA256: {target}')
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + '.part')
    if partial.exists() and sha256(partial) == expected:
        os.link(partial, target)
        partial.unlink()
        return
    for url in urls:
        print(f'Downloading {target.name}', flush=True)
        resume = partial.exists()
        for use_range in ([True, False] if resume else [False]):
            options = ['-C', '-'] if use_range else []
            result = subprocess.run(['curl', '-fL', '--retry', '2', '--connect-timeout', '20',
                                     '--speed-limit', '1024', '--speed-time', '90',
                                     *options, '-o', str(partial), url])
            if result.returncode:
                if use_range and result.returncode in (22, 33, 36):
                    continue
                break
            if sha256(partial) == expected:
                os.link(partial, target)
                partial.unlink()
                return
            partial.unlink()
    raise RuntimeError(f'Download or SHA256 check failed for {target}. An upstream copy can be placed here.')


def extract_member(archive, member, target):
    entry = archive.getinfo(member)
    if target.exists():
        if target.stat().st_size != entry.file_size:
            raise ValueError(f'Conflicting extracted file: {target}')
        checksum = 0
        with target.open('rb') as src:
            for block in iter(lambda: src.read(4 * 1024 * 1024), b''):
                checksum = zlib.crc32(block, checksum)
        if checksum != entry.CRC:
            raise ValueError(f'Existing extracted file failed CRC: {target}')
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent) as tmp:
        with archive.open(entry) as src:
            shutil.copyfileobj(src, tmp)
        tmp.flush()
        os.link(tmp.name, target)


def prepare_data(assets, scene_archive):
    archive_path = assets / (EPISODES + '.zip')
    val = assets / 'r2r/val_unseen/val_unseen.json.gz'
    if archive_path.exists() or not val.is_file():
        fetch(archive_path, EPISODES_SHA, [EPISODES_URL])
        with zipfile.ZipFile(archive_path) as archive:
            for split in ('train', 'val_seen', 'val_unseen', 'test'):
                rel = f'{split}/{split}.json.gz'
                extract_member(archive, f'{EPISODES}/{rel}', assets / 'r2r' / rel)
    with gzip.open(val, 'rt') as src:
        episodes = json.load(src)['episodes']
    scenes = sorted({Path(e['scene_id']).stem for e in episodes})
    if len(episodes) != 1839 or len(scenes) != 11 or any(not re.fullmatch(r'[A-Za-z0-9]+', s) for s in scenes):
        raise ValueError('Expected R2R-CE v1-3 val_unseen with 1839 episodes and 11 scenes')
    missing = [s for s in scenes if any(not (assets / 'mp3d' / s / (s + ext)).is_file()
                                         or not (assets / 'mp3d' / s / (s + ext)).stat().st_size
                                         for ext in ('.glb', '.navmesh'))]
    if missing:
        path = scene_archive or assets / 'mp3d_habitat.zip'
        if not path.is_file():
            raise FileNotFoundError(f'Missing {len(missing)} MP3D scenes. Supply the licensed Habitat ZIP via '
                                    f'--mp3d-archive, or install the scenes under {assets / "mp3d"}. See docs/NEW_SERVER.md')
        with zipfile.ZipFile(path) as archive:
            members = set(archive.namelist())
            for scene in missing:
                for ext in ('.glb', '.navmesh', '.house', '_semantic.ply'):
                    rel = f'mp3d/{scene}/{scene}{ext}'
                    if ext in ('.glb', '.navmesh') or rel in members:
                        extract_member(archive, rel, assets / rel)
    print(f'R2R-CE val_unseen ready: {len(episodes)} episodes, {len(scenes)} scenes.')


def software(root, backbone):
    package = 'habitat-sim-0.2.4-py3.9_headless_bullet_linux_f179b584bcd713c5a2a998132211e2cae881d6d1.tar.bz2'
    fetch(root / 'software/StreamVLN/habitat-sim-0.2.4-py3.9-headless-bullet.tar.bz2',
          '5e833354536f8e2b69995b58d737fa115ef2df4c56dd8e5c082867f91696facd',
          ['https://conda.anaconda.org/aihabitat/linux-64/' + package])
    if backbone == 'asenavln':
        code = json.loads((PROJECT / 'migration/asenavln.json').read_text())['inference']
        base = f"https://raw.githubusercontent.com/{code['repo']}/{code['revision']}/asena_vln/"
        for filename, expected in code['sha256'].items():
            fetch(root / 'software/asena/upstream/asena_vln' / filename, expected, [base + filename])
        return
    directory, version, torch_version, expected = FLASH[backbone]
    wheel = f'flash_attn-{version}+cu12torch{torch_version}cxx11abiFALSE-cp39-cp39-linux_x86_64.whl'
    url = f'https://github.com/Dao-AILab/flash-attention/releases/download/v{version}/{quote(wheel)}'
    fetch(root / 'software' / directory / wheel, expected, [url])


def weights(root, backbone):
    if backbone == 'asenavln':
        model = json.loads((PROJECT / 'migration/asenavln.json').read_text())['weights']
        base = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/"
        for filename, expected in model['sha256'].items():
            fetch(root / 'models' / CHECKPOINTS[backbone] / filename, expected, [base + filename])
        return
    if backbone == 'janusvln':
        subprocess.run([sys.executable, str(PROJECT / 'backbone/janusvln/scripts/download_checkpoint.py')], check=True)
        return
    models = json.loads((PROJECT / 'migration/r2r_models.json').read_text())
    for name, model in models.items():
        for filename, expected in model['sha256'].items():
            target = root / 'models' / name / filename
            # Older installations localized only mm_vision_tower in config.json.
            original = target.with_name('config.upstream.json')
            if name == 'StreamVLN_R2R_v1_3' and filename == 'config.json' and target.is_file() and original.is_file():
                if sha256(original) == expected:
                    local, upstream = json.loads(target.read_bytes()), json.loads(original.read_bytes())
                    if Path(local['mm_vision_tower']).name == Path(upstream['mm_vision_tower']).name:
                        local['mm_vision_tower'] = upstream['mm_vision_tower']
                    if local == upstream:
                        continue
            tokenizer = model.get('tokenizer', {})
            source = tokenizer if filename in tokenizer.get('files', []) else model
            rel = f"/{source['repo']}/resolve/{source['revision']}/{filename}"
            fetch(target, expected, ['https://hf-mirror.com' + rel, 'https://huggingface.co' + rel])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('component', choices=['data', 'software', 'weights'])
    parser.add_argument('--backbone', choices=CHECKPOINTS, default='streamvln')
    parser.add_argument('--mp3d-archive', type=Path, help='Licensed Habitat scene ZIP containing mp3d/<id>/')
    args = parser.parse_args()
    root = resource_root()
    if root == PROJECT or PROJECT in root.parents:
        parser.error('VLN_RESOURCE_ROOT must be outside the Git checkout.')
    root.mkdir(parents=True, exist_ok=True)
    with (root / '.vln_r2r_prepare.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.component == 'data':
            prepare_data(root / 'assets/StreamVLN', args.mp3d_archive)
        elif args.component == 'software':
            software(root, args.backbone)
        else:
            weights(root, args.backbone)


if __name__ == '__main__':
    main()
