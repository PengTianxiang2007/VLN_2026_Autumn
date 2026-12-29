"""Evaluate a small mechanistic panel on development, by expert."""
from decisions import Rule,apply
from review_open import open_records,labels,sources
from collections import Counter
import sys

def counts(rows,truth,p):
    c=Counter()
    for k,rs in rows.items():
        expert=sources.expert(k)
        d=[apply(r,expert,p) for r in rs]
        success=truth[k]['success']=='1'
        c['queries']+=sum(a['queried'] for a in d)
        first=next(((r,a) for r,a in zip(rs,d) if a['alarm']),None)
        if first:
            r,d=first
            c[expert+('alert' if success else 'hit')]+=1
            if not r['stop']:c['early'+('alert' if success else 'hit')]+=1
    return [c[j] for j in ('asenahit','asenaalert','streamvlnhit','streamvlnalert','earlyhit','earlyalert','queries')]


def test(arm):
    rows=open_records(arm)
    truth=labels('open')
    print(arm)
    for p in [Rule(), Rule(arm),Rule(arm,persistence='strong'),Rule(arm,persistence='checked'),
              Rule(arm,persistence='checked',margin=-.5),
              Rule(arm,move='delayed',persistence='checked'),Rule(arm,move='delayed'),
              Rule(arm,move='sensitive'),Rule(arm,endpoint='sensitive'),
              Rule(arm,endpoint='cautious'),Rule(arm,endpoint='cautious',stop_margin=-2),
              Rule(arm,endpoint='inherited',move='sensitive')]:
        print(p.move,p.endpoint,p.persistence,p.margin,p.stop_margin,counts(rows,truth,p))
if __name__=='__main__':
    for a in sys.argv[1:]:test(a)
