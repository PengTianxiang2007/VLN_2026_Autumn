"""OpenNav only. Inspect spatial evidence marginals before freezing changes."""
from analysis_io import labels,load
from collections import Counter
import sys
records=load('open',sys.argv[1] if len(sys.argv)>1 else 'spatial')
truth=labels('open')
for stop in (False,True):
    print('STOP',stop)
    for success in ('0','1'):
        for alarm in ('0','1'):
            rows=[(k,r) for k,rs in records.items() if truth[k]['success']==success and truth[k]['alarm']==alarm
                  for r in rs if r['stop']==stop and r['extra'] is not None]
            print('success',success,'alarm',alarm,'count',len(rows),'scores',sorted([round(r['extra'],1) for _,r in rows]))
            if (alarm!=success or not stop):continue
            for key,r in rows:
                print(key,r['extra'],r['g'],r['b'],r['position'],r['proposal'],r['near'],r['final'],
                      r['goal_left'],r['goal_here'],r['state'],r['order'])
