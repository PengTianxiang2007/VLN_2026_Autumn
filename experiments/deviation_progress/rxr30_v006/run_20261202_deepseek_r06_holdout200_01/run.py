"""Evaluate the frozen sixth-round DeepSeek prompt on a disjoint RxR sample."""
import fcntl
import getpass
import multiprocessing
import os
import random
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from experiments.deviation_progress.rxr30_v006.run_20261202_deepseek_tune50_01 import run as tuning

engine = tuning.engine
OUT = engine.BASE / HERE.name
COUNT = 200
SEED = 20261207


def prepare():
    pool_path = engine.ONLINE / 'summary500.json'
    scored = sorted((t for t in engine.read(pool_path)['episodes'] if t['success'] in (0, 1)),
                    key=lambda t: int(t['episode_id']))
    tuning_sample = tuning.HERE / 'sample.json'
    excluded = {str(t['episode_id']) for t in engine.read(tuning_sample)['tasks']}
    pool = [t for t in scored if str(t['episode_id']) not in excluded]
    assert len(scored) == 486 and len(excluded) == 50 and len(pool) == 436
    chosen = random.Random(SEED).sample(pool, COUNT)
    labels = {str(t['episode_id']): f'R{i:03}' for i, t in enumerate(
        engine.read(HERE.parent / engine.ONLINE.name / 'cohort500.json')['episodes'], 1)}
    captures = {}
    for batch in (engine.FROZEN, engine.BASE / 'run_20261201_online_qwen100_timing_01', engine.ONLINE):
        online = batch / 'online'
        for line in (online / 'result.json').read_text().splitlines():
            row = engine.json.loads(line)
            captures[str(row['episode_id'])] = online / row['capture']
    tasks = []
    for row in chosen:
        eid = str(row['episode_id'])
        cap = captures[eid]
        qwen = engine.read(cap / 'qwen_supervision/result.json')
        nodes = [n for n in qwen['nodes'] if n != 0]
        assert nodes == sorted(set(nodes)) and (nodes[-1] if nodes else 0) == qwen['terminal']
        tasks.append(dict(case=labels[eid], episode_id=eid, capture=str(cap.relative_to(ROOT)),
                          nodes=nodes, terminal=qwen['terminal'], success=row['success'],
                          spl=row['spl'], qwen_first_alarm=qwen['first_alarm']))
    sampled = {t['episode_id'] for t in tasks}
    assert len(sampled) == COUNT and not sampled.intersection(excluded)
    prompt = tuning.OUT / 'r06/verdict.txt'
    assert engine.digest(prompt) == engine.read(tuning.OUT / 'r06/protocol.json')['prompt_sha256']
    OUT.mkdir(exist_ok=False)
    shutil.copyfile(prompt, OUT / 'verdict.txt')
    engine.save(HERE / 'sample.json', dict(seed=SEED, pool=len(pool), excluded_tuning=len(excluded), tasks=tasks))
    engine.save(OUT / 'protocol.json', dict(model=engine.MODEL, endpoint=engine.API, workers=COUNT,
        seed=SEED, prompt='r06', temperature=0, max_tokens=512, thinking='disabled', created=engine.now(),
        sample_sha256=engine.digest(HERE / 'sample.json'), prompt_sha256=engine.digest(prompt),
        source_sha256=engine.digest(pool_path), tuning_sample_sha256=engine.digest(tuning_sample),
        worker_sha256=engine.digest(Path(engine.__file__)), report_sha256=engine.digest(Path(tuning.__file__)),
        runner_sha256=engine.digest(Path(__file__)), git_head=subprocess.check_output(
            ['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip()))
    engine.save(OUT / 'status.json', dict(phase='prepared', tasks=COUNT))
    print('Prepared:', len(tasks), 'success:', sum(t['success'] for t in tasks),
          'SPL:', sum(t['spl'] for t in tasks)/len(tasks), 'overlap:', len(sampled & excluded))


def run(tasks, key):
    engine.OUT = OUT
    jobs = [multiprocessing.get_context('fork').Process(target=engine.worker, args=(t, key),
                                                       name=t['case']) for t in tasks]
    for job in jobs:
        job.start()
    engine.save(OUT / 'status.json', dict(phase='running', pid=os.getpid(), at=engine.now(),
                workers={t['case']: j.pid for t, j in zip(tasks, jobs)}))
    for job in jobs:
        job.join()
    result = tuning.report(OUT, tasks)
    groups = result['groups']
    failures, successes = groups['failure'], groups['success']
    with (HERE / 'README.md').open('a') as doc:
        doc.write(f"\n{engine.now()} 结束。有效 {failures['valid'] + successes['valid']}/{COUNT} 条。"
                  f"导航失败中报警 {failures['alarm']}/{failures['n']}，导航成功中报警 "
                  f"{successes['alarm']}/{successes['n']}。技术未完成分别为 "
                  f"{failures['unresolved']} 和 {successes['unresolved']} 条。\n")


def start():
    tasks = engine.read(HERE / 'sample.json')['tasks']
    with (OUT / 'queue.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if engine.read(OUT / 'status.json')['phase'] != 'prepared':
            raise RuntimeError('Batch has already been started')
        key = getpass.getpass('Official DeepSeek credential: ')
        if not key:
            raise ValueError('Missing credential')
        pid = os.fork()
        if pid:
            print('Background supervisor PID', pid, flush=True)
            return
        os.setsid()
        with open(os.devnull, 'rb') as blank, (OUT / 'worker.log').open('ab', buffering=0) as log:
            os.dup2(blank.fileno(), 0)
            os.dup2(log.fileno(), 1)
            os.dup2(log.fileno(), 2)
        try:
            run(tasks, key)
        except BaseException:
            traceback.print_exc()
            engine.save(OUT / 'status.json', dict(phase='supervisor_error', at=engine.now()))
            os._exit(1)
        os._exit(0)


if __name__ == '__main__':
    if sys.argv[1:] == ['--prepare']:
        prepare()
    else:
        start()
