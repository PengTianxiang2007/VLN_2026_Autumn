"""Recover each original policy proposal and validate its alignment against the action trace."""
import collections
import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT/"experiments")
ASENA = ROOT/"outputs/reproduction/asenavln_opennav100/run_20261212_01"
STREAM = OUT.parent/"run_20261211_online_01"
LANES = [STREAM/"lane0", STREAM/"lane1"]


def load_jsonl(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def asena_plans():
    plans = collections.defaultdict(list)
    for line in (ASENA/"run.log").read_text().splitlines():
        if not line.startswith('{"episode_id":') or '"generated": true' not in line:
            continue
        r = json.loads(line)
        # The official controller overrides an empty sequence or a stuck prediction with STOP.
        actions = [0] if r.get("reason") == "stuck" else (r["actions"] or [0])
        plans[int(r["episode_id"])].append([r["step"], actions])
    return plans


def stream_plans(lane):
    plans, pending, step = {}, [], 0
    for line in (lane/"navigation.log").read_text().splitlines():
        m = re.search(r'\] actions (\[[0-3, ]*\])\s*$', line)
        if m:
            actions = json.loads(m[1]) or [0]
            pending.append([step, actions])
            step += len(actions)
        end = re.search(r'scene_episode \w+_(\d+) success:', line)
        if end:
            assert pending and int(end[1]) not in plans
            plans[int(end[1])] = pending
            pending, step = [], 0
    assert not pending
    return plans


def make_case(task):
    name, directory, row, plans, old = task
    eid = int(row['episode_id'])
    capture = directory/row["capture"]
    trace = load_jsonl(capture/"trace.jsonl")
    info = json.loads((capture/"episode.json").read_text())
    actual = [v['action_id'] for v in trace[1:]]
    assert info['instruction'].strip() == row['episode_instruction'].strip()
    assert int(info['episode_id']) == eid and info['scene_id'] == row['scene_id']
    assert [v['step'] for v in trace] == list(range(row['frames']))
    assert trace[0]['action_id'] is None and trace[-1]['terminal']
    assert len(actual) == row['steps'] == int(old['frames']) - 1
    assert int(old['seed']) == row.get('seed',100) == 100 and int(old['success']) == row['success']
    assert abs(float(old['spl']) - row['spl']) < 0.00001
    proposed = []
    for t, actions in plans:
        assert t == len(proposed) and t < len(actual), (name,eid,t,len(proposed))
        proposed.extend(actions)
    assert proposed[:len(actual)] == actual, (name,eid,proposed[-10:],actual[-10:])
    assert len(proposed)==len(actual) or len(actual)==500 or actual[-1]==0
    return dict(key=f"{name}-{eid}", backbone=name, episode_id=eid, seed=100,
                scene=row['scene_id'], instruction=info['instruction'].strip(), capture=str(capture.relative_to(ROOT)),
                steps=len(actual), success=int(row['success']), spl=row['spl'], plans=plans, actions=actual,
                qwen_B=int(old['B']) if old['alarm']=='1' else None, qwen_terminal=bool(int(old['terminal_only'])))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    tasks=[]
    for name, dirs in [('asena',[ASENA]), ('streamvln',LANES)]:
        path=OUT.parent/f'run_20261213_{name}_replay_01/episodes.csv'
        with path.open(encoding='utf-8-sig') as stream:
            old={int(r['episode_id']):r for r in csv.DictReader(stream)}
        for directory in dirs:
            by_id=asena_plans() if name=='asena' else stream_plans(directory)
            for r in load_jsonl(directory/'result.json'):
                eid=int(r['episode_id'])
                tasks.append((name,directory,r,by_id[eid],old[eid]))
    with ThreadPoolExecutor(12) as pool:
        cases=list(pool.map(make_case,tasks))
    assert len(cases)==len({c['key'] for c in cases})==200
    assert len({(c['episode_id'],c['scene'],c['instruction']) for c in cases})==100
    counts={}
    for name in ['streamvln','asena']:
        rows=[r for r in cases if r['backbone']==name]
        counts[name]=dict(episodes=len(rows), frames=sum(r['steps']+1 for r in rows),
                          success=sum(r['success'] for r in rows), spl=sum(r['spl'] for r in rows)/len(rows),
                          decisions=sum(len(r['plans']) for r in rows),
                          moon=sum(0 not in a for r in rows for t,a in r['plans']))
    data=json.dumps(sorted(cases,key=lambda r:r['key']),ensure_ascii=False).encode()
    dest=OUT/'cases.json'
    if dest.exists():assert dest.read_bytes()==data
    else:dest.write_bytes(data)
    info=dict(counts=counts,sha256=hashlib.sha256(data).hexdigest())
    (OUT/'inputs.json').write_text(json.dumps(info,indent=2))
    print(info)

if __name__=="__main__":
    main()
