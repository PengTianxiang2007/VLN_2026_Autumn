"""Fixed splits and controls. No post-intervention trajectory is read by allocation."""
import csv
import gzip
import io
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
TRAIN=HERE.parent/'run_20261226_35_scenes'
HOLD=HERE.parent/'run_20261226_15_reserved'
LONG=HERE.parent/'run_20261226_24_rxr'
BASE=HERE.parent/'run_20261226_05_transfer'
sys.path[:0]=[str(ROOT),str(HERE.parent),str(TRAIN),str(BASE),str(LONG)]
from partition import key,normalize,stable,write,task_list,ASSET
from split import trajectory,db
import learn_scenes as train
from scripts.evo_workers import digest
from scripts.evo_episodes import read
from core.evo_turnback.arc import threshold,empty,update

SHA=dict(open='a285d03647fa189947df41479e84e35fc8bfea151962078cfe9b09584473d7f0',
         r2r='d0c1056eee3bd5d6f12adb586cc23ace47d4de86579cfa3dac793d2ef8949dee',
         rxr='1f8ae6e6d434d4bfc19a3f1b840a9c0cd74e2897dfddad12193edc7bfb4ee298')
CONTROLS={'native':'native','clear':'clear','initial':0,'ninety':90,'arrival':'arrival'}
SPLITS=list(SHA)
REFS=['native','initial','ninety','arrival']


def allocate():
    tasks,op,_=task_list()
    long=db()
    assert digest(ASSET/'opennav100/rand100.json.gz')==SHA['open']
    records=[]
    occupied={q['scene'] for q in train.rows()}
    used=set()
    for block in SPLITS:
        source=long if block=='rxr' else tasks
        if block!='open':
            path=(HOLD if block=='r2r' else LONG)/'partition.csv'
            assert digest(path)==SHA[block]
            with path.open() as f:manifest={q['eid']:q for q in csv.DictReader(f)}
            subset=manifest.keys()
        else:subset=op
        assert len(subset)==100
        for e in sorted(subset,key=lambda v:(key(source[v])[0],int(v))):
            task=source[e]
            scene=key(task)[0]
            assert scene not in occupied
            if block=='r2r':
                assert manifest[e]['path']==stable('evo-path-v1',key(task))
                assert manifest[e]['text']==stable('evonav-15-text-v1',normalize(task))
            elif block=='rxr':
                assert manifest[e]['path']==stable('evonav-24-path',trajectory(task))
                assert manifest[e]['text']==stable('evonav-24-text',normalize(task))
            if block!='open':assert trajectory(task) not in used
            used.add(trajectory(task))
            records.append(dict(block=block,eid=e,scene=scene,seed=100,
                path=stable('evonav-36-route',trajectory(task)),command=stable('evonav-36-command',normalize(task)),
                language=task['instruction'].get('language','en')))
    buf=io.StringIO()
    writer=csv.DictWriter(buf,records[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    write(HERE/'partition.csv',buf.getvalue())
    for block in SPLITS:
        subset=[v for v in records if v['block']==block]
        print(block,len(subset),len({v['scene'] for v in subset}),len({v['path'] for v in subset}),
              len(occupied&{v['scene'] for v in subset}))
    print('manifest',digest(HERE/'partition.csv'))


def bank():
    stages=train.groups()
    assert train.checkpoint(train.K).is_file()
    policy=empty()
    for k,ids in enumerate(stages):
        assert policy==read(train.checkpoint(k))
        obs=train.signals(k,ids)
        snap=read(train.OUT/f'update{k+1}.json')
        policy=update(policy,obs)
        assert snap['chosen']==threshold(policy) and snap['log']==train.hash_json(obs)
    assert policy==read(train.checkpoint(train.K))
    return policy


def folder(block,e):
    return OUT/block/'episodes'/('episode-'+e)


if __name__=='__main__':allocate()

MANIFEST='0f543a0c4a0ad547c43786bf42dca575c93221f547d8d16868de09ced5fa743e'


def rows(stage=None):
    assert digest(HERE/'partition.csv')==MANIFEST
    with (HERE/'partition.csv').open() as f:
        data=[r for r in csv.DictReader(f) if stage is None or r['block']==stage]
    assert len(data)==len({(r['block'],r['eid']) for r in data})==(300 if stage is None else 100)
    return data
