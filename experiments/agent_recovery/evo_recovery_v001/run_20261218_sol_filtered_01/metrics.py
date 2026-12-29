"""Post-episode evaluation. Neither the worker nor Sol reads reference scores."""
import csv
import json
from pathlib import Path
from statistics import mean
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
NATIVE=OUT.parent/'run_20261218_native_repeat_01'
SCREEN=NATIVE/'screen'
sys.path.insert(0,str(HERE.parent/'run_20261218_m192_01'))
from pairs import paired, read

def store(path, content):
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as f:
        f.write(content)
    Path(f.name).replace(path)

def write_table(path,rows):
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    Path(f.name).replace(path)

def paired_row(folder, eligibility):
    cached=folder/'paired_native.json'
    if cached.exists():
        return read(cached)
    i=folder.name.split('-')[1]
    ref=eligibility[i]
    assert int(ref['failures'])>=2
    row=paired(folder,NATIVE/'round2'/folder.name)
    assert row['episode']==i and row['seed']==100 and row['before']==int(ref['r2'])
    result=read(folder/'result.json')
    assert result['mode']=='online'
    assert row['expert']=='streamvln' and row['steps']<=500
    def soleffects():
        for p in sorted(folder.glob('alarm-*/try-*/session.json')):
            s=read(p)
            assert (s['model'],s['effort'])==('gpt-6.2-sol','high')
            yield s['thread']
    sessions=list(soleffects())
    assert len(sessions)>=len(result['decisions'])
    decisions=result['decisions']
    attrib=bool(row['interventions'] and row['prefix_match'])
    row.update(eligible_failures=int(ref['failures']),r1=int(ref['r1']),r1_spl=float(ref['spl1']),
               r3=int(ref['r3']),r3_spl=float(ref['spl3']),net=row['change'] if attrib else 0,
               alerts=len(decisions),sessions=len(sessions),
               review_seconds=round(sum(d['control_seconds'] for d in decisions),3),
               r2_action_delta=row['steps']-row['baseline_steps'])
    store(cached,json.dumps(row,indent=2,allow_nan=False)+'\n')
    return row

def stats(rows):
    n=len(rows)
    data=dict(scored=n)
    if not rows:
        return data
    for name,key,spl in [('R1','r1','r1_spl'), ('StreamVLN','before','base_spl'),
                         ('R3','r3','r3_spl'),('Sol','after','spl')]:
        data[name]=dict(success=sum(r[key] for r in rows),sr=mean(r[key] for r in rows),
                        spl=mean(r[spl] for r in rows))
    for key in ['interventions','external','probes','sessions','requests','zero_moves','alerts','review_seconds','total_s']:
        data[key]=sum(r[key] for r in rows)
    data.update(rescued=sum(r['net']==1 for r in rows),harmed=sum(r['net']==-1 for r in rows),
                intervened=sum(r['interventions']>0 for r in rows),activated=sum(r['alerts']>0 for r in rows),
                mismatch=[r['episode'] for r in rows if not r['prefix_match']],
                unexplained_change=[r['episode'] for r in rows if r['net']!=r['change']])
    return data

def report(version,stage):
    base=OUT/version
    ids=(SCREEN/'development.txt').read_text().split()
    eligible={r['episode']:r for r in csv.DictReader((SCREEN/'development.csv').open()) if r['eligible']=='1' and r['episode'] in ids}
    assert set(eligible)==set(ids)
    folders={}
    for f in sorted(base.glob('batch-*/episode-*/result.json')):
        i=f.parent.name.split('-')[1]
        if i in folders or i not in eligible:
            raise ValueError(f'Duplicate or ineligible scored task {i}')
        folders[i]=f.parent
    rows=[paired_row(folders[i],eligible) for i in ids if i in folders]
    if rows:
        write_table(base/'paired.csv',rows)
    summary=stats(rows)
    summary.update(version=version,reference='R2',stage=stage,eligible=26,development=len(ids),hard_test=9)
    for s in ('pilot','expand'):
        subset=[r for r in rows if eligible[r['episode']]['stage']==s]
        summary[s]=stats(subset)
    store(base/'summary.json', json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary),flush=True)
    gate=summary['pilot']
    # The three-run filter can leave no native successes to harm. Count distinct
    # matched cases with an actual intervention, not three calls on one episode.
    tried=sum(r['prefix_match'] and r['interventions']>0 and r['before']==0
              for r in rows if eligible[r['episode']]['stage']=='pilot')
    if stage=='pilot' and tried>=5 and not gate['rescued']:
        store(base/'early_stop.json',json.dumps(dict(reason='no_rescue_after_five_intervened_failures',
                                                    summary=summary), indent=2)+'\n')
    elif summary['scored']>=5 and summary['harmed']-summary['rescued']>=2:
        store(base/'early_stop.json',json.dumps(summary,indent=2)+'\n')

if __name__=='__main__':
    report(*sys.argv[1:3])
