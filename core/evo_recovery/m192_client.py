"""Use the frozen Qwen reader in its own Python environment (xgrammar is not in Habitat)."""
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from .structured_replay import prediction


def serve(port, incoming, outgoing):
    # The inference model stays on the existing loopback vLLM server. This process
    # formats its requests only. No sensor, simulator or task metadata is available.
    from jsonschema import Draft202012Validator, ValidationError
    for line in incoming:
        request = json.loads(line)
        fmt = request['format']
        if 'labels' in fmt:
            fmt['labels'] = {int(k): v for k, v in fmt['labels'].items()}
        query = prediction(port, Path(request['folder']), request['system'], **fmt)
        # A decoding backend can emit malformed fields even under a grammar.
        # Retry only malformed answers, once, at the exact same observation.
        invalid = []
        for attempt in range(2):
            try:
                reply = query(request['frames'], request['data'])
                if 'schema' in fmt:
                    Draft202012Validator(fmt['schema']).validate(reply['answer'])
                break
            except (ValidationError, ValueError) as exc:
                if attempt:
                    raise
                invalid.append(str(exc))
        reply['invalid'] = invalid
        print(json.dumps(reply, ensure_ascii=False), file=outgoing, flush=True)


class LocalReader:
    def __init__(self, python, port):
        self.python, self.port = python, port

    def __enter__(self):
        # Keep the portable Python 3.9 navigation env separate from Python 3.12.
        env = dict(os.environ, CUDA_VISIBLE_DEVICES='', PYTHONPATH='')
        self.proc = subprocess.Popen(
            [self.python, '-Bu', '-m', __name__, str(self.port)],
            env=env, cwd=Path(__file__).resolve().parents[2],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
        return self

    def __exit__(self, *exc):
        self.proc.stdin.close()
        self.proc.stdout.close()
        try:
            code = self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            code = self.proc.wait()
        if code and not exc[0]:
            raise RuntimeError(f'Local reader exited {code}')

    def __call__(self, t, job, frames, data, system, **fmt):
        if not (1 <= len(frames) <= 8 and frames == sorted(set(frames))):
            raise ValueError('Use up to eight distinct chronological frames')
        for i in frames:
            t.image(i)  # disallow negative, missing or future observations
        request = dict(folder=str(t.image(frames[-1]).parent), system=system,
                       format=fmt, frames=frames, data=data)
        start = perf_counter()
        print(json.dumps(request, ensure_ascii=False), file=self.proc.stdin, flush=True)
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError(f'Qwen client failed at {job}, frame {frames[-1]}')
        record = json.loads(line)
        if record['frames'] != frames or record['data'] != data:
            raise ValueError('Mismatched Qwen response')
        for failure in record.pop('invalid'):
            t.event('inference', job='invalid_response', frame=t.frame, elapsed=0.,
                    attempted=job, detail=failure)
        t.event('inference', job=job, frame=t.frame, elapsed=perf_counter()-start,
                **{k:v for k,v in record.items() if k != 'seconds'}, http_seconds=record['seconds'])
        return record


if __name__ == '__main__':
    # Keep stdout exclusively for protocol messages, including on library import.
    stream = sys.stdout
    sys.stdout = sys.stderr
    serve(int(sys.argv[1]), sys.stdin, stream)
