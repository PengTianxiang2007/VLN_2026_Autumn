"""Reserve the last 380 disjoint ordered training routes, without touching any model outcomes."""
import csv
import gzip
import io
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=HERE.parent
DEV=BASE/'run_20261226_34_train'
TEST=BASE/'run_20261226_36_frozen'
sys.path[:0]=[str(ROOT),str(BASE),str(DEV)]
from prepare_train import words,ASSET,key,stable,write
from scripts.evo_workers import digest


def read_csv(p):
    with p.open() as f:return list(csv.DictReader(f))


def prepare():
    assert digest(DEV/'partition.csv')=='a685f95b8f6d4e56ec8fefe4169a09e5d2e30a2a17fdbd978054628b61ce02b9'
    assert digest(TEST/'partition.csv')=='0f543a0c4a0ad547c43786bf42dca575c93221f547d8d16868de09ced5fa743e'
    def data(split):
        with gzip.open(ASSET/f'r2r/{split}/{split}.json.gz') as f:return json.load(f)['episodes']
    source=data('train')
    avoid=data('val_seen')+data('val_unseen')
    paths={key(q) for q in avoid}
    text={words(q) for q in avoid}
    candidates=[]
    for e in sorted(source,key=lambda r:stable('evonav-lesson-text-v1',str(r['episode_id']))):
        k=key(e)
        if k in paths or words(e) in text:continue
        text.add(words(e))
        paths.add(k)
        candidates.append(dict(eid=str(e['episode_id']),scene=k[0],route=stable('lesson-path',k),
                               text=stable('lesson-text',words(e))))
    candidates.sort(key=lambda r:stable('evonav-lesson-order-v1',r['route']))
    assert len(candidates)==3452
    used=read_csv(DEV/'partition.csv')
    assert len(used)==3072
    for q in used:
        seq=candidates[int(q['rank'])]
        assert all(seq[k]==q[k] for k in seq)
    tail=candidates[len(used):]
    for name in ('eid','route','text'):
        assert not set(q[name] for q in tail)&set(q[name] for q in used)
        assert len(tail)==380==len(set(q[name] for q in tail))
    scenes=set(q['scene'] for q in tail)
    test_rows=read_csv(TEST/'partition.csv')
    assert not scenes&set(q['scene'] for q in test_rows)
    for i,q in enumerate(tail):
        q.update(block=i//95,rank=i+len(used))
    tail.sort(key=lambda q:(q['block'],q['scene'],int(q['eid'])))
    file=io.StringIO()
    w=csv.DictWriter(file,fieldnames=('block','rank','eid','scene','route','text'),lineterminator='\n')
    w.writeheader()
    w.writerows(tail)
    write(HERE/'train.csv',file.getvalue())
    print(len(tail),'routes',len(scenes),'buildings',digest(HERE/'train.csv'))
    return tail


if __name__=='__main__':
    import os
    from core.paths import model_environment,model_python,model_root
    if '--configured' not in sys.argv:
        env=model_environment('streamvln')
        env['CUDA_VISIBLE_DEVICES']=''
        os.chdir(model_root('streamvln'))
        py=str(model_python('streamvln'))
        os.execve(py,[py,'-Bu',str(HERE/'prepare.py'),'--configured'],env)
    from scripts.evo_train_env import assemble
    rows=prepare()
    cfg,ds=assemble([r['eid'] for r in rows])
    assert all(t['scene']==Path(ep.scene_id).stem and t['eid']==str(ep.episode_id)
               for t,ep in zip(rows,ds.episodes))
    print('Train configuration verified',len(ds.episodes))
