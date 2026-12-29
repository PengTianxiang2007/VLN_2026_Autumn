"""Compare detector outputs for the same OpenNav recordings. Replays are not new samples."""
from report import read,HERE,save,Counter,sys

def compare():
    left=read(HERE/'open_pairs.csv')
    right=read(HERE/'confirm_pairs.csv')
    info=[]
    assert len(left)==len(right)==200
    for v in ('M13-simple','M16','M29','M39'):
        for exp in ('all','asena','streamvln'):
            counts=Counter()
            for a,b in zip(left,right):
                assert all(a[k]==b[k] for k in ['group','key','episode','expert','success','spl','calls','actions'])
                if exp not in ('all',a['expert']):continue
                counts['n']+=1
                counts['first_diff']+=a[v+'_first']!=b[v+'_first']
                counts['alarm_diff']+=a[v+'_alarm']!=b[v+'_alarm']
                counts['prestop_diff']+=a[v+'_early']!=b[v+'_early']
                if a[v+'_alarm']!=b[v+'_alarm']:
                    outcome='success' if int(a['success']) else 'fail'
                    counts[('added_' if int(b[v+'_alarm']) else 'removed_')+outcome]+=1
            rec=dict(version=v,expert=exp,**{k:counts[k] for k in
                ('n','alarm_diff','first_diff','prestop_diff','added_fail','removed_fail','added_success','removed_success')})
            info.append(rec)
            if exp=='all':print(rec)
    save(HERE/'repeat_effects.csv',info)

if __name__=='__main__':compare()
