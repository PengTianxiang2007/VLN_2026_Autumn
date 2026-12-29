"""Compare finished development episodes with Qwen H9 online and H15 offline."""
import csv
from statistics import mean
import sys

from metrics import HERE, OUT, NATIVE, SCREEN, write_table
from pairs import events, signature, trace

OLD = HERE.parent/'run_20261218_m192_01'


def compare(stage, version):
    if stage not in ('pilot', 'expand', 'development'):
        raise ValueError('Only compare development groups')
    ids = (SCREEN/(stage+'.txt')).read_text().split()
    assert set(ids) <= set((SCREEN/'development.txt').read_text().split())

    def select(path):
        with path.open() as src:
            rows = [r for r in csv.DictReader(src) if r['expert']=='streamvln'
                    and r['episode'] in ids and r['seed']=='100']
        assert len(rows) == len(ids) and {r['episode'] for r in rows} == set(ids)
        return {r['episode']:r for r in rows}

    sol = select(OUT/version/'paired.csv')
    h9 = select(OLD/'H9_development.csv')
    h15 = select(OLD/'one_edit/M192_recovery_development.csv')
    rows = []
    for i in ids:
        a, b, c = h9[i], h15[i], sol[i]
        assert all(a[k] == c[k] for k in ('before', 'base_spl', 'baseline_steps', 'scene'))
        assert (b['base'], b['h9']) == (a['before'], a['after'])
        old = OUT.parent/OLD.name/a['base']/('episode-'+i)
        new = NATIVE/'round2'/('episode-'+i)
        def digest(folder):
            return signature(folder, int(a['baseline_steps']), *trace(events(folder)))
        r = dict(episode=i, seed=100, original=a['before'], base_spl=a['base_spl'],
                 baseline_match=int(digest(old)==digest(new)))
        for tag, record in [('qwen_H9',a), (version,c)]:
            for k in ('after','spl','decisions','interventions','external_each','external',
                      'first_control_to_score_s','steps','probes','total_s','prefix_match'):
                r[tag+'_'+k] = record[k]
        for k in ('H15','H15_spl','H15_source','H15_takeovers','H15_external_steps',
                  'H15_steps','H15_post_takeover_s','Sol_full'):
            r[k] = b[k]
        rows.append(r)
    write_table(OUT/f'{stage}_H9_H15_{version}.csv', rows)
    for label,k,s in [('original','original','base_spl'),('H9','qwen_H9_after','qwen_H9_spl'),
                      ('H15 offline','H15','H15_spl'),(version,version+'_after',version+'_spl')]:
        n = sum(int(r[k]) for r in rows)
        print(label, f'{n}/{len(ids)} ({n/len(ids):.1%})', 'SPL', round(mean(float(r[s]) for r in rows),6))
    print('Native trace mismatches', [r['episode'] for r in rows if not r['baseline_match']])


if __name__=='__main__':
    compare(*sys.argv[1:])
