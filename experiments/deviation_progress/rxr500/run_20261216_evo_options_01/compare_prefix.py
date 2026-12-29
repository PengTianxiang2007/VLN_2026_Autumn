"""Check that the deployed call subsets reproduce their full-evidence alarms."""
from cohorts import OLD_OUT, OUT
from data_options import sample
from choices import candidates, alarm
from evaluate_profiles import Archive, events
from observations import observe
from collections import Counter


def archive(key,group):
    a=Archive(key,[])
    for part in ('end','trail','ledger','stage'):
        log=OLD_OUT/part/group/(key+'.jsonl')
        for q in events(log):
            j=(q['end'],q['job'])
            a.attempts[j]+=1
            if 'error' not in q:
                a.ok[j]=q
    return a


if __name__=='__main__':
    data=list(sample('dev'))
    # Include a long non-STOP trajectory and a trajectory with an in-motion vote.
    items=data[:2]+[next(r for r in data if not r[1][-1]['stop']),
                     next(r for r in data if any('progress' in q for q in r[3]['ledger']))]
    for info,history,c,e in items:
        a=archive(info['key'],'dev')
        views=list(observe(history,c,e))
        checked=set()
        for name,p in candidates():
            pair=p['motion'],p['end']
            if pair in checked:
                continue
            checked.add(pair)
            result=a.run(c,history,e,p)
            assert result['alarms']==[j for j,x in enumerate(views) if alarm(x,p)], (name,info['key'])
    print('Prefix/whole decisions and per-policy image requests match on',len(items),'examples and',len(checked),'rule types')
