"""Replay fresh v106 JSON, binary and stage replies one prefix at a time."""
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
import sys
import numpy as np
from evidence_pass import OUT,BASE,Monitor,requirements,decide,write,check,read,cohort,sources
from policy_runtime import Prefix


def calls(group,k):
    return sources.events(OUT/group/(k+'.jsonl'))


def main(key):
    name=key+'.json'
    c=read(OUT/'rgb'/name)
    expert=sources.expert(key)
    policy=BASE[expert]
    raw=read(OUT/'json_pass'/name)
    votes=read(OUT/'binary'/name)
    stage=read(OUT/'stage'/name)['stage']
    with np.load(OUT/'features'/(key+'.npz')) as f:
        gray=f['gray']
        features=dict(zip(f['ids'],f['features']))
    cache={(r['t'],r['job']):r for r in votes['requests']}
    reps={x['t']:x for x in raw['extra']['repeat']}
    current=-1
    def img(j,need):
        if not 0<=j<=current:raise ValueError('Noncausal view')
        return gray[j],features[j] if need else None

    json_calls=calls('json_pass',key)
    stage_calls=calls('stage',key)
    binary=defaultdict(list)
    for item in calls('binary',key):
        binary[item['end'],item['job']].append(item)
    assert set(binary)==set(cache)
    costs={}
    seq=[]
    for mode in ('full','local'):
        used=[]
        checks=[]
        def ask(ids,t,job,prompt,ctx):
            r=cache[t,job]
            assert r['ids']==ids and r['prompt']==prompt and r['text']==ctx and max(ids)==t<=current
            used.append([t,job])
            return r['margin']
        def classify(t,ids):
            assert current==t==stage['t'] and ids==stage_calls[-1]['ids']
            checks.append(t)
            return stage
        if mode=='full':
            m=Monitor(c['instruction'],requirements(policy),ask,classify=classify)
        else:
            stepper=Prefix(c['instruction'],expert,200 if expert=='asena' else 500,ask,classify)
        for w in raw['windows']:
            current=w['end']
            executed=c['actions'][w['start']:current]
            if mode=='full':
                x=m.advance(w,executed,reps.get(current))
                d=decide(x,{'v106':policy})['v106']
                seq.append(dict(t=current,stop=w['stop'],alarm=d['alarm'],wide=d['review'],stalled=x['stalled']))
            else:
                stepper.advance(w,executed,img,reps.get(current))
        assert used==votes['uses'][mode]
        assert checks==([stage['t']] if stage else [])
        bill=json_calls+stage_calls+[r for ref in used for r in binary[tuple(ref)]]
        costs[mode]=dict(requests=len(bill),seconds=round(sum(r['seconds'] for r in bill),5),
                         retries=sum('error' in r for r in bill))
    assert len(seq)==len(stepper.rows)
    cue_fields=('t','verified','consecutive','dual','segment','past_t','votes','track','advances','initial','continuous')
    write(OUT/'cues/F'/name,[{q:r[q] for q in cue_fields} for r in stepper.rows])
    write(OUT/'traces'/name,dict(original=seq,cost=costs,memory=stepper.bank.snapshot(),records=stepper.rows))
    return key


if __name__=='__main__':
    check()
    born=[p.stem for p in (OUT/'rgb').glob('*.json')]
    queue=[k for k in sorted(born) if not (OUT/'traces'/(k+'.json')).exists()
           and all((OUT/phase/(k+ext)).exists() for phase,ext in
                   [('features','.npz'),('json_pass','.json'),('binary','.json'),('stage','.json')])]
    if queue:
        print(cohort.now(),'replay',len(queue),main(queue[0]),flush=True)
        with ProcessPoolExecutor(6) as pool:
            for i,k in enumerate(pool.map(main,queue[1:]),2):
                if i%50==0:print(cohort.now(),i,flush=True)
    print('complete traces',len(list((OUT/'traces').glob('*.json'))),'of',len(born))
