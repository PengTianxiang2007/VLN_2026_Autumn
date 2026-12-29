"""Only the 200 development recordings; report each expert and leave-one-house-out ranges."""
from collections import Counter,defaultdict
from probe_rules import counts
from review_open import open_records,labels,sources
from decisions import Rule,apply,replace
from panel import PANEL
from context_api import cohort
from analysis_io import save
import sys

def evaluate(rows,arm):
    truth=labels('open')
    table=[]
    for name,p in PANEL.items():
        if p.arm:p=replace(p,arm=arm)
        cases=[]
        for k,rs in rows.items():
            e=sources.expert(k)
            d=[apply(r,e,p) for r in rs]
            first=next(((r,a) for r,a in zip(rs,d) if a['alarm']),None)
            cases.append(dict(key=k,expert=e,scene=truth[k]['scene'],success=int(truth[k]['success']),
                              alarm=bool(first),early=bool(first and not first[0]['stop']),
                              questions=sum(x['queried'] for x in d)))
        def extract(items):
            b=[r for r in items if not r['success']]
            g=[r for r in items if r['success']]
            count=lambda s,k:sum(int(v[k]) for v in s)
            return dict(hit=count(b,'alarm'),fail=len(b),alert=count(g,'alarm'),success=len(g),
                        early_hit=count(b,'early'),early_alert=count(g,'early'),questions=count(items,'questions'))
        print(name,arm,counts(rows,truth,p),end=' ')
        for e in ['asena','streamvln']:
            population=[r for r in cases if r['expert']==e]
            offsets=[extract([r for r in population if r['scene']!=room]) for room in {r['scene'] for r in population}]
            upper=max(round(z['alert']/z['success']*100,2) for z in offsets)
            lower=min(round(z['hit']/z['fail']*100,2) for z in offsets)
            table.append(dict(version=name,arm=arm,expert=e,**extract(population),max_alert_drop_house=upper,
                              min_recall_drop_house=lower))
            print(e,upper,end=' ')
        print()
    return table

if __name__=='__main__':
    out=[]
    for arm in sys.argv[1:]:out.extend(evaluate(open_records(arm),arm))
    save(cohort.OUT/'comparison-open.csv',out)
