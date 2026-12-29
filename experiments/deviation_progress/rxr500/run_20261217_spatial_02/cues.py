"""Reuse the same binary/stage calls to reason about persistent conflicts and STOP."""
from context_api import cohort,sources
from adapter import Responses,Monitor,requirements,decide
from policies import stage_scores
from pathlib import Path
import json
from concurrent.futures import ProcessPoolExecutor

BASE=sources.verify()['policies']['v106']


def shadow(x,expert):
    # These alternate readings need no additional input or logit. They use
    # only a subset of the fields already visible to this expert's v106 monitor.
    policy=BASE[expert]
    verified=dict(policy,end='verified')
    safe=dict(policy,motion='consecutive',cutoff=2)
    decisions=decide(x,dict(v=verified,c=safe))
    previous=x['trail'][-1] if x['trail'] else None
    return dict(verified=decisions['v']['alarm'],consecutive=decisions['c']['alarm'],
                dual=x['flags'].get('dual',False),segment=x['flags'].get('segment',False),
                past_t=previous['t'] if previous else None,
                votes=x.get('votes'),track=previous['track'] if previous else None,
                advances=x.get('movement',0),initial=x.get('raw_strength'),continuous=x.get('continuous'))


def collect(job):
    g,k,c=job
    expert=sources.expert(k)
    original=sources.source(g,k)
    policy=BASE[expert]
    replies=Responses(g,k)
    monitor=Monitor(c['instruction'],requirements(policy),replies.ask,classify=replies.stage)
    rep={r['t']:dict(r,revisit=255,anchor=None) for r in original['extra']['repeat']}
    out=[]
    for w in original['windows']:
        t=replies.active=w['end']
        x=monitor.advance(w,c['actions'][w['start']:t],rep.get(t))
        out.append(dict(t=t,**shadow(x,expert)))
    path=cohort.OUT/'cues'/g/(k+'.json')
    path.write_text(json.dumps(out))
    return k

if __name__=='__main__':
    import sys
    for g in sys.argv[1:]:
        folder=cohort.OUT/'cues'/g
        folder.mkdir(exist_ok=True,parents=True)
        queue=[(g,k,c) for k,c in sources.fronts(g) if not (folder/(k+'.json')).exists()]
        if queue:
            collect(queue[0])
            with ProcessPoolExecutor(5) as pool:
                print(g,len(list(pool.map(collect,queue[1:])))+1)
