"""Development ablations. STOP policy stays fixed but can follow a different prior decision."""
from report import score, aggregate, HERE, save


def compare(method):
    stats=[]
    raw={v:score('confirm',v) for v in [method]+[method+'-'+s for s in ('no_note','no_fork','no_proof','none')]}
    for expert in ('all','asena','streamvln'):
        subset={v:[r for r in records if expert in ('all',r['expert'])] for v,records in raw.items()}
        for v,sample in subset.items():
            row=dict(version=v,expert=expert,**aggregate(sample),inputs_changed=0,first_changed=0,stop_changed=0,
                     added_fail=0,lost_fail=0,added_success=0,lost_success=0)
            for a,b in zip(subset[method],sample,strict=True):
                assert all(a[k]==b[k] for k in ('key','expert','actions','success','spl','stop','transit'))
                if v==method:continue
                row['inputs_changed']+=b['live']>0
                row['first_changed']+=a['first']!=b['first']
                row['stop_changed']+=a['terminal']!=b['terminal']
                if b['live']==0:
                    assert all(a[k]==b[k] for k in ('first','early','terminal','alarm','calls'))
                if a['alarm']!=b['alarm']:
                    field=('added_' if b['alarm'] else 'lost_')+('success' if a['success'] else 'fail')
                    row[field]+=1
            if expert=='all':
                print(v,'overall',row['alarm_fail'],row['alarm_success'],'transit',row['early_fail'],
                      row['early_success'],'changed inputs, stop',row['inputs_changed'],row['stop_changed'])
            stats.append(row)
    save(HERE/(method+'_memory_effects.csv'),stats)


if __name__=='__main__':
    import sys
    compare(sys.argv[1])
