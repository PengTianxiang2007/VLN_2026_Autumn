"""Check intervention support independently of final outcomes, then account for actual compute."""
from collections import Counter
import csv
import sys
from statistics import mean

import explore as x
from explore import (HERE,OUT,ROOT,train,digest,read,threshold,EPS,hash_json,stop_turn,state,target)
from core.evo_turnback.arc import GRID,bearing,experience
from core.evo_turnback.controller import feedback
from paired import table,dump,describe,compact
from report_train import sign_p

def sources(base):
    snap=read(base/'launch.json')
    for name,sha in snap['snapshot'].items():
        assert digest(ROOT/name)==sha==digest(base/'source'/name),name
    return snap['protocol']


def support():
    d=read(OUT/'design.json')
    assert sources(OUT)['design']==digest(OUT/'design.json') and d==x.prepare()
    records=x.roll(d,verify=True)
    stats=[]
    changes=[]
    assignments=[]
    for k,info in enumerate(records):
        before=[0]+read(state(k))
        after=[0]+read(state(k+1))
        plan=read(OUT/f'plan{k}.json')
        actual={v['eid']:v for v in read(OUT/f'trace{k}.json')}
        kept=[]
        theta=plan['greedy']
        for e,r in plan['jobs'].items():
            a=d['alarms'][k].get(e)
            g=x.assign(a,False,before[1:])['plan']
            changed=r['plan']!=g
            assert not changed or r['explore']
            row=dict(block=k,eid=e,greedy=theta,greedy_cmd=g,changed_greedy=int(changed),
                     alarm=int(a is not None),**r)
            assignments.append(row)
            if e not in actual:
                assert r['plan'] in ('A','D')
                continue
            v=actual[e]
            ok=v['label'] in ('revisit','away')
            feasible=bearing(g)
            forced=feasible is not None and feasible+EPS<theta
            under=v['lower']
            ex=under and not v['drift'] and r['explore'] and changed and not forced
            if under and not v['drift']:assert forced or ex
            row.update(actual=v['actual'],drift='|'.join(v['drift']),alpha=v['alpha'],label=v['label'],
                lower=int(under),below60=int(v['below60']),valid=int(ok),
                mechanical=int(forced),randomized_support=int(ex),as_greedy_alpha=feasible)
            kept.append(row)
        assert info['below']==sum(v['lower'] for v in kept)
        assert info['below60']==sum(v['below60'] for v in kept)
        assert info['new']==sum(v['new'] for v in kept)
        stats.append(dict(k=k,theta=theta,new_theta=info['selected'],physical=info['physical'],
            randomized=info['random'],randomized_physical=sum(v['explore'] for v in kept),
            changed_greedy=sum(v['changed_greedy'] for v in kept),new=info['new'],drift=info['drift'],
            valid=sum(v['valid'] for v in kept),lower=info['below'],below60=info['below60'],
            randomized_support=sum(v['randomized_support'] for v in kept),
            mechanical=sum(v['mechanical'] and v['lower'] for v in kept),
            lower_revisit=sum(v['lower'] and v['label']=='revisit' for v in kept),
            lower_away=sum(v['lower'] and v['label']=='away' for v in kept),delta=info['delta']))
        for smaller in GRID[:theta//15]:
            l=[u for u in kept if u['valid'] and smaller<=u['alpha']+EPS<theta]
            step=lambda bank:bank[theta//15]-bank[smaller//15]
            diff=step(after)-step(before)
            signs=Counter(u['label'] for u in l)
            assert step(before)>0 and diff==signs['revisit']-signs['away']
            changes.append(dict(k=k,greedy=theta,candidate=smaller,n=len(l),revisit=signs['revisit'],
                away=signs['away'],change=diff,before=step(before),after=step(after),
                smaller_wins=int(step(after)<=0),chosen=int(smaller==info['selected'])))
    assert len(assignments)==1536 and len({r['eid'] for r in assignments})==1536
    for name,rs in (('support',stats),('assignment',assignments),('gaps',changes)):table(HERE/(name+'.csv'),rs)
    for row in stats:print('AUDIT',row)
    return stats,assignments


def report(items):
    y=[r['explore_live']-r['prior'] for r in items]
    scenes=Counter()
    for row,i in zip(items,y):scenes[row['scene']]+=i
    return dict(n=len(items),win=y.count(1),loss=y.count(-1),d_sr=mean(y),
           d_spl=mean(r['explore_live_spl']-r['prior_spl'] for r in items),
           p_episode=sign_p(y),p_scene=sign_p(list(scenes.values())),
           **{a:describe(items,a) for a in ('native','prior','explore_live')},
           **{a:sum(r[a] for r in items) for a in ('takeovers','moves','physical','new','new_seconds','retries','prefix_drift','archives')})


def train_report(stats,assignments):
    assert (x.fixed.TRAIN/'summary.json').is_file()
    with (x.fixed.TRAIN/'paired.csv').open() as f:src={q['eid']:q for q in csv.DictReader(f)}
    out=[]
    for v in assignments:
        e=v['eid']
        k=v['block']
        r=src[e]
        assert r['plan']==v['old'] and r['block']==str(k) and r['seed']=='100'
        new=int(v['new'])
        item=dict(eid=e,seed=100,scene=r['scene'],block=k,rank=r['rank'],theta=v['theta'],new=new,
            source='56' if new else '35',explore=int(v['explore']),greedy=v['greedy'],
            prefix_drift=int(bool(v.get('drift'))),native=int(r['native']),native_spl=float(r['native_spl']),
            prior=int(r['live']),prior_spl=float(r['live_spl']),native_prefix_match=int(r['matched']),
            prior_moves=int(r['moves']),prior_plan=r['plan'],prior_elapsed=r['handback_seconds'],
            prior_steps=r['steps'],allocated=v['plan'],new_seconds=0.,archives=0,retries=0,
            sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        if new:
            folder=target(k,e)
            s=read(folder/'scored.json')
            a=s['outcomes']['live']
            assert (s['block'],s['angle'],s['eid'],s['seed'])==(k,v['theta'],e,100)
            assert a['episode_id']==e and a['scene']==r['scene'] and len(a['actions'])==a['steps']<=500
            assert read(folder/'actions_only.json')==feedback(s)
            assert s['plan']==v['actual'] and (s['plan']==v['plan'] or item['prefix_drift'])
            assert len(s['outcomes'])==1 and not s['aliases'] and (folder/s['archive']).is_file()
            item.update(explore_live=a['success'],explore_live_spl=a['spl'],plan=s['plan'],
                t=s['t'],b=s['b'],h=a['handback'],takeovers=int(s['alarm']),physical=int(a['moves']>0),
                moves=a['moves'],elapsed=s['decision_seconds']+a['elapsed'] if s['alarm'] else None,
                steps=a['steps'],new_seconds=s['experiment_seconds'],monitor_seconds=s['monitor_seconds'],
                retries=len(list(folder.glob('failure-*.json'))),archives=len(list(folder.glob('events-*.tar.gz'))))
        else:
            item.update(explore_live=item['prior'],explore_live_spl=item['prior_spl'],
                plan=r['plan'],t=r['t'],b=r['b'],h=r['h'],takeovers=int(r['takeovers']),physical=int(r['physical']),
                moves=int(r['moves']),elapsed=r['handback_seconds'],steps=int(r['steps']),monitor_seconds=r['monitor_seconds'])
        out.append(item)
    info=dict(support=stats,all=report(out),blocks=[report([q for q in out if q['block']==k]) for k in range(4)])
    used=[q for q in out if q['new']]
    if used:info['new_only']=report(used)
    for key in ['native','prior','explore_live']:print(key,compact(info['all'][key]))
    print('new',info['all']['new'],'W/L',info['all']['win'],info['all']['loss'])
    table(HERE/'training.csv',out)
    dump(HERE/'train_summary.json',info)


if __name__=='__main__':
    assert sys.argv[1:] in (['actions'],['train'])
    stats,assignments=support()
    if sys.argv[1]=='train':train_report(stats,assignments)
