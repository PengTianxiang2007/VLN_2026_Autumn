"""Audit the online decisions after scoring, separately from primary endpoints."""
from collections import Counter
import gzip
import json
import os
import sys
from pathlib import Path
from statistics import mean
import tarfile

from report import records,native,HERE,OUT,ROOT
from core.evo_recovery.m192_memory import history as review_history
from geometry import Walker,literal_tail
from paired import table,dump,project,compare,describe,read

ORACLE=OUT.parent/'run_20261226_03_oracle'


def run_one(item,task,span,oracle,walker):
    path,s,k,memory=item
    e=s['eid']
    base=native(e)
    with tarfile.open(path.parent/s['archive'],'r:') as arc:
        bank=json.load(arc.extractfile('memory.json'))
        events=[json.loads(ln) for ln in arc.extractfile('events.jsonl')]
    assert base['instruction']==s['instruction']==task['instruction']['instruction_text']
    road=task['reference_path']
    original=walker.replay(task,base['actions'],base)
    projected=[project(p,road) for p in original]
    off=next((i for i,(d,u) in enumerate(projected) if d>1),None)
    assert oracle.get('t')==off
    prefix_matched=base['actions'].startswith(s['prefix_actions'])
    arm=s['choice']
    q=s['outcomes'][arm]
    history=review_history(bank)
    alerts=[r for r in history if r['alarm']]
    first=next((r['end'] for r in alerts),None)
    row=dict(eid=e,seed=100,scene=base['scene'],block=s['block'],native=base['success'],native_spl=base['spl'],
             online=q['success'],online_spl=q['spl'],choice=arm,context=s['context'],prefix_matched=int(prefix_matched),
             native_departure=off,first_alarm=first,alarms=len(alerts),confirmed=int(s['context'] is not None),
             alarm_after_departure=int(off is not None and any(r['end']>=off for r in alerts)),
             tentative_off=sum(r['verdict']=='off' for r in history),
             checkpoint_off=sum(projected[r['end']][0]>1 for r in history) if prefix_matched else None,
             peak_native=max(x[0] for x in projected))
    if first is not None and prefix_matched:
        row['d_alarm']=projected[first][0]
        row['goal_alarm']=walker.geodesic(original[first])
    opportunities=[]
    if s['context'] is None:return row,opportunities
    t=s['steps']
    goals=bank['progress']['goals']
    calls=[r for r in events if r.get('job')=='reentry']
    assert calls and calls[-1]['frame']==t
    completed=calls[-1]['data']['completed_hint']
    assert completed<=len(goals)
    target=span[-1]['lo']
    row.update(t=t,stop=int(s['pending'][0]=='stop'),completed_hint=completed,goals=len(goals),
               next=s['first']['next'],intent=s['first']['intent'],last_choice=calls[-1]['data']['last_choice_view'],
               fixed_test=s['first']['test'],pending=''.join(a[0].upper() for a in s['pending']))
    for label,outcome in s['outcomes'].items():
        xyz=walker.replay(task,outcome['actions'],outcome)
        h=outcome['handback']
        dt,st=project(xyz[t],road)
        dh,sh=project(xyz[h],road)
        window=[project(p,road) for p in xyz[h+1:h+17]]
        gt,gh=walker.geodesic(xyz[t]),walker.geodesic(xyz[h])
        stop16=int(len(outcome['actions'])-h<=16 and outcome['success'])
        local16=int(stop16 or any(d<=1 and u-sh>=1 for d,u in window))
        letter,duplicate=literal_tail(s['instruction'],outcome['command'],span)
        point=dict(eid=e,seed=100,scene=base['scene'],block=s['block'],context=s['context'],
                   chosen=label==arm,branch=label,t=t,h=h,moves=outcome['moves'],
                   dt=dt,st=st,dh=dh,sh=sh,goal_t=gt,goal_h=gh,
                   progress16=local16,d16=window[-1][0],gain16=window[-1][1]-sh,
                   left16=int(any(d>1 for d,u in window)),local=outcome['local'],
                   literal_tail=letter,duplicate_tail=duplicate,success=outcome['success'],spl=outcome['spl'],
                   test=s['first']['test'],judgement=outcome['judge']['cue'],command=outcome['command'])
        opportunities.append(point)
        if label==arm:
            row.update({name:point[name] for name in (
                'h','moves','dt','st','dh','sh','goal_t','goal_h','progress16','gain16','local',
                'left16','literal_tail','duplicate_tail')})
            row['fg_complete']=sum(x['s']<=st+.25 for x in span[:-1])
            row['fg_total']=len(span)
            row['near']=int(dt<=1)
            row['returned']=int(dt>1 and dh<=1)
    return row,opportunities


