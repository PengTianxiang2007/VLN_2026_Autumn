"""Prepare #26 without opening any of #04's scores. Pass only the action prefix to each rollout."""
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
REF='run_20261226_03_oracle'
DEV='run_20261226_04_crossed'
EXT='run_20261226_05_transfer'
RES='run_20261226_12_resume'
sys.path[:0]=[str(ROOT),str(HERE.parent/EXT),str(HERE.parent),str(HERE.parent/REF)]
from paired import read
from partition import key,stable,task_list,write,normalize

ANCHORS='a449ff056b3bcacbde82b36bdddd1ae886e9b80c16e267274edf51dc3026858a'
SPLIT='64d0f7ea82ef66515fa42fff1e8003836a7f2d7e36452ac249d629ed7c27e464'
HOLDOUT='2b3805688d75658611eecde8419e5762c769e2894ceb49214118e5dba7a5cafe'


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def sources():
    path=OUT.parent/DEV/'anchors.json'
    assert digest(path)==ANCHORS
    records=read(path)
    assert len(records)==len({r['eid'] for r in records})==109
    dev=sorted(records,key=lambda r:stable('evonav-suffix-train-v1',r['eid']))
    path=HERE.parent/RES/'partition.csv'
    assert digest(path)==SPLIT
    with path.open() as f: other=list(csv.DictReader(f))
    holdout=HERE.parent/EXT/'holdout.txt'
    assert digest(holdout)==HOLDOUT
    test=[('transfer',r['eid']) for r in other if r['stage']=='transfer']+[('holdout',e) for e in holdout.read_text().split()]
    assert len(other)==297 and Counter(p for p,e in test)=={'transfer':100,'holdout':100}
    ids=[r['eid'] for r in dev]+[e for _,e in test]
    db,_,_=task_list()
    assert len(set(ids))==len({key(db[e]) for e in ids})==309
    assert not {normalize(db[r['eid']]) for r in dev}&{normalize(db[e]) for _,e in test}
    return dev,test,db,other


def seal(mode,cases,rows):
    folder=OUT/mode
    folder.mkdir(parents=True,exist_ok=True)
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    write(HERE/(mode+'.csv'),buf.getvalue())
    dst=folder/'prefixes.json'
    write(dst,json.dumps(cases,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
    print(mode,len(cases),digest(dst))


def development():
    dev,test,db,_=sources()
    ranks={}
    for portion in (dev[:55],dev[55:]):
        for i,e in enumerate(sorted([r['eid'] for r in portion],key=lambda x:stable('evonav-suffix-arm-v1',x))):
            ranks[e]=i
    rows,cases=[],[]
    for i,r in enumerate(dev):
        e=r['eid']
        assert r['original']==db[e]['instruction']['instruction_text']
        pos=('early','late')[i%2]
        p=r['points'][pos]
        assert 0==p['t']<p['h']<500 and p['h']==len(p['actions'])
        case={k:r[k] for k in ('eid','scene','original')}
        case.update({k:p[k] for k in ('t','h','actions','xyz','rotation','goal_dist')})
        case.update(block='first' if i<55 else 'second',rank=ranks[e])
        cases.append(case)
        rows.append(dict(eid=e,scene=r['scene'],index=i,block=case['block'],position=pos,rank=ranks[e],h=p['h']))
    seal('dev',cases,rows)
    print('assignment',Counter((r['block'],r['position'],r['rank']%(2 if r['block']=='first' else 3)) for r in rows))
    print('paths',len(dev),len(test))


def evaluate():
    dev,test,db,other=sources()
    assert (OUT/'dev/G2.json').is_file()
    assert all((OUT/'dev'/b/('episode-'+r['eid'])/'scored.json').is_file()
               for i,r in enumerate(dev) for b in [('first' if i<55 else 'second')])
    assert all((OUT.parent/RES/r['stage']/('episode-'+r['eid'])/'scored.json').is_file() for r in other)
    assert all((OUT.parent/EXT/g/('episode-'+e)/'scored.json').is_file() for g,e in test if g=='holdout')
    import habitat_sim
    import prepare
    from geometry import Walker
    w=Walker(ROOT)
    cases,rows=[],[]
    with tempfile.TemporaryDirectory(dir='/tmp',prefix='evo-action-') as d:
        prepare.BASE=Path(d)
        for group,e in test:
            origin=RES if group=='transfer' else EXT
            saved=OUT.parent/origin/group/('episode-'+e)/'scored.json'
            s=read(saved)
            v=s['outcomes']['A']
            assert s['block']==group and s['seed']==100 and e==v['episode_id']==s['eid']
            assert s['instruction']==db[e]['instruction']['instruction_text']
            w.replay(db[e],v['actions'],v)
            sub=prepare.BASE/('episode-'+e)
            sub.mkdir()
            with (sub/'events.jsonl').open('w') as f:
                for j,a in enumerate(v['actions'],1):
                    f.write(json.dumps(dict(kind='observation',frame=j,executed=prepare.ACT['SFLR'.index(a)]))+'\n')
            r=prepare.generate(db[e],w.nav)
            if r['status']=='ready':
                assert .5>=r['dh'] and r['dt']>1 and r['heading_error']<=7.51
                assert r['moves']==r['h']-r['t']<=64 and r['h']<500
                assert v['actions'].startswith(''.join('SFLR'[a] for a in r['actions'][:r['t']]))
                case={k:r[k] for k in 'eid scene t h actions xyz rotation goal_dist'.split()}
                case.update(block='eval',original=r['text'],rank=None)
                cases.append(case)
            row={k:r.get(k) for k in 'eid scene status t dt st h dh sh goal_dist moves heading_error'.split()}
            row.update(group=group,source=str(saved.relative_to(ROOT)),sha=digest(saved))
            rows.append(row)
    assert len(rows)==200
    seal('eval',cases,rows)
    print('eligibility',Counter((r['group'],r['status']) for r in rows))
    print('primary',sum(r['status']=='ready' and r['goal_dist']>=3 for r in rows))


if __name__=='__main__':{'dev':development,'eval':evaluate}[sys.argv[1]]()
