"""Audit action-only changes without using any score in the update. Only unmask once controls finish."""
from collections import Counter,defaultdict
import argparse
import json
import math
from statistics import mean
import sys
from learn_scenes import (HERE,ROOT,OUT,groups,path,checkpoint,signals,read,hash_json,digest,threshold,
                           update,empty,rows,N,K)
sys.path.insert(0,str(HERE.parent))
from paired import describe,compact,table,dump
from core.evo_turnback.controller import feedback
from core.evo_turnback.arc import stop_turn,experience
from core.evo_handoff.stream import sample_before


def sign_p(groups):
    """Exact two-sided randomization over scene totals, no exponential loop over 61 scenes."""
    vals=[a for a in groups if a]
    dist=Counter({0:1})
    for a in vals:
        new=Counter()
        for v,n in dist.items():
            new[v+a]+=n
            new[v-a]+=n
        dist=new
    return sum(n for v,n in dist.items() if abs(v)>=abs(sum(vals)))/(2**len(vals))


def certify(strict=True):
    log=[]
    bank=empty()
    assert bank==read(checkpoint(0))
    for k,ids in enumerate(groups()):
        if not checkpoint(k+1).exists():
            assert not strict,'Training is incomplete'
            break
        records=signals(k,ids)
        new=update(bank,records)
        u=read(OUT/f'update{k+1}.json')
        assert u['before']==hash_json(bank) and u['after']==hash_json(new)
        assert new==read(checkpoint(k+1))
        assert (u['previous'],u['chosen'])==(threshold(bank),threshold(new))
        assert u['log']==hash_json(records) and u['events']==Counter(v for _,v in records)
        log.append(dict(generation=k+1,decision=u['chosen'],n=N,examples=len(records),
                        **{z:u['events'].get(z,0) for z in ('revisit','away','unknown')},utc=u['utc'],
                        digest=digest(checkpoint(k+1))))
        bank=new
    if strict:assert len(log)==K and bank==update(empty(),[q for k,ids in enumerate(groups()) for q in signals(k,ids)])
    return log


def paired_row(meta):
    k=int(meta['block'])
    e=meta['eid']
    folder=path(k,e)
    s=read(folder/'scored.json')
    bank=read(checkpoint(k))
    assert (s['eid'],s['block'],s['seed'],s['angle'],s['policy'])==(e,k,100,threshold(bank),hash_json(bank))
    assert list(s['outcomes'])==['live'] and not s['aliases']
    y=s['outcomes']['live']
    assert (e,meta['scene'])==(y['episode_id'],y['scene'])
    assert y['actions'].startswith(s['prefix_actions']) and y['steps']==len(y['actions'])<=500
    assert s['alarm']==(folder/'commit.json').is_file()
    assert read(folder/'actions_only.json')==feedback(s)
    for i,v in enumerate(s['checks']):
        assert v['risk']==sum(q['score'] for q in s['checks'][max(i-2,0):i+1])/min(i+1,3)
        assert (v['risk']>2.54)==v['alarm']==(s['alarm'] and i==len(s['checks'])-1)
        assert max(v['frames'])==v['t']<=s['t']
    if s['alarm']:
        c=read(folder/'commit.json')
        assert all(c[z]==s[z] for z in ('t','b','prefix','plan','policy'))
        assert c['whole']==s['rewind'] and s['t']+y['moves']==y['handback']
        ctrl=read(folder/'control/scored.json')
        assert (ctrl['eid'],ctrl['seed'],ctrl['block'])==(e,100,k)
        assert ctrl['seal']==digest(checkpoint(K)) and ctrl['started']>=read(OUT/f'update{K}.json')['utc']
        a=ctrl['original']
        yes=(a['actions'][:s['t']]==s['prefix_actions'] and a['prefix']==s['prefix'] and a['pending']==s['pending'])
        assert a['matched']==yes and a['episode_id']==e and a['scene']==meta['scene']
    else:
        a=y
        yes=True
    row=dict(meta,seed=100,theta=s['angle'],matched=int(yes),t=s['t'],b=s['b'],h=y['handback'],
        alarm=int(s['alarm']),takeovers=int(s['alarm']),moves=y['moves'],physical=int(y['moves']>0),
        plan=s['plan'],full=s['rewind'],changed=int(y['moves']>0 and s['plan']!=s['rewind']),
        saved=len(s['rewind'])-y['moves'],handback_seconds=s['decision_seconds']+y['elapsed'] if s['alarm'] else None,
        checks=len(s['checks']),monitor_seconds=s['monitor_seconds'],train_seconds=s['experiment_seconds'],
        control_seconds=a['elapsed'] if s['alarm'] else 0,reference_after_alarm=a.get('from_alarm'),steps=y['steps'],
        native=a['success'],native_spl=a['spl'],live=y['success'],live_spl=y['spl'],
        sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None,
        control_reuse=int(not s['alarm']),rerun_match=int(s['alarm'] and yes),rerun_unmatched=int(s['alarm'] and not yes),
        attempted_archives=len(list(folder.glob('events-*.tar.gz'))),retries=len(list(folder.glob('failure-*.json'))),control_retries=len(list((folder/'control').glob('failure-*.json'))))
    if y['moves']:
        assert stop_turn(s['rewind'],s['angle'])==y['actions'][s['t']:y['handback']]==s['plan']
        assert sample_before(s['b'])==y['slots']
        phi,event=experience(**feedback(s))
        row.update(phi=phi,event=event)
    return row


def summary(data):
    if not data:return dict(n=0)
    groups=defaultdict(int)
    d=[r['live']-r['native'] for r in data]
    for r,v in zip(data,d):groups[r['scene']]+=v
    info=dict(n=len(data),native=describe(data,'native'),live=describe(data,'live'),win=d.count(1),loss=d.count(-1),
        p_episode=sign_p(d),p_scene=sign_p(list(groups.values())),scenes=len(groups),delta_sr=mean(d),
        delta_spl=mean(r['live_spl']-r['native_spl'] for r in data),events=Counter(r['event'] for r in data if r['physical']))
    info.update({k:sum(r[k] for r in data) for k in ('matched','takeovers','physical','moves','changed','saved','checks',
                                'train_seconds','monitor_seconds','control_seconds','control_reuse','rerun_match','rerun_unmatched','attempted_archives','retries','control_retries')})
    return info


def main():
    opt=argparse.ArgumentParser()
    opt.add_argument('--actions',action='store_true')
    args=opt.parse_args()
    log=certify(not args.actions)
    for v in log:print(v)
    if args.actions:return
    meta=rows()
    assert all(not (path(int(r['block']),r['eid'])/'commit.json').exists()
        or (path(int(r['block']),r['eid'])/'control/scored.json').exists() for r in meta),'Await independent controls'
    data=[paired_row(v) for v in meta]
    info={'updates':log}
    for name in [f'round{k}' for k in range(K)]+['all','matched']:
        group=[d for d in data if name=='all' or (name=='matched' and d['matched']) or name=='round'+d['block']]
        v=info[name]=summary(group)
        if v['n']:print(name,compact(v['native']),compact(v['live']),v['win'],v['loss'],v['takeovers'],v['physical'])
    for key in ('control_reuse','rerun_match','rerun_unmatched'):
        info[key]=summary([r for r in data if r[key]])
    table(HERE/'learning.csv',log)
    table(HERE/'paired.csv',data)
    dump(HERE/'summary.json',info)


if __name__=='__main__':main()
