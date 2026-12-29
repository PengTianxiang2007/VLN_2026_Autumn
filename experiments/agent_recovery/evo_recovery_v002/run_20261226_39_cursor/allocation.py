"""Package only the previous warning prefix. Publish each allocation before receiving feedback."""
from collections import Counter
import csv
import json
import hashlib
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
LOG=BASE/'run_20261226_17_bridge'
ORIG=OUT.parent/LOG.name
STAGES=('first','second','open','transfer','holdout')
sys.path[:0]=[str(ROOT),str(BASE)]
from paired import read
from scripts.evo_workers import digest,save,utc
from core.evo_continuation.episode import hash_json
from cursor import empty,decision,update,rewind,CELLS


def sealed(target,data):
    if target.is_file():assert read(target)==data
    else:save(target,data)
    return digest(target)


def stage(k,bank,rows):
    by_group={g:[] for g in CELLS}
    for r in rows:
        if r['cell']:by_group[r['cell']].append(r['eid'])
    order={}
    key=lambda e:hashlib.sha256(('evonav-cursor-v1\n'+e).encode()).hexdigest()
    for ids in by_group.values():order.update({e:i for i,e in enumerate(sorted(ids,key=key))})
    return [dict(eid=q['eid'],stage=q['block'],cell=q['cell'],rank=order.get(q['eid']),
                choice=decision(bank,q['cell'],k,order.get(q['eid']))) for q in rows]


def entries(part):
    file=LOG/'partition.csv'
    assert digest(file)=='c0fd5beefc5aac3e49ce17cb0b70b32fbdd291d72074c01aae2f55df7ae092c0'
    with file.open() as f:data=list(csv.DictReader(f))
    items=[q for q in data if (part=='dev')==(q['stage'] in STAGES[:2])]
    assert len(items)==len({q['eid'] for q in items})==(97 if part=='dev' else 300)
    return items


def scorefile(row):
    return ORIG/row['block']/('episode-'+row['eid'])/'scored.json'


def only_prefix(q):
    e=q['eid']
    block=q['stage']
    s=read(scorefile(dict(eid=e,block=block)))
    r={k:s[k] for k in ('eid','block','instruction','seed','budget','steps','prefix_actions','prefix','checks')}
    assert (r['eid'],r['block'],r['seed'],r['budget'])==(e,block,100,500)
    assert len(r['prefix_actions'])==r['steps']
    data=dict(eid=e,block=block,cell=None,alarm=bool(r['checks'] and r['checks'][-1]['alarm']))
    plan=rewind(r['instruction'],r['prefix_actions'],r['checks'])
    if plan:
        data.update(plan,t=r['steps'],before=r['prefix_actions'],fingerprint=r['prefix'],instruction=r['instruction'])
    return data


def result_path(part,e):return OUT/part/'episodes'/('episode-'+e)


def seal_arms(part,k,bank,items):
    assignments=stage(k,bank,items)
    path=OUT/part/f'assigned-{k}.json'
    value=dict(k=k,bank=bank,assignments=assignments)
    token=sealed(path,value)
    log=OUT/part/f'published-{k}.json'
    if not log.is_file():save(log,dict(utc=utc(),allocation=token,policy=hash_json(bank)))
    assert token==read(log)['allocation']
    return assignments


def generate(part):
    assert part in ('dev','eval')
    meta=entries(part)
    if part=='eval':assert (OUT/'dev/G2.json').is_file()
    assert all(scorefile(dict(eid=x['eid'],block=x['stage'])).is_file() for x in meta)
    data=[only_prefix(q) for q in meta]
    (OUT/part).mkdir(parents=True,exist_ok=True)
    path=OUT/part/'inputs.json'
    token=sealed(path,data)
    if part=='dev':
        bank=empty()
        sealed(OUT/'dev/G0.json',bank)
        seal_arms(part,0,bank,[r for r in data if r['block']=='first'])
    else:seal_arms(part,2,read(OUT/'dev/G2.json'),data)
    print(part,len(data),token,Counter((q['block'],q['cell']) for q in data))


def transition(data,k):
    assert k in (0,1)
    bank=read(OUT/'dev'/f'G{k}.json')
    selected=[r for r in data if r['block']==STAGES[k]]
    assert len(selected)==(48,49)[k]
    if not all((result_path('dev',r['eid'])/'scored.json').exists() for r in selected if r['cell']):return False
    arms=seal_arms('dev',k,bank,selected)
    values=[]
    for r,a in zip(selected,arms):
        if not r['cell']:continue
        if a['choice']=='S':
            v=read(result_path('dev',r['eid'])/'S.json')['success']
        else:v=read(scorefile(r))['outcomes']['A']['success']
        values.append([a['cell'],a['choice'],v])
    after=update(bank,values)
    sealed(OUT/'dev'/f'reveals-{k}.json',values)
    sealed(OUT/'dev'/f'G{k+1}.json',after)
    if not k:seal_arms('dev',1,after,[r for r in data if r['block']=='second'])
    else:
        final=OUT/'dev/final.json'
        if not final.exists():save(final,dict(utc=utc(),policy=hash_json(after),decisions={c:decision(after,c) for c in CELLS}))
        assert read(final)['policy']==hash_json(after)
    return True


if __name__=='__main__':generate(sys.argv[1])
