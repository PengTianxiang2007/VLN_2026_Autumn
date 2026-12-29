"""Score the sealed two-retry diagnostic only after execution and the frozen single-run audit."""
from collections import Counter
import math
from statistics import mean

from retry import (HERE, ROOT, OUT, STAGES, POLICIES, fixed, controls, folder, allocation,
                   state, signals, read, digest, signature, empty, update, feedback, hash_json, threshold)
from core.evo_handoff.stream import sample_before
from core.evo_turnback.controller import action
from geometry import Walker
from paired import dump, table, describe, compare, compact

COST = ('steps', 'moves', 'takeovers', 'calls', 'metres', 'seconds')
TYPES = ('pass0', *POLICIES)


def earliest(trials):
    """Only the first successful attempt counts. A later shortcut cannot improve SPL."""
    assert 1 <= len(trials) <= 3
    stop = next((k for k, v in enumerate(trials) if v['success']), len(trials)-1)
    seen = trials[:stop+1]
    last = seen[-1]
    totals = {key: sum(v[key] for v in seen) for key in COST}
    for key in COST:
        totals['scheduled_'+key] = sum(v[key] for v in trials)
        totals['post_success_'+key] = sum(v[key] for v in trials[stop+1:])
    totals['scheduled_tries'] = len(trials)
    totals['post_success_tries'] = len(trials)-len(seen)
    dist = last['start_m']
    assert dist > 0 and all(abs(v['start_m'] - dist) < 1e-4 for v in trials)
    return dict(success=last['success'], spl=last['spl'], tries=len(seen),
                at=(stop if last['success'] else -1),
                cost_spl=last['success']*dist/max(dist, totals['metres']), **totals)


def trial_schedule(rounds, name, last, sensitivity=False):
    # Every policy shares its real first trial. When using the secondary mask,
    # the live first-retry result alone determines everyone's second chance.
    trials = [rounds[0]['live']]
    if name == 'pass0' or trials[0]['success']:
        return trials
    for step in range(1, last+1):
        if step == 2 and sensitivity and rounds[1]['live']['success']:
            break
        trials.append(rounds[step][POLICIES[name][step-1]])
    return trials


def hold(row):
    return hash_json([row.get(x) for x in
           ('t','prefix','prefix_actions','alarm','b','rewind','pending')])


def trace(q):
    return hash_json([q.get(k) for k in ('actions','initial','start_hash','steps','handback','moves')])


def pick(row, arm):
    return row['outcomes'][row['aliases'].get(arm, arm)]


def verify_round(dest, k, ids):
    bank = read(state(dest, k))
    if k == 0:
        assert bank == empty()
    if k == 2:
        return
    obs = signals(dest, k, ids)
    new = update(bank, obs)
    p = read(dest / f'update{k+1}.json')
    assert p['n'] == len(ids) and p['generation'] == k+1
    assert (p['before'], p['after']) == (hash_json(bank), hash_json(new))
    assert new == read(state(dest, k+1)) and p['angle'] == threshold(new)
    assert p['events'] == Counter(v for _,v in obs) and p['trace'] == hash_json(obs)
    mask = read(dest / f'F{k}.json')
    assert mask['state'] == digest(state(dest, k+1)) and mask['n'] == len(ids)
    assert p['utc'] <= mask['utc']
    assert mask['eids'] == [e for e in ids if not read(folder(dest,k,e)/'scored.json')['outcomes']['live']['success']]


