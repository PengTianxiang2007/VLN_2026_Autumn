"""Fixed new RxR replication, independent of development and prior A-E selections."""
from pathlib import Path
import sys,hashlib
HERE=Path(__file__).resolve().parent
PRIOR=HERE.with_name('run_20261216_evo_confirm_01')
PILOT=HERE.with_name('run_20261217_spatial_01')
sys.path.insert(1,str(PRIOR))
import cohorts as ref
from cohorts import ROOT,sha,read,zipped,now,once,SEED,RES,GUIDE
OUT=ref.OUT.with_name(HERE.name)
PLAN=HERE/'routes.json'


def draw():
    sources,raw,_,_=ref.earlier()
    used={'4'}
    other=read(sources[1])['episodes']
    native={str(r['episode_id']) for r in other}
    for p in [sources[0]]+sources[2:]+[ref.SAMPLE]:
        data=read(p)
        batch=([r for lane in data['lanes'].values() for r in lane] if 'lanes' in data else
               data.get('episodes') or data.get('rxr') or data['paired'])
        used.update(str(r['episode_id']) for r in batch)
    assert used <= {str(e['episode_id']) for e in raw}
    dev=RES/'opennav100/rand100.json.gz'
    def signatures(e):
        route,path,ends,text=ref.tokens(e)
        return route,path,(ends[0],min(ends[1:],ends[:0:-1])),text
    def index(episodes):
        return list(map(set,zip(*map(signatures,episodes))))
    occupied=index([e for e in raw if str(e['episode_id']) in used]+zipped(dev))
    previous=index(e for e in raw if str(e['episode_id']) in native)
    salt='frozen-memory-rxr-eval-f-20261217:'
    def overlap(ep):
        return any(mark in known for mark,known in zip(signatures(ep),previous))
    def rank(ep):
        return overlap(ep),hashlib.sha256((salt+str(ep['episode_id'])).encode()).hexdigest()
    selected=[]
    for ep in sorted(raw,key=rank):
        key=str(ep['episode_id'])
        lang=ep['instruction']['language']
        if key in used or lang not in ('en-US','en-IN') or ep['info']['role']!='guide':continue
        marks=signatures(ep)
        if any(value in taken for value,taken in zip(marks,occupied)):continue
        for value,taken in zip(marks,occupied):taken.add(value)
        scene,route=marks[0]
        selected.append(dict(episode_id=key,scene=scene,trajectory_id=route,language=lang,
                             historical_navigation_overlap=overlap(ep)))
    assert len(selected)>=160
    sample=selected[:160]
    sources.extend([ref.SAMPLE,dev,HERE/'reserve.py',HERE/'native_pair.py'])
    plan=dict(created=now(),seed=SEED,target=150,paired=sample,salt=salt,eligible=len(selected),
              exclusion='Exclude the prior 500 online supervision samples, complete A-E reserves, OpenNav100 and ID 4. '
              'Block episode, scene/route, either direction of path and endpoints, normalized instruction. '
              'Prefer paths absent even from the older 400 native navigation study. First 150 pairs with finite scores; '
              'unused reserves are not analysed. Do not select by performance or transfer any episode state.',
              guide_sha=sha(GUIDE),capture_hashes=ref.capture_sources(),
              sources={str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else p.name:sha(p) for p in sources})
    once(PLAN,plan)
    print('available',len(selected),'without native overlap',sum(not x['historical_navigation_overlap'] for x in sample),
          'plan',sha(PLAN))

if __name__=='__main__':draw()
