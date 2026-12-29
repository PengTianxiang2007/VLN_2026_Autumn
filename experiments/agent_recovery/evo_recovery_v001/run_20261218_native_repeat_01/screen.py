"""Compare three completed native rows per ID. Never export test outcomes to development."""
import csv
import json
from pathlib import Path
import hashlib
from partition import split, seal
from statistics import mean

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=ROOT/'outputs/deviation_progress/opennav100/run_20261211_online_01'
SPLIT=HERE.parent/'run_20261218_m192_01'
DEST=OUT/'screen'

def read(p):
    return json.loads(p.read_bytes())

def cohorts():
    pilot,extend,held=[(SPLIT/(name+'.txt')).read_text().split() for name in ('pilot','expand','confirm')]
    assert [len(pilot),len(extend),len(held)]==[20,30,50]
    assert len(set(pilot+extend+held))==100
    assert pilot+extend==(SPLIT/'development.txt').read_text().split()
    return pilot,extend,held

def historical():
    initial={}
    for path in sorted(BASE.glob('lane[01]/result.json')):
        for row in map(json.loads,path.read_text().splitlines()):
            i=str(row['episode_id'])
            assert i not in initial and row['success'] in (0,1) and 0<=row['spl']<=1
            initial[i]=row
    assert len(initial)==100
    return initial

def verify(current, orig, i):
    assert current['expert']=='streamvln' and current['mode']=='native'
    assert current['seed']==100 and current['budget']==500 and current['episode_id']==i
    assert current['scene']==orig['scene_id']
    assert current['instruction'].strip()==orig['episode_instruction'].strip()
    assert not any(current[k] for k in ('takeovers','external_moves','model_calls','probes'))
    assert current['success'] in (0,1) and 0<=current['spl']<=1 and 0<current['steps']<=500

def score(rows):
    return dict(scored=len(rows),success=int(sum(r['success'] for r in rows)),spl=mean(r['spl'] for r in rows))

def screen():
    assert read(OUT/'status3.json')['phase']=='completed', 'Wait for GPU 1'
    run2,run3=(read(OUT/f) for f in ('launch.json','launch3.json'))
    assert run2['ids']==run3['ids'] and (run2['gpu'],run3['gpu'])==(0,1)
    pilot,extend,held=cohorts()
    first=historical()
    assert set(pilot+extend+held)==set(first)
    paths=[OUT/'round2',OUT/'native3']
    for path in paths:
        assert {p.parent.name for p in path.glob('episode-*/result.json')}=={'episode-'+i for i in first}
    rows=[]
    scores=[[],[],[]]
    digest=hashlib.sha256()
    for i in pilot+extend+held:
        r1=first[i]
        group=[r1]
        for path in paths:
            item=read(path/f'episode-{i}/result.json')
            verify(item,r1,i)
            group.append(item)
        row=dict(episode=i,seed=100)
        for k,r in enumerate(group,1):
            scores[k-1].append(r)
            row.update({f'r{k}':int(r['success']), f'spl{k}':r['spl'], f'steps{k}':r['steps']})
        digest.update(json.dumps(row,sort_keys=True).encode())
        if i in held:
            continue
        failures=sum(1-int(r['success']) for r in group)
        rows.append(dict(**row, failures=failures,eligible=int(failures>=2),stage='pilot' if i in pilot else 'expand'))
    assert len(rows)==50
    selected=[r['episode'] for r in rows if r['eligible']]
    sets={'pilot':[i for i in pilot if i in selected],'expand':[i for i in extend if i in selected],'development':selected}
    assert not set(selected).intersection(held)
    assert sets['pilot']+sets['expand']==sets['development']
    sets,reserved=split(sets,ROOT.parents[2]/'resources/assets/StreamVLN/opennav100/rand100.json.gz')
    for run in (OUT.parent/'run_20261218_sol_filtered_01').glob('sol*/batch-*/episode-*'):
        assert run.name.split('-')[1] not in reserved
    sealed=seal(OUT/'reserved_shared',reserved)
    dev_hist={str(k):sum(r['failures']==k for r in rows) for k in range(4)}
    rows=[r for r in rows if r['episode'] not in reserved]
    for r in rows:
        r['stage']='pilot' if r['episode'] in sets['pilot'] else ('expand' if r['episode'] in sets['expand'] else 'excluded')
    dest=DEST
    dest.mkdir(exist_ok=True)
    with (dest/'development.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for key,ids in sets.items():
        (dest/(key+'.txt')).write_text(' '.join(ids)+'\n')
    info=dict(shared_scenes=7,shared_paths=0,rounds=[score(s) for s in scores],seed=100,all_results_sha256=digest.hexdigest(),
              failures_development=dev_hist,hard_test=len(reserved),hard_test_sha256=sealed,training=len(sets['development']),
              eligible=len(selected),pilot=len(sets['pilot']),expand=len(sets['expand']),held_out=len(held))
    (dest/'summary.json').write_text(json.dumps(info,indent=2)+'\n')
    print(json.dumps(info))

if __name__=='__main__':
    screen()
