"""Install or verify the pinned DualVLN assets in VLN_RESOURCE_ROOT. No model imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from concurrent.futures import ThreadPoolExecutor

BASE = Path(__file__).resolve().parents[1]
MANIFEST = BASE/'backbone/dualvln/assets.json'


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(8<<20), b''):
            digest.update(block)
    return digest.hexdigest()


def artifacts(root):
    manifest = json.loads(MANIFEST.read_bytes())
    revision = manifest['revision']
    for repo, files in manifest['weights'].items():
        for name, spec in files.items():
            dest = root/'models'/repo.rsplit('/',1)[1]/name
            url = f'https://www.modelscope.cn/api/v1/models/{repo}/repo?Revision=master&FilePath={name}'
            yield dest, spec['sha256'], url
    for name, sha in manifest['files'].items():
        source = manifest['source']
        yield (root/'software/dualvln/upstream'/name, sha,
               f'https://raw.githubusercontent.com/{source}/{revision}/{name}')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify-only',action='store_true')
    args = ap.parse_args()
    root = Path(os.environ.get('VLN_RESOURCE_ROOT', BASE.parents[2]/'resources')).resolve()
    cache = root/'cache/dualvln'
    os.umask(0o077)
    cache.mkdir(parents=True,exist_ok=True)

    def install(task):
        dest, expected, url = task
        if not dest.is_file():
            if args.verify_only:
                raise FileNotFoundError(dest)
            dest.parent.mkdir(parents=True,exist_ok=True)
            part = cache/(expected+'.part')
            if not part.is_file() or sha256(part)!=expected:
                subprocess.run(['curl','-fLsS','--retry','3','--connect-timeout','15',
                                '-C','-','-o',str(part),url],check=True)
            if sha256(part)!=expected:
                raise RuntimeError('Unexpected digest for '+str(part))
            os.link(part,dest)
            part.unlink()
        elif sha256(dest)!=expected:
            raise RuntimeError('Content differs, refusing to overwrite '+str(dest))
        print('OK',dest.relative_to(root),flush=True)

    with ThreadPoolExecutor(4) as executor:
        list(executor.map(install,artifacts(root)))


if __name__=='__main__':
    main()