def stats(rows):
    if not rows:return {'n':0}
    ok=[r for r in rows if r['prefix_matched']]
    cases=[r for r in ok if r['confirmed']]
    edits=[r for r in cases if r['choice']!='A']
    moves=[r for r in cases if r['choice']=='E']
    rejected=[r for r in ok if r['alarms'] and not r['confirmed']]
    dev=[r for r in ok if r['native_departure'] is not None]
    passed=[r for r in edits if r['local']=='expert']
    return dict(n=len(rows),matched=len(ok),primary=compare(rows,'native','online'),
                native_departures=len(dev),ever_alarm=sum(r['alarms']>0 for r in ok),
                off_then_alarm=sum(r['alarm_after_departure'] for r in dev),
                first_alarm_off=sum(r.get('d_alarm',0)>1 for r in ok),
                first_alarm_in_zone=sum(r.get('goal_alarm',1e9)<3 for r in ok),
                vetoes=len(rejected),vetoes_native_success=sum(r['native'] for r in rejected),
                review_accepted=len(cases),near=sum(r['near'] for r in cases),
                edits=len(edits),kept_tail=sum(r['literal_tail'] for r in edits),
                repeated_tail=sum(r['duplicate_tail'] for r in edits),
                physical=len(moves),return_from_off=sum(r['returned'] for r in moves),
                physical_started_off=sum(r['dt']>1 for r in moves),
                closer=sum(r['dh']<r['dt']-1e-4 for r in moves),
                edits_by_flag=Counter('stop' if r['stop'] else 'route' for r in edits),
                expert_pass=len(passed),expert_pass_success=sum(r['online'] for r in passed),
                expert_pass_geometric=sum(r['progress16'] for r in passed),
                conditional={k:compare(g,'native','online') for k,g in [
                    ('alerts',[r for r in ok if r['alarms']]),('moves',moves),
                    ('stop_edits',[r for r in edits if r['stop']]),('route_edits',[r for r in edits if not r['stop']])]})


def main():
    assets=Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets/StreamVLN'
    d=json.loads(gzip.open(assets/'opennav100/rand100.json.gz').read())['episodes']
    tasks={str(x['episode_id']):x for x in d}
    spans=read(ORACLE/'spans.json')
    oracle={r['eid']:r for r in read(ORACLE/'oracle.json')}
    walker=Walker(ROOT)
    all_rows=[]; branches=[]
    for item in records():
        e=item[1]['eid']
        row,extra=run_one(item,tasks[e],spans[e],oracle[e],walker)
        all_rows.append(row)
        branches+=extra
    dest=HERE if len(all_rows)==100 else OUT
    result={group:stats(rows) for group,rows in [('all',all_rows),
        ('development',[r for r in all_rows if r['block']!='confirm']),
        ('confirm',[r for r in all_rows if r['block']=='confirm'])]}
    dump(dest/'geometry.json',result)
    table(dest/'geometry.csv',all_rows)
    table(dest/'branches.csv',branches)
    print({k:v for k,v in result['all'].items() if k not in ('primary','conditional')})


if __name__=='__main__':main()
