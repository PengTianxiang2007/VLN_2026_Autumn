"""Paired evaluation of choices locked before the full #36 report."""
from collections import Counter
from statistics import median
import sys
from protocol import HERE,MASK,MODEL,PLAN,study,read,rows,sha
from assign import seal,replay
from paired import table,dump,compare,describe,compact

POLICIES=('native','always','manual','pooled','selected')


def row(r,plan):
    for k in ('block','eid','scene','seed'):
        assert r[k]==str(plan[k])
    assert int(r['alarm'])==int(plan['alarm']) and int(r['physical'])==int(plan['feasible'])
    result=dict(block=r['block'],scene=r['scene'],seed=100,eid=r['eid'],t=r['t'],b=r['b'],
        alarm=int(plan['alarm']),feasible=int(plan['feasible']),cell=plan['cell'],checks=int(r['checks']),
        monitor_seconds=float(r['monitor_seconds']),retries=int(r['retries']),sol_full=None,sol_full_spl=None,
        sol_full_moves=None,sol_full_seconds=None)
    for name in POLICIES:
        arm=plan[name]
        key={'V':'arrival','A':'native'}[arm]
        moves=int(r[key+'_moves'])
        assert (arm=='V')==(moves>0)
        assert int(r[key+'_takeovers'])==int(arm=='V')
        s=r[key+'_elapsed']
        assert bool(s)==bool(moves)
        result.update({name:int(r[key]),name+'_spl':float(r[key+'_spl']),name+'_arm':arm,
            name+'_takeovers':int(arm=='V'),name+'_moves':moves,name+'_elapsed':float(s) if s else None,
            name+'_steps':int(r[key+'_steps'])})
    result.update(takeovers=result['selected_takeovers'],moves=result['selected_moves'],
                  total_moves=result['selected_moves'],since_takeover=result['selected_elapsed'])
    return result


def holm(tbl):
    for field in ('p_scene','p_episode'):
        a,b=sorted(('native','always'),key=lambda k:tbl[k][field])
        left=min(1.,2*tbl[a][field])
        tbl[a][field+'_holm']=left
        tbl[b][field+'_holm']=max(left,tbl[b][field])


def stats(g):
    contrasts={k:compare(g,k,'selected',ci=True) for k in POLICIES[:-1]}
    holm(contrasts)
    summary={}
    for k in POLICIES:
        elapsed=[v[k+'_elapsed'] for v in g if v[k+'_elapsed'] is not None]
        summary[k]=dict(**describe(g,k),takeovers=len(elapsed),moves=sum(v[k+'_moves'] for v in g),
            seconds=sum(elapsed),median=median(elapsed) if elapsed else None,
            differ=sum(v[k+'_arm']!=v['selected_arm'] for v in g))
    return dict(arms=summary,contrasts=contrasts,alarms=sum(q['alarm'] for q in g),
        feasible=sum(q['feasible'] for q in g),events=dict(Counter(v['cell'] for v in g if v['feasible'])))


def verify_observed():
    prior={v['eid']:v for v in rows(study(44)/'paired.csv')}
    seen=rows(HERE/'observed.csv')
    assert len(seen)==sum(int(q['feasible']) for q in prior.values())
    for v in seen:
        a=prior[v['eid']]
        assert a['matched']=='1' and a['seed']==v['seed']=='100'
        assert a['choice']==('D' if v['choice']=='A' else 'V')
        assert v['executed_success']==a['native' if v['choice']=='A' else 'live']


def main(expected):
    assert sha(PLAN)==expected and (study(36)/'summary.json').is_file()
    replay()
    verify_observed()
    selected=seal(sha(MODEL))
    lookup={(q['block'],q['eid']):q for q in rows(study(36)/'paired.csv')}
    assert len(lookup)==len(selected)==300
    data=[row(lookup[v['block'],v['eid']],v) for v in selected]
    info={}
    for k in ('r2r','open','rxr'):
        g=[v for v in data if v['block']==k]
        assert len(g)==100
        q=info[k]=stats(g)
        print(k,q['events'],[(n,compact(v),v['differ']) for n,v in q['arms'].items()])
    table(HERE/'paired.csv',data)
    dump(HERE/'summary.json',info)


if __name__=='__main__':main(sys.argv[1])
