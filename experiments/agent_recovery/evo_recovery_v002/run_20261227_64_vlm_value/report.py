"""Read-only diagnostics on the closed, matched 4-arm cohort, never called by a navigator."""
import csv,json,sys
from collections import Counter
from statistics import mean,median
from pathlib import Path
from prepare import HERE,BASE,ROOT,OUT,PRIOR,A,D,ARCHIVED,MANIFEST,EVAL,events,read,sha,object_id,validate
sys.path.insert(0,str(BASE))
from paired import describe, compare, compact, table, dump

VERSION='M192-Codex-gpt-6.2-sol-high-compact'
GROUPS='ABCD'
DEV=BASE.parent/'evo_recovery_v001/run_20261218_m192_01'

def old_traces(src,k):
    p=(A if k=='A' else D/'episodes')/('episode-'+src['eid'])
    assert sha(p/'result.json')==src[k.lower()+'_result'] and sha(p/'events.jsonl')==src[k.lower()+'_events']
    return read(p/'result.json'),events(p)

def select_arm(folder,stamp,k):
    f=folder/(k+'.json')
    assert sha(f)==stamp['arms'][k]
    r=read(f)
    assert r['arm']==k and r['version']=='M192-fixed-retrace-'+k
    assert r['device'] in [3,4,5,7] and r['started']<=r['ended']<=stamp['utc']
    for rec in r['logs'].values():assert sha(folder/rec['name'])==rec['sha']
    log=folder/r['logs']['events.jsonl']['name']
    events_=[json.loads(line) for line in log.read_bytes().splitlines()]
    tr=r['archive']
    assert (folder/tr['file']).stat().st_size==tr['bytes']
    return r,events_

def prefix_record(row):
    return object_id({k:v for k,v in row.items() if k not in ('kind','seconds')})

