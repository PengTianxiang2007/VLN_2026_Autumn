"""Declare all arm choices before looking up the availability of a matching rollout."""
from pathlib import Path
from collections import Counter
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUTPUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
OUT=OUTPUT/HERE.name
FIT=BASE/'run_20261226_28_arc'
OLD=BASE/'run_20261226_12_resume'
FACE=BASE/'run_20261226_22_facing'
sys.path[:0]=[str(ROOT),str(BASE),str(FIT),str(OLD)]
from online import checkpoint,groups as development,threshold
from run import groups,path,STAGES
from core.evo_turnback.controller import action
from core.evo_continuation.reentry import letters
from core.evo_continuation.episode import hash_json
from core.evo_handoff.stream import sample_before
from scripts.evo_workers import utc,digest,save
from paired import read

ARMS=('final','initial','ninety','arrival')


def seal(p,v):
    if p.is_file():assert read(p)==v
    else:save(p,v)
    meta=p.with_suffix('.stamp')
    if not meta.is_file():save(meta,dict(utc=utc(),sha=digest(p)))
    else:assert read(meta)['sha']==digest(p)


def policy():
    gen=checkpoint(4).parent
    assert checkpoint(4).is_file(),'Wait for all four rounds'
    log=read(gen/'launch.json')
    assert log['protocol']['alternatives'] is False
    assert all(digest(ROOT/x)==h for x,h in log['snapshot'].items())
    angles=[threshold(read(checkpoint(i))) for i in range(5)]
    for i in range(1,5):
        v=read(gen/f'update{i}.json')
        assert v['after']==hash_json(read(checkpoint(i))) and v['chosen']==angles[i]
    return angles


def entries():
    test=[(k,e) for k in [2,3] for e in groups()[k]]
    assert len(test)==200 and not {e for k,e in test}&set(sum(development(),[]))
    assert all((path(k,e)/'scored.json').is_file() for k,e in test)
    return test


def prefix(k,e):
    s=read(path(k,e)/'scored.json')
    assert s['seed']==100 and s['block']==STAGES[k] and s['eid']==e
    assert s['budget']==500 and len(s['prefix_actions'])==s['steps']
    a=s['anchor']
    return dict(eid=e,block=STAGES[k],alarm=bool(s['context']),original=s['instruction'],before=s['prefix_actions'],
        b=a['frame'] if a else None,t=s['steps'],fingerprint=s['prefix'],rewind=letters(a['actions']) if a else '')


def allocate(r,angles):
    rules=dict(final=angles[-1],initial=angles[0],ninety=90,arrival='arrival')
    def decision(a):return action(r['rewind'],a) if r['alarm'] else 'A'
    g=[decision(a) for a in angles]
    return dict(eid=r['eid'],block=r['block'],prefix=hash_json(r),g=g,
                arms={k:decision(a) for k,a in rules.items()})


def source(k,r,d):
    plans=d['arms']
    assert r['eid']==d['eid'] and hash_json(r)==d['prefix']
    if not r['rewind']:
        op='D' if r['alarm'] else 'A'
        assert all(p==op for p in plans.values())
        return {tag:'12_'+op for tag in plans}
    # Historical H consumed an unpaired prompt RNG prefix. Use only the fresh V or repeat here.
    lookup={}
    for tag,plan in plans.items():
        if plan==r['rewind'].rstrip('LR'):lookup[tag]='22_V'
        else:lookup[tag]='new_'+str(len(plan))
    return lookup


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    angles=policy()
    test=entries()
    records=[prefix(k,e) for k,e in test]
    choices=[allocate(r,angles) for r in records]
    seal(OUT/'decisions.json',dict(angles=angles,choices=choices))
    derived=[]
    jobs=[]
    for (k,e),r,d in zip(test,records,choices):
        refs=source(k,r,d)
        todo=[]
        for tag,ref in refs.items():
            if ref.startswith('new_') and ref not in todo:todo.append(ref)
        if todo:jobs.append(dict(r,targets=todo))
        derived.append(dict(eid=e,block=r['block'],source=refs))
    seal(OUT/'sources.json',derived)
    seal(OUT/'jobs.json',jobs)
    print('angles',angles,'jobs',len(jobs),'unique new',sum(len(job['targets']) for job in jobs))
    print('source',Counter(x['source']['final'].split('_')[0] for x in derived))
    print('manifest',digest(OUT/'jobs.json'))


if __name__=='__main__':prepare()
