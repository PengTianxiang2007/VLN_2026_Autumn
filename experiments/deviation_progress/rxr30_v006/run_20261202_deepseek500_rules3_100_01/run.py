"""Replay the same 100 frozen trajectories with the approved third English rule."""
import fcntl
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from experiments.deviation_progress.rxr30_v006.run_20261202_deepseek500_random100_01 import run as engine

OLD = HERE.parent / 'run_20261202_deepseek500_rules100_01'
OLD_OUT = engine.BASE / OLD.name
OUT = OLD_OUT.with_name(HERE.name)
RULES = HERE / 'with_three_rules.txt'
base_summary = engine.summarize


def prepare():
    source = OLD / 'sample.json'
    old_protocol = engine.read(OLD_OUT / 'protocol.json')
    assert engine.digest(source) == old_protocol['sample_sha256']
    tasks = engine.read(source)['tasks']
    assert len(tasks) == len({t['episode_id'] for t in tasks}) == 100
    original = (OLD_OUT/'verdict.txt').read_bytes()
    assert engine.digest(OLD_OUT/'verdict.txt') == old_protocol['prompt_sha256']
    prompt = RULES.read_bytes()
    assert prompt.startswith(original)
    extra = prompt[len(original):].decode().splitlines()
    assert len(extra) == 1 and extra[0].startswith('3. ')
    OUT.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(source, HERE/'sample.json')
    shutil.copyfile(RULES, OUT/'verdict.txt')
    engine.save(OUT/'protocol.json', dict(old_protocol, created=engine.now(), variant='three_rules',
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
        groups[label] = dict(count=len(pairs), two_rules=sum(a is not None for a,b in pairs),
            three_rules=sum(b is not None for a,b in pairs), first_two_rules=sum(a is not None and a['A']==0 for a,b in pairs),
            first_three_rules=sum(b is not None and b['A']==0 for a,b in pairs),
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
