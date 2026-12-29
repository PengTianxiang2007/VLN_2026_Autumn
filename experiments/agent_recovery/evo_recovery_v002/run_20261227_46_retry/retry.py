"""Repeated start with precommitted masks, action-only learning and matched controls."""
from collections import Counter
import fcntl
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'run_20261226_36_frozen'))
import fixed
from scripts.evo_workers import digest, save, utc
from scripts.evo_episodes import read, once
from core.evo_continuation.episode import hash_json
from core.evo_turnback.controller import feedback
from core.evo_turnback.arc import empty, update, threshold, experience

ROOT = fixed.ROOT
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
STAGES = ('open', 'r2r')
# The first retry uses R1 for both policies. Always play a second retry for F0
# so that a competitor's success or failure cannot affect the paired data.
POLICIES = {
    'live': ('live', 'live'), 'frozen': ('frozen', 'frozen'),
    'initial': ('initial', 'initial'), 'ninety': ('ninety', 'ninety'),
    'arrival': ('arrival', 'arrival'), 'ninety_arrival': ('ninety', 'arrival'),
    'arrival_ninety': ('arrival', 'ninety'), 'native': ('native', 'native'),
    'clear': ('clear', 'clear')
}


def folder(dest, k, e):
    return dest / f'round{k}' / ('episode-' + e)


def state(dest, k):
    return dest / f'R{k}.json'


def controls(dest, k):
    if k == 0:
        return None
    return dict(fixed.CONTROLS, frozen=threshold(read(state(dest, 1))))


def allocation(dest, k, ids):
    if k == 0:
        return ids
    subset = read(dest / 'F0.json')['eids']
    assert subset == [e for e in ids if e in subset]
    return subset


def signals(dest, k, ids):
    # The updater accepts no episode metadata, ground truth or alternative arm.
    obs = []
    for e in ids:
        v = read(folder(dest, k, e) / 'actions_only.json')
        if v is None:
            continue
        assert set(v) == {'correction', 'after'}
        assert 'F' in v['correction'] and 1 <= len(v['correction']) <= 52
        assert 1 <= len(v['after']) <= 32
        obs.append(experience(**v))
    return obs


def lock_next(dest, k, ids):
    """Pure action update. This function needs only Rk and the action views."""
    assert k in (0, 1)
    before = read(state(dest, k))
    obs = signals(dest, k, ids)
    after = update(before, obs)
    p = dest / f'update{k+1}.json'
    stamp = read(p)['utc'] if p.exists() else utc()
    once(p, dict(utc=stamp, n=len(ids), generation=k+1,
                 before=hash_json(before), after=hash_json(after),
                 angle=threshold(after), events=dict(Counter(t for _, t in obs)),
                 trace=hash_json(obs)))
    once(state(dest, k+1), after)
    return after


def failure_mask(dest, k, ids):
    # Only the scheduler reads the selected terminal success bit and only after
    # committing the new state. The second mask is for sensitivity analysis.
    assert state(dest, k+1).is_file()
    remaining = [e for e in ids if not read(folder(dest, k, e) / 'scored.json')['outcomes']['live']['success']]
    p = dest / f'F{k}.json'
    stamp = read(p)['utc'] if p.exists() else utc()
    once(p, dict(utc=stamp, n=len(ids), state=digest(state(dest, k+1)),
                 eids=remaining))


def finish(dest, k, ids):
    with (dest / 'advance.lock').open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        if not all((folder(dest, k, e) / 'scored.json').is_file() for e in ids):
            return False
        # Only the pre-control projection is available to lock_next.
        assert all((folder(dest,k,e)/'actions_only.json').is_file() for e in ids)
        if k < 2:
            lock_next(dest, k, ids)
            failure_mask(dest, k, ids)
        else:
            once(dest / 'complete.json', dict(last=digest(state(dest, k)),
                 masks=[digest(dest / f'F{j}.json') for j in (0, 1)], n=len(ids)))
        return True


def validate_prior():
    """Check completion by file existence. No single-run state or trajectory enters this trial."""
    assert all((fixed.folder(q['block'], q['eid']) / 'scored.json').is_file() for q in fixed.rows())


def source_files():
    files, code = fixed.train.base.resources()
    files += [HERE / n for n in ['retry.py', 'selected.py', 'run_retry.py', 'score_retry.py', 'test_retry.py', 'start.sh']]
    files += [HERE.parent / n for n in ('paired.py', 'geometry.py')]
    files += [fixed.HERE / 'fixed.py', fixed.HERE / 'partition.csv', fixed.BASE / 'partition.py',
              fixed.LONG / 'split.py', fixed.TRAIN / 'learn_scenes.py', fixed.train.SPEC,
              ROOT / 'scripts/evo_episodes.py', ROOT / 'scripts/evo_train_env.py',
              ROOT / 'scripts/evo_workers.py', ROOT / 'tests/test_evo_episodes.py']
    files += list((ROOT / 'core/evo_recovery').glob('*.py'))
    files += [ROOT / path for path in ('core/paths.py','core/rxr_handoff.py',
               'backbone/streamvln/streamvln/streamvln_eval_rxr.py','backbone/streamvln/config/vln_r2r.yaml',
               'scripts/evaluate.py')]
    return files, code


def signature():
    files, code = source_files()
    return hash_json(dict(sources={str(x.relative_to(ROOT)): digest(x) for x in sorted(set(files))}, moon=code))


if __name__ == '__main__':
    print(signature())
