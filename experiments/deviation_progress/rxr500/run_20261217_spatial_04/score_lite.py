"""Join fixed predictions to the already graded comparison. Never opens raw F scores."""
import csv
import sys
from lite import HERE, BASE, OUT, cohort, RULES
from replay_lite import CONTROL
from measure import table
from analysis_io import save


def read_rows(path):
    with path.open() as f:
        for row in csv.DictReader(f):
            for k in ('first','parent','parent_early','alarm','early','wide','wide_early','with_five',
                      'extra','requests','success','seed'):
                if k in row:
                    row[k] = int(row[k]) if row[k] else None
            for k in ('probe_s','service_s','spl'):
                if k in row:
                    row[k] = float(row[k])
            yield row


def evaluate(group):
    record = cohort.read(HERE/f'predictions_{group}.json')
    path = OUT/f'blind_{group}.csv'
    assert record['predictions'] == cohort.sha(path)
    if group != 'open':
        from admission import check
        check()
        assert record['rule'] == cohort.sha(HERE/'admission.json')
    if group == 'F':
        assert (BASE/'both_sealed.json').exists()
        assert (BASE.with_name('run_20261217_spatial_03')/'predictions_F.json').exists()
    original = {(x['key'],x['version']):x for x in read_rows(BASE/f'support_cases_{group}.csv')}
    fresh = list(read_rows(path))
    kinds = list(dict.fromkeys(x['version'] for x in fresh))
    base = [r for (_,v),r in original.items() if v in ('v106',*RULES)]
    effects = {}
    for row in fresh:
        source = 'M13' if row['version']==CONTROL else row['version'].removesuffix('-lite')
        ref = original[row['key'],source]
        assert row['expert']==ref['expert'] and row['group']==ref['group']
        assert row['parent']==ref['parent'] and row['parent_early']==ref['parent_early']
        assert row['requests']==ref['requests'] and abs(row['service_s']-ref['service_s']) < 0.001
        row.update({q:ref[q] for q in ('scene','episode','success','spl','seed')})
        for ex in ('both',row['expert']):
            d = effects.setdefault((row['version'],ex),dict(group=group,version=row['version'],expert=ex,
               against=source,rows=0,changed_alarm=0,changed_first=0,changed_reason=0,
               hits_delta=0,alerts_delta=0,early_hits_delta=0,early_alerts_delta=0))
            d['rows']+=1
            d['changed_alarm']+=row['alarm']!=ref['alarm']
            d['changed_first']+=row['first']!=ref['first']
            d['changed_reason']+=row['reason']!=ref['reason']
            for field,prefix in (('alarm',''),('early','early_')):
                d[prefix+('alerts_delta' if row['success'] else 'hits_delta')]+=row[field]-ref[field]
    metrics = table(base+fresh,policies=(*RULES,*kinds))
    assert all(r['n']==(100 if group=='open' else 150)*(2 if r['expert']=='both' else 1)
               for r in metrics)
    save(HERE/f'cases_{group}.csv',fresh)
    save(HERE/f'metrics_{group}.csv',metrics)
    save(HERE/f'paired_{group}.csv',list(effects.values()))
    for r in metrics:
        if r['expert']=='both':
            d = effects.get((r['version'],'both'),{})
            print(group,r['version'],r['hit'],r['fail'],r['alert'],r['success'],r['early_hit'],
                  r['early_alert'],d.get('changed_first',''),d.get('changed_reason',''))


if __name__ == '__main__':
    for g in sys.argv[1:]:
        evaluate(g)
