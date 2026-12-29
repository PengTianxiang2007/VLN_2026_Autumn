"""Disaggregate the observed crossover and compare two cutoffs at one return."""
from collections import Counter
import csv
import importlib.util
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
Y=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(BASE)]
from paired import read,dump,table,compare,describe
from core.evo_handoff.stream import sample_before


def exp(n):
    p,=BASE.glob(f'run_*_{n}_*')
    return p


cross=importlib.util.spec_from_file_location('within',exp('04')/'report.py')
stats=importlib.util.module_from_spec(cross)
cross.loader.exec_module(stats)
ARMS={'C':'original','H':'prefix','R':'repeat'}
STATES={'t':'off','u':'heading','h':'restored'}


def data(n,file='paired.csv'):
    with (exp(n)/file).open() as f:return list(csv.DictReader(f))


def holm(pairs,metric):
    last=0.
    for j,(p,k) in enumerate(sorted((v[metric],k) for k,v in pairs.items())):
        last=max(last,min(1.,p*(len(pairs)-j)))
        pairs[k][metric+'_holm']=last


def row(m,n):
    a=dict(scene=m['scene'],eid=m['eid'],seed=int(m['seed']),n=n)
    for key,state in STATES.items():
        for q,name in ARMS.items():
            a[key+q]=int(m[state+'_'+name])
            a[key+q+'_spl']=float(m[state+'_'+name+'_spl'])
        for x,y in ('HC','RC','HR'):
            for suffix in ('','_spl'):
                a[key+x+y+suffix]=a[key+x+suffix]-a[key+y+suffix]
        assert a[key+'HC']==a[key+'RC']+a[key+'HR']
    return a


def decompose(n):
    r=[row(m,n) for m in data(n) if float(m['goal_dist' if n=='10b' else 'goal'])>=3]
    assert len(r)==len({x['eid'] for x in r})==(41 if n=='10b' else 63)
    results={}
    for state in 'uh':
        for contrast in ['HC','RC','HR']:
            name=state+'_'+contrast
            result=stats.crossover(r,state+contrast,'t'+contrast)
            effects=[v[state+contrast]-v['t'+contrast] for v in r]
            result.update(balance=dict(Counter(effects)),net=sum(effects))
            results[name]=result
        for field in ('delta_sr','delta_spl','net'):
            assert math.isclose(results[state+'_HC'][field],
                results[state+'_RC'][field]+results[state+'_HR'][field],abs_tol=1e-9)
    for metrics in (('HC',),('RC','HR')):
        sub={k:v for k,v in results.items() if k.split('_')[1] in metrics}
        for key in ('p_scene','p_episode'):holm(sub,key)
    cells={s+a:describe(r,s+a) for s in STATES for a in ARMS}
    if n==37:
        official=read(exp(37)/'summary.json')['moving']
        for s in 'uh':
            for metric in ('p_scene','p_episode'):
                assert official['holm'][metric][STATES[s]]==results[s+'_HC'][metric+'_holm']
    print(n,[(k,v['net'],round(v['p_scene_holm'],4)) for k,v in results.items()])
    return dict(cells=cells,effects=results),r


def compare_window():
    assert read(exp(37)/'independent_cold.json')
    cmd={s['eid']:s for s in read(Y/exp(26).name/'eval/prefixes.json')}
    scores={m['eid']:m for m in data(26,'evaluation.csv')}
    rows=[]
    for m in data(37):
        e=m['eid']
        info=cmd[e]
        folder=Y/exp(26).name/'eval/eval'/('episode-'+e)
        prior=read(folder/'scored.json')
        pre=read(folder/'commit.json')
        name=prior['aliases'].get('warm_full','warm_full')
        a=read(folder/(name+'.json'))
        assert a==prior['trials'][name]
        if name!='warm_full':assert name=='warm_cut' and pre['readout']['suffix']==info['original']
        b=read(Y/exp(37).name/'episodes'/('episode-'+e)/'restored_prefix.json')
        assert a['scene']==b['scene']==m['scene'] and a['episode_id']==b['episode_id']==e
        assert {k:pre['point'][k] for k in b['point']}==b['point']
        assert b['command']==info['original']
        t,h=int(m['t']),int(m['h'])
        assert h==b['h']==a['handback'] and t==info['t']
        assert a['frames']==sample_before(h)+[h] and b['slots']==sample_before(t)
        assert a['actions'][:h]==''.join('SFLR'[i] for i in b['prelude'])
        assert scores[e]['seed']==m['seed']=='100' and scores[e]['native']==m['native']
        assert float(scores[e]['native_spl'])==float(m['native_spl'])
        assert int(scores[e]['warm_full'])==a['success'] and int(m['restored_prefix'])==b['success']
        assert float(scores[e]['warm_full_spl'])==a['spl'] and float(m['restored_prefix_spl'])==b['spl']
        rows.append(dict(scene=m['scene'],eid=e,seed=100,t=t,h=h,near=int(float(m['goal'])<3),
                  earlier=b['success'],earlier_spl=b['spl'],later=a['success'],later_spl=a['spl'],
                  current=int(m['restored_original']),current_spl=float(m['restored_original_spl']),
                  repeat=int(m['restored_repeat']),repeat_spl=float(m['restored_repeat_spl']),
                  changed_block=int(a['initial']!=b['initial']),after_t=sum(i>=t for i in a['frames'][:-1]),
                  distinct_t=len(set(b['slots'])),distinct_h=len(set(a['frames'][:-1]))))
    assert len(rows)==106
    info={}
    for name,near in [('near',1),('moving',0)]:
        g=[a for a in rows if a['near']==near]
        u=compare(g,'later','earlier',ci=True)
        u.update(n_changed=sum(v['changed_block'] for v in g),n_late=sum(v['after_t']>0 for v in g))
        info[name]=u
        print(name,u['win'],u['loss'],u['p_scene'],u['n_changed'])
    table(HERE/'cutoff_comparison.csv',rows)
    return info


if __name__=='__main__':
    report={}
    tasks=[]
    for n in ('10b',37):
        info,items=decompose(n)
        report[str(n)]=info
        tasks.extend(items)
    report['windows']=compare_window()
    table(HERE/'components.csv',tasks)
    dump(HERE/'components.json',report)
