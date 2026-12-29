"""Preselect fresh, paired RxR routes and name the ASENA validation cohort."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE.with_name('run_20261216_evo_guard_01')
sys.path.insert(0, str(GUARD))
from plan import ROOT, REPRO, RES, NATIVE, read, once, sha, zipped, now

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
OLD_OUT = OUT.with_name(GUARD.name)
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


def make():
    sources = [REPRO / 'online500_20261201/cohort500.json', REPRO / 'run_20261123_01/episodes.json']
    prev = [r for p in sources for r in read(p)['episodes']]
    prev += [r for lane in read(GUARD / 'independent.json')['lanes'].values() for r in lane]
    used = {(r['scene'], str(r['trajectory_id'])) for r in prev}
    used.update((Path(e['scene_id']).stem, str(e['trajectory_id']))
                for e in zipped(RES / 'opennav100/rand100.json.gz'))
    ids = {str(r['episode_id']) for r in prev} | {'4'}  # Initial ASENA integration run.
    raw = zipped(GUIDE)
    paths = {str(e['reference_path']) for e in raw if str(e['episode_id']) in ids}
    texts = {e['instruction']['instruction_text'].strip() for e in raw if str(e['episode_id']) in ids}
    salt = 'evo-two-experts-paired-20261216:'
    rank = lambda e: hashlib.sha256((salt + str(e['episode_id'])).encode()).hexdigest()
    fresh = []
    for ep in sorted(raw, key=rank):
        scene, route = Path(ep['scene_id']).stem, str(ep['trajectory_id'])
        key = str(ep['episode_id'])
        lang = ep['instruction']['language']
        path, text = str(ep['reference_path']), ep['instruction']['instruction_text'].strip()
        if lang not in ('en-US', 'en-IN') or ep['info']['role'] != 'guide':
            continue
        if key in ids or (scene, route) in used or path in paths or text in texts:
            continue
        used.add((scene, route))
        paths.add(path)
        texts.add(text)
        fresh.append(dict(episode_id=key, scene=scene, trajectory_id=route, language=lang))
        if len(fresh) == 165:
            break
    a = [dict(episode_id=str(r['episode_id']), scene=r['scene'],
              trajectory_id=str(r['trajectory_id']), language=r['language']) for r in read(SOURCE_A)['rxr']]
    assert len(a) == 150 and len(fresh) == 165
    assert len({x['episode_id'] for x in a + fresh}) == 315
    once(SAMPLE, dict(created=now(), seed=SEED, target=150, validation_asena=a,
        paired=fresh, salt=salt, guide_sha=sha(GUIDE), capture_hashes=capture_sources(),
        split_hashes={str(p.relative_to(ROOT)):sha(p) for p in sources+[SOURCE_A,GUARD/'independent.json']},
        eligibility='First 150 pairs with finite official scores in the fixed order. No selection by outcome. Record technical exclusions and any unused reserves.'))
    print(now(), 'validation', len(a), 'paired', len(fresh[:150]),
          'scenes', len({r['scene'] for r in fresh[:150]}), 'reserve', len(fresh[150:]))


if __name__ == '__main__':
    make()
