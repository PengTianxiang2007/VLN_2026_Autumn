"""Read-only navigation audit, paired exports and building-cluster contrasts.

The evaluator never imports navigation libraries, opens a simulator or sends requests.
The only writes are atomic reports, separate from the workers' attempt directories.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from random import Random
from statistics import mean, median
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
MAIN = HERE.parent / 'run_20261231_open200_r2r600_01' / 'asena_r2r300'
VROOT = OUT.parent / MAIN.parent.name / MAIN.name
NROOT = OUT.parent.parent / 'api_branch_v003/run_20261230_v3b_r2r300_01/native/asena_r2r300'
sys.path.insert(0, str(ROOT))
from core.evo_recovery.attempt_timing import interruption_durations

ARMS = ('A1', 'A2', 'A3', 'A4', 'B1', 'B2', 'B3')
FORK = ('N', 'A1', 'A2', 'A3', 'V')
FAILURES = {'invalid_verdict', 'missing_choice', 'missing_handoff', 'invalid_arguments', 'nonsequential_tools'}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    return json.loads(path.read_bytes())


def records(path):
    if path.is_file():
        with path.open('rb') as stream:
            for line in stream:
                yield json.loads(line)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    with tmp.open('w', newline='', encoding='utf-8') as f:
        if path.suffix == '.csv':
            if data:
                writer = csv.DictWriter(f, fieldnames=list(data[0]))
                writer.writeheader()
                writer.writerows(data)
        else:
            json.dump(data, f, allow_nan=False, ensure_ascii=False, indent=1)
            f.write('\n')
    tmp.replace(path)


@lru_cache(maxsize=1)
def cohort():
    with (HERE/'ASENA_R2R150.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    by_id = {r['episode']: r for r in rows}
    check(len(rows) == len(by_id) == len({r['trajectory'] for r in rows}) == 150,
          'Need 150 distinct fixed tasks')
    check(len({r['scene'] for r in rows}) == 11, 'Expected 11 buildings')
    check(all(r['subset'] == 'R2R' and r['seed'] == '100' and int(r['order']) == i+1
              and int(r['block']) == i//50+1 for i,r in enumerate(rows)), 'Incorrect sample order')
    return by_id


def validate_result(x, task, native=False):
    check((x['episode_id'], x['scene'], x['expert'], x['seed'], x['budget']) ==
          (task['episode'], task['scene'], 'asenavln', 100, 500), 'Wrong paired task')
    check(sha256(x['instruction'].encode()).hexdigest() == task['instruction'], 'Wrong instruction')
    failure = x.get('policy_failure')
    check(x['mode'] == ('native' if native else 'online'), 'Wrong navigation mode')
    check(x['success'] in (0, 1) and 0 <= x['spl'] <= x['success'], 'Invalid SR/SPL')
    check((0 if failure else 1) <= x['steps'] <= 500 and 0 <= x['takeovers'] <= 3, 'Budget')
    if failure or x['stop_reason'] == 'policy_failure':
        check(failure in FAILURES and x['stop_reason']=='policy_failure' and not x['success'],
              'Malformed policy failure')


def check_strategy(arm, d, instruction, returned):
    mode = d.get('strategy')
    moves = d['moves']
    if arm == 'B3':
        check(d['option'] != 'A', 'B3 unexpectedly released a false alarm')
    if d['option'] == 'A':
        check(not moves and d['verdict']=='false_alarm', 'Release changed the trajectory')
        return
    if arm in ('A1','A2') or mode=='rewrite':
        check(not any(m['action']=='forward' for m in moves), 'Translation in stationary strategy')
    if d.get('policy_failure') or d.get('budget_fallback'):
        return
    expected = {'A1':{'restart'}, 'A2':{'rewrite'}, 'A4':{'full_control'}}
    check(mode in expected.get(arm, {'rewrite','takeover'}), 'Incorrect arm strategy')
    if arm=='A1':
        check(not moves and returned['instruction']==instruction, 'A1 changed pose/instruction')
    if arm=='A3' and mode=='rewrite':
        check((d.get('choice') or {}).get('fallback_reason') in ('early_stop','no_anchor'),
              'A3 rewrite without an allowed fallback')
    if mode=='takeover':
        check(any(m['action']=='forward' for m in moves), 'Missing physical attempt')
    if arm=='A4':
        check(d.get('handoff_at') is None and returned is None, 'Full control returned authority')


def costs(folder):
    """Count successful exchanges and every HTTP attempt separately, including missing usage."""
    c = Counter()
    for item in records(folder/'usage.jsonl'):
        c['api_calls'] += 1
        last = (item.get('usage') or {}).get('last')
        if not last:
            c['missing_usage'] += 1
            continue
        c['input_tokens'] += last['inputTokens']
        c['output_tokens'] += last['outputTokens']
        c['cached_tokens'] += last.get('cachedInputTokens',0)
    for _ in records(folder/'http.jsonl'):
        c['http_attempts'] += 1
    for row in records(folder/'turns.jsonl'):
        if 'model' in row:
            check(row['model']=='gpt-6.2-sol' and row['effort']=='high','wrong recovery model')
        if row['status'] in ('completed','failed'):
            c['tool_calls'] += row.get('calls',0)
    return c


def audit(attempt, x, arm, point=None):
    """Use true MDW windows to recover the first trigger, including merged alarms in v004."""
    raw = defaultdict(list)
    batches, gates = [], []
    branch = None
    c = Counter()
    frame = -1
    external, adoptions, takes = [], [], []
    recovering = False
    last_step_only = False
    events = attempt/'events.jsonl'
    for e in records(events):
        kind = e['kind']
        if kind == 'observation':
            frame += 1
            check((frame,500-frame)==(e['frame'],e['budget']), 'Discontinuous action budget')
            check((e['actor']=='external')==recovering, 'Wrong action owner')
            if recovering:
                if e['executed']=='stop':
                    check(arm=='A4' and frame==x['steps'], 'Illegal external STOP')
                    c['external_stop'] += 1
                else:
                    external.append(dict(frame=frame,action=e['executed']))
        elif kind=='inference' and e['job'] in ('initial','segment','stop','stage','approach'):
            c['qwen_calls'] += 1
            c['qwen_tokens'] += e.get('input_tokens',0)+e.get('output_tokens',0)
            if e['job'] in ('initial','segment'):
                check(e['answer']['evidence'] in e['frames'], 'Invalid evidence')
        elif kind=='review' and e['alarm']:
            check(not e['during_recovery'], 'Alarm during recovery')
            src = 'stop' if e['stop'] else 'route'
            raw[e['decided_at']].append((e['end'],src))
            c['raw_alarms'] += 1
            if len(takes)>=3 or last_step_only:
                c['capped_alarms'] += 1
        elif kind=='budget_fallback':
            last_step_only = True
        elif kind=='branch_point':
            check(point and branch is None and e['frame']==frame==point['meta']['frame'], 'Invalid fork')
            branch = e
        elif kind=='alarm_batch':
            allowed = {'B1':'stop','B2':'route'}.get(arm)
            expected = [w for w in e['windows'] if not allowed or w['source']==allowed]
            check(expected==e['enabled'], 'Gate differs from policy')
            if expected:
                gates.append([(w['frame'],w['source']) for w in expected])
        elif kind=='inference' and e['job']=='review_agent':
            batches.append(raw.pop(e['frame'], []))
        elif kind=='takeover':
            check(not recovering and frame==e['frame'], 'Overlapping takeovers')
            takes.append(e)
            recovering = True
        elif kind=='adopt':
            check(recovering and frame==e['frame'] and arm!='A4', 'Unexpected handoff')
            adoptions.append(e)
            recovering = False
    if point:
        m = point['meta']
        check(branch and branch['prefix']==m['prefix']==m['source_prefix'] and branch['arm']==arm
              and branch['review_sha256']==m['public_evidence_sha256']
              and branch['prompt_state_sha256']==m['prompt_state_sha256']
              and branch['remaining']==m['remaining'] and branch['pending']==point['plans'][-1],
              'C evidence differs')
        check(not c['raw_alarms'] and not c['qwen_calls'] and not batches, 'New detector or review in C')
    decisions = x['decisions']
    used = [d for d in decisions if d['option']!='A']
    check(len(takes)==len(used)==x['takeovers'] and frame==x['steps'], 'Counts disagree')
    check(len(external)==x['external_moves'] and external==[m for d in used for m in d['moves']],
          'External movement mismatch')
    check(not recovering or x.get('policy_failure') or arm=='A4', 'No return to expert')
    if arm=='A4' and takes:
        check(bool(c['external_stop'])==(x['stop_reason']=='external_stop'), 'A4 terminal reason mismatch')
        check(len(takes)==1 and (c['external_stop'] or frame==500 or x.get('policy_failure')),
              'Full control ended prematurely')
    alarms = sorted(attempt.glob('alarm-*'))
    acted = {d['alarm']:t for d,t in zip(used,takes)}
    by_name = {d['alarm']:d for d in decisions}
    check(len(by_name)==len(decisions) and set(by_name)<={p.name for p in alarms}, 'Missing alarm record')
    check(len(alarms)==len(decisions) or (len(alarms)==len(decisions)+1 and x.get('policy_failure')),
          'Invalid review count')
    alarm_rows = []
    handoffs = 0
    for index,p in enumerate(alarms):
        d = by_name.get(p.name)
        snap = read(p/'snapshot.json')
        pause = snap['frame']
        # Two interventions can share a frame after a zero-move restart and immediate STOP.
        windows = batches[index] if index<len(batches) else raw.pop(pause, [])
        if point:
            check(snap==point['snapshot'] and d and d['verdict']==point['meta']['verdict'],
                  'Changed C snapshot or verdict')
            windows = [(point['meta']['alarm_frame'],'replayed')]
        enabled = [(f,s) for f,s in windows
                   if not ((arm=='B1' and s!='stop') or (arm=='B2' and s!='route'))]
        check(enabled, 'No eligible trigger at pause')
        if not point and arm in ARMS:
            check(index < len(gates) and gates[index]==enabled, 'Gate log disagrees with MDW')
        if d:
            check(d['effective_at']==pause and 500-pause==d['budget'], 'Pause mismatch')
            raw_verdict = 'false_alarm' if d['verdict']=='forced_false_alarm' else d['verdict']
            check(read(p/'review.json')['verdict']==raw_verdict, 'Inconsistent review verdict')
            check(enabled and d['observed_at']==enabled[-1][0], 'Wrong intervention source')
        returned = None
        if d and d['option']!='A' and arm!='A4' and not d.get('policy_failure'):
            returned = read(p/'handoff.json')
            check(returned['frame']==d['handoff_at']==pause+len(d['moves']) and
                  returned['moves']==d['moves'] and adoptions[handoffs]['frame']==returned['frame'],
                  'Handoff trace mismatch')
            check(not adoptions[handoffs]['history'] and returned['instruction']==adoptions[handoffs]['instruction'],
                  'Incorrect expert reset or returned instruction')
            handoffs += 1
        if d:
            old = acted[p.name]['original_proposal']['instruction'] if p.name in acted else None
            check_strategy(arm,d,old,returned)
        first, last = enabled[0][0],enabled[-1][0]
        cst = costs(p)
        c.update(cst)
        if p.name in acted:
            for key,val in cst.items():
                c['intervention_'+key] += val
        choice = (d or {}).get('choice') or {}
        moves = (d or {}).get('moves') or []
        verdict = (d or {}).get('verdict','')
        if verdict=='forced_false_alarm':
            verdict='false_alarm'
        alarm_rows.append(dict(arm=arm,episode=x['episode_id'],alarm=p.name,trigger_first=first,
             trigger_latest=last,pause=pause,delay=pause-first,sources=' '.join(s for _,s in enabled),
             proposed_stop=int(snap['proposed_stop']),verdict=verdict,intervened=int(p.name in acted),
             strategy=(d or {}).get('strategy') or '',fallback=choice.get('fallback_reason',''),
             handoff_at=(d or {}).get('handoff_at'),moves=len(moves),forward=sum(m['action']=='forward' for m in moves),
             control_s=round((d or {}).get('control_seconds',0),3),
             **{k:cst[k] for k in ('api_calls','http_attempts','input_tokens','cached_tokens','output_tokens','tool_calls')}))
    check(handoffs==len(adoptions), 'Undocumented handoff')
    return alarm_rows,c

COSTS = ('raw_alarms','capped_alarms','qwen_calls','qwen_tokens','api_calls','http_attempts','input_tokens',
         'cached_tokens','output_tokens','missing_usage','tool_calls','external_stop','intervention_api_calls',
         'intervention_input_tokens','intervention_cached_tokens','intervention_output_tokens','intervention_tool_calls')


@lru_cache(maxsize=1800)
def load_episode(arm, folder, stamp):
    done = read(folder/'scored.json')
    attempt = folder/done['attempt']
    x = done['result']
    eid = folder.name
    validate_result(x,cohort()[eid],arm=='N')
    if arm in ARMS:
        check(x['version']=='api_v3b_v004_asena_sol_'+arm and read(attempt/'start.json')['arm']==arm,
              'Wrong arm assignment')
    check(read(attempt/'result.json')==x, 'Persisted result mismatch')
    check(list(folder.glob('attempt-*/result.json'))==[attempt/'result.json'], 'Duplicate score')
    ar,c = audit(attempt,x,arm)
    failures = [dict(read(p), episode=eid,attempt=p.parent.name) for p in sorted(folder.glob('attempt-*/failure.json'))]
    retry_cost = Counter()
    for failure in failures:
        check(failure.get('retryable') is True and failure.get('reason') not in FAILURES,
              'Prior attempt not classified as technical')
        for p in (folder/failure['attempt']).glob('alarm-*'):
            retry_cost.update(costs(p))
    wall, segments = interruption_durations(folder,x['seconds'])
    decisions = x['decisions']
    moves = [len(d['moves']) for d in decisions if d['option']!='A']
    starts = [d['takeover_seconds'] for d in decisions if 'takeover_seconds' in d]
    def join(field):
        return ' '.join(str(a[field]) for a in ar)
    task = cohort()[eid]
    row = dict(arm=arm,episode=eid,seed=100,scene=x['scene'],trajectory=task['trajectory'],block=task['block'],
        success=x['success'],spl=x['spl'],steps=x['steps'],stop_reason=x['stop_reason'],
        alarms=len(ar),releases=sum(a['verdict']=='false_alarm' and not a['intervened'] for a in ar),
        veto_overrides=sum(a['verdict']=='false_alarm' and a['intervened'] for a in ar),
        handoffs=sum(a['handoff_at'] is not None for a in ar),takeovers=x['takeovers'],moves_each=' '.join(map(str,moves)),moves=x['external_moves'],
        control_s_each=' '.join(str(a['control_s']) for a in ar if a['intervened']),
        first_takeover_to_score_s=round(x['seconds']-starts[0],3) if starts else '',
        strategies=' '.join(a['strategy'] or ('failed' if not a['verdict'] or a['intervened'] else 'release') for a in ar),
        trigger_first=join('trigger_first'),trigger_latest=join('trigger_latest'),pause=join('pause'),delay_steps=join('delay'),
        forward=sum(a['forward'] for a in ar),turns=x['external_moves']-sum(a['forward'] for a in ar),
        backtrack=sum(a['strategy']=='takeover' and a['forward']>0 for a in ar),fallback=sum(bool(a['fallback']) for a in ar),
        control_s=sum(a['control_s'] for a in ar if a['intervened']),
        budget_fallbacks=sum(bool(d.get('budget_fallback')) for d in decisions),
        budget_fallback=' '.join(str(d['budget_fallback']) for d in decisions if d.get('budget_fallback')),
        policy_failure=x.get('policy_failure',''),elapsed_s=round(x['seconds'],3),total_wall_s=wall,
        previous_interruption_s=segments,technical_interruptions=len(failures),
        previous_http_attempts=retry_cost['http_attempts'],previous_input_tokens=retry_cost['input_tokens'],
        previous_output_tokens=retry_cost['output_tokens'],worker=done.get('worker',''),attempt=attempt.name,
        **{k:c[k] for k in COSTS})
    return row,ar,failures


def load(arm,folder):
    try:
        return load_episode(arm,folder,(folder/'scored.json').stat().st_mtime_ns)
    except Exception as exc:
        raise ValueError(f'{arm} episode {folder.name}: {exc}') from exc


@lru_cache(maxsize=1)
def baselines():
    base = read(MAIN/'native.json')
    check((base['expert'],base['budget'],base['seed'])==('asenavln',500,100),'Native metadata')
    refs = {}
    for arm,folder in (('N',NROOT),('V',VROOT)):
        protocol = read(folder/'launch.json')['protocol']
        check((protocol['expert'],protocol['benchmark'],protocol['seed'],protocol['budget'],
               protocol['stream_prompt_rng'])==('asenavln','r2r',100,500,'sha256-episode-v1'),
              'Native/recovery run changed')
        check(set(cohort())<=set(protocol['ids']), 'Unknown task')
        if arm=='V':
            check(protocol['version']=='api_branch_v004' and protocol['rsi'] is False
                  and protocol['supervisor_seed']==2 and protocol['max_interventions']==3
                  and protocol['reference_sha256']==sha256((MAIN/'native.json').read_bytes()).hexdigest()
                  and protocol['lock_sha256']==sha256((HERE.parent/'locked.json').read_bytes()).hexdigest(),
                  'Locked V-B protocol mismatch')
        refs[arm] = {i:load(arm,folder/'episodes'/i) for i in cohort()}
    for eid,task in cohort().items():
        raw = base['episodes'][eid]
        n = refs['N'][eid][0]
        check(raw['scene']==task['scene'] and raw['instruction']==task['instruction'] and
              n['success']==raw['success'] and n['spl']==raw['spl'], 'N mismatch '+eid)
    return refs


def stats(rows, success='success', spl='spl'):
    n = len(rows)
    return dict(success=sum(r[success] for r in rows),sr=mean(r[success] for r in rows) if n else None,
                spl=mean(r[spl] for r in rows) if n else None)


def pending(folder, status):
    if not folder.is_dir():
        return
    eid = folder.name
    failures = list(folder.glob('attempt-*/failure.json'))
    for path in failures:
        f = read(path)
        name = 'blocked_interruptions' if f.get('retryable') is False else 'technical_interruptions'
        status[name].append(dict(f,episode=eid,attempt=path.parent.name))
    if (folder/'review.json').exists():
        status['review'].append(eid)
    elif len(failures)>=6:
        status['exhausted'].append(eid)
    else:
        for path in folder.glob('attempt-*/start.json'):
            if (path.parent/'failure.json').exists():
                continue
            s = read(path)
            if 'pid' in s and Path('/proc',str(s['pid'])).exists():
                status['in_progress'].append(dict(s,episode=eid,elapsed=round(time.time()-s['start'],1)))


def paired(arm,final=False):
    refs = baselines()
    out = OUT/arm/'episodes'
    if final and arm in ARMS:
        check({f.parent.name for f in out.glob('*/scored.json')}==set(cohort()),'Incomplete or unexpected IDs '+arm)
    status = dict(arm=arm,total=len(cohort()),in_progress=[],technical_interruptions=[],
                  blocked_interruptions=[],policy_failures=[],review=[],exhausted=[])
    rows,alarms = [],[]
    for i in cohort():
        if arm in refs:
            sample = refs[arm][i]
        elif (out/i/'scored.json').exists():
            sample = load(arm,out/i)
        else:
            pending(out/i,status)
            continue
        r,a,failures = sample
        alarms.extend(a)
        n,v = refs['N'][i][0],refs['V'][i][0]
        path4 = OUT/'A4'/'episodes'/i
        sol = load('A4',path4)[0] if (path4/'scored.json').exists() else {}
        rows.append(dict(r,before=n['success'],base_spl=n['spl'],v_success=v['success'],v_spl=v['spl'],
                         sol_full_success=sol.get('success','NA'),sol_full_spl=sol.get('spl','NA'),
                         sol_full_moves=sol.get('moves','NA'),sol_full_s=sol.get('first_takeover_to_score_s','NA')))
        status['technical_interruptions'].extend(failures)
        if r['policy_failure']:
            status['policy_failures'].append(dict(episode=i,reason=r['policy_failure'],frame=r['steps']))
    status.update(scored=len(rows),baseline=stats(rows,'before','base_spl'),recovery=stats(rows),
                  v004=stats(rows,'v_success','v_spl'),rescued=sum(r['success']>r['before'] for r in rows),
                  harmed=sum(r['success']<r['before'] for r in rows),
                  takeovers=sum(r['takeovers'] for r in rows),external_moves=sum(r['moves'] for r in rows),
                  utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    if final:
        check(len(rows)==len(cohort()) and not status['review'] and not status['blocked_interruptions'],
              'Incomplete or blocked '+arm)
    if rows:
        write(HERE/arm/'paired.csv',rows)
        write(OUT/arm/'alarms.csv',alarms)
    write(HERE/arm/'summary.json',status)
    return status,rows


def prepare_baselines():
    return {arm:paired(arm,True)[0] for arm in ('N','V')}


def diagnose(rows, point):
    """One record per matched point. A3-only wins include its registered fallback."""
    by = {r['arm']:r for r in rows}
    check(len(rows)==len(by)==len(FORK) and set(by)==set(FORK), 'Missing continuation')
    v = by['V']
    wins = {a:by[a]['success'] for a in FORK}
    successful = [by[a] for a in FORK if wins[a]]
    least = min(successful,key=lambda r:(r['moves'],r['api_calls'],r['input_tokens']+r['output_tokens']),
                default=None)
    return dict(episode=v['episode'],scene=v['scene'],frame=point['frame'],prefix=point['prefix'],
                verdict=point['verdict'],proposed_stop=int(point['proposed_stop']),**wins,
                continue_succeeds=wins['N'],restart_suffices=int(not wins['N'] and wins['A1']),
                rewrite_only_win=int(wins['A2'] and not wins['A3']),
                backtrack_first_only_win=int(wins['A3'] and not wins['A2']),
                a3_fallback=by['A3']['fallback'],all_fail=int(not successful),
                v_rescued=int(wins['V'] and not wins['N']),v_harmed=int(wins['N'] and not wins['V']),
                least_success=least['arm'] if least else '',least_moves=least['moves'] if least else '',
                least_calls=least['api_calls'] if least else '',v_moves=v['moves'],v_strategy=v['strategy'],
                v_excess_moves=v['moves']-least['moves'] if wins['V'] else '',
                v_missed_success=int(bool(successful) and not wins['V']),
                **{'reused_review_'+k:val for k,val in point['review_cost'].items()})


@lru_cache(maxsize=60)
def fork_episode(folder, stamp):
    import branches
    eid = folder.name
    done = read(folder/'scored.json')
    attempt = folder/done['attempt']
    x = done['result']
    check(read(attempt/'result.json')==x and list(folder.glob('attempt-*/result.json'))==[attempt/'result.json'],
          'C duplicate or inconsistent score')
    point = branches.load_point(VROOT,eid)
    meta = x['point']
    check(meta==point['meta'] and x['mode']=='one_intervention' and set(x['branches'])==set(FORK),
          'Changed branch metadata')
    rows = []
    for arm in FORK:
        r = x['branches'][arm]
        path = attempt/arm
        validate_result(r,cohort()[eid])
        check(r==read(path/'result.json') and r['branch']==arm and
              r['common_prefix']==meta['prefix']==meta['source_prefix'] and
              r['public_evidence_sha256']==meta['public_evidence_sha256'] and
              r['prompt_state_sha256']==meta['prompt_state_sha256'] and
              r['takeovers']==len(r['decisions'])==int(arm!='N') and
              r['steps']>=meta['frame'] and r['continuation_seconds']>=0, 'Continuation identity mismatch')
        alarms,c = audit(path,r,arm,point=point)
        check(arm not in ('N','A1') or not c['api_calls'],
              'Unexpected branch call')
        a = alarms[0] if alarms else {}
        rows.append(dict(episode=eid,scene=meta['scene'],arm=arm,frame=meta['frame'],
            proposed_stop=int(meta['proposed_stop']),prefix=meta['prefix'],source_attempt=meta['source_attempt'],
            success=r['success'],spl=r['spl'],steps=r['steps'],remaining_steps_used=r['steps']-meta['frame'],
            strategy=a.get('strategy','continue'),fallback=a.get('fallback',''),takeovers=r['takeovers'],
            forward=a.get('forward',0),turns=r['external_moves']-a.get('forward',0),moves=r['external_moves'],
            policy_failure=r.get('policy_failure',''),stop_reason=r['stop_reason'],prefix_s=r['prefix_seconds'],
            continuation_s=r['continuation_seconds'],attempt=path.resolve().parent.name,
            **{k:c[k] for k in ('api_calls','http_attempts','input_tokens','cached_tokens','output_tokens',
                                'tool_calls','missing_usage','qwen_calls','qwen_tokens')}))
    row = diagnose(rows,meta)
    row['total_wall_s'],row['previous_interruption_s'] = interruption_durations(folder,x['seconds'])
    row['prefix_s'] = sum(r['prefix_s'] for r in rows)
    failures = [dict(read(p),episode=eid,attempt=p.parent.name) for p in sorted(folder.glob('attempt-*/failure.json'))]
    check(all(f.get('retryable') is True and f.get('reason') not in FAILURES for f in failures),
          'C prior attempt not classified as technical')
    return row,rows,failures


def fork_report(final):
    import branches
    ids = (HERE/'C'/'episodes.txt').read_text().split()
    expected = branches.select_points(cohort(),VROOT)
    check(ids==expected,'C is not the first eligible sample in fixed order')
    out = OUT/'C'/'episodes'
    if final:
        check({p.parent.name for p in out.glob('*/scored.json')}==set(ids), 'C missing or unexpected score')
    status = dict(arm='C',total=len(ids),in_progress=[],technical_interruptions=[],
                  blocked_interruptions=[],policy_failures=[],review=[],exhausted=[])
    rows,points = [],[]
    for i in ids:
        score = out/i/'scored.json'
        if not score.is_file():
            pending(out/i,status)
            continue
        try:
            p,b,failures = fork_episode(out/i,score.stat().st_mtime_ns)
        except Exception as exc:
            raise ValueError(f'C episode {i}: {exc}') from exc
        status['technical_interruptions'].extend(failures)
        status['policy_failures'].extend(dict(episode=i,arm=r['arm'],reason=r['policy_failure'],frame=r['steps'])
                                         for r in b if r['policy_failure'])
        points.append(p)
        rows.extend(b)
    if final:
        check(len(points)==len(ids) and len(rows)==5*len(ids),'Incomplete C')
    counts = {k:sum(r[k] for r in points) for k in
              ('proposed_stop','continue_succeeds','restart_suffices','rewrite_only_win','backtrack_first_only_win',
               'all_fail','v_rescued','v_harmed','v_missed_success','prefix_s','reused_review_requests')}
    excess = [r['v_excess_moves'] for r in points if r['v_excess_moves']!='']
    status.update(scored=len(points),continuations=len(rows),**counts,moving=len(points)-counts['proposed_stop'],
                  v_excess_moves_on_success=mean(excess) if excess else None,
                  utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    table = []
    for a in FORK:
        group = [r for r in rows if r['arm']==a]
        if group:
            table.append(dict(arm=a,n=len(group),**stats(group),fallback=sum(bool(r['fallback']) for r in group),
                              **{k:mean(r[k] for r in group) for k in ('moves','forward','turns','api_calls','tool_calls',
                                 'input_tokens','cached_tokens','output_tokens','continuation_s','prefix_s')}))
    status['arms'] = table
    if rows:
        write(HERE/'C'/'paired.csv',rows)
        write(HERE/'C'/'points.csv',points)
        write(HERE/'C'/'summary.csv',table)
    write(HERE/'C'/'summary.json',status)
    return status


def summarize(arm,final=False):
    """Report progress, requiring the exact set and fresh trace validation at completion."""
    check(arm in ('N','V','C')+ARMS, 'Unknown arm')
    if arm=='C':
        if final:
            fork_episode.cache_clear()
        return fork_report(final)
    if final:
        load_episode.cache_clear()
    return paired(arm,final)[0]


def percentile(values, p):
    vals = sorted(values)
    if not vals:
        return None
    j = (len(vals)-1)*p
    lo = math.floor(j)
    return vals[lo] + (j-lo)*(vals[math.ceil(j)]-vals[lo])


def aggregate(arm,rows):
    """Task costs include all reviews. Intervention costs include only alarms acted upon."""
    def total(k):
        return sum(r[k] for r in rows)
    n = len(rows)
    takes = total('takeovers')
    wall = [r['total_wall_s'] for r in rows if isinstance(r['total_wall_s'],(int,float))]
    elapsed = [r['elapsed_s'] for r in rows]
    out = dict(arm=arm,n=n,**stats(rows),rescued=sum(r['success']>r['before'] for r in rows),
        harmed=sum(r['success']<r['before'] for r in rows),policy_failures=sum(bool(r['policy_failure']) for r in rows),
        episodes_taken=sum(r['takeovers']>0 for r in rows),takeovers=takes,
        takeover_rate=sum(r['takeovers']>0 for r in rows)/n,allow_external_stop=int(arm=='A4'),
        backtrack_share=total('backtrack')/takes if takes else None,
        fallback_share=total('fallback')/takes if takes else None,
        cache_share=total('cached_tokens')/total('input_tokens') if total('input_tokens') else None,
        elapsed_s_median=median(elapsed),elapsed_s_p90=percentile(elapsed,.9),wall_measured=len(wall),
        wall_s_median=percentile(wall,.5),wall_s_p90=percentile(wall,.9))
    for k in ('raw_alarms','capped_alarms','alarms','handoffs','releases','veto_overrides','external_stop',
              'budget_fallbacks','backtrack','fallback','missing_usage','technical_interruptions',
              'previous_http_attempts','previous_input_tokens','previous_output_tokens'):
        out[k] = total(k)
    for k in ('takeovers','moves','turns','forward','control_s','qwen_calls','qwen_tokens','api_calls',
              'tool_calls','http_attempts','input_tokens','cached_tokens','output_tokens'):
        out[k+'_per_task'] = total(k)/n
    for k in ('moves','turns','forward','control_s','api_calls','tool_calls',
              'input_tokens','cached_tokens','output_tokens'):
        source = k if k in ('moves','turns','forward','control_s') else 'intervention_'+k
        out[k+'_per_takeover'] = total(source)/takes if takes else None
    return out


@lru_cache(maxsize=2)
def draws(count):
    rng = Random(100)
    return [tuple(rng.randrange(count) for _ in range(count)) for _ in range(10000)]


def contrast(vrows,rows,metric):
    """V minus arm. Each bootstrap draw samples buildings and keeps every pair inside."""
    def index(records):
        by = {r['episode']:r for r in records}
        check(len(by)==len(records), 'Duplicate paired observation')
        return by
    v,other = index(vrows), index(rows)
    check(set(v)==set(other) and v, 'Incomplete pairs')
    clusters = defaultdict(list)
    for i,r in v.items():
        check(r['scene']==other[i]['scene'], 'Mismatched building')
        clusters[r['scene']].append(r[metric]-other[i][metric])
    counts = [len(clusters[s]) for s in sorted(clusters)]
    sums = [sum(clusters[s]) for s in sorted(clusters)]
    boot = [sum(sums[i] for i in ids)/sum(counts[i] for i in ids) for ids in draws(len(sums))]
    return sum(sums)/len(rows),percentile(boot,.025),percentile(boot,.975)


def contrasts(vrows,rows,arm):
    wins = sum(r['v_success']>r['success'] for r in rows)
    losses = sum(r['v_success']<r['success'] for r in rows)
    for metric in ('success','spl','api_calls','moves','elapsed_s'):
        primary = (arm,metric) in (('A2','success'),('A4','success'),('A4','api_calls'))
        diff,low,high = contrast(vrows,rows,metric)
        yield dict(lhs='V',rhs=arm,metric='sr' if metric=='success' else metric,
                   role='primary' if primary else 'exploratory',n=len(rows),
                   v_wins_sr=wins,v_losses_sr=losses,v_net_sr=wins-losses,
                   mean_v_minus_arm=diff,ci95_low=low,ci95_high=high,
                   buildings=len({r['scene'] for r in rows}),replicates=10000,seed=100)


def finish():
    """Re-read and validate every completed trial, never impute missing outcomes."""
    load_episode.cache_clear()
    baselines.cache_clear()
    groups = {}
    for arm in ('N','V')+ARMS:
        groups[arm] = paired(arm,True)[1]
    pooled = [r for rows in groups.values() for r in rows]
    check(len(pooled)==1350 and all(r['sol_full_success']!='NA' for r in pooled), 'Incomplete online table')
    table = [aggregate(a,rows) for a,rows in groups.items()]
    differences = [c for a,rows in groups.items() if a!='V' for c in contrasts(groups['V'],rows,a)]
    write(HERE/'summary.csv',table)
    write(HERE/'contrasts.csv',differences)
    write(OUT/'paired_all.csv',pooled)
    branches = summarize('C',final=True)
    status = dict(complete=True,online_rows=len(pooled),new_full_runs=len(ARMS)*len(cohort()),
                  c_points=branches['scored'],c_continuations=branches['continuations'],
                  utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    write(HERE/'summary.json',status)
    return status


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm',choices=('baselines','finish','N','V','C')+ARMS)
    parser.add_argument('--final',action='store_true',help='Require the exact scheduled IDs')
    args = parser.parse_args()
    if args.arm=='finish':
        info = finish()
    elif args.arm=='baselines':
        info = prepare_baselines()
    else:
        info = summarize(args.arm,args.final)
    print(json.dumps(info,ensure_ascii=False,allow_nan=False,indent=2))
