"""Compare both output contracts on C03 using two independent direct DeepSeek sessions."""
from dataclasses import replace
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from core.codex_client import now, save, sha256
from core.codex_serial_guard import BoundedSession
from experiments.deviation_progress.rxr30_v006.run_20261128_codex_compact3_01 import run as compact
from experiments.deviation_progress.rxr30_v006.run_20261128_codex_compact3_02 import run as timed
from experiments.deviation_progress.rxr30_v006.run_20261128_codex_compact3_02.summarize import report
from scripts import run_rxr10_checkpoint_review as baseline

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
EPISODE = '1504'
CONFIG = replace(baseline.CONFIG, model='deepseek-flash', proxy_url=None,
                 home='/mnt/nas/gezuhao/PengTianxiang/codex-deepseek/home')
TRACE = timed.HERE / 'trace_cli.py'


class TimedOriginal(BoundedSession):
    def _command(self, folder, images):
        return [sys.executable, '-B', str(TRACE), str(folder / 'event_timing.jsonl'),
                *super()._command(folder, images)]


SESSIONS = {'original': TimedOriginal, 'compact': timed.TimedSession}


def worker(arm):
    folder = OUT / arm / EPISODE
    folder.mkdir()
    start = time.monotonic()
    status = dict(phase='running', started_at=now(), pid=os.getpid())
    status_file = folder.parent / 'status.json'
    save(status_file, status)
    try:
        manifest = baseline.read(baseline.OUT / 'manifest.json')
        baseline.review_episode(EPISODE, manifest, folder, CONFIG, session_class=SESSIONS[arm])
        status['phase'] = 'complete'
    except BaseException as error:
        status.update(phase='error', detail=str(error))
        raise
    finally:
        status.update(wall_seconds=round(time.monotonic() - start, 3), finished_at=now())
        save(status_file, status)


def launch():
    OUT.mkdir(parents=True, exist_ok=False)
    manifest = baseline.read(baseline.OUT / 'manifest.json')
    sources = [ROOT / p for p in baseline.read(compact.OUT / 'plan.json')['source_sha256']]
    sources += [Path(__file__).resolve(), Path(timed.__file__), TRACE, timed.HERE / 'summarize.py']
    for source in sources:
        dest = OUT / 'source' / source.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    save(OUT / 'plan.json', dict(created=now(), model=CONFIG.model, home=CONFIG.home,
         binary=CONFIG.binary, proxy=None, no_proxy='*', daemon=False, effort=CONFIG.reasoning_effort,
         seed=manifest['seed'], episode=EPISODE, candidates=manifest['cases'][EPISODE],
         manifest_sha256=sha256(baseline.OUT / 'manifest.json'),
         git=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
         source_sha256={str(p.relative_to(ROOT)):sha256(p) for p in sources}))
    env = {k:v for k,v in os.environ.items() if k.lower() not in
           ('http_proxy', 'https_proxy', 'all_proxy', 'grpc_proxy')}
    env.update(CODEX_HOME=CONFIG.home, no_proxy='*', NO_PROXY='*')
    workers = {}
    batch = time.monotonic()
    for arm in SESSIONS:
        folder = OUT / arm
        folder.mkdir()
        with (folder / 'worker.log').open('x') as log:
            workers[arm] = subprocess.Popen([sys.executable, '-Bu', __file__, arm], env=env,
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    pids = {arm:p.pid for arm,p in workers.items()}
    save(OUT / 'workers.json', pids)
    print(pids, flush=True)
    codes = {arm:p.wait() for arm,p in workers.items()}
    wall = round(time.monotonic() - batch, 3)
    save(OUT / 'timing_summary.json', dict(exit_codes=codes, batch_wall_seconds=wall,
         **{arm:report(OUT / arm, [EPISODE]) for arm in workers}))
    print('finished', codes, wall, flush=True)
    return int(any(codes.values()))


if __name__ == '__main__':
    if len(sys.argv) == 1:
        sys.exit(launch())
    worker(sys.argv[1])
