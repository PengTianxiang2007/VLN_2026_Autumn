"""Reserve a second paired replication with stricter route separation."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE.with_name('run_20261216_evo_guard_01')
PREVIOUS = HERE.with_name('run_20261216_evo_options_01')
sys.path.insert(1,str(PREVIOUS))
sys.path.insert(2,str(GUARD))
from plan import ROOT, REPRO, RES, NATIVE, read, once, sha, zipped, now

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
OLD_OUT = OUT.with_name(GUARD.name)
PREVIOUS_OUT=OUT.with_name(PREVIOUS.name)
OPEN = HERE.parents[1] / 'opennav100'
SOURCE_A = OPEN / 'run_20261216_evo_transfer_01/reserved.json'
GUIDE = RES / 'rxr/val_unseen/val_unseen_guide.json.gz'
SAMPLE = HERE / 'routes.json'
SEED = 100


def capture_sources():
    names = [HERE / 'cohorts.py', HERE / 'capture.py', NATIVE, ROOT / 'core/rxr_handoff.py',
             ROOT / 'backbone/streamvln/streamvln/streamvln_eval_rxr.py',
             ROOT / 'backbone/streamvln/streamvln/rxr_capture.py',
             ROOT / 'backbone/streamvln/config/vln_rxr.yaml',
             ROOT / 'backbone/asenavln/evaluation.py',
             ROOT / 'backbone/asenavln/vlnverse/adapter.py']
    return {str(path.relative_to(ROOT)): sha(path) for path in names}


def tokens(ep):
    scene=Path(ep['scene_id']).stem
    p=tuple(tuple(x) for x in ep['reference_path'])
    return ((scene,str(ep['trajectory_id'])),
            (scene,min(p,p[::-1])),
            (scene,tuple(ep['start_position']),tuple(ep['goals'][0]['position'])),
            ' '.join(ep['instruction']['instruction_text'].lower().split()))


def earlier():
    sources=[REPRO/'online500_20261201/cohort500.json',REPRO/'run_20261123_01/episodes.json',
             GUARD/'independent.json',PREVIOUS/'routes.json',SOURCE_A,
             OPEN/'run_20261216_evo_transfer_02/reserved.json']
    prior=[r for path in sources[:2] for r in read(path)['episodes']]
    prior.extend(r for lane in read(sources[2])['lanes'].values() for r in lane)
    prior.extend(read(sources[3])['paired'])
    prior.extend(r for path in sources[4:] for r in read(path)['rxr'])
    ids={str(r['episode_id']) for r in prior}|{'4'}
    refs=zipped(GUIDE)
    previous=[ep for ep in refs if str(ep['episode_id']) in ids]
    assert len(previous)==len(ids)
    previous+=zipped(RES/'opennav100/rand100.json.gz')
    occupied=list(map(set,zip(*map(tokens,previous))))
    return sources,refs,ids,occupied


def make():
    sources,refs,ids,occupied=earlier()
    salt='evo-remaining-english-guide-confirmation-20261216:'
    order=lambda e:hashlib.sha256((salt+str(e['episode_id'])).encode()).hexdigest()
    eligible=[]
    for ep in sorted(refs,key=order):
        key=str(ep['episode_id'])
        language=ep['instruction']['language']
        if key in ids or ep['info']['role']!='guide' or language not in ('en-US','en-IN'):
            continue
        marks=tokens(ep)
        if any(value in taken for value,taken in zip(marks,occupied)):
            continue
        for value,taken in zip(marks,occupied):
            taken.add(value)
        scene,route=marks[0]
        eligible.append(dict(episode_id=key,scene=scene,trajectory_id=route,language=language))
    assert len(eligible)>=170
    plan=dict(created=now(),seed=SEED,target=150,paired=eligible[:170],salt=salt,
              eligible=len(eligible),guide_sha=sha(GUIDE),capture_hashes=capture_sources(),
              split_hashes={str(p.relative_to(ROOT)):sha(p) for p in sources},
              exclusion='Previous route lists including full C and D reserves, and OpenNav. '
                        'Exclude scene/trajectory, normalized text, same or reversed reference '
                        'path, and same start-goal pair. Take first 150 pairs with finite scores.')
    once(SAMPLE,plan)
    print(now(),'reserved',len(plan['paired']),'unique pool',len(eligible),sha(SAMPLE))


if __name__=='__main__':
    make()


