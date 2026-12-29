"""Pair the policy committed before branching, the static default, and the original navigation run."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import mean
import sys
import tarfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
sys.path[:0]=[str(ROOT),str(HERE.parent)]
from paired import read,compare,describe,dump,table,compact
from core.evo_continuation.episode import hash_json
from core.evo_recovery.m192_memory import history, junctions
from core.evo_continuation.evolution import choose,update


def native(eid):
    folder=BASE/f'episode-{eid}'
    base=read(folder/'result.json')
    events=[json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
    base['actions']=''.join(e['executed'][0].upper() for e in events if e['kind']=='observation' and e['frame'])
    assert base['mode']=='native' and base['steps']==len(base['actions'])
    return base


def audit_trace(path,s,selected):
    """Only unpack text streams, never extract files or use future frames in a policy."""
    a=s['choice']
    with tarfile.open(path,'r:') as f:
        def stream(key):
            return [json.loads(line) for line in f.extractfile(key)]
        events=stream('events.jsonl')
        memory=json.load(f.extractfile('memory.json'))
        assert hash_json(memory)==s['monitor_digest']
        logs=[]
        if s['context'] is not None:
            lock=json.load(f.extractfile('lock.json'))
            assert all(s[k]==v for k,v in lock.items()) and list(s['outcomes'])[0]==a
            logs=stream(a+'/events.jsonl')
        tail=0.
        if a!='A':
            start=next(e['seconds']-e['elapsed'] for e in reversed(events)
                       if e['kind']=='inference' and e['job']=='reentry')
            # Measured segment lengths only. Does not include development counterfactuals.
            tail=s['prefix_seconds']-start+selected['seconds']
        inf=[e for e in events+logs if e['kind']=='inference']
        assert [e['job'] for e in inf]==s['jobs']+selected['jobs']
        for e in inf:
            if e['job']=='invalid_response':continue
            assert 1<=len(e['frames'])<=8 and 0<=min(e['frames'])<=max(e['frames'])<=e['frame']
        actual=''.join(e['executed'][0].upper() for e in events+logs if e['kind']=='observation' and e['frame'])
        assert actual==selected['actions']
        assert sum(e.get('actor')=='external' for e in logs)==selected['moves']
        reviews=history(memory)
        assert s['alerts']==sum(r['alarm'] for r in reviews)
        return dict(first_review_to_end_s=round(tail,3) if a!='A' else None,
                    reviews=len(reviews),route_alarms=sum(r['alarm'] and not r['stop'] for r in reviews),
                    stop_alarms=sum(r['alarm'] and r['stop'] for r in reviews),
                    forks=len(junctions(memory)),goals=len(memory['progress']['goals']),
                    tokens=sum((e.get('usage') or {}).get('total_tokens',0) for e in inf),
                    vlm_seconds=round(sum(e['elapsed'] for e in inf),3),
                    citations_invalid=sum('invalid_evidence' in (r.get('errors') or []) for r in reviews))


def collect(record,with_trace=False,get_native=native):
    path,s,k,memory=record
    eid=s['eid']
    base=get_native(eid)
    assert (base['episode_id'],base['seed'],base['budget'],base['expert'],base['instruction'])==(
        eid,s['seed'],s['budget'],s['expert'],s['instruction'])
    assert (s['seed'],s['budget'],s['policy_digest'])==(100,500,hash_json(memory))
    arms=s['outcomes']
    a,d=s['choice'],s['default']
    first=s.get('first',{})
    if s['context'] is not None:
        assert a==choose(s['context'],s['available'],memory)
        assert d==choose(s['context'],s['available'],{})
        assert s['steps']==first['frame']
    else:assert a==d=='A' and list(arms)==['A']
    assert list(arms)[0]==a and len(s['prefix_actions'])==s['steps']
    q,b=arms[a],arms[d]
    jobs=s['jobs']+q['jobs']
    price=[j for j in jobs if j!='verify']
    row=dict(eid=eid,seed=s['seed'],block=s['block'],generation=k,scene=base['scene'],
             native=base['success'],native_spl=base['spl'],online=q['success'],online_spl=q['spl'],
             static=b['success'],static_spl=b['spl'],choice=a,default=d,changed=int(a!=d),
             context=s['context'],first_at=first.get('frame'),intent=first.get('intent'),next=first.get('next'),
             prefix_matches=int(base['actions'].startswith(s['prefix_actions'])),
             native_steps=len(base['actions']),steps=q['steps'],alerts=s['alerts'],
             takeovers=int(a!='A'),moves=q['moves'],handback=q['handback'],local=q['local'],
             calls=s['calls']+q.get('extra_expert_calls',0),vlm=len(price),verify=jobs.count('verify'),
             rechecks=price.count('reentry'),invalid=price.count('invalid_response'),
             static_moves=b['moves'],static_local=b['local'],branches=len(arms),
             all_vlm=len(s['jobs'])+sum(len(x['jobs']) for x in arms.values()),
             experiment_seconds=round(s['experiment_seconds'],3),started=s['started'],ended=s['ended'],
             sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None,
             retries=len(list(path.parent.glob('failure-*.json'))))
    for arm,v in arms.items():
        assert (v['episode_id'],v['scene'])==(eid,base['scene'])
        assert v['actions'].startswith(s['prefix_actions']) and s['steps']<=v['steps']==len(v['actions'])<=500
        assert 0<=v['moves']<=12 and (v['moves']>0)==(arm=='E')
        if arm=='A':
            row['A_matches']=int(v['actions']==base['actions'])
            if row['A_matches']:assert (v['success'],v['spl'])==(base['success'],base['spl'])
        row[arm]=v['success']
        row[arm+'_spl']=v['spl']
        row[arm+'_local']=v['local']
        row[arm+'_steps']=v['steps']
        row[arm+'_moves']=v['moves']
        row[arm+'_plan']=''.join(act[0].upper() for act in v.get('initial',[]))
    if with_trace:row.update(audit_trace(path.parent/s['archive'],s,q))
    return row


def summary(rows):
    if not rows:return {'n':0}
    selected=[r for r in rows if r['takeovers']]
    activated=[r for r in rows if r['context']]
    exact=[r for r in rows if r['prefix_matches'] and r.get('A_matches',1)]
    metrics=dict(n=len(rows),native=describe(rows,'native'),online=describe(rows,'online'),
                 static=describe(rows,'static'),vs_native=compare(rows,'native','online',ci=True),
                 vs_static=compare(rows,'static','online',ci=True),static_vs_native=compare(rows,'native','static'),
                 prefix_matched=sum(r['prefix_matches'] for r in rows),
                 A_evaluated=sum('A_matches' in r for r in rows),A_matched=sum(r.get('A_matches',0) for r in rows),
                 reproducible=compare(exact,'native','online'),
                 opportunity=len(activated),contexts=Counter(r['context'] for r in activated),
                 changed=sum(r['changed'] for r in rows),choices=Counter(r['choice'] for r in rows),
                 takeovers=len(selected),physical=sum(r['moves']>0 for r in rows),
                 local=Counter(r['local'] for r in selected),local_and_final=Counter(
                     r['local']+'_'+str(r['online']) for r in selected),
                 warnings=sum(r['alerts']>0 for r in rows),
                 base_failure_warned=sum(r['alerts']>0 and not r['native'] for r in rows),
                 base_success_warned=sum(r['alerts']>0 and r['native'] for r in rows),
                 changed_pair=compare([r for r in rows if r['changed']],'static','online'))
    for name in ('steps','moves','vlm','verify','calls','all_vlm','branches','experiment_seconds',
                 'vlm_seconds','tokens','reviews','route_alarms','stop_alarms','forks','invalid','retries'):
        if name in rows[0]:metrics[name]=dict(total=sum(r[name] for r in rows),mean=mean(r[name] for r in rows))
    if selected and 'first_review_to_end_s' in rows[0]:
        metrics['takeover_seconds']=mean(r['first_review_to_end_s'] for r in selected)
    return metrics


def development(rows):
    result={}
    for group in ['all','route','stop','route:match','route:mismatch','stop:match','stop:mismatch']:
        selected=[r for r in rows if r['context'] and (group=='all' or r['context'].startswith(group))]
        data={}
        for a,b in [('A','C'),('A','E'),('C','E')]:
            both=[r for r in selected if a in r and b in r]
            s=compare(both,a,b)
            for arm in (a,b):
                s[arm+'_local']=Counter(r[arm+'_local'] for r in both)
            data[b+'_vs_'+a]=s
        result[group]=data
    return result


def records():
    spec=read(OUT/'launch.json')['protocol']
    records=[]
    for k,name in enumerate(['pilot','expand','confirm']):
        ids=spec['blocks'][k]
        if not (OUT/f'G{k}.json').is_file():break
        memory=read(OUT/f'G{k}.json')
        batch=[]
        for eid in ids:
            path=OUT/name/('episode-'+eid)/'scored.json'
            if not path.is_file():continue
            s=read(path)
            assert s['eid']==eid and s['block']==name
            if s['context'] is not None:
                required=s['available'] if k<2 else {s['choice'],s['default']}
                assert set(s['outcomes'])==set(required)
                if k<2:batch.append((s['context'],s['outcomes']))
            records.append((path,s,k,memory))
        if k<2 and (OUT/f'G{k+1}.json').exists():
            assert sum(r[2]==k for r in records)==len(ids)
            assert update(memory,batch)==read(OUT/f'G{k+1}.json')
    return records


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--trace',action='store_true')
    args=parser.parse_args()
    scored=records()
    if not scored:
        print('0 formally scored')
        return
    full=len(scored)==100
    with ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(lambda rec:collect(rec,with_trace=args.trace or full),scored))
    groups={'all':rows,'development':[r for r in rows if r['generation']<2]}
    for group in ('pilot','expand','confirm'):
        groups[group]=[r for r in rows if r['block']==group]
    result={group:summary(data) for group,data in groups.items()}
    result['branch_controls']=development(groups['development'])
    dest=HERE if full else OUT
    table(dest/'paired.csv',rows)
    dump(dest/'summary.json',result)
    for group in ['all','pilot','expand','confirm']:
        info=result[group]
        if info['n']:
            print(group,*(k+' '+compact(info[k]) for k in ['native','static','online']),
                  'interventions',info['takeovers'],'E',info['physical'],'changed',info['changed'],
                  'prefix',info['prefix_matched'],'A',info['A_matched'],info['A_evaluated'])


if __name__=='__main__':main()
