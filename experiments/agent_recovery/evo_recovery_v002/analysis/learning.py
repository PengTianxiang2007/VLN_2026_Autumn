"""Descriptive audits of fixed logged histories. No branch or generation is selected here."""
import argparse
from collections import Counter
import csv
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUTPUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(BASE)]
from paired import read,dump,table,describe,compact
from connectivity import connected
from core.evo_turnback import arc,choice
from core.evo_reconsider import policy as reconsider


def exp(n):
    p,=BASE.glob('run_*_'+str(n)+'_*')
    return p


spec=spec_from_file_location('stop',exp(51)/'policy.py')
stop=module_from_spec(spec)
spec.loader.exec_module(stop)


def csv_rows(source):
    with source.open() as f:return list(csv.DictReader(f))


def event(n,r):
    if n==35:
        if r['physical']!='1' or r['event']=='unknown':return None
        return (float(r['phi']),r['event'])
    if n==42:
        return (r['sector'],r['arm'],int(r['chosen']))
    if n in (44,51):
        if r['feasible' if n==44 else 'disagree']!='1':return None
        return dict(context=r['context'],choice=r['choice'],success=int(r['live']))
    raise ValueError(n)


def learn(n,events):
    if n==35:
        state=arc.update(arc.empty(),events)
        return state,dict(threshold=arc.threshold(state))
    if n==42:
        state=choice.empty()
        choice.update(state,events)
        return state,{k:choice.prefer(v) for k,v in state.items()}
    if n==44:
        state=reconsider.update(reconsider.empty(),events)
        return state,{k:reconsider.greedy(v) for k,v in state.items()}
    if n==51:
        state=stop.update(stop.empty(),events)
        return state,stop.decisions(state)
    raise ValueError(n)


def state(n,k):
    d=OUTPUT/exp(n).name
    return read((d/'train' if n==51 else d)/f'G{k}.json')


def stability(n):
    p=exp(n)
    assert (p/('train_summary.json' if n==51 else 'summary.json')).is_file()
    data=csv_rows(p/('train_results.csv' if n==51 else 'paired.csv'))
    block='stage' if n==42 else 'block'
    assert len({x['eid'] for x in data})==len(data) and all(q['seed']=='100' for q in data)
    all_obs=[]
    info=[]
    for k in range(5):
        batch=[] if not k else [q for q in data if int(q[block])==k-1]
        reveal=[(r['scene'],event(n,r)) for r in batch]
        all_obs.extend((s,q) for s,q in reveal if q is not None)
        bank,decision=learn(n,[q for _,q in all_obs])
        assert bank==state(n,k)
        s=dict(generation=k,block_n=len(batch),observed=sum(q is not None for _,q in reveal),
               seen=len(all_obs),buildings=len(set(s for s,_ in all_obs)),bank=bank,decision=decision)
        if n==35:
            s['best_score']=max([0]+bank)
            s['maximizers']=[d for d,v in zip(arc.GRID,[0]+bank) if v==s['best_score']]
        info.append(s)
        print(n,k,s['observed'],s['seen'],s['decision'])
    omitted=[]
    for scene in sorted(set(s for s,_ in all_obs)):
        rest=[q for s,q in all_obs if s!=scene]
        _,new=learn(n,rest)
        omitted.append(dict(removed=scene,n=len(all_obs)-len(rest),diff=int(new!=decision),**new))
    result=dict(n=len(data),trace=info,initial=info[0]['decision'],frozen=decision,
                deletion=dict(total=len(omitted),changed=sum(q['diff'] for q in omitted),
                        outcomes=Counter(' / '.join(str(q[k]) for k in decision) for q in omitted)))
    print('Leave one contributing building out',result['deletion'])
    if omitted:table(HERE/f'omit{n}.csv',omitted)
    dump(HERE/f'learning{n}.json',result)


