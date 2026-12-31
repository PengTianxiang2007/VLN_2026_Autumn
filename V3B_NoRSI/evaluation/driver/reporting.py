"""Read-only trajectory checks and paired exports for the two v004 stages."""
from collections import Counter
import csv
import json

from prepare import GROUPS, HERE, OUT, read, save, utc
from core.evo_recovery.attempt_timing import interruption_durations
from scripts import run_parallel_branch as shared


def summarize(group, ids):
    """The dispatcher is the sole summary writer, including during validation."""
    previous = shared.BASE
    try:
        shared.BASE = HERE/group/'native.json'
        return shared.report(HERE/group, OUT/group, ids)
    finally:
        shared.BASE = previous


def require(condition, message):
    if not condition:
        raise ValueError(message)


def records(path):
    with path.open('rb') as stream:
        for line in stream:
            yield json.loads(line)


def audit_attempt(attempt, result, counts):
    frame = last_handoff = -1
    streak = dismissals = takeovers = handoffs = 0
    external = []
    recovering = False
    for event in records(attempt/'events.jsonl'):
        kind = event['kind']
        if kind == 'observation':
            frame += 1
            require((event['frame'], event['budget']) == (frame, 500-frame), 'action accounting')
            require((event['actor'] == 'external') == recovering, 'unexpected action owner')
            if recovering:
                external.append(dict(frame=frame, action=event['executed']))
        elif kind == 'inference' and event['job'] in ('initial', 'segment'):
            require(event['answer']['evidence'] in event['frames'], 'undisplayed Qwen evidence')
            counts['evidence_checks'] += 1
        elif kind == 'review':
            require(event['during_recovery'] == recovering, 'misattributed review')
            require('invalid_evidence' not in event['errors'], 'invalid observation evidence')
            off = event['verdict'] == 'off'
            if event['stop']:
                counts['stop_checks'] += 1
                streak = 0
                require(event['alarm'] == off and not recovering, 'STOP review mismatch')
            else:
                mixed = event['start'] < last_handoff
                if recovering:
                    counts['recovery_windows'] += 1
                elif mixed:
                    counts['mixed_windows'] += 1
                if dismissals:
                    counts['first_window_after_release'] += 1
                    dismissals = 0
                streak = streak+1 if off and not recovering and not mixed else 0
                require(event['alarm'] == (streak >= 2), 'route alarm at frame '+str(event['end']))
        elif kind == 'takeover':
            require(not recovering, 'nested takeover')
            recovering = True
            takeovers += 1
            streak = 0
        elif kind == 'adopt':
            require(recovering and event['frame'] == frame, 'handoff without takeover')
            recovering = False
            handoffs += 1
            last_handoff = frame
            streak = 0
        elif kind == 'decision' and event['verdict'] == 'false_alarm':
            require(event['option'] == 'A' and not recovering, 'false alarm changed navigation')
            counts['false_alarms'] += 1
            dismissals = 1
            streak = 0

    require(frame == result['steps'] and takeovers == result['takeovers'] <= 3, 'steps or takeovers')
    require(external == [m for d in result['decisions'] for m in d['moves']], 'external actions')
    require(not recovering or result.get('policy_failure'), 'unresolved takeover')
    expected = 0
    for decision in result['decisions']:
        if decision['option'] == 'A' or decision.get('policy_failure'):
            continue
        expected += 1
        alarm = attempt/decision['alarm']
        returned = read(alarm/'handoff.json')
        require(returned['frame'] == decision['handoff_at'] == decision['effective_at']+len(decision['moves'])
                and returned['moves'] == decision['moves'], 'handoff trace mismatch')
        if decision.get('budget_fallback'):
            counts['budget_fallbacks'] += 1
            require(returned['frame'] == 499, 'premature fallback')
            continue
        turns = [t for t in records(alarm/'turns.jsonl') if t['status'] == 'completed']
        require([t['stage'] for t in turns] == ['review','select','execute']
                and len({t['thread'] for t in turns}) == 1, 'recovery conversation mismatch')
        counts['three_stage_handoffs'] += 1
    require(expected == handoffs, 'missing adoption')


def validate_stage(groups, ids_by_group):
    """Check complete paired coverage without selecting on success or SPL."""
    groups = list(groups)
    stage = 'open200' if GROUPS[groups[0]][1] == 'opennav100' else 'r2r600'
    audit = dict(utc=utc(), stage=stage, groups={})
    rows = []
    try:
        require(len(groups) == 2 and set(ids_by_group[groups[0]]) == set(ids_by_group[groups[1]]),
                'expected both experts on the same IDs')
        for group in groups:
            ids = ids_by_group[group]
            expert, benchmark, n = GROUPS[group]
            require(len(ids) == len(set(ids)) == n, group+' invalid cohort')
            summary = summarize(group, ids)
            require(summary['scored'] == n and not summary['in_progress']
                    and not summary['blocked_interruptions'], group+' incomplete or blocked')
            with (HERE/group/'paired.csv').open() as stream:
                paired = list(csv.DictReader(stream))
            require([r['episode'] for r in paired] == ids, group+' paired coverage')
            counts = Counter()
            for row in paired:
                folder = OUT/group/'episodes'/row['episode']
                score = read(folder/'scored.json')
                result = score['result']
                attempt = folder/score['attempt']
                try:
                    require(result['expert'] == expert and result['mode'] == 'online', 'wrong policy')
                    require(result['success'] in (0,1) and 0 <= result['spl'] <= 1, 'invalid metrics')
                    require(list(folder.glob('attempt-*/result.json')) == [attempt/'result.json'],
                            'missing or duplicate final result')
                    require(read(attempt/'result.json') == result, 'score differs from saved result')
                    audit_attempt(attempt, result, counts)
                except Exception as exc:
                    raise ValueError(f"{group} episode {row['episode']} {exc}") from exc
                elapsed, segments = interruption_durations(folder, float(row['elapsed_s']))
                rows.append(dict(group=group, benchmark=benchmark, **row, total_wall_s=elapsed,
                                 previous_interruption_s=segments))
            coverage = ('evidence_checks', 'stop_checks', 'recovery_windows', 'mixed_windows',
                        'false_alarms', 'first_window_after_release', 'three_stage_handoffs', 'budget_fallbacks')
            audit['groups'][group] = dict(scored=n, baseline=summary['baseline'], recovery=summary['recovery'],
                takeovers=summary['takeovers'], policy_failures=len(summary['policy_failures']),
                interruptions=len(summary['technical_interruptions']), observed=dict(counts),
                not_observed=[name for name in coverage if not counts[name]])
        path = OUT/(stage+'_paired.csv')
        tmp = path.with_suffix('.tmp')
        with tmp.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        tmp.replace(path)
        audit.update(passed=True, scored=len(rows))
    except Exception as exc:
        audit.update(passed=False, error=str(exc))
        raise
    finally:
        save(OUT/(stage+'_audit.json'), audit)
    return audit
