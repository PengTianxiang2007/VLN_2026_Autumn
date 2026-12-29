"""Within-episode contrasts. Never treat different angles of one route as independent."""
from collections import Counter
import csv
import gzip
import json
from statistics import mean

from interpolate import (HERE,ROOT,OUT,PRIOR,PREVIOUS,STATES,ARMS,read,digest,table,
    text,compare_record,sealed,sample_before,extra)
from score_interface import LABELS,cross,holm
from paired import describe,compact,dump,project
from geometry import Walker


def collect():
    assert (PRIOR/'summary.json').is_file()
    tasks,_,manifest=sealed()
    assert manifest==read(OUT/'choices.json')
    lock=read(OUT/'published.json')
    launch=read(OUT/'launch.json')
    assert lock['sha']==digest(OUT/'choices.json')==launch['protocol']['choices']
    assert all(digest(ROOT/k)==v for k,v in launch['snapshot'].items())
    assert all((OUT/'episodes'/('episode-'+r['eid'])/'scored.json').exists() for r in tasks)
    labels={(a['eid'],a['state']):a for a in manifest['assignments']}
    old={r['eid']:r for r in csv.DictReader((PRIOR/'paired.csv').open())}
    src=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    with gzip.open(src,'rt') as f:
        db={str(q['episode_id']):q for q in json.load(f)['episodes']}
    w=Walker(ROOT)
    pairs,detail,trials=[],[],[]
    for r in tasks:
        e=r['eid']
        ep=db[e]
        h=r['h']+6
        native=old[e]
        assert int(native['seed'])==100 and native['scene']==r['scene']
        base=dict(eid=e,seed=100,scene=r['scene'],src=r['src'],native=int(native['native']),
                  native_spl=float(native['native_spl']),t=r['t'],handback=h,takeovers=1,
                  moves=h-r['t'],total_moves=h-r['t'],sol_full=None,sol_full_spl=None,
                  sol_full_moves=None,sol_full_seconds=None)
        folder='episode-'+e
        prefix=read(PREVIOUS/'episodes'/folder/'aligned_original.json')
        d=OUT/'episodes'/folder
        s=read(d/'scored.json')
        assert s['choices']==lock['sha'] and s['utc']>=lock['utc']
        assert s['eid']==e and s['seed']==100 and len(s['order'])==6
        row=dict(base,retries=len(list(d.glob('failure-*.json'))),capped=0)
        for j,state in enumerate(STATES):
            pick=labels[e,state]
            active=pick['chosen']
            assert s['order'][j*3]==state+'_'+active
            cond=dict(base,state=state,sector=pick['sector'],angle=pick['angle'],policy=active)
            group={}
            for arm in ARMS:
                tag=state+'_'+arm
                file=d/(tag+'.json')
                assert digest(file)==s['hashes'][tag] and tag in s['order']
                q=read(file)
                if arm==ARMS[0]:face=q
                compare_record(q,prefix,face,r,state,arm)
                assert q['seed']==100 and q['handback']==h
                assert q['slots']==sample_before(r['h'])
                assert all(q['decision'][k]==pick[k] for k in ('angle','sector'))
                assert q['decision']['arm']==active and q['decision']['frame']==h
                assert q['decision']['slots']==(q['slots'] if active=='history' else [])
                actual=text(r['actions']+extra(r['side'],state)+q['actions'])
                assert len(actual)==len(q['xyz'])-1==h+len(q['actions'])<=500
                path=w.replay(ep,actual,q)
                assert abs(w.geodesic(path[h])-r['goal_dist'])<.01
                forward=int(q['actions'][0]==1)
                short=[project(x,ep['reference_path']) for x in q['xyz'][h+1:h+17]]
                progress=int((q['success'] and len(q['actions'])<=16) or
                           any(dist<=1 and length-r['sh']>=1 for dist,length in short))
                row['capped']|=int(len(actual)==500)
                row.update({tag:q['success'],tag+'_spl':q['spl'],tag+'_forward':forward,
                    tag+'_steps':len(actual),tag+'_progress16':progress})
                trials.append(dict(base,state=state,angle=pick['angle'],arm=arm,selected=int(arm==active),
                             success=q['success'],spl=q['spl'],elapsed=q['elapsed'],since_takeover=q['since_takeover'],
                             first=''.join(k[0].upper() for k in q['initial']),steps=len(actual),
                             forward=forward,progress16=progress,ended_stop=int(actual.endswith('S'))))
                group[arm]=q
            for name in LABELS:
                a=pick[name] if name not in ARMS else name
                cond.update({name:group[a]['success'],name+'_spl':group[a]['spl'],name+'_arm':a})
            cond['since_takeover']=group[active]['since_takeover']
            cond['elapsed']=group[active]['elapsed']
            detail.append(cond)
        for name in LABELS:
            for sfx in ('','_spl'):
                row[name+sfx]=mean(c[name+sfx] for c in detail[-2:])
        pairs.append(row)
    assert (len(pairs),len(detail),len(trials))==(63,126,378)
    return pairs,detail,trials


