"""Disjoint classification of native failures. Upper bounds are diagnostics, never executed policies."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
from connectivity import connected

D=Path(__file__).resolve().parent
SPEC={
    '40':('A','D',('P','H','B','V')),
    '36':('native','clear',('initial','ninety','arrival','live')),
}
REASONS=('no_alarm','clear_sufficient','only_move','no_move_available','none_other','none_returned')


def label(v,exp):
    native,clear,options=SPEC[exp]
    alert=int(v['alarm'])
    moves=int(v['possible' if exp=='40' else 'physical'])
    eligible=int(v['stationary']=='1' and v['alternative']=='1') if exp=='40' else int(v.get('eligible')=='1' and connected(v))
    assert eligible<=moves<=alert and v['seed']=='100'
    tags=[q for q in options if int(v[q]) and moves]
    y,d=int(v[native]),int(v[clear])
    if not alert:
        assert d==y and all(int(v[k])==d for k in options)
    elif not moves:
        assert all(int(v[k])==d for k in options)
    else:
        assert all(int(v[k+'_moves'])>0 for k in options)
    if y:cause='native_success'
    elif not alert:cause='no_alarm'
    elif d:cause='clear_sufficient'
    elif tags:cause='only_move'
    elif not moves:cause='no_move_available'
    elif not eligible:cause='none_other'
    else:cause='none_returned'
    row=dict(block=v['block'] if v['block'] not in ('first','second') else 'dev',
             eid=v['eid'],seed=v['seed'],scene=v['scene'],reason=cause,native=y,native_spl=float(v[native+'_spl']),
             alarm=alert,feasible=moves,eligible=eligible,clear=d,clear_spl=float(v[clear+'_spl']),
             solved_by_move=int(bool(tags)),mixed=int(moves and 0<len(tags)<len(options)),successful_moves=' '.join(tags),
             solvable=int(bool(y or d or tags)),
             hurt_possible=int(y and (not d or (moves and len(tags)<len(options)))))
    for arm in options:
        row[arm]=int(v[arm])
        row[arm+'_spl']=float(v[arm+'_spl'])
    return row


def summarize(rr,exp):
    causes=Counter(r['reason'] for r in rr)
    assert len(rr)==len({(r['eid'],r['seed']) for r in rr})
    assert len(rr)==sum(causes[k] for k in REASONS)+causes['native_success']
    def agg(subset):
        return dict(n=len(subset),**{k:sum(r[k] for r in subset)
            for k in ('alarm','feasible','eligible','clear','solved_by_move','mixed','solvable','hurt_possible')})
    def result(k):
        return dict(s=sum(r[k] for r in rr),n=len(rr),sr=mean(r[k] for r in rr),spl=mean(r[k+'_spl'] for r in rr),
                    saved=sum(r[k]>r['native'] for r in rr),hurt=sum(r[k]<r['native'] for r in rr))
    arms=['native','clear',*SPEC[exp][-1]]
    fail=[r for r in rr if not r['native']]
    upper=sum(r['solvable'] for r in rr)
    assert upper==len(rr)-len(fail)+causes['clear_sufficient']+causes['only_move']
    assert all(r[a+'_spl']==0 for r in rr for a in arms if r[a]==0)
    return dict(n=len(rr),native_failures=len(fail),failure_partition={k:causes[k] for k in REASONS},
                without_moving=causes['native_success']+causes['clear_sufficient'],best_possible=upper,
                move_exclusive=agg([r for r in rr if r['reason']=='only_move']),
                all=agg(rr),failed=agg(fail),
                eligible_failures=agg([r for r in fail if r['eligible']]),
                native_success=agg([r for r in rr if r['native']]),scores={a:result(a) for a in arms})


def main(exp):
    path,=D.parent.glob('run_*_'+exp+'_*/paired.csv')
    with path.open() as f:examples=[label(r,exp) for r in csv.DictReader(f)]
    parts=defaultdict(list)
    for r in examples:parts[r['block']].append(r)
    assert {k:len(v) for k,v in parts.items()}==(
         dict(dev=97,open=100,transfer=100) if exp=='40' else dict(r2r=100,open=100,rxr=100))
    result=dict(source=str(path.relative_to(D.parent)),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    for part,rr in parts.items():
        info=summarize(rr,exp)
        print(part,info['native_failures'],info['failure_partition'],'ceiling',info['best_possible'],
              'only move, eligible',info['move_exclusive']['eligible'])
        result[part]=info
    (D/f'opportunity{exp}.json').write_text(json.dumps(result,indent=1)+'\n')
    with (D/f'opportunity{exp}.csv').open('w') as f:
        out=csv.DictWriter(f,fieldnames=examples[0].keys())
        out.writeheader()
        out.writerows(examples)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('experiment',choices=SPEC)
    main(cli.parse_args().experiment)
