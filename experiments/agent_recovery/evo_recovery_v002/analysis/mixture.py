"""Account for the difference between an orientation interaction and a policy advantage.

An orientation-label rule knows the intervention but never the eventual outcome.
The weights below only mix two fully observed counterfactual conditions.
"""
import argparse
from collections import Counter
import csv
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE))
from paired import table,dump

VIEWS=('aligned','side')
ARMS=('original','history','repeat')

def rows(n,name='paired.csv'):
    d,=BASE.glob('run_*_'+str(n)+'_*')
    with (d/name).open() as f:return list(csv.DictReader(f))

def outcomes(name,data,decisions=None):
    assert len(data)==len({(v['eid'],v['seed']) for v in data})
    previous={}
    if decisions is not None:
        previous={(r['eid'],r['state']):r for r in decisions}
        assert len(previous)==len(decisions)==2*len(data)
    scores={}
    gap=Counter()
    details=[]
    for st in VIEWS:
        by_view=[]
        ref='history' if st=='aligned' else 'original'
        for r in data:
            y={a:int(r[st+'_'+a]) for a in ARMS}
            y['label']=y[ref]
            mark=dict(sample=name,eid=r['eid'],seed=r['seed'],state=st,label_arm=ref)
            if previous:
                q=previous[(r['eid'],st)]
                assert all(q[k]==r[k] for k in ('scene','seed','native'))
                manual='history' if float(q['angle'])<=45 else 'original'
                if 'fixed_rule_arm' in q:assert q['fixed_rule_arm']==manual
                picked=q['chosen_arm'] if 'chosen_arm' in q else q['arm']
                assert picked in ARMS[:2] and y[picked]==int(q['chosen'])
                y.update(angle=y[manual],chosen=y[picked])
                mark.update(angle_arm=manual,chosen_arm=picked,angle_deg=int(q['angle']))
                for comparison,arm_a,arm_b in [('angle_label',manual,ref),('chosen_angle',picked,manual),
                                             ('chosen_label',picked,ref)]:
                    delta=y[arm_a]-y[arm_b]
                    gap[comparison+'_switch']+=int(arm_a!=arm_b)
                    gap[comparison+'_win']+=int(delta==1)
                    gap[comparison+'_loss']+=int(delta==-1)
            arm_map={a:a for a in ARMS}
            arm_map['label']=ref
            if previous:arm_map.update(angle=manual,chosen=picked)
            values={k+'_spl':float(r[st+'_'+v+'_spl']) for k,v in arm_map.items()}
            details.append(dict(mark,**y,**values))
            by_view.append(y)
        scores[st]={a:sum(x[a] for x in by_view) for a in by_view[0]}
    n=len(data)
    both={a:sum(scores[v][a] for v in VIEWS) for a in scores['side']}
    pa,pb=(scores[v]['history']-scores[v]['original'] for v in VIEWS)
    stronger=max(both[a] for a in ARMS[:2])
    all_fixed=max(both[a] for a in ARMS)
    assert both['label']-stronger==min(pa,-pb)
    curve=[]
    for i in range(101):
        weighted={a:i*scores['aligned'][a]+(100-i)*scores['side'][a] for a in both}
        two=max(weighted[k] for k in ARMS[:2])
        three=max(weighted[k] for k in ARMS)
        assert weighted['label']-two==min(i*pa,-(100-i)*pb)
        item=dict(sample=name,n=n,aligned=i/100,
                label_over_two=(weighted['label']-two)/n,label_over_three=(weighted['label']-three)/n,
                best_two=two/n,best_three=three/n,**{k:v/n for k,v in weighted.items()})
        if previous:
            item.update(chosen_over_three=(weighted['chosen']-three)/n,angle_over_three=(weighted['angle']-three)/n)
        curve.append(item)
    if previous:
        for rule,reference in [('angle','label'),('chosen','angle'),('chosen','label')]:
            base=rule+'_'+reference
            assert both[rule]-both[reference]==gap[base+'_win']-gap[base+'_loss']
    spl={k:sum(r[k+'_spl'] for r in details)/(2*n) for k in both}
    ans=dict(n=n,views=scores,balanced_successes=both,spl=spl,changes=dict(gap),d_aligned=pa,d_side=pb,
             diff_pp=100*(pa-pb)/n,label_advantage=both['label']-stronger,
             repeat_advantage=all_fixed-stronger,label_net=both['label']-all_fixed)
    if previous:
        ans.update(chosen_net=both['chosen']-all_fixed,
                    angle_net=both['angle']-all_fixed)
    return ans,curve,details

def main(mode):
    data={}
    def add(label,*args):
        if args[0]:data[label]=outcomes(label,*args)
    if mode=='initial':
        base=rows(13)
        add('13/new',[q for q in base if q['src']=='new'],rows(25,'per_orientation.csv'))
        add('13/open',[q for q in base if q['src']=='open'])
        add('41/asena',rows(41))
    elif mode=='43':
        add('43/replica',rows(43),rows(43,'choices.csv'))
    else:
        for tag in ['r2r','rxr']:
            add('52/'+tag,rows(52,tag+'_paired.csv'),rows(52,tag+'_choices.csv'))
    for name,(r,curve,details) in data.items():
        print(name, r['balanced_successes'],'net vs all fixed',r['label_net'],r.get('chosen_net'))
    dump(HERE/('mixture_'+mode+'.json'),{k:v[0] for k,v in data.items()})
    for j,head in [(1,'mixture_weights_'),(2,'mixture_choices_')]:
        if data:table(HERE/(head+mode+'.csv'),[item for v in data.values() for item in v[j]])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['initial','43','52'])
    main(p.parse_args().stage)
