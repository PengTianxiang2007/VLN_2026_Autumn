"""External validity. Item-level replay on the real, pose-free recovery controller in #40."""
import csv
from evaluate_interface import verify
from allocate import HERE,BASE,OUT,TRANSFER,Counter,read,digest,table,COLD,WARM
from paired import dump,describe,compare,compact


def summary(rows):
    out=dict(n=len(rows))
    if not rows:return out
    out['scores']={k:describe(rows,k) for k in ('native','cold','history','chosen','pooled','fixed_rule')}
    out['paired']={k:compare(rows,k,'chosen',ci=True) for k in ('native','cold','history')}
    out['choices']=Counter(r['arm'] for r in rows)
    out['cells']=Counter(r['sector'] for r in rows)
    out['same_as_manual']=sum(r['arm']==r['fixed_rule_arm'] for r in rows)
    checked=[r for r in rows if r['heading'] is not None]
    out['heading_observed']=len(checked)
    out['matches_heading_band']=sum((r['sector']=='straight')==(r['heading']<=45.) for r in checked)
    return out


def main():
    verify()
    assert (HERE/'summary.json').exists() and (TRANSFER/'summary.json').exists()
    ref=read(OUT/'choices.json')['secondary']
    by_key={(r['eid'],r['state']):r for r in ref}
    with (TRANSFER/'paired.csv').open() as f:data=[r for r in csv.DictReader(f) if int(r['possible'])]
    assert len(data)==79 and len(by_key)==2*len(data)
    rows=[]
    for r in data:
        e=r['eid']
        for st,c,h,angle in [('arrival','B','V','angle_after'),('correction','P','H','angle_before')]:
            q=by_key[e,st]
            assert int(r['seed'])==100 and r[c+'_moves']==r[h+'_moves']
            row=dict(eid=e,seed=100,scene=r['scene'],block=r['block'],state=st,sector=q['sector'],
                    command_degrees=q['angle'],heading=float(r[angle]) if r[angle] else None,
                    t=int(r['t']),b=int(r['b']),eligible=int(int(r['stationary']) and int(r['alternative'])),
                    arm=q['chosen'],takeovers=1,moves=int(r[c+'_moves']),total_moves=int(r[c+'_moves']),
                    native=int(r['A']),native_spl=float(r['A_spl']),sol_full=None,sol_full_spl=None,
                    sol_full_moves=None,sol_full_seconds=None)
            for key,arm in [('cold',COLD),('history',WARM),*((k,q[k]) for k in ('chosen','pooled','fixed_rule'))]:
                assert arm in (COLD,WARM)
                v=c if arm==COLD else h
                assert int(r[v+'_takeovers'])==1 and r[v+'_effective']==v
                row.update({key:int(r[v]),key+'_spl':float(r[v+'_spl']),key+'_elapsed':float(r[v+'_elapsed']),key+'_arm':arm})
            rows.append(row)
    output={}
    for pos in ('arrival','correction'):
        same=[r for r in rows if r['state']==pos]
        groups={'all':same,'dev':[r for r in same if r['block'] in ('first','second')],
                'open':[r for r in same if r['block']=='open'],'transfer':[r for r in same if r['block']=='transfer']}
        output[pos]={}
        for tag,g in groups.items():
            results=output[pos][tag]=dict(feasible=summary(g),returned=summary([r for r in g if r['eligible']]))
            for name,stats in results.items():
                if stats['n']:print(pos,tag,name,*(k+' '+compact(stats['scores'][k]) for k in ('native','cold','history','chosen')))
    table(HERE/'natural.csv',rows)
    dump(HERE/'natural.json',output)


if __name__=='__main__':main()
