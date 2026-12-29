"""Compare motion and stopping evidence using the development recordings only."""
from review_open import open_records,labels
import csv,sys,statistics
from context_api import cohort,sources
from analysis_io import save
from collections import Counter


def build(arm):
    records=open_records(arm)
    history=labels('open')
    examples=[]
    for key,rows in records.items():
        for r in rows:
            if not r['extra']:continue
            i=r['info']
            examples.append(dict(key=key,expert=sources.expert(key),success=int(history[key]['success']),
              event='stop' if r['stop'] else 'move',t=r['t'],alarm=int(r['alarm']),
              base=r['b'],verified=int(r['verified']),dual=int(r['dual']),consecutive=int(r['consecutive']),
              global_stop=r['g'],arrived=r['position'],remaining=r['final'],local=r['proximity'],
              proposal=r['proposal'],near=r['near'],seg=r['seg'],active=r['state'],forward=r['advanced'],
              contradictions=i['conflict_windows'],removed=i['left'],reference=i['goal_candidate'],
              here=i['same_goal_label'],first=i['first_conflict'],visits=i['repeated_visits'],
              visit_count=i['distinct_places'],travel=i['conflict_travel'],last=r['past_t'],
              score=r['score'],track=r['route'],error=round(r['extra']['error'],2),
              distance=round(r['extra']['distance'],2),near_exit=bool(i['candidate_transition'])))
    save(cohort.OUT/f'open-{arm}.csv',examples)
    for event in ('move','stop'):
        for success in (0,1):
            for alarm in (0,1):
                numbers=[float(i['error' if event=='move' else 'distance']) for i in examples
                          if i['event']==event and i['success']==success and i['alarm']==alarm]
                print(event,'success',success,'alarm',alarm,'N',len(numbers),'median',statistics.median(numbers),
                      'above0',sum(n>0 for n in numbers))


if __name__=='__main__':
    for a in sys.argv[1:]:build(a)
