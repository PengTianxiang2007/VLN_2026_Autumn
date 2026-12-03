"""One-off, approved idle restart of the project's retained GPU1 endpoint."""
import json
import os
import signal
import subprocess
import time
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

root=Path(__file__).resolve().parents[4]
out=root/'outputs/spotter/run_20261128_03'
prior=root/'outputs/deviation_progress/rxr30_v006'
info=json.loads((prior/'run_20261128_latency_serial_01/qwen_service/server.json').read_text())
pid=info['pid']
proc=Path('/proc')/str(pid)
url=info['endpoint'].removesuffix('/v1')
opener=build_opener(ProxyHandler({}))
def read(path):
    with opener.open(url+path,timeout=5) as r:return r.read()
def stats():
    lines=read('/metrics').decode().splitlines()
    def total(name):
        vals=[float(l.split()[-1]) for l in lines if l.startswith('vllm:'+name+'{')]
        assert vals,name
        return sum(vals)
    assert total('num_requests_running')==total('num_requests_waiting')==0
    return total('request_success_total')
def start(command,env,cwd,tag):
    with (out/(tag+'.log')).open('xb') as log:
        p=subprocess.Popen(command,env=env,cwd=cwd,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    (out/(tag+'.json')).write_text(json.dumps(dict(pid=p.pid,command=command,endpoint=url,gpu=1),indent=2))
    return p

assert pid==3615425 and url=='http://127.0.0.1:49049'
assert all(json.loads((prior/run/'status.json').read_text())['phase']=='finished' for run in ('run_20261128_latency_serial_01','run_20261128_qwen30_serial_01'))
assert (out/'doors-supervisor.log').stat().st_size or 'scored all requested' in next((out/'doors').glob('*-lifecycle.jsonl')).read_text()
cmd=proc.joinpath('cmdline').read_bytes().decode().rstrip('\0').split('\0')
assert cmd==info['command'] and 'route53-qwen27b' in cmd
env=dict(item.split('=',1) for item in proc.joinpath('environ').read_bytes().decode().rstrip('\0').split('\0'))
assert env['CUDA_VISIBLE_DEVICES']=='1'
cwd=proc.joinpath('cwd').resolve()
gpu_uuid=subprocess.check_output(['nvidia-smi','-i','1','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
apps=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader'],text=True)
engines=[int(p) for u,p in (l.split(', ') for l in apps.splitlines()) if u==gpu_uuid]
assert engines and all(int(next(l for l in Path(f'/proc/{p}/status').read_text().splitlines() if l.startswith('PPid:')).split()[1])==pid for p in engines)
before=stats()
time.sleep(8)
assert stats()==before
new=cmd.copy()
for k,v in {'--max-model-len':'131072','--limit-mm-per-prompt':'{"image":60,"video":2}','--gpu-memory-utilization':'0.92'}.items():
    new[new.index(k)+1]=v
os.kill(pid,signal.SIGTERM)
for _ in range(120):
    if all(not Path(f'/proc/{p}').exists() or Path(f'/proc/{p}/stat').read_text().split()[2]=='Z' for p in [pid,*engines]):break
    time.sleep(1)
else:raise RuntimeError('Original server still shutting down')
p=start(new,env,cwd,'retained_gpu1_long')
for _ in range(300):
    if p.poll() is not None:
        restored=start(cmd,env,cwd,'restored_gpu1')
        raise RuntimeError(f'Long server failed. Previous configuration restarting as {restored.pid}')
    try:
        m=json.loads(read('/v1/models'))['data'][0]
        if m['id']=='route53-qwen27b' and m['max_model_len']==131072:
            print('Retained long-context server ready',p.pid,flush=True);break
    except OSError:pass
    time.sleep(2)
else:raise RuntimeError('Long-context service not ready before timeout')
