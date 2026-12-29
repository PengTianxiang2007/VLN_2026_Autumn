"""Unmask after all commitments and controls. Replicate decisions from the released feedback stream."""
from argparse import ArgumentParser
from collections import Counter
import gzip
import json
import sys
from collect import (ROOT,BASE,TEST,OUT,HERE,STAGES,path,cases,checkpoint,signals,check_files,validate,read,
                     hash_json,digest,pooled,decisions,update,empty,feedback)
from prepare import ASSET
from paired import compare,describe,compact,table,dump
from geometry import Walker

LABELS=('native','live','always_new','if_queued','pooled')


def certify():
    bank=empty()
    assert bank==read(checkpoint(0))
    state=[bank]
    for k in range(4):
        if not checkpoint(k+1).is_file():break
        batch=[q for q in cases('train') if int(q['block'])==k]
        assert len(batch)==95 and all((path('train',q['eid'])/'scored.json').is_file() for q in batch)
        events=signals(batch)
        u=read(OUT/'train'/f'update{k+1}.json')
        assert u['signal']==hash_json(events) and u['before']==hash_json(bank)
        bank=update(bank,events)
        assert u['after']==hash_json(bank) and bank==read(checkpoint(k+1))
        assert u['policy']==decisions(bank) and u['pooled']==pooled(bank)
        print('G'+str(k+1),u['utc'],digest(checkpoint(k+1)),u['policy'],u['events'])
        state.append(bank)
    return state


def tasks(stage):
    if stage=='rxr':
        sys.path.insert(0,str(BASE/'run_20261226_24_rxr'))
        from split import db
        return db()
    name='train' if stage=='train' else 'val_unseen'
    with gzip.open(ASSET/f'r2r/{name}/{name}.json.gz') as f:
        return {str(ep['episode_id']):ep for ep in json.load(f)['episodes']}


