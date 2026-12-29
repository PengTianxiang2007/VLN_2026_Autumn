"""Only OpenNav development, then the old A and B validation aggregates."""
from bind import LOCAL, E, PREVIOUS, PREVIOUS_OUT, now, read
from choices import EARLY, CONFIRM, alarm, profile
from data_options import examples_for
from meter import describe, save_csv
from stability import totals


def eligible(row):
    return row['meets_limit'] and row['hit'] >= 37 and row['early_hit'] >= 25


def screen(second=False):
    assert not (E / 'predictions.json').exists()
    assert not (LOCAL / 'frozen.json').exists()
    motions = CONFIRM if second else EARLY
    stops = ('verified', 'explicit') if second else ('pending', 'verified')
    options = {m+'_'+e:profile(m, 1., e, 1.5) for m in motions for e in stops}
    ref = read(E / 'frozen.json')['policies']
    controls = {v:ref[v]['streamvln'] for v in ('v72', 'v100', 'v105', 'v109')}
    rows = []
    kept = set()
    for group in ('dev', 'a', 'b'):
        if group != 'dev' and not kept:
            break
        data = [(i, h, z) for i, h, z in examples_for(group) if i['expert']=='streamvln']
        for name, p in {**controls, **options}.items():
            if group != 'dev' and name not in kept and name not in controls:
                continue
            results = [describe(i, h, [alarm(x, p) for x in z]) for i,h,z in data]
            row = dict(group=group, key=name, **p, **totals(results))
            rows.append(row)
            if group == 'dev' and name not in controls and eligible(row):
                kept.add(name)
    save_csv(LOCAL / ('confirm.csv' if second else 'screen.csv'), rows)
    for name in [*controls, *options]:
        seen = [r for r in rows if r['key'] == name]
        accepted = (name in kept and all(r['meets_limit'] for r in seen)
                    and sum(r['hit'] for r in seen[1:]) >= 69)
        print(name, *['%s/%s (%s/%s)' % (r['hit'], r['alert'], r['early_hit'], r['early_alert'])
                      for r in seen], '*' if accepted else '-')
    print(now(), len(rows), 'aggregates')


if __name__ == '__main__':
    import sys
    screen(sys.argv[1:] == ['confirm'])
