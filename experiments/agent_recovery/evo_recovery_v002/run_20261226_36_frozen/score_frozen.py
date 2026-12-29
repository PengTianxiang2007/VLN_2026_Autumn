"""Unblind only after all three cohorts finish. Offline geometry never runs inside a policy."""
from collections import Counter,defaultdict
from statistics import mean,median
import math
import random

from fixed import (HERE,OUT,ROOT,CONTROLS,SPLITS,REFS,rows,folder,bank,train,read,db,digest,task_list,normalize,stable,trajectory)
from paired import compare,describe,compact,table,dump,project
from report_train import sign_p
from geometry import Walker
from core.evo_turnback.arc import threshold,bearing,experience
from core.evo_turnback.controller import action
from core.evo_handoff.stream import sample_before
from core.evo_continuation.episode import hash_json
ARMS=['live',*CONTROLS]
REVERSE=['live','initial','ninety','arrival']


def adjusted(table,field='p_scene'):
    ordered=sorted((table[a][field],a) for a in REFS)
    prev=0.
    for rank,(p,a) in enumerate(ordered):
        prev=max(prev,min(1.,p*(len(ordered)-rank)))
        table[a][field+'_holm']=prev


def route_stat(sample,base):
    groups=defaultdict(list)
    for x in sample:groups[x['path']].append(x['live']-x[base])
    keys=sorted(groups)
    denom=math.lcm(*(len(v) for v in groups.values()))
    equal=[sum(groups[k])*(denom//len(groups[k])) for k in keys]
    return dict(unique_paths=len(keys),equal_path_delta=mean(mean(groups[k]) for k in keys),
                p_by_path_episode_weighted=sign_p([sum(groups[k]) for k in keys]),
                p_by_path_equal_weight=sign_p(equal))


def stage_meta(stage):
    path=OUT/stage/'launch.json'
    m=read(path)['protocol']
    assert m['seal']==digest(train.checkpoint(train.K)) and m['stage']==stage and m['seed']==100
    assert m['controls']==CONTROLS
    return m


def geometry(w,ep,s,q):
    seq=q['actions']
    road=ep['reference_path']
    pos=w.replay(ep,seq,q)
    t=s['t']
    if q['moves']==0:
        return {},pos
    b=s['b']
    h=q['handback']
    assert 'F' in seq[t:h] and seq[t:h]==s['rewind'][:h-t] and set(s['rewind'][h-t:])<=set('LR')
    dt,st=project(pos[t],road)
    dh,sh=project(pos[h],road)
    gh=w.geodesic(pos[h])
    old=[p for p in pos[b:t+1] if project(p,road)[0]>1]
    future=pos[h+1:h+33]
    off=[p for p in future if project(p,road)[0]>1]
    forward=any(d<=1 and k-sh>=1 for d,k in (project(v,road) for v in future[:16]))
    final=int(len(seq)-h<=16 and q['success'])
    angle,event=experience(seq[t:h],seq[h:h+32])
    radii=[math.dist(v,pos[t]) for v in pos[h:h+33]]
    starts_far=int(radii[0]>1.)
    reentered=int(any(i>1. and j<=1. for i,j in zip(radii,radii[1:])))
    return dict(angle=angle,event=event,error=math.dist(pos[b],pos[h]),dt=dt,dh=dh,progress=sh-st,goal=gh,
           returned=int(dt>1 and dh<=1),eligible=int(dt>1 and dh<=1 and gh>=3),
           near=int(any(math.dist(v,pos[t])<=1 for v in future)),
           starts_far=starts_far,entered=reentered,entered_from_outside=starts_far*reentered,
           outside=int(any(math.dist(v,pos[t])<=1 for v in off)),
           relapse=int(any(math.dist(u,v)<=.5 for u in old for v in off)),
           resume=int(forward or final),forward16=int(forward),short_success=final),pos


def audit_case(w,ep,meta,policy):
    stage,e=meta['block'],meta['eid']
    dest=folder(stage,e)
    s=read(dest/'scored.json')
    assert (s['eid'],s['block'],s['seed'],s['policy'],s['angle'])==(e,stage,100,hash_json(policy),threshold(policy))
    assert s['instruction']==ep['instruction']['instruction_text']
    assert stable('evonav-36-command',normalize(ep))==meta['command']
    assert stable('evonav-36-route',trajectory(ep))==meta['path']
    t=s['t']
    assert t==len(s['prefix_actions']) and s['alarm']==(dest/'commit.json').exists()
    assert list(s['outcomes'])[0]=='live' and set(s['outcomes'])|set(s['aliases'])==set(ARMS)
    assert (dest/s['archive']).is_file()
    if s['alarm']:
        c=read(dest/'commit.json')
        assert t==s['checks'][-1]['t']
        assert all(c[k]==s[k] for k in ('t','b','policy','plan','prefix','pending')) and c['whole']==s['rewind']
    for i,d in enumerate(s['checks']):
        risk=sum(x['score'] for x in s['checks'][max(0,i-2):i+1])/min(3,i+1)
        assert abs(risk-d['risk'])<1e-6 and d['alarm']==(risk>2.54)==(s['alarm'] and i==len(s['checks'])-1)
        assert max(d['frames'])==d['t']<=t
    r=dict(meta,seed=100,t=t,b=s['b'],alarm=int(s['alarm']),physical=int(bool(s['rewind'])),theta=s['angle'],
      actual=s['plan'],whole=s['rewind'],checks=len(s['checks']),monitor_seconds=s['monitor_seconds'],
      measured_seconds=s['experiment_seconds'],prefix_seconds=s['prefix_seconds'],decision_seconds=s['decision_seconds'],
      expert_calls=s['expert_calls'],scored_runs=len(s['outcomes']),aliases=len(s['aliases']),
      retries=len(list(dest.glob('failure-*.json'))),sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
    extra_calls=sum(u['calls'] for key,u in s['outcomes'].items() if key!='live')
    assert s['expert_calls']>=extra_calls
    r.update(online_expert_calls=s['expert_calls']-extra_calls,diagnostic_expert_calls=extra_calls,
             archives=len(list(dest.glob('events-*.tar.gz'))))
    values={}
    phys=[]
    plans={}
    for arm in ARMS:
        ref=s['aliases'].get(arm,arm)
        q=s['outcomes'][ref]
        assert q['episode_id']==e and q['scene']==meta['scene']
        assert q['steps']==len(q['actions'])<=500 and q['actions'].startswith(s['prefix_actions'])
        intervene=(s['alarm'] and arm!='native')
        rule=s['angle'] if arm=='live' else CONTROLS[arm]
        cmd=action(s['rewind'],rule) if s['alarm'] else 'A'
        assert plans.setdefault(cmd,arm)==ref
        assert q.get('plan','A')==cmd
        assert bool(q['moves'])==(cmd not in ('A','D'))
        if s['alarm']:
            assert q['handback']==t+q['moves'] and q['handback']<q['steps']
        if q['moves']:assert q['slots']==sample_before(s['b'])
        r.update({arm:q['success'],arm+'_spl':q['spl'],arm+'_takeovers':int(intervene),arm+'_moves':q['moves'],
          arm+'_elapsed':q['elapsed']+s['decision_seconds'] if intervene else None,arm+'_steps':q['steps'],
          arm+'_alias':ref,arm+'_plan':cmd,arm+'_capped':int(q['steps']==500),
          arm+'_initial':''.join(m[0].upper() for m in q.get('initial',[]))})
        if ref not in values:values[ref]=geometry(w,ep,s,q)
        facts,pos=values[ref]
        if arm=='native':
            dep=next((i for i,p in enumerate(pos) if project(p,ep['reference_path'])[0]>1.),None)
            r['departure']=dep
            r['ever_off']=int(dep is not None)
            if s['alarm']:
                r['dt']=project(pos[t],ep['reference_path'])[0]
                r['goal_t']=w.geodesic(pos[t])
                r['off']=int(r['dt']>1)
                r['delay']=t-dep if dep is not None else None
        if q['moves']:
            phys.append(pos[q['handback']])
            r.update({arm+'_'+k:v for k,v in facts.items()})
    assert len(plans)==len(values)==r['scored_runs']
    live=s['outcomes']['live']
    r['external_saved']=len(s['rewind'])-live['moves']
    r['extra_executed_steps']=sum(q['steps'] for k,q in s['outcomes'].items() if k!='live')
    r['extra_after_alarm_steps']=sum(q['steps']-t for k,q in s['outcomes'].items() if k!='live')
    r['extra_arms']=r['scored_runs']-1
    r['h']=live['handback']
    r['own_seconds']=s['prefix_seconds']+s['decision_seconds']+live['elapsed']
    if phys:
        assert len(phys)==4
        r['max_location_delta']=max(math.dist(x,y) for x in phys for y in phys)
        assert r['max_location_delta']<1e-5
        common=[r[a+'_eligible'] for a in REVERSE]
        r['eligible']=min(common)
        r['boundary']=max(common)-min(common)
        r['changed']=int(r['live_plan']!=r['initial_plan'])
        r['common_budget']=500-t-max(r[a+'_moves'] for a in REVERSE)
        for a in REVERSE:
            r[a+'_common']=int(r[a] and r[a+'_steps']-t-r[a+'_moves']<=r['common_budget'])
            r[a+'_common_spl']=r[a+'_spl'] if r[a+'_common'] else 0.
    else:
        for a in REVERSE:
            r[a+'_common']=r[a]
            r[a+'_common_spl']=r[a+'_spl']
    return r


def summarize(sample):
    assert len(sample)==100
    alerts=[r for r in sample if r['alarm']]
    physics=[r for r in sample if r['physical']]
    active=[r for r in physics if r['eligible']]
    info={'n':len(sample),'angle':sample[0]['theta'],'scenes':len({r['scene'] for r in sample}),
          'paths':len({r['path'] for r in sample}),'all':{},'primary':{},'alerts':{},'physical':{},'resumptions':{}}
    for label,group in [('all',sample),('alerts',alerts),('physical',physics),('resumptions',active)]:
        info[label]={a:describe(group,a) for a in ARMS}
    for a in CONTROLS:
        stats=compare(sample,a,'live',ci=True)
        stats.update(route_stat(sample,a))
        stats['changed']=sum(r['live_plan']!=r[a+'_plan'] for r in sample)
        info['primary'][a]=stats
    adjusted(info['primary'],'p_episode')
    adjusted(info['primary'],'p_scene')
    info['common_budget']={a:describe(sample,a+'_common') for a in REVERSE}
    info['common_budget_effect']={a:compare(sample,a+'_common','live_common') for a in REVERSE if a!='live'}
    eligible=info['handoff']={}
    for a in REVERSE:
        eligible[a]=dict(returned=sum(r[a+'_returned'] for r in physics),success=describe(active,a),
                         visits=Counter(r[a+'_event'] for r in physics),mean_moves=mean(r[a+'_moves'] for r in physics) if physics else None,
                         at_anchor=sum(r[a+'_error']<=.5 for r in physics),
                         **{k:sum(r[a+'_'+k] for r in active) for k in ['near','starts_far','entered','entered_from_outside','relapse','outside','resume','forward16','short_success']})
    info['cost']={key:sum(r[key] for r in sample) for key in (
        'alarm','physical','ever_off','checks','monitor_seconds','expert_calls','online_expert_calls','diagnostic_expert_calls','archives','measured_seconds','own_seconds',
        'extra_executed_steps','extra_after_alarm_steps','extra_arms','external_saved','live_moves','retries')}
    info['cost'].update(alarm_off=sum(r['off'] for r in alerts),no_anchor=len(alerts)-len(physics),
        rt_original_success=sum(r['native'] for r in alerts),alert_near=sum(r['goal_t']<3 for r in alerts),
        handoff_near=sum(r['live_goal']<3 for r in physics),not_on_path=sum(r['live_dh']>1 for r in physics),
        physical_off=sum(r['off'] for r in physics),
        off_after_off=sum(r['off'] and r['live_dh']>1 for r in physics),
        off_after_on=sum(not r['off'] and r['live_dh']>1 for r in physics),
        starts_in_circle=sum(not r['live_starts_far'] for r in physics),boundary=sum(r['boundary'] for r in physics),
        continued=len(active),same_as_arrival=sum(r['live_plan']==r['arrival_plan'] for r in physics),
        peak_position_m=max((r['max_location_delta'] for r in physics),default=None),
        mean_intervention_sec=mean(r['live_elapsed'] for r in alerts) if alerts else None)
    info['failures']={name:[r['eid'] for r in sample if cond(r)] for name,cond in [
        ('saved',lambda r:r['live'] and not r['native']),('hurt',lambda r:r['native'] and not r['live']),
        ('miss',lambda r:not r['alarm'] and not r['live']),('failed_after_return',lambda r:r.get('eligible') and not r['live'])]}
    return info


def main():
    specs=rows()
    assert all((folder(r['block'],r['eid'])/'scored.json').is_file() for r in specs),'No partial test results'
    policy=bank()
    history=read(train.OUT/'launch.json')
    snapshots=[]
    for z in SPLITS:
        meta=stage_meta(z)
        assert meta['policy']==hash_json(policy) and meta['source']==history['protocol']['source']
        snapshots.append(read(OUT/z/'launch.json')['snapshot'])
    assert all(q==snapshots[0] for q in snapshots)
    for name,value in snapshots[0].items():
        assert digest(ROOT/name)==value,name
        if name in history['snapshot']:assert history['snapshot'][name]==value,name
    tasks=task_list()[0]
    long=db()
    w=Walker(ROOT)
    all_rows=[]
    info={}
    for stage in SPLITS:
        subset=[r for r in specs if r['block']==stage]
        data=long if stage=='rxr' else tasks
        test=[audit_case(w,data[r['eid']],r,policy) for r in subset]
        report=info[stage]=summarize(test)
        print(stage,*(a+' '+compact(report['all'][a]) for a in ARMS))
        print('changes',[(a,v['changed'],v['win'],v['loss']) for a,v in report['primary'].items()])
        print(report['cost'])
        all_rows.extend(test)
    assert len(all_rows)==300
    table(HERE/'paired.csv',all_rows)
    dump(HERE/'summary.json',info)


if __name__=='__main__':main()
