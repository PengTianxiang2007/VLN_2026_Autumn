"""Audit actual alarms on common native trajectories using post-hoc geometry only."""
import csv
from collections import Counter
import gzip
from pathlib import Path
import hashlib
import json
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
Y=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(BASE)]
from paired import compare,table,dump,read,project,describe
from geometry import Walker


def collect(n,tasks):
    folder,=BASE.glob('run_*_'+n+'_*')
    with (folder/'paired.csv').open() as f:raw=list(csv.DictReader(f))
    assert len(raw)==len({v['eid'] for v in raw})=={'12':297,'17':397}[n]
    w=Walker(ROOT)
    reports=[]
    for r in raw:
        e=r['eid']
        path=Y/folder.name/r['block']/('episode-'+e)/'scored.json'
        s=read(path)
        ep=tasks[e]
        assert ep['instruction']['instruction_text']==s['instruction']
        assert e==s['eid'] and s['seed']==int(r['seed'])==100 and s['block']==r['block']
        all_arms=s['outcomes']
        a=all_arms['A']
        seq=a['actions']
        positions=w.replay(ep,seq,a)
        cross=[project(x,ep['reference_path'])[0] for x in positions]
        goals=[w.geodesic(x) for x in positions]
        dep=next((i for i,x in enumerate(cross) if x>1.),None)
        entry=next((i for i,x in enumerate(goals) if x<3.),None)
        alert=int(r['alarm'])
        assert alert==sum(v['alarm'] for v in s['checks'])==int(bool(s['context']))
        assert seq.startswith(s['prefix_actions'])
        assert len(seq)==a['steps'] and s['steps']==len(s['prefix_actions'])
        hot='dev' if r['block'] in ('first','second') else r['block']
        q=all_arms[r['clear_arm']]
        assert q['moves']==0 and int(r['clear'])==q['success'] and float(r['clear_spl'])==q['spl']
        assert a['scene']==r['scene'] and a['success']==int(r['native']) and a['spl']==float(r['native_spl'])
        stop=seq.endswith('S')
        fail='' if a['success'] else ('cap' if not stop else 'left_goal' if entry is not None else 'stopped_outside')
        row=dict(eid=e,seed=100,scene=r['scene'],part=hot,source=n,
                 native=a['success'],native_spl=a['spl'],clear=q['success'],clear_spl=q['spl'],
                 calls=len(s['checks']),seconds=s['monitor_seconds'],steps=len(seq),stop=int(stop),
                 departed=int(dep is not None),first_off=dep,goal_seen=int(entry is not None),goal_step=entry,
                 min_goal=min(goals),end_goal=goals[-1],failure=fail,alarm=alert,
                 unalerted_failure=int(not alert and bool(fail)),alerted_failure=int(alert and bool(fail)),
                 alerted_success=int(alert and not fail),rescued=int(q['success']>a['success']),
                 broken=int(q['success']<a['success']),strict_alarm=int(alert and cross[s['steps']]>1.),
                 at_goal=int(alert and goals[s['steps']]<3.),feasible=int('P' in all_arms),
                 native_track=hashlib.sha256(seq.encode()).hexdigest(),
                 instruction=hashlib.sha256(s['instruction'].encode()).hexdigest())
        if alert:
            t=s['steps']
            assert t==s['checks'][-1]['t']==int(r['at']) and 0<=t<len(seq)
            stop_chunk=int('stop' in s['pending'])
            if n=='12':assert not stop_chunk
            first=t
            while first>0 and cross[first-1]>1:first-=1
            row.update(t=t,distance=cross[t],at_t=goals[t],proposed_stop=stop_chunk,immediate_stop=int(seq[t]=='S'),
                       since_first=None if dep is None else t-dep,off_streak=t-first if row['strict_alarm'] else None)
            if row['feasible']:
                v=all_arms['P']
                assert v['moves']>0
                points=w.replay(ep,v['actions'],v)
                h=v['handback']
                now=project(points[h],ep['reference_path'])[0]
                g=w.geodesic(points[h])
                row.update(physical_steps=v['moves'],returned=int(cross[t]>1 and now<=1.),
                           nonterminal=int(cross[t]>1 and now<=1. and g>=3.))
        reports.append(row)
    table(HERE/('alerts'+n+'.csv'),reports)
    return reports


