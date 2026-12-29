"""Reserve English guide paths unseen by the A-F supervision and OpenNav panels."""
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DEVIATION = HERE.parents[2]/'deviation_progress/rxr500'
sys.path.insert(0,str(DEVIATION/'run_20261216_evo_confirm_01'))
import cohorts as c


def marks(ep):
    route,path,ends,text = c.tokens(ep)
    return route,path,(ends[0],min(ends[1:],ends[:0:-1])),text


def draw():
    sources,raw,_,_ = c.earlier()
    native = {str(row['episode_id']) for row in c.read(sources[1])['episodes']}
    used = {'4'}
    split = [sources[0]]+sources[2:]+[c.SAMPLE,DEVIATION/'run_20261217_spatial_02/routes.json']
    for path in split:
        data = c.read(path)
        panel = ([r for lane in data['lanes'].values() for r in lane] if 'lanes' in data else
                 data.get('episodes') or data.get('rxr') or data['paired'])
        used.update(str(r['episode_id']) for r in panel)
    previous = [ep for ep in raw if str(ep['episode_id']) in used]
    assert len(previous)==len(used)
    dev = c.RES/'opennav100/rand100.json.gz'
    taken = set(v for ep in previous+c.zipped(dev) for v in enumerate(marks(ep)))
    historical = set(v for ep in raw if str(ep['episode_id']) in native for v in enumerate(marks(ep)))
    salt='M192-closed-loop-recovery-G-20261218'
    def rank(e):
        return hashlib.sha256((salt+str(e['episode_id'])).encode()).hexdigest()
    selected=[]
    for ep in sorted(raw,key=rank):
        eid=str(ep['episode_id'])
        lang=ep['instruction']['language']
        if eid in used or lang not in ('en-US','en-IN') or ep['info']['role']!='guide':
            continue
        signatures=set(enumerate(marks(ep)))
        if taken & signatures:
            continue
        taken.update(signatures)
        selected.append(dict(episode=eid,scene=Path(ep['scene_id']).stem,language=lang,
                             prior_navigation_only=bool(historical & signatures)))
    print('eligible',len(selected),'without native overlap',sum(not r['prior_navigation_only'] for r in selected))
    assert len(selected)>=50
    payload=dict(split='RxR G',seed=100,salt=salt,selected=selected[:50],guide_sha=c.sha(c.GUIDE),
                 earlier={(str(x.relative_to(c.ROOT)) if x!=dev else dev.name):c.sha(x) for x in split+[dev,sources[1]]})
    c.once(HERE/'rxr_g.json',payload)
    with (HERE/'rxr_g.txt').open('x') as f:
        print(' '.join(r['episode'] for r in selected[:50]),file=f)
    print('G scenes',len({r['scene'] for r in selected[:50]}),'prior native overlap',
          sum(r['prior_navigation_only'] for r in selected[:50]),'SHA256',c.sha(HERE/'rxr_g.json'))


if __name__=='__main__':
    draw()
