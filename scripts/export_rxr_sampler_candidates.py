"""Overlay the frozen v002 active sampler output on the existing bilingual RxR replay."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[1]
BASE = Path('crossing_analysis/rxr_seed2_400/run_20261123_01/exports')
OLD = BASE / 'random30_20261123_01'
NEW = BASE / 'sampler_v002_active_20261127_01'


def export(source):
    replay = source / 'outputs' / OLD
    scores = source / 'outputs/deviation_progress/rxr30_v006/run_20261123_01/jev/episodes'
    ids = json.loads((source / 'experiments' / OLD / 'sample.json').read_text())['episode_ids']
    cases = json.loads((replay / 'cases.js').read_text().removeprefix('const CASES = ').rstrip().removesuffix(';'))
    assert [c['id'] for c in cases] == ids and len(set(ids)) == 30
    summary = []
    for c in cases:
        score_file = scores / c['id'] / 'scores.json'
        raw = subprocess.check_output(['node', str(ROOT / 'scripts/replay_jev_online_sampling.cjs'),
                                       '--input', str(score_file), '--version', 'v002', '--mode', 'active'])
        result = json.loads(raw)
        assert result['received'] == len(c['pose']) - 1
        nodes = result['nodes']
        assert all(0 <= n['index'] <= n['emittedAt'] < result['received'] for n in nodes)
        c['candidates'] = nodes
        summary.append(dict(episode_id=c['id'], frames=len(c['pose']), candidates=nodes,
                            scores_sha256=hashlib.sha256(score_file.read_bytes()).hexdigest()))
    out = ROOT / 'outputs' / NEW
    out.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((replay / 'online_manifest.json').read_text())
    for name in manifest['assets']:
        if name != 'cases.js':
            target = out / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(replay / name, target)
    (out / 'cases.js').write_text('const CASES = '+json.dumps(cases,ensure_ascii=False,separators=(',',':'))+';\n')
    shutil.copyfile(ROOT / 'core/rxr_branch_replay.html', out / 'index.html')
    (out / 'online_manifest.json').write_text(json.dumps(manifest))
    (out / 'sampling.json').write_text(json.dumps(dict(version='v002',mode='active',cases=summary),indent=2))
    print(out, len(cases), sum(len(c['candidates']) for c in cases))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT, help='Checkout containing the archived outputs')
    export(parser.parse_args().source)
