"""After all held-out results exist, compare the fixed #56 table to the fixed #35 table."""
from collections import Counter
import csv
from pathlib import Path

from transfer import ASSIGN,RESULT,HERE,ROOT,OUT,manifest,read,hash_json,digest,state,fixed,folder
from core.evo_turnback.controller import action
from paired import compare,compact,describe,table,dump
from audit_exploration import sources


def branch(row,arm,s,actual):
    y=s['outcomes'][actual]
    e=row['eid']
    assert y['episode_id']==e and y['scene']==row['scene']
    assert y['steps']==len(y['actions'])<=500 and y['actions'].startswith(s['prefix_actions'])
    intervene=s['alarm'] and arm!='native'
    row.update({arm:y['success'],arm+'_spl':y['spl'],arm+'_moves':y['moves'],arm+'_steps':y['steps'],
        arm+'_takeovers':int(intervene),arm+'_elapsed':(s['decision_seconds']+y['elapsed']) if intervene else None,
        arm+'_plan':y.get('plan','A')})
    return y


def main():
    d=read(ASSIGN)
    assert d==manifest() and read(RESULT/'published.json')['sha']==digest(ASSIGN)
    assert (fixed.HERE/'summary.json').exists() and (HERE/'train_summary.json').exists()
    extra=[(s,e) for s,g in d['tasks'].items() for e,r in g.items() if r['source']=='fresh']
    assert all((folder(s,e)/'scored.json').exists() for s,e in extra)
    with (fixed.HERE/'paired.csv').open() as f:
        previous={(r['block'],r['eid']):r for r in csv.DictReader(f)}
    assert len(previous)==300
    if extra:
        from geometry import Walker
        w=Walker(ROOT)
        tasks=fixed.task_list()[0]
        long=fixed.db()
        for s in set(x[0] for x in extra):
            assert sources(RESULT/s)['decisions']==digest(ASSIGN)
    report={}
    data=[]
    for meta in fixed.rows():
        stage,e=meta['block'],meta['eid']
        old=previous[(stage,e)]
        item=d['tasks'][stage][e]
        s=read(fixed.folder(stage,e)/'scored.json')
        row=dict(meta,seed=100,theta=d['theta'],source=item['source'],allocated=item['plan'],
                 t=s['t'],b=s['b'],drift=0,additional_seconds=0.,retries=0,archives=0,
                 monitor_seconds=s['monitor_seconds'],sol_full=None,sol_full_spl=None,
                 sol_full_moves=None,sol_full_seconds=None)
        for a in ['live',*fixed.CONTROLS]:
            prior=branch(row,a,s,s['aliases'].get(a,a))
            assert float(old[a])==row[a] and float(old[a+'_spl'])==row[a+'_spl']
            assert old[a+'_plan']==row[a+'_plan']
        src=item['source']
        if src=='fresh':
            dest=folder(stage,e)
            v=read(dest/'scored.json')
            assert v['eid']==e and v['block']==stage and v['seed']==100 and v['angle']==d['theta']
            assert v['policy']==hash_json(read(state(4))) and (dest/v['archive']).is_file()
            assert len(v['outcomes'])==1 and not v['aliases']
            drift=[k for k in ('t','b','prefix','pending','rewind') if s.get(k)!=v.get(k)]
            y=branch(row,'explore',v,'live')
            ep=(long if stage=='rxr' else tasks)[e]
            assert v['instruction']==ep['instruction']['instruction_text']
            w.replay(ep,y['actions'],y)
            row.update(t=v['t'],b=v['b'],drift=int(bool(drift)),mismatch='|'.join(drift),
                additional_seconds=v['experiment_seconds'],monitor_seconds=v['monitor_seconds'],
                retries=len(list(dest.glob('failure-*.json'))),archives=len(list(dest.glob('events-*.tar.gz'))))
        else:
            assert src in s['outcomes']
            y=branch(row,'explore',s,src)
        row['h']=y['handback']
        assert row['drift'] or row['explore_plan']==item['plan']
        row['changed']=int(row['explore_plan']!=row['live_plan'])
        if not row['changed'] and not row['drift']:assert row['explore']==row['live'] and row['explore_spl']==row['live_spl']
        if d['theta']==60:assert src=='live'
        data.append(row)
    for stage in fixed.SPLITS:
        g=[r for r in data if r['block']==stage]
        assert len(g)==100
        details={a:describe(g,a) for a in ['explore','live','native','ninety']}
        pairs={a:compare(g,a,'explore',ci=True) for a in ['live','native','ninety']}
        report[stage]=dict(arms=details,comparison=pairs,sources=Counter(r['source'] for r in g),
            **{k:sum(r[k] for r in g) for k in ['drift','additional_seconds','retries','archives','changed',
                                               'explore_moves','explore_takeovers','live_moves','live_takeovers']})
        print(stage,*(a+' '+compact(v) for a,v in details.items()))
        print('vs #35',pairs['live']['win'],pairs['live']['loss'],pairs['live']['p_scene'],report[stage]['sources'])
    table(HERE/'paired.csv',data)
    dump(HERE/'summary.json',dict(theta=d['theta'],reference=60,matched=(d['theta']==60),**report))


if __name__=='__main__':main()
