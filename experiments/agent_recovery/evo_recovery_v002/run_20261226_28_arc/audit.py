"""Independent verification of closed blocks. Reconstruct each update without a task label."""
from collections import Counter
import csv
import sys
import math
import argparse
from statistics import mean
from online import (HERE,ROOT,OUT,read,groups,checkpoint,path,experience,experiences,threshold,
                    update,empty,hash_json,feedback,stop_turn,ADAPTER)
sys.path[:0]=[str(HERE.parent),str(HERE.parent/'run_20261226_05_transfer')]
from paired import describe,compact,compare,project,table,dump
from partition import task_list
from geometry import Walker

EARLY=OUT.parent/'run_20261226_04_crossed'
OTHER=OUT.parent/'run_20261226_05_transfer'


def comparison(row,s):
    e=s['eid']
    if row['origin']=='04':
        p=EARLY/f'episodes/episode-{e}/native.json'
        v=source=read(p)
    else:
        p=OTHER/f'holdout/episode-{e}/scored.json'
        source=read(p)
        v=source['outcomes']['A']
    assert source['seed']==s['seed']==100 and source['instruction']==s['instruction']
    assert (v['episode_id'],v['scene'])==(e,row['scene'])
    ok=int(v['actions'].startswith(s['prefix_actions']))
    if not s['alarm'] and ok:
        q=s['outcomes']['live']
        assert v['actions']==q['actions'] and v['success']==q['success'] and abs(v['spl']-q['spl'])<1e-6
    return dict(native=v['success'],native_spl=v['spl'],matched=ok,native_source=str(p.relative_to(ROOT)))


def row(meta,k,s,folder,policy):
    v=s['outcomes']['live']
    e=meta['eid']
    assert (k,e,s['policy'],s['angle'])==(s['block'],s['eid'],hash_json(policy),threshold(policy))
    assert len(s['outcomes'])==1 and v['episode_id']==e and v['scene']==meta['scene']
    assert s['alarm']==(folder/'commit.json').is_file()
    assert v['actions'][:s['t']]==s['prefix_actions']
    assert read(folder/'actions_only.json')==feedback(s)
    if s['alarm']:
        assert s['checks'][-1]['t']==s['t']
        decision=read(folder/'commit.json')
        assert decision['plan']==s['plan'] and decision['policy']==s['policy'] and decision['prefix']==s['prefix']
        assert decision['whole']==s['rewind'] and v['moves']+s['t']==v['handback']
    for i,d in enumerate(s['checks']):
        risk=mean(y['score'] for y in s['checks'][max(i-2,0):i+1])
        assert abs(risk-d['risk'])<1e-6
        assert (risk>2.54)==d['alarm']==(s['alarm'] and i==len(s['checks'])-1)
        assert max(d['frames'])==d['t']<=s['t']
    record=dict(meta,**comparison(meta,s),seed=100,theta=s['angle'],t=s['t'],b=s['b'],h=v['handback'],
        alarm=int(s['alarm']),takeovers=int(s['alarm']),moves=v['moves'],physical=int(bool(v['moves'])),
        whole=s['rewind'],plan=s['plan'],changed=int(bool(v['moves']) and s['plan']!=s['rewind']),
        saved=len(s['rewind'])-v['moves'],monitor=len(s['checks']),monitor_seconds=s['monitor_seconds'],
        elapsed=(s['decision_seconds']+v['elapsed']) if s['alarm'] else None,episode_seconds=s['experiment_seconds'],
        steps=v['steps'],live=v['success'],live_spl=v['spl'],sol_full=None,sol_full_spl=None,sol_full_moves=None,
        sol_full_seconds=None,retries=len(list(folder.glob('failure-*.json'))))
    if v['moves']:
        assert v['moves']==len(s['plan']) and s['plan']==stop_turn(s['rewind'],s['angle'])
        assert v['actions'][s['t']:v['handback']]==s['plan'] and max(v['slots'])<s['b']
        angle,event=experience(**feedback(s))
        record.update(angle=angle,event=event)
    return record


def geometry(w,task,s):
    v=s['outcomes']['live']
    p=w.replay(task,v['actions'],v)
    if not s['alarm']:return {}
    t=s['t']
    h=v['handback']
    road=task['reference_path']
    d,u=project(p[t],road)
    dh,sh=project(p[h],road)
    goal=w.geodesic(p[h])
    hit=any(math.dist(x,p[t])<=1 for x in p[h+1:h+33])
    outside=any(math.dist(x,p[t])<=1 and project(x,road)[0]>1 for x in p[h+1:h+33])
    local=any(z<=1 and y-sh>=1 for z,y in (project(x,road) for x in p[h+1:h+17]))
    moving=bool(v['moves'])
    return dict(dt=d,dh=dh,goal_h=goal,arc_gain=sh-u,eligible=int(moving and d>1 and dh<=1 and goal>=3),
        returned=int(moving and d>1 and dh<=1),near=int(hit) if moving else None,
        outside=int(outside) if moving else None,progress=int(local or (v['success'] and v['steps']-h<=16)))


def summary(rows):
    info=dict(n=len(rows))
    if not rows:return info
    info.update(pair=compare(rows,'native','live',ci=True),matched=compare([r for r in rows if r['matched']],'native','live'),
        by_feedback=Counter(r['event'] for r in rows if r['physical']))
    info['counts']={k:sum(r[k] for r in rows) for k in ('takeovers','moves','physical','changed','saved','monitor',
                     'monitor_seconds','episode_seconds','retries')}
    if any('dt' in r for r in rows):
        phys=[r for r in rows if r['physical']]
        eligible=[r for r in phys if r['eligible']]
        info['geometry']=dict(off=sum(r.get('dt',0)>1 for r in rows),returned=sum(r['returned'] for r in phys),
             nonterminal=compare(eligible,'native','live'),progress=sum(r['progress'] for r in eligible),
             near=sum(r['near'] for r in phys),outside=sum(r['outside'] for r in phys))
    return info


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--geometry',action='store_true')
    args=p.parse_args()
    with (HERE/'partition.csv').open() as f:meta={r['eid']:r for r in csv.DictReader(f)}
    if args.geometry:db=task_list()[0]; w=Walker(ROOT)
    policy=empty()
    data=[]
    info={}
    for k,ids in enumerate(groups()):
        if not checkpoint(k+1).is_file():break
        assert policy==read(checkpoint(k))
        rows=[]
        for e in ids:
            folder=path(k,e)
            s=read(folder/'scored.json')
            r=row(meta[e],k,s,folder,policy)
            if args.geometry:r.update(geometry(w,db[e],s))
            rows.append(r)
        data+=rows
        policy=update(policy,experiences(k,ids))
        assert policy==read(checkpoint(k+1))
        rep=read(OUT/f'update{k+1}.json')
        assert rep['after']==hash_json(policy) and rep['chosen']==threshold(policy)
        info[f'round{k}']=summary(rows)
        print(k,rows[0]['theta'],'->',threshold(policy),compact(describe(rows,'native')),compact(describe(rows,'live')),
              rep['events'],sum(r['changed'] for r in rows))
    if data:
        info['all']=summary(data)
        print('all',compact(describe(data,'native')),compact(describe(data,'live')),info['all']['counts'])
        dest=HERE if len(data)==183 and args.geometry else OUT
        table(dest/'paired.csv',data)
        dump(dest/'audit.json',info)


if __name__=='__main__':main()
