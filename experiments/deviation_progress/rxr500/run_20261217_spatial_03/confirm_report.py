"""Follow-up to D/E aggregate alerts. Only one policy, no threshold sweep."""
import csv,sys
from bridge import HERE,PARENT,OUT,sources,cohort,stream,merge
from choose import verify as verify_parent
from confirmation import Confirmation
from analysis_io import save
import measure

LOCK=HERE/'confirmation_lock.json'


def predict(g):
    out=[]
    holds=[]
    cost=measure.bills(g)
    for k,c,m,rows in stream(g):
        expert=sources.expert(k)
        if g=='F':
            blob=cohort.read(cohort.OUT/'traces'/(k+'.json'))
            original=blob['original']
            full,local=blob['cost']['full'],blob['cost']['local']
        else:
            original=cohort.read(sources.DEST/'traces'/g/(k+'.json'))['records']
            full,local=cost[k,'v106'],cost[k,'local']
        ref=measure.choice(original,expert,k,'v106',g,full)
        seq=merge(g,k,c,m,rows,'graph' if g=='open' else 'no_query')
        controller=Confirmation(expert)
        result=measure.choice(seq,expert,k,'M20',g,local,{'M20':controller},
                              lambda r,ex,p:p.advance(r))
        result.update(parent=ref['first'],parent_early=ref['early'],
                      with_five=int(result['early'] and c['actions'][result['first']:].count(1)>=5))
        out.append(result)
        for e in controller.trace:
            if not e['previous']:continue
            holds.append(dict(group=g,key=k,expert=expert,suspect=e['previous']['at'],review=e['t'],
                              resolution=e['resolution'],delay=e['t']-e['previous']['at']))
    assert len(out)==(200 if g=='open' else 300)
    return out,holds


def decision():
    with (HERE/'confirmation_metrics_open.csv').open() as f:
        rows={r['expert']:r for r in csv.DictReader(f)}
    joint=rows['both']
    return (all(int(rows[ex]['passes']) for ex in ('asena','streamvln')) and
            int(joint['hit'])>=54 and int(joint['alert'])<=12 and int(joint['early_hit'])>=25)


def snapshot():
    verify_parent()
    return dict(advance=decision(),created_after='Historical D/E aggregate M19 results. Prior panels unchanged. '
        'No F outcomes. One additional test for delay on M13, using original OpenNav thresholds for overall '
        'failure hits (>=54), M13 successful alarms (<=12), at least M14 early hits (>=25), successful alert '
        'under 20% per expert. Never backdate an alert. No additional model queries.',
        files={f:cohort.sha(HERE/f) for f in ['confirmation.py','confirm_report.py','confirmation_metrics_open.csv',
                                             'locked.json']})


def verify():
    lock=cohort.read(LOCK)
    lock.pop('created')
    assert snapshot()==lock


def evaluate(g):
    if g!='open':
        verify()
        assert decision()
    items,holds=predict(g)
    file=OUT/f'confirmation_blind_{g}.csv'
    if not file.exists():save(file,items)
    with file.open() as f:
        assert list(csv.DictReader(f))==[{k:'' if v is None else str(v) for k,v in r.items()} for r in items]
    if g=='F':
        lock=dict(predictions=cohort.sha(file),policy=cohort.sha(LOCK),sample=cohort.sha(PARENT/'paired_sealed.json'))
        seal=HERE/'confirmation_seal.json'
        if not seal.exists():cohort.once(seal,dict(lock,created=cohort.now()))
        assert all(cohort.read(seal)[k]==v for k,v in lock.items())
        from compare import test
        test('F')
    rows=measure.attach(g,items)
    stats=measure.table(rows,policies={'M20':None})
    save(HERE/f'confirmation_metrics_{g}.csv',stats)
    save(HERE/f'confirmation_cases_{g}.csv',rows)
    if holds:save(HERE/f'confirmation_windows_{g}.csv',holds)
    for a in stats:
        print(*(a[z] for z in ('group','expert','hit','fail','alert','success','early_hit','early_alert',
                                  'calls','seconds')),flush=True)


if __name__=='__main__':
    for group in sys.argv[1:]:
        if group=='lock':
            if not LOCK.exists():cohort.once(LOCK,dict(created=cohort.now(),**snapshot()))
            verify()
            print('Advance M20',decision(),flush=True)
        elif group in ('open','D','E','F'):evaluate(group)
        else:raise ValueError(group)
