from datetime import datetime, timezone
import json
from pathlib import Path
import statistics

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
OUT = PROJECT / 'outputs' / HERE.relative_to(PROJECT / 'experiments')
BASE = Path('/mnt/fdu/gezuhao/workspace/PengTianxiang')
UPSTREAM = BASE / 'resources/software/NavGPT-3'
ASSETS = BASE / 'resources/assets/StreamVLN'
MODEL = BASE / 'resources/models/NavGPT3-8B'
def now():
    return datetime.now(timezone.utc).isoformat()
def read(path):
    return json.loads(path.read_bytes())
def save(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
    temp.replace(path)
def report():
    scores = [read(p) for p in sorted((OUT/'scores').glob('*.json'))]
    total = len(scores)
    def metrics(key):
        rows = [s[key] for s in scores]
        return dict(successes=sum(int(v['success']) for v in rows),scored=total,
                    sr=statistics.mean(v['success'] for v in rows) if rows else None,
                    mean_spl=statistics.mean(v['spl'] for v in rows) if rows else None)
    times = [s['timing']['episode_wall_s'] for s in scores]
    summary = dict(updated_at=now(),requested=300,scored=total,navgpt3=metrics('metrics'),
                   streamvln=metrics('streamvln'),episode_wall_sum_s=sum(times),
                   episode_wall_mean_s=statistics.mean(times) if times else None,
                   episode_wall_median_s=statistics.median(times) if times else None,
                   policy_request_sum_s=sum(s['timing']['policy_request_s'] for s in scores))
    save(OUT/'summary.json',summary)
    return scores
