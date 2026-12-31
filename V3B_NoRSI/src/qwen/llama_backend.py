"""Shared GPU-only llama.cpp transport, using one private socket per instance."""
import contextlib
import http.client
import json
import re
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from jsonschema import Draft7Validator

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = ROOT.parents[2]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT/'experiments')
FP8 = HERE.with_name('run_20261227_qwen4_fp8_01')
FP8_OUT = OUT.with_name(FP8.name)
MODEL = BASE / 'resources/models/Qwen4-35B-A3B-UD-Q4_K_M'
CACHE = BASE / 'resources/cache/modelscope-downloads' / MODEL.name
VENV = BASE / 'envs/qwen4-gguf'
BIN = VENV / 'bin/llama-server'
PART1 = MODEL / 'UD-Q4_K_M' / (MODEL.name + '-00001-of-00002.gguf')
PROJ = MODEL / 'mmproj-BF16.gguf'

def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())

def save(p,obj):
    p.write_text(json.dumps(obj)+'\n')

def arguments(slots):
    return [str(BIN), '-m', str(PART1), '--mmproj', str(PROJ),
            '--gpu-layers', 'all', '--override-tensor', '.*=CUDA0',
            '--fit', 'off', '--lazy-mode', 'off', '--load-mode', 'none',
            '--parallel', str(slots), '--ctx-size', str(16384 * slots),
            '--no-kv-unified', '--batch-size', '2048', '--ubatch-size', '512',
            '--threads', '4', '--threads-batch', '6', '--flash-attn', 'on',
            '--image-min-tokens', '64', '--image-max-tokens', '300',
            '--cache-ram', '0', '--no-cache-prompt', '--no-context-shift',
            '--jinja', '--reasoning', 'off', '--no-ui', '--verbosity', '4']

class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path, timeout):
        super().__init__('localhost', timeout=timeout)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)

def request(path, route, body=None):
    with contextlib.closing(UnixConnection(path, 300 if body else 3)) as conn:
        content = json.dumps(body, ensure_ascii=False).encode() if body else None
        conn.request('POST' if body else 'GET', route, body=content,
                     headers={'Content-Type':'application/json'})
        r = conn.getresponse()
        raw = r.read()
        if body and r.status != 200:
            raise RuntimeError(f'HTTP {r.status}: {raw[:1200]!r}')
        return r.status, json.loads(raw)

def residency(log):
    text = log.read_text(errors='replace')
    layers = re.search(r'offloaded (\d+)/(\d+) layers to GPU', text)
    buffers = re.findall(r'(\S+) model buffer size\s*=\s*([.\d]+) MiB', text)
    if not layers or layers[1] != layers[2] or int(layers[1]) < 40:
        raise RuntimeError('Could not verify complete GPU layer placement')
    if not buffers or any(device != 'CUDA0' and float(mb)>0 for device,mb in buffers):
        raise RuntimeError(f'Unexpected weight buffers: {buffers}')
    # b13733 skips the optional block-40 draft head. The entire active
    # network, including the large PLE table, occupies 32977.80 MiB.
    unused=re.findall(r'unused tensor (\S+)',text)
    if any(not name.startswith('blk.40.') for name in unused):
        raise RuntimeError(f'Unexpected unused tensors: {unused}')
    if abs(sum(float(mb) for device,mb in buffers)-32977.80)>1.0:
        raise RuntimeError(f'Expected the full non-draft Qwen4 CUDA allocation: {buffers}')
    if 'using CUDA0 backend' not in text or 'using CPU backend' in text:
        raise RuntimeError('Could not verify CUDA vision encoder')
    host=[float(m) for m in re.findall(r'CUDA_Host compute buffer size\s*=\s*([.\d]+) MiB',text)]
    # A missing IQ4_NL GPU gather would stage the entire 10.7 GiB PLE table per token.
    if any(m>1024 for m in host):
        raise RuntimeError(f'Unexpected host graph allocation for GPU-only execution: {host}')
    return dict(layers=int(layers[1]),buffers=buffers,vision='CUDA0',host_graph_mib=host)

@contextlib.contextmanager
def serve(session, slots):
    log = session/'server.log'
    with tempfile.TemporaryDirectory(prefix='q4-gguf-', dir='/tmp') as d, log.open('xb') as output:
        path = d+'/server.sock'
        command = arguments(slots)+['--host', path]
        proc = subprocess.Popen(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL)
        try:
            save(session/'server.json', dict(command=command, pid=proc.pid, utc=utc()))
            start = time.monotonic()
            while True:
                if proc.poll() is not None:
                    raise RuntimeError(f'llama-server exited {proc.returncode}, see {log}')
                if time.monotonic()-start > 1100:
                    raise TimeoutError('llama-server startup')
                try:
                    if request(path, '/health')[0]==200:
                        break
                except (OSError, http.client.HTTPException):
                    pass
                time.sleep(2)
            save(session/'resident.json',dict(utc=utc(),load_seconds=time.monotonic()-start,
                                              **residency(log)))
            yield path
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()

def infer(path,kind,messages,schema):
    body = dict(messages=messages,temperature=0,seed=2,stream=False,cache_prompt=False,
                max_tokens=1 if kind=='stage' else 512,
                chat_template_kwargs=dict(enable_thinking=False,reasoning_effort='off'))
    if kind=='stage':
        body['grammar']='root ::= [ABCD]'
    else:
        body['json_schema']=schema
    start = time.monotonic()
    _,reply = request(path, '/v1/chat/completions', body)
    choice = reply['choices'][0]
    raw = choice['message']['content']
    if kind=='stage':
        if raw not in ('A','B','C','D'):
            raise ValueError(raw)
        answer = raw
    else:
        if choice['finish_reason']!='stop':
            raise ValueError(choice['finish_reason'])
        answer = json.loads(raw)
        Draft7Validator(schema).validate(answer)
    usage = reply['usage']
    return dict(answer=answer,raw=raw,engine_s=time.monotonic()-start,
                prompt_tokens=usage['prompt_tokens'],tokens=usage['completion_tokens'],
                finish=choice['finish_reason'])
