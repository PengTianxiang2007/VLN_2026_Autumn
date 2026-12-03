"""Replay the same 100 frozen trajectories using the historical English rules."""
import fcntl
import hashlib
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from experiments.deviation_progress.rxr30_v006.run_20261202_deepseek500_random100_01 import run as engine

OLD = engine.HERE
OLD_OUT = engine.OUT
OUT = OLD_OUT.with_name(HERE.name)
RULES = HERE.parent / 'run_20261201_action_rules_pair30_01/with_rules.txt'
base_summary = engine.summarize


def prepare():
    source = OLD / 'sample.json'
    old_protocol = engine.read(OLD_OUT / 'protocol.json')
    assert engine.digest(source) == old_protocol['sample_sha256']
    tasks = engine.read(source)['tasks']
    assert len(tasks) == len({t['episode_id'] for t in tasks}) == 100
    archived = next((engine.BASE / 'run_20261201_mixed200_action_rules_pair_01/source').rglob('with_rules.txt'))
    assert RULES.read_bytes() == archived.read_bytes()
    assert RULES.with_name('no_rules.txt').read_bytes() == (OLD_OUT/'verdict.txt').read_bytes()
    OUT.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(source, HERE/'sample.json')
    shutil.copyfile(RULES, OUT/'verdict.txt')
    engine.save(OUT/'protocol.json', dict(old_protocol, created=engine.now(), variant='with_rules',
        source_run=OLD.name, runner_sha256=engine.digest(Path(__file__)), engine_sha256=engine.digest(Path(engine.__file__)),
        prompt_source=str(RULES.relative_to(ROOT)), prompt_sha256=engine.digest(OUT/'verdict.txt')))
    engine.save(OUT/'status.json', dict(phase='prepared', tasks=len(tasks)))


def summarize(tasks):
    base_summary(tasks)
    old = {r['episode_id']:r for r in engine.read(OLD_OUT/'summary.json')['rows']}
    new = {r['episode_id']:r for r in engine.read(OUT/'summary.json')['rows']}
    groups = {}
    for label, value in [('success',1), ('failure',0), ('unscored',None), ('overall','all')]:
        pairs = [(old[k]['deepseek'],r['deepseek']) for k,r in new.items() if k in old and (value=='all' or r['success']==value)]
        groups[label] = dict(count=len(pairs), no_rules=sum(a is not None for a,b in pairs),
            with_rules=sum(b is not None for a,b in pairs), first_no_rules=sum(a is not None and a['A']==0 for a,b in pairs),
            first_with_rules=sum(b is not None and b['A']==0 for a,b in pairs),
            added=sum(a is None and b is not None for a,b in pairs), removed=sum(a is not None and b is None for a,b in pairs))
    engine.save(OUT/'paired_prompts.json',groups)


if __name__ == '__main__':
    if '--prepare' in sys.argv:
        prepare()
    else:
        engine.HERE, engine.OUT, engine.summarize = HERE, OUT, summarize
        with (OUT/'queue.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            engine.main()
