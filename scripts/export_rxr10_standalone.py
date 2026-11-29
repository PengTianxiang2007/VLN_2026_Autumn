"""Export only the reviewed RxR episodes with the C11-style review template."""
import json
import os
from pathlib import Path
import shutil

root = Path(__file__).resolve().parents[1]
exports = root / 'outputs/deviation_progress/rxr30_v006/run_20261127_04_astra62_10/exports'
source = exports / 'review_map_20261127_01'
dest = exports / 'standalone_c11_20261127_01'
raw = (source / 'cases.js').read_text().removeprefix('const CASES = ').strip().removesuffix(';')
cases = [c for c in json.loads(raw) if c.get('review')]
assert len(cases) == 10
dest.mkdir(parents=True, exist_ok=False)
assets = ['cases.js']
for case in cases:
    folder = Path('assets') / case['id']
    shutil.copytree(source / folder, dest / folder, copy_function=os.link)
    assets.extend(str(p.relative_to(dest)) for p in sorted((dest / folder).iterdir()))
(dest / 'cases.js').write_text('const CASES = ' + json.dumps(cases, ensure_ascii=False) + ';\n')
shutil.copyfile(root / 'core/rxr_review_c11.html', dest / 'index.html')
(dest / 'online_manifest.json').write_text(json.dumps(dict(html='index.html', assets=assets)))
