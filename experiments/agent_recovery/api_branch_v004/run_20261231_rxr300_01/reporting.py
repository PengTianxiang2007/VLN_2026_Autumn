"""Score RxR recovery first. Only new controls from this run can form pairs."""
from collections import Counter
import csv
import hashlib
from pathlib import Path
import time

from prepare import GROUPS, HERE, OUT, read, save, utc
from core.evo_recovery.attempt_timing import interruption_durations
from core.seeding import SEED_SCHEME
from experiments.agent_recovery.api_branch_v004.run_20261231_open200_r2r600_01.reporting import (
    audit_attempt, require,
)
from scripts import run_parallel_branch as shared

NATIVE = {'stream_native300': 'stream_rxr300', 'asena_native300': 'asena_rxr300'}


def table(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def metrics(rows):
    if not rows:
        return dict(success=None, sr=None, spl=None)
    wins = sum(r['success'] for r in rows)
    return dict(success=wins, sr=wins/len(rows), spl=sum(r['spl'] for r in rows)/len(rows))


def collect(group, ids, *, final=False):
    """Read only this group's scores. Recovery is evaluated without a baseline."""
    expert, benchmark, n = GROUPS[group]
    native = group in NATIVE
    cohort = table(HERE/'cohort.csv')
    require([t['episode'] for t in cohort] == ids and len(set(ids)) == n, group+' cohort')
    root = OUT/group/'episodes'
    rows, active, failed, blocked, policies = {}, [], [], [], []
    counts = Counter()
    fingerprint = hashlib.sha256()
    if final:
        p = read(OUT/group/'launch.json')['protocol']
        require((p['expert'], p['benchmark'], p['ids'], p['mode'], p['max_interventions'],
                 p['budget'], p['seed'], p['stream_prompt_rng'], p['supervisor_seed']) ==
                (expert, benchmark, ids, 'native' if native else 'recovery', 0 if native else 3,
                 500, 100, SEED_SCHEME, None if native else 2), group+' protocol')
        require({f.name for f in root.iterdir()} == set(ids), group+' episode coverage')
    for task in cohort:
        eid = task['episode']
        folder = root/eid
        label = group+' '+eid
        for path in sorted(folder.glob('attempt-*/failure.json')):
            detail = read(path)
            require(detail.get('reason') not in shared.POLICY_FAILURES, label+' unscored policy failure')
            target = failed if detail.get('retryable') is True else blocked
            target.append(dict(detail, episode=eid))
        path = folder/'scored.json'
        if not path.is_file():
            for start in folder.glob('attempt-*/start.json'):
                if not start.with_name('failure.json').exists():
                    info = read(start)
                    if Path('/proc', str(info['pid'])).exists():
                        active.append(dict(info, episode=eid, elapsed=round(time.time()-info['start'], 1)))
            continue
        score = read(path)
        r = score['result']
        require((r['expert'], r['mode'], r['episode_id'], r['scene'], r['seed'], r['budget'],
                 hashlib.sha256(r['instruction'].encode()).hexdigest()) ==
                (expert, 'native' if native else 'online', eid, task['scene'], 100, 500, task['instruction'])
                and task['seed'] == '100', label+' identity')
        reason = r.get('policy_failure')
        if reason is not None or r.get('stop_reason') == 'policy_failure':
            require(not native and reason in shared.POLICY_FAILURES and r['stop_reason'] == 'policy_failure'
                    and r['success'] == r['spl'] == 0, label+' policy failure')
            policies.append(dict(episode=eid, reason=reason, frame=r['steps']))
        require((0 if reason else 1) <= r['steps'] <= 500 and r['success'] in (0, 1)
                and 0 <= r['spl'] <= 1, label+' invalid score')
        moves = [len(d['moves']) for d in r['decisions'] if d['option'] != 'A']
        require(len(moves) == r['takeovers'] and sum(moves) == r['external_moves']
                and (not native or not r['decisions']), label+' intervention accounting')
        if final:
            attempt = folder/score['attempt']
            require(list(folder.glob('attempt-*/result.json')) == [attempt/'result.json']
                    and read(attempt/'result.json') == r, label+' missing, duplicate or inconsistent result')
            fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
            if not native:
                try:
                    audit_attempt(attempt, r, counts)
                except Exception as exc:
                    raise ValueError(f'{label} {exc}') from exc
        rows[eid] = r
    scores = metrics(rows.values())
    summary = dict(utc=utc(), scored=len(rows), total=n, baseline=scores if native else metrics([]),
                   recovery=metrics([]) if native else scores, in_progress=active,
                   technical_interruptions=failed, blocked_interruptions=blocked, policy_failures=policies,
                   takeovers=sum(r['takeovers'] for r in rows.values()),
                   external_moves=sum(r['external_moves'] for r in rows.values()))
    if final:
        require(list(rows) == ids and not active and not blocked, group+' incomplete or blocked')
        summary.update(scores_sha256=fingerprint.hexdigest(), observed=dict(counts))
    return summary, rows


def paired_report(group, ids):
    previous = shared.BASE
    try:
        shared.BASE = HERE/group/'native.json'
        return shared.report(HERE/group, OUT/group, ids)
    finally:
        shared.BASE = previous


def summarize(group, ids):
    if group not in NATIVE and (HERE/group/'native.json').is_file():
        return paired_report(group, ids)
    summary, rows = collect(group, ids)
    if group in NATIVE and rows:
        # Show the same completed subset on both sides while controls accumulate.
        recovery = OUT/NATIVE[group]/'episodes'
        summary['recovery'] = metrics([read(recovery/eid/'scored.json')['result'] for eid in rows])
    save(HERE/group/'summary.json', summary)
    return summary


def publish_pairs(ids_by_group, refs, audit):
    tasks = table(HERE/'cohort.csv')
    rows = []
    for group, ref in refs.items():
        target = HERE/group/'native.json'
        if target.exists():
            require(read(target) == ref, group+' reference changed')
    for group, ref in refs.items():
        target = HERE/group/'native.json'
        if not target.exists():
            save(target, ref)
        ids = ids_by_group[group]
        summary = paired_report(group, ids)
        pairs = table(HERE/group/'paired.csv')
        require([r['episode'] for r in pairs] == ids and not summary['blocked_interruptions'],
                group+' incomplete paired coverage')
        audit['pairs'][group] = {key:summary[key] for key in ('scored','baseline','recovery','rescued','harmed')}
        for task, row in zip(tasks, pairs):
            folder = OUT/group/'episodes'/row['episode']
            elapsed, segments = interruption_durations(folder, float(row['elapsed_s']))
            rows.append(dict(group=group, benchmark='rxr', subset=task['subset'], **row,
                             total_wall_s=elapsed, previous_interruption_s=segments))
    target = OUT/'rxr600_paired.csv'
    tmp = target.with_suffix('.tmp')
    with tmp.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(target)


def validate_stage(groups, ids_by_group):
    """Only publish references after both original policies have passed validation."""
    groups = tuple(groups)
    native = set(groups) == set(NATIVE)
    stage = 'native600' if native else 'rxr600'
    audit = dict(utc=utc(), stage=stage, groups={}, scored=0)
    refs = {}
    try:
        require(len(groups) == 2 and (native or set(groups) == set(NATIVE.values()))
                and ids_by_group[groups[0]] == ids_by_group[groups[1]], stage+' mismatched groups')
        if native:
            prior = read(OUT/'rxr600_audit.json')
            require(prior['passed'] and prior['scored'] == 600, 'recovery stage incomplete')
            audit['pairs'] = {}
        for group in groups:
            ids = ids_by_group[group]
            summary, results = collect(group, ids, final=True)
            audit['groups'][group] = {k:summary[k] for k in (
                'scored', 'baseline', 'recovery', 'scores_sha256', 'takeovers', 'observed')}
            audit['groups'][group].update(interruptions=len(summary['technical_interruptions']),
                                          policy_failures=len(summary['policy_failures']))
            audit['scored'] += len(results)
            if not native:
                if not (HERE/group/'native.json').exists():
                    save(HERE/group/'summary.json', summary)
                continue
            recovery = NATIVE[group]
            require(GROUPS[group] == GROUPS[recovery] and ids == ids_by_group[recovery],
                    group+' control mismatch')
            digest = hashlib.sha256()
            for eid in ids:
                path = OUT/recovery/'episodes'/eid/'scored.json'
                digest.update(hashlib.sha256(path.read_bytes()).digest())
            require(digest.hexdigest() == prior['groups'][recovery]['scores_sha256'],
                    recovery+' scores changed after recovery audit')
            scores = {}
            for task in table(HERE/'cohort.csv'):
                r = results[task['episode']]
                scores[task['episode']] = dict(subset=task['subset'], scene=task['scene'],
                    instruction=task['instruction'], success=r['success'], spl=r['spl'])
            refs[recovery] = dict(expert=GROUPS[group][0], benchmark='rxr', seed=100, budget=500,
                source=group, stream_prompt_rng=SEED_SCHEME, episodes=scores,
                launch_sha256=hashlib.sha256((OUT/group/'launch.json').read_bytes()).hexdigest())
        if native:
            publish_pairs(ids_by_group, refs, audit)
        audit.update(passed=True)
    except Exception as exc:
        audit.update(passed=False, error=str(exc))
        raise
    finally:
        save(OUT/(stage+'_audit.json'), audit)
    return audit
