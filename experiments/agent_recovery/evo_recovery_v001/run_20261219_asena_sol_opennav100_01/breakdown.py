"""Descriptive paired outcomes. An alarm is a model decision, not a human label."""
from pathlib import Path
import csv
from statistics import mean
from score import OUT, read, write_csv, dump

PREVIOUS=OUT.parent/'run_20261218_sol_opennav100_01'


def csv_rows(file):
    with file.open(newline='') as f:
        return list(csv.DictReader(f))


def outcome(expert,scope,rows):
    n=len(rows)
    base=sum(int(r['before']) for r in rows)
    online=sum(int(r['after']) for r in rows)
    recovered=sum(int(r['change'])>0 for r in rows)
    lost=sum(int(r['change'])<0 for r in rows)
    assert online-base==recovered-lost
    return dict(expert=expert,scope=scope,n=n,
        native_succeeded=base,native_failed=n-base,online_succeeded=online,online_failed=n-online,
        rescued=recovered,regressed=lost,both_succeeded=base-lost,both_failed=n-base-recovered,
        rescued_among_native_failures=recovered/(n-base) if n>base else None,
        native_spl=mean(float(r['base_spl']) for r in rows) if n else None,
        v2_spl=mean(float(r['spl']) for r in rows) if n else None,
        reviews=sum(int(r['alerts']) for r in rows),
        interventions=sum(int(r['interventions']) for r in rows),
        moves=sum(int(r['external']) for r in rows))


def summarize(run,expert):
    rows=csv_rows(run/'paired.csv')
    timeline={r['episode']:r for r in csv_rows(OUT/(expert+'_timeline.csv'))}
    assert len(rows)==len(timeline)==100
    assert {r['episode'] for r in rows}==set(timeline)
    assert all(r['seed']==timeline[r['episode']]['seed']=='100' and r['expert']==expert for r in rows)
    assert not any(t['issues'] for t in timeline.values())
    def alarm(r):
        return '!' in timeline[r['episode']]['timeline']
    assert all(alarm(r)==(int(r['alerts'])>0) for r in rows)
    def took(r):
        return int(r['interventions'])>0
    def moved(r):
        return int(r['external'])>0
    tests={'all':lambda r:True,'alarm':alarm,'no_alarm':lambda r:not alarm(r),
           'alarm_continue_only':lambda r:alarm(r) and not took(r),
           'intervention':took,'stationary_only':lambda r:took(r) and not moved(r),'motion':moved}
    tests.update({f'first_{phase}':(lambda r,phase=phase:timeline[r['episode']]['first_alarm_kind']==phase)
                  for phase in ('navigation','stop')})
    tests.update({f'interventions_{n}':(lambda r,n=n:int(r['interventions'])==n) for n in range(4)})
    stats={k:outcome(expert,k,[r for r in rows if f(r)]) for k,f in tests.items()}
    assert stats['all']['n']==stats['alarm']['n']+stats['no_alarm']['n']
    assert stats['alarm']['n']==stats['intervention']['n']+stats['alarm_continue_only']['n']
    assert stats['intervention']['n']==stats['stationary_only']['n']+stats['motion']['n']
    return stats


def report():
    runs={'streamvln':PREVIOUS}
    if read(OUT/'summary.json')['n']==100:
        runs['asenavln']=OUT
    stats={e:summarize(p,e) for e,p in runs.items()}
    dump(OUT/'breakdown.json',stats)
    write_csv(OUT/'alarm_summary.csv',[r for s in stats.values() for r in s.values()])
    for e,s in stats.items():
        print(e,s['alarm'])


if __name__=='__main__':
    report()