def curve(n):
    assert n in (43,52)
    p=exp(n)
    source=read(p/'summary.json')
    rr=[]
    stats={}
    for sample in (['combined'] if n==43 else ['r2r','rxr']):
        if n==52 and source[sample]['n']==0:continue
        block=csv_rows(p/('choices.csv' if n==43 else sample+'_choices.csv'))
        assert 2*len(set((r['eid'],r['seed']) for r in block))==len(block)
        assert len(set((r['eid'],r['seed'],r['state']) for r in block))==len(block)
        stats[sample]=[]
        for k in range(5):
            bank=state(42,k)
            d={c:choice.prefer(z) for c,z in bank.items()}
            selected=[]
            for r in block:
                key=d[r['sector']]
                if k==4:assert key==r['chosen_arm']
                a=dict(group=sample,generation=k,**{t:r[t] for t in ('eid','seed','scene','sector','state')},
                    arm=key,manual=int(key==r['fixed_rule_arm']),history=int(key=='history'),
                    y=int(r[key]),y_spl=float(r[key+'_spl']),baseline=int(r['native']),baseline_spl=float(r['native_spl']))
                selected.append(a)
            rr.extend(selected)
            rows=dict(generation=k,rule=d,history=sum(q['history'] for q in selected),
                      manual=sum(q['manual'] for q in selected),tasks=len(block)//2,
                      aligned=describe([q for q in selected if q['state']=='aligned'],'y'),
                      side=describe([q for q in selected if q['state']=='side'],'y'),pooled=describe(selected,'y'),
                      native=describe([q for q in selected if q['state']=='aligned'],'baseline'))
            stats[sample].append(rows)
            print(sample,k,compact(rows['native']),compact(rows['pooled']),rows['history'])
    if rr:table(HERE/f'curve{n}.csv',rr)
    dump(HERE/f'curve{n}.json',stats)


def classification(pairs):
    c=Counter((int(yhat),int(y)) for yhat,y in pairs)
    a,b,f,d=(c[z] for z in ((1,1),(0,0),(1,0),(0,1)))
    n=sum(c.values())
    return dict(n=n,tp=a,tn=b,fp=f,fn=d,accuracy=(a+b)/n if n else None,improvement=a-f,
            positives=a+d,recalled=a/(a+d) if a+d else None,precision=a/(a+f) if a+f else None)


def assess(r,key,theta):
    v=lambda k:r[key+'_'+k]
    phi=arc.bearing(v('plan'))
    if phi is not None:assert abs(phi-float(v('angle')))<1e-7
    pred=int(phi+arc.EPS<theta) if phi is not None else None
    assert v('event') in ('unknown','revisit','away')
    observed=None if v('event')=='unknown' else int(v('event')=='revisit')
    assert observed is None or pred is not None
    inside=int(v('starts_far'))
    actual=int(v('near')) if inside else None
    return dict(eid=r['eid'],seed=r['seed'],scene=r['scene'],block=r['block'],arm=key,eligible=r['eligible'],
        theta=theta,angle=phi,pred=pred,observed=observed,entered=actual,starts_far=inside,
        native=int(r['native']),native_spl=float(r['native_spl']),y=int(r[key]),y_spl=float(v('spl')))


def proxy():
    p=exp(36)
    assert (p/'summary.json').exists()
    data=csv_rows(p/'paired.csv')
    for r in data:
        if not connected(r):r['eligible']='0'
    theta=arc.threshold(state(35,4))
    details=[]
    result={}
    for stage in ('open','r2r','rxr'):
        rs=[r for r in data if r['block']==stage]
        assert len(rs)==100 and all(int(r['theta'])==theta for r in rs)
        phys=[r for r in rs if r['physical']=='1']
        info=result[stage]=dict(physical=len(phys))
        for key in ('initial','live','ninety','arrival'):
            x=[assess(r,key,theta) for r in phys]
            details.extend(x)
            out=info[key]=dict(n=len(x),no_estimate=sum(q['pred'] is None for q in x),
                   observed_unknown=sum(q['observed'] is None for q in x),native=describe(x,'native'),score=describe(x,'y'))
            for target in ('observed','entered'):
                out[target]=classification((q['pred'],q[target]) for q in x if q['pred'] is not None and q[target] is not None)
            out['observation_quality']=classification((q['observed'],q['entered']) for q in x if q['observed'] is not None and q['entered'] is not None)
        for subset in ('all','continued'):
            entry=[r for r in phys if (subset=='all' or r['eligible']=='1') and r['initial_starts_far']==r['live_starts_far']=='1']
            before=sum(int(r['initial_near']) for r in entry)
            after=sum(int(r['live_near']) for r in entry)
            tab=Counter()
            for r in entry:
                label={-1:'added_visit',0:'same',1:'removed_visit'}[int(r['initial_near'])-int(r['live_near'])]
                outcome={-1:'harm',0:'tie',1:'rescue'}[int(r['live'])-int(r['initial'])]
                tab[label+'/'+outcome]+=1
            info[subset]=dict(n=len(entry),initial=before,live=after,cases=tab)
        print(stage,len(phys),info['all'])
    if details:table(HERE/'proxy36.csv',details)
    dump(HERE/'proxy36.json',result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['proxy','curve','stability'])
    parser.add_argument('number',type=int)
    a=parser.parse_args()
    if a.mode=='stability':
        assert a.number in (35,42,44,51)
        stability(a.number)
    elif a.mode=='curve':curve(a.number)
    else:
        assert a.number==36
        proxy()