def interaction(rows,arm='history',base='original'):
    records=[]
    for row in rows:
        item={'scene':row['scene']}
        for st in STATES:
            for s in ('','_spl'):
                item[st+s]=row[st+'_'+arm+s]-row[st+'_'+base+s]
        records.append(item)
    return cross.crossover(records,*STATES)


def summary(rows,conditions,trials):
    assert len(conditions)==2*len(rows)==len(trials)//3
    diffs={k:cross.crossover(rows,'chosen',k) for k in LABELS if k!='chosen'}
    by_angle={}
    for st in STATES:
        local=[r for r in conditions if r['state']==st]
        by_angle[st]=dict(n=len(local),sectors=Counter(r['sector'] for r in local),
                choices=Counter(r['policy'] for r in local),scores={k:describe(local,k) for k in LABELS},
                first_forward={k:sum(r[st+'_'+k+'_forward'] for r in rows) for k in ARMS},
                progress16={k:sum(r[st+'_'+k+'_progress16'] for r in rows) for k in ARMS})
    return dict(n=len(rows),native=describe(rows,'native'),main=interaction(rows),
            repeat_interaction=interaction(rows,'repeat'),content=interaction(rows,'history','repeat'),
            capped=sum(r['capped'] for r in rows),arms_at_500=sum(a['steps']==500 for a in trials),
            arms_at_500_without_stop=sum(a['steps']==500 and not a['ended_stop'] for a in trials),
            angles=by_angle,
            scores={k:describe(conditions,k) for k in LABELS},paired=diffs,
            holm={p:holm({a:diffs[a][p] for a in ARMS}) for p in ('p_episode','p_scene')},
            agree_pooled=sum(v['policy']==v['pooled_arm'] for v in conditions),
            agree_manual=sum(v['policy']==v['fixed_rule_arm'] for v in conditions),
            switch=sum(a['policy']!=b['policy'] for a,b in zip(conditions[::2],conditions[1::2])),
            cost=dict(replayed=sum(v['elapsed'] for v in trials),external=sum(v['moves'] for v in trials),
                      all_from_takeover=sum(v['since_takeover'] for v in trials),
                      selected_from_takeover=sum(v['since_takeover'] for v in conditions)))


def main():
    rr,detail,trials=collect()
    out=summary(rr,detail,trials)
    table(HERE/'paired.csv',rr)
    table(HERE/'conditions.csv',detail)
    table(HERE/'arms.csv',trials)
    dump(HERE/'summary.json',out)
    print('native',compact(out['native']),'main',out['main'])
    for label,item in out['angles'].items():
        print(label,item['sectors'],*(str(a)+' '+compact(item['scores'][a]) for a in LABELS))
    print('choices',out['switch'],'switches',out['holm'])


if __name__=='__main__':main()
