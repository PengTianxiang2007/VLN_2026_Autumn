"""Post hoc location by input analysis. Both handoffs use the very same pre-t slots."""
from collections import Counter
import csv
import math
from pathlib import Path
from statistics import mean,median
import sys
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path[:0]=[str(BASE),str(BASE/'run_20261226_19_subgoal')]
from paired import describe,table,dump,read,compare
from subgoal import source,marks
from components import stats,holm

STUDY=BASE/'run_20261226_38_semantic'
POS=('early','late')
CMD=('full','early','late')


def load(name):
    with (STUDY/(name+'.csv')).open() as f:return list(csv.DictReader(f))


def task_rows():
    db,fg=source()
    sel={r['eid']:r for r in load('selection') if r['status']=='ready'}
    out=[]
    for m in load('paired'):
        e=m['eid']
        v=sel[e]
        assert m['seed']=='100' and m['scene']==v['scene']
        y=dict(eid=e,seed=100,scene=m['scene'],group=m['group'],t=int(m['t']),s=float(v['st']))
        ends,arc=marks(db[e],fg)
        for p in POS:
            node=int(v[p+'_node'])
            assert node in ends or node-1 in ends or node+1 in ends
            y[p+'_offset']=arc[node]-y['s']
            y[p+'_goal']=float(v[p+'_goal_dist'])
            y[p+'_stage']=m[p+'_type']
            for c in CMD:
                key=p+'_'+c
                for letter,h in [('C','original'),('H','prefix')]:
                    original=p+'_'+h+'_'+c
                    for suffix in ('','_spl','_common','_common_spl','_32','_first'):
                        to=float if suffix.endswith('spl') else int
                        value=m[original+suffix]
                        y[key+'_'+letter+suffix]=int(value=='F') if suffix=='_first' else to(value)
                for suffix in ('','_spl','_common','_common_spl','_32','_first'):
                    y[key+suffix]=y[key+'_H'+suffix]-y[key+'_C'+suffix]
                y[key+'_first_spl']=y[key+'_32_spl']=0.
        assert y['early_offset']<y['late_offset']
        out.append(y)
    assert len(out)==len(sel)==86
    return out


def per_group(g):
    result={'n':len(g)}
    if not g:return result
    for p in POS:
        k=p+'_full'
        result[p]=compare(g,k+'_C',k+'_H')
        result[p].update(offset=median(r[p+'_offset'] for r in g),goal=median(r[p+'_goal'] for r in g),
          ahead=sum(r[p+'_offset']>0 for r in g),farther_than_1=sum(r[p+'_offset']>1 for r in g),
          behind_by_1=sum(r[p+'_offset']<-1 for r in g),middle=sum(r[p+'_stage']=='middle' for r in g))
        for arm in ['H','C']:
            result[p][arm]=dict(forward=sum(r[k+'_'+arm+'_first'] for r in g),
                               hits=sum(r[k+'_'+arm+'_32'] for r in g))
    result['interaction']=stats.crossover(g,'late_full','early_full')
    return result


if __name__=='__main__':
    data=task_rows()
    q={name:stats.crossover(data,'late_'+name,'early_'+name) for name in CMD}
    for p in ('p_episode','p_scene'):holm(q,p)
    extra={s:stats.crossover(data,'late_full_'+s,'early_full_'+s) for s in ('common','32','first')}
    for s in ('32','first'):extra[s].pop('delta_spl')
    g={'all':data,'old':[r for r in data if r['group'].startswith('old_')],
       'other':[r for r in data if not r['group'].startswith('old_')]}
    for name in ('middle','final'):g[name]=[r for r in data if r['late_stage']==name]
    result={n:per_group(items) for n,items in g.items()}
    result.update(fixed_commands=q,secondary=extra)
    print([(k,round(s['delta_sr'],4),s['p_scene_holm'],s['p_episode_holm']) for k,s in q.items()])
    for r in data:
        for p in POS:
            for c in CMD:
                for suffix in ('_first_spl','_32_spl'):del r[p+'_'+c+suffix]
    table(HERE/'late.csv',data)
    dump(HERE/'late.json',result)
