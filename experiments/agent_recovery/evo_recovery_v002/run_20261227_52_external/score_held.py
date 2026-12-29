"""Task-weighted estimates for both pre-specified cohorts after all six arms finish."""
from collections import Counter
from statistics import mean
from held_positions import (HERE,BASE,OUT,STAGES,read,digest,verify,scenarios,native,
                            baseline,table,Walker,YAW,ARMS)
from score_interface import summary,holm,LABELS
from paired import compact,dump,project
from core.evo_handoff.stream import sample_before


def collect(stage,records,labels,checksum):
    picked={(q['eid'],q['state']):q for q in labels}
    rows,detail,trials=[],[],[]
    tasks=scenarios(stage)
    walker=Walker(HERE.parents[3])
    for r in records:
        e=r['eid']
        ep=tasks[e]
        folder=OUT/stage/'episodes'/('episode-'+e)
        s=read(folder/'scored.json')
        assert s['seal']==checksum and (s['eid'],s['seed'],s['stage'])==(e,100,stage)
        assert s['utc']>=read(OUT/'published.json')['utc']
        assert digest(native(stage,e))==r['sha']
        original=baseline(stage,r,ep)
        assert original['actions'].startswith(''.join('SFLR'[a] for a in r['actions'][:r['t']]))
        h=r['h']+6
        base=dict(eid=e,seed=100,scene=r['scene'],src=stage,native=original['success'],native_spl=original['spl'],
                  t=r['t'],handback=h,takeovers=1,moves=h-r['t'],total_moves=h-r['t'],
                  sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        row=dict(base,capped=0,retries=len(list(folder.glob('failure-*.json'))))
        assert set(s['hashes'])==set(s['order']) and len(s['order'])==6
        for j,v in enumerate(YAW):
            q=picked[e,v]
            assert s['order'][3*j]==v+'_'+q['chosen']
            cond=dict(base,state=v,sector=q['sector'],angle=q['angle'],policy=q['chosen'])
            same={}
            for a in ARMS:
                name=v+'_'+a
                f=folder/(name+'.json')
                assert s['hashes'][name]==digest(f)
                p=read(f)
                assert (p['arm'],p['state'],p['episode_id'],p['scene'],p['seed'])==(a,v,e,r['scene'],100)
                assert (p['angle'],p['sector'],p['handback'])==(q['angle'],q['sector'],h)
                assert p['moves']==base['moves'] and p['success']==s['success'][name]
                if j==0 and a=='original':ref=p
                if a=='original':point,through=p['point'],p['through_turns']
                assert p['point']==point and p['through_turns']==through
                assert p['point']['rng']==ref['point']['rng'] and p['slots']==sample_before(r['h'])
                assert p['xyz'][:h+1]==ref['xyz'][:h+1]
                assert all(p[k]==ref[k] for k in ('before','slots','hashes','before_turns'))
                actual=''.join('SFLR'[k] for k in r['actions'][:r['t']])+p['correction']
                actual+=''.join('SFLR'[k] for k in p['actions'])
                assert len(actual)==h+len(p['actions'])<=500
                path=walker.replay(ep,actual,p)
                assert abs(walker.geodesic(path[h])-r['goal_dist'])<.01
                same[a]=p
                loc=[project(y,ep['reference_path']) for y in p['xyz'][h+1:h+17]]
                turn=next((x for x in p['initial'] if x in ('left','right')),None)
                actual_turn='right' if r['side']==2 else 'left'
                row['capped']|=int(len(actual)==500)
                row.update({name:p['success'],name+'_spl':p['spl'],name+'_steps':len(actual),
                    name+'_forward':int(p['actions'][0]==1),name+'_correct_turn':int(turn==actual_turn) if j else None,
                    name+'_progress16':int((p['success'] and len(p['actions'])<=16) or
                            any(d<=1 and u-r['sh']>=1 for d,u in loc)),name+'_off16':int(any(d>1 for d,_ in loc))})
                trials.append(dict(base,state=v,arm=a,selected=int(a==q['chosen']),angle=q['angle'],
                      success=p['success'],spl=p['spl'],elapsed=p['elapsed'],since_takeover=p['since_takeover'],
                      first=''.join(x[0].upper() for x in p['initial']),steps=len(actual)))
            for a,b in [('history','original'),('history','repeat'),('repeat','original')]:
                for suffix in ('','_spl'):
                    row[v+'_'+a+'_minus_'+b+suffix]=row[v+'_'+a+suffix]-row[v+'_'+b+suffix]
            for name in LABELS:
                arm=name if name in ARMS else q[name]
                cond.update({name:same[arm]['success'],name+'_spl':same[arm]['spl'],name+'_arm':arm})
            cond['since_takeover']=same[q['chosen']]['since_takeover']
            cond['elapsed']=same[q['chosen']]['elapsed']
            detail.append(cond)
        for name in LABELS:
            for suffix in ('','_spl'):row[name+suffix]=mean(x[name+suffix] for x in detail[-2:])
        rows.append(row)
    assert len(rows)==len(records) and len(detail)==2*len(rows) and len(trials)==6*len(rows)
    return rows,detail,trials


def adjust(results):
    pvalues={}
    for level in ('p_scene','p_episode'):
        interactions={}
        decisions={}
        for stage,q in results.items():
            if not q['n']:continue
            interactions[stage]=q['mechanism']['history_minus_original'][level]
            for a in ARMS:decisions[stage+'/'+a]=q['paired'][a][level]
        pvalues[level]=dict(mechanism=holm(interactions),choice=holm(decisions))
    return pvalues


def main():
    checksum=digest(OUT/'seal.json')
    all_data={st:verify(st,checksum) for st in STAGES}
    for stage,(rr,_) in all_data.items():
        if not rr:continue
        assert read(OUT/stage/'launch.json')['protocol']['seal']==checksum
        for r in rr:
            assert (OUT/stage/'episodes'/('episode-'+r['eid'])/'scored.json').exists(),'Await both cohorts'
    results={}
    for stage,(rr,choices) in all_data.items():
        if not rr:
            results[stage]=dict(n=0)
            continue
        rows,details,trials=collect(stage,rr,choices,checksum)
        results[stage]=d=summary(rows,details)
        del d['holm']
        kept={r['eid'] for r in rows if not r['capped']}
        d['uncapped']=summary([r for r in rows if r['eid'] in kept],[q for q in details if q['eid'] in kept]) if kept else dict(n=0)
        if kept:del d['uncapped']['holm']
        d['cost']=dict(all_trials=len(trials),seconds=sum(x['elapsed'] for x in trials),
                       total_external_across_trials=sum(x['moves'] for x in trials),
                       selected_moves=sum(x['moves'] for x in details),retries=sum(r['retries'] for r in rows))
        for name,data in [('paired',rows),('choices',details),('arms',trials)]:
            table(HERE/(stage+'_'+name+'.csv'),data)
        print(stage,compact(d['native']),*(a+' '+compact(v) for a,v in d['scores'].items()))
        print(d['mechanism']['history_minus_original'])
    results['adjusted']=adjust(results)
    print('families',results['adjusted'])
    dump(HERE/'summary.json',results)


if __name__=='__main__':main()
