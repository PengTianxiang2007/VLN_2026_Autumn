"""Predeclare #27 labels and choices. Keep the learner isolated from the experimental audit."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
OLD=BASE/'run_20261226_12_resume'
NEW=BASE/'run_20261226_22_facing'
DEST=OUT/HERE.name
sys.path[:0]=[str(ROOT),str(BASE),str(OLD),str(BASE/'run_20261226_05_transfer')]
from run import groups,path,read,STAGES
from partition import stable
from core.evo_continuation.reentry import letters
from core.evo_continuation.episode import hash_json
from core.evo_turnback.facing import options,sector,choose,empty,learn,record,lower
from scripts.evo_workers import digest,save,utc

CONTROLS=('adaptive','terminal','pooled','geometric','initial','short','best_fixed')


def seal(file,x):
    if file.is_file():assert read(file)==x
    else:save(file,x)


def commit(file,x):
    seal(file,x)
    meta=file.with_suffix('.stamp')
    if not meta.exists():save(meta,dict(utc=utc(),sha=digest(file)))
    assert read(meta)['sha']==digest(file)


def locked_sources():
    sources=[BASE/'run_20261226_05_transfer/partition.py',OLD/'partition.csv',HERE/'replay.py',
        ROOT/'core/evo_turnback/facing.py',ROOT/'core/evo_turnback/revisit.py',ROOT/'tests/test_evo_facing.py']
    commit(DEST/'code.json',{str(p.relative_to(ROOT)):digest(p) for p in sources})


def observation(k,e):
    # Do not pass the original trial or other arms into the controller.
    s=read(path(k,e)/'scored.json')
    assert s['block']==STAGES[k] and s['seed']==100 and s['eid']==e
    if not s['anchor']:return 'D' if s['context'] else 'A'
    seq=letters(s['anchor']['actions'])
    assert set(seq)<=set('LRF') and 'F' in seq and len(seq)<=52
    return seq


def sample(k,e,arm,corr):
    if arm=='H':
        s=read(path(k,e)/'scored.json')
        v=s['outcomes']['H']
        t=s['steps']
    else:
        assert arm=='V'
        v=read(OUT/NEW.name/'dev/episodes'/('episode-'+e)/'V.json')
        t=read(path(k,e)/'scored.json')['steps']
    assert v['actions'][t:v['handback']]==corr
    assert v['moves']==len(corr)
    return v['actions'][v['handback']:v['handback']+32],v['success']


def assign(k,obs,bank):
    order=sorted([e for e in obs if obs[e] not in ('A','D')],key=lambda e:stable('evonav-face-%d-v1'%(k+1),e))
    actions={}
    for i,e in enumerate(order):
        if k==0:op='HV'[i%2]
        else:
            op=choose(bank,obs[e])
            if i%3==2:op='V' if op=='H' else 'H'
        actions[e]=op
    return actions


def control(seq,model):
    if seq in ('D','A'):return {k:seq for k in CONTROLS}
    h,v=[sector(s) for s in options(seq).values()]
    return dict(adaptive=choose(model['bank'],seq),terminal=choose(model['terminal'],seq),
        pooled=model['pooled'],geometric='V' if (h,v)==('toward','away') else 'H',
        initial='H',short='V',best_fixed=model['best_fixed'])


def fit():
    locked_sources()
    bank,supervised,pool=empty(),empty(),{'H':[0,0],'V':[0,0]}
    assert sum(map(len,groups()[:2]))==97
    commit(DEST/'G0.json',bank)
    logs=[]
    for k,ids in enumerate(groups()[:2]):
        obs={e:observation(k,e) for e in ids}
        acts=assign(k,obs,bank)
        commit(DEST/f'actions{k}.json',dict(prior=hash_json(bank),choices=acts))
        local=[]
        for e,op in acts.items():
            seq=options(obs[e])[op]
            # Privileged binary feedback goes only to the separate terminal comparison.
            following,goal=sample(k,e,op,seq)
            g=sector(seq)
            y=learn(bank,seq,following)
            record(supervised,g,'revisit' if not goal else 'away')
            record(pool,op,y)
            logs.append(dict(eid=e,stage=k,arm=op,sector=g,local=y,after=following))
            local.append(y)
        commit(DEST/f'G{k+1}.json',bank)
        print(k+1,'n',len(acts),Counter(acts.values()),Counter(local),bank)
    seal(DEST/'exposed.json',logs)
    assert len(logs)==26
    # Only after fitting, use all development scores to choose the strongest fixed control.
    rows=read(NEW/'dev.json')['dev']['all']
    best='V' if rows['V']['success']>rows['H']['success'] else 'H'
    model=dict(bank=bank,terminal=supervised,pooled='V' if lower(pool['H'],pool['V']) else 'H',
            pooled_counts=pool,best_fixed=best,code=digest(DEST/'code.json'),trace=digest(DEST/'exposed.json'))
    commit(DEST/'published.json',model)
    print('frozen',model,hash_json(bank))
    return model


def lock_test():
    locked_sources()
    model=read(DEST/'published.json')
    assert digest(DEST/'published.json')==read(DEST/'published.stamp')['sha']
    assert read(DEST/'G2.json')==model['bank']
    remaining=[(k,e) for k in (2,3) for e in groups()[k]]
    assert len(remaining)==200
    assert all((path(k,e)/'scored.json').is_file() for k,e in remaining),'test selection awaits complete prefix data'
    choices={}
    for k,e in remaining:
        seq=observation(k,e)
        choices[e]=dict(stage=STAGES[k],prefix=hash_json(seq),decisions=control(seq,model))
    commit(DEST/'held.json',choices)
    print('test decisions locked',len(choices),digest(DEST/'held.json'))


if __name__=='__main__':{'fit':fit,'lock':lock_test}[sys.argv[1]]()
