"""Seal the unchanged primary panel and supplement before attaching F labels."""
from dataclasses import asdict
import csv
import sys
import measure
import supported
from measure import cohort,check,LOCK,HERE,OUT,read,save
EXTRA=HERE/'extra_lock.json'


def additions():
    check()
    files=('supported.py','support_report.py','measure.py','run_supported.py',
           'evidence_pass.py','paired_trace.py','support_development.csv')
    return dict(primary=cohort.sha(LOCK),
                families={v:asdict(p) for v,p in supported.ALL.items()},
                files={f:cohort.sha(HERE/f) for f in files},
                development='OpenNav 200. Retrospective D and E aggregate results of M6-M11 informed the '
                'additional conservative panel. No F outcomes or example reviews before both seals.',
                comparison='Original M9 remains primary. Report all supplementary versions and the '
                'M13 no-map control. Prefer passing candidates with strong failure detection, breaking '
                'ties by detection before proposed STOP. Strictly below 20% successful trajectories '
                'flagged for each expert. D and E are historical diagnostics. F is the paired holdout.')


def verify():
    current=read(EXTRA)
    current.pop('created')
    if current!=additions():raise RuntimeError('Supplement has changed since its freeze')


def predict(g):
    return measure.predictions(g,include_queries=False,policies=supported.ALL,judge=supported.apply)


def stats(rows):
    return measure.table(rows,policies=supported.ALL)


def show(rows):
    for x in rows:
        print(*(x[k] for k in ('group','version','expert','hit','fail','alert','success',
                                'early_hit','early_alert','calls','seconds')),flush=True)


def develop():
    check()
    assert not EXTRA.exists()
    policies={**supported.PANEL,**supported.DEVELOPMENT_ONLY,**supported.CONTROLS}
    items=measure.predictions('open',include_queries=False,policies=policies,judge=supported.apply)
    result=measure.table(measure.attach('open',items),policies=policies)
    save(HERE/'support_development.csv',result)
    show(result)


def evaluate(g):
    verify()
    if g not in ('open','D','E','F'):raise ValueError(g)
    rows=predict(g)
    dest=OUT/f'blind_supplement_{g}.csv'
    if not dest.exists():save(dest,rows)
    with dest.open() as file:
        assert list(csv.DictReader(file))==[{k:'' if v is None else str(v) for k,v in r.items()} for r in rows]
    lock=dict(group=g,predictions=cohort.sha(dest),lock=cohort.sha(EXTRA))
    seal=OUT/f'predictions_supplement_{g}.json'
    if not seal.exists():cohort.once(seal,dict(lock,at=cohort.now()))
    assert all(read(seal)[k]==v for k,v in lock.items())
    if g=='F':
        # Also save the primary blind table before joining *any* outcomes.
        main=measure.seal(g)
        both=dict(primary=cohort.sha(HERE/'evaluation.json'),supplementary=cohort.sha(seal),
                  sample=cohort.sha(HERE/'paired_sealed.json'))
        combined=HERE/'both_sealed.json'
        if not combined.exists():cohort.once(combined,dict(sealed=cohort.now(),**both))
        assert all(read(combined)[k]==v for k,v in both.items())
        measure.grade(g,main)
    combined=measure.attach(g,rows)
    result=stats(combined)
    if g=='open':
        with (HERE/'support_development.csv').open() as f:
            included=[r for r in csv.DictReader(f) if r['version'] not in supported.DEVELOPMENT_ONLY]
            assert included==[{k:'' if v is None else str(v) for k,v in r.items()} for r in result]
    save(HERE/f'support_metrics_{g}.csv',result)
    save(HERE/f'support_cases_{g}.csv',combined)
    show(result)


if __name__=='__main__':
    for cmd in sys.argv[1:]:
        if cmd=='develop':develop()
        elif cmd=='lock':
            if not EXTRA.exists():cohort.once(EXTRA,dict(created=cohort.now(),**additions()))
            verify()
            print('Frozen',cohort.sha(EXTRA))
        else:evaluate(cmd)
