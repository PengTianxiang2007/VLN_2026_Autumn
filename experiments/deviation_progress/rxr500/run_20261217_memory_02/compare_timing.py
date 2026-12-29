"""One hypothesis about a missed opportunity: act on a witnessed fork immediately."""
import csv
import sys
from trials import OUT, panel, replay_prefix
from assess_memory import save

def compare(dev):
    phase='dev' if dev else 'test'
    rows=[r for r in csv.DictReader((OUT/(phase+'_pairs.csv')).open()) if r['version']=='M16']
    labels={(r['group'],r['key']):r for r in rows}
    changes=[]
    for g,k,c in panel(dev):
        m=replay_prefix(dev,g,k,c)
        r=labels[g,k]
        extra=next((x for x in m['temporal'] if x['verdict']=='off' and
                    any(f['choice'] and f['via']>x['start'] for f in x['forks'])),None)
        before=int(r['first']) if r['first'] else None
        earlier=bool(extra and (before is None or extra['end']<before))
        changes.append(dict(group=g,key=k,success=int(r['success']),alarm=int(r['alarm']),early=int(r['early']),
            branch_alarm=int(extra is not None),earlier=int(earlier),checkpoint=extra['end'] if extra else '',
            old_first=r['first']))
    assert len(changes)==len(rows)
    save(OUT/(phase+'_fork.csv'),changes)
    for y in (0,1):
        a=[r for r in changes if r['success']==y]
        print(phase,'success',y,'eligible',sum(r['branch_alarm'] for r in a),
              'earlier',sum(r['earlier'] for r in a),
              'added early',sum(r['branch_alarm'] and not r['early'] for r in a),
              'added total',sum(r['branch_alarm'] and not r['alarm'] for r in a))
if __name__=='__main__':compare(sys.argv[1]=='dev')
