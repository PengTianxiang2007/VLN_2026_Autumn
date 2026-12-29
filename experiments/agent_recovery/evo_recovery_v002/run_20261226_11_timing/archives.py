"""Compare source trajectory populations without attributing old predictions to new trajectories."""
from pathlib import Path
import csv
import json
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'
PRIOR=OUT/'deviation_progress/opennav100/run_20261215_moon_mia_01'
BASE=OUT/'agent_recovery/evo_recovery_v001'
folders={'streamvln':BASE/'run_20261218_native_repeat_01/round2','asena':BASE/'run_20261219_asena_sol_opennav100_01/native'}
sys.path.insert(0,str(HERE.parent))
from paired import read,table,dump,compare

act=['stop','forward','left','right']
rows=[]
for c in read(PRIOR/'cases.json'):
    name=c['backbone']
    eid=str(c['episode_id'])
    folder=folders[name]/('episode-'+eid)
    s=read(folder/'result.json')
    assert (s['episode_id'],s['instruction'].strip(),s['seed'],c['seed'])==(eid,c['instruction'].strip(),100,100)
    assert s['scene'] in c['scene']
    events=[json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
    plans=[[e['frame'],[act.index(x) for x in e['plan']['actions']]] for e in events
            if e['kind']=='proposal' and e['plan']['generated']]
    actions=[act.index(e['executed']) for e in events if e['kind']=='observation' and e['frame']]
    assert len(actions)==s['steps'] and len(c['actions'])==c['steps']
    match=actions==c['actions']
    first=next((i for i,(x,y) in enumerate(zip(c['actions'],actions)) if x!=y),None)
    if not match and first is None:first=min(len(actions),c['steps'])
    if match:assert s['success']==c['success'] and abs(s['spl']-c['spl'])<1e-5
    rows.append(dict(expert=name,eid=eid,scene=s['scene'],seed=100,reference=c['success'],reference_spl=c['spl'],
        current=s['success'],current_spl=s['spl'],before=c['steps'],after=len(actions),actions_equal=int(match),
        plans_equal=int(plans==c['plans']),first_difference=first))
info={}
for name in folders:
    group=[r for r in rows if r['expert']==name]
    assert len(group)==100
    info[name]=dict(compare(group,'reference','current'),actions_equal=sum(r['actions_equal'] for r in group),
                    plans_equal=sum(r['plans_equal'] for r in group))
    print(name,info[name])
dump(HERE/'archives.json',info)
table(HERE/'archives.csv',rows)
