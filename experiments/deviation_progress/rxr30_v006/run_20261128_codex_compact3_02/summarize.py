"""Summarize completed attempts and report current trajectory progress from disk."""
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import json
from statistics import mean, median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')


def read(path):
    return json.loads(path.read_bytes())


def describe(values):
    if not values:
        return {'count': 0}
    return dict(count=len(values), total=round(sum(values),3), mean=round(mean(values),3),
                median=round(median(values),3))


def report(run, ids):
    stages = defaultdict(list)
    phases = defaultdict(list)
    attempts = []
    cases = {}
    failures = []
    for eid in ids:
        folder = run/eid/'review'
        state = read(folder/'state.json') if (folder/'state.json').exists() else {}
        entry = {'status':state.get('status','pending'), 'candidates':state.get('processed',0),
                 'reviews':state.get('deviation_reviews',0)}
        cases[eid] = entry
        if (folder.parent/'outcome.json').is_file():
            result = read(folder/'result.json')
            outcome = read(folder.parent/'outcome.json')
            entry.update(nodes=[n['index'] for n in result['effective_nodes']],
                         alarm_frame=outcome['alarm_available_frame'], target=outcome['rollback_target'],
                         last_interval=outcome['interval'],
                         wall_seconds=round((datetime.fromisoformat(state['completed_at'])-
                                             datetime.fromisoformat(state['started_at'])).total_seconds(),3))
        for turn in sorted((folder/'codex/turns').glob('turn_*')):
            label = turn.name.split('_',2)[2]
            if not (turn/'response.json').is_file():
                entry['inflight'] = label
                continue
            response = read(turn/'response.json')
            attempts.append(response['elapsed_seconds'])
            if response['status']!='ok' or (turn/'invalid_answer.json').is_file():
                failures.append(str(turn.relative_to(run)))
                continue
            if label.startswith('deviation_'):
                stage = read(turn/'request.json')['metadata']['mode']
            else:
                stage = {'initialization':'session_init','terminal_observation':'end_observation'}.get(label,'checkpoint')
            stages[stage].append(response['elapsed_seconds'])
            timings = turn/'event_timing.jsonl'
            if timings.is_file():
                events={}
                for line in timings.read_text().splitlines():
                    event=json.loads(line)
                    events.setdefault(event['event'],event['elapsed_seconds'])
                for key,start,end in [('launch_to_thread','cli.launch','thread.started'),
                                      ('thread_to_turn','thread.started','turn.started'),
                                      ('turn_to_complete','turn.started','turn.completed'),
                                      ('complete_to_exit','turn.completed','cli.exit')]:
                    if start in events and end in events:
                        phases[key].append(events[end]-events[start])
    return {'cases':cases,'stages':{k:describe(v) for k,v in stages.items()},
            'event_intervals':{k:describe(v) for k,v in phases.items()},
            'all_attempt_seconds':describe(attempts),'failed_attempts':failures}


def main():
    plan=read(OUT/'plan.json')
    status=read(OUT/'status.json')
    ids = status.get('requested_episodes', plan['ids'])
    result={'status':status, 'repeat':report(OUT,ids), 'original':report(Path(plan['original_run']),ids)}
    temp=OUT/'timing_summary.tmp'
    temp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    temp.replace(OUT/'timing_summary.json')
    print(json.dumps(result['repeat'],ensure_ascii=False))


if __name__=='__main__':
    main()
