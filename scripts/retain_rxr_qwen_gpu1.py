"""Start the retained GPU1 endpoint independently of the serial latency client."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.codex_client import save,now
from scripts.run_rxr_latency_serial import OUT
PRIOR=OUT.parent/'run_20261128_qwen_latency3_01'
SERVICE=OUT/'qwen_service'
def submit():
    SERVICE.mkdir()
    cmd=json.loads((PRIOR/'server.json').read_bytes())['command']
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    cmd[cmd.index('--port')+1]=str(port)
    cmd[cmd.index('--max-num-seqs')+1]='1'
    env={k:v for k,v in os.environ.items() if 'proxy' not in k.lower() and 'API_KEY' not in k}
    archive=Path(cmd[0]).parents[3]
    cache=archive/'.runtime/crossing_vlm'
    env.update(CUDA_VISIBLE_DEVICES='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',VLLM_NO_USAGE_STATS='1',OMP_NUM_THREADS='4',HF_HOME=str(cache/'huggingface'),XDG_CACHE_HOME=str(cache/'cache'),VLLM_CACHE_ROOT=str(cache/'vllm'),TRITON_CACHE_DIR=str(cache/'triton'),TORCHINDUCTOR_CACHE_DIR=str(cache/'torchinductor'))
    with (SERVICE/'server.log').open('xb') as log:
        p=subprocess.Popen(cmd,env=env,cwd=archive,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    save(SERVICE/'server.json',dict(pid=p.pid,command=cmd,endpoint=f'http://127.0.0.1:{port}/v1',gpu=1,retained=True,started=now()))
    with (SERVICE/'client_queue.log').open('xb') as log:
        q=subprocess.Popen([cmd[0],'-Bu',__file__,'client'],cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    save(SERVICE/'queue.json',dict(pid=q.pid,utc=now()))
    print('server',p.pid,'port',port,'queue',q.pid)
def client():
    info=json.loads((SERVICE/'server.json').read_bytes())
    url=info['endpoint'];opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while True:
        if not Path('/proc',str(info['pid'])).exists():raise RuntimeError('GPU1 model server exited')
        try:
            with opener.open(url+'/models',timeout=4) as res:
                if any(i['id']=='route53-qwen27b' for i in json.load(res)['data']):break
        except OSError:pass
        time.sleep(5)
    save(SERVICE/'ready.json',dict(pid=info['pid'],endpoint=url,utc=now()))
    while not (OUT/'deepseek/summary.json').exists():time.sleep(2)
    env=dict(os.environ,RXR_LATENCY_LOCAL=url)
    subprocess.run([sys.executable,'-Bu',str(ROOT/'scripts/run_rxr_latency_serial.py'),'qwen'],env=env,check=True)
    save(OUT/'status.json',dict(phase='finished',qwen_retained=True,utc=now()))
if __name__=='__main__':
    if sys.argv[1]=='submit':submit()
    else:client()
