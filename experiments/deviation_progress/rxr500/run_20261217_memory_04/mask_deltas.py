"""Post-selection OpenNav uncertainty only. Reuse the declared path-level paired analysis."""
import random
from paired import blocks, paired_effects
from report import HERE, score, save


def build():
    complete = score('confirm', 'M192')
    groups = blocks(complete)
    assert len(complete) == 200 and len(set(groups)) == 96
    out = []
    for name in ('no_note', 'no_fork', 'no_proof', 'none'):
        other = 'M192-' + name
        masked = score('confirm', other)
        assert all((a['key'], a['terminal'], a['calls']) == (b['key'], b['terminal'], b['calls'])
                   for a, b in zip(complete, masked, strict=True))
        for window in ('alarm', 'early'):
            full = [dict(x, alarm=x[window]) for x in complete]
            ref = [dict(x, alarm=x[window]) for x in masked]
            for r in paired_effects(full, ref, groups, 'M192', other, random.Random(20261217)):
                print(other, window, r['outcome'], r['difference_pp'], r['low_pp'], r['high_pp'])
                out.append(dict(window=window, **r))
    save(HERE / 'open_read_deltas.csv', out)


if __name__ == '__main__':
    build()
