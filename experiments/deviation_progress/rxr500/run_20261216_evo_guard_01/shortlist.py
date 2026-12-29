"""Compare small sets of corroboration rules, gated on the OpenNav development set."""
import sys
from operating import evidence, evaluate_rows, report, summary


def compare(kind, validation):
    versions = {'ledger': (74, 75, 76), 'stage': (77, 78, 79)}[kind]
    candidates = [(v, 1, stop) for v in versions for stop in (1.5, 2, 2.5, 3)]
    continuous = 81 if kind == 'ledger' else 80
    candidates += [(continuous, early, stop) for early in (1, 1.5, 2) for stop in (1, 1.5, 2, 2.5)]
    if kind == 'stage':
        candidates += [(82, early, stop) for early, stop in
                       ((1, 2), (1, 2.5), (1.5, 1.5), (1.5, 2), (2, 1.5), (2, 2))]
    inputs = ['end', 'trail', 'repeat', kind]
    dev = evaluate_rows(evidence('dev', inputs), candidates)
    report(['dev'], dev, kind + '_dev.csv')
    if not validation:
        return
    qualified = [tuple(s.values()) for s, rows in dev
                 if summary(rows)['hit'] >= 42 and summary(rows)['alert'] < 25]
    rows = [r for g in ('a', 'b') for r in evidence(g, inputs)]
    report(['a', 'b'], evaluate_rows(rows, qualified), kind + '_valid.csv')


if __name__ == '__main__':
    compare(sys.argv[1], 'valid' in sys.argv[2:])
