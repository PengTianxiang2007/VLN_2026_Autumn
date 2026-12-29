"""Compare actual lexical starts with a trivial always-at-start readout. Requires no simulator."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
X = HERE.parent


def rows(file):
    with file.open() as f:return list(csv.DictReader(f))


def count(known):
    def correct(r):
        at_start = int(r['gold_word']) == 0
        assert at_start == (int(r['gold']) == 0)
        raw = r['word']
        assert int(r['exact']) == (raw==r['gold_word'])
        # Independent of any utility gate, the fallback for a missing word is the full text.
        effective = int(raw or '0')
        return dict(start=int(at_start),valid=int(bool(raw)),cut=int(effective>0),
                    exact=int(r['exact']),span=int(r['inside']),
                    fallback_exact=int(effective==int(r['gold_word'])),
                    fallback_span=int(r['inside']) if raw else int(at_start),
                    beyond_first=int((effective>0)==(not at_start)))
    records=[correct(r) for r in known]
    out=Counter()
    by_id=defaultdict(list)
    for row,v in zip(known,records):
        by_id[row['eid']].append(v)
        out.update(v)
    if not len(records):return dict(n=0)
    return dict(n=len(known),ids=len(by_id),buildings=len({r['scene'] for r in known}),
                counts=dict(out),per_task={k:mean(mean(y[k] for y in rr) for rr in by_id.values()) for k in out})


def analyze(population):
    known=[r for r in population if r['gold_word']!='']
    return dict(total=len(population),known=count(known),
                first=count([r for r in known if r['gold_word']=='0']),
                later=count([r for r in known if r['gold_word']!='0']),
                proposed_cut=count([r for r in known if int(r['word'] or '0')>0]))


def main():
    data=rows(X/'run_20261226_26_suffix/evaluation.csv')
    tested=[r for r in data if r['eligible']=='1']
    assert len(data)==200 and len(tested)==63==len({r['eid'] for r in tested})
    result={'handoff26':analyze(tested)}
    intermediate=X/'run_20261226_20_progress/observations.csv'
    if intermediate.exists():
        obs=rows(intermediate)
        for name,which in [('development',('first','second')),('open',('open',)),('extra',('transfer','holdout'))]:
            block=[r for r in obs if r['block'] in which]
            assert block
            result['along20_'+name]=analyze(block)
    for k,q in result.items():
        print(k,q['known']['n'],q['known']['counts'],'later',q['later']['n'],q['later']['counts']['exact'])
    (HERE/'lexical.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
