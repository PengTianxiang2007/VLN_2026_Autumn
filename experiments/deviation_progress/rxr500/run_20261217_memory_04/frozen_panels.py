"""Predeclare disjoint report slices without reading outcomes before the seal."""
from collections import Counter
import csv,json,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
def read(path):
    with path.open() as f:return list(csv.DictReader(f))
def groups():
    meta=read(HERE/'route_metadata.csv')
    seen={r['scene'] for r in meta if r['group']=='open'}
    f=[r for r in meta if r['group']=='F']
    assert len(f)==len({r['episode'] for r in f})==150
    return {r['episode']:(str(50*(i//50)+1)+'–'+str(50*(i//50)+50),
                           'shared' if r['scene'] in seen else 'other') for i,r in enumerate(f)}
def summary():
    from report import score,aggregate,save,OUT
    assert (OUT/'heldF_sealed.json').is_file()
    jobs=json.loads((HERE/'locked.json').read_text())['jobs']
    parts=groups()
    details=[]
    for v in jobs:
        rows=score('heldF',v)
        assert set(parts)=={x['episode'] for x in rows}
        for idx,field in enumerate(('order','scenario')):
            for label in dict.fromkeys(x[idx] for x in parts.values()):
                for exp in ('all','asena','streamvln'):
                    a=[x for x in rows if parts[x['episode']][idx]==label and exp in (x['expert'],'all')]
                    assert len({x['episode'] for x in a})*(2 if exp=='all' else 1)==len(a)
                    details.append(dict(version=v,field=field,label=label,expert=exp,**aggregate(a)))
    save(HERE/'frozen_panels.csv',details)
if __name__=='__main__':
    if len(sys.argv)==1:
        for i in (0,1):print(Counter(p[i] for p in groups().values()))
    elif sys.argv[1:]==['sealed']:summary()
    else:raise SystemExit('usage: frozen_panels.py [sealed]')
