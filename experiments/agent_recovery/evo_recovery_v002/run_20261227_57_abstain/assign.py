"""Reveal at most one arm. Held assignment can read lock.json and commit.json only."""
from collections import Counter
from hashlib import sha256
import json
import sys
import tarfile

from protocol import (HERE,ROOT,TRAIN,TEST,MASK,MODEL,PLAN,HELD,study,freeze,rule,utc,sha,
                      read,rows,once)
from paired import table

EXPECTED_MASK='c26682a428efde35330f4c68823b166cb0333d68a2cfb674cb00ddebd49bff53'


def package():
    return {p.name:sha(p) for p in (HERE/'protocol.py',HERE/'assign.py',HERE/'score.py',
            ROOT/'core/evo_abstain.py',HERE/'test_abstain.py',MASK)}


def stamp():
    p=HERE/'published.json'
    assert sha(MASK)==EXPECTED_MASK
    freeze()
    if not p.exists():
        assert not (TRAIN/'G4.json').exists() and not (study(36)/'summary.json').exists()
    d=dict(utc=read(p)['utc'] if p.exists() else utc(),source=package())
    once(p,d)
    return d


def prefix(path):
    """Return the first decision, excluding all outcome fields."""
    assert (path/'scored.json').is_file()
    cp=path/'commit.json'
    if not cp.exists():return None,None
    commit=read(cp)
    if commit['b'] is None:return commit,None
    # If a retry created several archives, all complete locks must agree.
    answer=[]
    for file in sorted(path.glob('events-*.tar.gz')):
        with tarfile.open(file,'r:gz') as arc:
            if 'lock.json' not in arc.getnames():continue
            q=json.loads(arc.extractfile('lock.json').read())
        assert not {'success','score','spl','outcomes'} & q.keys()
        assert q['seed']==100 and q['alarm'] and q['b']<q['t']
        assert all(q['rewind' if k=='whole' else k]==v for k,v in commit.items())
        checks=q['checks']
        assert checks[-1]['t']==q['t'] and checks[-1]['alarm']
        assert all(not c['alarm'] for c in checks[:-1])
        raw=[c['score'] for c in checks[-3:]]
        assert sum(raw)/len(raw)==checks[-1]['risk']
        answer.append(raw)
    assert answer and all(raw==answer[0] for raw in answer)
    return commit,answer[0]


def observed(path,commit,draw,eid,block):
    """Only the selected source can be opened."""
    assert commit['b'] is not None
    assert commit['flip']==(draw=='V')
    if draw=='A':
        assert commit['choice']=='D'
        p=path/'control/scored.json'
        msg=read(p)
        a=msg['original']
        assert msg['block']==block and msg['eid']==eid and msg['seed']==100
        assert a['matched'] and a['prefix']==commit['prefix'] and a['pending']==commit['pending']
        return a['success'],sha(p)
    assert draw=='V' and commit['choice']=='V'
    p=path/'terminal.json'
    q=read(p)
    assert set(q)=={'choice','success','context'} and q['choice']=='V'
    return q['success'],sha(p)


def decisions(bank):
    d={k:rule.prefer(bank[k]) for k in rule.CELLS}
    pooled={a:[sum(bank[k][a][j] for k in rule.CELLS) for j in (0,1)] for a in rule.ARMS}
    return dict(d,pooled=rule.prefer(pooled))


def replay():
    pub=stamp()
    assert pub['utc']<read(TRAIN/'update4.json')['utc']
    assert (study(44)/'summary.json').exists()
    if not MODEL.exists():assert not (study(36)/'summary.json').exists()
    bank=rule.empty()
    trace=[]
    chosen=[]
    mask=read(MASK)['rows']
    for k in range(4):
        shown=[]
        for row in [v for v in mask if v['block']==k]:
            e=row['eid']
            folder=TRAIN/f'round{k}'/('episode-'+e)
            c,raw=prefix(folder)
            if raw is None:continue
            arm=row['draw']
            bit,source=observed(folder,c,arm,e,k)
            cell=rule.context(raw)
            shown.append((cell,arm,bit))
            chosen.append(dict(block=k,scene=row['scene'],eid=e,seed=100,t=c['t'],b=c['b'],raw=raw,
              cell=cell,choice=arm,executed_success=bit,source=source,commit=sha(folder/'commit.json')))
        bank=rule.update(bank,shown)
        trace.append(dict(block=k,events=len(shown),bank=bank,policy=decisions(bank)))
        print(k,len(shown),bank,trace[-1]['policy'],flush=True)
    assert len(chosen)==len({r['eid'] for r in chosen})
    table(HERE/'observed.csv',chosen)
    d=dict(utc=read(MODEL)['utc'] if MODEL.exists() else utc(),files=pub,observed=sha(HERE/'observed.csv'),
           generations=trace,state=bank,preferred=decisions(bank))
    once(MODEL,d)
    print('G4',sha(MODEL))
    return d


def allocate(model,held):
    counts=model['state']
    static=decisions(counts)['pooled']
    plans=[]
    for r in held:
        e=r['eid']
        stage=r['block']
        p=TEST/stage/'episodes'/('episode-'+e)
        c,raw=prefix(p)
        record=dict(block=stage,eid=e,seed=100,alarm=c is not None,feasible=bool(raw),scene=r['scene'],
                  raw=raw,cell=rule.context(raw) if raw else None,
                  commit=sha(p/'commit.json') if c else None)
        record.update(native='A',always='V' if raw else 'A',pooled=static if raw else 'A',
            manual='V' if record['cell']=='sustained' else 'A',
            selected=rule.decision(counts,raw,bool(raw)))
        plans.append(record)
    return plans


def seal(expected):
    assert sha(MODEL)==expected
    model=read(MODEL)
    assert model['files']==stamp() and model['preferred']==decisions(model['state'])
    if not PLAN.exists():assert not (study(36)/'summary.json').exists()
    held=rows(HELD)
    assert len(held)==len({(m['block'],m['eid']) for m in held})==300
    assert all((TEST/m['block']/'episodes'/('episode-'+m['eid'])/'scored.json').is_file() for m in held)
    plans=allocate(model,held)
    d=dict(utc=read(PLAN)['utc'] if PLAN.exists() else utc(),model=expected,rows=plans)
    once(PLAN,d)
    print('LOCKED',sha(PLAN))
    return plans


if __name__=='__main__':
    if sys.argv[1:]==['publish']:print(stamp()['utc'],sha(HERE/'published.json'))
    elif sys.argv[1:]==['train']:replay()
    elif len(sys.argv)==3 and sys.argv[1]=='seal':seal(sys.argv[2])
    else:raise ValueError('Use publish | train | seal DIGEST')
