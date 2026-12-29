"""Fix a physical handback and balanced action budget for the heading intervention."""
from collections import Counter
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
REF='run_20261226_03_oracle'
DEV='run_20261226_05_transfer'
sys.path[:0]=[str(ROOT),str(HERE),str(HERE.parent),str(HERE.parent/REF)]
from paired import read,table


def side(eid,scene):
    h=hashlib.sha256(f'evonav-yaw-v1/{scene}/{eid}'.encode()).digest()
    return 2+(h[-1]&1)


def derive_development(tasks):
    import prepare
    import habitat_sim as hs
    from geometry import Walker
    with (HERE.parent/DEV/'partition.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['split']=='development']
    assert len(rows)==97
    stages={r['eid']:'first' if i<48 else 'second' for i,r in enumerate(rows)}
    sources={e:OUT.parent/DEV/phase/('episode-'+e)/'scored.json' for e,phase in stages.items()}
    assert all(p.is_file() for p in sources.values()),'Wait for the complete 97 development A branches'
    w=Walker(ROOT)
    result=[]
    with tempfile.TemporaryDirectory(dir='/tmp',prefix='evo-heading-') as td:
        # Adapt the native action string to the unmodified run-03 action log reader.
        prepare.BASE=Path(td)
        for e in sorted(stages,key=lambda x:(tasks[x]['scene_id'],int(x))):
            s=read(sources[e])
            base=s['outcomes']['A']
            assert s['block']==stages[e] and s['seed']==100 and base['episode_id']==e
            assert tasks[e]['instruction']['instruction_text']==s['instruction']
            w.replay(tasks[e],base['actions'],base)
            folder=prepare.BASE/('episode-'+e)
            folder.mkdir()
            with (folder/'events.jsonl').open('w') as f:
                for i,a in enumerate(base['actions'],1):
                    ev=dict(kind='observation',frame=i,executed=prepare.ACT['SFLR'.index(a)])
                    f.write(json.dumps(ev)+'\n')
            r=prepare.generate(tasks[e],w.nav)
            r.update(native=base['success'],native_spl=base['spl'],original=r.pop('text'),src='new')
            result.append(r)
    return result


def main():
    assets=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN'
    tasks={str(x['episode_id']):x for x in json.load(gzip.open(assets/'r2r/val_unseen/val_unseen.json.gz'))['episodes']}
    base=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
    items=[]
    for r in read(OUT.parent/REF/'matched.json'):
        b=read(base/f"episode-{r['eid']}/result.json")
        assert r['original']==b['instruction']==tasks[r['eid']]['instruction']['instruction_text']
        r.update(native=b['success'],native_spl=b['spl'],src='open')
        items.append(r)
    items.extend(derive_development(tasks))
    assert len(items)==len({r['eid'] for r in items})==157
    matched=[]
    manifest=[]
    for r in items:
        e=r['eid']
        if r['status']=='ready':
            if r['goal_dist']<3.:r['status']='already_near'
            elif r['moves']+6>64 or r['h']+6>=500:r['status']='no_heading_budget'
            else:
                r['side']=side(e,r['scene'])
                matched.append({k:r[k] for k in ('eid','scene','original','t','dt','h','actions','moves','xyz','rotation',
                             'heading_error','dh','sh','goal_dist','src','side','native','native_spl')})
        manifest.append({k:r.get(k) for k in 'eid scene src status t dt h moves dh sh goal_dist side'.split()})
    dest=OUT/'heading.json'
    data=json.dumps(matched,indent=1,ensure_ascii=False,allow_nan=False)+'\n'
    if dest.exists():assert dest.read_text()==data
    else:dest.write_text(data)
    table(HERE/'manifest.csv',manifest)
    print('eligibility',Counter((x['src'],x['status']) for x in manifest))
    print('angles',Counter((x['src'],x['side']) for x in matched))
    checks={'n':len(matched),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}
    f=HERE/'selection.json'
    if f.is_file():assert read(f)==checks
    else:f.write_text(json.dumps(checks,indent=1)+'\n')
    print(checks)


if __name__=='__main__':main()
