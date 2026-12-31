"""Live bridge to the same resident Qwen4 GGUF backend and MDW settings as V1."""
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT/'experiments/deviation_progress/rxr500/run_20261227_qwen4_gguf_01/llama_backend.py'
QWEN_PYTHON = ROOT.parents[2]/'envs/qwen4-gguf/bin/python'


def messages(request):
    data = request['data']
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    parts = [dict(type='text', text=text)]
    for frame in request['frames']:
        image = (Path(request['folder'])/f'{frame:04d}.png').read_bytes()
        uri = 'data:image/png;base64,' + base64.b64encode(image).decode()
        parts.extend([dict(type='text', text=f'Frame {frame}'),
                      dict(type='image_url', image_url=dict(url=uri))])
    return [dict(role='system', content=request['system']), dict(role='user', content=parts)]


def serve(folder):
    # Only the GGUF environment imports jsonschema and the original inference backend.
    sys.path.insert(0, str(BACKEND.parent))
    from llama_backend import serve as server, infer

    def terminate(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminate)
    with server(folder, slots=1) as socket:
        print('ready', flush=True)
        for line in sys.stdin:
            req = json.loads(line)
            result = infer(socket, req['kind'], messages(req), req['schema'])
            print(json.dumps(result, ensure_ascii=False), flush=True)


class MDWReader:
    def __init__(self, proc, systems):
        self.proc, self.systems = proc, systems

    def __call__(self, trace, job, frames, data, system, **fmt):
        if not 1 <= len(frames) <= 8 or frames != sorted(set(frames)):
            raise ValueError('Expected up to 8 chronological views')
        for i in frames:
            trace.image(i)
        if job == 'segment':
            # MDW writes complete forks, but does not feed latest_fork back to the detector.
            data = dict(data, prior={k: v for k, v in data['prior'].items() if k != 'latest_fork'})
        schema = fmt.get('schema')
        if job in ('initial', 'segment'):
            # Only the current observation must cite a displayed view. The base
            # integer schema is shared with cumulative proofs and fork fields.
            fields = schema['properties']
            evidence = dict(fields['evidence'], enum=list(frames))
            schema = dict(schema, properties=dict(fields, evidence=evidence))
        kind = 'stage' if job == 'stop' else job
        req = dict(kind=kind, frames=frames, data=data, system=self.systems.get(kind, system),
                   folder=str(trace.image(frames[-1]).parent), schema=schema)
        started = perf_counter()
        print(json.dumps(req, ensure_ascii=False), file=self.proc.stdin, flush=True)
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError(f'MDW reader ended at {kind} frame {frames[-1]}')
        reply = json.loads(line)
        record = dict(frames=frames, data=data, answer=reply['answer'])
        trace.event('inference', job=kind, frame=trace.frame, elapsed=perf_counter()-started,
                    input_tokens=reply['prompt_tokens'], output_tokens=reply['tokens'], **record)
        return record


@contextmanager
def resident_mdw(gpu, out, systems):
    from .service import reserve
    with reserve(gpu, 36500):
        folder = out/'mdw'
        folder.mkdir()
        uuid = subprocess.check_output(['nvidia-smi', '-i', str(gpu), '--query-gpu=uuid',
                                        '--format=csv,noheader'], text=True).strip()
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=uuid, CUDA_DEVICE_ORDER='PCI_BUS_ID',
                   PYTHONPATH='', OMP_NUM_THREADS='4', OPENBLAS_NUM_THREADS='1')
        env.pop('RECOVERY_API_KEY', None)
        with (folder/'reader.log').open('xb') as log:
            proc = subprocess.Popen([str(QWEN_PYTHON), '-Bu', str(Path(__file__).resolve()), str(folder)],
                                    cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=log, text=True, encoding='utf-8')
            try:
                if proc.stdout.readline().strip() != 'ready':
                    raise RuntimeError(f'Could not start MDW. See {folder}/reader.log')
                yield MDWReader(proc, systems)
            finally:
                proc.stdin.close()
                proc.stdout.close()
                try:
                    proc.wait(timeout=18)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    proc.wait(timeout=25)


if __name__ == '__main__':
    serve(Path(sys.argv[1]))
