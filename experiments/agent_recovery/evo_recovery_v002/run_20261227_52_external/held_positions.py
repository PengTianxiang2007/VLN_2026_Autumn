"""Independent transport of #42. Allocation consumes #36 native actions, never other continuations."""
from collections import Counter
import csv
import gzip
import json
import sys
from pathlib import Path
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PRE=BASE/'run_20261226_43_interface_eval'
END_TO_END=BASE/'run_20261226_36_frozen'
STAGES=('r2r','rxr')
MANIFEST='0f543a0c4a0ad547c43786bf42dca575c93221f547d8d16868de09ced5fa743e'
sys.path[:0]=[str(ROOT),str(PRE),str(BASE)]
from allocate import application,dev
from design import (keys,read,table,once,save,side,digest,controller,YAW,ARMS,utc,hash_json)
from evaluate_interface import verify as verify_source
from geometry import Walker


def ids(stage):
    source=END_TO_END/'partition.csv'
    assert stage in STAGES and digest(source)==MANIFEST
    with source.open() as f:seq=[r for r in csv.DictReader(f) if r['block']==stage]
    assert len(seq)==len({q['eid'] for q in seq})==100
    return seq


def scenarios(stage):
    spec='rxr/val_unseen/val_unseen_guide.json.gz' if stage=='rxr' else 'r2r/val_unseen/val_unseen.json.gz'
    root=ROOT.parents[2]/'resources/assets/StreamVLN'
    with gzip.open(root/spec,'rt') as stream:tasks=json.load(stream)['episodes']
    db={str(q['episode_id']):q for q in tasks if stage=='r2r' or
        (q['info']['role']=='guide' and q['instruction']['language'] in ('en-IN','en-US'))}
    assert len(db)==(3669 if stage=='rxr' else 1839)
    for m in ids(stage):
        ep=db[m['eid']]
        assert Path(ep['scene_id']).stem==m['scene'] and ep['instruction'].get('language','en')==m['language']
        assert len(ep['reference_path'])>=2 and len(ep['goals'])>=1
    return db


def sources():
    keep=[HERE/n for n in ['held_positions.py','run_held.py','score_held.py','start.sh','test_transfer.py']]
    keep+=[PRE/n for n in ('evaluate_interface.py','score_interface.py','allocate.py')]
    keep+=dev.names()+[dev.HERE/'report_interface.py',dev.DIRECTION/'report.py',BASE/'run_20261226_04_crossed/report.py',
        END_TO_END/'partition.csv',BASE/'geometry.py',ROOT/'scripts/evo_workers.py']
    stamps={str(p.relative_to(ROOT)):digest(p) for p in keep}
    return keep,hash_json(stamps)


def native(stage,e):
    return OUT.parent/END_TO_END.name/stage/'episodes'/('episode-'+e)/'scored.json'


def baseline(stage,r,ep):
    e=r['eid']
    path=native(stage,e)
    s=read(path)
    assert (s['seed'],s['eid'],s['block'],s['instruction'])==(100,e,stage,ep['instruction']['instruction_text'])
    a=s['outcomes'][s['aliases'].get('native','native')]
    assert (a['episode_id'],a['scene'])==(e,r['scene'])
    assert 0<len(a['actions'])<=500 and 'S' not in a['actions'][:-1] and set(a['actions'])<=set('SFLR')
    return a


def retain(r):
    if r['status']!='ready':return r['status']
    if r['goal_dist']<3:return 'near'
    if r['moves']+6>64 or r['h']+6>=500:return 'budget_for_yaw'
    if 1 not in r['actions'][r['t']:]:return 'no_translation'
    return 'ready'