def audit_round(dest, meta, k, ep, walker, costs, arm_rows):
    e = meta['eid']
    path = folder(dest, k, e)
    s = read(path / 'scored.json')
    bank = read(state(dest, k))
    assert (s['seed'],s['budget'],s['eid'],s['block']) == (100,500,e,k)
    assert s['instruction'] == ep['instruction']['instruction_text']
    assert (s['angle'],s['policy']) == (threshold(bank),hash_json(bank))
    assert list(s['outcomes'])[0] == 'live'
    assert read(path / 'actions_only.json') == feedback(s) and (path / s['archive']).is_file()
    assert len(s['prefix_actions']) == s['t'] and s['alarm'] == (path/'commit.json').exists()
    if k:
        assert s['started'] >= read(dest / f'F{k-1}.json')['utc']
    if k < 2:
        assert s['ended'] <= read(dest / f'update{k+1}.json')['utc']
    if s['alarm']:
        commit = read(path / 'commit.json')
        assert commit['whole'] == s['rewind'] and s['t'] == s['checks'][-1]['t']
        assert all(commit[a] == s[a] for a in ('t','b','policy','plan','prefix','pending'))
    for i,check in enumerate(s['checks']):
        risk = mean(u['score'] for u in s['checks'][max(0,i-2):i+1])
        assert abs(risk-check['risk']) < 1e-6 and (risk>2.54) == check['alarm'] == (s['alarm'] and i==len(s['checks'])-1)
    npre = s['expert_calls'] - sum(q.get('calls',0) for q in s['outcomes'].values())
    assert npre >= 0
    names = dict(live=s['angle'], **(controls(dest,k) or {}))
    assert set(names) == set(s['outcomes']) | set(s['aliases'])
    plans, measures, data = {}, {}, {}
    for a,rule in names.items():
        ref = s['aliases'].get(a,a)
        q = pick(s,a)
        plan = action(s['rewind'], rule) if s['alarm'] else 'A'
        assert plans.setdefault(plan,a) == ref and q.get('plan','A') == plan
        assert q['scene'] == meta['scene'] and q['episode_id'] == e
        assert len(q['actions']) == q['steps'] <= 500 and q['actions'].startswith(s['prefix_actions'])
        if s['alarm']:
            assert s['t']+q['moves'] == q['handback'] < q['steps']
        if plan not in ('A','D'):
            assert q['slots'] == sample_before(s['b']) and q['moves'] == len(plan)
            assert q['actions'][s['t']:q['handback']] == plan
        else:
            assert q['moves'] == 0
        if ref not in measures:
            xyz = walker.replay(ep, q['actions'], q)
            measures[ref] = (walker.geodesic(xyz[0]),sum(math.dist(x,y) for x,y in zip(xyz,xyz[1:])))
        initial,metres = measures[ref]
        takeover = int(s['alarm'] and plan != 'A')
        # Seconds per policy are measured chunks of the shared experiment,
        # excluding prefix replay and unused branches. The recorded wall cost below includes both.
        rec = data[a] = dict(success=q['success'],spl=q['spl'],steps=q['steps'],moves=q['moves'],
                takeovers=takeover,calls=npre+q.get('calls',0),metres=metres,start_m=initial,
                seconds=s['prefix_seconds']+s['decision_seconds']*takeover+q['elapsed'],
                intervention_s=s['decision_seconds']+q['elapsed'] if takeover else None,
                command=plan,trace=trace(q),prefix=hold(s),ref=ref,rule=rule,
                alarm=int(s['alarm']),t=s['t'],b=s['b'],live_theta=s['angle'])
        arm_rows.append(dict(meta,k=k,arm=a,command_hash=meta['command'],**rec))
    assert len(plans) == len(measures) == len(s['outcomes'])
    if k == 1:
        assert data['frozen'] == data['live']
    costs.append(dict(meta,k=k,branches=len(measures),aliases=len(s['aliases']),
                 steps=sum(v['steps'] for v in s['outcomes'].values()),calls=s['expert_calls'],
                 external=sum(v['moves'] for v in s['outcomes'].values()),prefix_replayed=(len(measures)-1)*s['t'],
                 monitor_seconds=s['monitor_seconds'],measured_seconds=s['experiment_seconds'],
                 after_alarm=sum(v['steps']-s['t'] for v in s['outcomes'].values()),
                 failure_seconds=sum(read(v)['seconds'] for v in path.glob('failure-*.json')),
                 technical_failures=len(list(path.glob('failure-*.json')))))
    return data


def paired_episode(meta, trials, native, last=2, sensitivity=False):
    row = dict(meta, seed=100, sol_full=None, sol_full_spl=None)
    reference = pick(native,'native')
    row.update(original=reference['success'],original_spl=reference['spl'],
               aligned_to_36=int(hold(native)==trials[0]['live']['prefix']),
               first_equals_36=int(trace(pick(native,'initial'))==trials[0]['live']['trace']))
    for a in TYPES:
        values = earliest(trial_schedule(trials,a,last,sensitivity))
        row[a] = values.pop('success')
        for key,v in values.items():
            row[a+'_'+key] = v
    if len(trials)>1:
        import_ref = trials[0]['live']
        row.update(f0=1,f1=int(not trials[1]['live']['success']),
            retry1_changed=int(trials[1]['live']['command']!=trials[1]['initial']['command']),
            retry2_changed=int(trials[2]['live']['command']!=trials[2]['frozen']['command']))
        for k in (1,2):
            data = trials[k]
            row[f'prefix{k}'] = int(import_ref['prefix']==data['initial']['prefix'])
            row[f'trace{k}'] = int(import_ref['trace']==data['initial']['trace'])
        row['frozen_repeat'] = int(trials[1]['live']['trace']==trials[2]['frozen']['trace'])
        row['first_same_native'] = int(trace(reference)==trials[1]['native']['trace'])
    else:
        row.update(f0=0, f1=0, retry1_changed=0, retry2_changed=0)
    assert row['live_tries'] == row['frozen_tries']
    return row


