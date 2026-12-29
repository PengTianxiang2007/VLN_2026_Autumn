"""Run only inside the project's activated Qwen environment on free native slots."""
import json,os,socket,subprocess,sys,signal
from pathlib import Path
from plan import OUT,read,ROOT,once,now,sha

def start(cards):
    urls=read(ROOT/'outputs/deviation_progress/opennav100/run_20261216_evo_waves_01/ports.json')
    for card in cards:
        assert card in ('1','2','3')
        assert read(OUT/'native'/card/'complete.json')['scored']==50
        free=int(subprocess.check_output(['nvidia-smi','--id='+card,'--query-gpu=memory.free',
                '--format=csv,noheader,nounits'],text=True).strip())
        if free<42000:raise RuntimeError('GPU '+card+' has insufficient free memory')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=str(sock.getsockname()[1])
        model=os.environ['QWEN_MODEL']
        cwd=ROOT.parents[2]/'env/runtime/rxr-online'
        template='codex_chat_template.jinja'
        args=[sys.executable,'-Bu','-m','vllm.entrypoints.openai.api_server','--model',model,
              '--served-model-name','route53-qwen27b','--host','127.0.0.1','--port',port,'--dtype','bfloat16',
              '--tensor-parallel-size','1','--gpu-memory-utilization','0.67','--kv-cache-memory-bytes','3221225472',
              '--max-model-len','16384','--max-num-seqs','3','--cpu-offload-gb','0','--max-num-batched-tokens','4096',
              '--limit-mm-per-prompt','{"image":8,"video":0}','--mm-processor-kwargs','{"max_pixels":307200}',
              '--enforce-eager','--no-enable-log-requests','--seed','2','--reasoning-parser','qwen3',
              '--chat-template',template,'--skip-mm-profiling','--safetensors-load-strategy','eager']
        desc=OUT/('replica-'+card+'.json')
        assert not desc.exists()
        with (OUT/('replica-'+card+'.log')).open('x') as log:
            p=subprocess.Popen(args,cwd=cwd,env=dict(os.environ,CUDA_VISIBLE_DEVICES=card,OMP_NUM_THREADS='4'),
               stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        once(desc,dict(time=now(),pid=p.pid,port=port,card=card,argv=args,template=sha(cwd/template)))
        print(now(),card,p.pid,port,flush=True)
    for card in ('1','2','3'):
        p=OUT/('replica-'+card+'.json')
        if p.is_file():
            urls[card]='http://127.0.0.1:'+read(p)['port']+'/v1/chat/completions'
    (OUT/'ports.json').write_text(json.dumps(urls))
def shutdown(cards):
    """Stop only matching replicas launched for the independent batch."""
    for card in cards:
        if card not in ('1','2','3'):
            raise ValueError('Only the additional services on 1, 2, 3 may be stopped')
        desc=read(OUT/('replica-'+card+'.json'))
        pid=desc['pid']
        process=Path('/proc')/str(pid)
        if not process.is_dir():continue
        args=(process/'cmdline').read_bytes().decode().rstrip('\0').split('\0')
        env=(process/'environ').read_bytes().split(b'\0')
        if not (args==desc['argv'] and desc['card']==card and
                args[args.index('--port')+1]==desc['port'] and
                'vllm.entrypoints.openai.api_server' in args and
                ('CUDA_VISIBLE_DEVICES='+card).encode() in env):
            raise RuntimeError('Replica ownership mismatch on '+card)
        os.kill(pid,signal.SIGTERM)
        print(now(),'sent SIGTERM',card,pid,flush=True)

if __name__=='__main__':
    if sys.argv[1:2]==['--stop']:shutdown(sys.argv[2:])
    else:start(sys.argv[1:])
