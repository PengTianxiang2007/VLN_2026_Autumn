"""The frozen policy gets one live episode. All policy alternatives come from 36 after evaluation."""
from collections import Counter
from statistics import mean
import csv
import math

from locked import (HERE, OUT, ROOT, STATIC, SPLITS, REFS, MANIFEST, folder, rows, controls, train,
                    bank, digest, hash_json, read, pooled)
from scripts.evo_reconsider import verify
from score_frozen import geometry, route_stat
from paired import compare, describe, table, compact, dump, project
from geometry import Walker

EXTRA = ['manual','pooled']
ARMS = ['live'] + REFS


def adjust(contrasts, field):
    prev = 0.
    for i, (p, k) in enumerate(sorted((contrasts[k][field],k) for k in REFS)):
        prev = max(prev, min(1.,(len(REFS)-i)*p))
        contrasts[k][field+'_holm'] = prev


def resolve(episode, arm):
    return episode['outcomes'][episode['aliases'].get(arm,arm)]


def checks(a, b, actual):
    """Byte-level prefix and proposal checks. Also test agreement in the executed branch."""
    q = {'prefix_match': all(a[k] == b[k] for k in
         ('eid','seed','instruction','t','alarm','prefix_actions','prefix','b','rewind')),
         'pending_match': a.get('pending') == b.get('pending'),
         'monitor_match': a['checks'] == b['checks'],
         'probe_match': a.get('probe') == resolve(b,'clear').get('initial')}
    v = a['outcomes']['live']
    w = resolve(b,actual)
    q.update(handoff_match=all(v.get(k) == w.get(k) for k in ('initial','slots','moves','start_hash','handback')),
             plan_match=a['plan']==w.get('plan','A'), actions_match=v['actions']==w['actions'],
             outcome_match=v['success']==w['success'] and abs(v['spl']-w['spl']) < 1e-6)
    return {k:int(i) for k,i in q.items()}


