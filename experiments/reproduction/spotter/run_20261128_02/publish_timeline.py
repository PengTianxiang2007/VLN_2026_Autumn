"""Publish this run's verified snapshot, optionally when all five paired cases finish."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
RUN = PROJECT/'outputs/spotter/run_20261128_02'
parser = argparse.ArgumentParser()
parser.add_argument('--when-scored', action='store_true')
args = parser.parse_args()
final = args.when_scored
tag = 'pair5_01' if final else 'control5_01'
release = 'spotter_timing_20261128_'+tag
source = RUN/'exports'/tag/'index.html'
if final:
    life = RUN/'spotter_20261128_02_pair-lifecycle.jsonl'
    while not (life.exists() and any(json.loads(l)['stage']=='scored all five' for l in life.read_text().splitlines() if l)):
        time.sleep(60)
    subprocess.run(['/tmp/spotter-3112-20261128-01-sim/bin/python', HERE/'export_timeline.py',
                    source,'--final'],check=True)
destination = PROJECT/'outputs/visualization_publishing'/release
subprocess.run([sys.executable,'-B','scripts/prepare_online_visualization.py','--html',source,
                '--destination',destination],cwd=PROJECT,check=True)
manifest=json.loads((destination/'online_manifest.json').read_text())
sys.path.insert(0,str(PROJECT/'scripts'))
import publish_visualization
sys.argv=['publish_visualization','--html',str(destination/manifest['html']),'--name',release]
for asset in manifest['assets']:
    sys.argv.extend(['--asset',asset])
status=publish_visualization.main()
if status:
    raise SystemExit(status)
url=f'http://134.175.18.101/vln/{release}/{manifest["html"]}'
with (HERE/'README.md').open('a') as f:
    print(f'\n{datetime.now(timezone.utc).isoformat()} 发布 [{tag}]({url})。源文件 {source.relative_to(PROJECT)}，SHA256 {hashlib.sha256(source.read_bytes()).hexdigest()}。标准发布远程校验与公网验证通过。',file=f)
