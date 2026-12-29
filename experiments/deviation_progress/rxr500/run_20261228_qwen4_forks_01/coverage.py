"""Compare actual storage against independently reviewed opportunities. Not a correctness score."""
import csv,sys
from pathlib import Path
from experiment import HERE, OUT, load
from core.evo_recovery.m192_memory import history, junctions

def coverage(phase,arm):
    gold = {(r['tag'],int(r['start'])):r['split_visible'] for r in csv.DictReader((HERE/'dev_views.csv').open())}
    tags = load(HERE/'split.json')['dev']
    rows=[]
    for tag in tags:
        p = OUT/phase/arm/tag/'result.json'
        if not p.is_file():continue
        m=load(p)['memory']
        inputs={k:[] for k in ['yes','no','uncertain']}
        found={k:[] for k in inputs}
        fs=junctions(m)
        for r in history(m):
            k=gold.get((tag,r['start']))
            if k:
                inputs[k].append(r['start'])
                if r['forks']:found[k].append(r['start'])
        rows.append(dict(tag=tag, stored=len(fs), decisions=sum(bool(f['choice']) for f in fs),
            visible=inputs['yes'], stored_visible=found['yes'], stored_uncertain=found['uncertain'], stored_single=found['no']))
    if len(rows)==len(tags):
        (HERE/phase).mkdir(exist_ok=True)
        with (HERE/phase/f'{arm}_windows.csv').open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return dict(arm=arm,done=len(rows),nonempty=sum(bool(r['stored']) for r in rows),
        visible_tags=sum(bool(r['stored_visible']) for r in rows), visible_windows=sum(len(r['stored_visible']) for r in rows),
        single_windows=sum(len(r['stored_single']) for r in rows),uncertain_windows=sum(len(r['stored_uncertain']) for r in rows),
        forks=sum(r['stored'] for r in rows),choices=sum(r['decisions'] for r in rows),
        empty=[r['tag'].replace('open_streamvln-','s').replace('open_asena-','a') for r in rows if not r['stored']])

if __name__=='__main__':
    for phase in sys.argv[1:]:
        for arm in load(OUT/phase/'status.json')['completed']:
            print(*coverage(phase,arm).values())