def case(meta, policy, walker, ep, audit):
    stage,e = meta['block'],meta['eid']
    dest=folder(stage,e)
    s=read(dest/'scored.json')
    verify(s,policy,dest)
    assert (s['eid'],s['block'],s['flip'],s['instruction'])==(e,stage,False,ep['instruction']['instruction_text'])
    assert (dest/s['archive']).is_file() and not (dest/'terminal.json').exists()
    y=s['outcomes']['live']
    assert y['scene']==meta['scene']
    alt=read(controls.folder(stage,e)/'scored.json')
    assert alt['eid']==e and alt['seed']==100 and alt['block']==stage and alt['instruction']==s['instruction']
    key={'A':'native','D':'clear','V':'arrival'}[s['choice']]
    matched=checks(s,alt,key)
    strict=all(matched.values())
    physical=int(y['moves']>0)
    t=s['t']
    r=dict(meta,seed=100,t=t,b=s['b'],h=y['handback'],context=s['context'],reason=s['reason'],
           stop_source=s['probe_stop_source'],takeovers=int(s['alarm']),feasible=int(s['b'] is not None),
           choice=s['choice'],source=key,plan=s['plan'],physical=physical,moves=y['moves'],
           rotations=sum(y['actions'][t:y['handback']].count(z) for z in 'LR') if physical else 0,
           handback_seconds=s['handback_seconds'],steps=y['steps'],cap=int(y['steps']==500),
           expert_calls=s['expert_calls'],monitor_calls=len(s['checks']),monitor_seconds=s['monitor_seconds'],
           counter_calls=int(s['counter'] is not None),counter_seconds=s['counter_seconds'],
           probe_calls=int(s['alarm']),probe_seconds=s['probe_seconds'],decision_seconds=s['decision_seconds'],
           prefix_seconds=s['prefix_seconds'],experiment_seconds=s['experiment_seconds'],
           archives=len(list(dest.glob('events-*.tar.gz'))),retries=len(list(dest.glob('failure-*.json'))),
           live=y['success'],live_spl=y['spl'],matched=int(strict),**matched,
           sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
    facts,pos=geometry(walker,ep,s,y)
    r.update(facts)
    r['forward_moves']=r['moves']-r['rotations']
    r['dt']=project(pos[t],ep['reference_path'])[0] if s['alarm'] else None
    r['off']=int(s['alarm'] and r['dt']>1)
    for k in REFS:
        v=resolve(alt,k)
        assert v['episode_id']==e and v['scene']==meta['scene']
        assert v['success']==int(audit[k]) and v['spl']==float(audit[k+'_spl'])
        r.update({k:v['success'], k+'_spl':v['spl'], k+'_moves':v['moves'],
                  k+'_elapsed':audit[k+'_elapsed'], k+'_steps':v['steps']})
    if strict:
        if s['b'] is None:
            manual=pool='clear' if s['alarm'] else 'native'
        else:
            manual='arrival' if s['context']=='still' else 'clear'
            pool='arrival' if pooled(policy)=='V' else 'clear'
        for name,opt in [('manual',manual),('pooled',pool)]:
            r.update({name:r[opt],name+'_spl':r[opt+'_spl'],name+'_arm':opt,
                      name+'_moves':r[opt+'_moves'],name+'_agree':int(key==opt)})
        for f in ['returned','eligible','resume','event','entered','near','dh','goal','forward16','relapse']:
            r['arrival_'+f]=audit.get('arrival_'+f)
        if s['b'] is not None:
            r['fixed_V_returned']=int(audit['arrival_returned'])
            r['fixed_V_eligible']=int(audit['arrival_eligible'])
            r['V_minus_D']=r['arrival']-r['clear']
    return r


def contrasts(sample):
    if not sample:return {}
    result={k:compare(sample,k,'live',ci=True) for k in REFS}
    for k in REFS:result[k].update(route_stat(sample,k))
    for field in ['p_episode','p_scene']:adjust(result,field)
    return result


def outcomes(data):
    return {k:describe(data,k) for k in ARMS}


def describe_stage(data):
    exact=[r for r in data if r['matched']]
    feasible=[r for r in exact if r['feasible']]
    phys=[r for r in data if r['physical']]
    alerts=[r for r in data if r['takeovers']]
    ok=[r for r in phys if r['eligible']]
    equal=[r for r in feasible if r['fixed_V_eligible']]
    unmatched_ids=[r['eid'] for r in data if not r['matched']]
    out=dict(n=len(data),all=outcomes(data),comparisons=contrasts(data),strict=outcomes(exact),
             paired=contrasts(exact) if unmatched_ids else None,unmatched=unmatched_ids,
             mismatches={k:sum(not r[k] for r in data) for k in data[0] if k.endswith('_match')},
             decisions=Counter(r['choice'] for r in data),reasons=Counter(r['reason'] for r in alerts),
             stop_sources=Counter(r['stop_source'] or 'other' for r in alerts if r['reason']=='stop'),
             feasible=outcomes(feasible),fixed_V_returned_nonterminal=outcomes(equal),selected_returned=describe(ok,'live'))
    out['alternatives']={k:dict(outcome=describe(exact,k),compare=compare(exact,k,'live',ci=True),
       same_choice=sum(r[k+'_agree'] for r in exact),moves=sum(r[k+'_moves'] for r in exact)) for k in EXTRA}
    out['cells']={}
    for key in ['cleared','still','stop','scored','identical','explicit_pass','explicit_fail']:
        sample=[r for r in feasible if r['context']==key or r['reason']==key or
                r['reason']=='scored' and key==('explicit_pass' if r['context']=='cleared' else 'explicit_fail')]
        out['cells'][key]=dict(n=len(sample),outcomes=outcomes(sample),physical=sum(r['physical'] for r in sample),
              value_of_rewind=compare(sample,'clear','arrival') if sample else None)
    out['cost']={k:sum(r[k] for r in data) for k in ('matched','takeovers','feasible','moves','forward_moves','rotations',
        'off','physical','steps','cap','expert_calls','monitor_calls','monitor_seconds','counter_calls','counter_seconds',
        'probe_calls','probe_seconds','decision_seconds','prefix_seconds','experiment_seconds','retries','archives')}
    out['cost'].update(mean_handback_seconds=mean(r['handback_seconds'] for r in alerts) if alerts else None,
                       total_handback_seconds=sum(r['handback_seconds'] for r in alerts),
                       returned=sum(r['returned'] for r in phys),eligible=len(ok),
                       at_anchor=sum(r['error']<=.5 for r in phys),near_goal=sum(r['goal']<3 for r in phys),
                       still_off=sum(r['dh']>1 for r in phys),physical_off=sum(r['off'] for r in phys))
    out['after_return']={k:sum(r[k] for r in ok) for k in
                  ('resume','forward16','near','entered','entered_from_outside','relapse','short_success')}
    out['after_return'].update(n=len(ok), starts_far=sum(r['starts_far'] for r in ok))
    out['rescued']=[r['eid'] for r in data if r['live']>r['native']]
    out['hurt']=[r['eid'] for r in data if r['live']<r['native']]
    out['strict_rescued']=[r['eid'] for r in exact if r['live']>r['native']]
    out['strict_hurt']=[r['eid'] for r in exact if r['live']<r['native']]
    out['matched_n']=len(exact)
    out['strict_agreement_conditions']=['proposal','prefix','decision','execution','score']
    out['confirmatory']=data[0]['block']=='r2r'
    return out


def main():
    meta=rows()
    assert all((folder(q['block'],q['eid'])/'scored.json').is_file() for q in meta),'Await 300 tests'
    assert (STATIC/'summary.json').exists() and (STATIC/'paired.csv').exists(),'Audit 36 first'
    policy=bank(audit=True)
    seal=digest(train.checkpoint(train.K))
    snaps=[]
    for stage in SPLITS:
        reg=read(OUT/stage/'launch.json')
        p=reg['protocol']
        assert (p['seal'],p['policy'],p['manifest'],p['seed'],p['controls'])==(seal,hash_json(policy),MANIFEST,100,None)
        assert p['episodes']==[v['eid'] for v in meta if v['block']==stage]
        upstream=read(controls.OUT/stage/'launch.json')
        assert p['source']==upstream['protocol']['source']
        for filename,signature in reg['snapshot'].items():
            assert signature==digest(ROOT/filename)
            if filename in upstream['snapshot']:assert signature==upstream['snapshot'][filename]
        snaps.append(reg['snapshot'])
    assert all(s==snaps[0] for s in snaps)
    with (STATIC/'paired.csv').open() as f:audit={(r['block'],r['eid']):r for r in csv.DictReader(f)}
    assert len(audit)==300
    walker=Walker(ROOT)
    r2r,rxr=controls.task_list()[0],controls.db()
    data=[case(q,policy,walker,(rxr if q['block']=='rxr' else r2r)[q['eid']],audit[q['block'],q['eid']])
          for q in meta]
    info=dict(seal=seal,decisions=train.decisions(policy),pooled=pooled(policy))
    for stage in SPLITS:
        stage_info=info[stage]=describe_stage([r for r in data if r['block']==stage])
        print(stage,*(k+' '+compact(stage_info['all'][k]) for k in ARMS))
        print('Unmatched',stage_info['unmatched'],'cost',stage_info['cost'])
    table(HERE/'paired.csv',data)
    dump(HERE/'summary.json',info)


if __name__=='__main__':main()
