"""Paired changes from disabling one source of memory during a fresh OpenNav replay."""
from report import score,aggregate,save,HERE
from collections import Counter
import sys
VARS=['M39-no_note','M39-no_fork','M39-no_proof','M39-none']
def compare(base,other):
    assert len(base)==len(other)
    changes=Counter()
    for a,b in zip(base,other):
        assert all(a[k]==b[k] for k in ('group','key','success','expert','calls','spl','stop','terminal'))
        side='success' if a['success'] else 'fail'
        changes['inputs_changed']+=int(b['live']>0)
        changes['first_changed']+=int(a['first']!=b['first'])
        if a['alarm']!=b['alarm']:
            assert b['live']>0
            direction='lost' if a['alarm'] else 'added'
            changes[direction+'_'+side]+=1
        if not b['live']:
            assert a['early']==b['early'] and a['first']==b['first']
    return {k:changes[k] for k in ('inputs_changed','first_changed','added_fail','lost_fail','added_success','lost_success')}
def make(name,phases):
    assert set(phases)<={'dev','screen','larger'} or phases==['confirm']
    data={v:[x for p in phases for x in score(p,v)] for v in ['M39']+VARS}
    rows=[]
    for exp in ('all','asena','streamvln'):
        subset={v:[x for x in values if exp in ('all',x['expert'])] for v,values in data.items()}
        for v,values in subset.items():
            row=dict(version=v,expert=exp,**aggregate(values),**compare(subset['M39'],values))
            rows.append(row)
            if exp=='all':
                print(v,row['alarm_fail'],row['alarm_success'],'early',row['early_fail'],row['early_success'],
                    'changed',row['inputs_changed'],'new/lost F,S',row['added_fail'],row['lost_fail'],row['added_success'],row['lost_success'])
    save(HERE/(name+'_memory_effects.csv'),rows)
if __name__=='__main__':make(sys.argv[1],sys.argv[2].split('+'))
