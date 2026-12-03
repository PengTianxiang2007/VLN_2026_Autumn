"""Repeat the frozen three-episode compact Codex protocol with local event timing."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from experiments.deviation_progress.rxr30_v006.run_20261128_codex_compact3_01 import run as previous
from core.codex_client import now, save, sha256
from scripts import run_rxr10_checkpoint_review as baseline

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')


class TimedSession(previous.CompactSession):
    def _command(self, folder, images):
        return [sys.executable, '-B', str(HERE/'trace_cli.py'), str(folder/'event_timing.jsonl'),
                *super()._command(folder, images)]


def main():
    manifest = baseline.read(baseline.OUT/'manifest.json')
    old = baseline.read(previous.OUT/'plan.json')
    config = baseline.CONFIG
    OUT.mkdir(parents=True, exist_ok=False)
    sources = [ROOT/p for p in old['source_sha256']] + [Path(__file__).resolve(), HERE/'trace_cli.py']
    for path in sources:
        target = OUT/'source'/path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    save(OUT/'plan.json', dict(created=now(), ids=previous.SAMPLE, model=config.model, effort=config.reasoning_effort,
         proxy=config.proxy_url, binary=config.binary, home=config.home, original_run=str(baseline.OUT),
         repeated_run=str(previous.OUT), sample_seed=manifest['seed'],
         git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
         source_sha256={str(p.relative_to(ROOT)):sha256(p) for p in sources}))
    save(OUT/'samples.json', {eid:manifest['cases'][eid] for eid in previous.SAMPLE})
    batch = time.monotonic()
    done = {}
    for eid in previous.SAMPLE:
        folder = OUT/eid
        folder.mkdir()
        save(OUT/'status.json', dict(phase='running', episode=eid, completed=done, utc=now()))
        start = time.monotonic()
        try:
            baseline.review_episode(eid, manifest, folder, config, session_class=TimedSession)
        except Exception as exc:
            save(OUT/'status.json', dict(phase='error', episode=eid, error=str(exc), completed=done, utc=now()))
            raise
        done[eid] = round(time.monotonic()-start, 3)
        save(OUT/'episode_seconds.json', done)
        print(f'completed episode {eid} in {done[eid]} seconds', flush=True)
    save(OUT/'status.json', dict(phase='complete', completed=done, wall_seconds=round(time.monotonic()-batch,3), utc=now()))


if __name__ == '__main__':
    main()
