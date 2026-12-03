"""Repeat the 126-case pair with Astra's native code-mode tool router."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

RECORD = Path(__file__).resolve().parent
BASE_RECORD = RECORD.with_name('run_20261203_codex_astra_tool_v2_xhigh_low126_01')
spec = importlib.util.spec_from_file_location('astra_queue', BASE_RECORD / 'run.py')
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)
OLD = queue.OUT
OUT = OLD.with_name(RECORD.name)
queue.OUT = OUT
queue.RECORD = RECORD
capacity = queue.available_slots


def prepare():
    previous = queue.read(OLD / 'manifest.json')
    if queue.digest(BASE_RECORD / 'run.py') != previous['queue_sha256']:
        raise RuntimeError('Original queue source changed')
    OUT.mkdir(parents=True)
    shutil.copytree(OLD / 'inputs', OUT / 'inputs')
    shutil.copyfile(BASE_RECORD / 'selection.json', RECORD / 'selection.json')
    upstream = Path(previous['upstream_worker'])
    hashes = queue.read(upstream.parent / 'manifest.json')['code_sha256']
    shutil.copytree(upstream, OUT / 'source', ignore=shutil.ignore_patterns('__pycache__'))
    for name, expected in hashes.items():
        if queue.digest(OUT / 'source' / name) != expected:
            raise RuntimeError(f'Unexpected worker source: {name}')
    shutil.copyfile(__file__, OUT / 'queue.py.snapshot')
    shutil.copyfile(BASE_RECORD / 'run.py', OUT / 'base_queue.py.snapshot')
    queue.save(OUT / 'manifest.json', dict(previous, created=queue.utc(), retry_of=str(OLD),
               tool='Tool v2 via Astra native code-mode host', source_sha256=hashes,
               base_queue_sha256=previous['queue_sha256'], queue_sha256=queue.digest(Path(__file__)),
               git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=queue.PROJECT,text=True).strip()))


def run():
    first = min(queue.read(OUT / 'manifest.json')['cases'])
    gate = OUT / 'first_pair_receipts.json'
    def gated_capacity(running):
        if gate.exists():
            return capacity(running)
        receipts = {}
        started = 0
        for arm in queue.ARMS:
            case = OUT / arm / first / 'attempt_01'
            if not case.is_dir():
                continue
            started += 1
            # These receipts are written by the live simulator after serving an actual tool call.
            for name in ('tool_v2_calls.jsonl', 'calls.jsonl', 'history_reads.jsonl'):
                path = case / name
                if path.exists() and path.stat().st_size:
                    receipts[arm] = name
                    break
            if arm not in receipts and (case / 'technical.json').exists():
                raise RuntimeError(f'{arm}/{first} failed before any simulator tool receipt; dispatch halted')
        if len(receipts) == len(queue.ARMS):
            queue.save(gate, dict(utc=queue.utc(),case=first,receipts=receipts))
            return capacity(running)
        if started == len(queue.ARMS):
            return []
        return capacity(running)[:len(queue.ARMS)-started]
    queue.available_slots = gated_capacity
    queue.supervise()


if __name__ == '__main__':
    if sys.argv[1] == 'submit':
        prepare()
        with (OUT / 'supervisor.log').open('xb') as log:
            p = subprocess.Popen([sys.executable,'-Bu',__file__,'supervise'],cwd=queue.PROJECT,
                                 stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        print('Queued',p.pid,OUT,flush=True)
    elif sys.argv[1] == 'supervise':
        run()
