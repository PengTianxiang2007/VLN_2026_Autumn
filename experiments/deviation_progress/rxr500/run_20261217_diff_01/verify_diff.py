"""Replay archived replies on the actual new runner and compare the paired ablation."""
from replay_lite import inputs, sources, cohort, FreshReplies, Responses, read, local_view
from diff_runner import DifferenceOnline
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import cv2,os
cv2.setNumThreads(1)

def forbid(*args,**kwargs):
    raise AssertionError("Optical flow invoked")
def run(job):
    cv2.calcOpticalFlowPyrLK=forbid
    g,k,c,expected=job
    e=sources.expert(k)
    f=g=='F'
    raw=read(cohort.OUT/'json_pass'/(k+'.json')) if f else sources.source(g,k)
    features=cohort.OUT/'features' if f else sources.DEST/'features'/g
    with np.load(features/(k+'.npz')) as data: gray=data['gray']
    replies=FreshReplies(k) if f else Responses(g,k)
    agent=DifferenceOnline(c['instruction'],e,200 if f and e=='asena' else 500,replies.ask,replies.stage)
    reps={r['t']:r for r in raw['extra']['repeat']}
    def image(i,selected):
        assert i<=replies.active
        return gray[i],local_view(gray[i]) if selected else None
    rows=[]
    for w in raw['windows']:
        t=replies.active=w['end']
        r=agent.prefix.advance(w,c['actions'][w['start']:t],image,reps.get(t))
        from supported import apply
        d=apply(r,e,agent.rule)
        agent.bank.record_decision(r,d,r['info']['frames'])
        rows.append([t,int(w['stop']),int(d['alarm']),int(d['wide']),d['reason']])
    if f: replies.check()
    b=agent.bank
    assert expected['rows']==rows and expected['places']==len(b.places),k
    assert expected['moves']==[a['frame'] for a in b.frames if a['motion']=='advanced'],k
    assert expected['links']==[[x['frame'],x['t']] for x in b.events if x['kind']=='revisit'],k
    return len(rows)
if __name__=='__main__':
    with ProcessPoolExecutor(10) as pool:
        for g in ('F','open','D','E'):
            reference=read(Path(os.environ['ABL_OUT'])/(g+'.json'))
            windows=list(pool.map(run,((g,k,c,reference[k]['diff']) for k,c in inputs(g))))
            assert len(windows)==len(reference)
            print(g,len(windows),sum(windows),'aligned',flush=True)
