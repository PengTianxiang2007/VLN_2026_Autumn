"""Define persistent stalls or loops on the causal image evidence."""
from collections import deque
def repetition(records,limit=3,span=4,cutoff=3.0):
    recent=deque(maxlen=span)
    for item in records:
        found=min(item['delta'],item['revisit'])<=cutoff
        recent.append(int(found))
        if found and sum(recent)>=limit:yield item['t']

if __name__=='__main__':
    import sys
    from meter import *
    for g in sys.argv[1:]:
        items=loaded(g,['repeat'])
        for k,n in [(2,3),(3,4),(3,5)]:
            for cutoff in (2.55,5,10):
                alarms_by_motion=[]
                for i,h,c,e in items:
                    hits=set(repetition(e['repeat'],k,n,cutoff))
                    alarms_by_motion.append(describe(i,h,[w['end'] in hits for w in h]))
                s=summary(alarms_by_motion)
                print(g,k,n,cutoff,s['hit'],s['alert'],s['early_hit'],s['early_alert'])
