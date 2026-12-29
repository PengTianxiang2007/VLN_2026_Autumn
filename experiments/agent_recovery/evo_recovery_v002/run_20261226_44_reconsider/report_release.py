"""Rebuild a trajectory of eight counts and audit deployment separately from exploration."""
from collections import Counter, defaultdict
from statistics import mean
import argparse
import sys
from learn_release import (HERE, OUT, ROOT, N, K, groups, rows, path, checkpoint, signals, read, digest,
                           hash_json, decisions, empty, update, explore, pooled, CONTEXTS)
from scripts.evo_reconsider import verify, feedback
sys.path[:0] = [str(HERE.parent), str(HERE.parent/'run_20261226_35_scenes')]
from report_train import sign_p
from paired import table, dump, describe, compact


def certify(strict=True):
    log = []
    bank = empty()
    assert bank == read(checkpoint(0))
    for k, ids in enumerate(groups()):
        if not checkpoint(k+1).exists():
            assert not strict, 'Training is incomplete'
            break
        obs = signals(k, ids)
        new = update(bank, obs)
        u = read(OUT/f'update{k+1}.json')
        assert u['before'] == hash_json(bank) and u['after'] == hash_json(new)
        assert new == read(checkpoint(k+1)) and u['log'] == hash_json(obs)
        assert (u['previous'], u['chosen'], u['pooled']) == (decisions(bank), decisions(new), pooled(new))
        assert u['events'] == Counter(v['context']+'/'+v['choice'] for v in obs)
        flat = {f'{c}_{a}_{f}':pair[i] for c,v in new.items() for a,pair in v.items()
                for i,f in enumerate(['success','count'])}
        log.append(dict(generation=k+1, n=N, observations=len(obs), **decisions(new), pooled=pooled(new),
                        **flat, utc=u['utc'], digest=digest(checkpoint(k+1))))
        bank = new
    if strict:
        assert len(log)==K and bank==update(empty(),[v for k,ids in enumerate(groups()) for v in signals(k,ids)])
    return log


def paired_row(meta):
    k,e = int(meta['block']),meta['eid']
    folder = path(k,e)
    s = read(folder/'scored.json')
    bank = read(checkpoint(k))
    verify(s,bank,folder)
    assert (s['block'],s['eid'],s['flip']) == (k,e,explore(k,meta['scene'],e))
    y = s['outcomes']['live']
    assert y['scene']==meta['scene'] and read(folder/'terminal.json')==feedback(s)
    yes=True
    if s['alarm']:
        ctrl=read(folder/'control/scored.json')
        assert (ctrl['eid'],ctrl['seed'],ctrl['block'])==(e,100,k)
        assert ctrl['seal']==digest(checkpoint(K)) and ctrl['started']>=read(OUT/f'update{K}.json')['utc']
        a=ctrl['original']
        yes=(a['actions'][:s['t']]==s['prefix_actions'] and a['prefix']==s['prefix'] and a['pending']==s['pending'])
        assert a['matched']==yes and a['episode_id']==e and a['scene']==meta['scene']
    else:
        a=y
    return dict(meta,seed=100,matched=int(yes),t=s['t'],b=s['b'],h=y['handback'],context=s['context'],
        choice=s['choice'],reason=s['reason'],flipped=int(s['b'] is not None and s['flip']),plan=s['plan'],
        takeovers=int(s['alarm']),feasible=int(s['b'] is not None),moves=y['moves'],physical=int(y['moves']>0),
        handback_seconds=s['handback_seconds'],probe_stop_source=s['probe_stop_source'],expert_calls=s['expert_calls'],
        checks=len(s['checks']),monitor_seconds=s['monitor_seconds'],probe_seconds=s['probe_seconds'],
        counter_checks=int(s['counter'] is not None),counter_seconds=s['counter_seconds'],
        train_seconds=s['experiment_seconds'],control_seconds=a['elapsed'] if s['alarm'] else 0,
        reference_after_alarm=a.get('from_alarm'),steps=y['steps'],native=a['success'],native_spl=a['spl'],
        live=y['success'],live_spl=y['spl'],sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None,
        control_reuse=int(not s['alarm']),rerun_match=int(s['alarm'] and yes),rerun_unmatched=int(s['alarm'] and not yes),
        attempted_archives=len(list(folder.glob('events-*.tar.gz'))),retries=len(list(folder.glob('failure-*.json'))),
        control_retries=len(list((folder/'control').glob('failure-*.json'))))


def summarize(data):
    if not data:return dict(n=0)
    d = [r['live']-r['native'] for r in data]
    groups=defaultdict(int)
    for r,v in zip(data,d):groups[r['scene']]+=v
    info=dict(n=len(d),native=describe(data,'native'),live=describe(data,'live'),win=d.count(1),loss=d.count(-1),
        p_episode=sign_p(d),p_scene=sign_p(list(groups.values())),scenes=len(groups),delta_sr=mean(d),
        delta_spl=mean(r['live_spl']-r['native_spl'] for r in data),
        contexts=Counter(r['context'] for r in data if r['feasible']),
        reasons=Counter(r['reason'] for r in data if r['takeovers']))
    for k in ('matched','takeovers','feasible','physical','moves','flipped','checks','monitor_seconds','probe_seconds',
              'counter_checks','counter_seconds','train_seconds','control_seconds','control_reuse','rerun_match',
              'rerun_unmatched','attempted_archives','retries','control_retries'):
        info[k]=sum(r[k] for r in data)
    return info


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--updates',action='store_true')
    args=p.parse_args()
    log=certify(not args.updates)
    for row in log:print(row)
    if args.updates:return
    jobs=rows()
    assert all(not (path(int(r['block']),r['eid'])/'commit.json').exists()
        or (path(int(r['block']),r['eid'])/'control/scored.json').exists() for r in jobs),'Await controls'
    data=[paired_row(v) for v in jobs]
    info=dict(updates=log)
    for name in ['all','matched','rerun_unmatched']+[f'round{k}' for k in range(K)]:
        sub=[v for v in data if name=='all' or name=='round'+v['block'] or v.get(name)]
        q=info[name]=summarize(sub)
        if sub:print(name,compact(q['native']),compact(q['live']),q['takeovers'],q['physical'],q['rerun_unmatched'])
    table(HERE/'learning.csv',log)
    table(HERE/'paired.csv',data)
    dump(HERE/'summary.json',info)


if __name__=='__main__':main()
