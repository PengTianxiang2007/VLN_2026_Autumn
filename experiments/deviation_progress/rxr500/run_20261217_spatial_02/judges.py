"""Start or stop only a named, verified, loopback-only judge for this replication."""
import json,os,sys,subprocess,fcntl,socket,signal,time
from pathlib import Path
from reserve import ROOT,OUT,ref,read,now,sha

def record(slot):
    if slot not in '12346' or len(slot)!=1:raise ValueError('Invalid slot')
    return OUT/('server-'+slot+'.json')


def start(slot,card):
    desc=record(slot)
    with open('/tmp/vln_2026_gpu_'+card+'.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        query=['nvidia-smi','-i',card,'--format=csv,noheader,nounits']
        free,util=map(int,subprocess.check_output(query+['--query-gpu=memory.free,utilization.gpu'],text=True).split(','))
        if free<37000 or util>5 or subprocess.check_output(query+['--query-compute-apps=pid'],text=True).strip():
            raise RuntimeError('GPU not idle or insufficient memory')
        if desc.exists():raise RuntimeError('Existing record')
        template=read(ref.OUT/'slot-1.json')
        args=template['argv']
        assert args[0]==sys.executable and args[args.index('--host')+1]=='127.0.0.1'
        assert os.environ['QWEN_MODEL']==args[args.index('--model')+1]
        assert args[args.index('--cpu-offload-gb')+1]=='0'
        cwd=ROOT.parents[2]/'env/runtime/rxr-online'
        assert sha(cwd/'codex_chat_template.jinja')==template['template']
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=str(sock.getsockname()[1])
        args[args.index('--port')+1]=port
        with (OUT/f'server-{slot}-{port}.log').open('x') as log:
            p=subprocess.Popen(args,cwd=cwd,env=dict(os.environ,CUDA_VISIBLE_DEVICES=card,OMP_NUM_THREADS='4'),
                               stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        desc.write_text(json.dumps(dict(started=now(),card=card,slot=slot,pid=p.pid,port=port,argv=args,
                                        template=template['template'])))
        print(now(),slot,card,p.pid,port,flush=True)
        try:
            return p.wait(timeout=28800)
        except (KeyboardInterrupt,subprocess.TimeoutExpired):
            p.terminate()
            p.wait()
        finally:
            if desc.exists() and read(desc)['pid']==p.pid:
                desc.rename(OUT/f'stopped-{slot}-{port}.json')


def stop(slot):
    obj=read(record(slot))
    root=Path('/proc')/str(obj['pid'])
    assert (root/'cmdline').read_bytes().decode().rstrip('\0').split('\0')==obj['argv']
    assert ('CUDA_VISIBLE_DEVICES='+obj['card']).encode() in (root/'environ').read_bytes().split(b'\0')
    os.kill(obj['pid'],signal.SIGTERM)


if __name__=='__main__':
    if sys.argv[1]=='start':start(*sys.argv[2:])
    elif sys.argv[1]=='stop':stop(sys.argv[2])
