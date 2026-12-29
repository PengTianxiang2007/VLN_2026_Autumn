"""Same geometric exclusions as study 42, on the disjoint back half of training."""
import csv
import gzip
import json
import tempfile
import os
from collections import Counter
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SOURCE=BASE/'run_20261226_44_reconsider'
sys.path.insert(0,str(BASE/'run_20261226_42_interface_train'))
from design import N,STRUCTURE,SOURCE_DIGEST,side,read,digest,once,table,BLOCKS,utc


def baseline(r):
    v=OUT.parent/SOURCE.name/f"round{r['block']}"/("episode-"+r['eid'])
    q=read(v/'scored.json')
    if q['alarm']:
        rec=v/'control/scored.json'
        native=read(rec)['original']
    else:
        rec=v/'scored.json'
        native=q['outcomes']['live']
    assert (q['eid'],q['seed'],native['episode_id'],native['scene'])==(r['eid'],100,r['eid'],r['scene'])
    actions=native['actions']
    assert 0<len(actions)<=500 and set(actions)<=set('SFLR') and 'S' not in actions[:-1]
    return actions,q['instruction'],rec


def main():
    import habitat_sim as hs
    import prepare
    assert (SOURCE/'summary.json').is_file(),'Complete the #44 native audit first'
    assert read(SOURCE/'summary.json')['all']['n']==N*BLOCKS
    src=STRUCTURE/'partition.csv'
    assert digest(src)==SOURCE_DIGEST
    with src.open() as f:rows=list(csv.DictReader(f))[N*BLOCKS:2*N*BLOCKS]
    for r in rows:r['block']=str(int(r['block'])-BLOCKS)
    assert len({r['route'] for r in rows})==len({r['eid'] for r in rows})==N*BLOCKS
    OUT.mkdir(parents=True,exist_ok=True)
    assets=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN'
    raw=assets/'r2r/train/train.json.gz'
    assert read(STRUCTURE/'selection.json')['train_gzip']==digest(raw)
    with gzip.open(raw,'rt') as f:db={str(r['episode_id']):r for r in json.load(f)['episodes']}
    assert digest(SOURCE/'paired.csv')=='e0d535c1751285a01dadd6b7a7b54c8d0ac036313be46223a06da8573ed73cee'
    data=[]
    meta=[]
    last=None
    with tempfile.TemporaryDirectory(prefix='evonav-interface-',dir='/tmp') as tmp:
        prepare.BASE=Path(tmp)
        for ref in rows:
            e=ref['eid']
            original=db[e]
            k=int(ref['block'])
            assert 0<=k<BLOCKS
            seq,text,file=baseline(ref)
            assert original['instruction']['instruction_text']==text
            scene=original['scene_id']
            assert Path(scene).stem==ref['scene']
            if last!=scene:
                nav=hs.PathFinder()
                assert nav.load_nav_mesh(str(assets/'evo_train'/Path(scene).with_suffix('.navmesh')))
                last=scene
            d=Path(tmp)/('episode-'+e)
            d.mkdir()
            with (d/'events.jsonl').open('w') as f:
                for idx,a in enumerate(seq,1):
                    ev=dict(kind='observation',frame=idx,executed=prepare.ACT['SFLR'.index(a)])
                    f.write(json.dumps(ev)+'\n')
            r=prepare.generate(original,nav)
            r.update(original=r.pop('text'),block=k)
            if r['status']=='ready':
                assert ''.join('SFLR'[i] for i in r['actions'][:r['t']])==seq[:r['t']]
                if r['goal_dist']<3:r['status']='near'
                elif r['moves']+6>64 or r['h']+6>=500:r['status']='budget_for_yaw'
                elif 1 not in r['actions'][r['t']:]:r['status']='no_translation'
                else:
                    r['side']=side(e,ref['scene'])
                    data.append({q:r[q] for q in ('eid','original','block','scene','t','h','actions','side',
                        'xyz','rotation','goal_dist','sh','dh','dt')})
            row={q:r.get(q) for q in 'block eid scene status t dt h dh moves goal_dist side'.split()}
            row.update(route=ref['route'],source=digest(file))
            meta.append(row)
            if len(meta)%192==0:print(len(meta),utc(),flush=True)
    path=OUT/'positions.json'
    once(path,data)
    table(HERE/'selection.csv',meta)
    print('status',Counter(v['status'] for v in meta))
    header=dict(source=digest(SOURCE/'summary.json'),baseline=digest(SOURCE/'paired.csv'),train=digest(src),positions=digest(path),
                candidates=digest(HERE/'selection.csv'),n=len(data),counts=Counter(q['status'] for q in meta))
    once(OUT/'manifest.json',header)
    if not data:raise ValueError('No eligible training routes. No policy can be evaluated.')
    print('positions',digest(path),utc())


if __name__=='__main__':main()
