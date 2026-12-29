"""Combine immutable frame embeddings with causal landmark and turn histories."""
import json,sys
from pathlib import Path
import numpy as np
from bridge import sources,stream,cohort,OUT,merge
from core.evo_recovery.landmarks import LandmarkMemory,endpoint_role


def timeline(g,key,c,m,rows):
    folder=(cohort.OUT/'features') if g=='F' else sources.DEST/'features'/g
    with np.load(OUT/'text'/g/(key+'.npz')) as text:
        bank=LandmarkMemory(c['instruction'],**text)
    with np.load(folder/(key+'.npz')) as image:
        vectors=dict(zip(image['ids'],image['features']))
    visits=m['visits']
    data=[]
    for r in rows:
        t=r['t']
        while len(bank.readings)<len(visits):
            v=visits[len(bank.readings)]
            if v['frame']>t:break
            bank.observe(v,vectors[v['frame']])
        data.append(bank.update(r,m['frames'][:t+1]))
    assert len(vectors)==len(bank.readings)
    return dict(mentions=bank.mentions,labels=bank.labels,observations=bank.readings,states=data)


def build(g):
    folder=OUT/'indexes'/g
    folder.mkdir(parents=True,exist_ok=True)
    total=0
    for k,c,m,rows in stream(g):
        path=folder/(k+'.json')
        if path.exists():continue
        values=timeline(g,k,c,m,rows)
        temp=path.with_suffix('.tmp')
        temp.write_text(json.dumps(values,separators=(',',':'),allow_nan=False))
        temp.rename(path)
        total+=1
    print(cohort.now(),g,total,flush=True)


def episodes(g):
    for k,c,m,rows in stream(g):
        bank=cohort.read(OUT/'indexes'/g/(k+'.json'))
        assert len(bank['states'])==len(rows)
        items=merge(g,k,c,m,rows,'graph' if g=='open' else 'no_query')
        for r,z in zip(items,bank['states']):
            assert r['t']==z['t']
            goal=z['target']
            role=endpoint_role(c['instruction'],bank['mentions'][goal['mention']]) if goal else 'unknown'
            r.update(landmarks=z,goal_role=role)
        yield k,c,m,items


if __name__=='__main__':
    for g in sys.argv[1:]:
        if g!='open':
            from choose import verify
            verify()
        build(g)
