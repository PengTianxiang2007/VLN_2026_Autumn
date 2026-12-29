"""One owned local vLLM instance. Reuse the project's exact model and chat template."""
import hashlib,json,os,signal,socket,subprocess,sys,fcntl
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parents[3]/'outputs/deviation_progress/rxr500'/here.name
info=out/'server.json'
if sys.argv[1]=='start':
    with open('/tmp/vln_2026_gpu_1.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        proto=json.loads((out.parent/'run_20261216_evo_confirm_01/slot-1.json').read_text())
        cwd=Path(os.environ['VLN_RUNTIME_ROOT'])/'rxr-online'
        cmd=proto['argv']
        assert cmd[0]==sys.executable and cmd[cmd.index('--model')+1]==os.environ['QWEN_MODEL']
        assert hashlib.sha256((cwd/'codex_chat_template.jinja').read_bytes()).hexdigest()==proto['template']
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=str(sock.getsockname()[1])
        for arg,value in [('--port',port),('--max-num-seqs','14'),('--kv-cache-memory-bytes',str(10*1024**3))]:
            cmd[cmd.index(arg)+1]=value
        assert not info.exists()
        assert int(subprocess.check_output(['nvidia-smi','-i','1','--query-gpu=memory.free','--format=csv,noheader,nounits']))>46500
        with (out/('server-'+port+'.log')).open('x') as log:
            proc=subprocess.Popen(cmd,cwd=cwd,env=dict(os.environ,CUDA_VISIBLE_DEVICES='1',OMP_NUM_THREADS='4'),
                    stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
        info.write_text(json.dumps(dict(pid=proc.pid,port=port,cmd=cmd)))
        print(proc.pid,port)
elif sys.argv[1]=='stop':
    conf=json.loads(info.read_text())
    p=Path('/proc')/str(conf['pid'])
    assert (p/'cmdline').read_bytes().decode().strip('\0').split('\0')==conf['cmd']
    assert b'CUDA_VISIBLE_DEVICES=1' in (p/'environ').read_bytes().split(b'\0')
    os.kill(conf['pid'], signal.SIGTERM)
