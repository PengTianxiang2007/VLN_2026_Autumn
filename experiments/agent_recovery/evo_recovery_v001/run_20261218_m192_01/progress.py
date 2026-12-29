"""Read only completed Habitat scores. Keep resumed runs paired by expert, episode and seed."""
from collections import Counter
from pathlib import Path
import sys
from statistics import mean
from pairs import HERE, OUT, EXPERTS, read

def sample(runs, ids):
    found={}
    for tag in runs:
        for name in EXPERTS:
            folder=OUT/(tag+'-'+name)
            for p in sorted(folder.glob('episode-*/result.json')):
                r=read(p)
                if ids is not None and r['episode_id'] not in ids:
                    continue
                k=name,r['episode_id'],r['seed']
                assert k not in found and name==r['expert'] and r['seed']==100, (k,p)
                found[k]=r
    return found

def show(rows):
    n=len(rows)
    if not n:
        return '0'
    count=sum(r['success'] for r in rows)
    return f'{count}/{n} ({count/n:.1%}) SPL {mean(r["spl"] for r in rows):.6f}'

if __name__=='__main__':
    orig, current, *panels=sys.argv[1:]
    ids=None if not panels else {i for q in panels for i in (HERE/(q+'.txt')).read_text().split()}
    b=sample(orig.split(','),ids)
    rs=sample(current.split(','),ids)
    for name in (*EXPERTS,'all'):
        base=[r for k,r in b.items() if name in (k[0],'all')]
        rows=[(b[k],r) for k,r in rs.items() if name in (k[0],'all')]
        print(name, 'baseline',show(base),'matched',show([o for o,t in rows]),'current',show([t for o,t in rows]),
              'saved/lost',sum(o['success']<t['success'] for o,t in rows),sum(o['success']>t['success'] for o,t in rows),
              'interventions',sum(t['takeovers'] for _,t in rows))
    for k,r in rs.items():
        d=[a for a in r['decisions'] if a['option']!='A']
        if d:
            print(k[0],k[1],b[k]['success'],r['success'],len(d),[len(a['moves']) for a in d],r['external_moves'],
                  round(r['seconds']-d[0]['takeover_seconds'],2),'s')