def audit_arm(k,r,ev,src,tape,base,decisions):
    e=base['eid']
    assert r['episode_id']==e and r['seed']==100 and r['scene']==src['scene']
    assert r['expert']=='streamvln' and r['budget']==500 and not r['branch']
    assert r['success'] in (0,1) and 0<=r['spl']<=r['success']+1e-7
    assert r['mode']==('native' if k=='A' else 'online')
    if k=='D':assert r['version']==VERSION
    obs=[q for q in ev if q['kind']=='observation']
    checks=[q for q in ev if q['kind']=='review']
    first=next((q for q in checks if q['alarm'] and not q['during_recovery']),None)
    alerts=r['decisions']
    interventions=[q for q in alerts if q['option']!='A']
    calls=[q for q in ev if q['kind']=='inference']
    assert len(calls)==r['model_calls'] and not any(q['job']=='invalid_response' for q in calls)
    assert len(obs)-1==r['steps']<=500
    assert [x['frame'] for x in obs]==list(range(len(obs)))
    actions=''.join(s['executed'][0].upper() for s in obs[1:])
    assert 'S' not in actions[:-1] and (actions.endswith('S') or len(actions)==500)
    assert (not actions.endswith('S') or obs[-1]['actor']=='expert')
    assert len(interventions)==r['takeovers']<=3
    assert sum(x['actor']=='external' for x in obs)==r['external_moves']
    assert sum(len(q['moves']) for q in interventions)==r['external_moves']
    if k=='A':
        assert not checks and not calls and not alerts
    else:
        assert ([prefix_record(q) for q in checks[:src['reviews']]]==tape['reviews'])
        assert (first['end'] if first else None)==src['alarm']
        assert bool(first)==bool(alerts)
        if first:
            assert first['end']==alerts[0]['effective_at'] and tape['prefix']==alerts[0]['prefix']
        assert len(calls)>=src['requests']
        for a,b in zip(calls,tape['requests']):
            assert all(a[field]==b[field] for field in ('job','frame','frames','data','answer'))
        if actions.endswith('S'):
            assert any(x['stop'] and x['end']==len(actions)-1 for x in checks)
    if k in 'BC':
        assert actions==r['actions'] and r['tape']==src['sha']
        assert all(r['checked'][a]==src[b] for a,b in [('frames','frames'),('calls','requests'),('proposals','proposals')])
        assert r['checked']['post_live']+r['checked']['post_shared']+src['requests']==len(calls)
        assert len(alerts)==len(interventions)
    positions={q['frame']:q for q in obs}
    for j,d in enumerate(alerts,1):
        t=d['effective_at'];h=d.get('handoff_at')
        moved=''.join(m['action'][0].upper() for m in d['moves'])
        assert d['next_actor']=='expert' and d['budget']==500-t and len(moved)<=min(24,499-t)
        assert t==d['observed_at']==d['decided_at']
        assert any(z['end']==t and z['alarm'] and not z['during_recovery'] for z in checks)
        if d['option']=='A':
            assert not moved and h is None
        else:
            assert h==t+len(moved) and actions[t:h]==moved
            assert all(positions[u]['actor']=='external' for u in range(t+1,h+1))
            assert d['takeover_seconds']<=r['seconds']
            if k in 'BC':
                assert d['expert_input']['instruction']==r['instruction']
                slots=[i*h//8 for i in range(8)] if k=='C' and h else []
                assert d['expert_input']['history']==slots
                assert d['mechanical']['commands']==[m['action'] for m in d['moves']]
        m=d.get('mechanical',{})
        entry=dict(base,arm=k,decision=j,alarm=t,option=d['option'],takeover=int(d['option']!='A'),
                 handback=h,commands=moved,moves=len(moved),forward=moved.count('F'),anchor=m.get('anchor'),
                 not_reversed=m.get('unreversed'),control_s=d['control_seconds'],
                 takeover_to_end_s=r['seconds']-d['takeover_seconds'] if h is not None else None,
                 edited=int(d.get('expert_input',{}).get('instruction',r['instruction'])!=r['instruction']),
                 visual_slots=' '.join(map(str,d.get('expert_input',{}).get('history',[]))))
        decisions.append(entry)
    lengths=[len(q['moves']) for q in interventions]
    real=interventions[0] if interventions else None
    duration=r['seconds']-real['takeover_seconds'] if real else None
    common=sum(z.get('cached')=='common' for z in calls)
    repeated=sum(z.get('cached')=='same_inputs' for z in calls)
    assert common==(src['requests'] if k in 'BC' else 0)
    if k in 'BC':assert repeated==r['checked']['post_shared']
    return dict(base,arm=k,success=r['success'],spl=r['spl'],steps=r['steps'],stopped=int(actions.endswith('S')),
        branch_start_utc=r.get('started'),branch_end_utc=r.get('ended'),branch_gpu=r.get('device'),branch_pid=r.get('pid'),
        actions=actions,expert_blocks=r['native_calls'],probes=r['probes'],reviews=len(checks),decisions=len(alerts),
        check_requests=len(calls),cached_common=common,cached_equal=repeated,live_requests=len(calls)-common-repeated,
        first_alarm=first['end'] if first else None,proposed_stop=int(first['stop']) if first else None,
        first_decision=alerts[0]['option'] if alerts else None,
        first_takeover=real['effective_at'] if real else None,takeovers=len(interventions),
        each=' '.join(map(str,lengths)),moves=r['external_moves'],zero_moves=lengths.count(0),
        forward=sum(m['action']=='forward' for q in interventions for m in q['moves']),
        commands_at_first=''.join(m['action'][0].upper() for m in alerts[0]['moves']) if alerts else None,
        first_takeover_to_score_s=duration,seconds=r['seconds'],sol_full=None,sol_full_spl=None,
        sol_full_moves=None,sol_full_seconds=None)

def gather():
    source=read(HERE/'sources.json')
    plan=read(HERE/'design.json')
    seal=sha(HERE/'design.json')
    common=read(OUT/'common.json')
    assert len(list((OUT/'episodes').glob('*/scored.json')))==len(common['ids'])==100
    assert source['common']==plan['inputs']==sha(OUT/'common.json')
    assert validate()['ids']==plan['ids']==common['ids']
    assert sha(HERE/'sources.json')==plan['refs']
    launch=read(OUT/'launch.json')
    assert launch['protocol']==dict(plan,seal=seal)
    for f,v in launch['snapshot'].items():
        assert sha(OUT/'source'/f)==sha(ROOT/f)==v, f
    for f,v in source['source_files'].items():assert sha(ROOT/f)==v
    dev=set((DEV/'development.txt').read_text().split()); held=set((DEV/'confirm.txt').read_text().split())
    assert len(dev)==len(held)==50 and dev|held==set(common['ids'])
    prior={r['episode']:r for r in csv.DictReader((ARCHIVED/'paired.csv').open())}
    rows=[];arms=[];decisions=[];audit=[]
    for i,s in enumerate(source['rows']):
        e=s['eid'];assert e==common['ids'][i]
        file=OUT/'tapes'/(e+'.json')
        assert sha(file)==s['sha']==common['tapes'][e]
        tape=read(file)
        folder=OUT/'episodes'/('episode-'+e)
        stamp=read(folder/'scored.json')
        assert stamp['seal']==seal and stamp['eid']==e and stamp['assignment']==sha(folder/'assigned.json')
        order='BC' if i%2==0 else 'CB'
        assert read(folder/'assigned.json')==dict(eid=e,seed=100,order=order,seal=seal,tape=s['sha'])
        raw={};reports={}
        base=dict(eid=e,seed=100,scene=s['scene'],split='original_dev' if e in dev else 'original_held')
        for k in GROUPS:
            r,ev=old_traces(s,k) if k in 'AD' else select_arm(folder,stamp,k)
            raw[k]=r
            reports[k]=audit_arm(k,r,ev,s,tape,base,decisions)
            arms.append(reports[k])
        assert len(set(v['instruction'] for v in raw.values()))==1
        for k,a,b in [('A','before','base_spl'),('D','after','spl')]:
            assert raw[k]['success']==int(prior[e][a]) and abs(raw[k]['spl']-float(prior[e][b]))<1e-7
        trigger=s['alarm']
        before_agree=all(v['actions'][:trigger]==reports['A']['actions'][:trigger] for v in reports.values())
        assert before_agree
        if trigger is not None:
            one,two=[raw[k]['decisions'][0] for k in 'BC']
            assert all(one[f]==two[f] for f in ('mechanical','handoff_at','prefix','moves','current_depth','release_prefix'))
            assert len(set(reports[k]['proposed_stop'] for k in 'BCD'))==1
        else:
            assert len({(v['success'],v['steps']) for v in reports.values()})==1
            assert max(v['spl'] for v in reports.values())-min(v['spl'] for v in reports.values())<1e-6
        trouble=[read(f) for f in sorted(folder.glob('failure-*.json'))]
        for k,v in reports.items():
            earlier=[z for z in trouble if z['arm']==k]
            v.update(incomplete_attempts=len(earlier),incomplete_seconds=sum(z['seconds'] for z in earlier),
                     interrupted_at=' '.join(z['utc'] for z in earlier))
        row=dict(base,alarm=int(trigger is not None),t=trigger,stop=reports['D']['proposed_stop'],
                 D_first=reports['D']['first_decision'],pre_frames=s['frames'],prefix_equal=1,
                 initial_rollback_equal=int(trigger is not None) if trigger is not None else None,
                 first_b_or_c_h=one['handoff_at'] if trigger is not None else None,
                 first_plan=reports['B']['commands_at_first'],order=order,technical_attempts=len(trouble),
                 failed_seconds=sum(r['seconds'] for r in trouble))
        for k,v in reports.items():
            row[k]=v['success']
            for fld in ('spl','steps','takeovers','each','moves','first_takeover_to_score_s','seconds',
                        'forward','first_takeover','decisions','check_requests','live_requests','probes'):
                row[k+'_'+fld]=v[fld]
        row.update(sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        row['any_ABC']=max(row[k] for k in 'ABC')
        row['D_only']=int(row['D']>row['any_ABC'])
        row['ABC_only']=int(row['D']<row['any_ABC'])
        rows.append(row)
        audit.append(dict(eid=e,stamp=sha(folder/'scored.json'),a=s['a_result'],d=s['d_result'],**stamp['arms']))
    assert len(rows)==len({(x['eid'],x['seed']) for x in rows})==100
    return rows,arms,decisions,audit

def arm_scores(rows):
    return {k:describe(rows,k) for k in GROUPS}

def compare_group(g,cases):
    if not g:return dict(n=0)
    s=dict(n=len(g),scenes=len({r['scene'] for r in g}),scores=arm_scores(g),
           any_ABC=sum(r['any_ABC'] for r in g),D_only=[r['eid'] for r in g if r['D_only']],
           ABC_only=[r['eid'] for r in g if r['ABC_only']])
    for k,j in ('AB','AC','AD','BD','CD','BC'):
        comparison=compare(g,k,j,ci=cases)
        comparison.update(wins=[r['eid'] for r in g if r[j]>r[k]],losses=[r['eid'] for r in g if r[j]<r[k]])
        s[j+'-'+k]=comparison
    return s

def holm(s):
    for p in ('p_scene','p_episode'):
        x,y=sorted([s['D-B'],s['D-C']],key=lambda a:a[p])
        x[p+'_holm']=min(1,2*x[p])
        y[p+'_holm']=max(x[p+'_holm'],y[p])

def costs(arms):
    v={}
    for k in GROUPS:
        g=[r for r in arms if r['arm']==k]
        metrics=['takeovers','moves','forward','zero_moves','steps','seconds','reviews','decisions','check_requests',
             'cached_common','cached_equal','live_requests','expert_blocks','probes']
        active=[r for r in g if r['takeovers']]
        times=[r['first_takeover_to_score_s'] for r in active]
        v[k]=dict({name:sum(r[name] for r in g) for name in metrics},
             active=len(active),physical=sum(bool(r['moves']) for r in g),
             forward_attempt=sum(bool(r['forward']) for r in g),cap=sum(not r['stopped'] for r in g),
             latency_sum=sum(times),latency_median=median(times) if times else None)
    return v

def main():
    g,arms,decisions,audit=gather()
    subsets=dict(all=g,alarm=[r for r in g if r['alarm']],silent=[r for r in g if not r['alarm']],
        early=[r for r in g if r['stop']==0],stop=[r for r in g if r['stop']==1],
        D_pass=[r for r in g if r['D_first']=='A'],D_now=[r for r in g if r['alarm'] and r['D_first']!='A'],
        original_dev=[r for r in g if r['split']=='original_dev'],original_held=[r for r in g if r['split']=='original_held'])
    stats={name:compare_group(rows,name in ('all','alarm')) for name,rows in subsets.items()}
    holm(stats['all'])
    stats['costs']=costs(arms)
    stats['integrity']=dict(seal=sha(HERE/'design.json'),pairs=len(g),n_arms=len(arms),
         common_frames=sum(r['pre_frames'] for r in g),same_first_release=sum(r['initial_rollback_equal'] or 0 for r in g),
         technical_attempts=sum(r['technical_attempts'] for r in g),extra_seconds=sum(r['failed_seconds'] for r in g))
    table(HERE/'paired.csv',g)
    table(HERE/'arms.csv',arms)
    table(HERE/'interventions.csv',decisions)
    table(HERE/'outcomes.csv',[dict(matrix=''.join(map(str,f'{i:04b}')),n=sum(int(''.join(str(t[k]) for k in GROUPS),2)==i for t in g)) for i in range(16)])
    dump(HERE/'summary.json',stats)
    dump(HERE/'commitments.json',audit)
    print(stats['integrity'])
    for label,rows in subsets.items():
        v=stats[label]
        print(label,*(k+' '+compact(a) for k,a in v.get('scores',{}).items()))
    for q in ('D-B','D-C','D-A'):
        y=stats['all'][q]
        print(q,{k:v for k,v in y.items() if k not in ('wins','losses','control','arm','base','method')})
if __name__=='__main__':main()
