"""Run one TP=2 Qwen replica on the pair of cards held by this run's two idle experts."""
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import time
from urllib.request import ProxyHandler, build_opener

import launch as l
from core.evo_recovery.service import terminate

owners={3:1988132,5:1988135}
folder=l.OUT/'dual-qwen'
service=folder/f'service-{time.time_ns()}'

def owned_devices():
    # The two navigation workers already hold this project's exclusive GPU locks.
    devs=[]
    for gpu,pid in owners.items():
        proc=Path('/proc')/str(pid)
        assert (proc/'cmdline').read_bytes().split(b'\0')[-5:-3]==[b'worker',str(gpu).encode()]
        assert (proc/'stat').read_text().split()[3]=='1988115'
        assert any(os.readlink(f)==f'/tmp/vln_2026_gpu_{gpu}.lock' for f in (proc/'fd').glob('*'))
        assert l.read(l.OUT/f'G0/gpu{gpu}.json')['phase']=='complete'
        query=['nvidia-smi','-i',str(gpu),'--format=csv,noheader,nounits']
        active=subprocess.check_output([*query,'--query-compute-apps=pid'],text=True).split()
        if active!=[str(pid)]:raise RuntimeError(f'Other compute process on GPU {gpu}')
        card,free,used=subprocess.check_output([*query,'--query-gpu=uuid,memory.free,utilization.gpu'],text=True).strip().split(',')
        if int(free)<28000 or int(used)>20:raise RuntimeError(f'Insufficient idle resources on GPU {gpu}')
        devs.append(str(gpu))
    return ','.join(devs)

def report(phase,**details):
    l.update(folder/'replica.json',dict(utc=l.now(),pid=os.getpid(),gpus=list(owners),service=str(service),
            phase=phase,tensor_parallel=2,**details))
    print(l.now(),phase,service,details,flush=True)

def main():
    service.mkdir()
    report('loading')
    devices=owned_devices()
    runtime=l.h.ROOT/'.runtime/rxr-online'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    cmd=['bash','-ec','source ./qwen.env; export PATH="$QWEN_VENV/bin:$PATH"; exec "$QWEN_VENV/bin/python" -Bu '
         '-m vllm.entrypoints.openai.api_server --model "$QWEN_MODEL" "$@"','rsi50-supervisor',
         '--served-model-name','route53-qwen27b','--host','127.0.0.1','--port',str(port),
         '--dtype','bfloat16','--tensor-parallel-size','2','--distributed-executor-backend','mp',
         '--disable-custom-all-reduce','--gpu-memory-utilization','0.40','--kv-cache-memory-bytes',str(2*1024**3),
         '--max-model-len','16384','--max-num-seqs','2','--cpu-offload-gb','0','--max-num-batched-tokens','4096',
         '--limit-mm-per-prompt','{"image":8,"video":0}','--mm-processor-kwargs','{"max_pixels":307200}',
         '--enforce-eager','--no-enable-log-requests','--seed','2','--reasoning-parser','qwen3',
         '--chat-template','codex_chat_template.jinja','--skip-mm-profiling','--safetensors-load-strategy','eager']
    env={k:v for k,v in os.environ.items() if k in ('HOME','PATH','LANG','LD_LIBRARY_PATH','CUDA_HOME','TMPDIR')}
    env.update(CUDA_VISIBLE_DEVICES=devices,CUDA_DEVICE_ORDER='PCI_BUS_ID',HF_HUB_OFFLINE='1',
               TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='4',NCCL_P2P_DISABLE='1',NCCL_IB_DISABLE='1')
    signal.signal(signal.SIGTERM,terminate)
    with (service/'qwen.log').open('xb') as log:
        proc=subprocess.Popen(cmd,cwd=runtime,env=env,stdin=subprocess.DEVNULL,
                              stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            l.update(service/'server.json',dict(pid=proc.pid,gpus=list(owners),port=port,command=cmd))
            opener=build_opener(ProxyHandler({}))
            deadline=time.monotonic()+1200
            while proc.poll() is None and time.monotonic()<deadline:
                try:
                    with opener.open(f'http://127.0.0.1:{port}/v1/models',timeout=3) as resp:
                        if any(m['id']=='route53-qwen27b' for m in json.load(resp)['data']):break
                except OSError:pass
                time.sleep(2)
            else:raise RuntimeError('Second supervisor failed startup. See qwen.log')
            (service/'port').write_text(str(port))
            report('ready',port=port,server_pid=proc.pid)
            while not (folder/'release').exists():
                if proc.poll() is not None:raise RuntimeError('Second supervisor exited')
                if not any(Path(f'/proc/{i}/stat').is_file() and
                          Path(f'/proc/{i}/stat').read_text().split()[2]!='Z' for i in owners.values()):break
                time.sleep(4)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()
    report('released')

if __name__=='__main__':
    os.umask(0o077)
    try:main()
    except BaseException as exc:
        report('stopped',reason=type(exc).__name__)
        raise
