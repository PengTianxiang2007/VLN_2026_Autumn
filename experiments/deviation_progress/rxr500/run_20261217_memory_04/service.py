"""One owned local vLLM instance. Reuse the project's exact model and chat template."""
import hashlib,json,os,signal,socket,subprocess,sys,fcntl
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parents[3]/'outputs/deviation_progress/rxr500'/here.name
pilot=sys.argv[2:]==['pilot']
assert pilot or len(sys.argv)==2
card='0' if pilot else '1'
info=out/('pilot.json' if pilot else 'server.json')
if sys.argv[1]=='start':
    with open('/tmp/vln_2026_gpu_'+card+'.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        proto=json.loads((out.parent/'run_20261216_evo_confirm_01/slot-1.json').read_text())
        cwd=Path(os.environ['VLN_RUNTIME_ROOT'])/'rxr-online'
        cmd=proto['argv']
        assert cmd[0]==sys.executable and cmd[cmd.index('--model')+1]==os.environ['QWEN_MODEL']
        assert hashlib.sha256((cwd/'codex_chat_template.jinja').read_bytes()).hexdigest()==proto['template']
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=str(sock.getsockname()[1])
        for arg,value in [('--port',port),('--max-num-seqs','7' if pilot else '14'),
                          ('--kv-cache-memory-bytes',str((5 if pilot else 10)*1024**3))]:
            cmd[cmd.index(arg)+1]=value
        assert not info.exists()
        query=['nvidia-smi','-i',card,'--format=csv,noheader,nounits']
        free,busy=map(int,subprocess.check_output(query+['--query-gpu=memory.free,utilization.gpu'],text=True).split(','))
        assert free>(42000 if pilot else 46500) and busy<5
        assert not subprocess.check_output(query+['--query-compute-apps=pid'],text=True).strip()
        with (out/('server-'+port+'.log')).open('x') as log:
            proc=subprocess.Popen(cmd,cwd=cwd,env=dict(os.environ,CUDA_VISIBLE_DEVICES=card,OMP_NUM_THREADS='4'),
                    stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True,pass_fds=(lock.fileno(),))
        info.write_text(json.dumps(dict(pid=proc.pid,port=port,cmd=cmd)))
        print(proc.pid,port)
elif sys.argv[1]=='stop':
    conf=json.loads(info.read_text())
    p=Path('/proc')/str(conf['pid'])
    assert (p/'cmdline').read_bytes().decode().strip('\0').split('\0')==conf['cmd']
    assert ('CUDA_VISIBLE_DEVICES='+card).encode() in (p/'environ').read_bytes().split(b'\0')
    os.kill(conf['pid'], signal.SIGTERM)
