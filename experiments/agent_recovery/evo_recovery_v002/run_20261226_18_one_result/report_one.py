"""Read all controls for evaluation only *after* the two one-feedback banks are frozen."""
from collections import Counter
from statistics import mean
from masked import (HERE,OUT,STAGES,groups,path,read,act,opportunities,restore,
                    checkpoint,hash_json)
from paired import compare,describe,compact,dump,table

CHANNELS=('local','terminal')
LABELS=['native','local','terminal','cold','warm','best','paired_policy']


def evaluate(s,banks,baseline):
    labels=s['available']
    ctx,options=opportunities(labels)
    chosen={k:act(banks[k],labels) for k in CHANNELS}
    chosen.update(native='A',cold=options[0],warm=options[1],best=options[baseline],paired_policy=s['choice'])
    local=s['outcomes'][chosen['local']]
    e=s['eid']
    row=dict(eid=e,seed=s['seed'],scene=local['scene'],block=s['block'],context=ctx,
             changed=int(chosen['local']!=options[0]),takeovers=int(chosen['local']!='A'),
             moves=local['moves'],steps=local['steps'],handback=local['handback'],feedback=local['feedback'],
             trial_seconds=local['elapsed'],verify_s=local['verify_seconds'],checks=len(s['checks']),
             reviews=len(local['checks']),calls=s['calls']+local['extra_calls'],
             seconds_measured=s.get('decision_seconds',0.)+local['elapsed'] if chosen['local']!='A' else None,
             sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
    for k,a in chosen.items():
        v=s['outcomes'][a]
        row[k]=v['success']
        row[k+'_spl']=v['spl']
        row[k+'_arm']=a
        row[k+'_moves']=v['moves']
    assert row['cold_moves']==row['warm_moves']==row['moves']
    one,two=(s['outcomes'][a] for a in options)
    assert one['handback']==two['handback'] and one['command']==two['command']
    if ctx:assert one['actions'][:one['handback']]==two['actions'][:two['handback']]
    return row


def summary(rows):
    info=dict(n=len(rows),contexts=Counter(v['context'] or 'none' for v in rows),
              actions=Counter(v['local_arm'] for v in rows),feedback=Counter(v['feedback'] for v in rows))
    for k in LABELS:
        info[k]=describe(rows,k)
        if k!='local':info['vs_'+k]=compare(rows,k,'local',ci=k in ('native','cold','best'))
    info['terminal_vs_cold']=compare(rows,'cold','terminal',ci=True)
    info['terminal_vs_best']=compare(rows,'best','terminal',ci=True)
    for ctx in ('stay','return'):
        active=[r for r in rows if r['context']==ctx]
        info[ctx]=compare(active,'cold','warm',ci=True)
    for k in ('changed','takeovers','moves','steps','verify_s','reviews','checks','calls'):
        info[k]=dict(total=sum(r[k] for r in rows),mean=mean(r[k] for r in rows))
    return info


def main():
    blocks=groups()
    if not all((OUT/s/'published.json').is_file() for s in CHANNELS):
        print('No G2. No validation results read.')
        return
    banks={s:read(checkpoint(2,s)) for s in CHANNELS}
    for ch,bank in banks.items():
        assert hash_json(bank)==read(OUT/ch/'published.json')['policy']
        assert bank==read(HERE/f'{ch}_frozen.json')['counts']
    dev=[read(path(k,e)/'scored.json') for k in range(2) for e in blocks[k]]
    cost={}
    wins=[0,0]
    for s in dev:
        options=opportunities(s['available'])[1]
        for i,name in enumerate(options):wins[i]+=s['outcomes'][name]['success']
    fixed=int(wins[1]>wins[0])
    for ch in CHANNELS:
        path_obs=[]
        for k in range(2):
            bank=read(checkpoint(k,ch))
            for i,e in enumerate(blocks[k]):
                s=read(path(k,e)/'scored.json')
                a=read(OUT/ch/'assigned'/('stage%d-%03d.json'%(k,i)))
                assert a['assigned']==act(bank,s['available'],stage=k,index=i) and a['eid']==e
                v=s['outcomes'][a['assigned']]
                path_obs.append(dict(eid=e,seed=100,scene=v['scene'],block=s['block'],choice=a['assigned'],
                    native=s['outcomes']['A']['success'],native_spl=s['outcomes']['A']['spl'],
                    actual=v['success'],actual_spl=v['spl'],steps=v['steps'],moves=v['moves'],
                    monitor=len(s['checks']),checks=len(v['checks']),calls=s['calls']+v['extra_calls']))
        cost[ch]=dict(n=len(path_obs),vs_native=compare(path_obs,'native','actual'),
                      counts=Counter(v['choice'] for v in path_obs),
                      **{k:sum(v[k] for v in path_obs) for k in ('moves','steps','monitor','checks','calls')})
        table(HERE/(ch+'_development.csv'),path_obs)
    result=dict(prior_best=('cold','warm')[fixed],development_wins=wins,development=cost,
                policies={ch:{ctx:restore(b,ctx) for ctx in ('stay','return')} for ch,b in banks.items()})
    for group,stages in [('open',[2]),('paired_transfer',[3,4])]:
        cohort=[(k,e,path(k,e)/'scored.json') for k in stages for e in blocks[k]]
        if not all(f.is_file() for _,_,f in cohort):
            print(group,'locked')
            continue
        rows=[]
        for k,e,f in cohort:
            s=read(f)
            assert (s['eid'],s['block'],s['seed'])==(e,STAGES[k],100)
            rows.append(evaluate(s,banks,fixed))
        record=result[group]=summary(rows)
        if group=='paired_transfer':
            for key in ('p_episode','p_scene'):
                order=sorted((record['vs_'+k][key],k) for k in ('cold','best'))
                prev=0.
                for i,(v,k) in enumerate(order):
                    prev=max(prev,min(1.,(2-i)*v))
                    record['vs_'+k][key+'_holm']=prev
            for k in stages:result[STAGES[k]]=summary([r for r in rows if r['block']==STAGES[k]])
        table(HERE/(group+'.csv'),rows)
        print(group,*(k+' '+compact(record[k]) for k in LABELS),'changed',record['changed']['total'])
    dump((HERE if 'open' in result and 'paired_transfer' in result else OUT)/'summary.json',result)


if __name__=='__main__':main()
