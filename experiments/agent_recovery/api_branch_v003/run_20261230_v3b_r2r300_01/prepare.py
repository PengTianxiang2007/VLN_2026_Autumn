"""Pin an independent R2R cohort before observing scores. No GPU or API access."""
import csv, gzip, hashlib, io, json, os, random, sys
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT))
from core.paths import resource_root
from core.seeding import SEED_SCHEME
from scripts.evo_workers import digest, freeze, save, utc
from scripts.run_branch_recovery import configuration

OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=HERE.parent.parent/'api_branch_v001/run_20261230_v3b_rxr_de_01'
PREV=ROOT/'outputs'/OLD.relative_to(ROOT/'experiments')
ABL=HERE.parent.parent/'codex_branch_v002/run_20261230_v3b_opennav_memory_01'
CTL=OUT/'handoff'
GROUPS={'stream_r2r300':('streamvln','r2r',300),'asena_r2r300':('asenavln','r2r',300)}
CAP=15
def read(path):
    return json.loads(path.read_bytes())
def pin(path, data):
    if path.exists():
        if path.read_bytes()!=data: raise ValueError('Pinned input changed: '+str(path))
    else: path.write_bytes(data)
def signature(text):
    return hashlib.sha256(text.encode()).hexdigest()
def cohort():
    data=resource_root()/'assets/StreamVLN'
    src=data/'r2r/val_unseen/val_unseen.json.gz'
    other=data/'opennav100/rand100.json.gz'
    with gzip.open(src) as f: entries=json.load(f)['episodes']
    with gzip.open(other) as f: prior=json.load(f)['episodes']
    assert len(entries)==1839 and len(prior)==100
    def route(x): return str(x['trajectory_id'])
    def instr(x): return x['instruction']['instruction_text']
    skip={route(e) for e in prior}
    texts={instr(e) for e in prior}
    buckets=defaultdict(list)
    for x in entries:
        if route(x) not in skip and instr(x) not in texts:
            buckets[route(x)].append(x)
    rng=random.Random(2)
    rows=[]
    for key in rng.sample(sorted(buckets,key=int),len(buckets)):
        items=sorted(buckets[key],key=lambda x:int(x['episode_id']))
        items=[x for x in items if instr(x) not in texts]
        if not items: continue
        x=rng.choice(items)
        texts.add(instr(x))
        scene=Path(x['scene_id']).stem
        for model,_,_ in GROUPS.values():
            p=ROOT/'backbone'/model/'data/scene_datasets'/x['scene_id']
            assert p.is_file() and p.with_suffix('.navmesh').is_file(),p
        rows.append(dict(episode=str(x['episode_id']),trajectory=key,scene=scene,
                         instruction=signature(instr(x)),seed=100,subset='R2R'))
        if len(rows)==300:break
    assert len(rows)==len({r['episode'] for r in rows})==len({r['trajectory'] for r in rows})==300
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    pin(HERE/'cohort.csv',s.getvalue().encode())
    return rows,dict(source=digest(src),excluded=digest(other),sample_seed=2,eligible_routes=len(buckets),
                     unique_routes=300,scenes=len({r['scene'] for r in rows}))
def prepare():
    os.umask(0o077)
    CTL.mkdir(parents=True,exist_ok=True)
    rows,metadata=cohort()
    ids=[r['episode'] for r in rows]
    _,_,deps=configuration()
    assert digest(HERE/'routes.py')==digest(OLD/'routes.py')
    assert digest(OLD/'b.md')==read(OLD.parent/'locked.json')['prompt_sha256']
    pin(HERE/'b.md',(OLD/'b.md').read_bytes())
    pin(HERE/'cohort.json',(json.dumps(metadata,indent=2)+'\n').encode())
    for g,(expert,bench,n) in GROUPS.items():
        folder=HERE/g
        folder.mkdir(exist_ok=True)
        pin(folder/'episodes.txt',(''.join(i+'\n' for i in ids)).encode())
        file=folder/'native.json'
        if not file.exists(): save(file,dict(expert=expert,benchmark=bench,seed=100,budget=500,episodes={}))
        old=PREV/g.replace('r2r','rxr')/'launch.json'
        prev=read(old)['protocol']
        assert (prev['expert'],prev['benchmark'],prev['seed'],prev['budget'],prev['supervisor_seed'],prev['max_interventions'],prev['max_recovery'])==(expert,'rxr',100,500,2,3,CAP)
        assert prev['threads']==[['review','select','execute']] and prev['max_external_moves_per_takeover'] is None
        assert all(t.strip() in (HERE/'b.md').read_text() for t in prev['navigation_prompts'].values())
        files=[*deps,*HERE.glob('*.py'),HERE/'b.md',HERE/'start.sh',HERE/'cohort.csv',HERE/'cohort.json',
               folder/'episodes.txt',HERE/'efficiency/ledger.py',ABL/'efficiency/collect.py',
               *(ROOT/'scripts/v3b_pool').glob('*.py'),
               *[ROOT/'scripts'/f for f in ('v3b_api_pool.py','run_parallel_branch.py','run_branch_recovery.py')],
               *[ROOT/'core'/f for f in ('seeding.py','v3b_responses.py','recovery_responses.py','recovery_harness.py','rsi_harness.py')],
               ROOT/'backbone/streamvln/config/vln_rxr.yaml',ROOT/'backbone/streamvln/streamvln/rxr_dataset.py']
        if expert=='asenavln':
            files.extend(ROOT/'backbone/asenavln'/p for p in ('rsi.py','evaluation.py','vlnverse/adapter.py'))
        for variant,base in [('native',OUT/'native'),('recovery',OUT)]:
            out=base/g
            for sub in ['workers','episodes']:(out/sub).mkdir(parents=True,exist_ok=True)
            proto=dict(prev,ids=ids,benchmark=bench,controller='api_v3b_r2r_'+variant,mode=variant,
                       prerequisite=OLD.name,reference='fresh paired native',source_launch=digest(old),
                       stream_prompt_rng=SEED_SCHEME,cohort=metadata)
            if variant=='native':
                proto.update(controller='native_r2r',navigation_prompts={},max_recovery=0,
                             max_interventions=0,threads=[],network='none',supervisor_seed=None)
            freeze(out,files,proto)
            assert read(out/'launch.json')['protocol']['ids']==ids
    return ids
if __name__=='__main__':
    print(len(prepare()))
