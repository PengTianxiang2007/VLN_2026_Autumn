import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from experiments.deviation_progress.vlnverse43.run_20261129_success50_three_01 import run as previous
from core.codex_client import now, sha256
from scripts.run_deviation_progress_review import save

p = previous.pipeline
read = p.read
OLD = previous.OUT
OUT = OLD.parent / HERE.name


def select():
    sample = read(previous.SAMPLE)
    missing = Counter(e for e, _ in read(OLD/'jev/pending.json'))
    eligible = [e for e in sample['episode_ids'] if missing[e] < len(read(OLD/'dataset'/(e+'.json'))['frames'])-1]
    ids = sorted(eligible, key=lambda e: missing[e])[:30]
    assert len(ids) == 30
    save(HERE/'selection.json', dict(episode_ids=ids, missing={e:missing[e] for e in ids},
         original_spl=sum(float(r['SPL']) for r in sample['scores'] if r['episode_id'] in ids)/30,
         git=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(), source_sha256=sha256(Path(__file__))))


def work():
    m = dict(dataset=str(OLD/'dataset'),image_root=str(OLD),cases={})
    p.OUT = p.jev.SOURCE = OLD
    p.q.bench.SOURCE = OUT/'manifest.json'
    p.q.bench.LOCAL = p.q.ENDPOINT
    endpoint,key = p.jev.credentials(p.CRED)
    rows = {}
    for eid in read(HERE/'selection.json')['episode_ids']:
        d = read(OLD/'dataset'/(eid+'.json'))
        scores = []
        seq = [dict(frame=f['frame'],rgb=f['path'],rgb_sha256=f['image'],terminal=f['terminal'],
                    eligible_for_inference=not f['terminal'],rgb_reused=False) for f in d['frames']]
        for i, images in p.jev.windows(seq):
            rel = Path('jev/cases')/eid/f'F{i:04d}'/'result.json'
            if (OLD/rel).exists():
                result = read(OLD/rel)
            elif (OUT/rel).exists():
                result = read(OUT/rel)
            else:
                os.environ['JEV_API_KEY'] = key
                result = p.jev.run_task(dict(episode_id=eid,scene=d['scene'],group='success',frame=i,
                    images=images,question_version='v004',dataset=str(OLD),output=str(OUT/'jev'),
                    endpoint=endpoint,model='jev-1.14.0',attempts=1,timeout=120))
                os.environ.pop('JEV_API_KEY',None)
                if result['phase']!='complete':
                    raise RuntimeError(result['error'])
            scores.append(result['answer']['probability_yes'])
        assert len(scores) == len(seq)-1
        path = OUT/'jev/episodes'/eid/'scores.json'
        save(path,scores)
        sampled = json.loads(subprocess.check_output(['node',str(ROOT/'scripts/replay_jev_online_sampling.cjs'),
            '--input',str(path),'--version','v002','--mode','active'],text=True))
        m['cases'][eid] = sampled['nodes']
        save(p.q.bench.SOURCE,m)
        save(OUT/'status.json',dict(phase='qwen',episode=eid,completed=len(rows),utc=now()))
        for attempt in (1,2):
            folder=OUT/f'attempt_{attempt}'
            (folder/eid).mkdir(parents=True)
            try:
                row=previous.episode_with_targets(eid,sampled['nodes'],folder)
                break
            except Exception as exc:
                row=dict(valid=False,error=repr(exc))
                save(folder/eid/'technical.json',row)
        rows[eid]=row
        save(OUT/'results.json',rows)
    save(OUT/'status.json',dict(phase='finished',completed=len(rows),valid=sum(r['valid'] for r in rows.values()),utc=now()))


if __name__=='__main__':
    if sys.argv[1:]==['worker']:
        try:
            work()
        except Exception as exc:
            save(OUT/'status.json',dict(phase='blocked',error=str(exc),utc=now()))
            raise
    else:
        OUT.mkdir(parents=True,exist_ok=False)
        select()
        with (OUT/'worker.log').open('x') as log:
            proc=subprocess.Popen([sys.executable,'-Bu',__file__,'worker'],cwd=ROOT,stdin=subprocess.DEVNULL,
                stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        save(OUT/'worker.json',dict(pid=proc.pid,utc=now()))
        s=read(HERE/'selection.json')
        print(proc.pid,sum(s['missing'].values()),s['original_spl'])
