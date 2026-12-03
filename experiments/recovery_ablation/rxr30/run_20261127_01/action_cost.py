"""Count executed movement actions on the intersection of formally scored episodes."""
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import mean, median

record = Path(__file__).resolve().parent
root = next(p for p in record.parents if (p / 'AGENTS.md').is_file())
run = root / 'outputs' / record.relative_to(root / 'experiments')
load = lambda p: json.loads(p.read_bytes())
manifest = load(run/'manifest.json')
arms = manifest['arms']
movements = {'MOVE_FORWARD','TURN_LEFT','TURN_RIGHT'}
rows = []
missing = []
for eid in manifest['episodes']:
    folders = {a: run/'cases'/eid/a for a in arms}
    if any(not (d/'score.json').is_file() for d in folders.values()):
        missing.append(eid)
        continue
    frames = load(Path(manifest['dataset'])/(eid+'.json'))['frames']
    for arm,folder in folders.items():
        score = load(folder/'score.json')
        end = len(frames)-1
        actions = Counter()
        if score['triggered']:
            trace = Path(score['source']).parent
            end = load(trace/'placement.json')['frame']
            for line in (trace/'calls.jsonl').read_text().splitlines():
                call = json.loads(line)
                if call['method']=='step' and call['action'] in ('turn_left','turn_right','forward'):
                    actions[call['action']] += 1
            assert sum(actions.values()) == score['moves']
        prefix = Counter(f['action'] for f in frames[:end+1])
        assert set(prefix) <= movements | {None,'STOP'}
        prefix_steps = sum(prefix[k] for k in movements)
        recovery_steps = sum(actions.values())
        rows.append(dict(episode=eid,arm=arm,success=int(score['success']),spl=score['spl'],
                         baseline_success=int(score['original']['success']),baseline_spl=score['original']['spl'],
                         triggered=score['triggered'],last_original_frame=end,
                         prefix_steps=prefix_steps,recovery_steps=recovery_steps,total_steps=prefix_steps+recovery_steps,
                         forward=prefix['MOVE_FORWARD']+actions['forward'],
                         turns=prefix['TURN_LEFT']+prefix['TURN_RIGHT']+actions['turn_left']+actions['turn_right']))
groups = {a:{r['episode']:r for r in rows if r['arm']==a} for a in arms}
by_arm = {}
for a,group in groups.items():
    g = list(group.values())
    triggered = [r for r in g if r['triggered']]
    successes = sum(r['success'] for r in g)
    by_arm[a] = dict(n=len(g),success=successes,spl=mean(r['spl'] for r in g),
        baseline_success=sum(r['baseline_success'] for r in g),baseline_spl=mean(r['baseline_spl'] for r in g),
        triggered=len(triggered),recovery_if_triggered=mean(r['recovery_steps'] for r in triggered) if triggered else None,
        mean={k:mean(r[k] for r in g) for k in ('prefix_steps','recovery_steps','total_steps','forward','turns')},
        total=sum(r['total_steps'] for r in g),median_total=median(r['total_steps'] for r in g),
        steps_per_success=sum(r['total_steps'] for r in g)/successes if successes else None)
pairs = {}
for a in arms:
    if a=='full':continue
    pairs[a]={}
    for cohort in ('all','both_success'):
        data=[(r,groups[a][e]) for e,r in groups['full'].items() if cohort=='all' or r['success'] and groups[a][e]['success']]
        if not data:continue
        xs=[r['total_steps'] for r,_ in data]; ys=[r['total_steps'] for _,r in data]
        pairs[a][cohort]=dict(n=len(xs),full_mean=mean(xs),other_mean=mean(ys),saving_pct=100*(1-sum(xs)/sum(ys)),
              fewer=sum(x<y for x,y in zip(xs,ys)),equal=sum(x==y for x,y in zip(xs,ys)),more=sum(x>y for x,y in zip(xs,ys)))
ids=[e for e in groups['full'] if all(groups[a][e]['success'] for a in arms)]
summary=dict(excluded=missing,arms=by_arm,paired=pairs,all_four_success_ids=ids,
             all_four_success_means={a:mean(groups[a][e]['total_steps'] for e in ids) for a in arms} if ids else {})
dest=run/'analysis'/f'action_cost_common{len(groups["full"])}'
dest.mkdir(parents=True,exist_ok=True)
with (dest/'episode_steps.csv').open('w',newline='') as out:
    w=csv.DictWriter(out,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
(dest/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False))
