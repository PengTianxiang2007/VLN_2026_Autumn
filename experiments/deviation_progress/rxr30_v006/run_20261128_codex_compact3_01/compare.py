"""Compare accepted review calls and alarm boundaries for a completed pair of runs."""
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')


def read(path):
    return json.loads(path.read_bytes())


def summarize(folder):
    result = read(folder/'review/result.json')
    outcome = read(folder/'outcome.json')
    calls = []
    for turn in sorted((folder/'review/codex/turns').iterdir()):
        response = read(turn/'response.json')
        label = turn.name.split('_', 2)[2]
        stage = ('other' if label in ('initialization', 'terminal_observation')
                 else 'deviation' if label.startswith('deviation_') else 'checkpoint')
        valid = response['status'] == 'ok' and not (turn/'invalid_answer.json').exists()
        calls.append({'stage':stage, 'accepted':valid, 'seconds':response['elapsed_seconds'],
                      'chars':len((turn/'final.txt').read_text().strip()) if valid else None})
    return {
        'nodes':[n['index'] for n in result['effective_nodes']],
        'candidates':len(result['decisions']), 'reviews':len(result['deviation_reviews']),
        'alarms':{k:outcome[k] for k in ('interval','rollback_target','alarm_available_frame')},
        'turns':calls, 'seconds':round(sum(c['seconds'] for c in calls), 3),
        'decisions':{d['current_id']:[d['previous_id'], d['action']] for d in result['decisions']},
        'judgments':[[d['previous_frame'],d['current_frame'],d['answer']['verdict']] for d in result['deviation_reviews']]}


def main():
    plan = read(OUT/'plan.json')
    sources = {'original':Path(plan['original_run']), 'short':OUT}
    pairs = {eid:{k:summarize(p/eid) for k,p in sources.items()} for eid in plan['ids']}
    stats = {}
    for arm in sources:
        calls = [c for pair in pairs.values() for c in pair[arm]['turns']]
        stage_stats = {}
        for stage in ('checkpoint','deviation','other'):
            selected = [r for r in calls if r['stage'] == stage and r['accepted']]
            stage_stats[stage] = {'accepted':len(selected), 'median_seconds':median(r['seconds'] for r in selected),
                                  'median_chars':median(r['chars'] for r in selected)}
        stats[arm] = {'stages':stage_stats, 'total_calls':len(calls),
                      'total_seconds':round(sum(r['seconds'] for r in calls),3),
                      'failed_attempts':sum(not c['accepted'] for c in calls)}
    dest = OUT/'comparison.json'
    dest.write_text(json.dumps({'cases':pairs,'summary':stats},ensure_ascii=False,indent=2)+'\n')
    for eid, pair in pairs.items():
        print(eid, {k:{f:v[f] for f in ('nodes','candidates','reviews','alarms','seconds')} for k,v in pair.items()})
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
