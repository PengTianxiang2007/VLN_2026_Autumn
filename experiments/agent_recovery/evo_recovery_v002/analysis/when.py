"""Descriptive replay after unblinding 12 and 17, with no new policy or detector fit."""
from pathlib import Path
import csv
import sys
from statistics import median
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from paired import table,compare,describe,compact,dump


def row(q):
    rec={k:q[k] for k in ('eid','seed','scene','who','part','moon_t','mia_t')}
    assert q['matches']=='1'
    both=q['who']=='MI'
    same=both and q['moon_t']==q['mia_t']
    if same:
        assert q['moon']==q['mia'] and abs(float(q['moon_spl'])-float(q['mia_spl']))<1e-6
    active=sorted([k for k in ('moon','mia') if q[k+'_alarm']=='1'],key=lambda k:int(q[k+'_t']))
    rec['order']='tie' if same else (active[0] if active else 'neither')
    rec['lag']=abs(int(q['moon_t'])-int(q['mia_t'])) if both else None
    retrigger=active[-1] if both else 'moon_native'
    for tag,arm in [('native','moon_native'),('moon','moon'),('mia','mia'),
                    ('first',active[0] if active else 'moon_native'),('both',retrigger)]:
        rec[tag]=int(q[arm])
        rec[tag+'_spl']=float(q[arm+'_spl'])
    return rec


def main():
    with (HERE/'detector_pairs.csv').open() as f:
        rr=[row(q) for q in csv.DictReader(f)]
    assert len(rr)==len({(q['eid'],q['seed']) for q in rr})==297
    out={}
    for tag,keep in [('all',lambda q:True),('common',lambda q:q['who']=='MI'),
                     ('different',lambda q:q['who']=='MI' and q['lag']>0)]:
        for part in ('all','dev','open','transfer'):
            rows=[q for q in rr if (part=='all' or q['part']==part) and keep(q)]
            s=out[tag+'_'+part]={a:describe(rows,a) for a in ['native','moon','mia','first','both']}
            s['earlier_vs_later']=compare(rows,'both','first',ci=True)
            s['earlier_vs_native']=compare(rows,'native','first',ci=True)
            if tag=='different':s['median_lag']=median(r['lag'] for r in rows)
            if part=='all':
                print(tag,*(a+' '+compact(s[a]) for a in ('native','first','both')),
                      *(s['earlier_vs_later'][k] for k in ['win','loss','p_scene','p_episode']))
    table(HERE/'when.csv',rr)
    dump(HERE/'when.json',out)


if __name__=='__main__':main()
