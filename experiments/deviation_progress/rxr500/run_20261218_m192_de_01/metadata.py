"""Offline accounting only. Keys use both group and task. Do not pass these fields to inference."""
from run import *
from cohorts import zipped,GUIDE,tokens,RES
import csv
from collections import Counter,defaultdict

def record():
    rows=panel()
    raw={str(x['episode_id']):x for x in zipped(GUIDE)}
    archived=OUT.with_name(BASE.name)
    group={g:[] for g in ('open','F','D','E')}
    group['open']=zipped(RES/'opennav100/rand100.json.gz')
    group['F']=[raw[r['episode']] for r in csv.DictReader(open(archived/'heldF_M192_scored.csv')) if r['expert']=='asena']
    for (g,k,x),(h,l,y) in zip(rows[::2],rows[1::2]):
        a,b=Path(x['capture']),Path(y['capture'])
        assert g==h and a.parts[-2]==b.parts[-3] and b.name=='policy_front'
        e=raw[a.parts[-2]]
        assert ' '.join(e['instruction']['instruction_text'].split())==' '.join(x['instruction'].split())
        group[g].append(e)
    assert len({str(e['episode_id']) for g in 'DE' for e in group[g]})==300
    seen=defaultdict(list);lines=[]
    for g,eps in group.items():
        for e in eps:
            route,path,ends,text=tokens(e)
            key=dict(group=g,episode=str(e['episode_id']),scene=route[0],language=e['instruction'].get('language','en'))
            for f,v in zip(('trajectory','path','ends','instruction'),(route,path,(ends[0],min(ends[1:],ends[:0:-1])),text)):
                k=(f,v)
                key[f+'_matches']=' '.join(seen[k])
                seen[k].append(g+'_'+key['episode'])
            lines.append(key)
    return lines
if __name__=='__main__':
    rows=record()
    with (HERE/'routes.csv').open('x') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for g in 'DE':
        sub=[r for r in rows if r['group']==g]
        print(g,len(sub),len(set(r['scene'] for r in sub)),Counter(r['language']for r in sub))
        for r in sub:
            if any(r[x] for x in r if x.endswith('_matches')):print(r)

