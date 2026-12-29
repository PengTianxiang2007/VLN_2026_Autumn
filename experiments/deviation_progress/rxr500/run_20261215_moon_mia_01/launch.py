"""Launch independent offline workers on otherwise idle cards, with project locks."""
from contextlib import ExitStack
import argparse, json, os, fcntl, subprocess, time, signal
from datetime import datetime, timezone
from pathlib import Path
from prepare import HERE, ROOT, OUT

def run(args):
    root=Path(os.environ['JUDGE_HOME'])
    interpreter=(root/'envs/qwen27b-vllm/bin/python' if args.model=='mia' else Path(os.environ['JUDGE_PY']))
    def gpu_state():
        info=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.free,utilization.gpu',
            '--format=csv,noheader,nounits'], text=True)
        return {g:(u,int(m),int(util)) for g,u,m,util in ([s.strip() for s in row.split(',')] for row in info.splitlines())}
    with ExitStack() as stack:
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        jobs=[]
        try:
            for gpu in args.cards:
                uuid,free,util=gpu_state()[gpu]
                if free < (32000 if args.model=="mia" else 24000) or util>15:
                    print('busy',gpu,free,util,flush=True)
                    continue
                lock=stack.enter_context(open('/tmp/vln_2026_gpu_'+gpu+'.lock','a'))
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:continue
                env=dict(os.environ,CUDA_VISIBLE_DEVICES=gpu)
                log=OUT/(args.model+'-'+stamp+'-gpu'+gpu+'.log')
                cmd=[str(interpreter),'-Bu',str(HERE/'replay.py'),args.model]
                if args.batch:cmd+=['--batch',str(args.batch)]
                child=subprocess.Popen(cmd,env=env,cwd=ROOT,stdout=stack.enter_context(log.open('x')),stderr=subprocess.STDOUT)
                jobs.append((gpu,child))
                meta=dict(gpu=gpu,uuid=uuid,pid=child.pid,free_mib=free,util=util,cmd=cmd,stamp=stamp)
                log.with_suffix('.json').write_text(json.dumps(meta,indent=2))
                print(meta,flush=True)
            if not jobs:raise RuntimeError('No available card')
            codes=[p.wait() for _,p in jobs]
            print('worker exits',codes,flush=True)
            if any(codes):raise SystemExit(1)
        finally:
            for _,p in jobs:
                if p.poll() is None:p.terminate()
            for _,p in jobs:p.wait()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=['moon','mia'])
    parser.add_argument('cards',nargs='+')
    parser.add_argument('--batch',type=int)
    signal.signal(signal.SIGTERM,lambda *args:exit(143))
    run(parser.parse_args())
