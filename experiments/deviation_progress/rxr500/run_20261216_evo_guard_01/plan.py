"""Reserve native RxR recordings without inspecting any outcome."""
import gzip,hashlib,json,os
from datetime import datetime,timezone
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
REPRO=ROOT/'experiments/reproduction/streamvln_rxr'
NATIVE=REPRO/'run_20261208_paired300_01/run.py'
RES=Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets/StreamVLN'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def once(p,data):
    with p.open('x') as f:json.dump(data,f,ensure_ascii=False,indent=2)
def zipped(p):
    with gzip.open(p) as f:return json.load(f)['episodes']
def choose():
    guide=RES/'rxr/val_unseen/val_unseen_guide.json.gz'
    old=[REPRO/'online500_20261201/cohort500.json',REPRO/'run_20261123_01/episodes.json']
    excluded={(e['scene'],str(e['trajectory_id'])) for p in old for e in read(p)['episodes']}
    omitted={str(e['episode_id']) for p in old for e in read(p)['episodes']}
    excluded.update((Path(e['scene_id']).stem,str(e['trajectory_id'])) for e in zipped(RES/'opennav100/rand100.json.gz'))
    salt='evo-rxr-independent-front-20261216:'
    rank=lambda e:hashlib.sha256((salt+str(e['episode_id'])).encode()).hexdigest()
    picks=[]
    for ep in sorted(zipped(guide),key=rank):
        pair=Path(ep['scene_id']).stem,str(ep['trajectory_id'])
        lang=ep['instruction']['language']
        key=str(ep['episode_id'])
        if key in omitted or pair in excluded or lang not in ('en-US','en-IN') or ep['info']['role']!='guide':continue
        excluded.add(pair)
        picks.append(dict(scene=pair[0],trajectory_id=pair[1],episode_id=key,language=lang))
        if len(picks)==180:break
    assert len({e['episode_id'] for e in picks})==180
    once(HERE/'independent.json',dict(created=now(),seed=100,guide_sha=sha(guide),salt=salt,
        source={p.name:sha(p) for p in [NATIVE,HERE/'native.py',HERE/'plan.py',ROOT/'core/rxr_handoff.py',
        ROOT/'backbone/streamvln/streamvln/streamvln_eval_rxr.py']},
        lanes={str(i+1):picks[i::3] for i in range(3)}))
    print('Reserved',len(picks[:150]),len(set(e['scene'] for e in picks[:150])),'scenes')
if __name__=='__main__':choose()
