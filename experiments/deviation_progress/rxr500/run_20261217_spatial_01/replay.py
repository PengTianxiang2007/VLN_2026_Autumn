"""Build spatial traces from raw v106 answers without using success, maps, or poses."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import time
import numpy as np
from sources import DEST,DATA,read,source,expert,verify,fronts
from adapter import Responses,SpatialMonitor


def trace(job):
    group,k,c,policy,folder=job
    blob=source(group,k)
    with np.load(DEST/'features'/group/(k+'.npz')) as f:
        gray=f['gray']
        feats=dict(zip(f['ids'],f['features']))
    replies=Responses(group,k)
    monitor=SpatialMonitor(c['instruction'],policy,replies.ask,replies.stage)
    repeat={r['t']:r for r in blob['extra']['repeat']}
    def image(t,selected):
        assert t<=replies.active
        return gray[t],feats[t] if selected else None
    rows=[]
    for w in blob['windows']:
        t=replies.active=w['end']
        rows.append(monitor.advance(w,c['actions'][w['start']:t],image,repeat.get(t)))
    if group!='D':
        saved=read(DATA[group]/'predictions'/(k+'.json'))['decisions']['v106']
        assert [j for j,r in enumerate(rows) if r['alarm']]==saved['alarms']
        assert [j for j,r in enumerate(rows) if r['wide']]==saved['watch']
        assert max(abs(r['score']-s) for r,s in zip(rows,saved['scores']))<1e-5
    bundle=dict(records=rows,memory=monitor.memory.snapshot())
    path=folder/(k+'.json')
    path.with_suffix('.tmp').write_text(json.dumps(bundle,allow_nan=False,separators=(',',':')))
    path.with_suffix('.tmp').replace(path)
    return k

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('groups',nargs='+',choices=list(DATA))
    parser.add_argument('--workers',type=int,default=8)
    args=parser.parse_args()
    profiles=verify()['policies']['v106']
    for g in args.groups:
        folder=DEST/'traces'/g
        folder.mkdir(exist_ok=True,parents=True)
        work=[(g,k,c,profiles[expert(k)],folder) for k,c in fronts(g)]
        assert len(work)==(200 if g=='open' else 300)
        start=time.monotonic()
        with ProcessPoolExecutor(args.workers) as pool:
            for i,k in enumerate(pool.map(trace,work),1):
                if i%50==0:print(g,i,int(time.monotonic()-start),flush=True)