def summarize(rows):
    if not rows:return dict(n=0)
    missed=[r for r in rows if r['unalerted_failure']]
    alarms=[r for r in rows if r['alarm']]
    waits=[r['off_streak'] for r in rows if r['strict_alarm']]
    return dict(n=len(rows),native=describe(rows,'native'),clear=describe(rows,'clear'),
        changes={k:sum(v.get(k,0) for v in rows) for k in ('departed','goal_seen','alarm','strict_alarm','at_goal',
                    'proposed_stop','immediate_stop','alerted_success','alerted_failure','unalerted_failure',
                    'rescued','broken','feasible','returned','nonterminal','calls','seconds')},
        failures=Counter(q['failure'] for q in rows if q['failure']),
        missed=Counter(q['failure'] for q in missed),
        missed_departures=sum(v['departed'] for v in missed),
        takeover_median=median(q['t'] for q in alarms) if alarms else None,
        current_excursion_median=median(waits) if waits else None)


def pair(rows,other):
    table2={r['eid']:r for r in other}
    assert len(rows)==297 and len(table2)==397
    data=[]
    for x in rows:
        y=table2[x['eid']]
        keys=('eid','scene','seed','instruction','part')
        assert all(x[k]==y[k] for k in keys)
        strict=x['native_track']==y['native_track']
        if strict:
            assert all(x[k]==y[k] for k in ('native','departed','goal_seen'))
            assert abs(x['native_spl']-y['native_spl'])<1e-6
        m={k:x[k] for k in keys}
        m.update(matches=int(strict),who=('M' if x['alarm'] else '')+('I' if y['alarm'] else '') or 'neither')
        for arm,r in [('moon',x),('mia',y)]:
            for key in ('alarm','strict_alarm','native','native_spl','proposed_stop','feasible','nonterminal','t'):
                m[arm+'_'+key]=r.get(key)
            m[arm]=r['clear']
            m[arm+'_spl']=r['clear_spl']
        data.append(m)
    table(HERE/'detector_pairs.csv',data)
    def diff(q):
        if not q:return dict(n=0)
        both=[r for r in q if r['who']=='MI']
        return dict(n=len(q),D=compare(q,'moon','mia',ci=True),alarm=Counter(x['who'] for x in q),
            common_failure=Counter(x['who'] for x in q if x['moon_native']==x['mia_native']==0),
            common_success=Counter(x['who'] for x in q if x['moon_native']==x['mia_native']==1),
            t_MIA_minus_MOON=median(x['mia_t']-x['moon_t'] for x in both) if both else None)
    out={}
    for part in ('dev','open','transfer','all'):
        select=[r for r in data if part in ('all',r['part'])]
        out[part]=dict(all=diff(select),strict=diff([x for x in select if x['matches']]))
    dump(HERE/'detector_pairs.json',out)
    print('same native trajectories',out['all']['strict']['n'])


if __name__=='__main__':
    mode=sys.argv[1]
    assert mode in ('12','paired')
    if mode=='paired':
        assert (Y/'run_20261226_39_cursor/eval/assigned-2.json').is_file()
        assert (BASE/'run_20261226_17_bridge/summary.json').is_file()
    with gzip.open(ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz') as f:
        tasks={str(v['episode_id']):v for v in json.load(f)['episodes']}
    result={}
    for n in (('12',) if mode=='12' else ('12','17')):
        rows=collect(n,tasks)
        result[n]=rows
        blocks={}
        for part in ('dev','open','transfer','holdout'):
            q=[r for r in rows if r['part']==part]
            if q:
                s=blocks[part]=summarize(q)
                print(n,part,s['changes']['alarm'],s['changes']['strict_alarm'],s['missed'],s['missed_departures'])
        dump(HERE/('alerts'+n+'.json'),blocks)
    if mode=='paired':pair(result['12'],result['17'])
