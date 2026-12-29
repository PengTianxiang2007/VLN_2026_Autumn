"""Private local MIA connection. A request carries the command and frame extent only."""
import json
from pathlib import Path
import socket
import time
from .memory import locate,RECOVERY


def read(path):
    return json.loads(path.read_bytes())


def connect(directory):
    status=Path(directory)/'status.json'
    deadline=time.monotonic()+1800
    while time.monotonic()<deadline:
        if status.is_file():
            meta=read(status)
            if meta['phase']=='ready':return Reader(meta)
            if meta['phase']!='loading':raise RuntimeError('MIA service not running')
        time.sleep(3)
    raise TimeoutError('MIA service loading timed out')


class Reader:
    def __init__(self,meta):
        self.info=meta

    def check(self,trace,instruction,job):
        t=trace.frame
        assert job in ('monitor','verify') and 0<=t<500
        request=dict(instruction=instruction,rgb=str(trace.root/'rgb'),t=t)
        start=time.perf_counter()
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
            sock.settimeout(360)
            sock.connect(self.info['socket'])
            sock.sendall(json.dumps(request,ensure_ascii=False).encode()+b'\n')
            with sock.makefile('rb') as incoming:
                result=json.loads(incoming.readline(65536))
        if 'error' in result:raise RuntimeError(result['error'])
        frames=result.pop('frames')
        assert result['t']==t==max(frames) and frames==sorted(set(frames))
        assert 0<=min(frames) and 1<=len(frames)<=16
        assert bool(RECOVERY.match(result['sub']))==result['alarm']
        result['word']=locate(instruction,result['sub'])[0]
        trace.event('inference',job=job,frame=t,frames=frames,data={'instruction':instruction},
                    elapsed=time.perf_counter()-start,answer=result)
        return result
