"""Manage only the local, short-lived frozen spatial judge."""
import sys
from pathlib import Path
from sources import DEST,OUT,ROOT,sha,read,now
import subprocess,fcntl,signal,json,time,os,socket,urllib.request

desc=DEST/('service'+os.environ.get('JUDGE_SLOT','')+'.json')
if sys.argv[1]=='start':
    card=sys.argv[2]
    with open('/tmp/vln_2026_gpu_'+card+'.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        query=['nvidia-smi','-i',card,'--format=csv,noheader,nounits']
        free,util=map(int,subprocess.check_output(query+['--query-gpu=memory.free,utilization.gpu'],text=True).split(','))
        if free<42000 or util>5 or subprocess.check_output(query+['--query-compute-apps=pid'],text=True).strip():
            raise RuntimeError('GPU in use')
        if desc.exists():raise RuntimeError('Existing service record')
        cfg=read(OUT/'slot-1.json')
        cmd=cfg['argv']
        assert cmd[0]==sys.executable and 'vllm.entrypoints.openai.api_server' in cmd
        assert os.environ['QWEN_MODEL']==cmd[cmd.index('--model')+1]
        cwd=ROOT.parents[2]/'env/runtime/rxr-online'
        assert sha(cwd/'codex_chat_template.jinja')==cfg['template']
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            port=str(s.getsockname()[1])
        cmd[cmd.index('--port')+1]=port
        with open(DEST/('service-'+port+'.log'),'x') as log:
            p=subprocess.Popen(cmd,cwd=cwd,env=dict(os.environ,CUDA_VISIBLE_DEVICES=card,OMP_NUM_THREADS='4'),
              stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        desc.write_text(json.dumps(dict(card=card,pid=p.pid,port=port,argv=cmd,started=now())))
        print(card,p.pid,port,flush=True)
    # Remain parent until clean shutdown; a script timeout must not leave an idle server.
    try:
        p.wait(timeout=3000)
    except (subprocess.TimeoutExpired,KeyboardInterrupt):
        p.terminate()
        p.wait()
    finally:
        if desc.exists() and read(desc)['pid']==p.pid:
            desc.rename(DEST/('stopped-'+port+'.json'))
elif sys.argv[1]=='stop':
    cfg=read(desc)
    proc=Path('/proc')/str(cfg['pid'])
    assert (proc/'cmdline').read_bytes().decode().rstrip('\0').split('\0')==cfg['argv']
    assert ('CUDA_VISIBLE_DEVICES='+cfg['card']).encode() in (proc/'environ').read_bytes().split(b'\0')
    os.kill(cfg['pid'],signal.SIGTERM)
