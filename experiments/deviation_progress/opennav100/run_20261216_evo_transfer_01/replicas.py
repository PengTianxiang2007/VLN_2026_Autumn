"""Start three dedicated replicas with the same engine flags as our existing one."""
import os, socket, subprocess, json, sys
from pathlib import Path
out=Path(sys.argv[1]).resolve()
source=Path('/proc/1482274')
cmd=source.joinpath('cmdline').read_bytes().decode().strip('\0').split('\0')
assert 'route53-qwen27b' in cmd
env=dict(pair.split('=',1) for pair in source.joinpath('environ').read_bytes().decode().strip('\0').split('\0'))
urls=json.loads((out.parent/'run_20261216_evo_waves_01/ports.json').read_text())
for card in '123':
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=str(s.getsockname()[1])
    cmd[cmd.index('--port')+1]=port
    urls[card]='http://127.0.0.1:'+port+'/v1/chat/completions'
    p=subprocess.Popen(cmd,env=dict(env,CUDA_VISIBLE_DEVICES=card),cwd=source.joinpath('cwd').resolve(),stdout=open(out/f'gpu{card}.log','w'),stderr=subprocess.STDOUT,start_new_session=True,stdin=subprocess.DEVNULL)
    (out/f'gpu{card}.pid').write_text(str(p.pid))
    print(card,p.pid,port)
(out/'ports.json').write_text(json.dumps(urls))
