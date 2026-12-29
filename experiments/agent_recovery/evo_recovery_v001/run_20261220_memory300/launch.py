"""Single fresh T2 evaluation with one supervision pool."""
import mask
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'t2_harness'))
import run as h
from core.evo_recovery.service import local_server, terminate
from scripts.evaluate import check_gpu

full = h.full
GROUPS = {'benefit': (5,[0,4,6],['temporal','spatial','progress']),
          'normal': (7,[1,2,3],['full'])}
URL = 'https://codebot.one/v1/responses'
MODEL, EFFORT = 'gpt-6.2-sol', 'high'
os.environ['RECOVERY_RESPONSES_ENDPOINT'] = URL
os.environ.pop('RECOVERY_API_KEY', None)


def prepare(layer,supervisor,workers):
    label='普通分组2' if layer=='full' else '福利分组2'
    if layer=='full':
        path=HERE/'extra300.txt'
        h.BASE=dict(h.BASE,ids=path.read_text().split(),benchmark='r2r',manifest_sha256=full.digest(path))
    os.environ['RECOVERY_API_KEY'] = 'offline-config-only'
    try:
        args = SimpleNamespace(backend='responses', model=MODEL, effort=EFFORT, ids=None,
                               gpus=workers, supervisor_gpu=supervisor, run_id=HERE.name+'_'+layer)
        root, cfg = h.prepare(args)
    finally:
        os.environ.pop('RECOVERY_API_KEY',None)
    assert len(set(cfg['ids'])) == (300 if layer=='full' else 100)
    for name in ('launch.py','mask.py','extra300.txt'):
        cfg['source'][str((HERE/name).relative_to(h.ROOT))]=full.digest(HERE/name)
        shutil.copyfile(HERE/name,root/'source'/name)
    cfg.update(layer=layer,label=label)
    (root/'label.txt').write_text(label+chr(10))
    full.update(root/'launch.json',cfg)
    return root


def spawn(cmd, key, processes, **kwargs):
    p = subprocess.Popen(cmd,stdin=subprocess.PIPE,**kwargs)
    processes.append(p)
    with p.stdin as pipe:
        pipe.write((key+'\n').encode())


def close(processes):
    for p in processes:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=45)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


def pool(root, key):
    cfg = full.read(root/'launch.json')
    jobs = []
    service = root/'service'
    try:
        for gpu in cfg['workers']:
            env = h.model_environment('streamvln',gpu)
            env['CUDA_VISIBLE_DEVICES'] = subprocess.check_output(
                ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'], text=True).strip()
            with (root/f'gpu{gpu}.log').open('xb') as log:
                spawn([str(h.model_python('streamvln')), '-Bu', __file__, 'worker', str(root), str(gpu)],
                      key,jobs,env=env,cwd=h.model_root('streamvln'),stdout=log,stderr=subprocess.STDOUT)
        codes=[p.wait() for p in jobs]
    finally:
        close(jobs)
    wanted=set(cfg['ids'])
    scored={f.parent.name[8:] for f in (root/'episodes').glob('*/scored.json')}
    full.update(root/'exit.json',dict(utc=full.now(),codes=codes,scored=len(scored),
              missing=sorted(wanted-scored),complete=not any(codes) and scored==wanted))
    print(full.now(),root.name,codes,len(scored))
    if not scored and any(codes):
        raise RuntimeError('All workers failed before scoring')


def worker(root,gpu,key):
    cfg = full.read(root/'launch.json')
    assert cfg['isolation']=={'responses':h.connection('responses')}
    assert (cfg['backend'],cfg['model'],cfg['effort']) == ('responses', MODEL, EFFORT)
    full.OUT,full.SERVICE = root,root/'service'
    def policy():
        # The local Qwen reader has already started without the recovery key.
        os.environ['RECOVERY_API_KEY']=key
        v=h.configure('responses',MODEL,EFFORT)
        if cfg['layer']!='full':
            mask.install(v.base,cfg['layer'])
        return v
    full.policy=policy
    full.read_counter=lambda:None
    full.navigate(gpu)



def launch(group,key):
    supervisor,workers,layers=GROUPS[group]
    for gpu in workers:
        check_gpu(gpu,30000)
    check_gpu(supervisor,41400)
    roots=[prepare(layer,supervisor,workers) for layer in layers]
    print(full.now(),group,'starting',workers,supervisor)
    with local_server(supervisor,'route53-qwen27b',roots[0]/'service',max_seqs=14,
                      kv_bytes=10*1024**3,eager_read=True) as url:
        for root in roots:
            print(full.now(),root.name,'ready')
            (root/'service'/'port').write_text(str(urlsplit(url).port))
            pool(root,key)


if __name__=='__main__':
    os.umask(0o077)
    signal.signal(signal.SIGTERM,terminate)
    key=sys.stdin.readline().strip()
    if not key: raise ValueError('Expected credential on stdin')
    if sys.argv[1]=='worker':
        worker(Path(sys.argv[2]),int(sys.argv[3]),key)
    else:
        launch(sys.argv[1],key)
