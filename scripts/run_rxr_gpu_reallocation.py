"""Resume queued navigation on GPU0 and time the three existing prompts on GPU1."""
import json,os,socket,subprocess,sys,time,urllib.request,signal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import run_rxr_single_handoff as nav
h=nav.h
REL=Path('deviation_progress/rxr30_v006/run_20261128_qwen_latency3_01')
OUT=h.ROOT/'outputs'/REL
MIG=nav.OUT/'gpu0_migration'
def navigation():
    previous=h.read(MIG/'prior.json')['pids'][0]
    while Path('/proc',str(previous)).exists() and not (nav.REPAIR/'done0.json').exists():time.sleep(5)
    if not (nav.REPAIR/'done0.json').exists():raise RuntimeError('GPU0 original worker stopped without completion marker')
    env=h.online.environment(0);env['RXR_SHARE_GPU0']='1'
    for stage,gpu in [('supervised',1),('single',0),('single',1)]:
        py=h.online.command(MIG)[0]
        with (MIG/f'{stage}_{gpu}.log').open('xb') as log:
            proc=subprocess.Popen([py,'-Bu',str(Path(nav.__file__).resolve()),stage,str(gpu)],env=env,cwd=h.online.BACKBONE,stdout=log,stderr=subprocess.STDOUT)
            h.save(nav.OUT/'status.json',dict(stage=stage,physical_gpu=0,arm=('original','rewritten')[gpu],pids=[proc.pid],utc=h.now()))
            if proc.wait():raise RuntimeError('Navigation worker failed')
        if stage=='supervised':h.save(h.OUT/'finished.json',dict(scores=len(list(h.OUT.glob('[0-9]*/*/score.json'))),utc=h.now()))
    h.save(nav.OUT/'status.json',dict(stage='finished',scores=len(list(nav.OUT.glob('[0-9]*/*/score.json'))),utc=h.now()))
def qwen(*, serial=False):
    cfg=h.read(h.ROOT/'experiments/agent_route_choice/services/qwen27b_gpu3_20261121_01/model.json')
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}/v1'
    py=str(h.online.ARCH/cfg['python'])
    cmd=[py,'-Bu','-m','vllm.entrypoints.openai.api_server','--model',cfg['model_path'],'--served-model-name',cfg['model'],'--host','127.0.0.1','--port',str(port),'--dtype','bfloat16','--tensor-parallel-size','1','--cpu-offload-gb','0','--gpu-memory-utilization','0.7','--max-model-len','16384','--max-num-seqs','1' if serial else '3','--max-num-batched-tokens','4096','--limit-mm-per-prompt','{"image":10,"video":0}','--mm-processor-kwargs','{"max_pixels":307200}','--enforce-eager','--no-enable-log-requests','--seed','2','--reasoning-parser','qwen3']
    env={k:v for k,v in os.environ.items() if 'proxy' not in k.lower() and 'API_KEY' not in k}
    cache=h.online.ARCH/'.runtime/crossing_vlm'
    env.update(CUDA_VISIBLE_DEVICES='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',VLLM_NO_USAGE_STATS='1',OMP_NUM_THREADS='4',HF_HOME=str(cache/'huggingface'),XDG_CACHE_HOME=str(cache/'cache'),VLLM_CACHE_ROOT=str(cache/'vllm'),TRITON_CACHE_DIR=str(cache/'triton'),TORCHINDUCTOR_CACHE_DIR=str(cache/'torchinductor'),RXR_LATENCY_LOCAL=url)
    with (OUT/'server.log').open('xb') as log:p=subprocess.Popen(cmd,env=env,cwd=h.online.ARCH,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    h.save(OUT/'server.json',dict(pid=p.pid,command=cmd,endpoint=url,started=h.now()))
    try:
        while p.poll() is None:
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url+'/models',timeout=4) as res:
                    if any(x['id']==cfg['model'] for x in json.load(res)['data']):break
            except OSError:pass
            time.sleep(5)
        if p.poll() is not None:raise RuntimeError('vLLM exited during loading')
        if serial:
            subprocess.run([py,'-Bu',str(h.ROOT/'scripts/run_rxr_latency_serial.py'),'qwen'],env=env,cwd=h.ROOT,check=True)
        else:
            subprocess.run([py,'-Bu',str(h.ROOT/'scripts/run_rxr_api_latency3.py'),'schedule'],env=env,cwd=h.ROOT,check=True)
    finally:
        if p.poll() is None:os.killpg(p.pid,signal.SIGTERM);p.wait()
if __name__=='__main__':
    if sys.argv[1]=='navigation':navigation()
    else:qwen()
