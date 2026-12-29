"""Manual start, verification and cleanup of additional local Qwen replicas."""
import fcntl
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import urllib.request
from cohorts import OUT, OLD_OUT, ROOT, now, read, sha, once

PORTS=OUT/'ports.json'


def write_ports(urls):
    assert set(urls)<=set('12346') and len(urls)<=5
    tmp=PORTS.with_suffix('.tmp')
    tmp.write_text(json.dumps(urls))
    tmp.replace(PORTS)


def launch(slot,card):
    assert slot in {'1','2','3'} and card in {'0','1','2','3','5'}
    assert slot not in read(PORTS)
    source=read(OLD_OUT/'replica-2.json')
    cmd=source['argv']
    assert sys.executable==cmd[0] and os.environ['QWEN_MODEL']==cmd[cmd.index('--model')+1]
    desc=OUT/('slot-'+slot+'.json')
    assert not desc.exists()
    if card in ('0','2'):
        name='asena' if card=='0' else 'streamvln'
        assert (OUT/'native'/name/'complete.json').is_file()
    with open('/tmp/vln_2026_gpu_'+card+'.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        query=['nvidia-smi','-i',card,'--format=csv,noheader,nounits']
        memory,load=map(int,subprocess.check_output(query+['--query-gpu=memory.free,utilization.gpu'],text=True).split(','))
        pids=subprocess.check_output(query+['--query-compute-apps=pid'],text=True).strip()
        if pids or memory<42000 or load>5:
            raise RuntimeError('GPU unavailable')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=str(sock.getsockname()[1])
        cmd[cmd.index('--port')+1]=port
        cwd=ROOT.parents[2]/'env/runtime/rxr-online'
        assert sha(cwd/'codex_chat_template.jinja')==source['template']
        with (OUT/('slot-'+slot+'.log')).open('x') as log:
            proc=subprocess.Popen(cmd,cwd=cwd,env=dict(os.environ,CUDA_VISIBLE_DEVICES=card,OMP_NUM_THREADS='4'),
                                 stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        once(desc,dict(slot=slot,card=card,pid=proc.pid,argv=cmd,port=port,template=source['template'],
                       free_mib=memory,load=load,started=now()))
        print(now(),slot,card,proc.pid,port)


def checked(slot):
    if slot not in {'1','2','3'}:
        raise RuntimeError('Only temporary replicas are managed here')
    d=read(OUT/('slot-'+slot+'.json'))
    proc=Path('/proc')/str(d['pid'])
    argv=(proc/'cmdline').read_bytes().decode().rstrip('\0').split('\0')
    env=(proc/'environ').read_bytes().split(b'\0')
    if not (d['slot']==slot and d['card'] in {'0','1','2','3','5'} and argv==d['argv'] and
            'vllm.entrypoints.openai.api_server' in argv and argv[argv.index('--port')+1]==d['port'] and
            ('CUDA_VISIBLE_DEVICES='+d['card']).encode() in env):
        raise RuntimeError('Wrong process identity')
    return d


def attach(slot):
    d=checked(slot)
    host='http://127.0.0.1:'+d['port']
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    assert client.open(host+'/health',timeout=5).status==200
    assert json.load(client.open(host+'/v1/models',timeout=5))['data'][0]['id']=='route53-qwen27b'
    urls=read(PORTS)
    urls[slot]=host+'/v1/chat/completions'
    write_ports(urls)
    print(now(),'attached',slot,d['card'])


def stop(slot):
    d=checked(slot)
    urls=read(PORTS)
    urls.pop(slot,None)
    write_ports(urls)
    os.kill(d['pid'],signal.SIGTERM)
    print(now(),'SIGTERM',slot,d['card'],d['pid'])


if __name__=='__main__':
    if sys.argv[1]=='start':
        launch(*sys.argv[2:])
    else:
        for slot in sys.argv[2:]:
            {'attach':attach,'stop':stop}[sys.argv[1]](slot)