def case(stage,r,ep,w,bank):
    e=r['eid']
    folder=path(stage,e)
    rec=read(folder/'scored.json')
    validate(r,bank,rec,stage)
    lock=read(folder/'commit.json')
    assert rec['seed']==100 and rec['eid']==e and lock==rec['lock'] and rec['stage']==stage
    assert ep['instruction']['instruction_text']==rec['instruction']
    train=stage=='train'
    chosen=lock['choice']
    disagreement=lock['disagree']
    different=chosen=='continue'
    options=rec['outcomes']
    if train:
        assert read(folder/'terminal.json')==feedback(lock,options[chosen]['success'])
        if different:options['stop']=read(folder/'reference/scored.json')
    else:
        assert not (folder/'terminal.json').exists() and not lock['flip']
    native=options['stop']
    assert native['actions']==lock['prefix']+('' if lock['reason']=='cap' else 'S')
    assert native['episode_id']==e and native['scene']==r['scene']
    t=lock['t']
    positions=w.replay(ep,native['actions'],native)
    g=w.geodesic(positions[t])
    if 'continue' in options:w.replay(ep,options['continue']['actions'],options['continue'])
    failures=[*folder.glob('failure-*.json'),*folder.glob('reference/failure-*.json')]
    row=dict(eid=e,seed=100,scene=r['scene'],block=r['block'],t=t,reason=lock['reason'],context=lock['context'],
             last_issued=lock['issued'],stop_source=lock['stop_source'],original_block=lock['original_block'],
             probe=lock['probe'],probe_source=lock['probe_source'],
             checked=int(lock['reason']=='checked'),disagree=int(disagreement),choice=chosen,flip=int(lock['flip']),
             at_goal=int(g<3.),goal_m=g,takeovers=int(different),moves=0,total_moves=0,
             since_takeover=rec['after_pause'] if different else None,checks_seconds=rec['inspect_seconds'],
             calls=rec['calls'],system_seconds=rec['live_seconds'],measured_seconds=rec['measured'],
             physical_steps=sum(q['steps'] for q in options.values()),replay_prefix_steps=(len(options)-1)*t,
             after_pause=rec['after_pause'],
             reference_seconds=native.get('total_seconds',0.),reset_seconds=rec['control_reset_seconds'],
             diagnostic_calls=rec['control_probe']+sum(q['extra_calls'] for a,q in options.items() if a!=chosen),
             actual_trials=len(options),technical_retries=len(failures),
             failure_seconds=sum(read(f)['seconds'] for f in failures),
             sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
    selections=dict(native='stop',live=chosen)
    if not train:
        selections.update(always_new='continue' if disagreement else 'stop',
            if_queued='continue' if disagreement and lock['context']=='queued' else 'stop',
            pooled=pooled(bank) if disagreement else 'stop')
        earlier=read(OUT.parent/TEST.name/stage/'episodes'/('episode-'+e)/'scored.json')
        ref=earlier['outcomes'][earlier['aliases'].get('native','native')]
        assert earlier['seed']==100 and rec['instruction']==earlier['instruction'] and ref['scene']==native['scene']
        row.update(previous_alarm=int(earlier['alarm']),same_native=int(native['actions']==ref['actions']))
        if row['same_native']:
            assert native['success']==ref['success'] and abs(native['spl']-ref['spl'])<1e-6
    for label,arm in selections.items():
        q=options[arm]
        row.update({label:q['success'],label+'_spl':q['spl'],label+'_steps':q['steps'],label+'_choice':arm,
                    label+'_continuation':q['actions'][t:],label+'_seconds':q['seconds']})
    return row


def statistics(g,training):
    d=dict(n=len(g))
    if not g:return d
    labels=LABELS[:2] if training else LABELS
    d['scores']={a:describe(g,a) for a in labels}
    d['rescued']=sum(r['live']>r['native'] for r in g)
    d['lost']=sum(r['live']<r['native'] for r in g)
    d['total']={k:sum(r[k] for r in g) for k in ('checked','disagree','takeovers','actual_trials','at_goal',
                 'technical_retries','failure_seconds','checks_seconds','system_seconds','measured_seconds',
                 'reference_seconds','reset_seconds','calls','diagnostic_calls','after_pause','live_steps',
                 'physical_steps','replay_prefix_steps')}
    d['reason']=Counter(r['reason'] for r in g)
    if not training:
        d['agreements']={a:sum(r[a+'_choice']==r['live_choice'] for r in g) for a in labels if a!='live'}
        d['comparisons']={a:compare(g,a,'live',ci=True) for a in labels if a!='live'}
        for tag in ('p_scene','p_episode'):
            m=0.
            for j,(p,k) in enumerate(sorted((d['comparisons'][k][tag],k) for k in ('native','always_new'))):
                m=max(m,min(1.,p*(2-j)))
                d['comparisons'][k][tag+'_holm']=m
    return d


def main(mode):
    states=certify()
    if mode=='updates':return
    assert len(states)==5
    train=mode=='train'
    stages=STAGES[:1] if train else STAGES[1:]
    assert all((path(stage,r['eid'])/'scored.json').is_file() for stage in stages for r in cases(stage))
    if train:
        assert all((p/'reference/scored.json').is_file() for p in (path('train',m['eid']) for m in cases('train'))
                   if read(p/'commit.json')['choice']=='continue')
    else:assert (TEST/'summary.json').is_file()
    all_rows=[]
    summary={}
    for stage in stages:
        launch=read(OUT/stage/'launch.json')['protocol']
        assert launch['seal']==check_files()[1] and launch['state']==states[0 if train else -1]
        data=tasks(stage)
        w=Walker(ROOT)
        if train:w.assets=ASSET/'evo_train'
        rows=[case(stage,r,data[r['eid']],w,states[int(r['block']) if train else -1]) for r in cases(stage)]
        all_rows.extend(rows)
        groups={'all':rows,'disagree':[r for r in rows if r['disagree']]}
        groups.update({c:[r for r in groups['disagree'] if r['context']==c] for c in ('current','queued')})
        if train:
            groups.update({'block'+str(k):[r for r in rows if int(r['block'])==k] for k in range(4)})
        else:
            groups.update({f'previous_alarm_{x}':[r for r in rows if r['same_native'] and r['previous_alarm']==x]
                           for x in (0,1)})
            groups['mismatch']=[r for r in rows if not r['same_native']]
        info=summary[stage]={k:statistics(v,train) for k,v in groups.items()}
        print(stage,'disagree',len(groups['disagree']),*(k+' '+compact(s) for k,s in info['all']['scores'].items()))
    table(HERE/(mode+'.csv' if not train else 'train_results.csv'),all_rows)
    dump(HERE/(mode+'_summary.json'),summary)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('updates','train','eval'))
    main(p.parse_args().mode)
