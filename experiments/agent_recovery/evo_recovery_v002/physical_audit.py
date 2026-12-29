"""Offline reconstruction of real turns, recovery and handback. Not a policy dependency."""
from collections import Counter
from statistics import mean
import json
import math
import tarfile

from geometry import Walker
from paired import project,describe,compare,table,dump


def one(folder,s,task,walker):
    assert s['instruction']==task['instruction']['instruction_text']
    with tarfile.open(folder/s['archive'],'r:') as arc:
        memory=json.load(arc.extractfile('memory.json'))
    road=task['reference_path']
    base=s['outcomes']['A']
    native=walker.replay(task,base['actions'],base)
    assert base['actions'].startswith(s['prefix_actions'])
    proj=[project(p,road) for p in native]
    departure=next((i for i,(d,_) in enumerate(proj) if d>1.),None)
    winner=s['choice']
    chosen=s['outcomes'][winner]
    reviews=memory['spatiotemporal'] if 'spatiotemporal' in memory else memory['temporal']
    alarms=[r['end'] for r in reviews if r['alarm']]
    assert len(alarms)==s['alerts']
    row=dict(eid=s['eid'],seed=s['seed'],scene=base['scene'],block=s['block'],
             native=base['success'],native_spl=base['spl'],online=chosen['success'],online_spl=chosen['spl'],
             native_departure=departure,peak_native=max(v[0] for v in proj),
             alarm_after_departure=int(departure is not None and any(f>=departure for f in alarms)),
             alarms=len(alarms),first_alarm=alarms[0] if alarms else None,
             first_alarm_d=proj[alarms[0]][0] if alarms else None,choice=winner,
             context=s['context'],intervention=int(winner!='A'),confirmed=int(s['context'] is not None))
    if not s['context']:return row,[]
    event=s['first']
    t=event['frame']
    anchor=event['anchor']
    assert 0<=anchor<=t==s['steps']==len(s['prefix_actions'])
    dt,st=proj[t]
    gt=walker.geodesic(native[t])
    row.update(t=t,anchor=anchor,dt=dt,st=st,goal_t=gt,anchor_d=proj[anchor][0],anchor_s=proj[anchor][1],
               steer=event['direction'],back=len(event['back']),pending=s['pending'][0],
               next=event['next'],event=event['event'],before_off=int(departure is None or t<departure))
    branches=[]
    for arm,o in s['outcomes'].items():
        xyz=native if arm=='A' else walker.replay(task,o['actions'],o)
        h=o['handback']
        assert h==t+o['moves'] and o['actions'].startswith(s['prefix_actions']) and h<len(xyz)-1
        dh,sh=project(xyz[h],road)
        gh=walker.geodesic(xyz[h])
        window=[project(p,road) for p in xyz[h+1:h+17]]
        stop=int(len(o['actions'])-h<=16 and o['success'])
        advance=int(any(d<=1. and u-sh>=1. for d,u in window))
        active=arm==winner
        reached=dt>1. and dh<=1.
        point=dict(eid=s['eid'],seed=s['seed'],scene=base['scene'],block=s['block'],
                   context=s['context'],t=t,arm=arm,chosen=int(active),dt=dt,st=st,goal_t=gt,
                   h=h,dh=dh,sh=sh,goal_h=gh,anchor=anchor,back=len(event['back']),
                   anchor_error=math.dist(native[anchor],xyz[t+len(event['back'])]) if o['moves'] else None,
                   moves=o['moves'],returned=int(reached),goal_reached=int(gh<3.),closer=int(dh<dt-1e-4),
                   advance16=advance,stop16=stop,progress16=int(stop or advance),gain16=window[-1][1]-sh,
                   local=o['local'],success=o['success'],spl=o['spl'],command=o['command'])
        branches.append(point)
        if active:
            row.update({name:point[name] for name in ('h','dh','sh','goal_h','moves','anchor_error','returned',
                'goal_reached','closer','advance16','stop16','progress16','gain16','local')})
    return row,branches


def surface(rows):
    moves=[r for r in rows if r['moves']]
    off=[r for r in moves if r['dt']>1.]
    backs=[r for r in moves if r['back']]
    returned=[r for r in off if r['returned']]
    moving=[r for r in returned if not r['goal_reached']]
    passed=[r for r in rows if r['local']=='expert']
    return dict(n=len(rows),motion=len(moves),started_off=len(off),closer=sum(r['closer'] for r in moves),
                returned=len(returned),returned_nonterminal=len(moving),resumed=sum(r['progress16'] for r in moving),
                already_in_zone=sum(r['goal_reached'] for r in rows),backs=len(backs),
                anchor_within_half=sum(r['anchor_error']<=.5 for r in backs),
                mean_anchor_error=mean(r['anchor_error'] for r in backs) if backs else None,
                expert_pass=len(passed),pass_success=sum(r['success'] for r in passed),
                pass_progress=sum(r['progress16'] for r in passed),progress=sum(r['progress16'] for r in rows),
                success=sum(r['success'] for r in rows),returned_success=sum(r['success'] for r in returned))


def stats(rows,points):
    if not rows:return dict(n=0)
    alerts=[r for r in rows if r['alarms']]
    off=[r for r in rows if r['native_departure'] is not None]
    accepted=[r for r in rows if r['confirmed']]
    taken=[r for r in rows if r['intervention']]
    deployed=[r for r in points if r['chosen'] and r['arm']!='A']
    assert len(taken)==len(deployed)
    return dict(n=len(rows),primary=compare(rows,'native','online'),native_departures=len(off),
                departures_then_alarm=sum(r['alarm_after_departure'] for r in off),ever_alert=len(alerts),
                first_alarm_off=sum(r['first_alarm_d']>1. for r in alerts),confirmed=len(accepted),
                accepted_off=sum(r['dt']>1 for r in accepted),
                accepted_stop=sum(r['pending']=='stop' for r in accepted),
                accepted_near_goal=sum(r['goal_t']<3 for r in accepted),
                deployed=surface(deployed),by_branch={a:surface([r for r in points if r['arm']==a])
                                             for a in sorted(set(r['arm'] for r in points))},
                conditional={name:compare(q,'native','online') for name,q in [
                    ('alerted',alerts),('taken',taken),('not_taken',[r for r in rows if not r['intervention']]),
                    ('stop',[r for r in taken if r['pending']=='stop']),('route',[r for r in taken if r['pending']!='stop']),
                    ('physical',[r for r in taken if r['moves']]),('started_off',[r for r in taken if r['dt']>1]),
                    ('returned',[r for r in taken if r['returned']])]})


def audit(data,tasks,root,dest,groups):
    walker=Walker(root)
    rows,points=[],[]
    for folder,s in data:
        row,branches=one(folder,s,tasks[s['eid']],walker)
        rows.append(row)
        points.extend(branches)
    info={}
    for name,labels in groups.items():
        v=stats([r for r in rows if r['block'] in labels],[r for r in points if r['block'] in labels])
        info[name]=v
        if v['n']:print(name,v['n'],v['deployed'])
    if rows:
        table(dest/'geometry.csv',rows)
        if points:table(dest/'branches.csv',points)
        dump(dest/'geometry.json',info)
