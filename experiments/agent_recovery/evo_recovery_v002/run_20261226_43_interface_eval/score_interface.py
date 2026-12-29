"""Route-level estimates for the registered physical and decision contrasts."""
from statistics import mean
import gzip
import importlib.util
import json
from evaluate_interface import verify
from allocate import (ROOT,BASE,HERE,OUT,dev,read,digest,table,YAW,Counter)
from paired import dump,describe,compact,compare,project

spec=importlib.util.spec_from_file_location('yaw13',dev.DIRECTION/'report.py')
yaw=importlib.util.module_from_spec(spec)
spec.loader.exec_module(yaw)
cross=yaw.xstats
ARMS=dev.ARMS
LABELS=(*ARMS,'chosen','fixed_rule','pooled')


def collect():
    tasks,decisions=verify()
    out=OUT/'episodes'
    assert all((out/('episode-'+r['eid'])/'scored.json').exists() for r in tasks)
    assert read(OUT/'launch.json')['protocol']['choices']==digest(OUT/'choices.json')
    locked=read(OUT/'published.json')
    assigned={(a['eid'],a['state']):a for a in read(OUT/'choices.json')['committed']}
    file=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    with gzip.open(file,'rt') as f:db={str(e['episode_id']):e for e in json.load(f)['episodes']}
    rows,conditions,trials=[],[],[]
    for r in tasks:
        e=r['eid']
        file=ROOT/r['source']
        assert digest(file)==r['sha']
        previous=read(file)
        assert previous['seed']==100 and previous['block']==r['src'] and previous['instruction']==r['original']
        n=previous['outcomes']['A']
        scene=r['scene']
        assert (n['episode_id'],n['scene'])==(e,scene)
        assert n['actions'].startswith(''.join('SFLR'[a] for a in r['actions'][:r['t']]))
        base=dict(eid=e,seed=100,scene=scene,src=r['src'],native=n['success'],native_spl=n['spl'],
                  t=r['t'],handback=r['h']+6,takeovers=1,moves=r['h']+6-r['t'],total_moves=r['h']+6-r['t'],
                  sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        path=db[e]['reference_path']
        folder=out/('episode-'+e)
        s=read(folder/'scored.json')
        assert s['seed']==100 and s['eid']==e and locked['utc']<=s['utc']
        assert len(set(s['order']))==6
        row=dict(base,capped=0,retries=len(list(folder.glob('failure-*.json'))))
        for j,st in enumerate(YAW):
            picked=assigned[e,st]
            active=decisions[e,st]
            assert s['order'][3*j]==st+'_'+active and active==picked['chosen']
            record=dict(base,state=st,sector=picked['sector'],angle=picked['angle'],policy=active)
            choices={}
            for arm in ARMS:
                tag=st+'_'+arm
                v=read(folder/(tag+'.json'))
                assert (v['episode_id'],v['scene'],v['seed'],v['state'],v['arm'])==(e,scene,100,st,arm)
                assert (v['angle'],v['sector'])==(picked['angle'],picked['sector'])
                assert v['success']==s['success'][tag] and v['handback']==base['handback']
                if j==0 and arm=='original':ref=v
                if arm=='original':fixed,through=v['point'],v['through_turns']
                assert v['through_turns']==through and ref['before_turns']==v['before_turns']
                assert v['point']==fixed and all(v[k]==ref[k] for k in ('before','slots','hashes'))
                assert v['point']['rng']==ref['point']['rng']
                h=v['handback']
                assert v['xyz'][:h+1]==ref['xyz'][:h+1] and 0<len(v['actions'])<=500-h
                choices[arm]=v
                plan=v['initial']
                coords=[project(q,path) for q in v['xyz'][h+1:h+17]]
                toward='right' if r['side']==2 else 'left'
                turn=next((a for a in plan if a in ('left','right')),None)
                steps=h+len(v['actions'])
                row['capped']|=int(steps==500)
                row.update({tag:v['success'],tag+'_spl':v['spl'],tag+'_steps':steps,
                    tag+'_forward':int(v['actions'][0]==1),tag+'_correct_turn':int(turn==toward) if j else None,
                    tag+'_off16':int(any(d>1 for d,z in coords)),
                    tag+'_progress16':int((v['success'] and steps<=16+h) or any(d<=1 and z-r['sh']>=1 for d,z in coords))})
                trials.append(dict(base,state=st,angle=v['angle'],arm=arm,selected=int(arm==active),success=v['success'],
                    spl=v['spl'],steps=steps,elapsed=v['elapsed'],since_takeover=v['since_takeover'],
                    first=''.join(q[0].upper() for q in plan),progress16=row[tag+'_progress16']))
            for a,b in (('history','original'),('repeat','original'),('history','repeat')):
                for x in ('','_spl'):row[st+'_'+a+'_minus_'+b+x]=row[st+'_'+a+x]-row[st+'_'+b+x]
            for name in LABELS:
                a=name if name in ARMS else picked[name]
                record[name]=choices[a]['success']
                record[name+'_spl']=choices[a]['spl']
                record[name+'_arm']=a
            record['since_takeover']=choices[active]['since_takeover']
            record['elapsed']=choices[active]['elapsed']
            conditions.append(record)
        pair=conditions[-2:]
        assert all(c['eid']==e for c in pair)
        for key in LABELS:
            for x in ('','_spl'):row[key+x]=mean(c[key+x] for c in pair)
        rows.append(row)
    assert (len(rows),len(conditions),len(trials))==(63,126,378)
    return rows,conditions,trials


def holm(values):
    ans={}
    prev=0.
    for i,k in enumerate(sorted(values,key=values.get)):
        prev=min(1.,max(prev,(len(values)-i)*values[k]))
        ans[k]=prev
    return ans


def summary(rr,g):
    assert len(g)==2*len(rr)
    by_arm={label:describe(g,label) for label in LABELS}
    diffs={k:cross.crossover(rr,'chosen',k) for k in LABELS if k!='chosen'}
    return dict(n=len(rr),native=describe(rr,'native'),scores=by_arm,paired=diffs,
         holm={key:holm({k:diffs[k][key] for k in ARMS}) for key in ('p_episode','p_scene')},
         chosen=Counter(r['policy'] for r in g),agree_fixed=sum(r['policy']==r['fixed_rule_arm'] for r in g),
         agree_pooled=sum(r['policy']==r['pooled_arm'] for r in g),
         durations=sum(r['since_takeover'] for r in g),selected_seconds=sum(r['elapsed'] for r in g),
         mechanism=yaw.summarize(rr),
         orientation={st:{k:describe([r for r in g if r['state']==st],k) for k in LABELS} for st in YAW})


def main():
    rows,conditions,trials=collect()
    out={}
    for field in ('all','transfer','holdout'):
        take=lambda group:[r for r in group if field=='all' or r['src']==field]
        d=summary(take(rows),take(conditions))
        out[field]=d
        print(field,'native',compact(d['native']),*(a+' '+compact(d['scores'][a]) for a in LABELS))
    out['cost']=dict(total_replayed=sum(r['elapsed'] for r in trials),
        controls=sum(1-r['selected'] for r in trials),controls_seconds=sum(r['elapsed'] for r in trials if not r['selected']))
    print('interaction',out['all']['mechanism']['history_minus_original'])
    print('selection',out['all']['holm'],out['all']['chosen'])
    table(HERE/'paired.csv',rows)
    table(HERE/'arms.csv',trials)
    table(HERE/'choices.csv',conditions)
    dump(HERE/'summary.json',out)


if __name__=='__main__':main()