def aggregate(rows):
    report = {a:describe(rows,a) for a in ['original',*TYPES]}
    if rows:
        for a in TYPES:
            rec = report[a]
            rec.update(cost_spl=mean(r[a+'_cost_spl'] for r in rows),
                       first_success=Counter(r[a+'_at'] for r in rows),
                       **{prefix+key:sum(r[a+'_'+prefix+key] for r in rows)
                          for prefix in ('','scheduled_','post_success_') for key in ('tries',*COST)})
    return dict(all=report,contrasts={a:compare(rows,a,'live',ci=True) for a in POLICIES if a!='live'})


def adjusted(two, field):
    prev = 0.
    ordered = sorted((v[field],k) for k,v in two.items())
    for j,(p,k) in enumerate(ordered):
        prev = max(prev,min(1.,p*(len(two)-j)))
        two[k][field+'_holm'] = prev


def audit(stage, walker, tasks, costs, arm_rows):
    dest = OUT/stage
    launch = read(dest/'launch.json')
    assert launch['protocol']['seal'] == signature()
    for path,sha in launch['snapshot'].items():
        assert digest(ROOT/path)==sha, path
    assert launch['protocol']['initial']==empty() and launch['protocol']['stage']==stage
    items = fixed.rows(stage)
    ids = [m['eid'] for m in items]
    assert ids==launch['protocol']['episodes']
    for k in range(3):
        verify_round(dest,k,allocation(dest,k,ids))
    final = read(dest/'complete.json')
    assert final == dict(last=digest(state(dest,2)),masks=[digest(dest/f'F{j}.json') for j in (0,1)],
                         n=len(allocation(dest,2,ids)))
    f0 = set(allocation(dest,1,ids))
    trials = {}
    samples = {'retry1':[], 'retry2':[], 'common_F1':[]}
    for meta in items:
        e = meta['eid']
        rounds = trials[e] = [audit_round(dest,meta,k,tasks[e],walker,costs,arm_rows)
                              for k in range(3 if e in f0 else 1)]
        native = read(fixed.folder(stage,e)/'scored.json')
        assert native['eid']==e and native['seed']==100
        for label,subset in samples.items():
            subset.append(paired_episode(meta,rounds,native,1 if label=='retry1' else 2,label=='common_F1'))
    data = samples['retry2']
    info = {k:aggregate(v) for k,v in samples.items()}
    info['updates'] = [read(dest/f'update{k}.json') for k in (1,2)]
    info['single_retry'] = {k:{a:dict(n=len(f0),
          success=sum(trials[e][k][a]['success'] for e in f0),
          sr=mean(trials[e][k][a]['success'] for e in f0) if f0 else None,
          spl=mean(trials[e][k][a]['spl'] for e in f0) if f0 else None)
          for a in ('live',*controls(dest,k))} for k in (1,2)}
    info['checks'] = {a:sum(r.get(a,0) for r in data) for a in
        ['aligned_to_36','first_equals_36','f0','f1','retry1_changed','retry2_changed',
         'prefix1','prefix2','trace1','trace2','frozen_repeat','first_same_native']}
    info['checks']['relevant_change']=sum(r['retry2_changed'] and r['f1'] for r in data)
    info['checks']['same_mask_primary']=all((r['live'],r['frozen'])==(f['live'],f['frozen'])
                                for r,f in zip(data,samples['common_F1']))
    assert info['checks']['same_mask_primary']
    info['strict']=aggregate([r for r in data if not r['f0'] or (
         r['prefix1'] and r['prefix2'] and r['trace1'] and r['trace2'] and r['frozen_repeat'])])
    info['costs']={key:sum(r[key] for r in costs if r['block']==stage)
        for key in ('branches','aliases','steps','calls','external','prefix_replayed','after_alarm',
                    'technical_failures','failure_seconds','monitor_seconds','measured_seconds')}
    info['discordant']={str(sign):[r['eid'] for r in data if r['live']-r['frozen']==sign] for sign in (1,-1)}
    for tag,test in samples.items():
        table(HERE/f'{stage}_{tag}.csv',test)
    return info


def main():
    assert (fixed.HERE/'summary.json').is_file() and (fixed.HERE/'paired.csv').is_file()
    assert all((OUT/stage/'complete.json').is_file() for stage in STAGES)
    assert (HERE.parent/'run_20261226_45_reconsider_eval/decision.json').is_file()
    walker = Walker(ROOT)
    tasks = fixed.task_list()[0]
    costs,arms = [],[]
    report = {stage:audit(stage,walker,tasks,costs,arms) for stage in STAGES}
    primary = {s:r['retry2']['contrasts']['frozen'] for s,r in report.items()}
    for field in ['p_scene','p_episode']:
        adjusted(primary,field)
    table(HERE/'costs.csv',costs)
    table(HERE/'trials.csv',arms)
    dump(HERE/'summary.json',report)
    for stage,r in report.items():
        print(stage, r['checks'])
        for k in ['retry1','retry2']:
            print(k,*(a+' '+compact(v) for a,v in r[k]['all'].items()))
        print(primary[stage])


if __name__=='__main__':
    main()
