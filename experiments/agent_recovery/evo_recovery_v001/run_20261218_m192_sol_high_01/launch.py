"""Keep Qwen on GPU 1. Start one resident StreamVLN worker on the designated GPU 0."""
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0, str(ROOT))
from core.evo_recovery.service import local_server, terminate
from scripts.evaluate import check_gpu

def status(phase, **details):
    row=dict(utc=time.strftime('%FT%TZ',time.gmtime()),phase=phase,owner=os.getpid(),qwen_gpu=1,**details)
    print(json.dumps(row),flush=True)
    tmp=OUT/'status.tmp'
    tmp.write_text(json.dumps(row,indent=2)+'\n')
    tmp.replace(OUT/'status.json')

def wait_card(ready):
    prev=None
    while True:
        try:
            check_gpu(0,30000)
            return 0
        except RuntimeError as exc:
            if not prev or time.monotonic()-prev>300:
                status('waiting_for_streamvln_gpu',**ready,navigation_gpu=0,reason=str(exc))
                prev=time.monotonic()
        time.sleep(15)

def launch():
    OUT.mkdir(exist_ok=True,parents=True)
    run_lock=(OUT/'runner.lock').open('a')
    fcntl.flock(run_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    signal.signal(signal.SIGTERM,terminate)
    manifest=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN/opennav100/episodes.json'
    ids=[str(e['episode_id']) for e in json.loads(manifest.read_text())['episodes']]
    assert len(ids)==len(set(ids))==100
    split=HERE.parent/'run_20261218_m192_01'
    pilot,extra,holdout=[(split/f'{name}.txt').read_text().split() for name in ('pilot','expand','confirm')]
    assert [len(pilot),len(extra),len(holdout)]==[20,30,50] and set(ids)==set(pilot+extra+holdout)
    stage=os.environ.get('SOL_STAGE','pilot')
    ids={'pilot':pilot,'expand':pilot+extra}[stage]
    assert not set(ids).intersection(holdout)
    (OUT/'ids.txt').write_text('\n'.join(ids)+'\n')
    done={json.loads(f.read_text())['episode_id'] for f in OUT.glob('batch-*/episode-*/result.json')}
    pending=[i for i in ids if i not in done]
    if not pending:
        return
    tag='batch-'+time.strftime('%H%M%S',time.gmtime())
    server=OUT/('qwen-'+tag)
    server.mkdir()
    status('loading_qwen',server=server.name,stage=stage,count=len(pending))
    with local_server(1,'route53-qwen27b',server,kv_bytes=10*1024**3,max_seqs=14,eager_read=True) as url:
        ready=dict(server=server.name,port=urlparse(url).port)
        gpu=wait_card(ready)
        cmd=[sys.executable,'-Bu',str(HERE/'run.py'),'--expert','streamvln','--gpu',str(gpu),
             '--port',str(ready['port']),'--reader-python',str(ROOT.parents[2]/'env/qwen27b-vllm/bin/python'),
             '--seed','100','--budget','500','--max-interventions','3','--max-moves','24',
             '--output',str(OUT/tag),'--ids',*pending]
        with (OUT/(tag+'.log')).open('xb') as log:
            p=subprocess.Popen(cmd,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
            try:
                status('streamvln_worker',**ready,navigation_gpu=gpu,worker=p.pid,batch=tag,count=len(pending))
                if p.wait()!=0:
                    raise RuntimeError('See '+tag+'.log')
            finally:
                if p.poll() is None:
                    p.terminate()
                    p.wait()
    stopped = (OUT/tag/'early_stop.json').exists()
    status('early_stop' if stopped else 'completed',batch=tag,stage=stage)

if __name__=='__main__':
    try:
        launch()
    except BaseException as e:
        if not isinstance(e,BlockingIOError):
            status('stopped',error=str(e))
        raise