def make_points(stage):
    import prepare
    assert Path(prepare.__file__).resolve()==dev.REFERENCE/'prepare.py'
    assert (END_TO_END/'summary.json').is_file() and (END_TO_END/'paired.csv').is_file()
    db=scenarios(stage)
    nav=Walker(ROOT)
    selection=[]
    records=[]
    with tempfile.TemporaryDirectory(dir='/tmp',prefix='evo-held-') as td:
        prepare.BASE=Path(td)
        for m in ids(stage):
            e=m['eid']
            task=db[e]
            a=baseline(stage,m,task)
            seq=a['actions']
            nav.replay(task,seq,a)
            tmp=prepare.BASE/('episode-'+e)
            tmp.mkdir()
            with (tmp/'events.jsonl').open('w') as f:
                for i,act in enumerate(seq,1):
                    f.write(json.dumps(dict(kind='observation',frame=i,executed=prepare.ACT['SFLR'.index(act)]))+'\n')
            r=prepare.generate(task,nav.nav)
            r.update(src=stage,side=side(e,m['scene']),original=r.pop('text'),sha=digest(native(stage,e)))
            r['status']=retain(r)
            assert r['scene']==m['scene']
            rec={k:r.get(k) for k in 'src eid scene status t h moves dt dh goal_dist sha'.split()}
            rec.update(seed=100,language=m['language'],path=m['path'])
            selection.append(rec)
            if r['status']=='ready':
                assert ''.join('SFLR'[a] for a in r['actions'][:r['t']])==seq[:r['t']]
                fields='eid src original scene t h moves actions side xyz rotation goal_dist sh dh dt sha'
                records.append({k:r[k] for k in fields.split()})
    return records,selection


def assign(rows,bank):
    ctl=controller(bank)
    return [application(q['eid'],v,*keys(q,v),ctl) for q in rows for v in YAW]


def checkpoint():
    verify_source()
    info=read(OUT.parent/PRE.name/'published.json')
    assert info['checkpoint']==digest(dev.checkpoint(4))
    return read(dev.checkpoint(4))


def seal(expected):
    assert sources()[1]==expected
    bank=checkpoint()
    details=[]
    checks={}
    for stage in STAGES:
        folder=OUT/stage
        folder.mkdir(parents=True,exist_ok=True)
        rr,sel=make_points(stage)
        details.extend(sel)
        policy=assign(rr,bank)
        assert len(policy)==2*len(rr)
        once(folder/'positions.json',rr)
        once(folder/'choices.json',policy)
        checks[stage]={name:digest(folder/name) for name in ('positions.json','choices.json')}
        print(stage,len(rr),Counter(q['status'] for q in sel),Counter((q['state'],q['sector']) for q in policy))
    table(HERE/'selection.csv',details)
    once(OUT/'seal.json',dict(inputs=checks,selection=digest(HERE/'selection.csv'),source=expected,
          policy=digest(dev.checkpoint(4)),ancestry=digest(OUT.parent/PRE.name/'choices.json'),
          original=digest(END_TO_END/'paired.csv')))
    if not (OUT/'published.json').exists():save(OUT/'published.json',dict(utc=utc(),checksum=digest(OUT/'seal.json')))
    assert read(OUT/'published.json')['checksum']==digest(OUT/'seal.json')
    print('manifest',digest(OUT/'seal.json'))


def verify(stage,expected):
    assert stage in STAGES
    sealed=read(OUT/'seal.json')
    assert expected==digest(OUT/'seal.json')==read(OUT/'published.json')['checksum']
    assert digest(HERE/'selection.csv')==sealed['selection'] and sealed['source']==sources()[1]
    assert sealed['ancestry']==digest(OUT.parent/PRE.name/'choices.json')
    assert sealed['policy']==digest(dev.checkpoint(4)) and sealed['original']==digest(END_TO_END/'paired.csv')
    target=OUT/stage
    for f,x in sealed['inputs'][stage].items():assert digest(target/f)==x
    rr,choices=read(target/'positions.json'),read(target/'choices.json')
    assert choices==assign(rr,read(dev.checkpoint(4)))
    assert len({(q['eid'],q['state']) for q in choices})==len(choices)==len(rr)*2
    return rr,choices


if __name__=='__main__':
    if sys.argv[1:]==['design']:
        for stage in STAGES:
            db=scenarios(stage)
            print(stage,len(ids(stage)),Counter(r['language'] for r in ids(stage)))
        print('source',sources()[1])
    else:
        assert len(sys.argv)==2
        seal(sys.argv[1])
