"""Lock the three paired StreamVLN cohorts and their historical references."""
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FULL = HERE.parent/'run_20261229_v3_prompt_01/b_full'
PRIOR = HERE.parent/'run_20261230_v3b_rxr_de_02'
SOURCE = ROOT/'experiments/agent_recovery/evo_recovery_v002/reproductions/native_r2.json'
ARMS = {'no_spatiotemporal':('progress',), 'no_progress':('spatiotemporal',), 'neither':()}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lock(path, data):
    if path.exists():
        if path.read_bytes()!=data:
            raise ValueError(f'Existing input differs: {path}')
    else:
        path.write_bytes(data)


def encode(data):
    return (json.dumps(data,ensure_ascii=False,indent=1)+'\n').encode()


def main():
    assert sha(FULL/'paired.csv')=='167c867aee95e4e388356298f68eeea1a33675969c1939c899875a8ae66a9de7'
    assert sha(SOURCE)=='c30ba8de073edb3c679b86c7a350e21f5e01827dcd42ba13792507cbecf3f65e'
    for name in ('source_b.json','b.md'):
        lock(HERE/name,(PRIOR/name).read_bytes())
    lock(HERE/'full_b.csv',(FULL/'paired.csv').read_bytes())
    locked = json.loads((HERE/'source_b.json').read_bytes())['protocol']
    original = json.loads(SOURCE.read_bytes())
    ids = (FULL/'episodes.txt').read_text().split()
    with (HERE/'full_b.csv').open() as f:
        full = list(csv.DictReader(f))
    assert len(ids)==len(set(ids))==len(full)==100 and locked['ids']==ids
    assert [r['episode'] for r in full]==ids and set(ids)==set(original['episodes'])
    assert (original['expert'],original['seed'],original['budget'])==('streamvln',100,500)
    archive = Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN/opennav100/rand100.json.gz'
    with gzip.open(archive,'rt') as f:
        data = {str(e['episode_id']):e for e in json.load(f)['episodes']}
    assert set(data)==set(ids)
    scores = {}
    for row in full:
        eid = row['episode']
        source = original['episodes'][eid]
        ep = data[eid]
        digest = hashlib.sha256(ep['instruction']['instruction_text'].encode()).hexdigest()
        assert source['instruction']==digest and source['scene']==Path(ep['scene_id']).stem
        assert row['seed']=='100' and int(row['before'])==source['success']
        assert abs(float(row['base_spl'])-source['spl'])<1e-6
        scores[eid] = {k:source[k] for k in ('instruction','scene','success','spl')}
    for group, keep in ARMS.items():
        run = HERE/group
        run.mkdir(exist_ok=True)
        lock(run/'episodes.txt',(FULL/'episodes.txt').read_bytes())
        lock(run/'native.json',encode(dict(expert='streamvln',benchmark='opennav100',seed=100,
             budget=500,source=str(SOURCE.relative_to(ROOT)),source_sha256=sha(SOURCE),episodes=scores)))
        lock(run/'candidate.json',encode(dict(prompt='b',prompt_sha256=sha(HERE/'b.md'),
             tier='default',pairs=4,benchmark='opennav100',expert='streamvln',n=100,
             reference_sha256=sha(run/'native.json'),ids_sha256=sha(run/'episodes.txt'),
             full_sha256=sha(HERE/'full_b.csv'),recovery_reads=keep)))
    print(len(ids),'matched IDs per arm, seed 100. Native and full B successes:',
          sum(r['success'] for r in scores.values()),sum(int(r['success']) for r in full))


if __name__=='__main__':
    main()
