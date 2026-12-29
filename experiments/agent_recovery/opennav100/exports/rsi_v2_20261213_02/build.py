"""Export the recorded OpenNav100 example. No model or simulator is needed."""
from pathlib import Path
import base64
import json

here = Path(__file__).resolve().parent
root = here.parents[4]
data = root / 'outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6'
target = root / 'outputs' / here.relative_to(root / 'experiments')
target.mkdir(parents=True, exist_ok=True)

def read(p):
    return json.loads(p.read_bytes())

def from_trial(n):
    episode = data / f'round_{n}/episode-70'
    score = read(episode / 'score.json')
    return episode / score['attempt'], score

attempt, score = from_trial(5)
next_attempt, after = from_trial(6)
assert score['seed'] == after['seed'] == 100
assert score['success'] and after['success'] and len(score['interventions']) == 1
intervention = attempt / 'intervention_01'
alarm = read(intervention / 'checkpoints.json')['alarm']
assert [alarm[k] for k in ('A', 'B', 'available_at')] == [58, 66, 76]
assert score['interventions'][0]['global_frame'] == 104
assert 'cases/episode-70.md' in read(next_attempt / 'intervention_01/memory_usage.json')['injected']
capture, = attempt.glob('capture/*/*/*')
poses = {}
for raw in (capture / 'trace.jsonl').read_text().splitlines():
    r = json.loads(raw)
    poses[r['step']] = r['pose']
for raw in (attempt / 'actions.jsonl').read_text().splitlines():
    r = json.loads(raw)
    poses[r['frame_id']] = r['after']

def pose(i):
    p = poses[i]
    x, _, z = p['xyz']
    _, b, _, d = p['quaternion_xyzw']
    return [round(v, 4) for v in [x,z,-2*b*d,2*b*b-1]]

def asset(i):
    png = capture / f'{i:04}.png' if i < 76 else attempt / 'frames' / f'{i:05}.png'
    return 'data:image/png;base64,' + base64.b64encode(png.read_bytes()).decode('ascii')

cohort = read(data / 'cohort.json')
assert cohort['seed'] == 100
original = next(c['instruction'] for c in cohort['cases'] if c['case'] == 'episode-70')
summaries = [read(data / f'round_{n}/summary.json') for n in range(1,7)]
summary = [s['current'] for s in summaries]
assert all(s['scored'] == 100 for s in summary)
payload = dict(xz=[pose(i) for i in range(137)], original=original, handoff=score['interventions'][0]['next_instruction'],
               shots={i:asset(i) for i in [12,0,5,21,28,41,51,58,62,66,71,76,82,88,94,99,104,110,116,121,126,131,136]},
               rounds=summary, baseline=summaries[0]['original'])
payload['views'] = {i:'data:image/png;base64,' + base64.b64encode((next_attempt/'frames'/f'{i:05}.png').read_bytes()).decode('ascii') for i in [77,92,137]}
html = (here/'template.html').read_text()
for name in ('style.css', 'floor.js', 'app.js'):
    html = html.replace('@@' + name + '@@', (here/name).read_text())
html = html.replace('@@data@@', json.dumps(payload, ensure_ascii=False, separators=(',',':')).replace('</',r'<\/'))
assert '@@' not in html
(target/'index.html').write_text(html)
print(target/'index.html')
